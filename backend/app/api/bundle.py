"""Bundle endpoint: GET /api/bundle/{job_id} -cross-document validation results."""

import json
from pathlib import Path

from fastapi import APIRouter, HTTPException

from ..config import get_settings
from ..pipeline.cross_doc import run_cross_doc
from ..schemas.api_models import BundleResponse
from ..schemas.base import DocumentResult

router = APIRouter()


@router.get("/bundle/{job_id}", response_model=BundleResponse)
async def get_bundle(job_id: str):
    """Run cross-document validation and return bundle results."""
    settings = get_settings()
    job_dir = Path(settings.storage_dir) / job_id

    if not job_dir.exists():
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    # Load all completed results
    documents = []
    result_files = list(job_dir.glob("*.result.json"))

    for result_path in result_files:
        result = DocumentResult.model_validate_json(result_path.read_text())
        documents.append(result)

    if not documents:
        raise HTTPException(status_code=404, detail=f"No processed documents in job {job_id}")

    # Run cross-document validation
    bundle = await run_cross_doc(documents)

    return BundleResponse(job_id=job_id, bundle=bundle)
