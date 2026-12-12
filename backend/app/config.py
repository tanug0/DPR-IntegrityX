"""Application configuration loaded from environment variables with safe defaults."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "dpr_integrityx.db"
DEFAULT_UPLOAD_DIR = BASE_DIR / "uploads"

APP_NAME = os.getenv("APP_NAME", "DPR IntegrityX API")
DATABASE_PATH = Path(os.getenv("DATABASE_PATH", str(DEFAULT_DB_PATH)))
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(DEFAULT_UPLOAD_DIR)))

MAX_UPLOAD_SIZE_BYTES = 25 * 1024 * 1024  # 25 MB

ALLOWED_FILE_TYPES = {
    ".pdf": {
        "file_type": "pdf",
        "mime_types": {"application/pdf"},
    },
    ".xlsx": {
        "file_type": "xlsx",
        "mime_types": {
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        },
    },
    ".xls": {
        "file_type": "xls",
        "mime_types": {
            "application/vnd.ms-excel",
        },
    },
}

_raw_origins = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)
CORS_ORIGINS = [origin.strip() for origin in _raw_origins.split(",") if origin.strip()]

DEFAULT_VALIDATION_TOLERANCES = {
    "chainage_tolerance_m": 5.0,
    "chainage_match_window_m": 25.0,
    "length_tolerance_m": 0.5,
    "width_tolerance_m": 0.1,
}
