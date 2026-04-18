"""Core schema definitions for the KI-Check pipeline.

Every pipeline stage receives and returns typed Pydantic models.
These schemas enforce correctness at every boundary -non-enum doc_class
values literally cannot pass through (a hackathon disqualifier).
"""

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class DocClass(str, Enum):
    """19-value document classification enum. Emitting any value outside this
    enum is a disqualifier per the hackathon spec."""

    ANTRAG_APPROBATION = "ANTRAG_APPROBATION"
    NACHWEIS_ZUSTAENDIGKEIT = "NACHWEIS_ZUSTAENDIGKEIT"
    CV_SIGNED = "CV_SIGNED"
    DIPLOMA = "DIPLOMA"
    CURRICULUM = "CURRICULUM"
    ARBEITSZEUGNIS = "ARBEITSZEUGNIS"
    LICENSE = "LICENSE"
    PASSPORT = "PASSPORT"
    MELDEBESCHEINIGUNG = "MELDEBESCHEINIGUNG"
    BIRTH_CERT = "BIRTH_CERT"
    NAME_CHANGE = "NAME_CHANGE"
    EU_FUEHRUNGSZEUGNIS = "EU_FUEHRUNGSZEUGNIS"
    HEIMAT_FUEHRUNGSZEUGNIS = "HEIMAT_FUEHRUNGSZEUGNIS"
    GOOD_STANDING = "GOOD_STANDING"
    AERZTLICHE_BESCHEINIGUNG = "AERZTLICHE_BESCHEINIGUNG"
    B2_CERT = "B2_CERT"
    FSP_CERT = "FSP_CERT"
    PROMOTIONSURKUNDE = "PROMOTIONSURKUNDE"
    UNKNOWN = "UNKNOWN"


class IssueCode(str, Enum):
    """All 19 issue codes from the defect catalog."""

    MISSING_SIGNATURE = "MISSING_SIGNATURE"
    MISSING_DATE = "MISSING_DATE"
    EXPIRED_MAX_AGE = "EXPIRED_MAX_AGE"
    DOC_EXPIRED = "DOC_EXPIRED"
    MISSING_APOSTILLE = "MISSING_APOSTILLE"
    NOT_CERTIFIED = "NOT_CERTIFIED"
    MISSING_STAMP = "MISSING_STAMP"
    INCOMPLETE_FIELDS = "INCOMPLETE_FIELDS"
    NAME_MISMATCH = "NAME_MISMATCH"
    DATE_INCONSISTENT = "DATE_INCONSISTENT"
    UNREADABLE_SCAN = "UNREADABLE_SCAN"
    WRONG_DOC_CLASS = "WRONG_DOC_CLASS"
    MISSING_TRANSLATION = "MISSING_TRANSLATION"
    TRANSLATION_NOT_SWORN = "TRANSLATION_NOT_SWORN"
    WRONG_LEVEL = "WRONG_LEVEL"
    ORIGINAL_REQUIRED = "ORIGINAL_REQUIRED"
    APPLIED_TO_WRONG_AUTHORITY = "APPLIED_TO_WRONG_AUTHORITY"
    WRONG_BELEGART_FZ = "WRONG_BELEGART_FZ"
    CHRONOLOGICAL_GAP = "CHRONOLOGICAL_GAP"


class IssueSeverity(str, Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class RuleType(str, Enum):
    REQUIRES_ORIGINAL = "REQUIRES_ORIGINAL"
    REQUIRES_CERTIFIED_COPY = "REQUIRES_CERTIFIED_COPY"
    REQUIRES_APOSTILLE = "REQUIRES_APOSTILLE"
    MAX_AGE_90_DAYS = "MAX_AGE_90_DAYS"
    MAX_AGE_3_YEARS = "MAX_AGE_3_YEARS"
    MUST_BE_VALID = "MUST_BE_VALID"
    SIGNATURE_ORIGINAL = "SIGNATURE_ORIGINAL"
    COMPLETE_FIELDS = "COMPLETE_FIELDS"


class RuleStatus(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    CONDITIONAL = "conditional"


class TrafficLight(str, Enum):
    GREEN = "green"
    YELLOW = "yellow"
    RED = "red"


# Three-way flag type: determined (bool), not applicable ("n/a"), or uncertain ("unknown")
FlagValue = bool | Literal["n/a", "unknown"]


class FormalFlags(BaseModel):
    """Formal compliance flags for a document. Each flag can be:
    - True/False: system made a determination
    - "n/a": flag not applicable to this document class
    - "unknown": system couldn't determine (only for is_certified_copy, is_original)
    """

    has_signature: FlagValue = "unknown"
    has_date: FlagValue = "unknown"
    has_apostille: FlagValue = "unknown"
    is_certified_copy: FlagValue = "unknown"
    is_original: FlagValue = "unknown"
    has_official_stamp: FlagValue = "unknown"
    is_valid_not_expired: FlagValue = "unknown"


class RuleCompliance(BaseModel):
    """Result of checking one compliance rule against a document."""

    rule: RuleType
    status: RuleStatus
    evidence: str = ""
    bundesland_note: str | None = None


class Issue(BaseModel):
    """A detected issue/defect in a document."""

    code: IssueCode
    severity: IssueSeverity
    field: str | None = None
    message: str  # Must be in German, user-facing


class DocumentMetadata(BaseModel):
    """Extracted metadata from a document."""

    full_name: str | None = None
    date_of_birth: str | None = None
    nationality: str | None = None
    issuing_authority: str | None = None
    issue_date: str | None = None
    expiry_date: str | None = None
    country_of_issue: str | None = None  # ISO 3166 alpha-2
    language: str | None = None  # ISO 639-1
    document_number: str | None = None


class DocumentResult(BaseModel):
    """Final output for a single document -the contract with the scoring system."""

    doc_class: DocClass
    confidence: float = Field(ge=0.0, le=1.0)
    formal_flags: FormalFlags = Field(default_factory=FormalFlags)
    age_days: int | None = None
    metadata: DocumentMetadata = Field(default_factory=DocumentMetadata)
    extracted_fields: dict = Field(default_factory=dict)
    rule_compliance: list[RuleCompliance] = Field(default_factory=list)
    issues: list[Issue] = Field(default_factory=list)
    tips: list[str] = Field(default_factory=list)
    verdict: TrafficLight = TrafficLight.YELLOW
    bundesland_note: str | None = None
    detected_language: str | None = None
    ocr_confidence: float | None = None
    processing_time_seconds: float | None = None


class ClassificationResult(BaseModel):
    """Output from the classification stage (GPT-4.1 nano structured output)."""

    doc_class: DocClass
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str = ""


class BundleResult(BaseModel):
    """Cross-document validation results for a complete application bundle."""

    documents: list[DocumentResult] = Field(default_factory=list)
    cross_doc_issues: list[Issue] = Field(default_factory=list)
    completeness_score: float = Field(ge=0.0, le=100.0, default=0.0)
    missing_classes: list[DocClass] = Field(default_factory=list)
    overall_verdict: TrafficLight = TrafficLight.YELLOW
    tips: list[str] = Field(default_factory=list)
