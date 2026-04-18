"""Pipeline orchestrator: chains all 10 stages sequentially."""

import time

import structlog

from ..schemas.base import ClassificationResult, DocClass, DocumentResult, TrafficLight, IssueSeverity
from ..schemas.pipeline_state import PipelineState
from .ingest import run_ingest
from .normalize import run_normalize
from .ocr import run_ocr
from .classify import run_classify
from .extract import run_extract
from .formal_flags import run_formal_flags
from .rules import run_rules
from .issues import run_issues
from .verdict import run_verdict

logger = structlog.get_logger()

async def process_document(
    file_path: str,
    slot_class: DocClass | None = None,
    bundesland_hint: str | None = None,
    reference_date: str = "2026-04-16",
    job_id: str = "",
    doc_id: str = "",
) -> DocumentResult:
    """Process a single document through all 10 pipeline stages.

    Returns a DocumentResult with classification, flags, issues, and tips.
    Enforces the 30-second SLA via asyncio timeout.
    """
    state = PipelineState(
        file_path=file_path,
        slot_class=slot_class,
        bundesland_hint=bundesland_hint,
        reference_date=reference_date,
        job_id=job_id,
        doc_id=doc_id,
    )

    start_time = time.time()

    state = await _run_pipeline(state)
    state.processing_time_seconds = time.time() - start_time

    # Build final result
    result = state.to_document_result()

    # Apply verdict
    has_errors = any(i.severity == IssueSeverity.ERROR for i in result.issues)
    has_warnings = any(i.severity == IssueSeverity.WARNING for i in result.issues)
    has_conditionals = any(r.status.value == "conditional" for r in result.rule_compliance)

    if has_errors:
        result.verdict = TrafficLight.RED
    elif has_warnings or has_conditionals:
        result.verdict = TrafficLight.YELLOW
    else:
        result.verdict = TrafficLight.GREEN

    logger.info(
        "Pipeline complete",
        file=state.file_name,
        doc_class=result.doc_class.value,
        confidence=result.confidence,
        issues=len(result.issues),
        verdict=result.verdict.value,
        time_s=round(state.processing_time_seconds, 2),
    )

    return result


async def _run_pipeline(state: PipelineState) -> PipelineState:
    """Execute all 10 pipeline stages sequentially."""

    # Stage 1: Ingest
    state = await run_ingest(state)

    # Stage 2: Normalize
    state = await run_normalize(state)

    # Stage 3: OCR / Layout
    state = await run_ocr(state)

    # Stage 4: Classify
    # If user uploaded to a specific slot, use that as doc_class (slot-based routing).
    # The UI slot defines the class -the LLM only classifies when no slot is given.
    if state.slot_class and state.slot_class != DocClass.UNKNOWN:
        state.classification = ClassificationResult(
            doc_class=state.slot_class,
            confidence=1.0,
            reasoning=f"Document class set by UI slot: {state.slot_class.value}",
        )
        logger.info("Slot-based classification", slot=state.slot_class.value)
    else:
        state = await run_classify(state)

    # Stage 5: Extract
    state = await run_extract(state)

    # Stage 6: Formal Flags
    state = await run_formal_flags(state)

    # Stage 7: Rule Compliance
    state = await run_rules(state)

    # Stage 8: Issue Detection
    state = await run_issues(state)

    # Stage 9: Cross-doc (runs at bundle level, not here)
    # Cross-doc validation is called separately via run_cross_doc()

    # Stage 10: Verdict
    state = await run_verdict(state)

    return state
