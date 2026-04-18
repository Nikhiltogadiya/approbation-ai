"""Status endpoint: GET /api/status/{job_id} -poll results."""

import json
from pathlib import Path

from fastapi import APIRouter, HTTPException

from ..config import get_settings
from ..schemas.api_models import StatusResponse
from ..schemas.base import DocumentResult

router = APIRouter()


@router.get("/status/{job_id}", response_model=StatusResponse)
async def get_status(job_id: str):
    """Get processing status and results for a job."""
    settings = get_settings()
    job_dir = Path(settings.storage_dir) / job_id

    if not job_dir.exists():
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    # Check document statuses
    meta_files = list(job_dir.glob("*.meta.json"))
    documents = []
    overall_status = "completed"
    error = None

    for meta_path in meta_files:
        meta = json.loads(meta_path.read_text())
        doc_id = meta["doc_id"]

        if meta["status"] == "failed":
            overall_status = "failed"
            error = meta.get("error", "Unknown error")
        elif meta["status"] == "uploaded":
            overall_status = "processing"

        # Load result if available
        result_path = job_dir / f"{doc_id}.result.json"
        if result_path.exists():
            result = DocumentResult.model_validate_json(result_path.read_text())
            documents.append(result)

    return StatusResponse(
        job_id=job_id,
        status=overall_status,
        documents=documents,
        error=error,
    )
