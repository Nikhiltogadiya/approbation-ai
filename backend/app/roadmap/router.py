"""FastAPI router for the roadmap endpoint."""

from __future__ import annotations

import structlog
from fastapi import APIRouter, HTTPException

from .generator import generate_roadmap
from .schemas import RoadmapRequest, RoadmapResponse
from .summarize import summarize_roadmap

router = APIRouter()
logger = structlog.get_logger(__name__)


@router.post("/roadmap", response_model=RoadmapResponse)
async def create_roadmap(request: RoadmapRequest) -> RoadmapResponse:
    """Build a personalized roadmap. Stateless -no persistence on the server."""
    try:
        roadmap = generate_roadmap(request)
    except Exception as exc:
        logger.error("Roadmap generation failed", error=str(exc))
        raise HTTPException(status_code=500, detail=f"Roadmap generation failed: {exc}") from exc

    # Best-effort LLM intro (returns "" on failure, never raises).
    intro = await summarize_roadmap(roadmap)
    if intro:
        roadmap.notes.insert(0, intro)

    logger.info(
        "Roadmap generated",
        country=roadmap.country_code,
        bundesland=roadmap.bundesland,
        eu_status=roadmap.eu_status,
        steps=len(roadmap.steps),
        fallback=roadmap.fallback_used,
    )
    return roadmap
