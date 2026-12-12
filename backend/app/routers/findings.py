"""Endpoints for querying and reviewing persisted validation findings."""

from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.database import db_session
from app.routers.validation import serialize_finding_row

router = APIRouter(prefix="/findings", tags=["findings"])


class UpdateFindingStatusRequest(BaseModel):
    review_status: Literal["open", "acknowledged", "resolved", "dismissed"]


@router.get("")
def list_findings(
    run_id: Optional[int] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    review_status: Optional[str] = Query(default=None),
    finding_category: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
) -> dict:
    """List persisted findings from SQLite with optional filters."""
    clauses = []
    params: list = []

    if run_id is not None:
        clauses.append("f.run_id = ?")
        params.append(run_id)
    if severity and severity != "all":
        clauses.append("f.severity = ?")
        params.append(severity)
    if review_status and review_status != "all":
        clauses.append("f.review_status = ?")
        params.append(review_status)
    if finding_category and finding_category != "all":
        clauses.append("f.finding_category = ?")
        params.append(finding_category)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        clauses.append(
            "(f.structure_id LIKE ? OR f.parameter LIKE ? OR f.rule LIKE ? OR f.explanation LIKE ?)"
        )
        params.extend([pattern, pattern, pattern, pattern])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with db_session() as conn:
        rows = conn.execute(
            f"""
            SELECT f.*, r.pdf_filename, r.excel_filename
            FROM validation_findings f
            JOIN validation_runs r ON r.id = f.run_id
            {where_sql}
            ORDER BY f.id DESC;
            """,
            params,
        ).fetchall()

        summary_where = "WHERE run_id = ?" if run_id is not None else ""
        summary_params = [run_id] if run_id is not None else []
        all_summary = conn.execute(
            f"""
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN severity = 'high' THEN 1 ELSE 0 END) AS high_count,
                SUM(CASE WHEN severity = 'medium' THEN 1 ELSE 0 END) AS medium_count,
                SUM(CASE WHEN severity = 'low' THEN 1 ELSE 0 END) AS low_count,
                SUM(CASE WHEN review_status = 'open' THEN 1 ELSE 0 END) AS open_count,
                SUM(CASE WHEN finding_category = 'confirmed_conflict' THEN 1 ELSE 0 END) AS confirmed_conflicts
            FROM validation_findings
            {summary_where};
            """,
            summary_params,
        ).fetchone()

        return {
            "findings": [serialize_finding_row(r) for r in rows],
            "total": len(rows),
            "summary": {
                "total": all_summary["total"] or 0,
                "high": all_summary["high_count"] or 0,
                "medium": all_summary["medium_count"] or 0,
                "low": all_summary["low_count"] or 0,
                "open": all_summary["open_count"] or 0,
                "confirmed_conflicts": all_summary["confirmed_conflicts"] or 0,
            },
        }


@router.patch("/{finding_id}")
def update_finding_status(
    finding_id: int,
    payload: UpdateFindingStatusRequest,
) -> dict:
    """Update the review status of a stored finding."""
    with db_session() as conn:
        existing = conn.execute(
            "SELECT id FROM validation_findings WHERE id = ?;",
            (finding_id,),
        ).fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail="Finding not found.")

        conn.execute(
            "UPDATE validation_findings SET review_status = ? WHERE id = ?;",
            (payload.review_status, finding_id),
        )
        updated = conn.execute(
            """
            SELECT f.*, r.pdf_filename, r.excel_filename
            FROM validation_findings f
            JOIN validation_runs r ON r.id = f.run_id
            WHERE f.id = ?;
            """,
            (finding_id,),
        ).fetchone()
        return serialize_finding_row(updated)
