"""FastAPI endpoints for the submission kit.

Three endpoints, all stateless:
  POST /api/submission/anschreiben       -> AnschreibenResponse (HTML + text)
  POST /api/submission/checklist         -> ChecklistResponse (HTML + items)
  POST /api/submission/antrag            -> raw PDF bytes (filled)
  GET  /api/submission/antrag/available  -> AntragAvailabilityResponse per Bundesland

Nothing is persisted. Each response is built from the request payload and
returned. The frontend owns display, warnings, and print-to-PDF.
"""

from __future__ import annotations

import structlog
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from .anschreiben import render_anschreiben
from .checklist import build_checklist
from .form_filler import fill_antrag, list_filled_fields
from .schemas import (
    AnschreibenRequest,
    AnschreibenResponse,
    AntragAvailabilityResponse,
    AntragFillRequest,
    ChecklistRequest,
    ChecklistResponse,
)
from .templates import fallback_form_url, form_path_for

router = APIRouter()
logger = structlog.get_logger(__name__)


@router.post("/submission/anschreiben", response_model=AnschreibenResponse)
async def anschreiben_endpoint(request: AnschreibenRequest) -> AnschreibenResponse:
    """Render the Anschreiben as HTML + plain text with warnings attached."""
    try:
        return render_anschreiben(request)
    except Exception as exc:
        logger.error("Anschreiben rendering failed", error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/submission/checklist", response_model=ChecklistResponse)
async def checklist_endpoint(request: ChecklistRequest) -> ChecklistResponse:
    try:
        return build_checklist(request)
    except Exception as exc:
        logger.error("Checklist build failed", error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/submission/antrag/available", response_model=AntragAvailabilityResponse)
async def antrag_available(
    bundesland: str = Query(..., description="Two-letter Bundesland code", min_length=2, max_length=2),
) -> AntragAvailabilityResponse:
    """Probe whether we can fill an Antrag PDF for this Bundesland."""
    code = bundesland.upper()
    path = form_path_for(code)
    if not path:
        url = fallback_form_url(code)
        return AntragAvailabilityResponse(
            bundesland=code,
            form_available=False,
            reason=(
                f"No fillable PDF for Bundesland {code}. "
                "Download the official blank form from the authority's website."
            ),
            fallback_url=url,
        )

    try:
        import pypdf
        reader = pypdf.PdfReader(str(path))
        fields = reader.get_fields() or {}
        return AntragAvailabilityResponse(
            bundesland=code,
            form_available=True,
            field_count=len(fields),
        )
    except Exception as exc:
        logger.error("Antrag probe failed", error=str(exc), bundesland=code)
        return AntragAvailabilityResponse(
            bundesland=code,
            form_available=False,
            reason=f"Form present but could not be read: {exc}",
        )


@router.post("/submission/antrag")
async def fill_antrag_endpoint(request: AntragFillRequest) -> Response:
    """Fill the Antrag PDF and return raw PDF bytes as an attachment."""
    try:
        pdf_bytes = fill_antrag(request.applicant)
    except ValueError as exc:
        # Missing form for this Bundesland -> 404.
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        logger.error("Antrag PDF fill failed", error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    code = request.applicant.bundesland.upper()
    filename = f"antrag_{code.lower()}_filled.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


@router.post("/submission/antrag/preview")
async def antrag_preview(request: AntragFillRequest) -> dict:
    """Return the field-name → value map that the filler WOULD write.

    Used by the frontend to render a read-only preview so the user can verify
    what's going into the PDF before committing to the download.
    """
    code = request.applicant.bundesland.upper()
    path = form_path_for(code)
    return {
        "bundesland": code,
        "form_available": path is not None,
        "values": list_filled_fields(request.applicant),
    }
