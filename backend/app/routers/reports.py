"""Audit report export endpoints (PDF and CSV) backed by saved SQLite runs."""

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from app.services.report_service import (
    generate_audit_report_pdf,
    generate_findings_csv,
    load_run_report_context,
)

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/runs/{run_id}/pdf")
def download_run_report_pdf(run_id: int) -> Response:
    """Generate and download a branded PDF audit report for a saved run."""
    context = load_run_report_context(run_id)
    if context is None:
        raise HTTPException(status_code=404, detail="Validation run not found.")

    pdf_bytes = generate_audit_report_pdf(context)
    filename = f"dpr_integrityx_audit_run_{run_id}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )


@router.get("/runs/{run_id}/csv")
def download_run_findings_csv(run_id: int) -> Response:
    """Generate and download a CSV export of all findings for a saved run."""
    context = load_run_report_context(run_id)
    if context is None:
        raise HTTPException(status_code=404, detail="Validation run not found.")

    csv_bytes = generate_findings_csv(context)
    filename = f"dpr_integrityx_findings_run_{run_id}.csv"
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )
