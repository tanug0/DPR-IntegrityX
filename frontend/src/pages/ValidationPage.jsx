import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Eye,
  Loader2,
  Play,
  SlidersHorizontal,
} from 'lucide-react';
import { formatTimestamp, listDocuments } from '../api/documentsApi.js';
import {
  getValidationDefaults,
  getValidationRun,
  listValidationRuns,
  runValidation,
  updateFindingStatus,
} from '../api/validationApi.js';
import EvidenceModal from '../components/EvidenceModal.jsx';
import {
  CategoryBadge,
  ConfidenceBadge,
  SeverityBadge,
  formatSourceCitation,
} from '../components/FindingBadges.jsx';

export default function ValidationPage() {
  const [docs, setDocs] = useState([]);
  const [runs, setRuns] = useState([]);
  const [loadingInit, setLoadingInit] = useState(true);
  const [initError, setInitError] = useState(null);

  const [selectedPdfId, setSelectedPdfId] = useState('');
  const [selectedExcelId, setSelectedExcelId] = useState('');
  const [showTolerances, setShowTolerances] = useState(false);
  const [tolerances, setTolerances] = useState({
    chainage_tolerance_m: 5,
    chainage_match_window_m: 25,
    length_tolerance_m: 0.5,
    width_tolerance_m: 0.1,
  });

  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState(null);
  const [activeRun, setActiveRun] = useState(null);
  const [loadingRun, setLoadingRun] = useState(false);

  const [severityFilter, setSeverityFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');
  const [categoryFilter, setCategoryFilter] = useState('all');

  const [modalFinding, setModalFinding] = useState(null);
  const [modalMatch, setModalMatch] = useState(null);

  const pdfDocs = useMemo(
    () =>
      docs.filter(
        (d) => d.file_type === 'pdf' && d.processing_status === 'extracted'
      ),
    [docs]
  );

  const excelDocs = useMemo(
    () =>
      docs.filter(
        (d) =>
          (d.file_type === 'xlsx' || d.file_type === 'xls') &&
          d.processing_status === 'extracted'
      ),
    [docs]
  );

  const loadInitialData = useCallback(async () => {
    setLoadingInit(true);
    setInitError(null);
    try {
      const [docsRes, runsRes, defaultsRes] = await Promise.all([
        listDocuments(),
        listValidationRuns(),
        getValidationDefaults(),
      ]);
      const fetchedDocs = docsRes.documents || [];
      const fetchedRuns = runsRes.runs || [];
      setDocs(fetchedDocs);
      setRuns(fetchedRuns);
      if (defaultsRes) {
        setTolerances(defaultsRes);
      }

      const firstPdf = fetchedDocs.find(
        (d) => d.file_type === 'pdf' && d.processing_status === 'extracted'
      );
      const firstExcel = fetchedDocs.find(
        (d) =>
          (d.file_type === 'xlsx' || d.file_type === 'xls') &&
          d.processing_status === 'extracted'
      );
      setSelectedPdfId((prev) => prev || (firstPdf ? String(firstPdf.id) : ''));
      setSelectedExcelId((prev) =>
        prev || (firstExcel ? String(firstExcel.id) : '')
      );

      if (fetchedRuns.length > 0 && !activeRun) {
        const latestDetail = await getValidationRun(fetchedRuns[0].id);
        setActiveRun(latestDetail);
      }
    } catch (err) {
      setInitError(err.message || 'Failed to load validation workspace.');
    } finally {
      setLoadingInit(false);
    }
  }, []);

  useEffect(() => {
    loadInitialData();
  }, [loadInitialData]);

  const handleRunValidation = async (e) => {
    e.preventDefault();
    if (!selectedPdfId || !selectedExcelId) {
      setRunError('Select both an extracted PDF report and an extracted Excel schedule.');
      return;
    }

    setRunning(true);
    setRunError(null);
    try {
      const payload = await runValidation({
        pdfDocumentId: selectedPdfId,
        excelDocumentId: selectedExcelId,
        tolerances: {
          chainage_tolerance_m: Number(tolerances.chainage_tolerance_m),
          chainage_match_window_m: Number(tolerances.chainage_match_window_m),
          length_tolerance_m: Number(tolerances.length_tolerance_m),
          width_tolerance_m: Number(tolerances.width_tolerance_m),
        },
      });
      setActiveRun(payload);
      const runsRes = await listValidationRuns();
      setRuns(runsRes.runs || []);
    } catch (err) {
      setRunError(err.message || 'Validation run failed.');
    } finally {
      setRunning(false);
    }
  };

  const handleSelectRun = async (runId) => {
    setLoadingRun(true);
    setRunError(null);
    try {
      const detail = await getValidationRun(runId);
      setActiveRun(detail);
    } catch (err) {
      setRunError(err.message || 'Unable to load validation run.');
    } finally {
      setLoadingRun(false);
    }
  };

  const handleStatusUpdate = async (findingId, nextStatus) => {
    try {
      const updated = await updateFindingStatus(findingId, nextStatus);
      setActiveRun((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          findings: prev.findings.map((f) =>
            f.id === findingId ? { ...f, review_status: updated.review_status } : f
          ),
        };
      });
      setModalFinding((prev) =>
        prev && prev.id === findingId
          ? { ...prev, review_status: updated.review_status }
          : prev
      );
    } catch (err) {
      setRunError(err.message || 'Failed to update finding status.');
    }
  };

  const filteredFindings = useMemo(() => {
    if (!activeRun?.findings) return [];
    return activeRun.findings.filter((f) => {
      if (severityFilter !== 'all' && f.severity !== severityFilter) return false;
      if (statusFilter !== 'all' && f.review_status !== statusFilter) return false;
      if (categoryFilter !== 'all' && f.finding_category !== categoryFilter) {
        return false;
      }
      return true;
    });
  }, [activeRun, severityFilter, statusFilter, categoryFilter]);

  if (loadingInit) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-slate-200 bg-white p-12 text-slate-600 shadow-xs">
        <Loader2 className="h-6 w-6 animate-spin text-sky-600" />
        <p className="mt-2 text-xs font-medium">Loading validation workspace...</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {initError && (
        <div className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-900">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{initError}</span>
        </div>
      )}

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Cross-Document Bridge &amp; Culvert Validation
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Compare extracted structures between a PDF DPR report and an Excel
              technical schedule using unit-safe deterministic rules.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setShowTolerances((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <SlidersHorizontal className="h-3.5 w-3.5" />
            {showTolerances ? 'Hide Tolerances' : 'Configure Tolerances'}
          </button>
        </div>

        <form onSubmit={handleRunValidation} className="mt-5 space-y-4">
          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <label
                htmlFor="pdf-doc-select"
                className="block text-xs font-medium text-slate-700"
              >
                PDF DPR Report
              </label>
              <select
                id="pdf-doc-select"
                value={selectedPdfId}
                onChange={(e) => setSelectedPdfId(e.target.value)}
                className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900"
              >
                <option value="">
                  {pdfDocs.length === 0
                    ? 'No extracted PDF documents available'
                    : 'Select a PDF document...'}
                </option>
                {pdfDocs.map((doc) => (
                  <option key={doc.id} value={doc.id}>
                    {doc.original_filename} ({doc.page_count ?? 0} pages)
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="excel-doc-select"
                className="block text-xs font-medium text-slate-700"
              >
                Excel Technical Schedule
              </label>
              <select
                id="excel-doc-select"
                value={selectedExcelId}
                onChange={(e) => setSelectedExcelId(e.target.value)}
                className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900"
              >
                <option value="">
                  {excelDocs.length === 0
                    ? 'No extracted Excel documents available'
                    : 'Select an Excel workbook...'}
                </option>
                {excelDocs.map((doc) => (
                  <option key={doc.id} value={doc.id}>
                    {doc.original_filename} ({doc.sheet_count ?? 0} sheets)
                  </option>
                ))}
              </select>
            </div>
          </div>

          {showTolerances && (
            <div className="grid gap-4 rounded-lg border border-slate-200 bg-slate-50 p-4 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <label className="block text-[11px] font-medium text-slate-700">
                  Chainage Conflict Tolerance (m)
                </label>
                <input
                  type="number"
                  step="0.1"
                  min="0"
                  value={tolerances.chainage_tolerance_m}
                  onChange={(e) =>
                    setTolerances((t) => ({
                      ...t,
                      chainage_tolerance_m: e.target.value,
                    }))
                  }
                  className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                />
              </div>
              <div>
                <label className="block text-[11px] font-medium text-slate-700">
                  Chainage Match Window (m)
                </label>
                <input
                  type="number"
                  step="0.5"
                  min="0"
                  value={tolerances.chainage_match_window_m}
                  onChange={(e) =>
                    setTolerances((t) => ({
                      ...t,
                      chainage_match_window_m: e.target.value,
                    }))
                  }
                  className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                />
              </div>
              <div>
                <label className="block text-[11px] font-medium text-slate-700">
                  Length Tolerance (m)
                </label>
                <input
                  type="number"
                  step="0.1"
                  min="0"
                  value={tolerances.length_tolerance_m}
                  onChange={(e) =>
                    setTolerances((t) => ({
                      ...t,
                      length_tolerance_m: e.target.value,
                    }))
                  }
                  className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                />
              </div>
              <div>
                <label className="block text-[11px] font-medium text-slate-700">
                  Width Tolerance (m)
                </label>
                <input
                  type="number"
                  step="0.05"
                  min="0"
                  value={tolerances.width_tolerance_m}
                  onChange={(e) =>
                    setTolerances((t) => ({
                      ...t,
                      width_tolerance_m: e.target.value,
                    }))
                  }
                  className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                />
              </div>
            </div>
          )}

          {runError && (
            <div className="flex items-start gap-2.5 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-900">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{runError}</span>
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3">
            <span className="text-xs text-slate-500">
              {pdfDocs.length === 0 || excelDocs.length === 0
                ? 'Upload both a PDF report and an Excel schedule in the Documents page to run validation.'
                : 'Extracted records are matched by Structure ID first, then chainage and attributes.'}
            </span>
            <button
              type="submit"
              disabled={running || !selectedPdfId || !selectedExcelId}
              className="inline-flex items-center gap-2 rounded-lg bg-sky-600 px-4 py-2 text-xs font-medium text-white shadow-xs hover:bg-sky-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {running ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Play className="h-4 w-4" />
              )}
              {running ? 'Running Validation...' : 'Run Validation'}
            </button>
          </div>
        </form>
      </section>

      {runs.length > 0 && (
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h3 className="text-sm font-semibold text-slate-900">
              Persisted Validation Runs ({runs.length})
            </h3>
            <select
              value={activeRun?.id || ''}
              onChange={(e) => handleSelectRun(e.target.value)}
              disabled={loadingRun}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-800"
              aria-label="Select validation run"
            >
              {runs.map((r) => (
                <option key={r.id} value={r.id}>
                  Run #{r.id}: {r.pdf_filename} vs {r.excel_filename} (
                  {formatTimestamp(r.created_at)})
                </option>
              ))}
            </select>
          </div>
        </section>
      )}

      {loadingRun ? (
        <div className="flex items-center justify-center rounded-xl border border-slate-200 bg-white p-10 text-xs text-slate-600">
          <Loader2 className="mr-2 h-4 w-4 animate-spin text-sky-600" />
          Loading run details...
        </div>
      ) : !activeRun ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
          <p className="text-sm font-medium text-slate-900">
            No validation runs executed yet
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Select an extracted PDF report and Excel schedule above and click Run
            Validation to inspect matched structures and findings.
          </p>
        </div>
      ) : (
        <>
          <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
              <p className="text-xs font-medium text-slate-500">Extracted Records</p>
              <p className="mt-1 text-lg font-semibold text-slate-900">
                {activeRun.summary.pdf_records_count} PDF /{' '}
                {activeRun.summary.excel_records_count} Excel
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
              <p className="text-xs font-medium text-slate-500">Matched Structures</p>
              <p className="mt-1 text-lg font-semibold text-emerald-700">
                {activeRun.summary.matched_count}
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
              <p className="text-xs font-medium text-slate-500">Confirmed Conflicts</p>
              <p className="mt-1 text-lg font-semibold text-rose-700">
                {activeRun.summary.confirmed_conflicts_count}
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
              <p className="text-xs font-medium text-slate-500">Missing Records</p>
              <p className="mt-1 text-lg font-semibold text-orange-700">
                {activeRun.summary.missing_count}
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
              <p className="text-xs font-medium text-slate-500">
                Uncertain / Ambiguous
              </p>
              <p className="mt-1 text-lg font-semibold text-amber-700">
                {activeRun.summary.uncertain_findings_count}
              </p>
            </div>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white shadow-xs">
            <div className="border-b border-slate-200 px-6 py-4">
              <h3 className="text-sm font-semibold text-slate-900">
                Matched Structures ({activeRun.matched_structures?.length || 0})
              </h3>
            </div>
            {!activeRun.matched_structures ||
            activeRun.matched_structures.length === 0 ? (
              <p className="p-6 text-xs text-slate-500">
                No structures were matched between the selected documents.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                  <thead className="bg-slate-50 text-slate-600">
                    <tr>
                      <th className="px-6 py-3 font-semibold">Structure ID</th>
                      <th className="px-4 py-3 font-semibold">Match Method</th>
                      <th className="px-4 py-3 font-semibold">PDF Location</th>
                      <th className="px-4 py-3 font-semibold">Excel Location</th>
                      <th className="px-4 py-3 font-semibold">Result</th>
                      <th className="px-6 py-3 text-right font-semibold">
                        Evidence
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {activeRun.matched_structures.map((m, idx) => (
                      <tr key={`${m.structure_id}-${idx}`} className="hover:bg-slate-50/70">
                        <td className="px-6 py-3 font-semibold text-slate-900">
                          {m.structure_id}
                        </td>
                        <td className="px-4 py-3 text-slate-700">
                          <span className="mr-2">{m.match_method}</span>
                          <ConfidenceBadge confidence={m.match_confidence} />
                        </td>
                        <td className="px-4 py-3 text-slate-600">
                          Page {m.pdf_record.source.page_number}
                        </td>
                        <td className="px-4 py-3 text-slate-600">
                          {m.excel_record.source.sheet_name} · Row{' '}
                          {m.excel_record.source.row_number}
                        </td>
                        <td className="px-4 py-3">
                          {m.finding_count === 0 ? (
                            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700 ring-1 ring-emerald-200">
                              <CheckCircle2 className="h-3 w-3" />
                              Clean Match
                            </span>
                          ) : (
                            <span className="inline-flex items-center rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-800 ring-1 ring-amber-200">
                              {m.finding_count} finding(s) ({m.conflict_count}{' '}
                              conflict)
                            </span>
                          )}
                        </td>
                        <td className="px-6 py-3 text-right">
                          <button
                            type="button"
                            onClick={() => setModalMatch(m)}
                            className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                          >
                            <Eye className="h-3.5 w-3.5" />
                            Open Evidence
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="rounded-xl border border-slate-200 bg-white shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-6 py-4">
              <h3 className="text-sm font-semibold text-slate-900">
                Discrepancies &amp; Findings ({filteredFindings.length} of{' '}
                {activeRun.findings?.length || 0})
              </h3>
              <div className="flex flex-wrap gap-2">
                <select
                  value={severityFilter}
                  onChange={(e) => setSeverityFilter(e.target.value)}
                  className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs"
                  aria-label="Filter by severity"
                >
                  <option value="all">All severities</option>
                  <option value="high">High</option>
                  <option value="medium">Medium</option>
                  <option value="low">Low</option>
                </select>
                <select
                  value={categoryFilter}
                  onChange={(e) => setCategoryFilter(e.target.value)}
                  className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs"
                  aria-label="Filter by category"
                >
                  <option value="all">All categories</option>
                  <option value="confirmed_conflict">Confirmed Conflict</option>
                  <option value="missing_record">Missing Record</option>
                  <option value="ambiguous_match">Ambiguous Match</option>
                  <option value="uncertain_extraction">Uncertain Extraction</option>
                  <option value="missing_attribute">Missing Attribute</option>
                </select>
                <select
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                  className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs"
                  aria-label="Filter by review status"
                >
                  <option value="all">All review statuses</option>
                  <option value="open">Open</option>
                  <option value="acknowledged">Acknowledged</option>
                  <option value="resolved">Resolved</option>
                  <option value="dismissed">Dismissed</option>
                </select>
              </div>
            </div>

            {filteredFindings.length === 0 ? (
              <p className="p-6 text-xs text-slate-500">
                No findings match the current filter selection.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                  <thead className="bg-slate-50 text-slate-600">
                    <tr>
                      <th className="px-6 py-3 font-semibold">Finding</th>
                      <th className="px-4 py-3 font-semibold">Parameter</th>
                      <th className="px-4 py-3 font-semibold">PDF vs Excel</th>
                      <th className="px-4 py-3 font-semibold">Classification</th>
                      <th className="px-4 py-3 font-semibold">Review</th>
                      <th className="px-6 py-3 text-right font-semibold">
                        Evidence
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {filteredFindings.map((f) => (
                      <tr key={f.id} className="hover:bg-slate-50/70">
                        <td className="px-6 py-3">
                          <p className="font-semibold text-slate-900">
                            {f.finding_code} · {f.structure_id}
                          </p>
                          <p className="text-[11px] text-slate-500">{f.rule}</p>
                        </td>
                        <td className="px-4 py-3 capitalize text-slate-700">
                          {f.parameter.replace('_', ' ')}
                        </td>
                        <td className="px-4 py-3 text-slate-700">
                          <p>
                            <span className="font-medium text-slate-500">PDF: </span>
                            {f.pdf_value || '—'}
                          </p>
                          <p>
                            <span className="font-medium text-slate-500">Excel: </span>
                            {f.excel_value || '—'}
                          </p>
                          <p className="mt-0.5 text-[11px] text-slate-400">
                            {formatSourceCitation(f.pdf_source)} /{' '}
                            {formatSourceCitation(f.excel_source)}
                          </p>
                        </td>
                        <td className="px-4 py-3">
                          <div className="flex flex-wrap gap-1.5">
                            <CategoryBadge category={f.finding_category} />
                            <SeverityBadge severity={f.severity} />
                            <ConfidenceBadge confidence={f.confidence} />
                          </div>
                        </td>
                        <td className="px-4 py-3">
                          <select
                            value={f.review_status}
                            onChange={(e) =>
                              handleStatusUpdate(f.id, e.target.value)
                            }
                            className="rounded border border-slate-300 bg-white px-2 py-1 text-xs capitalize"
                            aria-label={`Review status for ${f.finding_code}`}
                          >
                            <option value="open">Open</option>
                            <option value="acknowledged">Acknowledged</option>
                            <option value="resolved">Resolved</option>
                            <option value="dismissed">Dismissed</option>
                          </select>
                        </td>
                        <td className="px-6 py-3 text-right">
                          <button
                            type="button"
                            onClick={() => setModalFinding(f)}
                            className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                          >
                            <Eye className="h-3.5 w-3.5" />
                            Open Evidence
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}

      <EvidenceModal
        finding={modalFinding}
        match={modalMatch}
        onClose={() => {
          setModalFinding(null);
          setModalMatch(null);
        }}
        onStatusChange={handleStatusUpdate}
      />
    </div>
  );
}
