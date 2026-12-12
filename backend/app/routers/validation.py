"""Validation run execution and persistence endpoints."""

import json
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app import config
from app.database import db_session
from app.services.structure_extractor import (
    extract_structures_from_excel_rows,
    extract_structures_from_pdf_pages,
)
from app.services.validation_engine import run_cross_document_validation

router = APIRouter(prefix="/validation", tags=["validation"])


class ToleranceConfig(BaseModel):
    chainage_tolerance_m: Optional[float] = Field(default=None, ge=0.0)
    chainage_match_window_m: Optional[float] = Field(default=None, ge=0.0)
    length_tolerance_m: Optional[float] = Field(default=None, ge=0.0)
    width_tolerance_m: Optional[float] = Field(default=None, ge=0.0)


class RunValidationRequest(BaseModel):
    pdf_document_id: int
    excel_document_id: int
    tolerances: Optional[ToleranceConfig] = None


def serialize_finding_row(row) -> dict:
    """Serialize a validation_findings SQLite row into an API dictionary."""
    data = {
        "id": row["id"],
        "run_id": row["run_id"],
        "finding_code": row["finding_code"],
        "structure_id": row["structure_id"],
        "parameter": row["parameter"],
        "pdf_value": row["pdf_value"],
        "excel_value": row["excel_value"],
        "pdf_source": json.loads(row["pdf_source_json"]) if row["pdf_source_json"] else None,
        "excel_source": json.loads(row["excel_source_json"]) if row["excel_source_json"] else None,
        "rule": row["rule"],
        "finding_category": row["finding_category"],
        "severity": row["severity"],
        "confidence": row["confidence"],
        "explanation": row["explanation"],
        "suggested_action": row["suggested_action"],
        "review_status": row["review_status"],
        "created_at": row["created_at"],
    }
    if "pdf_filename" in row.keys():
        data["pdf_filename"] = row["pdf_filename"]
    if "excel_filename" in row.keys():
        data["excel_filename"] = row["excel_filename"]
    return data


def _serialize_run_row(row, include_details: bool = False) -> dict:
    payload = {
        "id": row["id"],
        "pdf_document_id": row["pdf_document_id"],
        "excel_document_id": row["excel_document_id"],
        "pdf_filename": row["pdf_filename"],
        "excel_filename": row["excel_filename"],
        "status": row["status"],
        "tolerances": json.loads(row["tolerances_json"]),
        "summary": {
            "pdf_records_count": row["pdf_records_count"],
            "excel_records_count": row["excel_records_count"],
            "matched_count": row["matched_count"],
            "ambiguous_count": row["ambiguous_count"],
            "missing_count": row["missing_count"],
            "findings_count": row["findings_count"],
            "confirmed_conflicts_count": row["confirmed_conflicts_count"],
            "uncertain_findings_count": row["uncertain_findings_count"],
        },
        "error_message": row["error_message"],
        "created_at": row["created_at"],
    }
    if include_details:
        payload["matched_structures"] = json.loads(row["matched_structures_json"])
    return payload


@router.get("/defaults")
def get_validation_defaults() -> dict:
    """Return default validation tolerances."""
    return {"tolerances": dict(config.DEFAULT_VALIDATION_TOLERANCES)}


@router.post("/run", status_code=201)
def run_validation(request: RunValidationRequest) -> dict:
    """Extract structures from selected PDF and Excel docs and validate."""
    with db_session() as conn:
        pdf_doc = conn.execute(
            "SELECT * FROM documents WHERE id = ?;",
            (request.pdf_document_id,),
        ).fetchone()
        if pdf_doc is None:
            raise HTTPException(status_code=404, detail="Selected PDF document not found.")
        if pdf_doc["file_type"] != "pdf":
            raise HTTPException(
                status_code=400,
                detail=f"Document #{request.pdf_document_id} is '{pdf_doc['file_type']}', expected 'pdf'.",
            )
        if pdf_doc["processing_status"] != "extracted":
            raise HTTPException(
                status_code=400,
                detail=(
                    f"PDF document '{pdf_doc['original_filename']}' cannot be validated "
                    f"(status: {pdf_doc['processing_status']})."
                ),
            )

        excel_doc = conn.execute(
            "SELECT * FROM documents WHERE id = ?;",
            (request.excel_document_id,),
        ).fetchone()
        if excel_doc is None:
            raise HTTPException(status_code=404, detail="Selected Excel document not found.")
        if excel_doc["file_type"] not in {"xlsx", "xls"}:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Document #{request.excel_document_id} is '{excel_doc['file_type']}', "
                    "expected 'xlsx' or 'xls'."
                ),
            )
        if excel_doc["processing_status"] != "extracted":
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Excel document '{excel_doc['original_filename']}' cannot be validated "
                    f"(status: {excel_doc['processing_status']})."
                ),
            )

        pdf_pages = [
            dict(row)
            for row in conn.execute(
                "SELECT * FROM pdf_pages WHERE document_id = ? ORDER BY page_number ASC;",
                (request.pdf_document_id,),
            ).fetchall()
        ]
        excel_sheets = [
            dict(row)
            for row in conn.execute(
                "SELECT * FROM excel_sheets WHERE document_id = ? ORDER BY sheet_index ASC;",
                (request.excel_document_id,),
            ).fetchall()
        ]

        pdf_doc_dict = dict(pdf_doc)
        excel_doc_dict = dict(excel_doc)

    pdf_records = extract_structures_from_pdf_pages(pdf_doc_dict, pdf_pages)
    excel_records = extract_structures_from_excel_rows(excel_doc_dict, excel_sheets)

    tolerance_overrides = (
        request.tolerances.model_dump(exclude_none=True)
        if request.tolerances is not None
        else None
    )
    result = run_cross_document_validation(
        pdf_records=pdf_records,
        excel_records=excel_records,
        tolerances=tolerance_overrides,
    )
    summary = result["summary"]

    with db_session() as conn:
        cursor = conn.execute(
            """
            INSERT INTO validation_runs (
                pdf_document_id,
                excel_document_id,
                pdf_filename,
                excel_filename,
                status,
                tolerances_json,
                pdf_records_count,
                excel_records_count,
                matched_count,
                ambiguous_count,
                missing_count,
                findings_count,
                confirmed_conflicts_count,
                uncertain_findings_count,
                matched_structures_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                request.pdf_document_id,
                request.excel_document_id,
                pdf_doc_dict["original_filename"],
                excel_doc_dict["original_filename"],
                "completed",
                json.dumps(result["tolerances"]),
                summary["pdf_records_count"],
                summary["excel_records_count"],
                summary["matched_count"],
                summary["ambiguous_count"],
                summary["missing_count"],
                summary["findings_count"],
                summary["confirmed_conflicts_count"],
                summary["uncertain_findings_count"],
                json.dumps(result["matched_structures"]),
            ),
        )
        run_id = cursor.lastrowid

        for finding in result["findings"]:
            conn.execute(
                """
                INSERT INTO validation_findings (
                    run_id, finding_code, structure_id, parameter,
                    pdf_value, excel_value, pdf_source_json, excel_source_json,
                    rule, finding_category, severity, confidence,
                    explanation, suggested_action, review_status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    run_id,
                    finding["finding_code"],
                    finding["structure_id"],
                    finding["parameter"],
                    finding["pdf_value"],
                    finding["excel_value"],
                    json.dumps(finding["pdf_source"]) if finding["pdf_source"] else None,
                    json.dumps(finding["excel_source"]) if finding["excel_source"] else None,
                    finding["rule"],
                    finding["finding_category"],
                    finding["severity"],
                    finding["confidence"],
                    finding["explanation"],
                    finding["suggested_action"],
                    finding["review_status"],
                ),
            )

        run_row = conn.execute(
            "SELECT * FROM validation_runs WHERE id = ?;",
            (run_id,),
        ).fetchone()
        finding_rows = conn.execute(
            "SELECT * FROM validation_findings WHERE run_id = ? ORDER BY id ASC;",
            (run_id,),
        ).fetchall()

        payload = _serialize_run_row(run_row, include_details=True)
        payload["findings"] = [serialize_finding_row(r) for r in finding_rows]
        return payload


@router.get("/runs")
def list_validation_runs() -> dict:
    """List persisted validation runs from newest to oldest."""
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM validation_runs ORDER BY id DESC;"
        ).fetchall()
        return {
            "runs": [_serialize_run_row(r, include_details=False) for r in rows],
            "total": len(rows),
        }


@router.get("/runs/{run_id}")
def get_validation_run(run_id: int) -> dict:
    """Return full details, matched structures, and findings for a run."""
    with db_session() as conn:
        run_row = conn.execute(
            "SELECT * FROM validation_runs WHERE id = ?;",
            (run_id,),
        ).fetchone()
        if run_row is None:
            raise HTTPException(status_code=404, detail="Validation run not found.")

        finding_rows = conn.execute(
            "SELECT * FROM validation_findings WHERE run_id = ? ORDER BY id ASC;",
            (run_id,),
        ).fetchall()

        payload = _serialize_run_row(run_row, include_details=True)
        payload["findings"] = [serialize_finding_row(r) for r in finding_rows]
        return payload


@router.delete("/runs/{run_id}")
def delete_validation_run(run_id: int) -> dict:
    """Delete a validation run and its findings."""
    with db_session() as conn:
        row = conn.execute(
            "SELECT id FROM validation_runs WHERE id = ?;",
            (run_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Validation run not found.")
        conn.execute("DELETE FROM validation_runs WHERE id = ?;", (run_id,))
    return {"deleted": True, "id": run_id}
