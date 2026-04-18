"""Upload endpoint: POST /api/upload -file upload with slot assignment."""

import os
import uuid
from pathlib import Path

from fastapi import APIRouter, File, Form, UploadFile

from ..config import get_settings
from ..schemas.api_models import UploadResponse
from ..schemas.base import DocClass

router = APIRouter()


@router.post("/upload", response_model=UploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    slot_class: str | None = Form(None),
    bundesland_hint: str | None = Form(None),
):
    """Upload a document file for processing."""
    settings = get_settings()
    job_id = str(uuid.uuid4())[:8]
    doc_id = str(uuid.uuid4())[:8]

    # Create storage directory
    job_dir = Path(settings.storage_dir) / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    # Save uploaded file
    file_path = job_dir / file.filename
    content = await file.read()
    file_path.write_bytes(content)

    # Save metadata
    import json
    meta = {
        "doc_id": doc_id,
        "file_name": file.filename,
        "file_path": str(file_path),
        "slot_class": slot_class,
        "bundesland_hint": bundesland_hint,
        "status": "uploaded",
    }
    meta_path = job_dir / f"{doc_id}.meta.json"
    meta_path.write_text(json.dumps(meta, indent=2))

    parsed_slot = None
    if slot_class:
        try:
            parsed_slot = DocClass(slot_class)
        except ValueError:
            parsed_slot = None

    return UploadResponse(
        job_id=job_id,
        doc_id=doc_id,
        file_name=file.filename,
        slot_class=parsed_slot,
    )
