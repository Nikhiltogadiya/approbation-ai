"""Stage 3 -OCR/Layout: Extract text from scanned documents.

For digital PDFs/DOCX: use the already-extracted embedded text (free, instant).
For scanned images: use GPT-4.1 mini as a VLM -send page images with a
structured prompt requesting raw text extraction.

Also runs language detection on extracted text using fastText lid218e.

Time budget: 2-4s
"""

from ..llm.client import build_vision_message, raw_completion
from ..llm.model_registry import get_model
from ..schemas.pipeline_state import PipelineState
from ..utils.language import detect_language

OCR_PROMPT = """You are an expert OCR system. Extract ALL text from this document image exactly as it appears.

Rules:
- Preserve the original language (German, English, Farsi, Arabic, etc.)
- Maintain paragraph structure with line breaks
- Include all headers, footers, stamps, and handwritten text if readable
- For tables, use pipe-separated format (column1 | column2 | column3)
- For form fields, include both label and value: "Label: Value"
- If text is partially illegible, include what you can read with [?] for uncertain parts
- Do NOT translate or interpret -just extract raw text
- Do NOT add any commentary or formatting beyond what's in the document

Output only the extracted text, nothing else."""


async def run_ocr(state: PipelineState) -> PipelineState:
    """Extract text from document, either from embedded text or via VLM OCR."""

    if state.is_digital and state.embedded_text:
        # Digital document -text already extracted during ingest
        state.ocr_text = state.embedded_text
        state.ocr_confidence = 1.0

        # Run language detection on the extracted text
        state.detected_language = detect_language(state.ocr_text)
        return state

    # Scanned document -need VLM OCR
    if not state.normalized_images and not state.page_images:
        state.ocr_text = ""
        state.ocr_confidence = 0.0
        return state

    images = state.normalized_images or state.page_images
    model_config = get_model("ocr")

    # OCR all pages concurrently to stay within 30s SLA
    import asyncio as _asyncio

    async def _ocr_page(page_image):
        messages = build_vision_message(OCR_PROMPT, [page_image])
        text = await raw_completion(
            model=model_config.model,
            messages=messages,
            temperature=model_config.temperature,
            max_tokens=model_config.max_tokens,
        )
        return text.strip()

    page_texts = await _asyncio.gather(*[_ocr_page(img) for img in images])

    full_text = "\n\n--- Page Break ---\n\n".join(page_texts)
    state.ocr_text = full_text
    state.text_source = "ocr"

    # Estimate OCR confidence based on text quality
    if full_text:
        # Simple heuristic: ratio of readable characters to total
        readable = sum(1 for c in full_text if c.isalnum() or c.isspace())
        total = len(full_text)
        state.ocr_confidence = min(readable / max(total, 1), 1.0)
    else:
        state.ocr_confidence = 0.0

    # Run language detection
    state.detected_language = detect_language(full_text)

    return state
