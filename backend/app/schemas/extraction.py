"""Per-class extraction schemas for structured field extraction.

Each document class has a tailored Pydantic schema defining the fields
to extract. GPT-4.1 mini + Instructor uses these as response_model
for guaranteed schema compliance with automatic retry.
"""

from pydantic import BaseModel, Field


class AntragFields(BaseModel):
    """Fields extracted from Antrag auf Approbation."""

    full_name: str | None = None
    date_of_birth: str | None = None
    nationality: str | None = None
    address: str | None = None
    issuing_authority: str | None = None
    bundesland: str | None = None
    has_signature_text: bool | None = None
    date_signed: str | None = None


class CVFields(BaseModel):
    """Fields extracted from Tabellarischer Lebenslauf."""

    full_name: str | None = None
    date_of_birth: str | None = None
    education_entries: list[dict] = Field(default_factory=list)
    employment_entries: list[dict] = Field(default_factory=list)
    has_signature_text: bool | None = None
    date_signed: str | None = None


class DiplomaFields(BaseModel):
    """Fields extracted from medical degree certificate."""

    full_name: str | None = None
    institution: str | None = None
    degree: str | None = None
    graduation_date: str | None = None
    country: str | None = None
    subjects: list[str] = Field(default_factory=list)


class CurriculumFields(BaseModel):
    """Fields extracted from Studienplan/Curriculum."""

    institution: str | None = None
    program: str | None = None
    subjects: list[str] = Field(default_factory=list)
    total_hours: int | None = None
    duration_years: int | None = None


class ArbeitszeugnisFields(BaseModel):
    """Fields extracted from employment certificate."""

    full_name: str | None = None
    employer: str | None = None
    position: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    duties: list[str] = Field(default_factory=list)
    country: str | None = None


class LicenseFields(BaseModel):
    """Fields extracted from professional license."""

    full_name: str | None = None
    license_number: str | None = None
    issuing_authority: str | None = None
    issue_date: str | None = None
    expiry_date: str | None = None
    country: str | None = None


class PassportFields(BaseModel):
    """Fields extracted from passport/identity document."""

    full_name: str | None = None
    nationality: str | None = None
    date_of_birth: str | None = None
    expiry_date: str | None = None
    passport_number: str | None = None
    issuing_country: str | None = None


class MeldebescheinigungFields(BaseModel):
    """Fields extracted from residence registration certificate."""

    full_name: str | None = None
    address: str | None = None
    registration_date: str | None = None
    issuing_authority: str | None = None


class BirthCertFields(BaseModel):
    """Fields extracted from birth certificate."""

    full_name: str | None = None
    date_of_birth: str | None = None
    place_of_birth: str | None = None
    parents: list[str] = Field(default_factory=list)


class NameChangeFields(BaseModel):
    """Fields extracted from marriage/name change certificate."""

    previous_name: str | None = None
    new_name: str | None = None
    change_date: str | None = None
    reason: str | None = None


class FuehrungszeugnisFields(BaseModel):
    """Fields extracted from police clearance certificate (EU or home country)."""

    full_name: str | None = None
    belegart: str | None = None
    issuing_authority: str | None = None
    issue_date: str | None = None
    recipient_authority: str | None = None


class GoodStandingFields(BaseModel):
    """Fields extracted from Certificate of Good Standing."""

    full_name: str | None = None
    issuing_authority: str | None = None
    issue_date: str | None = None
    status: str | None = None
    document_number: str | None = None


class AerztlicheBescheinigungFields(BaseModel):
    """Fields extracted from health certificate."""

    full_name: str | None = None
    physician_name: str | None = None
    issue_date: str | None = None
    fitness_status: str | None = None


class B2CertFields(BaseModel):
    """Fields extracted from B2 language certificate."""

    full_name: str | None = None
    language_level: str | None = None
    provider: str | None = None
    test_date: str | None = None
    document_number: str | None = None


class FSPCertFields(BaseModel):
    """Fields extracted from Fachsprachprüfung certificate."""

    full_name: str | None = None
    result: str | None = None
    examining_body: str | None = None
    test_date: str | None = None


class PromotionsurkundeFields(BaseModel):
    """Fields extracted from doctoral degree certificate."""

    full_name: str | None = None
    title: str | None = None
    institution: str | None = None
    date: str | None = None
    dissertation_title: str | None = None


class GenericFields(BaseModel):
    """Fallback extraction schema for unrecognized or under-resourced classes."""

    full_name: str | None = None
    issuing_authority: str | None = None
    issue_date: str | None = None
    expiry_date: str | None = None
    document_type: str | None = None
    country: str | None = None
    key_content: str | None = None


# Map DocClass → extraction schema
from .base import DocClass

EXTRACTION_SCHEMA_MAP: dict[DocClass, type[BaseModel]] = {
    DocClass.ANTRAG_APPROBATION: AntragFields,
    DocClass.NACHWEIS_ZUSTAENDIGKEIT: GenericFields,
    DocClass.CV_SIGNED: CVFields,
    DocClass.DIPLOMA: DiplomaFields,
    DocClass.CURRICULUM: CurriculumFields,
    DocClass.ARBEITSZEUGNIS: ArbeitszeugnisFields,
    DocClass.LICENSE: LicenseFields,
    DocClass.PASSPORT: PassportFields,
    DocClass.MELDEBESCHEINIGUNG: MeldebescheinigungFields,
    DocClass.BIRTH_CERT: BirthCertFields,
    DocClass.NAME_CHANGE: NameChangeFields,
    DocClass.EU_FUEHRUNGSZEUGNIS: FuehrungszeugnisFields,
    DocClass.HEIMAT_FUEHRUNGSZEUGNIS: FuehrungszeugnisFields,
    DocClass.GOOD_STANDING: GoodStandingFields,
    DocClass.AERZTLICHE_BESCHEINIGUNG: AerztlicheBescheinigungFields,
    DocClass.B2_CERT: B2CertFields,
    DocClass.FSP_CERT: FSPCertFields,
    DocClass.PROMOTIONSURKUNDE: PromotionsurkundeFields,
    DocClass.UNKNOWN: GenericFields,
}
