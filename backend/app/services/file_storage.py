"""Safe filename sanitization, upload validation, and disk persistence."""

from datetime import datetime, timezone
import hashlib
from pathlib import Path
import re
from uuid import uuid4

from fastapi import HTTPException, UploadFile

from app import config

_SAFE_CHAR_RE = re.compile(r"[^A-Za-z0-9._ -]+")
_MULTI_SPACE_RE = re.compile(r"\s+")
_CHUNK_SIZE = 64 * 1024  # 64 KB


def sanitize_filename(raw_filename: str | None) -> str:
    """Strip path components and unsafe characters, keeping a valid extension."""
    if not raw_filename:
        raise HTTPException(status_code=400, detail="Missing filename.")

    cleaned = raw_filename.replace("\x00", "").strip()
    # Normalize Windows and POSIX separators so directory traversal cannot slip through.
    base_name = cleaned.replace("\\", "/").split("/")[-1].strip()
    if not base_name or base_name in {".", ".."}:
        raise HTTPException(status_code=400, detail="Invalid filename.")

    path_obj = Path(base_name)
    ext = path_obj.suffix.lower()
    stem = path_obj.stem

    stem = _SAFE_CHAR_RE.sub("_", stem)
    stem = _MULTI_SPACE_RE.sub(" ", stem).strip(" ._")
    if not stem or stem in {".", ".."}:
        raise HTTPException(
            status_code=400,
            detail="Filename does not contain any valid characters.",
        )

    if len(stem) > 100:
        stem = stem[:100].rstrip(" ._")

    return f"{stem}{ext}"


def validate_upload_metadata(raw_filename: str | None, content_type: str | None) -> dict:
    """Validate file extension and MIME type against allowed document formats."""
    safe_name = sanitize_filename(raw_filename)
    ext = Path(safe_name).suffix.lower()

    rule = config.ALLOWED_FILE_TYPES.get(ext)
    if rule is None:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported file extension '{ext or '(none)'}'. "
                "Only .pdf, .xlsx, and .xls files are accepted."
            ),
        )

    normalized_mime = (content_type or "").split(";")[0].strip().lower()
    if normalized_mime not in rule["mime_types"]:
        expected = ", ".join(sorted(rule["mime_types"]))
        raise HTTPException(
            status_code=415,
            detail=(
                f"Invalid MIME type '{normalized_mime or 'missing'}' for '{ext}' file. "
                f"Expected: {expected}."
            ),
        )

    return {
        "safe_filename": safe_name,
        "extension": ext,
        "file_type": rule["file_type"],
        "mime_type": normalized_mime,
    }


async def save_upload_stream(
    upload_file: UploadFile,
    safe_filename: str,
) -> dict:
    """Stream upload to backend/uploads with collision prevention and 25 MB limit."""
    upload_root = config.UPLOAD_DIR.resolve()
    upload_root.mkdir(parents=True, exist_ok=True)

    path_obj = Path(safe_filename)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    unique_suffix = uuid4().hex[:8]
    stored_filename = f"{path_obj.stem}_{timestamp}_{unique_suffix}{path_obj.suffix.lower()}"

    target_path = (upload_root / stored_filename).resolve()
    if target_path.parent != upload_root:
        raise HTTPException(status_code=400, detail="Unsafe upload destination path.")

    total_bytes = 0
    sha256 = hashlib.sha256()

    try:
        with target_path.open("wb") as out_file:
            while True:
                chunk = await upload_file.read(_CHUNK_SIZE)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > config.MAX_UPLOAD_SIZE_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail=(
                            "File exceeds the maximum allowed size of "
                            f"{config.MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)} MB."
                        ),
                    )
                sha256.update(chunk)
                out_file.write(chunk)

        if total_bytes == 0:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    except Exception:
        if target_path.exists():
            target_path.unlink(missing_ok=True)
        raise
    finally:
        await upload_file.close()

    return {
        "stored_filename": stored_filename,
        "storage_path": target_path,
        "file_size_bytes": total_bytes,
        "sha256_hash": sha256.hexdigest(),
    }
