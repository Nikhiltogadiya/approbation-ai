"""Stage 1 -Ingest: Accept PDF/PNG/JPG/DOCX, detect type, render pages.

Accepts a file path, detects MIME type, and produces:
- Raw bytes for storage
- Page images as PIL Images at 300 DPI (for OCR/vision stages)
- Embedded text from digital PDFs (to skip OCR when possible)
- DOCX full text extraction (digital text, no OCR needed)

Time budget: ~0.5s
"""

import io
from pathlib import Path

import magic
import pypdfium2 as pdfium
from docx import Document as DocxDocument
from PIL import Image

from ..schemas.pipeline_state import PipelineState

# Supported MIME types
SUPPORTED_MIMES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/jpg",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}

# Rendering DPI for scanned document OCR
RENDER_DPI = 300


async def run_ingest(state: PipelineState) -> PipelineState:
    """Ingest a document file: detect type, render pages, extract text."""
    file_path = Path(state.file_path)
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    # Read raw bytes
    raw_bytes = file_path.read_bytes()
    state.raw_bytes = raw_bytes
    state.file_name = file_path.name

    # Detect MIME type (python-magic detects DOCX as application/zip)
    mime_type = magic.from_buffer(raw_bytes, mime=True)

    # DOCX is a ZIP file internally -check extension to disambiguate
    if mime_type in ("application/zip", "application/octet-stream") and file_path.suffix.lower() == ".docx":
        mime_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    state.mime_type = mime_type

    if mime_type not in SUPPORTED_MIMES:
        raise ValueError(f"Unsupported file type: {mime_type} for {file_path.name}")

    # Route by file type
    if mime_type == "application/pdf":
        state = _ingest_pdf(state, raw_bytes)
    elif mime_type.startswith("image/"):
        state = _ingest_image(state, raw_bytes)
    elif "wordprocessingml" in mime_type:
        state = _ingest_docx(state, raw_bytes)

    return state


def _ingest_pdf(state: PipelineState, raw_bytes: bytes) -> PipelineState:
    """Render PDF pages to images and extract embedded text."""
    pdf = pdfium.PdfDocument(raw_bytes)
    state.page_count = len(pdf)

    page_images = []
    embedded_texts = []

    for i in range(len(pdf)):
        page = pdf[i]

        # Render page to PIL Image at 300 DPI
        bitmap = page.render(scale=RENDER_DPI / 72)
        pil_image = bitmap.to_pil()
        page_images.append(pil_image)

        # Try to extract embedded text (for digital PDFs)
        textpage = page.get_textpage()
        text = textpage.get_text_bounded()
        embedded_texts.append(text)

    state.page_images = page_images

    # Combine embedded text from all pages
    full_embedded = "\n\n".join(embedded_texts).strip()
    state.embedded_text = full_embedded

    # Mark as digital if substantial text is embedded (>100 chars/page average)
    if full_embedded and len(full_embedded) / max(state.page_count, 1) > 100:
        state.is_digital = True
        state.text_source = "embedded"

    return state


def _ingest_image(state: PipelineState, raw_bytes: bytes) -> PipelineState:
    """Handle direct image input (PNG/JPG)."""
    image = Image.open(io.BytesIO(raw_bytes))
    if image.mode != "RGB":
        image = image.convert("RGB")

    state.page_images = [image]
    state.page_count = 1
    state.is_digital = False

    return state


def _ingest_docx(state: PipelineState, raw_bytes: bytes) -> PipelineState:
    """Extract full text from DOCX and render a placeholder image."""
    doc = DocxDocument(io.BytesIO(raw_bytes))
    state.is_docx = True

    # Extract all paragraph text
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    full_text = "\n".join(paragraphs)
    state.docx_text = full_text
    state.embedded_text = full_text
    state.is_digital = True
    state.text_source = "docx"
    state.page_count = 1

    # Also extract text from tables
    table_texts = []
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
            if row_text:
                table_texts.append(row_text)

    if table_texts:
        state.docx_text += "\n\n--- Tables ---\n" + "\n".join(table_texts)
        state.embedded_text = state.docx_text

    # No page images for DOCX -OCR stage will skip since is_digital=True
    state.page_images = []

    return state
