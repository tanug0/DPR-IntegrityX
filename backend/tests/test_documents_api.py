"""Tests for document upload, validation, extraction, listing, and preview APIs."""

from io import BytesIO
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import openpyxl
import pymupdf
import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import config  # noqa: E402
from app.database import init_db  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """Provide a TestClient isolated to a temporary SQLite DB and upload folder."""
    db_path = tmp_path / "test_dpr.db"
    upload_dir = tmp_path / "uploads"
    monkeypatch.setattr(config, "DATABASE_PATH", db_path)
    monkeypatch.setattr(config, "UPLOAD_DIR", upload_dir)
    init_db()

    with TestClient(app) as test_client:
        yield test_client


def _make_pdf_bytes(page_texts: list[str]) -> bytes:
    doc = pymupdf.open()
    for text in page_texts:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


def _make_xlsx_bytes() -> bytes:
    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "BOQ Summary"
    ws1.append(["Item No", "Description", "Quantity", "Unit"])
    ws1.append(["1.01", "Clearing and Grubbing", 12.5, "Ha"])
    ws1.append(["1.02", "Earthwork Excavation", 4500, "Cum"])

    ws2 = wb.create_sheet(title="Empty Sheet")
    assert ws2.title == "Empty Sheet"

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_health_endpoint_preserved(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"


def test_list_documents_initially_empty(client):
    response = client.get("/api/documents")
    assert response.status_code == 200
    assert response.json() == {"documents": [], "total": 0}


def test_upload_and_preview_text_pdf(client):
    pdf_bytes = _make_pdf_bytes(["Highway DPR Section A", "Chainage 10+000 to 20+000"])
    response = client.post(
        "/api/documents/upload",
        files={"file": ("dpr_report.pdf", pdf_bytes, "application/pdf")},
    )
    assert response.status_code == 201
    doc = response.json()
    assert doc["original_filename"] == "dpr_report.pdf"
    assert doc["file_type"] == "pdf"
    assert doc["processing_status"] == "extracted"
    assert doc["page_count"] == 2
    assert doc["error_message"] is None
    assert (config.UPLOAD_DIR / doc["stored_filename"]).exists()

    preview_res = client.get(f"/api/documents/{doc['id']}/preview")
    assert preview_res.status_code == 200
    preview = preview_res.json()
    assert len(preview["pages"]) == 2
    assert preview["pages"][0]["page_number"] == 1
    assert "Highway DPR Section A" in preview["pages"][0]["text_content"]
    assert preview["pages"][1]["page_number"] == 2
    assert "Chainage 10+000" in preview["pages"][1]["text_content"]


def test_scanned_or_blank_pdf_handled_honestly(client):
    blank_pdf = _make_pdf_bytes([""])
    response = client.post(
        "/api/documents/upload",
        files={"file": ("scanned_scan.pdf", blank_pdf, "application/pdf")},
    )
    assert response.status_code == 201
    doc = response.json()
    assert doc["processing_status"] == "scanned_no_text"
    assert doc["page_count"] == 1
    assert "No extractable text layer found" in doc["warning_message"]

    preview = client.get(f"/api/documents/{doc['id']}/preview").json()
    assert preview["pages"][0]["has_text"] is False
    assert preview["pages"][0]["text_content"].strip() == ""


def test_corrupt_pdf_fails_honestly(client):
    response = client.post(
        "/api/documents/upload",
        files={"file": ("corrupt.pdf", b"not-a-real-pdf-binary", "application/pdf")},
    )
    assert response.status_code == 201
    doc = response.json()
    assert doc["processing_status"] == "failed"
    assert doc["error_message"]


def test_upload_and_preview_xlsx(client):
    xlsx_bytes = _make_xlsx_bytes()
    mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    response = client.post(
        "/api/documents/upload",
        files={"file": ("boq_schedule.xlsx", xlsx_bytes, mime)},
    )
    assert response.status_code == 201
    doc = response.json()
    assert doc["file_type"] == "xlsx"
    assert doc["processing_status"] == "extracted"
    assert doc["sheet_count"] == 2

    preview_res = client.get(f"/api/documents/{doc['id']}/preview")
    assert preview_res.status_code == 200
    sheets = preview_res.json()["sheets"]
    assert len(sheets) == 2

    boq = sheets[0]
    assert boq["sheet_name"] == "BOQ Summary"
    assert boq["total_rows"] == 3
    assert boq["header_row_number"] == 1
    assert boq["headers"] == ["Item No", "Description", "Quantity", "Unit"]
    assert boq["rows"][1]["row_number"] == 2
    assert boq["rows"][1]["cells"][1]["cell_ref"] == "B2"
    assert boq["rows"][1]["cells"][1]["value"] == "Clearing and Grubbing"


def test_reject_invalid_extension_and_mime_and_oversize(client, monkeypatch):
    bad_ext = client.post(
        "/api/documents/upload",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert bad_ext.status_code == 400

    bad_mime = client.post(
        "/api/documents/upload",
        files={"file": ("fake.pdf", b"%PDF-1.4", "text/plain")},
    )
    assert bad_mime.status_code == 415

    empty_file = client.post(
        "/api/documents/upload",
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert empty_file.status_code == 400

    monkeypatch.setattr(config, "MAX_UPLOAD_SIZE_BYTES", 64)
    oversize = client.post(
        "/api/documents/upload",
        files={"file": ("big.pdf", b"%PDF-1.4 " + b"x" * 128, "application/pdf")},
    )
    assert oversize.status_code == 413
    assert list(config.UPLOAD_DIR.glob("*")) == []


def test_unsafe_filename_sanitized_and_collisions_prevented(client):
    pdf_bytes = _make_pdf_bytes(["Page 1"])
    res1 = client.post(
        "/api/documents/upload",
        files={"file": ("../../bad:name?.pdf", pdf_bytes, "application/pdf")},
    )
    res2 = client.post(
        "/api/documents/upload",
        files={"file": ("../../bad:name?.pdf", pdf_bytes, "application/pdf")},
    )
    assert res1.status_code == 201
    assert res2.status_code == 201
    d1, d2 = res1.json(), res2.json()
    assert ".." not in d1["original_filename"]
    assert "/" not in d1["stored_filename"]
    assert d1["stored_filename"] != d2["stored_filename"]
    assert (config.UPLOAD_DIR / d1["stored_filename"]).exists()
    assert (config.UPLOAD_DIR / d2["stored_filename"]).exists()


def test_corrupt_xls_accepted_and_fails_honestly(client):
    response = client.post(
        "/api/documents/upload",
        files={
            "file": (
                "legacy_schedule.xls",
                b"not-a-valid-xls-binary",
                "application/vnd.ms-excel",
            )
        },
    )
    assert response.status_code == 201
    doc = response.json()
    assert doc["file_type"] == "xls"
    assert doc["processing_status"] == "failed"
    assert doc["error_message"]


def test_delete_document_removes_record_and_file(client):
    pdf_bytes = _make_pdf_bytes(["Delete me"])
    created = client.post(
        "/api/documents/upload",
        files={"file": ("temp.pdf", pdf_bytes, "application/pdf")},
    ).json()

    stored_path = config.UPLOAD_DIR / created["stored_filename"]
    assert stored_path.exists()

    del_res = client.delete(f"/api/documents/{created['id']}")
    assert del_res.status_code == 200
    assert not stored_path.exists()
    assert client.get(f"/api/documents/{created['id']}/preview").status_code == 404
