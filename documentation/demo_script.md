# DPR IntegrityX — 3–4 Minute Hackathon Demo Script

> **Pre-Demo Setup (run before presenting):**
> 1. Terminal 1: `backend\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --reload --port 8000`
> 2. Terminal 2: `cd frontend; npm run dev`
> 3. Open `http://localhost:5173` in the browser.
> 4. Keep `sample_data\synthetic\synthetic_dpr_report.pdf` and `sample_data\synthetic\synthetic_bridge_schedule.xlsx` ready for upload (note: these are **SYNTHETIC — NOT OFFICIAL NHAI DATA**).

---

### 0:00 – 0:30 | Problem & Dashboard Overview
- Open **Dashboard**.
- Briefly state the problem: highway DPR PDFs and Excel schedules frequently drift out of sync across structure chainages, lengths, span configurations, and widths, and manual cross-checking lacks traceable evidence.
- Point out the live **System Health** cards (`Backend API`, `SQLite Database`, `PyMuPDF Ready`, `Pandas + openpyxl`) and persisted workspace counts.

### 0:30 – 1:15 | Step 1 & 2: Upload & Inspect Extracted Documents
- Navigate to **Documents**.
- Drag and drop (or click **Browse File** to upload) `synthetic_dpr_report.pdf` and `synthetic_bridge_schedule.xlsx`.
  - Highlight the 25 MB validation, upload progress indicator, and extraction status badges (`Extracted`, `2 pages`, `2 sheets`).
- Click **Preview** on `synthetic_dpr_report.pdf`:
  - Show page-by-page extraction (`Page 1` and `Page 2`), character counts, and exact extracted text.
- Click **Back to Documents**, then **Preview** on `synthetic_bridge_schedule.xlsx`:
  - Show sheet tabs (`Structures Schedule`, `Metadata`), preserved Excel `Row #` numbers, and detected header row (`Row 2`).

### 1:15 – 2:10 | Step 3 & 4: Run Cross-Document Validation & Review Matches
- Navigate to **Validation**.
- Select `synthetic_dpr_report.pdf` and `synthetic_bridge_schedule.xlsx` (briefly toggle **Configure Tolerances** to show configurable chainage, length, and width tolerances).
- Click **Run Validation**.
- Walk through the resulting summary cards:
  - `6` PDF / `7` Excel extracted records, `4` matched structures, `7` confirmed conflicts, `2` missing records, `2` uncertain/ambiguous findings.
- Highlight key deterministic behaviors in **Matched Structures** and **Discrepancies & Findings**:
  - `MJB-01`: **Clean Match** (`Km 12+450` vs `12.450 km`, `120.0 m` vs `120000 mm`) — normalized automatically with zero false positives.
  - `MNB-02`: 6 confirmed parameter conflicts (`chainage`, `structure_type`, `length`, `width`, `span_count`, `span_arrangement`).
  - `BOX-03`: Flagged as **Uncertain Extraction** (`CHECK_LENGTH_UNCERTAIN_UNIT`) because Excel length `12` has no unit — never assumed.
  - `MNB-06`: Flagged as **Ambiguous Match** due to duplicate rows in Excel — never forced.
  - `PIPE-04` & `VUP-05`: Flagged as **Missing Record** in schedule / report.

### 2:10 – 2:55 | Step 5: Inspect Evidence & Persist Review Status
- Click **Open Evidence** on `MNB-02` (or navigate to **Findings** and filter by `High` severity).
- Show the side-by-side **Evidence Modal**:
  - PDF DPR source: filename, `Page 1`, and raw text excerpt.
  - Excel schedule source: filename, `Structures Schedule`, `Row 4`, and exact cell references (`A4`–`G4`).
  - Plain-language explanation and suggested verification action.
- Update the finding's review status (e.g., `open` → `acknowledged`) to show SQLite persistence.

### 2:55 – 3:40 | Step 6: Audit Reports & PDF/CSV Exports
- Navigate to **Reports**.
- Show that the latest validation run loads automatically with severity/review breakdowns and a printable audit report containing Executive Summary, Methodology, Comparison Summary, Findings, and Known Limitations.
- Click **Download PDF Report** and **Download CSV Findings** to demonstrate ready-to-share audit artifacts.
- Close clearly: *"All checks are deterministic, evidence-linked, and local-first; current validation uses synthetic fixtures and is not yet validated against official NHAI datasets or scanned PDFs without OCR."*
