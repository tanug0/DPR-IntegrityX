"""Audit report data assembly, CSV export, and PyMuPDF PDF generation."""

import csv
from datetime import datetime, timezone
import html
import io
import json
from pathlib import Path

import pymupdf

from app.database import db_session
from app.routers.validation import serialize_finding_row


def _format_cell_refs(source: dict | None) -> str:
    if not source or not source.get("cell_refs"):
        return ""
    return ", ".join(f"{k}:{v}" for k, v in source["cell_refs"].items())


def load_run_report_context(run_id: int) -> dict | None:
    """Load persisted validation run, findings, and source availability from SQLite."""
    with db_session() as conn:
        run_row = conn.execute(
            "SELECT * FROM validation_runs WHERE id = ?;",
            (run_id,),
        ).fetchone()
        if run_row is None:
            return None

        finding_rows = conn.execute(
            """
            SELECT f.*, r.pdf_filename, r.excel_filename
            FROM validation_findings f
            JOIN validation_runs r ON r.id = f.run_id
            WHERE f.run_id = ?
            ORDER BY f.id ASC;
            """,
            (run_id,),
        ).fetchall()

        pdf_doc_row = conn.execute(
            "SELECT id, original_filename, storage_path, processing_status FROM documents WHERE id = ?;",
            (run_row["pdf_document_id"],),
        ).fetchone()
        excel_doc_row = conn.execute(
            "SELECT id, original_filename, storage_path, processing_status FROM documents WHERE id = ?;",
            (run_row["excel_document_id"],),
        ).fetchone()

    findings = [serialize_finding_row(r) for r in finding_rows]
    matched_structures = json.loads(run_row["matched_structures_json"])
    tolerances = json.loads(run_row["tolerances_json"])

    severity_counts = {"high": 0, "medium": 0, "low": 0}
    status_counts = {"open": 0, "acknowledged": 0, "resolved": 0, "dismissed": 0}
    category_counts: dict[str, int] = {}

    for f in findings:
        sev = f["severity"]
        if sev in severity_counts:
            severity_counts[sev] += 1
        st = f["review_status"]
        if st in status_counts:
            status_counts[st] += 1
        cat = f["finding_category"]
        category_counts[cat] = category_counts.get(cat, 0) + 1

    def _source_status(doc_row, expected_name: str) -> dict:
        if doc_row is None:
            return {
                "filename": expected_name,
                "record_present": False,
                "file_on_disk": False,
                "status_note": "Source document record is no longer present in SQLite.",
            }
        storage_path = Path(doc_row["storage_path"]) if doc_row["storage_path"] else None
        on_disk = bool(storage_path and storage_path.exists() and storage_path.is_file())
        return {
            "id": doc_row["id"],
            "filename": doc_row["original_filename"],
            "record_present": True,
            "file_on_disk": on_disk,
            "processing_status": doc_row["processing_status"],
            "status_note": (
                "Source file available"
                if on_disk
                else "Source file is missing from uploads directory on disk; report built from stored extraction & validation records."
            ),
        }

    return {
        "run": {
            "id": run_row["id"],
            "pdf_document_id": run_row["pdf_document_id"],
            "excel_document_id": run_row["excel_document_id"],
            "pdf_filename": run_row["pdf_filename"],
            "excel_filename": run_row["excel_filename"],
            "status": run_row["status"],
            "tolerances": tolerances,
            "summary": {
                "pdf_records_count": run_row["pdf_records_count"],
                "excel_records_count": run_row["excel_records_count"],
                "matched_count": run_row["matched_count"],
                "ambiguous_count": run_row["ambiguous_count"],
                "missing_count": run_row["missing_count"],
                "findings_count": run_row["findings_count"],
                "confirmed_conflicts_count": run_row["confirmed_conflicts_count"],
                "uncertain_findings_count": run_row["uncertain_findings_count"],
            },
            "created_at": run_row["created_at"],
        },
        "source_availability": {
            "pdf": _source_status(pdf_doc_row, run_row["pdf_filename"]),
            "excel": _source_status(excel_doc_row, run_row["excel_filename"]),
        },
        "severity_counts": severity_counts,
        "review_status_counts": status_counts,
        "category_counts": category_counts,
        "matched_structures": matched_structures,
        "findings": findings,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
    }


def generate_findings_csv(context: dict) -> bytes:
    """Serialize all findings for a validation run into UTF-8 BOM CSV bytes."""
    run = context["run"]
    output = io.StringIO(newline="")
    writer = csv.writer(output)

    writer.writerow(
        [
            "run_id",
            "run_created_at",
            "pdf_filename",
            "excel_filename",
            "finding_id",
            "structure_id",
            "parameter",
            "rule",
            "category",
            "severity",
            "confidence",
            "review_status",
            "pdf_value",
            "pdf_page",
            "pdf_excerpt",
            "excel_value",
            "excel_sheet",
            "excel_row",
            "excel_cell_refs",
            "explanation",
            "suggested_action",
        ]
    )

    for f in context["findings"]:
        pdf_src = f.get("pdf_source") or {}
        xls_src = f.get("excel_source") or {}
        writer.writerow(
            [
                run["id"],
                run["created_at"],
                run["pdf_filename"],
                run["excel_filename"],
                f["finding_code"],
                f["structure_id"],
                f["parameter"],
                f["rule"],
                f["finding_category"],
                f["severity"],
                f["confidence"],
                f["review_status"],
                f.get("pdf_value") or "",
                pdf_src.get("page_number") or "",
                (pdf_src.get("excerpt") or "").replace("\r\n", " ").replace("\n", " "),
                f.get("excel_value") or "",
                xls_src.get("sheet_name") or "",
                xls_src.get("row_number") or "",
                _format_cell_refs(xls_src),
                f["explanation"],
                f["suggested_action"],
            ]
        )

    return output.getvalue().encode("utf-8-sig")


def _esc(val: object) -> str:
    if val is None or val == "":
        return "—"
    return html.escape(str(val))


def _build_report_html(context: dict) -> str:
    run = context["run"]
    summary = run["summary"]
    tol = run["tolerances"]
    sev = context["severity_counts"]
    rev = context["review_status_counts"]
    avail = context["source_availability"]
    matched = context["matched_structures"]
    findings = context["findings"]

    source_notes = []
    if not avail["pdf"]["file_on_disk"]:
        source_notes.append(f"PDF ({run['pdf_filename']}): {avail['pdf']['status_note']}")
    if not avail["excel"]["file_on_disk"]:
        source_notes.append(f"Excel ({run['excel_filename']}): {avail['excel']['status_note']}")
    source_warning_html = ""
    if source_notes:
        notes_li = "".join(f"<li>{_esc(n)}</li>" for n in source_notes)
        source_warning_html = f"""
        <div class="callout warn">
          <strong>Source Document Availability Notice</strong>
          <ul>{notes_li}</ul>
        </div>
        """

    matched_rows_html = ""
    if matched:
        for m in matched:
            p_page = m.get("pdf_record", {}).get("source", {}).get("page_number", "—")
            e_src = m.get("excel_record", {}).get("source", {})
            e_loc = f"{e_src.get('sheet_name', '—')} / Row {e_src.get('row_number', '—')}"
            status_text = (
                "Clean Match"
                if m.get("finding_count", 0) == 0
                else f"{m.get('finding_count', 0)} finding(s) ({m.get('conflict_count', 0)} conflict)"
            )
            matched_rows_html += f"""
            <tr>
              <td><strong>{_esc(m.get('structure_id'))}</strong></td>
              <td>{_esc(m.get('match_method'))} ({_esc(m.get('match_confidence'))})</td>
              <td>Page {_esc(p_page)}</td>
              <td>{_esc(e_loc)}</td>
              <td>{_esc(status_text)}</td>
            </tr>
            """
    else:
        matched_rows_html = '<tr><td colspan="5">No matched structures recorded for this run.</td></tr>'

    findings_html = ""
    if findings:
        for f in findings:
            pdf_src = f.get("pdf_source") or {}
            xls_src = f.get("excel_source") or {}
            pdf_loc = (
                f"Page {pdf_src['page_number']}"
                if pdf_src.get("page_number")
                else "Not present"
            )
            if xls_src.get("sheet_name"):
                refs = _format_cell_refs(xls_src)
                xls_loc = f"{xls_src['sheet_name']} · Row {xls_src.get('row_number', '—')}"
                if refs:
                    xls_loc += f" ({refs})"
            else:
                xls_loc = "Not present"

            sev_cls = f"sev-{f['severity']}"
            findings_html += f"""
            <table class="finding-wrapper">
              <tr>
                <td class="finding-wrapper-cell">
                  <table class="finding-card">
                    <tr>
                      <td colspan="4" class="finding-head">
                        <span class="finding-title">{_esc(f['finding_code'])} · {_esc(f['structure_id'])} · {_esc(f['parameter'].replace('_', ' ').title())}</span>
                        <span class="pill {sev_cls}">Severity: {_esc(f['severity'].upper())}</span>
                        <span class="pill">Category: {_esc(f['finding_category'].replace('_', ' '))}</span>
                        <span class="pill">Confidence: {_esc(f['confidence'])}</span>
                        <span class="pill">Status: {_esc(f['review_status'])}</span>
                      </td>
                    </tr>
                    <tr>
                      <th style="width: 18%;">PDF Value</th>
                      <td style="width: 32%;">{_esc(f.get('pdf_value'))}</td>
                      <th style="width: 18%;">Excel Value</th>
                      <td style="width: 32%;">{_esc(f.get('excel_value'))}</td>
                    </tr>
                    <tr>
                      <th>PDF Source</th>
                      <td>{_esc(pdf_loc)}</td>
                      <th>Excel Source</th>
                      <td>{_esc(xls_loc)}</td>
                    </tr>
                    <tr>
                      <th>Rule</th>
                      <td colspan="3">{_esc(f['rule'])}</td>
                    </tr>
                    <tr>
                      <th>Explanation</th>
                      <td colspan="3">{_esc(f['explanation'])}</td>
                    </tr>
                    <tr>
                      <th>Suggested Action</th>
                      <td colspan="3">{_esc(f['suggested_action'])}</td>
                    </tr>
                  </table>
                </td>
              </tr>
            </table>
            """
    else:
        findings_html = '<div class="callout ok">No discrepancies or missing records were found in this validation run.</div>'

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8" />
      <style>
        body {{
          font-family: Helvetica, Arial, sans-serif;
          font-size: 9.2pt;
          line-height: 1.4;
          color: #1e293b;
        }}
        .brand-bar {{
          background-color: #0f172a;
          color: #ffffff;
          padding: 14px 16px;
          border-radius: 4px;
          margin-bottom: 12px;
        }}
        .brand-kicker {{
          font-size: 8pt;
          color: #7dd3fc;
          text-transform: uppercase;
          letter-spacing: 0.8px;
          margin-bottom: 3px;
        }}
        .brand-title {{
          font-size: 16pt;
          font-weight: bold;
          margin: 0 0 4px 0;
        }}
        .brand-meta {{
          font-size: 8.5pt;
          color: #cbd5e1;
        }}
        h2 {{
          font-size: 11.5pt;
          color: #0f172a;
          border-bottom: 1.5px solid #cbd5e1;
          padding-bottom: 3px;
          margin: 14px 0 7px 0;
        }}
        p {{
          margin: 0 0 6px 0;
        }}
        ul {{
          margin: 4px 0 6px 16px;
          padding: 0;
        }}
        li {{
          margin-bottom: 2px;
        }}
        table {{
          width: 100%;
          border-collapse: collapse;
          margin-bottom: 10px;
          font-size: 8.5pt;
        }}
        th, td {{
          border: 1px solid #cbd5e1;
          padding: 5px 7px;
          vertical-align: top;
          text-align: left;
        }}
        th {{
          background-color: #f1f5f9;
          color: #334155;
          font-weight: bold;
        }}
        .metrics-grid td {{
          text-align: center;
          background-color: #f8fafc;
        }}
        .metric-num {{
          font-size: 13pt;
          font-weight: bold;
          color: #0f172a;
          display: block;
        }}
        .metric-lbl {{
          font-size: 7.5pt;
          color: #475569;
          text-transform: uppercase;
        }}
        .callout {{
          border: 1px solid #cbd5e1;
          background-color: #f8fafc;
          padding: 8px 10px;
          margin-bottom: 10px;
          font-size: 8.5pt;
        }}
        .callout.warn {{
          border-color: #fcd34d;
          background-color: #fffbeb;
          color: #78350f;
        }}
        .callout.ok {{
          border-color: #86efac;
          background-color: #f0fdf4;
          color: #14532d;
        }}
        .finding-wrapper {{
          width: 100%;
          border-collapse: collapse;
          margin-bottom: 10px;
          break-inside: avoid;
          page-break-inside: avoid;
        }}
        .finding-wrapper-cell {{
          border: none;
          padding: 0;
        }}
        .finding-card {{
          width: 100%;
          border-collapse: collapse;
          margin-bottom: 0;
        }}
        .finding-head {{
          background-color: #f1f5f9;
          padding: 6px 8px;
          border: 1px solid #cbd5e1;
        }}
        .finding-title {{
          font-weight: bold;
          font-size: 9pt;
          color: #0f172a;
          display: block;
          margin-bottom: 3px;
        }}
        .pill {{
          display: inline-block;
          border: 1px solid #cbd5e1;
          background-color: #ffffff;
          padding: 1px 6px;
          font-size: 7.5pt;
          margin-right: 4px;
        }}
        .sev-high {{
          border-color: #fca5a5;
          background-color: #fef2f2;
          color: #991b1b;
          font-weight: bold;
        }}
        .sev-medium {{
          border-color: #fcd34d;
          background-color: #fffbeb;
          color: #92400e;
          font-weight: bold;
        }}
        .sev-low {{
          border-color: #cbd5e1;
          background-color: #f8fafc;
          color: #334155;
        }}
        .kv-table {{
          margin: 0;
        }}
      </style>
    </head>
    <body>
      <div class="brand-bar">
        <div class="brand-kicker">DPR IntegrityX · Evidence-Linked Highway DPR Audit</div>
        <div class="brand-title">Cross-Document Validation Audit Report (Run #{run['id']})</div>
        <div class="brand-meta">
          Run Date: {_esc(run['created_at'])} &nbsp;|&nbsp;
          Generated: {_esc(context['generated_at'])} &nbsp;|&nbsp;
          Status: {_esc(run['status'].upper())}
        </div>
      </div>

      {source_warning_html}

      <h2>1. Executive Summary</h2>
      <p>
        This audit report summarizes deterministic cross-document checks between
        <strong>{_esc(run['pdf_filename'])}</strong> (PDF DPR Report) and
        <strong>{_esc(run['excel_filename'])}</strong> (Excel Technical Schedule) for
        Validation Run #{run['id']}. Across {summary['pdf_records_count']} extracted PDF structure record(s)
        and {summary['excel_records_count']} extracted Excel record(s),
        {summary['matched_count']} structure(s) were paired and {summary['findings_count']} total finding(s)
        were recorded ({summary['confirmed_conflicts_count']} confirmed conflict(s),
        {summary['missing_count']} missing record(s), and {summary['uncertain_findings_count']} uncertain/ambiguous item(s)).
      </p>

      <table class="metrics-grid">
        <tr>
          <td><span class="metric-num">{summary['pdf_records_count']} / {summary['excel_records_count']}</span><span class="metric-lbl">Extracted (PDF / Excel)</span></td>
          <td><span class="metric-num">{summary['matched_count']}</span><span class="metric-lbl">Matched Structures</span></td>
          <td><span class="metric-num">{summary['confirmed_conflicts_count']}</span><span class="metric-lbl">Confirmed Conflicts</span></td>
          <td><span class="metric-num">{summary['missing_count']}</span><span class="metric-lbl">Missing Records</span></td>
          <td><span class="metric-num">{summary['ambiguous_count']} / {summary['uncertain_findings_count']}</span><span class="metric-lbl">Ambiguous / Uncertain</span></td>
        </tr>
      </table>

      <table>
        <tr>
          <th>Severity Breakdown</th>
          <td>High: <strong>{sev['high']}</strong> &nbsp;|&nbsp; Medium: <strong>{sev['medium']}</strong> &nbsp;|&nbsp; Low: <strong>{sev['low']}</strong></td>
          <th>Review Status</th>
          <td>Open: <strong>{rev['open']}</strong> &nbsp;|&nbsp; Acknowledged: <strong>{rev['acknowledged']}</strong> &nbsp;|&nbsp; Resolved: <strong>{rev['resolved']}</strong> &nbsp;|&nbsp; Dismissed: <strong>{rev['dismissed']}</strong></td>
        </tr>
      </table>

      <h2>2. Validation Methodology &amp; Configured Tolerances</h2>
      <ul>
        <li><strong>Deterministic Extraction:</strong> PDF structure records were extracted page-by-page using PyMuPDF; Excel technical schedules were parsed row-by-row using Pandas and openpyxl with preserved sheet names, row numbers, and cell references.</li>
        <li><strong>Unit Normalization:</strong> Explicit units (km, m, cm, mm, km+m) were normalized to meters prior to comparison while preserving raw values. Missing units were never assumed and were flagged as uncertain extraction.</li>
        <li><strong>Record Matching:</strong> Records were paired using Structure ID first, followed by Chainage + supporting attributes within the configured match window. Duplicate or multi-candidate overlaps were flagged as ambiguous without forcing a match.</li>
        <li><strong>Applied Tolerances:</strong> Chainage conflict tolerance: &plusmn;{_esc(tol.get('chainage_tolerance_m'))} m &nbsp;|&nbsp; Chainage match window: &plusmn;{_esc(tol.get('chainage_match_window_m'))} m &nbsp;|&nbsp; Length tolerance: &plusmn;{_esc(tol.get('length_tolerance_m'))} m &nbsp;|&nbsp; Width tolerance: &plusmn;{_esc(tol.get('width_tolerance_m'))} m.</li>
      </ul>

      <h2>3. Document Comparison Summary</h2>
      <table>
        <tr>
          <th>Source Role</th>
          <th>Document ID</th>
          <th>Filename</th>
          <th>Extracted Records</th>
          <th>Source Availability</th>
        </tr>
        <tr>
          <td>PDF DPR Report</td>
          <td>#{run['pdf_document_id']}</td>
          <td>{_esc(run['pdf_filename'])}</td>
          <td>{summary['pdf_records_count']}</td>
          <td>{_esc(avail['pdf']['status_note'])}</td>
        </tr>
        <tr>
          <td>Excel Technical Schedule</td>
          <td>#{run['excel_document_id']}</td>
          <td>{_esc(run['excel_filename'])}</td>
          <td>{summary['excel_records_count']}</td>
          <td>{_esc(avail['excel']['status_note'])}</td>
        </tr>
      </table>

      <table>
        <tr>
          <th>Matched Structure ID</th>
          <th>Match Method &amp; Confidence</th>
          <th>PDF Location</th>
          <th>Excel Location</th>
          <th>Comparison Result</th>
        </tr>
        {matched_rows_html}
      </table>

      <h2>4. Detailed Audit Findings ({len(findings)})</h2>
      {findings_html}

      <h2>5. Known Limitations &amp; Disclaimer</h2>
      <div class="callout">
        <ul>
          <li>This report is generated deterministically from documents uploaded to the local DPR IntegrityX workspace and reflects only the records extracted from those files.</li>
          <li>Scanned or image-only PDF pages without an embedded text layer cannot be read without OCR; no missing text or missing units are fabricated or assumed.</li>
          <li>DPR IntegrityX does not claim official NHAI, IRC, or MoRTH database integration; reviewers must verify every flagged finding against original signed drawings, GADs, and BOQ schedules before taking engineering or contractual action.</li>
        </ul>
      </div>
    </body>
    </html>
    """


def generate_audit_report_pdf(context: dict) -> bytes:
    """Render a multi-page branded PDF audit report with page numbers using PyMuPDF."""
    report_html = _build_report_html(context)
    run_id = context["run"]["id"]

    raw_buf = io.BytesIO()
    story = pymupdf.Story(html=report_html)
    writer = pymupdf.DocumentWriter(raw_buf)
    try:
        # Reserve top/bottom margins for running header and page-number footer.
        story.write(
            writer,
            lambda _rect_num, _filled: (
                pymupdf.paper_rect("a4"),
                pymupdf.Rect(36, 48, 559, 796),
                None,
            ),
        )
    finally:
        writer.close()

    doc = pymupdf.open(stream=raw_buf.getvalue(), filetype="pdf")
    try:
        total_pages = doc.page_count
        for idx, page in enumerate(doc, start=1):
            # Subtle header line and running label
            page.draw_line(
                pymupdf.Point(36, 36),
                pymupdf.Point(559, 36),
                color=(0.8, 0.84, 0.88),
                width=0.6,
            )
            page.insert_text(
                pymupdf.Point(36, 31),
                f"DPR IntegrityX · Audit Report (Validation Run #{run_id})",
                fontsize=8,
                color=(0.39, 0.45, 0.55),
            )
            # Footer line and page numbering
            page.draw_line(
                pymupdf.Point(36, 806),
                pymupdf.Point(559, 806),
                color=(0.8, 0.84, 0.88),
                width=0.6,
            )
            page.insert_text(
                pymupdf.Point(36, 820),
                "Generated from persisted SQLite validation results",
                fontsize=8,
                color=(0.39, 0.45, 0.55),
            )
            page.insert_text(
                pymupdf.Point(500, 820),
                f"Page {idx} of {total_pages}",
                fontsize=8,
                color=(0.2, 0.25, 0.33),
            )
        return doc.tobytes(deflate=True)
    finally:
        doc.close()
