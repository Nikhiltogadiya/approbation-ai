"""Stage 6 -Formal Flags: Detect signature, stamp, date, apostille, certification.

Hybrid approach:
- has_signature, has_official_stamp: VLM-based detection via GPT-4.1 mini vision
- has_date: deterministic regex on extracted text
- has_apostille: search for Hague Convention invariant text
- is_certified_copy: search for "beglaubigte Kopie" / "certified copy"
- is_original, is_valid_not_expired: derive from extraction results

Default ambiguous flags to "unknown" -never guess, since false positives
cost as much as false negatives under F1 scoring.

Time budget: 2-4s
"""

import re

from pydantic import BaseModel

from ..config import get_doc_classes_config
from ..llm.client import build_vision_message, structured_completion
from ..llm.model_registry import get_model
from ..schemas.base import DocClass, FormalFlags
from ..schemas.pipeline_state import PipelineState
from ..utils.dates import compute_age_days, has_date_in_text, is_document_expired
from ..utils.language import needs_translation

# Apostille invariant text (appears on every Hague Convention apostille)
APOSTILLE_PATTERNS = [
    "apostille",
    "convention de la haye",
    "hague convention",
]

# Certified copy indicators
CERTIFIED_PATTERNS = [
    "beglaubigte kopie",
    "beglaubigt",
    "certified copy",
    "certified true copy",
    "beglaubigungsvermerk",
    "amtlich beglaubigt",
]


class VisionFlagResult(BaseModel):
    """Structured output for VLM-based flag detection."""
    has_signature: bool
    has_official_stamp: bool
    confidence: float = 0.0


VISION_PROMPT = """Analyze this document image and determine:
1. Has it been SIGNED? Look for a handwritten signature, not just a printed name or blank signature line.
2. Does it have an OFFICIAL STAMP or SEAL? Look for round/oval stamps, embossed seals, or official authority marks.

Answer based only on what you can see in the image. If unclear, default to false."""


async def run_formal_flags(state: PipelineState) -> PipelineState:
    """Detect formal compliance flags for the document."""

    doc_class = state.classification.doc_class if state.classification else DocClass.UNKNOWN
    text = state.ocr_text or state.embedded_text or state.docx_text or ""
    text_lower = text.lower()

    # Load applicable flags for this document class
    doc_config = get_doc_classes_config()
    class_config = doc_config.get(doc_class.value, {})
    applicable_flags = class_config.get("applicable_flags", [])

    flags = FormalFlags()

    # --- has_date: deterministic regex ---
    if "has_date" in applicable_flags:
        if needs_translation(state.detected_language):
            # Non-German/English docs may use different date formats (Persian, Arabic calendar)
            flags.has_date = "unknown"
        elif _check_blank_date_field(text_lower):
            # Form has "Ort, Datum: ____" blank -date field not filled
            flags.has_date = False
        else:
            flags.has_date = has_date_in_text(text)
    else:
        flags.has_date = "n/a"

    # --- has_apostille: text search ---
    if "has_apostille" in applicable_flags:
        flags.has_apostille = any(p in text_lower for p in APOSTILLE_PATTERNS)
    else:
        flags.has_apostille = "n/a"

    # --- is_certified_copy: text search ---
    if "is_certified_copy" in applicable_flags:
        found = any(p in text_lower for p in CERTIFIED_PATTERNS)
        if found:
            flags.is_certified_copy = True
        elif state.text_source == "ocr" and not needs_translation(state.detected_language):
            # German/English scanned docs: certified copy stamp may not have been OCR'd
            flags.is_certified_copy = "unknown"
        else:
            # Digital docs or non-German docs: False means genuinely not certified
            flags.is_certified_copy = False
    else:
        flags.is_certified_copy = "n/a"

    # --- has_signature, has_official_stamp: VLM or text-based ---
    if "has_signature" in applicable_flags or "has_official_stamp" in applicable_flags:
        if state.page_images:
            # Use VLM for signature/stamp detection on first page
            try:
                model_config = get_model("formal_flags_vision")
                messages = build_vision_message(VISION_PROMPT, [state.page_images[0]])
                result = await structured_completion(
                    model=model_config.model,
                    response_model=VisionFlagResult,
                    messages=messages,
                    temperature=0,
                    max_tokens=200,
                )
                if "has_signature" in applicable_flags:
                    if result.has_signature:
                        flags.has_signature = True
                    else:
                        # VLM says no signature -only confirm False if text also shows blank line
                        flags.has_signature = False if _check_blank_signature_line(text_lower) else "unknown"
                if "has_official_stamp" in applicable_flags:
                    flags.has_official_stamp = result.has_official_stamp
            except Exception:
                # Fallback: text-based heuristic
                if "has_signature" in applicable_flags:
                    flags.has_signature = _check_signature_text(text_lower)
                if "has_official_stamp" in applicable_flags:
                    flags.has_official_stamp = "unknown"
        else:
            # DOCX: use text-based heuristic
            if "has_signature" in applicable_flags:
                flags.has_signature = _check_signature_text(text_lower)
            if "has_official_stamp" in applicable_flags:
                flags.has_official_stamp = _check_stamp_text(text_lower)
    else:
        if "has_signature" not in applicable_flags:
            flags.has_signature = "n/a"
        if "has_official_stamp" not in applicable_flags:
            flags.has_official_stamp = "n/a"

    # --- is_original ---
    if "is_original" in applicable_flags:
        flags.is_original = "unknown"  # Hard to detect from OCR
    else:
        flags.is_original = "n/a"

    # --- is_valid_not_expired ---
    if "is_valid_not_expired" in applicable_flags:
        expiry = state.extracted_fields.get("expiry_date")
        if expiry:
            flags.is_valid_not_expired = not is_document_expired(expiry)
        else:
            flags.is_valid_not_expired = "unknown"
    else:
        flags.is_valid_not_expired = "n/a"

    # --- Compute age_days ---
    issue_date = state.metadata.issue_date
    if issue_date:
        state.age_days = compute_age_days(issue_date)

    state.formal_flags = flags
    return state


def _check_blank_date_field(text_lower: str) -> bool:
    """Return True if text has an explicit empty date field (e.g., 'Ort, Datum: ____')."""
    blank_patterns = [
        r"ort,?\s*datum\s*:\s*[_\s]{3,}",
        r"datum\s*:\s*[_\s]{3,}",
        r"date\s*:\s*[_\s]{3,}",
    ]
    return any(re.search(p, text_lower, re.MULTILINE) for p in blank_patterns)


def _check_blank_signature_line(text_lower: str) -> bool:
    """Return True if text has an explicit empty signature field (e.g., 'Unterschrift: ____')."""
    blank_patterns = [
        r"unterschrift\s*:\s*[_\s]{3,}",
        r"signature\s*:\s*[_\s]{3,}",
        r"unterschrift\s*:\s*$",
        r"signature\s*:\s*$",
    ]
    return any(re.search(p, text_lower, re.MULTILINE) for p in blank_patterns)


def _check_signature_text(text_lower: str) -> bool:
    """Heuristic: check if document text indicates a signature is present."""
    # Look for filled signature indicators
    sig_present = any(p in text_lower for p in [
        "unterschrieben", "unterzeichnet", "signed", "gez.", "signature",
    ])
    # Check for blank signature line (indicates missing signature)
    blank_sig = any(p in text_lower for p in [
        "unterschrift: _", "unterschrift:", "signature: _",
    ])
    if blank_sig and not sig_present:
        return False
    return sig_present


def _check_stamp_text(text_lower: str) -> bool | str:
    """Heuristic: check if document text indicates an official stamp."""
    stamp_indicators = [
        "dienstsiegel", "stempel", "stamp", "seal", "official stamp",
        "praxisstempel", "amtssiegel",
    ]
    if any(p in text_lower for p in stamp_indicators):
        return True
    return "unknown"
