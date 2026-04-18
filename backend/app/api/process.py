"""Process endpoint: POST /api/process/{job_id} -trigger pipeline."""

import json
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException

from ..config import get_settings
from ..pipeline.orchestrator import process_document
from ..schemas.api_models import ProcessRequest, ProcessResponse
from ..schemas.base import DocClass

router = APIRouter()


@router.post("/process/{job_id}", response_model=ProcessResponse)
async def process_job(
    job_id: str,
    request: ProcessRequest = ProcessRequest(),
    background_tasks: BackgroundTasks = None,
):
    """Trigger pipeline processing for all documents in a job."""
    settings = get_settings()
    job_dir = Path(settings.storage_dir) / job_id

    if not job_dir.exists():
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    # Find all document metadata files
    meta_files = list(job_dir.glob("*.meta.json"))
    if not meta_files:
        raise HTTPException(status_code=404, detail=f"No documents found in job {job_id}")

    # Process each document
    for meta_path in meta_files:
        meta = json.loads(meta_path.read_text())
        doc_id = meta["doc_id"]
        file_path = meta["file_path"]
        slot_class = DocClass(meta["slot_class"]) if meta.get("slot_class") else None
        bundesland_hint = meta.get("bundesland_hint")

        try:
            result = await process_document(
                file_path=file_path,
                slot_class=slot_class,
                bundesland_hint=bundesland_hint,
                reference_date=request.reference_date,
                job_id=job_id,
                doc_id=doc_id,
            )

            # Save result
            result_path = job_dir / f"{doc_id}.result.json"
            result_path.write_text(result.model_dump_json(indent=2))

            # Update metadata
            meta["status"] = "completed"
            meta_path.write_text(json.dumps(meta, indent=2))

        except Exception as e:
            meta["status"] = "failed"
            meta["error"] = str(e)
            meta_path.write_text(json.dumps(meta, indent=2))

    return ProcessResponse(job_id=job_id, status="completed")
