"""Pipeline state model -the typed object that flows through all 10 stages.

Each stage receives this state, enriches it, and passes it to the next stage.
The state accumulates results from ingestion through verdict.
"""

from pathlib import Path

from PIL import Image
from pydantic import BaseModel, Field, ConfigDict

from .base import (
    ClassificationResult,
    DocClass,
    DocumentMetadata,
    DocumentResult,
    FormalFlags,
    Issue,
    RuleCompliance,
)


class PipelineState(BaseModel):
    """Accumulates data as a document flows through the 10-stage pipeline."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    # --- Stage 0: Input ---
    job_id: str = ""
    doc_id: str = ""
    file_path: str = ""
    file_name: str = ""
    mime_type: str = ""
    slot_class: DocClass | None = None  # User-assigned document slot
    bundesland_hint: str | None = None
    reference_date: str = "2026-04-16"

    # --- Stage 1: Ingest ---
    raw_bytes: bytes = b""
    page_count: int = 0
    page_images: list = Field(default_factory=list)  # list[PIL.Image]
    is_docx: bool = False
    docx_text: str = ""

    # --- Stage 2: Normalize ---
    is_digital: bool = False
    embedded_text: str = ""
    normalized_images: list = Field(default_factory=list)  # list[PIL.Image]

    # --- Stage 3: OCR/Layout ---
    ocr_text: str = ""
    ocr_confidence: float | None = None
    detected_language: str | None = None  # ISO 639-1
    text_source: str = ""  # "embedded", "ocr", "docx"

    # --- Stage 4: Classify ---
    classification: ClassificationResult | None = None

    # --- Stage 5: Extract ---
    extracted_fields: dict = Field(default_factory=dict)
    metadata: DocumentMetadata = Field(default_factory=DocumentMetadata)

    # --- Stage 6: Formal Flags ---
    formal_flags: FormalFlags = Field(default_factory=FormalFlags)
    age_days: int | None = None

    # --- Stage 7: Rule Compliance ---
    rule_compliance: list[RuleCompliance] = Field(default_factory=list)

    # --- Stage 8: Issue Detection ---
    issues: list[Issue] = Field(default_factory=list)

    # --- Stage 9: Cross-Doc (populated at bundle level) ---
    # Cross-doc issues are stored in BundleResult, not here

    # --- Stage 10: Verdict ---
    tips: list[str] = Field(default_factory=list)
    processing_time_seconds: float = 0.0

    def to_document_result(self) -> DocumentResult:
        """Convert pipeline state to the final output schema."""
        cls = self.classification
        return DocumentResult(
            doc_class=cls.doc_class if cls else DocClass.UNKNOWN,
            confidence=cls.confidence if cls else 0.0,
            formal_flags=self.formal_flags,
            age_days=self.age_days,
            metadata=self.metadata,
            extracted_fields=self.extracted_fields,
            rule_compliance=self.rule_compliance,
            issues=self.issues,
            tips=self.tips,
            detected_language=self.detected_language,
            ocr_confidence=self.ocr_confidence,
            processing_time_seconds=self.processing_time_seconds,
        )
