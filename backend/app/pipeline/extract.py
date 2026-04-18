"""Stage 5 -Extract: Per-class structured field extraction.

Routes to class-specific Pydantic schemas based on the classification result.
Uses GPT-4.1 mini + Instructor for validated extraction with automatic retry.
Temperature=0 for deterministic results.

Time budget: 3-5s
"""

from pathlib import Path

from ..llm.client import structured_completion
from ..llm.model_registry import get_model
from ..schemas.base import DocClass, DocumentMetadata
from ..schemas.extraction import EXTRACTION_SCHEMA_MAP
from ..schemas.pipeline_state import PipelineState

# Load prompt template
_PROMPT_PATH = Path(__file__).parent.parent / "llm" / "prompts" / "extract.txt"
_PROMPT_TEMPLATE = _PROMPT_PATH.read_text(encoding="utf-8")


async def run_extract(state: PipelineState) -> PipelineState:
    """Extract structured fields from document text based on classification."""

    doc_class = state.classification.doc_class if state.classification else DocClass.UNKNOWN

    # Get the best available text
    text = state.ocr_text or state.embedded_text or state.docx_text or ""

    if not text.strip() or doc_class == DocClass.UNKNOWN:
        state.extracted_fields = {}
        state.metadata = DocumentMetadata()
        return state

    # Get the extraction schema for this document class
    schema_class = EXTRACTION_SCHEMA_MAP.get(doc_class)
    if schema_class is None:
        state.extracted_fields = {}
        state.metadata = DocumentMetadata()
        return state

    # Build prompt
    prompt = _PROMPT_TEMPLATE.replace("{doc_class}", doc_class.value).replace("{text}", text)

    model_config = get_model("extract")

    # Call GPT-4.1 mini with class-specific Pydantic schema
    result = await structured_completion(
        model=model_config.model,
        response_model=schema_class,
        messages=[{"role": "user", "content": prompt}],
        temperature=model_config.temperature,
        max_tokens=model_config.max_tokens,
        max_retries=2,
    )

    # Store extracted fields as dict
    state.extracted_fields = result.model_dump(exclude_none=True)

    # Populate standard metadata from extracted fields
    state.metadata = _build_metadata(state.extracted_fields, state)

    return state


def _build_metadata(fields: dict, state: PipelineState) -> DocumentMetadata:
    """Build standardized metadata from class-specific extracted fields."""
    return DocumentMetadata(
        full_name=fields.get("full_name"),
        date_of_birth=fields.get("date_of_birth"),
        nationality=fields.get("nationality"),
        issuing_authority=fields.get("issuing_authority") or fields.get("employer") or fields.get("institution") or fields.get("examining_body") or fields.get("physician_name"),
        issue_date=fields.get("issue_date") or fields.get("test_date") or fields.get("date_signed") or fields.get("registration_date") or fields.get("change_date") or fields.get("graduation_date"),
        expiry_date=fields.get("expiry_date"),
        country_of_issue=fields.get("country") or fields.get("issuing_country"),
        language=state.detected_language,
        document_number=fields.get("document_number") or fields.get("license_number") or fields.get("passport_number"),
    )
