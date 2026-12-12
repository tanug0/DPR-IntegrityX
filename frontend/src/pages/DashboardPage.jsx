import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Database,
  FileSpreadsheet,
  FileText,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import { formatTimestamp, listDocuments } from '../api/documentsApi.js';
import { listFindings, listValidationRuns } from '../api/validationApi.js';

export default function DashboardPage() {
  const [health, setHealth] = useState({
    loading: true,
    error: null,
    data: null,
  });

  const [metrics, setMetrics] = useState({
    loading: true,
    error: null,
    documentsCount: 0,
    runsCount: 0,
    latestRun: null,
    findingsSummary: {
      total: 0,
      high: 0,
      medium: 0,
      low: 0,
      open: 0,
      confirmed_conflicts: 0,
    },
  });

  const fetchDashboardData = useCallback(async () => {
    setHealth((prev) => ({ ...prev, loading: true, error: null }));
    setMetrics((prev) => ({ ...prev, loading: true, error: null }));

    try {
      const response = await fetch('/api/health');
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      const data = await response.json();
      setHealth({ loading: false, error: null, data });
    } catch (err) {
      setHealth({
        loading: false,
        error: err.message || 'Unable to reach backend API',
        data: null,
      });
    }

    try {
      const [docsRes, runsRes, findingsRes] = await Promise.all([
        listDocuments(),
        listValidationRuns(),
        listFindings(),
      ]);
      const runs = runsRes.runs || [];
      setMetrics({
        loading: false,
        error: null,
        documentsCount: docsRes.total ?? (docsRes.documents || []).length,
        runsCount: runsRes.total ?? runs.length,
        latestRun: runs.length > 0 ? runs[0] : null,
        findingsSummary: findingsRes.summary || {
          total: 0,
          high: 0,
          medium: 0,
          low: 0,
          open: 0,
          confirmed_conflicts: 0,
        },
      });
    } catch (err) {
      setMetrics((prev) => ({
        ...prev,
        loading: false,
        error: err.message || 'Unable to load validation metrics',
      }));
    }
  }, []);

  useEffect(() => {
    fetchDashboardData();
  }, [fetchDashboardData]);

  const latestSummary = metrics.latestRun?.summary;

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              DPR IntegrityX Overview
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              Evidence-linked highway Detailed Project Report (DPR) validation
              and audit workspace.
            </p>
          </div>
          <button
            type="button"
            onClick={fetchDashboardData}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${health.loading || metrics.loading ? 'animate-spin' : ''}`}
            />
            Refresh Status
          </button>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wide text-slate-500">
              Backend API
            </span>
            <Activity className="h-4 w-4 text-slate-400" />
          </div>
          <p className="mt-2 text-lg font-semibold text-slate-900">
            {health.loading
              ? 'Checking...'
              : health.error
                ? 'Offline'
                : health.data?.status === 'ok'
                  ? 'Healthy'
                  : 'Unknown'}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            {health.error ? health.error : 'Endpoint: /api/health'}
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wide text-slate-500">
              SQLite Database
            </span>
            <Database className="h-4 w-4 text-slate-400" />
          </div>
          <p className="mt-2 text-lg font-semibold text-slate-900">
            {health.loading
              ? 'Checking...'
              : health.data?.database === 'connected'
                ? 'Connected'
                : 'Unavailable'}
          </p>
          <p className="mt-1 text-xs text-slate-500">Local SQLite storage</p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wide text-slate-500">
              PDF Engine
            </span>
            <FileText className="h-4 w-4 text-slate-400" />
          </div>
          <p className="mt-2 text-lg font-semibold text-slate-900">
            {health.loading
              ? 'Checking...'
              : health.data?.engines?.pdf
                ? 'PyMuPDF Ready'
                : 'Unavailable'}
          </p>
          <p className="mt-1 truncate text-xs text-slate-500">
            {health.data?.engines?.pdf || 'Waiting for backend'}
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wide text-slate-500">
              Excel Engines
            </span>
            <FileSpreadsheet className="h-4 w-4 text-slate-400" />
          </div>
          <p className="mt-2 text-lg font-semibold text-slate-900">
            {health.loading
              ? 'Checking...'
              : health.data?.engines?.pandas && health.data?.engines?.openpyxl
                ? 'Pandas + openpyxl'
                : 'Unavailable'}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            {health.data?.engines
              ? `pandas ${health.data.engines.pandas} · openpyxl ${health.data.engines.openpyxl}`
              : 'Waiting for backend'}
          </p>
        </div>
      </section>

      {metrics.error ? (
        <section className="rounded-xl border border-rose-200 bg-rose-50 p-5 text-xs text-rose-900">
          Failed to load stored workspace metrics: {metrics.error}
        </section>
      ) : !metrics.loading &&
        metrics.runsCount === 0 &&
        metrics.documentsCount === 0 ? (
        <section className="rounded-xl border border-dashed border-slate-300 bg-white p-5">
          <h3 className="text-sm font-medium text-slate-900">
            No validation runs recorded yet
          </h3>
          <p className="mt-0.5 text-xs text-slate-500">
            Metrics, findings, and audit reports will populate here after real
            documents are uploaded and validated.
          </p>
        </section>
      ) : (
        <section className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium uppercase tracking-wide text-slate-500">
                  Uploaded Documents
                </span>
                <FileText className="h-4 w-4 text-slate-400" />
              </div>
              <p className="mt-2 text-2xl font-semibold text-slate-900">
                {metrics.loading ? '—' : metrics.documentsCount}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Stored in SQLite workspace
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium uppercase tracking-wide text-slate-500">
                  Validation Runs
                </span>
                <ShieldCheck className="h-4 w-4 text-slate-400" />
              </div>
              <p className="mt-2 text-2xl font-semibold text-slate-900">
                {metrics.loading ? '—' : metrics.runsCount}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                {metrics.latestRun
                  ? `Latest: Run #${metrics.latestRun.id}`
                  : 'No runs executed yet'}
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium uppercase tracking-wide text-slate-500">
                  Matched (Latest Run)
                </span>
                <CheckCircle2 className="h-4 w-4 text-emerald-500" />
              </div>
              <p className="mt-2 text-2xl font-semibold text-emerald-700">
                {metrics.loading
                  ? '—'
                  : (latestSummary?.matched_count ?? 0)}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                {latestSummary
                  ? `${latestSummary.pdf_records_count} PDF / ${latestSummary.excel_records_count} Excel extracted`
                  : 'Run validation to match structures'}
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium uppercase tracking-wide text-slate-500">
                  Stored Findings
                </span>
                <AlertTriangle className="h-4 w-4 text-rose-500" />
              </div>
              <p className="mt-2 text-2xl font-semibold text-rose-700">
                {metrics.loading ? '—' : metrics.findingsSummary.total}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                {metrics.findingsSummary.confirmed_conflicts} confirmed
                conflict(s) · {metrics.findingsSummary.open} open
              </p>
            </div>
          </div>

          {metrics.latestRun && (
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h3 className="text-sm font-semibold text-slate-900">
                Latest Saved Validation Run (#{metrics.latestRun.id})
              </h3>
              <p className="mt-1 text-xs text-slate-600">
                {metrics.latestRun.pdf_filename} vs{' '}
                {metrics.latestRun.excel_filename} · Executed{' '}
                {formatTimestamp(metrics.latestRun.created_at)} ·{' '}
                {latestSummary.findings_count} finding(s) (
                {latestSummary.confirmed_conflicts_count} confirmed conflicts,{' '}
                {latestSummary.missing_count} missing,{' '}
                {latestSummary.uncertain_findings_count} uncertain/ambiguous)
              </p>
            </div>
          )}
        </section>
      )}
    </div>
  );
}
