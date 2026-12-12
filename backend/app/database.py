"""SQLite database connection, initialization, and schema migration helpers."""

import sqlite3
from contextlib import contextmanager

from app import config


def get_connection() -> sqlite3.Connection:
    """Open a SQLite connection configured with Row factory and foreign keys."""
    config.DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.DATABASE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def db_session():
    """Context manager that commits on success and always closes the connection."""
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _migrate_legacy_documents_table(conn: sqlite3.Connection) -> None:
    """Upgrade the initial scaffold `documents` table if legacy columns exist."""
    columns = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(documents);").fetchall()
    }
    if not columns:
        return

    if "filename" in columns and "original_filename" not in columns:
        row_count = conn.execute("SELECT COUNT(*) AS cnt FROM documents;").fetchone()["cnt"]
        if row_count == 0:
            conn.execute("DROP TABLE documents;")
            return

        conn.execute(
            """
            CREATE TABLE documents_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                original_filename TEXT NOT NULL,
                stored_filename TEXT NOT NULL UNIQUE,
                storage_path TEXT NOT NULL,
                file_type TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                file_size_bytes INTEGER NOT NULL,
                sha256_hash TEXT,
                processing_status TEXT NOT NULL,
                page_count INTEGER,
                sheet_count INTEGER,
                warning_message TEXT,
                error_message TEXT,
                uploaded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                processed_at TEXT
            );
            """
        )
        conn.execute(
            """
            INSERT INTO documents_new (
                id, original_filename, stored_filename, storage_path,
                file_type, mime_type, file_size_bytes, processing_status, uploaded_at
            )
            SELECT
                id,
                filename,
                printf('legacy_%d_%s', id, filename),
                '',
                file_type,
                'application/octet-stream',
                file_size_bytes,
                'uploaded',
                uploaded_at
            FROM documents;
            """
        )
        conn.execute("DROP TABLE documents;")
        conn.execute("ALTER TABLE documents_new RENAME TO documents;")


def init_db() -> None:
    """Create and migrate application tables if needed."""
    with db_session() as conn:
        _migrate_legacy_documents_table(conn)

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                original_filename TEXT NOT NULL,
                stored_filename TEXT NOT NULL UNIQUE,
                storage_path TEXT NOT NULL,
                file_type TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                file_size_bytes INTEGER NOT NULL,
                sha256_hash TEXT,
                processing_status TEXT NOT NULL,
                page_count INTEGER,
                sheet_count INTEGER,
                warning_message TEXT,
                error_message TEXT,
                uploaded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                processed_at TEXT
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS pdf_pages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                page_number INTEGER NOT NULL,
                text_content TEXT NOT NULL,
                char_count INTEGER NOT NULL,
                image_count INTEGER NOT NULL DEFAULT 0,
                has_text INTEGER NOT NULL
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS excel_sheets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                sheet_index INTEGER NOT NULL,
                sheet_name TEXT NOT NULL,
                total_rows INTEGER NOT NULL,
                total_columns INTEGER NOT NULL,
                header_row_number INTEGER,
                headers_json TEXT NOT NULL,
                rows_json TEXT NOT NULL,
                truncated INTEGER NOT NULL DEFAULT 0
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS validation_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pdf_document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                excel_document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                pdf_filename TEXT NOT NULL,
                excel_filename TEXT NOT NULL,
                status TEXT NOT NULL,
                tolerances_json TEXT NOT NULL,
                pdf_records_count INTEGER NOT NULL DEFAULT 0,
                excel_records_count INTEGER NOT NULL DEFAULT 0,
                matched_count INTEGER NOT NULL DEFAULT 0,
                ambiguous_count INTEGER NOT NULL DEFAULT 0,
                missing_count INTEGER NOT NULL DEFAULT 0,
                findings_count INTEGER NOT NULL DEFAULT 0,
                confirmed_conflicts_count INTEGER NOT NULL DEFAULT 0,
                uncertain_findings_count INTEGER NOT NULL DEFAULT 0,
                matched_structures_json TEXT NOT NULL DEFAULT '[]',
                error_message TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS validation_findings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL REFERENCES validation_runs(id) ON DELETE CASCADE,
                finding_code TEXT NOT NULL,
                structure_id TEXT NOT NULL,
                parameter TEXT NOT NULL,
                pdf_value TEXT,
                excel_value TEXT,
                pdf_source_json TEXT,
                excel_source_json TEXT,
                rule TEXT NOT NULL,
                finding_category TEXT NOT NULL,
                severity TEXT NOT NULL,
                confidence TEXT NOT NULL,
                explanation TEXT NOT NULL,
                suggested_action TEXT NOT NULL,
                review_status TEXT NOT NULL DEFAULT 'open',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )


def check_db_connection() -> bool:
    """Verify SQLite connectivity by executing a lightweight query."""
    with db_session() as conn:
        row = conn.execute("SELECT 1 AS ok;").fetchone()
        return row is not None and row["ok"] == 1
