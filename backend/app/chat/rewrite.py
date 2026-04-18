"""Agent 2 -Query rewriter: resolves multi-turn pronouns and ellipsis.

Turns follow-up questions like "What about the passport?" into self-contained
questions the classifier can handle, using the last 2-3 exchanges for context.

Only runs when history has at least one user+assistant exchange. For brand-new
conversations, the user's message is already self-contained and we skip this
agent entirely.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from ..llm.client import structured_completion
from ..llm.model_registry import get_model


class RewrittenQuery(BaseModel):
    rewritten: str
    used_history: bool = False
    confidence: Literal["high", "low"] = "high"


_REWRITER_SYSTEM_PROMPT = """You rewrite follow-up questions into self-contained
questions, using the conversation history for context.

Rules:

1. If the latest user message is already self-contained (no pronouns referring
   to earlier turns, no ellipsis, no "that" / "it" / "them" / "the same" /
   "what about..."), return it unchanged and set used_history=false.

2. If the message relies on earlier context, rewrite it so a fresh classifier
   can understand it without seeing the history. Set used_history=true.

   Examples:
   - History: User asked about "diploma apostille requirements."
     New: "What about the birth certificate?"
     Rewritten: "Does the birth certificate need an apostille?"

   - History: Discussed CV signature requirements.
     New: "Is it the same for the Antrag?"
     Rewritten: "Does the Antrag also need an original signature like the CV?"

   - History: User was told B2 cert must be 3 years or newer.
     New: "And the FSP?"
     Rewritten: "What is the maximum age for the FSP certificate?"

3. NEVER answer the question. Only rephrase it.

4. NEVER invent facts or add information that isn't in the history.

5. Keep the same language as the user's latest message.

6. If the rewrite is genuinely ambiguous (multiple plausible interpretations),
   return the original message unchanged and set confidence=low so the
   classifier treats the question as-is.

7. Keep the rewrite short. Don't expand single questions into paragraphs."""


async def rewrite_query(message: str, history: list[dict]) -> RewrittenQuery:
    """Rewrite a potentially-ambiguous follow-up into a self-contained question.

    Returns the original message when history is empty or the message is
    already self-contained. Fails open: on any error, returns the original.
    """
    if not history:
        return RewrittenQuery(rewritten=message, used_history=False, confidence="high")

    # Skip the LLM call if the message is long and clearly self-contained.
    # Fast heuristic: if the message is >60 chars and has no anaphoric markers,
    # it's probably fine as-is. Saves a nano call per question.
    if len(message) > 60 and not _has_anaphora_markers(message):
        return RewrittenQuery(rewritten=message, used_history=False, confidence="high")

    try:
        model_config = get_model("chat_rewriter")

        # Only the last 4 messages of history go into the rewriter. More history
        # doesn't help pronoun resolution and only slows the call down.
        messages = [{"role": "system", "content": _REWRITER_SYSTEM_PROMPT}]
        for turn in history[-4:]:
            messages.append({"role": turn["role"], "content": turn["content"]})
        messages.append({"role": "user", "content": message})

        result = await structured_completion(
            model=model_config.model,
            response_model=RewrittenQuery,
            messages=messages,
            temperature=model_config.temperature,
            max_tokens=model_config.max_tokens,
        )

        # Sanity: the LLM sometimes returns an empty string or something weirder.
        # Fall back to the original in those cases.
        rewritten = (result.rewritten or "").strip()
        if not rewritten or len(rewritten) > 500:
            return RewrittenQuery(rewritten=message, used_history=False, confidence="low")

        return RewrittenQuery(
            rewritten=rewritten,
            used_history=result.used_history and rewritten.lower() != message.lower(),
            confidence=result.confidence,
        )
    except Exception:
        # Fail open: rewriter errors must not break the chat.
        return RewrittenQuery(rewritten=message, used_history=False, confidence="low")


_ANAPHORA_HINTS = {
    # English
    "it", "that", "this", "they", "them", "those", "these", "same",
    "also", "and", "too", "either", "both", "what about",
    # German
    "das", "es", "dies", "dieses", "diese", "dieser", "dasselbe",
    "auch", "und", "und was", "wie steht", "gleiche",
}


def _has_anaphora_markers(text: str) -> bool:
    """Loose check for follow-up markers. If none, the message probably needs no rewrite."""
    lower = text.lower().strip()
    if lower.startswith(("what about", "and ", "was ist mit", "und ", "auch ")):
        return True
    tokens = {t.strip(".,!?:;") for t in lower.split()}
    # Require at least one anaphora marker. Single occurrence is enough.
    return bool(tokens & _ANAPHORA_HINTS) and len(text) < 120
