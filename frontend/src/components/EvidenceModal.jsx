import { useEffect } from 'react';
import { FileSpreadsheet, FileText, X } from 'lucide-react';
import {
  CategoryBadge,
  ConfidenceBadge,
  ReviewStatusBadge,
  SeverityBadge,
} from './FindingBadges.jsx';

function SourceCard({ title, icon: Icon, source, valueLabel }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
      <div className="flex items-center gap-2 text-xs font-semibold text-slate-800">
        <Icon className="h-4 w-4 text-slate-500" />
        <span>{title}</span>
      </div>

      {!source ? (
        <p className="mt-2 text-xs text-slate-500">
          {valueLabel || 'No corresponding record found in this document.'}
        </p>
      ) : (
        <div className="mt-2 space-y-2 text-xs text-slate-700">
          {valueLabel && (
            <p>
              <span className="font-medium text-slate-500">Extracted Value: </span>
              <span className="font-semibold text-slate-900">{valueLabel}</span>
            </p>
          )}
          <p>
            <span className="font-medium text-slate-500">File: </span>
            <span>{source.filename}</span>
          </p>
          {source.source_type === 'pdf' ? (
            <>
              <p>
                <span className="font-medium text-slate-500">Location: </span>
                <span>Page {source.page_number}</span>
              </p>
              {source.excerpt && (
                <div>
                  <p className="mb-1 font-medium text-slate-500">Source Excerpt:</p>
                  <pre className="max-h-40 overflow-auto whitespace-pre-wrap rounded border border-slate-200 bg-white p-2.5 font-mono text-[11px] text-slate-800">
                    {source.excerpt}
                  </pre>
                </div>
              )}
            </>
          ) : (
            <>
              <p>
                <span className="font-medium text-slate-500">Location: </span>
                <span>
                  Sheet "{source.sheet_name}", Row {source.row_number}
                </span>
              </p>
              {source.cell_refs && Object.keys(source.cell_refs).length > 0 && (
                <div>
                  <p className="mb-1 font-medium text-slate-500">Cell References:</p>
                  <div className="flex flex-wrap gap-1.5">
                    {Object.entries(source.cell_refs).map(([field, ref]) => (
                      <span
                        key={field}
                        className="rounded bg-white px-2 py-0.5 font-mono text-[11px] text-slate-700 ring-1 ring-slate-200"
                      >
                        {field}: {ref}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}

function MatchedStructureDetail({ match }) {
  const rows = [
    {
      label: 'Structure ID',
      pdf: match.pdf_record.structure_id?.raw,
      excel: match.excel_record.structure_id?.raw,
    },
    {
      label: 'Structure Type',
      pdf: match.pdf_record.structure_type?.raw,
      excel: match.excel_record.structure_type?.raw,
    },
    {
      label: 'Chainage',
      pdf: match.pdf_record.chainage?.raw,
      pdfNorm:
        match.pdf_record.chainage?.normalized_m != null
          ? `${match.pdf_record.chainage.normalized_m} m`
          : null,
      excel: match.excel_record.chainage?.raw,
      excelNorm:
        match.excel_record.chainage?.normalized_m != null
          ? `${match.excel_record.chainage.normalized_m} m`
          : null,
    },
    {
      label: 'Length',
      pdf: match.pdf_record.length?.raw,
      pdfNorm:
        match.pdf_record.length?.normalized_m != null
          ? `${match.pdf_record.length.normalized_m} m`
          : null,
      excel: match.excel_record.length?.raw,
      excelNorm:
        match.excel_record.length?.normalized_m != null
          ? `${match.excel_record.length.normalized_m} m`
          : null,
    },
    {
      label: 'Span Count',
      pdf: match.pdf_record.span_count?.raw,
      excel: match.excel_record.span_count?.raw,
    },
    {
      label: 'Span Arrangement',
      pdf: match.pdf_record.span_arrangement?.raw,
      pdfNorm: match.pdf_record.span_arrangement?.canonical,
      excel: match.excel_record.span_arrangement?.raw,
      excelNorm: match.excel_record.span_arrangement?.canonical,
    },
    {
      label: 'Width',
      pdf: match.pdf_record.width?.raw,
      pdfNorm:
        match.pdf_record.width?.normalized_m != null
          ? `${match.pdf_record.width.normalized_m} m`
          : null,
      excel: match.excel_record.width?.raw,
      excelNorm:
        match.excel_record.width?.normalized_m != null
          ? `${match.excel_record.width.normalized_m} m`
          : null,
    },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 text-xs text-slate-600">
        <span>
          Match method:{' '}
          <strong className="text-slate-900">{match.match_method}</strong>
        </span>
        <span>·</span>
        <ConfidenceBadge confidence={match.match_confidence} />
      </div>

      <div className="overflow-x-auto rounded-lg border border-slate-200">
        <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
          <thead className="bg-slate-50 text-slate-600">
            <tr>
              <th className="px-4 py-2.5 font-semibold">Attribute</th>
              <th className="px-4 py-2.5 font-semibold">PDF Report</th>
              <th className="px-4 py-2.5 font-semibold">Excel Schedule</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rows.map((r) => (
              <tr key={r.label}>
                <td className="px-4 py-2 font-medium text-slate-700">{r.label}</td>
                <td className="px-4 py-2 text-slate-900">
                  {r.pdf || <span className="text-slate-400">Missing</span>}
                  {r.pdfNorm && (
                    <span className="ml-1.5 text-[11px] text-slate-500">
                      ({r.pdfNorm})
                    </span>
                  )}
                </td>
                <td className="px-4 py-2 text-slate-900">
                  {r.excel || <span className="text-slate-400">Missing</span>}
                  {r.excelNorm && (
                    <span className="ml-1.5 text-[11px] text-slate-500">
                      ({r.excelNorm})
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <SourceCard
          title="PDF Evidence"
          icon={FileText}
          source={match.pdf_record.source}
        />
        <SourceCard
          title="Excel Evidence"
          icon={FileSpreadsheet}
          source={match.excel_record.source}
        />
      </div>
    </div>
  );
}

export default function EvidenceModal({ finding, match, onClose, onStatusChange }) {
  useEffect(() => {
    const handleKey = (e) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [onClose]);

  if (!finding && !match) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4">
      <div className="max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-xl border border-slate-200 bg-white shadow-xl">
        <div className="sticky top-0 z-10 flex items-center justify-between border-b border-slate-200 bg-white px-6 py-4">
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              {finding
                ? `${finding.finding_code} · ${finding.structure_id}`
                : `Matched Structure · ${match.structure_id}`}
            </h3>
            <p className="mt-0.5 text-xs text-slate-500">
              {finding ? `Rule: ${finding.rule} · Parameter: ${finding.parameter}` : 'Cross-document comparison evidence'}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            aria-label="Close evidence panel"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="space-y-5 p-6">
          {finding ? (
            <>
              <div className="flex flex-wrap items-center gap-2">
                <CategoryBadge category={finding.finding_category} />
                <SeverityBadge severity={finding.severity} />
                <ConfidenceBadge confidence={finding.confidence} />
                <ReviewStatusBadge status={finding.review_status} />
              </div>

              <div className="space-y-2 rounded-lg border border-slate-200 bg-white p-4 text-xs">
                <p className="font-semibold text-slate-900">Explanation</p>
                <p className="text-slate-700">{finding.explanation}</p>
                <p className="pt-1 font-semibold text-slate-900">Suggested Action</p>
                <p className="text-slate-700">{finding.suggested_action}</p>
              </div>

              <div className="grid gap-4 md:grid-cols-2">
                <SourceCard
                  title="PDF DPR Source"
                  icon={FileText}
                  source={finding.pdf_source}
                  valueLabel={finding.pdf_value}
                />
                <SourceCard
                  title="Excel Schedule Source"
                  icon={FileSpreadsheet}
                  source={finding.excel_source}
                  valueLabel={finding.excel_value}
                />
              </div>

              {onStatusChange && (
                <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-4 text-xs">
                  <span className="font-medium text-slate-700">
                    Update Review Status:
                  </span>
                  <div className="flex flex-wrap gap-2">
                    {['open', 'acknowledged', 'resolved', 'dismissed'].map((status) => (
                      <button
                        key={status}
                        type="button"
                        onClick={() => onStatusChange(finding.id, status)}
                        className={`rounded-md px-3 py-1.5 font-medium capitalize transition-colors ${
                          finding.review_status === status
                            ? 'bg-sky-600 text-white'
                            : 'border border-slate-300 bg-white text-slate-700 hover:bg-slate-50'
                        }`}
                      >
                        {status}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </>
          ) : (
            <MatchedStructureDetail match={match} />
          )}
        </div>
      </div>
    </div>
  );
}
