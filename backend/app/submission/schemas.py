"""Request/response schemas for the submission kit endpoints."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


Gender = Literal["male", "female", "diverse", "unspecified"]
Language = Literal["de", "en"]


class ApplicantData(BaseModel):
    """All personal data the submission kit needs.

    Collected by the frontend from the intake form + uploaded document metadata +
    whatever the user types manually. Nothing here is stored on the server - every
    response is built from this input and thrown away.
    """

    # Identity
    first_names: str = Field(..., description="Given names as they appear on the passport")
    last_name: str = Field(..., description="Family name as it appears on the passport")
    birth_name: str | None = Field(None, description="Birth name / Geburtsname if different")
    name_suffix: str | None = Field(None, description="Titles like 'Dr.' or suffixes like 'Jr.'")
    gender: Gender = "unspecified"
    date_of_birth: str = Field(..., description="YYYY-MM-DD")
    place_of_birth: str = Field(..., description="City, country")
    nationality: str = Field(..., description="Nationality as written on the passport")

    # Contact
    street: str = ""
    address_suffix: str = ""
    postal_code: str = ""
    city: str = ""
    phone: str = ""
    email: str = ""

    # Application context
    country_of_training: str = Field(..., description="ISO-3166 alpha-2 code of training country")
    bundesland: str = Field(..., description="Two-letter Bundesland code")
    is_eu_citizen: bool = False
    aktenzeichen: str | None = None  # optional case reference if already assigned
    application_date: str | None = None  # YYYY-MM-DD; defaults to today in the generator


class AnschreibenRequest(BaseModel):
    applicant: ApplicantData
    language: Language = "de"
    enclosures: list[str] = Field(
        default_factory=list,
        description="Labels of documents being enclosed, e.g. ['Reisepass (beglaubigte Kopie)', 'Diplom mit Apostille', ...]"
    )


class AnschreibenResponse(BaseModel):
    language: Language
    bundesland: str
    authority_name: str
    authority_address_lines: list[str]
    authority_website: str | None

    # Rendered HTML for the browser preview.
    html: str

    # Plain-text backup for copy-paste.
    plain_text: str

    # Review items the user must acknowledge before download.
    review_checklist: list[dict]

    # Disclaimer text rendered above the preview.
    disclaimer: str

    # Aktenzeichen guidance (passed through from the addresses config).
    aktenzeichen_hint: str

    warnings: list[str] = Field(default_factory=list)


class ChecklistRequest(BaseModel):
    applicant: ApplicantData
    language: Language = "de"
    # Optional list of documents the user has already uploaded (from localStorage).
    uploaded_docs: list[str] = Field(default_factory=list)


class ChecklistResponse(BaseModel):
    language: Language
    bundesland: str
    authority_name: str
    html: str
    items: list[dict]  # [{doc_class, label, already_uploaded, is_required}]
    warnings: list[str] = Field(default_factory=list)


class AntragFillRequest(BaseModel):
    applicant: ApplicantData
    language: Language = "de"


class AntragAvailabilityResponse(BaseModel):
    bundesland: str
    form_available: bool
    field_count: int = 0
    reason: str | None = None
    fallback_url: str | None = None
