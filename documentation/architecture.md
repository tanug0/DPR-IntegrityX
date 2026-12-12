# Technical Architecture — DPR IntegrityX

## 1. Architecture & Module Responsibilities

DPR IntegrityX uses a modular two-tier local web architecture backed by SQLite:

### Backend (`backend/app/`)
- `main.py` — FastAPI entry point, lifespan DB bootstrap (`init_db()`), CORS configuration, and `/api` router registration (`health`, `documents`, `validation`, `findings`, `reports`).
- `config.py` — Environment-backed settings (`DATABASE_PATH`, `UPLOAD_DIR`, `MAX_UPLOAD_SIZE_BYTES = 25 MB`, `ALLOWED_FILE_TYPES`, `DEFAULT_VALIDATION_TOLERANCES`, `CORS_ORIGINS`).
- `database.py` — SQLite connection factory (`PRAGMA foreign_keys = ON`, `sqlite3.Row`), context-managed transactions (`db_session()`), schema creation, and legacy table migration.
- `services/file_storage.py` — Filename sanitization (directory traversal removal, safe character filtering), extension + MIME type validation, collision-safe filename generation (`<stem>_<utc_ts>_<hex8><ext>`), SHA-256 hashing, and 25 MB streaming size enforcement.
- `services/pdf_service.py` — Page-by-page PDF text extraction via PyMuPDF (`pymupdf`), honest detection of encrypted/corrupt PDFs (`failed`) and image-only/blank PDFs (`scanned_no_text`).
- `services/excel_service.py` — Multi-sheet workbook inspection via Pandas (`openpyxl` for `.xlsx`, `xlrd` for `.xls`), preserving 1-based Excel row numbers, column letters, and cell references (`sheet`, `row_number`, `cell_ref`), capped at 500 preview rows per sheet with `truncated` flags.
- `services/normalizer.py` — Deterministic normalization for Structure IDs, canonical Structure Types, highway chainages (`km+m`, `km`, `m`), linear dimensions (`m`, `km`, `cm`, `mm`), span counts, and span arrangements (`N x L`, multi-segment `+`, and `N x W x H` culvert ventways). Missing units are never assumed.
- `services/structure_extractor.py` — Extracts normalized structure records with source evidence from `pdf_pages` / PyMuPDF `find_tables()` and from `excel_sheets` (scanning for the true header row and column-header units).
- `services/validation_engine.py` — Conservative matching (`structure_id` primary, `chainage_and_attributes` secondary), ambiguity flagging (duplicate IDs or multi-candidate chainage overlaps), and rule checks across chainage, structure type, length, span count, span arrangement, width, and missing records.
- `services/report_service.py` — Builds report context from SQLite (including source document/file availability checks), generates UTF-8 BOM CSV exports, and renders branded multi-page A4 PDF audit reports with `Page X of Y` footers via `pymupdf.Story`.

### Frontend (`frontend/src/`)
- `App.jsx` & `components/Layout.jsx`, `components/Sidebar.jsx` — Responsive shell with desktop sidebar, mobile drawer, and `print:hidden` print support.
- `api/` — `documentsApi.js` (`XMLHttpRequest` progress upload, listing, preview, delete), `validationApi.js` (defaults, run, runs history, findings, review-status updates), `reportsApi.js` (PDF/CSV blob downloads).
- `components/` — `DocumentUploadDropzone.jsx`, `DocumentPreviewPanel.jsx`, `EvidenceModal.jsx`, `FindingBadges.jsx`.
- `pages/` — `DashboardPage.jsx`, `DocumentsPage.jsx`, `ValidationPage.jsx`, `FindingsPage.jsx`, `ReportsPage.jsx`.

---

## 2. Database Design & Persistence (`SQLite`)

Five relational tables with foreign-key cascading (`ON DELETE CASCADE`):

1. `documents` — Document metadata (`id`, `original_filename`, `stored_filename` UNIQUE, `storage_path`, `file_type`, `mime_type`, `file_size_bytes`, `sha256_hash`, `processing_status`, `page_count`, `sheet_count`, `warning_message`, `error_message`, `uploaded_at`, `processed_at`).
2. `pdf_pages` — Per-page extracted PDF text (`document_id`, `page_number`, `text_content`, `char_count`, `image_count`, `has_text`).
3. `excel_sheets` — Per-sheet extracted Excel structure (`document_id`, `sheet_index`, `sheet_name`, `total_rows`, `total_columns`, `header_row_number`, `headers_json`, `rows_json`, `truncated`).
4. `validation_runs` — Persisted validation executions (`pdf_document_id`, `excel_document_id`, `pdf_filename`, `excel_filename`, `status`, `tolerances_json`, summary counters, `matched_structures_json`, `created_at`).
5. `validation_findings` — Individual findings (`run_id`, `finding_code`, `structure_id`, `parameter`, `pdf_value`, `excel_value`, `pdf_source_json`, `excel_source_json`, `rule`, `finding_category`, `severity`, `confidence`, `explanation`, `suggested_action`, `review_status`, `created_at`).

---

## 3. Extraction, Normalization & Matching Pipeline

1. **Ingestion:** `POST /api/documents/upload` validates metadata, streams to `backend/uploads/`, runs PyMuPDF or Pandas/openpyxl extraction in a threadpool, and persists extracted content in SQLite.
2. **Structure Extraction:**
   - **PDF:** Combines PyMuPDF bordered-table detection (`find_tables()`) with page-text key-value block parsing and delimited table parsing, deduplicating overlapping extractions on the same page.
   - **Excel:** Scans rows to identify the structure header row (supporting banner rows above headers), extracts explicit units from headers (e.g., `Width (m)`), skips summary/total rows, and retains exact cell references.
3. **Normalization:** Preserves raw strings alongside normalized meter values (`normalized_m`). If neither the value nor the header declares a unit, `unit_known` is `False` and `normalized_m` stays `None`.
4. **Matching:**
   - 1-to-1 normalized `structure_id` matches (`high` confidence).
   - Multi-record duplicate `structure_id` groups are flagged as `ambiguous_match` (`low` confidence) without forcing a pair.
   - Remaining records without conflicting explicit IDs are paired on chainage within `chainage_match_window_m` (`medium` confidence); multi-candidate overlaps are flagged as `AMBIGUOUS_CHAINAGE_MATCH`.
   - Unpaired records emit `CHECK_MISSING_IN_SCHEDULE` or `CHECK_MISSING_IN_REPORT`.

---

## 4. Validation Engine & Review Workflow

- **Comparison Rules:** Evaluates `chainage`, `structure_type`, `length`, `span_count`, `span_arrangement`, `width`, and `record_presence` using configurable tolerances (`chainage_tolerance_m = 5.0`, `chainage_match_window_m = 25.0`, `length_tolerance_m = 0.5`, `width_tolerance_m = 0.1`).
- **Finding Categories:** Separates `confirmed_conflict` (explicitly conflicting normalized values exceeding tolerance) from `uncertain_extraction` (missing units, generic-vs-specific type), `ambiguous_match`, `missing_record`, and `missing_attribute`.
- **Severities & Review Status:** Findings carry `high` / `medium` / `low` severity, `high` / `medium` / `low` confidence, and mutable `review_status` (`open`, `acknowledged`, `resolved`, `dismissed`) persisted via `PATCH /api/findings/{finding_id}`.

---

## 5. PDF & CSV Report Generation

- `GET /api/reports/runs/{run_id}/pdf` renders an HTML/CSS audit report template through `pymupdf.Story` + `DocumentWriter` onto A4 pages, then post-stamps running header lines and `Page X of Y` footers. Finding cards use `break-inside: avoid` wrappers to prevent mid-card page splits.
- `GET /api/reports/runs/{run_id}/csv` exports all findings for the run as UTF-8 BOM CSV (`run_id`, `finding_id`, `structure_id`, `parameter`, `rule`, `category`, `severity`, `confidence`, `review_status`, `pdf_value`, `pdf_page`, `pdf_excerpt`, `excel_value`, `excel_sheet`, `excel_row`, `excel_cell_refs`, `explanation`, `suggested_action`).
- If source files are missing from `backend/uploads/` on disk, reports still generate from persisted SQLite data and display a source-availability notice.

---

## 6. Current Limitations

- No OCR support for scanned/image-only PDFs.
- Validated only on synthetic fixtures (`sample_data/synthetic/`); no official NHAI dataset validation.
- Legacy `.xls` positive extraction via `xlrd` has not been tested against a real `.xls` file.
- Excel preview/extraction caps each sheet at 500 rows (`truncated: true` when exceeded).
- PDF extraction requires key-value blocks, delimited rows, or bordered tables rather than narrative prose.
