import { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  Eye,
  FileSpreadsheet,
  FileText,
  FolderOpen,
  Loader2,
  RefreshCw,
  Trash2,
} from 'lucide-react';
import {
  deleteDocument,
  formatFileSize,
  formatTimestamp,
  listDocuments,
} from '../api/documentsApi.js';
import DocumentPreviewPanel, {
  StatusBadge,
} from '../components/DocumentPreviewPanel.jsx';
import DocumentUploadDropzone from '../components/DocumentUploadDropzone.jsx';

export default function DocumentsPage() {
  const [docsState, setDocsState] = useState({
    loading: true,
    error: null,
    items: [],
  });
  const [selectedDocId, setSelectedDocId] = useState(null);
  const [deletingId, setDeletingId] = useState(null);
  const [actionError, setActionError] = useState(null);

  const loadDocuments = useCallback(async () => {
    setDocsState((prev) => ({ ...prev, loading: true, error: null }));
    try {
      const data = await listDocuments();
      setDocsState({
        loading: false,
        error: null,
        items: data.documents || [],
      });
    } catch (err) {
      setDocsState({
        loading: false,
        error: err.message || 'Unable to load uploaded documents.',
        items: [],
      });
    }
  }, []);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  const handleDelete = async (doc) => {
    setActionError(null);
    setDeletingId(doc.id);
    try {
      await deleteDocument(doc.id);
      if (selectedDocId === doc.id) {
        setSelectedDocId(null);
      }
      await loadDocuments();
    } catch (err) {
      setActionError(err.message || 'Unable to delete document.');
    } finally {
      setDeletingId(null);
    }
  };

  if (selectedDocId !== null) {
    return (
      <DocumentPreviewPanel
        documentId={selectedDocId}
        onBack={() => setSelectedDocId(null)}
      />
    );
  }

  return (
    <div className="space-y-6">
      <DocumentUploadDropzone onUploadComplete={() => loadDocuments()} />

      <section className="rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-6 py-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Uploaded Documents
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              {docsState.items.length} document(s) stored in SQLite
            </p>
          </div>
          <button
            type="button"
            onClick={loadDocuments}
            disabled={docsState.loading}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${docsState.loading ? 'animate-spin' : ''}`}
            />
            Refresh
          </button>
        </div>

        {actionError && (
          <div className="mx-6 mt-4 flex items-start gap-2.5 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-900">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{actionError}</span>
          </div>
        )}

        {docsState.loading ? (
          <div className="flex flex-col items-center justify-center p-12 text-slate-500">
            <Loader2 className="h-6 w-6 animate-spin text-sky-600" />
            <p className="mt-2 text-xs font-medium">Loading documents...</p>
          </div>
        ) : docsState.error ? (
          <div className="p-6">
            <div className="flex items-start gap-3 rounded-lg border border-rose-200 bg-rose-50 p-4 text-xs text-rose-900">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <p className="font-semibold">Failed to fetch documents</p>
                <p className="mt-0.5">{docsState.error}</p>
              </div>
            </div>
          </div>
        ) : docsState.items.length === 0 ? (
          <div className="flex flex-col items-center justify-center p-12 text-center">
            <div className="rounded-full bg-slate-100 p-3 text-slate-400">
              <FolderOpen className="h-6 w-6" />
            </div>
            <h3 className="mt-3 text-sm font-medium text-slate-900">
              No documents uploaded yet
            </h3>
            <p className="mt-1 max-w-md text-xs text-slate-500">
              Upload a PDF report or Excel workbook above to extract its pages or
              sheets and inspect traceable source content.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
              <thead className="bg-slate-50 text-slate-600">
                <tr>
                  <th className="px-6 py-3 font-semibold">Document</th>
                  <th className="px-4 py-3 font-semibold">Type</th>
                  <th className="px-4 py-3 font-semibold">Size</th>
                  <th className="px-4 py-3 font-semibold">Pages / Sheets</th>
                  <th className="px-4 py-3 font-semibold">Uploaded</th>
                  <th className="px-4 py-3 font-semibold">Status</th>
                  <th className="px-6 py-3 text-right font-semibold">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {docsState.items.map((doc) => {
                  const isPdf = doc.file_type === 'pdf';
                  const unitCount = isPdf
                    ? doc.page_count !== null
                      ? `${doc.page_count} page(s)`
                      : '—'
                    : doc.sheet_count !== null
                      ? `${doc.sheet_count} sheet(s)`
                      : '—';

                  return (
                    <tr key={doc.id} className="hover:bg-slate-50/70">
                      <td className="px-6 py-3.5">
                        <div className="flex items-center gap-3">
                          <div className="rounded-md bg-slate-100 p-1.5 text-slate-600">
                            {isPdf ? (
                              <FileText className="h-4 w-4" />
                            ) : (
                              <FileSpreadsheet className="h-4 w-4" />
                            )}
                          </div>
                          <div className="min-w-0">
                            <p className="max-w-xs truncate font-medium text-slate-900">
                              {doc.original_filename}
                            </p>
                            {doc.warning_message && (
                              <p className="max-w-xs truncate text-[11px] text-amber-700">
                                {doc.warning_message}
                              </p>
                            )}
                            {doc.error_message && (
                              <p className="max-w-xs truncate text-[11px] text-rose-700">
                                {doc.error_message}
                              </p>
                            )}
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3.5 uppercase text-slate-700">
                        {doc.file_type}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5 text-slate-600">
                        {formatFileSize(doc.file_size_bytes)}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5 text-slate-600">
                        {unitCount}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5 text-slate-600">
                        {formatTimestamp(doc.uploaded_at)}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5">
                        <StatusBadge status={doc.processing_status} />
                      </td>
                      <td className="whitespace-nowrap px-6 py-3.5 text-right">
                        <div className="inline-flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => setSelectedDocId(doc.id)}
                            className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                          >
                            <Eye className="h-3.5 w-3.5" />
                            Preview
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDelete(doc)}
                            disabled={deletingId === doc.id}
                            className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2 py-1 text-xs font-medium text-rose-600 hover:bg-rose-50 disabled:opacity-50"
                            aria-label={`Delete ${doc.original_filename}`}
                          >
                            {deletingId === doc.id ? (
                              <Loader2 className="h-3.5 w-3.5 animate-spin" />
                            ) : (
                              <Trash2 className="h-3.5 w-3.5" />
                            )}
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
