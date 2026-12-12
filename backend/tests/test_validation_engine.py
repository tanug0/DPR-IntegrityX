"""Tests for normalization, extraction, cross-document validation, and findings APIs."""

import json
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import config  # noqa: E402
from app.database import init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.normalizer import (  # noqa: E402
    normalize_chainage,
    normalize_dimension_m,
    normalize_span_arrangement,
)
from app.services.validation_engine import run_cross_document_validation  # noqa: E402

SYNTHETIC_DIR = PROJECT_ROOT / "sample_data" / "synthetic"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """Provide an isolated TestClient with temporary SQLite DB and upload folder."""
    db_path = tmp_path / "test_validation.db"
    upload_dir = tmp_path / "uploads"
    monkeypatch.setattr(config, "DATABASE_PATH", db_path)
    monkeypatch.setattr(config, "UPLOAD_DIR", upload_dir)
    init_db()

    with TestClient(app) as test_client:
        yield test_client


def test_normalizer_never_assumes_missing_units():
    # Explicit units normalize cleanly
    assert normalize_chainage("Km 12+450")["normalized_m"] == 12450.0
    assert normalize_chainage("12.450 km")["normalized_m"] == 12450.0
    assert normalize_dimension_m("120000 mm")["normalized_m"] == 120.0
    assert normalize_dimension_m("12.5", header_unit="m")["normalized_m"] == 12.5

    # Missing units remain un-normalized
    no_unit_dim = normalize_dimension_m("12", header_unit=None)
    assert no_unit_dim["unit_known"] is False
    assert no_unit_dim["normalized_m"] is None

    no_unit_ch = normalize_chainage("12.450", header_unit=None)
    assert no_unit_ch["unit_known"] is False
    assert no_unit_ch["normalized_m"] is None

    # Span arrangement normalization
    spans = normalize_span_arrangement("2 x 20 m + 1 x 30 m")
    assert spans["unit_known"] is True
    assert spans["total_spans"] == 3
    assert spans["total_length_m"] == 70.0


def test_synthetic_end_to_end_validation_matches_expected_outcomes(client):
    pdf_path = SYNTHETIC_DIR / "synthetic_dpr_report.pdf"
    xlsx_path = SYNTHETIC_DIR / "synthetic_bridge_schedule.xlsx"
    expected = json.loads((SYNTHETIC_DIR / "expected_outcomes.json").read_text(encoding="utf-8"))

    pdf_res = client.post(
        "/api/documents/upload",
        files={"file": (pdf_path.name, pdf_path.read_bytes(), "application/pdf")},
    )
    assert pdf_res.status_code == 201
    pdf_doc = pdf_res.json()
    assert pdf_doc["processing_status"] == "extracted"

    xlsx_mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    xlsx_res = client.post(
        "/api/documents/upload",
        files={"file": (xlsx_path.name, xlsx_path.read_bytes(), xlsx_mime)},
    )
    assert xlsx_res.status_code == 201
    xlsx_doc = xlsx_res.json()
    assert xlsx_doc["processing_status"] == "extracted"

    run_res = client.post(
        "/api/validation/run",
        json={"pdf_document_id": pdf_doc["id"], "excel_document_id": xlsx_doc["id"]},
    )
    assert run_res.status_code == 201
    run_data = run_res.json()

    summary = run_data["summary"]
    for key, val in expected["summary"].items():
        assert summary[key] == val, f"Mismatch on summary[{key}]: got {summary[key]}, expected {val}"

    findings = run_data["findings"]
    findings_by_sid: dict[str, list[dict]] = {}
    for f in findings:
        findings_by_sid.setdefault(f["structure_id"], []).append(f)

    # MJB-01 matched cleanly after unit normalization -> 0 findings
    assert findings_by_sid.get("MJB-01", []) == []

    # Verify each expected structure case and traceability
    for case in expected["expected_cases"]:
        sid = case["structure_id"]
        if case.get("expected_findings") == 0:
            assert findings_by_sid.get(sid, []) == []
            continue

        actual_rules = {f["rule"] for f in findings_by_sid.get(sid, [])}
        for rule in case["expected_rules"]:
            assert rule in actual_rules, f"Missing expected rule {rule} for {sid}; got {actual_rules}"

    # Verify BOX-03 is marked uncertain_extraction (not confirmed_conflict)
    box_finding = findings_by_sid["BOX-03"][0]
    assert box_finding["finding_category"] == "uncertain_extraction"
    assert box_finding["confidence"] == "low"
    assert box_finding["excel_source"]["sheet_name"] == "Structures Schedule"
    assert box_finding["excel_source"]["row_number"] == 5

    # Verify MNB-06 is marked ambiguous_match
    mnb6_finding = findings_by_sid["MNB-06"][0]
    assert mnb6_finding["finding_category"] == "ambiguous_match"
    assert mnb6_finding["confidence"] == "low"

    # Verify persistence via GET /api/validation/runs and GET /api/findings filters
    runs_res = client.get("/api/validation/runs")
    assert runs_res.status_code == 200
    assert runs_res.json()["total"] == 1

    run_detail = client.get(f"/api/validation/runs/{run_data['id']}")
    assert run_detail.status_code == 200
    assert len(run_detail.json()["matched_structures"]) == 4

    high_res = client.get("/api/findings", params={"severity": "high"})
    assert high_res.status_code == 200
    assert all(item["severity"] == "high" for item in high_res.json()["findings"])

    # Update review status on a finding and verify persistence across endpoints
    target_id = findings[0]["id"]
    patch_res = client.patch(
        f"/api/findings/{target_id}",
        json={"review_status": "acknowledged"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["review_status"] == "acknowledged"

    scoped_findings = client.get("/api/findings", params={"run_id": run_data["id"]}).json()
    assert scoped_findings["summary"]["total"] == len(findings)
    assert scoped_findings["summary"]["open"] == len(findings) - 1
    persisted = next(item for item in scoped_findings["findings"] if item["id"] == target_id)
    assert persisted["review_status"] == "acknowledged"

    refetched_run = client.get(f"/api/validation/runs/{run_data['id']}").json()
    refetched_target = next(item for item in refetched_run["findings"] if item["id"] == target_id)
    assert refetched_target["review_status"] == "acknowledged"


def test_ambiguous_chainage_match_never_forced():
    def make_rec(sid, chainage_raw, chainage_m, source):
        return {
            "structure_id": {"raw": sid, "normalized": sid, "compact": sid},
            "structure_type": {"raw": "Box Culvert", "canonical": "box_culvert", "display": "Box Culvert", "is_generic": False},
            "chainage": {"raw": chainage_raw, "normalized_m": chainage_m, "unit": "km+m", "unit_known": True, "note": None},
            "length": {"raw": "10.0 m", "normalized_m": 10.0, "unit": "m", "unit_known": True, "note": None},
            "span_count": {"raw": "1", "count": 1, "valid": True, "note": None},
            "span_arrangement": {"raw": "1 x 10.0 m", "segments": [{"count": 1, "length_m": 10.0}], "total_spans": 1, "total_length_m": 10.0, "unit": "m", "unit_known": True, "canonical": "1 x 10 m", "note": None},
            "width": {"raw": "12.0 m", "normalized_m": 12.0, "unit": "m", "unit_known": True, "note": None},
            "raw_fields": {},
            "extraction_notes": [],
            "source": source,
        }

    pdf_recs = [
        make_rec(None, "Km 5+000", 5000.0, {"document_id": 1, "filename": "a.pdf", "source_type": "pdf", "page_number": 1, "excerpt": "Km 5+000"}),
    ]
    excel_recs = [
        make_rec(None, "5+005", 5005.0, {"document_id": 2, "filename": "b.xlsx", "source_type": "excel", "sheet_name": "S1", "row_number": 2, "cell_refs": {"chainage": "B2"}}),
        make_rec(None, "5+010", 5010.0, {"document_id": 2, "filename": "b.xlsx", "source_type": "excel", "sheet_name": "S1", "row_number": 3, "cell_refs": {"chainage": "B3"}}),
    ]

    result = run_cross_document_validation(pdf_recs, excel_recs)
    assert result["summary"]["matched_count"] == 0
    assert result["summary"]["ambiguous_count"] == 1
    assert result["findings"][0]["rule"] == "AMBIGUOUS_CHAINAGE_MATCH"
    assert result["findings"][0]["finding_category"] == "ambiguous_match"


def test_configurable_tolerances_control_conflict_thresholds():
    def make_rec(length_raw, length_m, src):
        return {
            "structure_id": {"raw": "BR-99", "normalized": "BR-99", "compact": "BR99"},
            "structure_type": {"raw": "Minor Bridge", "canonical": "minor_bridge", "display": "Minor Bridge", "is_generic": False},
            "chainage": {"raw": "Km 1+000", "normalized_m": 1000.0, "unit": "km+m", "unit_known": True, "note": None},
            "length": {"raw": length_raw, "normalized_m": length_m, "unit": "m", "unit_known": True, "note": None},
            "span_count": {"raw": "2", "count": 2, "valid": True, "note": None},
            "span_arrangement": {"raw": "2 x 10.0 m", "segments": [{"count": 2, "length_m": 10.0}], "total_spans": 2, "total_length_m": 20.0, "unit": "m", "unit_known": True, "canonical": "2 x 10 m", "note": None},
            "width": {"raw": "12.0 m", "normalized_m": 12.0, "unit": "m", "unit_known": True, "note": None},
            "raw_fields": {},
            "extraction_notes": [],
            "source": src,
        }

    p = [make_rec("20.0 m", 20.0, {"document_id": 1, "filename": "p.pdf", "source_type": "pdf", "page_number": 1, "excerpt": "BR-99"})]
    e = [make_rec("22.0 m", 22.0, {"document_id": 2, "filename": "e.xlsx", "source_type": "excel", "sheet_name": "S1", "row_number": 2, "cell_refs": {}})]

    strict = run_cross_document_validation(p, e, tolerances={"length_tolerance_m": 0.5})
    assert strict["summary"]["confirmed_conflicts_count"] == 1

    relaxed = run_cross_document_validation(p, e, tolerances={"length_tolerance_m": 2.5})
    assert relaxed["summary"]["confirmed_conflicts_count"] == 0
