"""Request/response models for the FastAPI REST API."""

from pydantic import BaseModel, Field

from .base import BundleResult, DocClass, DocumentResult, TrafficLight


class UploadRequest(BaseModel):
    """Metadata sent alongside file upload."""

    slot_class: DocClass | None = None
    bundesland_hint: str | None = None


class UploadResponse(BaseModel):
    """Response after uploading a document."""

    job_id: str
    doc_id: str
    file_name: str
    slot_class: DocClass | None = None
    status: str = "uploaded"


class ProcessRequest(BaseModel):
    """Request to trigger pipeline processing."""

    reference_date: str = "2026-04-16"


class ProcessResponse(BaseModel):
    """Response after triggering processing."""

    job_id: str
    status: str = "processing"


class StatusResponse(BaseModel):
    """Response for polling job status."""

    job_id: str
    status: str  # "processing", "completed", "failed"
    documents: list[DocumentResult] = Field(default_factory=list)
    error: str | None = None


class BundleResponse(BaseModel):
    """Response for cross-document validation results."""

    job_id: str
    bundle: BundleResult


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = "ok"
    version: str = "0.1.0"
