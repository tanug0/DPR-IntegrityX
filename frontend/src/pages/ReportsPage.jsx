import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  Download,
  FileBarChart2,
  FileSpreadsheet,
  FileText,
  Loader2,
  Printer,
  RefreshCw,
} from 'lucide-react';
import { formatTimestamp, listDocuments } from '../api/documentsApi.js';
import {
  downloadAuditReportPdf,
  downloadFindingsCsv,
} from '../api/reportsApi.js';
import {
  getValidationRun,
  listFindings,
  listValidationRuns,
} from '../api/validationApi.js';
import {
  CategoryBadge,
  ConfidenceBadge,
  ReviewStatusBadge,
  SeverityBadge,
} from '../components/FindingBadges.jsx';

function formatExcelRef(source) {
  if (!source || !source.sheet_name) return 'Not present';
  const refs = source.cell_refs
    ? Object.values(source.cell_refs).join(', ')
    : '';
  return `${source.sheet_name} · Row ${source.row_number}${refs ? ` (${refs})` : ''}`;
}

function formatPdfRef(source) {
  if (!source || !source.page_number) return 'Not present';
  return `Page ${source.page_number}`;
}

export default function ReportsPage() {
  const [runsState, setRunsState] = useState({
    loading: true,
    error: null,
    runs: [],
  });
  const [selectedRunId, setSelectedRunId] = useState('');
  const [reportState, setReportState] = useState({
    loading: false,
    error: null,
    runDetail: null,
    findings: [],
    docsById: {},
  });
  const [exportState, setExportState] = useState({
    downloadingPdf: false,
    downloadingCsv: false,
    error: null,
  });

  const loadRunReport = useCallback(async (runId) => {
    if (!runId) return;
    setReportState((prev) => ({ ...prev, loading: true, error: null }));
    setExportState((prev) => ({ ...prev, error: null }));
    try {
      const [runDetail, findingsRes, docsRes] = await Promise.all([
        getValidationRun(runId),
        listFindings({ runId }),
        listDocuments().catch(() => ({ documents: [] })),
      ]);

      const docsMap = {};
      for (const d of docsRes.documents || []) {
        docsMap[d.id] = d;
      }

      // Preserve chronological order from runDetail if available, fallback to findingsRes
      const findings =
        findingsRes.findings && findingsRes.findings.length > 0
          ? [...findingsRes.findings].reverse()
          : runDetail.findings || [];

      setReportState({
        loading: false,
        error: null,
        runDetail,
        findings,
        docsById: docsMap,
      });
    } catch (err) {
      setReportState({
        loading: false,
        error: err.message || 'Failed to load audit report details.',
        runDetail: null,
        findings: [],
        docsById: {},
      });
    }
  }, []);

  const loadRuns = useCallback(async () => {
    setRunsState({ loading: true, error: null, runs: [] });
    try {
      const res = await listValidationRuns();
      const runs = res.runs || [];
      setRunsState({ loading: false, error: null, runs });

      if (runs.length > 0) {
        const latestId = String(runs[0].id);
        setSelectedRunId(latestId);
        await loadRunReport(latestId);
      } else {
        setSelectedRunId('');
        setReportState({
          loading: false,
          error: null,
          runDetail: null,
          findings: [],
          docsById: {},
        });
      }
    } catch (err) {
      setRunsState({
        loading: false,
        error: err.message || 'Unable to load validation runs.',
        runs: [],
      });
    }
  }, [loadRunReport]);

  useEffect(() => {
    loadRuns();
  }, [loadRuns]);

  const handleSelectRun = async (runId) => {
    setSelectedRunId(runId);
    await loadRunReport(runId);
  };

  const handleDownloadPdf = async () => {
    if (!selectedRunId) return;
    setExportState((prev) => ({ ...prev, downloadingPdf: true, error: null }));
    try {
      await downloadAuditReportPdf(selectedRunId);
    } catch (err) {
      setExportState((prev) => ({
        ...prev,
        error: err.message || 'Failed to download PDF report.',
      }));
    } finally {
      setExportState((prev) => ({ ...prev, downloadingPdf: false }));
    }
  };

  const handleDownloadCsv = async () => {
    if (!selectedRunId) return;
    setExportState((prev) => ({ ...prev, downloadingCsv: true, error: null }));
    try {
      await downloadFindingsCsv(selectedRunId);
    } catch (err) {
      setExportState((prev) => ({
        ...prev,
        error: err.message || 'Failed to download CSV findings.',
      }));
    } finally {
      setExportState((prev) => ({ ...prev, downloadingCsv: false }));
    }
  };

  const severityCounts = useMemo(() => {
    const counts = { high: 0, medium: 0, low: 0 };
    for (const f of reportState.findings) {
      if (f.severity in counts) counts[f.severity] += 1;
    }
    return counts;
  }, [reportState.findings]);

  const reviewCounts = useMemo(() => {
    const counts = { open: 0, acknowledged: 0, resolved: 0, dismissed: 0 };
    for (const f of reportState.findings) {
      if (f.review_status in counts) counts[f.review_status] += 1;
    }
    return counts;
  }, [reportState.findings]);

  if (runsState.loading) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-slate-200 bg-white p-12 text-slate-600 shadow-xs">
        <Loader2 className="h-6 w-6 animate-spin text-sky-600" />
        <p className="mt-2 text-xs font-medium">
          Loading saved validation runs for Audit Reports...
        </p>
      </div>
    );
  }

  if (runsState.error) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-xs text-rose-900">
        <div className="flex items-start justify-between gap-4">
          <div className="flex items-start gap-2.5">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <div>
              <p className="font-semibold">Unable to load audit reports</p>
              <p className="mt-1">{runsState.error}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={loadRuns}
            className="inline-flex items-center gap-1.5 rounded-lg border border-rose-300 bg-white px-3 py-1.5 text-xs font-medium text-rose-800 hover:bg-rose-100"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (runsState.runs.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white p-12 text-center shadow-xs">
        <div className="rounded-full bg-slate-100 p-3 text-slate-400">
          <FileBarChart2 className="h-6 w-6" />
        </div>
        <h2 className="mt-3 text-base font-semibold text-slate-900">
          No validation runs available yet
        </h2>
        <p className="mt-1 max-w-md text-xs text-slate-500">
          Audit reports are generated directly from completed validation runs.
          Upload documents on the Documents page and execute a validation run on
          the Validation page to view and export reports.
        </p>
      </div>
    );
  }

  const run = reportState.runDetail;
  const pdfDocMeta = run ? reportState.docsById[run.pdf_document_id] : null;
  const excelDocMeta = run ? reportState.docsById[run.excel_document_id] : null;
  const missingSourceNotice =
    run && (!pdfDocMeta || !excelDocMeta)
      ? 'One or more source document records could not be resolved in the Documents list; displaying persisted validation run and findings stored in SQLite.'
      : null;

  return (
    <div className="space-y-6">
      {/* Control bar (hidden when printing) */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs print:hidden">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="min-w-0 flex-1">
            <label
              htmlFor="report-run-select"
              className="block text-xs font-medium text-slate-600"
            >
              Select Validation Run
            </label>
            <div className="mt-1.5 flex flex-wrap items-center gap-2">
              <select
                id="report-run-select"
                value={selectedRunId}
                onChange={(e) => handleSelectRun(e.target.value)}
                disabled={reportState.loading}
                className="w-full max-w-xl rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900"
              >
                {runsState.runs.map((r) => (
                  <option key={r.id} value={r.id}>
                    Run #{r.id} — {r.pdf_filename} vs {r.excel_filename} (
                    {formatTimestamp(r.created_at)})
                  </option>
                ))}
              </select>
              <button
                type="button"
                onClick={loadRuns}
                disabled={reportState.loading}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
              >
                <RefreshCw
                  className={`h-3.5 w-3.5 ${reportState.loading ? 'animate-spin' : ''}`}
                />
                Refresh
              </button>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleDownloadPdf}
              disabled={!run || exportState.downloadingPdf || reportState.loading}
              className="inline-flex items-center gap-2 rounded-lg bg-sky-600 px-4 py-2 text-xs font-medium text-white shadow-xs hover:bg-sky-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {exportState.downloadingPdf ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Download className="h-4 w-4" />
              )}
              Download PDF Report
            </button>

            <button
              type="button"
              onClick={handleDownloadCsv}
              disabled={!run || exportState.downloadingCsv || reportState.loading}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {exportState.downloadingCsv ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <FileSpreadsheet className="h-4 w-4" />
              )}
              Download CSV Findings
            </button>

            <button
              type="button"
              onClick={() => window.print()}
              disabled={!run || reportState.loading}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Printer className="h-4 w-4" />
              Print
            </button>
          </div>
        </div>

        {exportState.error && (
          <div className="mt-4 flex items-start gap-2.5 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-900">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{exportState.error}</span>
          </div>
        )}
      </section>

      {reportState.loading ? (
        <div className="flex flex-col items-center justify-center rounded-xl border border-slate-200 bg-white p-12 text-slate-600 shadow-xs">
          <Loader2 className="h-6 w-6 animate-spin text-sky-600" />
          <p className="mt-2 text-xs font-medium">
            Loading audit report for Validation Run #{selectedRunId}...
          </p>
        </div>
      ) : reportState.error ? (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-5 text-xs text-rose-900">
          <div className="flex items-start gap-2.5">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <div>
              <p className="font-semibold">Unable to load report details</p>
              <p className="mt-1">{reportState.error}</p>
            </div>
          </div>
        </div>
      ) : (
        run && (
          <>
            {/* Reports Dashboard Summary */}
            <section className="space-y-4 print:hidden">
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-base font-semibold text-slate-900">
                      Validation Run #{run.id} Summary
                    </h2>
                    <p className="mt-0.5 text-xs text-slate-500">
                      Executed {formatTimestamp(run.created_at)} · Status:{' '}
                      <span className="font-medium capitalize text-slate-700">
                        {run.status}
                      </span>
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-3 text-xs text-slate-600">
                    <span className="inline-flex items-center gap-1.5 rounded-md bg-slate-100 px-2.5 py-1">
                      <FileText className="h-3.5 w-3.5 text-slate-500" />
                      {run.pdf_filename}
                    </span>
                    <span className="inline-flex items-center gap-1.5 rounded-md bg-slate-100 px-2.5 py-1">
                      <FileSpreadsheet className="h-3.5 w-3.5 text-slate-500" />
                      {run.excel_filename}
                    </span>
                  </div>
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-6">
                <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                  <p className="text-xs font-medium text-slate-500">
                    Extracted Records
                  </p>
                  <p className="mt-1 text-lg font-semibold text-slate-900">
                    {run.summary.pdf_records_count} PDF /{' '}
                    {run.summary.excel_records_count} XLS
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                  <p className="text-xs font-medium text-slate-500">
                    Matched Structures
                  </p>
                  <p className="mt-1 text-lg font-semibold text-emerald-700">
                    {run.summary.matched_count}
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                  <p className="text-xs font-medium text-slate-500">
                    Confirmed Conflicts
                  </p>
                  <p className="mt-1 text-lg font-semibold text-rose-700">
                    {run.summary.confirmed_conflicts_count}
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                  <p className="text-xs font-medium text-slate-500">
                    Missing Records
                  </p>
                  <p className="mt-1 text-lg font-semibold text-orange-700">
                    {run.summary.missing_count}
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                  <p className="text-xs font-medium text-slate-500">
                    Ambiguous / Uncertain
                  </p>
                  <p className="mt-1 text-lg font-semibold text-amber-700">
                    {run.summary.ambiguous_count} /{' '}
                    {run.summary.uncertain_findings_count}
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                  <p className="text-xs font-medium text-slate-500">
                    By Severity (H / M / L)
                  </p>
                  <p className="mt-1 text-lg font-semibold text-slate-900">
                    <span className="text-rose-700">{severityCounts.high}</span>
                    {' / '}
                    <span className="text-amber-700">
                      {severityCounts.medium}
                    </span>
                    {' / '}
                    <span className="text-slate-600">{severityCounts.low}</span>
                  </p>
                </div>
              </div>
            </section>

            {/* Detailed Printable Audit Report */}
            <article className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs print:rounded-none print:border-0 print:shadow-none">
              {/* Branded Report Banner */}
              <div className="bg-slate-900 px-6 py-5 text-white">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-sky-300">
                  DPR IntegrityX · Evidence-Linked Highway DPR Audit
                </p>
                <h2 className="mt-1 text-xl font-bold tracking-tight">
                  Cross-Document Audit Report — Validation Run #{run.id}
                </h2>
                <p className="mt-1 text-xs text-slate-300">
                  Run Date: {formatTimestamp(run.created_at)} · PDF:{' '}
                  {run.pdf_filename} · Excel: {run.excel_filename}
                </p>
              </div>

              <div className="space-y-8 p-6 sm:p-8">
                {missingSourceNotice && (
                  <div className="flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                    <span>{missingSourceNotice}</span>
                  </div>
                )}

                {/* 1. Executive Summary */}
                <section className="space-y-3">
                  <h3 className="border-b border-slate-200 pb-2 text-sm font-semibold text-slate-900">
                    1. Executive Summary
                  </h3>
                  <p className="text-xs leading-relaxed text-slate-700">
                    This audit report documents deterministic cross-document
                    comparison results between{' '}
                    <strong>{run.pdf_filename}</strong> (PDF DPR Report) and{' '}
                    <strong>{run.excel_filename}</strong> (Excel Technical
                    Schedule) for Validation Run #{run.id}. A total of{' '}
                    <strong>{run.summary.pdf_records_count}</strong> structure
                    record(s) were extracted from the PDF and{' '}
                    <strong>{run.summary.excel_records_count}</strong> from the
                    Excel workbook, yielding{' '}
                    <strong>{run.summary.matched_count}</strong> paired
                    structure(s) and{' '}
                    <strong>{run.summary.findings_count}</strong> recorded
                    finding(s):{' '}
                    <strong>{run.summary.confirmed_conflicts_count}</strong>{' '}
                    confirmed conflict(s),{' '}
                    <strong>{run.summary.missing_count}</strong> missing
                    record(s), and{' '}
                    <strong>{run.summary.uncertain_findings_count}</strong>{' '}
                    uncertain/ambiguous item(s).
                  </p>

                  <div className="grid gap-3 rounded-lg border border-slate-200 bg-slate-50 p-4 text-xs sm:grid-cols-2">
                    <div>
                      <p className="font-semibold text-slate-800">
                        Findings by Severity
                      </p>
                      <p className="mt-1 text-slate-600">
                        High: <strong>{severityCounts.high}</strong> · Medium:{' '}
                        <strong>{severityCounts.medium}</strong> · Low:{' '}
                        <strong>{severityCounts.low}</strong>
                      </p>
                    </div>
                    <div>
                      <p className="font-semibold text-slate-800">
                        Findings by Review Status
                      </p>
                      <p className="mt-1 text-slate-600">
                        Open: <strong>{reviewCounts.open}</strong> ·
                        Acknowledged: <strong>{reviewCounts.acknowledged}</strong>{' '}
                        · Resolved: <strong>{reviewCounts.resolved}</strong> ·
                        Dismissed: <strong>{reviewCounts.dismissed}</strong>
                      </p>
                    </div>
                  </div>
                </section>

                {/* 2. Validation Methodology */}
                <section className="space-y-3">
                  <h3 className="border-b border-slate-200 pb-2 text-sm font-semibold text-slate-900">
                    2. Validation Methodology &amp; Applied Tolerances
                  </h3>
                  <ul className="list-disc space-y-1.5 pl-5 text-xs leading-relaxed text-slate-700">
                    <li>
                      <strong>Deterministic Extraction:</strong> PDF records are
                      extracted page-by-page using PyMuPDF and Excel schedule
                      rows are parsed with Pandas/openpyxl while preserving
                      source filenames, page numbers, sheet names, row numbers,
                      and cell references.
                    </li>
                    <li>
                      <strong>Unit Normalization:</strong> Explicit length,
                      width, and chainage units (<code>km</code>, <code>m</code>
                      , <code>cm</code>, <code>mm</code>, <code>km+m</code>)
                      are normalized to meters prior to comparison while
                      retaining raw strings. Missing units are never assumed and
                      are classified separately as uncertain extraction.
                    </li>
                    <li>
                      <strong>Record Matching:</strong> Records are matched
                      primarily on normalized Structure ID, followed by Chainage
                      plus supporting attributes when an ID is absent. Duplicate
                      IDs or multi-candidate chainage overlaps are flagged as
                      ambiguous rather than forcing a match.
                    </li>
                    <li>
                      <strong>Configured Tolerances:</strong> Chainage conflict
                      tolerance: &plusmn;{run.tolerances.chainage_tolerance_m}{' '}
                      m · Chainage match window: &plusmn;
                      {run.tolerances.chainage_match_window_m} m · Length
                      tolerance: &plusmn;{run.tolerances.length_tolerance_m} m ·
                      Width tolerance: &plusmn;{run.tolerances.width_tolerance_m}{' '}
                      m.
                    </li>
                  </ul>
                </section>

                {/* 3. Document Comparison Summary */}
                <section className="space-y-3">
                  <h3 className="border-b border-slate-200 pb-2 text-sm font-semibold text-slate-900">
                    3. Document Comparison Summary
                  </h3>

                  <div className="overflow-x-auto rounded-lg border border-slate-200">
                    <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                      <thead className="bg-slate-50 text-slate-600">
                        <tr>
                          <th className="px-4 py-2.5 font-semibold">
                            Source Role
                          </th>
                          <th className="px-4 py-2.5 font-semibold">
                            Document ID
                          </th>
                          <th className="px-4 py-2.5 font-semibold">Filename</th>
                          <th className="px-4 py-2.5 font-semibold">
                            Extracted Records
                          </th>
                          <th className="px-4 py-2.5 font-semibold">
                            Record Status
                          </th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        <tr>
                          <td className="px-4 py-2.5 font-medium text-slate-900">
                            PDF DPR Report
                          </td>
                          <td className="px-4 py-2.5 text-slate-600">
                            #{run.pdf_document_id}
                          </td>
                          <td className="px-4 py-2.5 text-slate-800">
                            {run.pdf_filename}
                          </td>
                          <td className="px-4 py-2.5 text-slate-700">
                            {run.summary.pdf_records_count}
                          </td>
                          <td className="px-4 py-2.5 text-slate-600">
                            {pdfDocMeta
                              ? `Available (${pdfDocMeta.processing_status})`
                              : 'Source record unavailable'}
                          </td>
                        </tr>
                        <tr>
                          <td className="px-4 py-2.5 font-medium text-slate-900">
                            Excel Technical Schedule
                          </td>
                          <td className="px-4 py-2.5 text-slate-600">
                            #{run.excel_document_id}
                          </td>
                          <td className="px-4 py-2.5 text-slate-800">
                            {run.excel_filename}
                          </td>
                          <td className="px-4 py-2.5 text-slate-700">
                            {run.summary.excel_records_count}
                          </td>
                          <td className="px-4 py-2.5 text-slate-600">
                            {excelDocMeta
                              ? `Available (${excelDocMeta.processing_status})`
                              : 'Source record unavailable'}
                          </td>
                        </tr>
                      </tbody>
                    </table>
                  </div>

                  {run.matched_structures &&
                    run.matched_structures.length > 0 && (
                      <div className="overflow-x-auto rounded-lg border border-slate-200">
                        <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                          <thead className="bg-slate-50 text-slate-600">
                            <tr>
                              <th className="px-4 py-2.5 font-semibold">
                                Matched Structure
                              </th>
                              <th className="px-4 py-2.5 font-semibold">
                                Match Method
                              </th>
                              <th className="px-4 py-2.5 font-semibold">
                                PDF Location
                              </th>
                              <th className="px-4 py-2.5 font-semibold">
                                Excel Location
                              </th>
                              <th className="px-4 py-2.5 font-semibold">
                                Comparison Outcome
                              </th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-100">
                            {run.matched_structures.map((m, idx) => (
                              <tr key={`${m.structure_id}-${idx}`}>
                                <td className="px-4 py-2.5 font-semibold text-slate-900">
                                  {m.structure_id}
                                </td>
                                <td className="px-4 py-2.5 text-slate-700">
                                  {m.match_method} ({m.match_confidence})
                                </td>
                                <td className="px-4 py-2.5 text-slate-600">
                                  Page{' '}
                                  {m.pdf_record?.source?.page_number ?? '—'}
                                </td>
                                <td className="px-4 py-2.5 text-slate-600">
                                  {m.excel_record?.source?.sheet_name ?? '—'} ·
                                  Row {m.excel_record?.source?.row_number ?? '—'}
                                </td>
                                <td className="px-4 py-2.5 text-slate-700">
                                  {m.finding_count === 0
                                    ? 'Clean Match'
                                    : `${m.finding_count} finding(s) (${m.conflict_count} conflict)`}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                </section>

                {/* 4. All Findings */}
                <section className="space-y-3">
                  <h3 className="border-b border-slate-200 pb-2 text-sm font-semibold text-slate-900">
                    4. Detailed Findings ({reportState.findings.length})
                  </h3>

                  {reportState.findings.length === 0 ? (
                    <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-xs text-emerald-900">
                      No discrepancies, missing records, or uncertain matches
                      were flagged in this validation run.
                    </div>
                  ) : (
                    <div className="space-y-4">
                      {reportState.findings.map((f) => (
                        <div
                          key={f.id}
                          className="overflow-hidden rounded-lg border border-slate-200 break-inside-avoid"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-slate-50 px-4 py-2.5">
                            <div>
                              <span className="text-xs font-semibold text-slate-900">
                                {f.finding_code} · {f.structure_id}
                              </span>
                              <span className="ml-2 text-xs text-slate-500">
                                Parameter:{' '}
                                <strong className="capitalize text-slate-700">
                                  {f.parameter.replace('_', ' ')}
                                </strong>
                              </span>
                            </div>
                            <div className="flex flex-wrap items-center gap-1.5">
                              <SeverityBadge severity={f.severity} />
                              <CategoryBadge category={f.finding_category} />
                              <ConfidenceBadge confidence={f.confidence} />
                              <ReviewStatusBadge status={f.review_status} />
                            </div>
                          </div>

                          <div className="grid gap-3 p-4 text-xs sm:grid-cols-2">
                            <div>
                              <p className="font-medium text-slate-500">
                                PDF Value &amp; Reference
                              </p>
                              <p className="mt-0.5 font-semibold text-slate-900">
                                {f.pdf_value || '—'}
                              </p>
                              <p className="mt-0.5 text-slate-600">
                                {formatPdfRef(f.pdf_source)}
                              </p>
                            </div>
                            <div>
                              <p className="font-medium text-slate-500">
                                Excel Value &amp; Reference
                              </p>
                              <p className="mt-0.5 font-semibold text-slate-900">
                                {f.excel_value || '—'}
                              </p>
                              <p className="mt-0.5 text-slate-600">
                                {formatExcelRef(f.excel_source)}
                              </p>
                            </div>
                            <div className="sm:col-span-2">
                              <p className="font-medium text-slate-500">
                                Explanation ({f.rule})
                              </p>
                              <p className="mt-0.5 text-slate-800">
                                {f.explanation}
                              </p>
                            </div>
                            <div className="sm:col-span-2">
                              <p className="font-medium text-slate-500">
                                Suggested Verification Action
                              </p>
                              <p className="mt-0.5 text-slate-800">
                                {f.suggested_action}
                              </p>
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </section>

                {/* 5. Known Limitations & Disclaimer */}
                <section className="space-y-3">
                  <h3 className="border-b border-slate-200 pb-2 text-sm font-semibold text-slate-900">
                    5. Known Limitations &amp; Disclaimer
                  </h3>
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-4 text-xs leading-relaxed text-slate-700">
                    <ul className="list-disc space-y-1 pl-4">
                      <li>
                        Results in this report are derived deterministically
                        from the uploaded source documents only; no external
                        NHAI, IRC, or MoRTH datasets are integrated.
                      </li>
                      <li>
                        Scanned or image-only PDF pages without an embedded text
                        layer are not OCR-processed; missing values and missing
                        units are never assumed or fabricated.
                      </li>
                      <li>
                        Every flagged conflict or missing record must be
                        independently verified by an engineer against signed
                        General Arrangement Drawings (GADs), DPR chapters, and
                        BOQ sheets.
                      </li>
                    </ul>
                  </div>
                </section>
              </div>
            </article>
          </>
        )
      )}
    </div>
  );
}
