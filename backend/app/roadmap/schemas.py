"""Request/response schemas for the roadmap endpoint."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


GermanLevel = Literal["none", "A1", "A2", "B1", "B2", "C1", "C2"]
Bundesland = Literal[
    "BW", "BY", "BE", "BB", "HB", "HH", "HE",
    "MV", "NI", "NW", "RP", "SL", "SN", "ST", "SH", "TH",
]


class RoadmapRequest(BaseModel):
    """Everything the user supplies on the intake form."""

    country_of_training: str = Field(
        ...,
        description="ISO-3166 alpha-2 code of the country where the applicant trained as a doctor.",
        min_length=2,
        max_length=2,
    )
    bundesland: Bundesland | None = Field(
        None,
        description="Target German state. If None, the roadmap uses a generic template.",
    )
    current_german_level: GermanLevel = "none"
    is_eu_citizen: bool = False
    target_submission_date: str | None = Field(
        None,
        description="ISO 'YYYY-MM-DD'. If None, no smart sequencing is computed.",
    )
    already_have: list[str] = Field(
        default_factory=list,
        description="List of DocClass enum values the user already has.",
    )
    language: Literal["de", "en"] = "en"


class RoadmapStep(BaseModel):
    """A single step in the generated roadmap."""

    id: str
    doc_class: str | None = None
    title: str
    description: str
    estimated_days_min: int
    estimated_days_max: int
    estimated_cost_eur_min: int
    estimated_cost_eur_max: int
    is_time_limited: bool = False
    max_age_days: int | None = None
    authority: str | None = None
    authority_url: str | None = None
    requires: list[str] = Field(default_factory=list)
    status: Literal["todo", "done"] = "todo"

    # Computed when target_submission_date is provided and step is_time_limited.
    optimal_order_date: str | None = None
    urgency_note: str | None = None


class RoadmapResponse(BaseModel):
    """Full response returned to the frontend."""

    bundesland: Bundesland | None
    bundesland_name: str
    authority: str
    authority_url: str | None
    country_code: str
    country_name: str
    eu_status: Literal["eu", "non_eu"]
    legalization_path: Literal["none", "apostille", "consular"]

    steps: list[RoadmapStep]

    total_cost_eur_min: int
    total_cost_eur_max: int
    total_days_min: int
    total_days_max: int
    estimated_processing_months_min: int
    estimated_processing_months_max: int

    target_submission_date: str | None
    generated_at: str
    language: Literal["de", "en"]

    notes: list[str] = Field(default_factory=list)
    fallback_used: bool = False
    fallback_reason: str | None = None
