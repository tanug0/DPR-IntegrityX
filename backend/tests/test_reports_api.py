"""Tests for PDF and CSV audit report generation endpoints."""

import csv
import io
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import openpyxl
import pymupdf
import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import config  # noqa: E402
from app.database import init_db  # noqa: E402
from app.main import app  # noqa: E402

SYNTHETIC_DIR = PROJECT_ROOT / "sample_data" / "synthetic"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """Provide an isolated TestClient with temporary SQLite DB and upload folder."""
    db_path = tmp_path / "test_reports.db"
    upload_dir = tmp_path / "uploads"
    monkeypatch.setattr(config, "DATABASE_PATH", db_path)
    monkeypatch.setattr(config, "UPLOAD_DIR", upload_dir)
    init_db()

    with TestClient(app) as test_client:
        yield test_client


def _seed_synthetic_run(client) -> dict:
    pdf_path = SYNTHETIC_DIR / "synthetic_dpr_report.pdf"
    xlsx_path = SYNTHETIC_DIR / "synthetic_bridge_schedule.xlsx"
    xlsx_mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    pdf_doc = client.post(
        "/api/documents/upload",
        files={"file": (pdf_path.name, pdf_path.read_bytes(), "application/pdf")},
    ).json()
    xlsx_doc = client.post(
        "/api/documents/upload",
        files={"file": (xlsx_path.name, xlsx_path.read_bytes(), xlsx_mime)},
    ).json()

    run_res = client.post(
        "/api/validation/run",
        json={"pdf_document_id": pdf_doc["id"], "excel_document_id": xlsx_doc["id"]},
    )
    assert run_res.status_code == 201
    return run_res.json()


def test_report_exports_return_404_for_missing_run(client):
    assert client.get("/api/reports/runs/9999/pdf").status_code == 404
    assert client.get("/api/reports/runs/9999/csv").status_code == 404


def test_pdf_and_csv_exports_contain_actual_findings(client):
    run = _seed_synthetic_run(client)
    run_id = run["id"]
    expected_findings = run["findings"]
    assert len(expected_findings) == 11

    # 1. Verify PDF export
    pdf_res = client.get(f"/api/reports/runs/{run_id}/pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert f"dpr_integrityx_audit_run_{run_id}.pdf" in pdf_res.headers["content-disposition"]
    assert pdf_res.content.startswith(b"%PDF-")

    doc = pymupdf.open(stream=pdf_res.content, filetype="pdf")
    try:
        assert doc.page_count >= 2
        all_text = "\n".join(page.get_text("text") for page in doc)
        assert "DPR IntegrityX" in all_text
        assert f"Run #{run_id}" in all_text
        assert f"Page 1 of {doc.page_count}" in all_text
        assert f"Page {doc.page_count} of {doc.page_count}" in all_text
        assert "synthetic_dpr_report.pdf" in all_text
        assert "synthetic_bridge_schedule.xlsx" in all_text
        assert "FND-0001" in all_text
        assert "MNB-02" in all_text
        assert "Structures Schedule" in all_text
        assert "Known Limitations" in all_text
    finally:
        doc.close()

    # 2. Verify CSV export
    csv_res = client.get(f"/api/reports/runs/{run_id}/csv")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert f"dpr_integrityx_findings_run_{run_id}.csv" in csv_res.headers["content-disposition"]

    decoded = csv_res.content.decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(decoded)))
    assert len(rows) == len(expected_findings)
    assert rows[0]["finding_id"] == "FND-0001"
    assert {r["structure_id"] for r in rows} == {f["structure_id"] for f in expected_findings}
    assert any(r["excel_sheet"] == "Structures Schedule" and r["excel_row"] for r in rows)
    assert any(r["pdf_page"] for r in rows)


def test_report_handles_missing_source_file_on_disk_gracefully(client):
    run = _seed_synthetic_run(client)
    run_id = run["id"]

    # Remove uploaded files on disk while leaving SQLite validation records intact
    for uploaded in config.UPLOAD_DIR.glob("*"):
        uploaded.unlink()

    pdf_res = client.get(f"/api/reports/runs/{run_id}/pdf")
    assert pdf_res.status_code == 200
    doc = pymupdf.open(stream=pdf_res.content, filetype="pdf")
    try:
        text = "\n".join(page.get_text("text") for page in doc)
        assert "Source Document Availability Notice" in text
        assert "missing from uploads directory" in text
    finally:
        doc.close()

    csv_res = client.get(f"/api/reports/runs/{run_id}/csv")
    assert csv_res.status_code == 200
    rows = list(csv.DictReader(io.StringIO(csv_res.content.decode("utf-8-sig"))))
    assert len(rows) == 11


def test_clean_zero_finding_run_exports_valid_pdf_and_csv(client):
    pdf_doc_bin = pymupdf.open()
    page = pdf_doc_bin.new_page()
    page.insert_text(
        (48, 48),
        "\n".join(
            [
                "Structure ID: BR-01",
                "Structure Type: Minor Bridge",
                "Chainage: Km 1+000",
                "Length: 20.0 m",
                "Number of Spans: 2",
                "Span Arrangement: 2 x 10.0 m",
                "Width: 12.0 m",
            ]
        ),
    )
    pdf_bytes = pdf_doc_bin.tobytes()
    pdf_doc_bin.close()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Bridges"
    ws.append(["Structure ID", "Structure Type", "Chainage", "Length (m)", "No. of Spans", "Span Arrangement", "Width (m)"])
    ws.append(["BR-01", "Minor Bridge", "1+000", 20.0, 2, "2 x 10.0 m", 12.0])
    xls_buf = io.BytesIO()
    wb.save(xls_buf)

    p_doc = client.post(
        "/api/documents/upload",
        files={"file": ("clean.pdf", pdf_bytes, "application/pdf")},
    ).json()
    e_doc = client.post(
        "/api/documents/upload",
        files={
            "file": (
                "clean.xlsx",
                xls_buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    ).json()

    run = client.post(
        "/api/validation/run",
        json={"pdf_document_id": p_doc["id"], "excel_document_id": e_doc["id"]},
    ).json()
    assert run["summary"]["findings_count"] == 0

    pdf_res = client.get(f"/api/reports/runs/{run['id']}/pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.content.startswith(b"%PDF-")

    csv_res = client.get(f"/api/reports/runs/{run['id']}/csv")
    assert csv_res.status_code == 200
    rows = list(csv.DictReader(io.StringIO(csv_res.content.decode("utf-8-sig"))))
    assert rows == []
