# DPR IntegrityX

**Evidence-Linked Highway DPR Validation and Audit System**  
*Built for NHAI Hackathon 8.0*

> **Disclaimer:** The current validation workflows have been tested using synthetic sample documents labelled **SYNTHETIC — NOT OFFICIAL NHAI DATA**. This project has not been validated against official NHAI datasets and does not claim integration with official NHAI, IRC, or MoRTH databases.

---

## 1. Problem Statement & Overview

Highway Detailed Project Reports (DPRs) combine multi-page PDF narrative and summary reports with separate Excel technical schedules, including bridge and culvert registers, BOQ sheets, and chainage tables.

Manual cross-checking between PDF reports and Excel schedules is slow and error-prone. As a result, inconsistencies in chainages, structure types, lengths, span counts, span arrangements, and deck widths can be difficult to identify.

DPR IntegrityX addresses this problem through a structured, evidence-linked validation and audit workflow.

## 2. Proposed Solution

**DPR IntegrityX** is a local-first, deterministic, evidence-linked validation and audit web application designed to identify inconsistencies between highway DPR PDF documents and their corresponding Excel schedules.

The application:

1. Ingests and parses DPR PDFs using **PyMuPDF** and Excel schedules using **Pandas** and **openpyxl**.
2. Extracts structured bridge and culvert parameters while preserving source references, including document ID, filename, PDF page number, text excerpt, Excel sheet name, row number, and cell references.
3. Normalizes explicitly specified measurement units without guessing missing units.
4. Matches structures across documents conservatively, prioritizing Structure ID and using chainage with supporting attributes as a secondary matching approach.
5. Flags duplicate IDs and overlapping or ambiguous matches instead of forcing uncertain matches.
6. Stores validation runs, findings, and reviewer status updates in **SQLite**.
7. Generates multi-page PDF audit reports and CSV findings exports with source evidence.

## 3. Key Features

### Document Ingestion & Preview — Documents

- Drag-and-drop and browse upload for `.pdf`, `.xlsx`, and `.xls` files.
- Maximum upload size: 25 MB.
- File extension, MIME type, and size validation.
- Filename sanitization and collision-safe storage in `backend/uploads/`.
- Handling of scanned/image-only PDFs (`scanned_no_text`) and corrupt or encrypted files (`failed`) without fabricating extracted text.
- Interactive PDF page-by-page text preview.
- Excel sheet, row, and column preview.

### Cross-Document Validation — Validation

- Select an extracted PDF report and Excel schedule for comparison.
- Configure numeric validation tolerances.
- Compare the following parameters:
  - `structure_id`
  - `structure_type`
  - `chainage`
  - `length`
  - `span_count`
  - `span_arrangement`
  - `width`
- Categorize findings into:
  - Confirmed Conflicts
  - Missing Records
  - Ambiguous Matches
  - Uncertain Extractions
  - Missing Attributes

### Evidence-Linked Review — Findings

- Filter findings by validation run, severity, category, review status, or text search.
- Inspect side-by-side source evidence through a review modal.
- View PDF page references and text excerpts alongside Excel sheet, row, and cell references.
- Persist reviewer status transitions in SQLite:
  - `open`
  - `acknowledged`
  - `resolved`
  - `dismissed`

### Audit Reporting & Exports — Reports

- Automatically load the latest validation run.
- Select historical validation runs.
- Generate a printable audit report containing:
  - Executive summary
  - Methodology
  - Comparison summary
  - Detailed findings
  - Limitations
- Download a multi-page branded A4 PDF audit report with page numbering.
- Download CSV findings with UTF-8 BOM encoding and evidence references.

## 4. System Architecture

```text
┌──────────────────────────────┐        HTTP /api/*        ┌──────────────────────────────────┐
│   Frontend (React + Vite)    │ ◄───────────────────────► │   Backend (Python + FastAPI)     │
│  Tailwind CSS · lucide-react │   (Vite dev proxy :5173   │  Routers: health, documents,     │
│  Pages: Dashboard, Documents │    -> FastAPI :8000)      │    validation, findings, reports │
│  Validation, Findings,Reports│                           │  Services: file_storage, pdf,    │
└──────────────────────────────┘                           │    excel, normalizer, extractor, │
                                                           │    validation_engine, report_svc │
                                                           └────────────────┬─────────────────┘
                                                                            │
                                                                            ▼
                                                           ┌──────────────────────────────────┐
                                                           │   SQLite + Local File Storage    │
                                                           │  backend/dpr_integrityx.db       │
                                                           │  backend/uploads/                │
                                                           └──────────────────────────────────┘
```

For detailed module responsibilities, database schema, and pipeline design, see:

[documentation/architecture.md](documentation/architecture.md)

## 5. Technology Stack

- **Frontend:** React 19, Vite 6 (JavaScript), Tailwind CSS 4 (`@tailwindcss/vite`), `lucide-react`
- **Backend:** Python 3.11+, FastAPI, Uvicorn, Pydantic, `python-multipart`
- **Database:** SQLite (`sqlite3`)
- **Document Processing & PDF Export:** PyMuPDF (`pymupdf`), Pandas, `openpyxl`
- **Testing:** `pytest`, `httpx` (FastAPI TestClient)

## 6. Data Processing & Validation Workflow

### Step 1: Upload & Extraction

Uploaded files are validated for extension, MIME type, and the 25 MB size limit. Files are stored using unique filenames and parsed into PDF page or Excel sheet records in SQLite.

### Step 2: Structure Extraction

- PDF extraction targets key-value blocks, pipe/whitespace-delimited tables, and bordered PDF tables using `find_tables()`.
- Excel extraction identifies tabular rows using scanned headers.

### Step 3: Unit Normalization

Explicit measurement units are normalized into meters while preserving the original raw values.

Supported unit formats include:

- `km`
- `m`
- `cm`
- `mm`
- `km+m`

Values without an explicit inline or column-header unit are flagged as uncertain instead of assuming a unit.

### Step 4: Matching & Comparison

**Primary Match:**

- Exact normalized `structure_id` matching.
- Duplicate IDs on either side trigger `AMBIGUOUS_STRUCTURE_ID_MATCH`.

**Secondary Match:**

- Remaining records without conflicting explicit IDs are matched using normalized chainage.
- The default chainage matching window is ±25.0 m.
- Multi-candidate overlaps trigger `AMBIGUOUS_CHAINAGE_MATCH`.

**Default Tolerances (configurable per validation run):**

| Parameter | Default Tolerance |
|---|---:|
| Chainage tolerance | 5.0 m |
| Chainage matching window | ±25.0 m |
| Length tolerance | 0.5 m |
| Width tolerance | 0.1 m |

### Step 5: Persistence & Reporting

Validation runs (`validation_runs`) and evidence-linked findings (`validation_findings`) are stored in SQLite and can be exported to PDF and CSV reports.

## 7. Evidence Traceability

Every persisted finding and exported report carries traceability information, including:

- Finding code (`FND-0001`, etc.)
- Structure ID
- Parameter and validation rule
- Finding category, severity, confidence, and review status
- Raw values from both sources (`pdf_value`, `excel_value`)
- PDF source filename, page number, and text excerpt
- Excel source filename, sheet name, row number, and cell references (e.g. `A4`, `B4`, `D4`)
- Human-readable explanation and suggested action

This allows reviewers to trace a reported inconsistency back to its source rather than relying only on a generated result.

## 8. Application Screenshots

Screenshots of the implemented application can be added to this section after placing the actual image files in:

`documentation/screenshots/`

Suggested screenshots:

- Dashboard overview
- Document upload and preview
- Validation results
- Findings and evidence review
- Audit reports and export

Only add image links here after the corresponding files have been committed to the repository.

## 9. Installation & Local Setup (Windows PowerShell)

### Prerequisites

- Python 3.11+
- Node.js 20+
- npm

### Backend Setup

From the project root:

```powershell
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

### Frontend Setup

```powershell
cd frontend
npm install
cd ..
```

If the project includes `backend\.env.example`, copy it to `backend\.env` to override application settings such as `APP_NAME`, `DATABASE_PATH`, `UPLOAD_DIR`, or `CORS_ORIGINS`.

## 10. Running Locally

The backend and frontend must run in separate terminals.

### Start Backend — Terminal 1

From the project root:

```powershell
backend\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --reload --port 8000
```

Backend endpoints:

- API root: `http://127.0.0.1:8000/`
- Health check: `http://127.0.0.1:8000/api/health`
- Interactive Swagger documentation: `http://127.0.0.1:8000/docs`

### Start Frontend — Terminal 2

```powershell
cd frontend
npm run dev
```

Open the application:

`http://localhost:5173`

The Vite development server proxies `/api/*` requests to the FastAPI backend at `http://127.0.0.1:8000`.

## 11. Synthetic Test Dataset

Synthetic fixtures labelled **SYNTHETIC — NOT OFFICIAL NHAI DATA** are provided in `sample_data/synthetic/`.

Expected fixture files:

- `sample_data/synthetic/synthetic_dpr_report.pdf` — 2 pages, 6 structure records.
- `sample_data/synthetic/synthetic_bridge_schedule.xlsx` — 7 structure rows and a metadata sheet.
- `sample_data/synthetic/expected_outcomes.json` — expected validation counts and rules.

To regenerate the synthetic fixtures:

```powershell
backend\.venv\Scripts\python.exe sample_data\generate_synthetic_samples.py
```

These fixtures are intended for demonstrating and testing the validation workflow. They must not be interpreted as official NHAI project data.

## 12. API Endpoint Overview

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Check API status, SQLite connection, and processing library versions |
| `POST` | `/api/documents/upload` | Upload, validate, store, and extract a PDF or Excel file |
| `GET` | `/api/documents` | List uploaded documents and processing statuses |
| `GET` | `/api/documents/{id}` | Retrieve metadata for a single document |
| `GET` | `/api/documents/{id}/preview` | Retrieve extracted PDF pages or Excel sheets and rows |
| `DELETE` | `/api/documents/{id}` | Delete a document record and its stored file |
| `GET` | `/api/validation/defaults` | Retrieve default validation tolerances |
| `POST` | `/api/validation/run` | Run cross-document validation for a PDF and Excel pair |
| `GET` | `/api/validation/runs` | List persisted validation runs |
| `GET` | `/api/validation/runs/{run_id}` | Retrieve matched structures and findings for a run |
| `DELETE` | `/api/validation/runs/{run_id}` | Delete a validation run and its findings |
| `GET` | `/api/findings` | Query findings using supported filters |
| `PATCH` | `/api/findings/{finding_id}` | Update finding review status |
| `GET` | `/api/reports/runs/{run_id}/pdf` | Download the PDF audit report |
| `GET` | `/api/reports/runs/{run_id}/csv` | Download the CSV findings export |

## 13. Testing Instructions

### Run Backend Tests

From the project root:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```

The backend test suite uses an isolated temporary SQLite database and upload folder.

### Run Frontend Production Build Check

```powershell
npm --prefix frontend run build
```

These commands can be used to verify the backend tests and frontend production build locally.

## 14. Known Limitations & Disclaimers

- **Synthetic Data Only:** The current validation workflow has been tested using synthetic fixtures. It has not been validated against official NHAI DPR submissions.
- **No OCR:** Scanned or image-only PDFs without an embedded text layer are reported as `scanned_no_text`. The application does not fabricate extracted text.
- **Legacy `.xls` Extraction:** Positive extraction of valid legacy binary `.xls` files has not been verified using a real `.xls` fixture. Extension/MIME routing and corrupt-binary failure handling are covered separately.
- **PDF Format Scope:** Extraction targets labelled key-value blocks, delimited tabular lines, and bordered PDF tables. Unstructured free-form prose without explicit structure labels or table boundaries is not parsed into structured records.
- **No Official Database Integration:** The application does not integrate with official NHAI, IRC, or MoRTH databases.
- **No Paid or External AI APIs:** Parsing, matching, and validation rules are deterministic and local. The application does not depend on paid or external AI APIs.
- **Decision-Support Tool:** DPR IntegrityX is intended to assist document comparison and reviewer audits. Its findings are not a substitute for professional engineering verification or official project approval.

---

**DPR IntegrityX — Making Highway DPR Validation More Traceable, Structured, and Reviewable.**