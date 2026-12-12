import { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  Eye,
  Loader2,
  RefreshCw,
  Search,
} from 'lucide-react';
import {
  listFindings,
  listValidationRuns,
  updateFindingStatus,
} from '../api/validationApi.js';
import EvidenceModal from '../components/EvidenceModal.jsx';
import {
  CategoryBadge,
  ConfidenceBadge,
  SeverityBadge,
  formatSourceCitation,
} from '../components/FindingBadges.jsx';

export default function FindingsPage() {
  const [state, setState] = useState({
    loading: true,
    error: null,
    findings: [],
    summary: {
      total: 0,
      high: 0,
      medium: 0,
      low: 0,
      open: 0,
      confirmed_conflicts: 0,
    },
  });
  const [runs, setRuns] = useState([]);
  const [filters, setFilters] = useState({
    runId: 'all',
    severity: 'all',
    reviewStatus: 'all',
    findingCategory: 'all',
    search: '',
  });
  const [selectedFinding, setSelectedFinding] = useState(null);
  const [actionError, setActionError] = useState(null);

  const loadFindings = useCallback(async () => {
    setState((prev) => ({ ...prev, loading: true, error: null }));
    try {
      const [findingsRes, runsRes] = await Promise.all([
        listFindings(filters),
        listValidationRuns(),
      ]);
      setState({
        loading: false,
        error: null,
        findings: findingsRes.findings || [],
        summary: findingsRes.summary || {
          total: 0,
          high: 0,
          medium: 0,
          low: 0,
          open: 0,
          confirmed_conflicts: 0,
        },
      });
      setRuns(runsRes.runs || []);
    } catch (err) {
      setState((prev) => ({
        ...prev,
        loading: false,
        error: err.message || 'Unable to load findings.',
      }));
    }
  }, [filters]);

  useEffect(() => {
    loadFindings();
  }, [loadFindings]);

  const handleStatusChange = async (findingId, nextStatus) => {
    setActionError(null);
    try {
      const updated = await updateFindingStatus(findingId, nextStatus);
      setSelectedFinding((prev) =>
        prev && prev.id === findingId
          ? { ...prev, review_status: updated.review_status }
          : prev
      );
      await loadFindings();
    } catch (err) {
      setActionError(err.message || 'Failed to update finding status.');
    }
  };

  return (
    <div className="space-y-6">
      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <p className="text-xs font-medium text-slate-500">Stored Findings</p>
          <p className="mt-1.5 text-2xl font-semibold text-slate-900">
            {state.summary.total}
          </p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <p className="text-xs font-medium text-slate-500">Confirmed Conflicts</p>
          <p className="mt-1.5 text-2xl font-semibold text-rose-700">
            {state.summary.confirmed_conflicts}
          </p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <p className="text-xs font-medium text-slate-500">High Severity</p>
          <p className="mt-1.5 text-2xl font-semibold text-rose-700">
            {state.summary.high}
          </p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <p className="text-xs font-medium text-slate-500">Open Review Items</p>
          <p className="mt-1.5 text-2xl font-semibold text-sky-700">
            {state.summary.open}
          </p>
        </div>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-6 py-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Evidence-Linked Findings
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Persisted discrepancies, missing records, and uncertain matches
              from SQLite validation runs.
            </p>
          </div>
          <button
            type="button"
            onClick={loadFindings}
            disabled={state.loading}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${state.loading ? 'animate-spin' : ''}`}
            />
            Refresh
          </button>
        </div>

        <div className="grid gap-3 border-b border-slate-200 bg-slate-50/70 px-6 py-3 sm:grid-cols-2 lg:grid-cols-5">
          <div className="relative">
            <Search className="pointer-events-none absolute top-2.5 left-2.5 h-3.5 w-3.5 text-slate-400" />
            <input
              type="text"
              value={filters.search}
              onChange={(e) =>
                setFilters((f) => ({ ...f, search: e.target.value }))
              }
              placeholder="Search ID, rule, or text..."
              className="w-full rounded-md border border-slate-300 bg-white py-1.5 pr-3 pl-8 text-xs"
            />
          </div>

          <select
            value={filters.runId}
            onChange={(e) =>
              setFilters((f) => ({ ...f, runId: e.target.value }))
            }
            className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            aria-label="Filter by validation run"
          >
            <option value="all">All validation runs</option>
            {runs.map((r) => (
              <option key={r.id} value={r.id}>
                Run #{r.id}: {r.pdf_filename}
              </option>
            ))}
          </select>

          <select
            value={filters.severity}
            onChange={(e) =>
              setFilters((f) => ({ ...f, severity: e.target.value }))
            }
            className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            aria-label="Filter by severity"
          >
            <option value="all">All severities</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>

          <select
            value={filters.findingCategory}
            onChange={(e) =>
              setFilters((f) => ({ ...f, findingCategory: e.target.value }))
            }
            className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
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
            value={filters.reviewStatus}
            onChange={(e) =>
              setFilters((f) => ({ ...f, reviewStatus: e.target.value }))
            }
            className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            aria-label="Filter by review status"
          >
            <option value="all">All review statuses</option>
            <option value="open">Open</option>
            <option value="acknowledged">Acknowledged</option>
            <option value="resolved">Resolved</option>
            <option value="dismissed">Dismissed</option>
          </select>
        </div>

        {actionError && (
          <div className="mx-6 mt-4 flex items-start gap-2.5 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-900">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{actionError}</span>
          </div>
        )}

        {state.loading ? (
          <div className="flex flex-col items-center justify-center p-12 text-slate-500">
            <Loader2 className="h-6 w-6 animate-spin text-sky-600" />
            <p className="mt-2 text-xs font-medium">Loading findings...</p>
          </div>
        ) : state.error ? (
          <div className="p-6">
            <div className="flex items-start gap-3 rounded-lg border border-rose-200 bg-rose-50 p-4 text-xs text-rose-900">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{state.error}</span>
            </div>
          </div>
        ) : state.findings.length === 0 ? (
          <div className="flex flex-col items-center justify-center p-12 text-center">
            <div className="rounded-full bg-slate-100 p-3 text-slate-400">
              <AlertTriangle className="h-6 w-6" />
            </div>
            <h3 className="mt-3 text-sm font-medium text-slate-900">
              No findings stored for the current selection
            </h3>
            <p className="mt-1 max-w-md text-xs text-slate-500">
              Run a cross-document validation on the Validation page or clear
              active filters to view stored discrepancies.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
              <thead className="bg-slate-50 text-slate-600">
                <tr>
                  <th className="px-6 py-3 font-semibold">Finding</th>
                  <th className="px-4 py-3 font-semibold">Run / Parameter</th>
                  <th className="px-4 py-3 font-semibold">Source Values &amp; Citations</th>
                  <th className="px-4 py-3 font-semibold">Classification</th>
                  <th className="px-4 py-3 font-semibold">Status</th>
                  <th className="px-6 py-3 text-right font-semibold">Evidence</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {state.findings.map((f) => (
                  <tr key={f.id} className="hover:bg-slate-50/70">
                    <td className="px-6 py-3.5">
                      <p className="font-semibold text-slate-900">
                        {f.finding_code} · {f.structure_id}
                      </p>
                      <p className="text-[11px] text-slate-500">{f.rule}</p>
                    </td>
                    <td className="px-4 py-3.5 text-slate-700">
                      <p className="font-medium capitalize">
                        {f.parameter.replace('_', ' ')}
                      </p>
                      <p className="text-[11px] text-slate-400">Run #{f.run_id}</p>
                    </td>
                    <td className="px-4 py-3.5 text-slate-700">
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
                    <td className="px-4 py-3.5">
                      <div className="flex flex-wrap gap-1.5">
                        <CategoryBadge category={f.finding_category} />
                        <SeverityBadge severity={f.severity} />
                        <ConfidenceBadge confidence={f.confidence} />
                      </div>
                    </td>
                    <td className="px-4 py-3.5">
                      <select
                        value={f.review_status}
                        onChange={(e) =>
                          handleStatusChange(f.id, e.target.value)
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
                    <td className="px-6 py-3.5 text-right">
                      <button
                        type="button"
                        onClick={() => setSelectedFinding(f)}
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

      <EvidenceModal
        finding={selectedFinding}
        onClose={() => setSelectedFinding(null)}
        onStatusChange={handleStatusChange}
      />
    </div>
  );
}
