"""Document upload, listing, preview, and deletion endpoints."""

from datetime import datetime, timezone
import json
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.database import db_session
from app.services.excel_service import extract_excel_workbook
from app.services.file_storage import save_upload_stream, validate_upload_metadata
from app.services.pdf_service import extract_pdf_pages

router = APIRouter(prefix="/documents", tags=["documents"])


def _serialize_document_row(row) -> dict:
    """Convert a SQLite documents row into an API-ready dictionary."""
    return {
        "id": row["id"],
        "original_filename": row["original_filename"],
        "stored_filename": row["stored_filename"],
        "file_type": row["file_type"],
        "mime_type": row["mime_type"],
        "file_size_bytes": row["file_size_bytes"],
        "sha256_hash": row["sha256_hash"],
        "processing_status": row["processing_status"],
        "page_count": row["page_count"],
        "sheet_count": row["sheet_count"],
        "warning_message": row["warning_message"],
        "error_message": row["error_message"],
        "uploaded_at": row["uploaded_at"],
        "processed_at": row["processed_at"],
    }


def _get_document_or_404(conn, document_id: int):
    row = conn.execute(
        "SELECT * FROM documents WHERE id = ?;",
        (document_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return row


@router.post("/upload", status_code=201)
async def upload_document(file: UploadFile = File(...)) -> dict:
    """Validate, store, and extract a PDF or Excel (XLSX/XLS) document."""
    meta = validate_upload_metadata(file.filename, file.content_type)
    saved = await save_upload_stream(file, meta["safe_filename"])
    storage_path: Path = saved["storage_path"]

    with db_session() as conn:
        cursor = conn.execute(
            """
            INSERT INTO documents (
                original_filename,
                stored_filename,
                storage_path,
                file_type,
                mime_type,
                file_size_bytes,
                sha256_hash,
                processing_status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                meta["safe_filename"],
                saved["stored_filename"],
                str(storage_path),
                meta["file_type"],
                meta["mime_type"],
                saved["file_size_bytes"],
                saved["sha256_hash"],
                "processing",
            ),
        )
        document_id = cursor.lastrowid

    if meta["file_type"] == "pdf":
        extraction = await run_in_threadpool(extract_pdf_pages, storage_path)
    else:
        extraction = await run_in_threadpool(
            extract_excel_workbook,
            storage_path,
            meta["file_type"],
        )

    processed_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    with db_session() as conn:
        if meta["file_type"] == "pdf":
            for page in extraction.get("pages", []):
                conn.execute(
                    """
                    INSERT INTO pdf_pages (
                        document_id, page_number, text_content,
                        char_count, image_count, has_text
                    )
                    VALUES (?, ?, ?, ?, ?, ?);
                    """,
                    (
                        document_id,
                        page["page_number"],
                        page["text_content"],
                        page["char_count"],
                        page["image_count"],
                        1 if page["has_text"] else 0,
                    ),
                )
        else:
            for sheet in extraction.get("sheets", []):
                conn.execute(
                    """
                    INSERT INTO excel_sheets (
                        document_id, sheet_index, sheet_name,
                        total_rows, total_columns, header_row_number,
                        headers_json, rows_json, truncated
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        document_id,
                        sheet["sheet_index"],
                        sheet["sheet_name"],
                        sheet["total_rows"],
                        sheet["total_columns"],
                        sheet["header_row_number"],
                        json.dumps(sheet["headers"]),
                        json.dumps(sheet["rows"]),
                        1 if sheet["truncated"] else 0,
                    ),
                )

        conn.execute(
            """
            UPDATE documents
            SET processing_status = ?,
                page_count = ?,
                sheet_count = ?,
                warning_message = ?,
                error_message = ?,
                processed_at = ?
            WHERE id = ?;
            """,
            (
                extraction["status"],
                extraction.get("page_count"),
                extraction.get("sheet_count"),
                extraction.get("warning_message"),
                extraction.get("error_message"),
                processed_at,
                document_id,
            ),
        )

        updated_row = _get_document_or_404(conn, document_id)
        return _serialize_document_row(updated_row)


@router.get("")
def list_documents() -> dict:
    """Return all uploaded documents ordered from newest to oldest."""
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM documents ORDER BY id DESC;"
        ).fetchall()
        return {
            "documents": [_serialize_document_row(row) for row in rows],
            "total": len(rows),
        }


@router.get("/{document_id}")
def get_document(document_id: int) -> dict:
    """Return metadata and processing status for a single document."""
    with db_session() as conn:
        row = _get_document_or_404(conn, document_id)
        return _serialize_document_row(row)


@router.get("/{document_id}/preview")
def get_document_preview(document_id: int) -> dict:
    """Return traceable page-by-page or sheet-by-sheet extracted content."""
    with db_session() as conn:
        doc_row = _get_document_or_404(conn, document_id)
        document = _serialize_document_row(doc_row)

        if document["file_type"] == "pdf":
            page_rows = conn.execute(
                """
                SELECT page_number, text_content, char_count, image_count, has_text
                FROM pdf_pages
                WHERE document_id = ?
                ORDER BY page_number ASC;
                """,
                (document_id,),
            ).fetchall()

            return {
                "document": document,
                "pages": [
                    {
                        "page_number": row["page_number"],
                        "text_content": row["text_content"],
                        "char_count": row["char_count"],
                        "image_count": row["image_count"],
                        "has_text": bool(row["has_text"]),
                    }
                    for row in page_rows
                ],
            }

        sheet_rows = conn.execute(
            """
            SELECT sheet_index, sheet_name, total_rows, total_columns,
                   header_row_number, headers_json, rows_json, truncated
            FROM excel_sheets
            WHERE document_id = ?
            ORDER BY sheet_index ASC;
            """,
            (document_id,),
        ).fetchall()

        return {
            "document": document,
            "sheets": [
                {
                    "sheet_index": row["sheet_index"],
                    "sheet_name": row["sheet_name"],
                    "total_rows": row["total_rows"],
                    "total_columns": row["total_columns"],
                    "header_row_number": row["header_row_number"],
                    "headers": json.loads(row["headers_json"]),
                    "rows": json.loads(row["rows_json"]),
                    "truncated": bool(row["truncated"]),
                }
                for row in sheet_rows
            ],
        }


@router.delete("/{document_id}")
def delete_document(document_id: int) -> dict:
    """Delete a document record and its stored file from disk."""
    with db_session() as conn:
        doc_row = _get_document_or_404(conn, document_id)
        storage_path_str = doc_row["storage_path"]
        conn.execute("DELETE FROM documents WHERE id = ?;", (document_id,))

    if storage_path_str:
        file_path = Path(storage_path_str)
        if file_path.exists() and file_path.is_file():
            file_path.unlink(missing_ok=True)

    return {"deleted": True, "id": document_id}
