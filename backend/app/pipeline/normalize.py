"""Stage 2 -Normalize: Preprocess page images for OCR.

For digital PDFs/DOCX with embedded text: skip preprocessing entirely.
For scanned images: apply OpenCV pipeline (grayscale → deskew → denoise).

This separation avoids wasting compute on documents that already have
clean digital text, and boosts OCR accuracy on degraded scans.

Time budget: ~0.5s
"""

from ..schemas.pipeline_state import PipelineState
from ..utils.preprocessing import preprocess_for_ocr


async def run_normalize(state: PipelineState) -> PipelineState:
    """Normalize page images for OCR, or skip if digital text exists."""

    if state.is_digital:
        # Digital PDF or DOCX -text already extracted in ingest stage
        # No image preprocessing needed, OCR will be skipped
        state.normalized_images = state.page_images
        return state

    # Scanned document -apply OpenCV preprocessing to each page
    normalized = []
    for page_image in state.page_images:
        processed = preprocess_for_ocr(page_image)
        normalized.append(processed)

    state.normalized_images = normalized
    return state
