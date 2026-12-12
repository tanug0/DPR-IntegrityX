import { useEffect, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  FileSpreadsheet,
  FileText,
  Loader2,
} from 'lucide-react';
import {
  formatFileSize,
  formatTimestamp,
  getDocumentPreview,
} from '../api/documentsApi.js';

export function StatusBadge({ status }) {
  const styles = {
    extracted: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
    scanned_no_text: 'bg-amber-50 text-amber-800 ring-amber-200',
    failed: 'bg-rose-50 text-rose-700 ring-rose-200',
    processing: 'bg-sky-50 text-sky-700 ring-sky-200',
    uploaded: 'bg-slate-100 text-slate-700 ring-slate-200',
  };

  const labels = {
    extracted: 'Extracted',
    scanned_no_text: 'Scanned (No Text)',
    failed: 'Extraction Failed',
    processing: 'Processing',
    uploaded: 'Uploaded',
  };

  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${
        styles[status] || styles.uploaded
      }`}
    >
      {labels[status] || status}
    </span>
  );
}

function PdfPreviewContent({ pages }) {
  const [selectedPage, setSelectedPage] = useState('all');

  if (!pages || pages.length === 0) {
    return (
      <div className="rounded-lg border border-slate-200 bg-slate-50 p-6 text-center text-sm text-slate-600">
        No extracted page content is available for this PDF.
      </div>
    );
  }

  const visiblePages =
    selectedPage === 'all'
      ? pages
      : pages.filter((p) => p.page_number === Number(selectedPage));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3">
        <span className="text-xs font-medium text-slate-700">
          Showing {visiblePages.length} of {pages.length} page(s)
        </span>
        <div className="flex items-center gap-2">
          <label
            htmlFor="pdf-page-filter"
            className="text-xs font-medium text-slate-600"
          >
            Jump to page:
          </label>
          <select
            id="pdf-page-filter"
            value={selectedPage}
            onChange={(e) => setSelectedPage(e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs text-slate-800"
          >
            <option value="all">All pages ({pages.length})</option>
            {pages.map((page) => (
              <option key={page.page_number} value={page.page_number}>
                Page {page.page_number} ({page.has_text ? `${page.char_count} chars` : 'no text'})
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="space-y-4">
        {visiblePages.map((page) => (
          <article
            key={page.page_number}
            className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs"
          >
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-slate-50 px-4 py-2.5">
              <span className="text-xs font-semibold text-slate-900">
                Page {page.page_number}
              </span>
              <div className="flex items-center gap-3 text-xs text-slate-500">
                <span>{page.char_count} characters</span>
                <span>{page.image_count} image(s)</span>
              </div>
            </div>

            {page.has_text ? (
              <pre className="max-h-96 overflow-auto whitespace-pre-wrap p-4 font-mono text-xs leading-relaxed text-slate-800">
                {page.text_content}
              </pre>
            ) : (
              <div className="flex items-start gap-2.5 bg-amber-50/70 p-4 text-xs text-amber-900">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                <span>
                  No extractable text layer found on Page {page.page_number} (
                  {page.image_count} image(s) detected). This page may be scanned;
                  no text was fabricated.
                </span>
              </div>
            )}
          </article>
        ))}
      </div>
    </div>
  );
}

function ExcelPreviewContent({ sheets }) {
  const [activeSheetIdx, setActiveSheetIdx] = useState(0);

  if (!sheets || sheets.length === 0) {
    return (
      <div className="rounded-lg border border-slate-200 bg-slate-50 p-6 text-center text-sm text-slate-600">
        No extracted sheet content is available for this workbook.
      </div>
    );
  }

  const currentSheet = sheets[activeSheetIdx] || sheets[0];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {sheets.map((sheet, index) => {
          const active = index === activeSheetIdx;
          return (
            <button
              key={`${sheet.sheet_index}-${sheet.sheet_name}`}
              type="button"
              onClick={() => setActiveSheetIdx(index)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                active
                  ? 'bg-sky-600 text-white shadow-xs'
                  : 'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
              }`}
            >
              {sheet.sheet_name} ({sheet.total_rows}×{sheet.total_columns})
            </button>
          );
        })}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
        <span>
          Sheet <strong>{currentSheet.sheet_name}</strong> ·{' '}
          {currentSheet.total_rows} row(s) × {currentSheet.total_columns} column(s)
          {currentSheet.header_row_number
            ? ` · Detected headers on Row ${currentSheet.header_row_number}`
            : ''}
        </span>
        {currentSheet.truncated && (
          <span className="rounded bg-amber-50 px-2 py-0.5 text-amber-800 ring-1 ring-amber-200">
            Showing first {currentSheet.rows.length} of {currentSheet.total_rows} rows
          </span>
        )}
      </div>

      {currentSheet.rows.length === 0 ? (
        <div className="rounded-lg border border-slate-200 bg-slate-50 p-6 text-center text-xs text-slate-600">
          Sheet "{currentSheet.sheet_name}" is empty (0 rows).
        </div>
      ) : (
        <div className="overflow-auto rounded-xl border border-slate-200 bg-white shadow-xs">
          <table className="min-w-full border-collapse text-left text-xs">
            <thead className="bg-slate-50 text-slate-700">
              <tr>
                <th className="sticky left-0 z-10 border-b border-r border-slate-200 bg-slate-100 px-3 py-2 font-semibold">
                  Row #
                </th>
                {currentSheet.headers.map((header, idx) => (
                  <th
                    key={idx}
                    className="whitespace-nowrap border-b border-slate-200 px-3 py-2 font-semibold"
                  >
                    {header}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {currentSheet.rows.map((row) => (
                <tr key={row.row_number} className="hover:bg-slate-50/80">
                  <td className="sticky left-0 border-r border-slate-200 bg-slate-50 px-3 py-2 font-mono font-medium text-slate-600">
                    {row.row_number}
                  </td>
                  {row.cells.map((cell) => (
                    <td
                      key={cell.cell_ref}
                      title={`${currentSheet.sheet_name}!${cell.cell_ref}`}
                      className="max-w-xs truncate whitespace-nowrap px-3 py-2 text-slate-800"
                    >
                      {cell.value === null || cell.value === undefined || cell.value === '' ? (
                        <span className="text-slate-300">—</span>
                      ) : (
                        String(cell.value)
                      )}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export default function DocumentPreviewPanel({ documentId, onBack }) {
  const [state, setState] = useState({
    loading: true,
    error: null,
    preview: null,
  });

  useEffect(() => {
    let active = true;

    async function load() {
      setState({ loading: true, error: null, preview: null });
      try {
        const data = await getDocumentPreview(documentId);
        if (active) {
          setState({ loading: false, error: null, preview: data });
        }
      } catch (err) {
        if (active) {
          setState({
            loading: false,
            error: err.message || 'Failed to load preview.',
            preview: null,
          });
        }
      }
    }

    load();
    return () => {
      active = false;
    };
  }, [documentId]);

  if (state.loading) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-slate-200 bg-white p-12 text-slate-600 shadow-xs">
        <Loader2 className="h-6 w-6 animate-spin text-sky-600" />
        <p className="mt-3 text-sm font-medium">Loading extracted preview...</p>
      </div>
    );
  }

  if (state.error) {
    return (
      <div className="space-y-4">
        <button
          type="button"
          onClick={onBack}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Documents
        </button>

        <div className="flex items-start gap-3 rounded-xl border border-rose-200 bg-rose-50 p-5 text-sm text-rose-900">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" />
          <div>
            <p className="font-semibold">Unable to load document preview</p>
            <p className="mt-1 text-xs">{state.error}</p>
          </div>
        </div>
      </div>
    );
  }

  const doc = state.preview.document;
  const isPdf = doc.file_type === 'pdf';

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button
          type="button"
          onClick={onBack}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Documents
        </button>
        <StatusBadge status={doc.processing_status} />
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex items-start gap-3">
          <div className="rounded-lg bg-slate-100 p-2.5 text-slate-600">
            {isPdf ? (
              <FileText className="h-5 w-5" />
            ) : (
              <FileSpreadsheet className="h-5 w-5" />
            )}
          </div>
          <div className="min-w-0 flex-1">
            <h2 className="truncate text-base font-semibold text-slate-900">
              {doc.original_filename}
            </h2>
            <dl className="mt-2 grid gap-x-6 gap-y-1 text-xs text-slate-600 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <dt className="inline font-medium text-slate-500">Type: </dt>
                <dd className="inline uppercase">{doc.file_type}</dd>
              </div>
              <div>
                <dt className="inline font-medium text-slate-500">Size: </dt>
                <dd className="inline">{formatFileSize(doc.file_size_bytes)}</dd>
              </div>
              <div>
                <dt className="inline font-medium text-slate-500">Uploaded: </dt>
                <dd className="inline">{formatTimestamp(doc.uploaded_at)}</dd>
              </div>
              <div>
                <dt className="inline font-medium text-slate-500">
                  {isPdf ? 'Pages: ' : 'Sheets: '}
                </dt>
                <dd className="inline">
                  {isPdf
                    ? (doc.page_count ?? '—')
                    : (doc.sheet_count ?? '—')}
                </dd>
              </div>
            </dl>
          </div>
        </div>

        {doc.warning_message && (
          <div className="mt-4 flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
            <span>{doc.warning_message}</span>
          </div>
        )}

        {doc.error_message && (
          <div className="mt-4 flex items-start gap-2.5 rounded-lg border border-rose-200 bg-rose-50 p-3.5 text-xs text-rose-900">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
            <span>{doc.error_message}</span>
          </div>
        )}
      </section>

      {isPdf ? (
        <PdfPreviewContent pages={state.preview.pages} />
      ) : (
        <ExcelPreviewContent sheets={state.preview.sheets} />
      )}
    </div>
  );
}
