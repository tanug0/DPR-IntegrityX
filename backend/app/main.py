"""FastAPI application entry point for DPR IntegrityX."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import APP_NAME, CORS_ORIGINS
from app.database import init_db
from app.routers.documents import router as documents_router
from app.routers.findings import router as findings_router
from app.routers.health import router as health_router
from app.routers.reports import router as reports_router
from app.routers.validation import router as validation_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite schema when the API starts."""
    init_db()
    yield


app = FastAPI(
    title=APP_NAME,
    description="Evidence-linked highway DPR validation and audit backend.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router, prefix="/api")
app.include_router(documents_router, prefix="/api")
app.include_router(validation_router, prefix="/api")
app.include_router(findings_router, prefix="/api")
app.include_router(reports_router, prefix="/api")


@app.get("/")
def root() -> dict:
    """Basic root endpoint pointing callers to health and API docs."""
    return {
        "service": APP_NAME,
        "health_endpoint": "/api/health",
        "docs_endpoint": "/docs",
    }
