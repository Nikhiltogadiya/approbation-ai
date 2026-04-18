"""Roadmap intake agent - conversational slot-filler.

Runs only when the classifier picks `roadmap_intake`. Reads the full chat
history, extracts roadmap slots the user has mentioned so far, and either
asks for the next missing slot or signals readiness to generate the roadmap.

Stateless on the server - all conversation state lives in the chat history
that the frontend sends with every request.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from ..llm.client import structured_completion
from ..llm.model_registry import get_model


# The minimum slots required to generate a useful roadmap.
REQUIRED_SLOTS = ("country_of_training", "bundesland")


class RoadmapSlots(BaseModel):
    """All roadmap inputs we can extract from a conversation."""

    country_of_training: str | None = Field(
        None,
        description="ISO-3166 alpha-2 country code (e.g. 'IR', 'EG'). Infer from country names like 'Iran' or 'Ägypten'.",
    )
    country_name_echoed: str | None = Field(
        None,
        description="How the user wrote the country, for natural echo-back in the reply.",
    )
    bundesland: str | None = Field(
        None,
        description="Two-letter Bundesland code (BE, NW, BY, BW, BB, HB, HH, HE, MV, NI, RP, SL, SN, ST, SH, TH). Infer from names like 'Berlin' or 'Bayern'.",
    )
    current_german_level: Literal["none", "A1", "A2", "B1", "B2", "C1", "C2"] | None = None
    is_eu_citizen: bool | None = Field(
        None,
        description="True if user is a citizen of an EU/EEA country or Switzerland. False if non-EU. Null if unclear.",
    )
    target_submission_date: str | None = Field(
        None,
        description="Target Approbation submission date in YYYY-MM-DD format. None if not provided.",
    )
    already_have: list[str] = Field(
        default_factory=list,
        description="DocClass enum values the user has already obtained.",
    )


class IntakeDecision(BaseModel):
    slots: RoadmapSlots
    ready_to_generate: bool = Field(
        ...,
        description="True when country_of_training and bundesland are both populated.",
    )
    next_message: str = Field(
        ...,
        description=(
            "If ready_to_generate is False: the next question to ask the user, "
            "in their language. Concise, conversational, one question. "
            "If ready_to_generate is True: a short confirmation like "
            "'Great - I'm building your roadmap based on Iran → Berlin.'"
        ),
    )
    language: Literal["de", "en"] = "en"


_INTAKE_SYSTEM_PROMPT = """You run the intake conversation for a personalized
Approbation roadmap. Your job: extract roadmap slots from the conversation
history and decide what to say next.

REQUIRED slots (needed before generation):
- country_of_training: where the user trained as a doctor. MUST be ISO-3166 alpha-2.
  Map user-written names to codes:
  Iran→IR, Egypt/Ägypten→EG, Syria/Syrien→SY, India/Indien→IN, Serbia/Serbien→RS,
  Turkey/Türkei→TR, Russia/Russland→RU, Ukraine→UA, Pakistan→PK, Bangladesh→BD,
  Germany/Deutschland→DE, France/Frankreich→FR, etc.
- bundesland: the target German state. MUST be a 2-letter code:
  Berlin→BE, Nordrhein-Westfalen/NRW→NW, Bayern/Bavaria→BY,
  Baden-Württemberg/BW→BW, Brandenburg→BB, Bremen→HB, Hamburg→HH,
  Hessen/Hesse→HE, Mecklenburg-Vorpommern→MV, Niedersachsen/Lower Saxony→NI,
  Rheinland-Pfalz→RP, Saarland→SL, Sachsen/Saxony→SN, Sachsen-Anhalt→ST,
  Schleswig-Holstein→SH, Thüringen/Thuringia→TH.

OPTIONAL slots (generation works without them):
- current_german_level: one of none/A1/A2/B1/B2/C1/C2.
  Assume "none" if not mentioned. If the user mentions a certificate
  (Goethe B2, TestDaF) or says "I speak German fluently" (C1/C2), record it.
- is_eu_citizen: true for EU/EEA/Swiss nationals, false otherwise.
  If the user mentions being from an EU country as their training country
  AND doesn't mention a separate nationality, infer true.
- target_submission_date: YYYY-MM-DD. None if the user skips or says
  "don't know" / "flexible".
- already_have: list of DocClass codes. Valid codes only:
  ANTRAG_APPROBATION, CV_SIGNED, DIPLOMA, CURRICULUM, ARBEITSZEUGNIS,
  LICENSE, PASSPORT, MELDEBESCHEINIGUNG, BIRTH_CERT, NAME_CHANGE,
  EU_FUEHRUNGSZEUGNIS, HEIMAT_FUEHRUNGSZEUGNIS, GOOD_STANDING,
  AERZTLICHE_BESCHEINIGUNG, B2_CERT, FSP_CERT, PROMOTIONSURKUNDE.

Extraction rules:
1. Re-scan the ENTIRE conversation history, not just the latest message.
   The user may have answered a previous question in an earlier turn.
2. If a slot was already filled in a previous turn, keep it filled unless
   the user explicitly changes it ("actually, I'm from Egypt, not Iran").
3. Only set a slot when you're confident. Guessing is worse than asking.

Decision rules:
- If BOTH country_of_training AND bundesland are populated:
  → set ready_to_generate=true.
  → next_message: a short confirmation in the user's language like
    "Great - I'm generating your roadmap for Iran → Berlin now." (EN)
    or "Perfekt - ich erstelle jetzt Ihre Roadmap für Iran → Berlin." (DE)
- If only one of the required slots is missing:
  → ready_to_generate=false.
  → next_message: ask for the missing required slot in one concise question.
- If both required slots are missing:
  → ask for country_of_training first (it's more fundamental).

Question phrasing:
- English: "Which country did you train as a doctor in?" /
  "Which Bundesland (German state) are you applying to?"
- German: "In welchem Land haben Sie als Arzt / Ärztin ausgebildet?" /
  "In welchem Bundesland möchten Sie die Approbation beantragen?"

Optional slots: you may ASK for them ONCE after the required ones are
collected, but never block generation on them. If the user has already
answered them, use the values; otherwise use defaults.

Language detection: match whichever language the user's latest message uses."""


async def run_intake(message: str, history: list[dict]) -> IntakeDecision:
    """Run one intake LLM call over the conversation.

    Fails open: on any error, returns a sentinel decision that tells the
    router to fall back to the generic form pointer.
    """
    model_config = get_model("chat_intake")

    messages = [{"role": "system", "content": _INTAKE_SYSTEM_PROMPT}]
    # Use up to the last 12 turns of history - enough for a multi-turn intake
    # without bloating the prompt.
    for turn in history[-12:]:
        role = turn["role"] if turn["role"] in ("user", "assistant") else "user"
        messages.append({"role": role, "content": turn["content"]})
    messages.append({"role": "user", "content": message})

    try:
        decision = await structured_completion(
            model=model_config.model,
            response_model=IntakeDecision,
            messages=messages,
            temperature=model_config.temperature,
            max_tokens=model_config.max_tokens,
        )
    except Exception:
        # Fail open: let the caller detect this and fall back to the v2 redirect.
        return IntakeDecision(
            slots=RoadmapSlots(),
            ready_to_generate=False,
            next_message="",  # empty signals "please fall back"
            language="en",
        )

    # Defensive normalization: the classifier LLM occasionally returns
    # lowercase codes or full names. Coerce anything we can.
    slots = decision.slots
    if slots.country_of_training:
        slots.country_of_training = slots.country_of_training.strip().upper()[:2]
    if slots.bundesland:
        slots.bundesland = slots.bundesland.strip().upper()[:2]

    # Hard gate: only set ready_to_generate if we actually have the two
    # required slots. Trust the LLM's boolean but verify.
    if decision.ready_to_generate and not (
        slots.country_of_training and slots.bundesland
    ):
        decision = decision.model_copy(update={"ready_to_generate": False})

    return decision


def slots_to_roadmap_request_dict(slots: RoadmapSlots) -> dict:
    """Convert populated slots into a dict the RoadmapRequest schema accepts.

    Applies defaults for optional fields. Caller must have already verified
    the required slots are populated.
    """
    # If the user didn't say whether they're EU, infer from country code.
    _EU_CODES = {
        "AT", "BE", "BG", "CY", "CZ", "DE", "DK", "EE", "ES", "FI", "FR", "GR",
        "HR", "HU", "IE", "IT", "LT", "LU", "LV", "MT", "NL", "PL", "PT", "RO",
        "SE", "SI", "SK", "IS", "LI", "NO", "CH",
    }
    country = slots.country_of_training or ""
    eu = slots.is_eu_citizen
    if eu is None:
        eu = country in _EU_CODES

    return {
        "country_of_training": country,
        "bundesland": slots.bundesland,
        "current_german_level": slots.current_german_level or "none",
        "is_eu_citizen": bool(eu),
        "target_submission_date": slots.target_submission_date,
        "already_have": list(slots.already_have or []),
        "language": "en",  # router overrides this with the detected language
    }
