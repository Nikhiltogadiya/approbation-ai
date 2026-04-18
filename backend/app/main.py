"""FastAPI application entry point for KI-Check."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .schemas.api_models import HealthResponse

app = FastAPI(
    title="KI-Check",
    description="AI pipeline for German medical licensing document verification",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse)
async def health_check():
    return HealthResponse()


# API routes
from .api import upload, process, status, bundle
from .chat import router as chat_router
from .roadmap import router as roadmap_router
from .submission import router as submission_router

app.include_router(upload.router, prefix="/api", tags=["upload"])
app.include_router(process.router, prefix="/api", tags=["process"])
app.include_router(status.router, prefix="/api", tags=["status"])
app.include_router(bundle.router, prefix="/api", tags=["bundle"])
app.include_router(chat_router.router, prefix="/api", tags=["chat"])
app.include_router(roadmap_router.router, prefix="/api", tags=["roadmap"])
app.include_router(submission_router.router, prefix="/api", tags=["submission"])
