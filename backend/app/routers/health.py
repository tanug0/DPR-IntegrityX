"""Health-check endpoint verifying API, SQLite, and parser dependencies."""

from fastapi import APIRouter, HTTPException

from app.config import APP_NAME
from app.database import check_db_connection

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict:
    """Return service health, SQLite status, and available document engines."""
    try:
        db_ok = check_db_connection()
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Database health check failed: {exc}",
        ) from exc

    if not db_ok:
        raise HTTPException(status_code=503, detail="Database health check returned false.")

    import openpyxl
    import pandas
    import pymupdf

    return {
        "status": "ok",
        "service": APP_NAME,
        "database": "connected",
        "engines": {
            "pdf": f"pymupdf {pymupdf.__doc__.splitlines()[0] if pymupdf.__doc__ else 'installed'}".strip(),
            "pandas": pandas.__version__,
            "openpyxl": openpyxl.__version__,
        },
    }
