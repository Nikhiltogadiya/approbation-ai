"""Optional LLM pass that rewrites the roadmap's seed descriptions into
smoother prose in the user's language.

The roadmap is usable without this -the description_hint fields in the YAML
are already human-readable. This module produces a one-paragraph summary for
the whole roadmap (not per step) so we keep the LLM cost to a single call.
"""

from __future__ import annotations

from pydantic import BaseModel

from ..llm.client import structured_completion
from ..llm.model_registry import get_model
from .schemas import RoadmapResponse


class RoadmapIntroSummary(BaseModel):
    intro: str


_SUMMARY_SYSTEM_PROMPT = """You write a short, warm introduction paragraph for a
personalized Approbation roadmap. Two to four sentences maximum.

Mention:
- the target Bundesland's Approbationsbehörde (by name)
- that the roadmap is tailored to the user's country + EU status
- the overall timeline (use the processing months range provided)
- encouragement without being saccharine

Rules:
- Answer strictly in the language given by LANGUAGE below.
- Do NOT list every step, just describe the overall journey.
- Do NOT invent fees, timelines, or authorities beyond what you're told.
- Do NOT begin with "Here is" / "Welcome" / clichés. Start with something concrete."""


async def summarize_roadmap(roadmap: RoadmapResponse) -> str:
    """Return a short introduction paragraph for the roadmap, in the user's
    language. Falls back to an empty string on any error -caller should treat
    this as a nice-to-have."""

    model_config = get_model("roadmap_summary")

    facts = (
        f"LANGUAGE: {roadmap.language}\n"
        f"BUNDESLAND: {roadmap.bundesland_name}\n"
        f"AUTHORITY: {roadmap.authority}\n"
        f"COUNTRY: {roadmap.country_name} ({roadmap.country_code})\n"
        f"EU_STATUS: {roadmap.eu_status}\n"
        f"LEGALIZATION_PATH: {roadmap.legalization_path}\n"
        f"NUMBER_OF_STEPS: {len(roadmap.steps)}\n"
        f"ESTIMATED_PROCESSING_MONTHS: "
        f"{roadmap.estimated_processing_months_min}-{roadmap.estimated_processing_months_max}\n"
        f"ESTIMATED_COST_EUR: "
        f"{roadmap.total_cost_eur_min}-{roadmap.total_cost_eur_max}\n"
    )

    try:
        result = await structured_completion(
            model=model_config.model,
            response_model=RoadmapIntroSummary,
            messages=[
                {"role": "system", "content": _SUMMARY_SYSTEM_PROMPT},
                {"role": "user", "content": facts},
            ],
            temperature=model_config.temperature,
            max_tokens=model_config.max_tokens,
        )
        return result.intro.strip()
    except Exception:
        return ""
