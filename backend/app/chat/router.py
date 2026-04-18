"""Chat API router -exposes POST /api/chat as an SSE stream.

Pipeline:
  1. Guard           -block prompt injection / jailbreak attempts
  2. Query rewriter  -resolve pronouns in follow-up questions (when history exists)
  3. Intent classify -pick an intent and doc_classes
  4. Retrieve        -pull matching config entries
  5. Stream answer   -GPT-4.1 mini streaming

Each stage is wrapped so a failure in one doesn't cascade. The router emits
typed SSE events so the frontend can show status ("classifying",
"retrieving", "answering") before tokens arrive, and can attach metadata to
the final rendered message.
"""

import asyncio
import json
from typing import AsyncIterator, Literal

import structlog
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from .guard import run_guard
from .intake import run_intake, slots_to_roadmap_request_dict
from .intent import _detect_language, classify_intent
from .prompts import build_answer_messages, injection_refusal_message, out_of_scope_message
from .retrieve import retrieve_for_intent
from .rewrite import rewrite_query
from .stream import stream_answer
from ..roadmap.generator import generate_roadmap
from ..roadmap.schemas import RoadmapRequest
from ..roadmap.summarize import summarize_roadmap

router = APIRouter()
logger = structlog.get_logger(__name__)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    history: list[ChatMessage] = Field(default_factory=list)


def _sse_event(payload: dict) -> str:
    """Format a payload as a single SSE 'data:' event."""
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


async def _stream_canned(message: str, delay: float = 0.01):
    """Yield SSE token events for a canned string, word-chunked."""
    for word in _chunk_for_streaming(message):
        yield _sse_event({"type": "token", "content": word})
        await asyncio.sleep(delay)


def _chunk_for_streaming(text: str, chunk_size: int = 4):
    """Split a canned string into small chunks so it streams naturally."""
    words = text.split(" ")
    for i in range(0, len(words), chunk_size):
        yield " ".join(words[i : i + chunk_size]) + (" " if i + chunk_size < len(words) else "")


_INTAKE_QUESTION_MARKERS = (
    # English
    "which country did you train",
    "which bundesland",
    "target submission date",
    "do you have",
    "which documents do you already",
    "what is your german level",
    # German
    "in welchem land haben sie",
    "welchem bundesland",
    "einreichedatum",
    "deutschniveau",
    "welche dokumente haben sie",
    # Generic signals from intake agent's confirmations and fallbacks
    "approbation roadmap",
    "ihre roadmap",
    "your roadmap",
    "your personalized roadmap",
    "for your roadmap",
)


def _was_mid_intake(history: list[dict]) -> bool:
    """Return True if the last assistant turn looks like an intake question.

    When we're mid-intake, we skip the rewriter and classifier entirely and
    route directly to the intake slot-filler. The rewriter otherwise mangles
    short slot answers like 'Bayern' into new questions, and the classifier
    may not route 'Bayern' alone back to roadmap_intake.
    """
    for turn in reversed(history):
        if turn.get("role") != "assistant":
            continue
        text = (turn.get("content") or "").lower()
        return any(marker in text for marker in _INTAKE_QUESTION_MARKERS)
    return False


# Phrases that strongly suggest the user is pivoting to a different question
# rather than answering the intake prompt. If the user says "actually" or asks
# a direct question about a document, we should NOT force them through the
# intake agent - fall through to the normal classifier path.
_PIVOT_MARKERS = (
    "actually", "wait", "stop",
    "does the", "do i need", "do i have",
    "what about", "what is", "is the",
    "can i", "should i",
    "eigentlich", "warte", "was ist", "braucht", "brauche ich",
    "muss ich", "was bedeutet", "was heißt",
)


def _looks_like_pivot(message: str) -> bool:
    """Return True if the user's message looks like a pivot away from intake.

    Slot answers are typically short and contain a proper noun ("Berlin",
    "Iran", "B2"). Pivots tend to be longer and contain question words. We
    use a loose heuristic: if the message is >25 chars OR starts with a
    pivot marker, treat it as a pivot and skip the fast path.
    """
    lower = message.strip().lower()
    # Any explicit pivot marker at the start
    for marker in _PIVOT_MARKERS:
        if lower.startswith(marker):
            return True
    # Long messages are rarely slot answers
    if len(message) > 40:
        return True
    # Question marks inside the message usually signal a real question
    if "?" in message and len(message) > 15:
        return True
    return False


async def _generate_chat_stream(request: ChatRequest) -> AsyncIterator[str]:
    """Orchestrate the full chat flow and yield SSE events."""

    history_dicts = [{"role": m.role, "content": m.content} for m in request.history]

    # --- Agent 1: Guard (prompt-injection defense) ---
    yield _sse_event({"type": "status", "phase": "screening"})
    try:
        guard_verdict = await run_guard(request.message)
    except Exception as exc:  # pragma: no cover -guard should handle its own errors
        logger.warning("Guard raised unexpectedly", error=str(exc))
        guard_verdict = None

    if guard_verdict and not guard_verdict.is_safe:
        language = _detect_language(request.message)
        logger.info(
            "Chat message blocked by guard",
            reason=guard_verdict.reason,
            language=language,
        )
        async for event in _stream_canned(injection_refusal_message(language)):
            yield event
        yield _sse_event({
            "type": "done",
            "intent": "blocked_by_guard",
            "doc_class": None,
            "language": language,
            "guard_reason": guard_verdict.reason,
        })
        return

    # --- Mid-intake fast path ---
    # If the previous assistant message was a roadmap intake question AND
    # the user's new message looks like a slot answer (not a pivot to a
    # different question), skip the rewriter and classifier. The intake
    # agent reads the full history itself and correctly interprets short
    # answers like "Bayern" or "B2" as slot values.
    if _was_mid_intake(history_dicts) and not _looks_like_pivot(request.message):
        logger.info("Mid-intake detected - routing directly to intake agent")
        lang = _detect_language(request.message)
        async for event in _handle_roadmap_intake(
            request.message,
            history_dicts,
            detected_language=lang,
        ):
            yield event
        return

    # --- Agent 2: Query rewriter (only when history is non-empty) ---
    effective_message = request.message
    try:
        rewrite = await rewrite_query(request.message, history_dicts)
        effective_message = rewrite.rewritten or request.message
        if rewrite.used_history and effective_message != request.message:
            logger.info(
                "Query rewritten for classifier",
                original=request.message[:120],
                rewritten=effective_message[:120],
            )
    except Exception as exc:  # pragma: no cover -rewriter fails open
        logger.warning("Rewriter raised unexpectedly", error=str(exc))

    # --- Agent 3: Classify intent ---
    yield _sse_event({"type": "status", "phase": "classifying"})
    intent = await classify_intent(effective_message, history_dicts)
    logger.info(
        "Chat intent classified",
        intent=intent.intent,
        doc_classes=[dc.value for dc in intent.doc_classes],
        country_code=intent.country_code,
        in_scope=intent.in_scope,
    )

    # --- Out-of-scope short-circuit ---
    if not intent.in_scope or intent.intent == "out_of_scope":
        async for event in _stream_canned(out_of_scope_message(intent.language)):
            yield event
        yield _sse_event({
            "type": "done",
            "intent": "out_of_scope",
            "doc_class": None,
            "language": intent.language,
        })
        return

    # --- Roadmap intake sub-flow ---
    # When the classifier picks roadmap_intake, take over with the intake
    # slot-filler. Either ask the next question or generate the roadmap
    # inline. All state lives in chat history - the agent re-extracts slots
    # from scratch on every turn.
    if intent.intent == "roadmap_intake":
        async for event in _handle_roadmap_intake(
            effective_message,
            history_dicts,
            detected_language=intent.language,
        ):
            yield event
        return

    # --- Step 4: Retrieve context ---
    yield _sse_event({"type": "status", "phase": "retrieving"})
    try:
        context, disclaimer_required = retrieve_for_intent(intent)
    except Exception as exc:
        logger.error("Retrieval failed", error=str(exc))
        context, disclaimer_required = "", False

    # --- Step 5: Generate answer (streaming) ---
    messages = build_answer_messages(
        question=effective_message,
        history=history_dicts,
        context=context,
        disclaimer_required=disclaimer_required,
        language=intent.language,
    )

    yield _sse_event({"type": "status", "phase": "answering"})
    try:
        async for token in stream_answer(messages):
            yield _sse_event({"type": "token", "content": token})
    except Exception as exc:
        logger.error("Chat answer streaming failed", error=str(exc))
        yield _sse_event({
            "type": "error",
            "message": "Sorry, something went wrong while generating the answer. Please try again.",
        })
        return

    yield _sse_event({
        "type": "done",
        "intent": intent.intent,
        "doc_class": intent.doc_classes[0].value if intent.doc_classes else None,
        "doc_classes": [dc.value for dc in intent.doc_classes],
        "language": intent.language,
    })


async def _handle_roadmap_intake(
    effective_message: str,
    history_dicts: list[dict],
    detected_language: str,
) -> AsyncIterator[str]:
    """Run the intake slot-filler and either ask the next question or
    generate the roadmap inline. Yields SSE events."""

    yield _sse_event({"type": "status", "phase": "intake"})
    decision = await run_intake(effective_message, history_dicts)
    logger.info(
        "Roadmap intake decision",
        ready=decision.ready_to_generate,
        country=decision.slots.country_of_training,
        bundesland=decision.slots.bundesland,
    )

    # Intake agent failed open (empty next_message) - fall back to v2 behavior:
    # point the user at the form page.
    if not decision.next_message.strip():
        fallback = (
            "Sie können das personalisierte Formular unter /roadmap.html nutzen. "
            "Ich brauche Ihr Herkunftsland, Bundesland, Deutschniveau und, falls "
            "bekannt, Ihr geplantes Einreichedatum."
            if detected_language == "de"
            else "You can also use the personalized form at /roadmap.html - "
            "it asks for your country of training, Bundesland, German level, "
            "and (optionally) your target submission date."
        )
        async for event in _stream_canned(fallback):
            yield event
        yield _sse_event({
            "type": "done",
            "intent": "roadmap_intake",
            "ready_to_generate": False,
            "language": detected_language,
        })
        return

    # Not enough slots yet - ask the next question.
    if not decision.ready_to_generate:
        async for event in _stream_canned(decision.next_message, delay=0.012):
            yield event
        yield _sse_event({
            "type": "done",
            "intent": "roadmap_intake",
            "ready_to_generate": False,
            "slots": decision.slots.model_dump(),
            "language": decision.language,
        })
        return

    # All required slots collected - generate the roadmap synchronously.
    yield _sse_event({"type": "status", "phase": "generating_roadmap"})
    try:
        request_payload = slots_to_roadmap_request_dict(decision.slots)
        request_payload["language"] = decision.language
        roadmap_request = RoadmapRequest(**request_payload)
        roadmap = generate_roadmap(roadmap_request)
        intro = await summarize_roadmap(roadmap)
        if intro:
            roadmap.notes.insert(0, intro)
    except Exception as exc:
        logger.error("Roadmap generation failed during chat intake", error=str(exc))
        error_msg = (
            "Leider ist bei der Erstellung Ihrer Roadmap ein Fehler aufgetreten. "
            "Bitte versuchen Sie es erneut oder nutzen Sie das Formular auf /roadmap.html."
            if decision.language == "de"
            else "Sorry, something went wrong while generating your roadmap. "
            "Please try again or use the form at /roadmap.html."
        )
        async for event in _stream_canned(error_msg):
            yield event
        yield _sse_event({
            "type": "done",
            "intent": "roadmap_intake",
            "ready_to_generate": False,
            "error": str(exc),
            "language": decision.language,
        })
        return

    # Push the full roadmap + intake payload to the frontend so it can store
    # in localStorage and render an "Open full roadmap" action in the chat.
    yield _sse_event({
        "type": "roadmap_ready",
        "roadmap": roadmap.model_dump(),
        "intake": request_payload,
        "language": decision.language,
    })

    # Then stream the short confirmation so the UX feels continuous.
    async for event in _stream_canned(decision.next_message, delay=0.012):
        yield event

    yield _sse_event({
        "type": "done",
        "intent": "roadmap_intake",
        "ready_to_generate": True,
        "slots": decision.slots.model_dump(),
        "language": decision.language,
    })


@router.post("/chat")
async def chat_endpoint(request: ChatRequest) -> StreamingResponse:
    """Streaming chat endpoint. Returns text/event-stream."""
    return StreamingResponse(
        _generate_chat_stream(request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
