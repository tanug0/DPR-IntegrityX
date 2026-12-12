import { useRef, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  FileUp,
  Loader2,
  UploadCloud,
} from 'lucide-react';
import {
  formatFileSize,
  uploadDocumentWithProgress,
  validateClientFile,
} from '../api/documentsApi.js';

export default function DocumentUploadDropzone({ onUploadComplete }) {
  const inputRef = useRef(null);
  const [isDragging, setIsDragging] = useState(false);
  const [uploadState, setUploadState] = useState({
    status: 'idle', // idle | uploading | extracting | success | error
    progress: 0,
    filename: '',
    fileSize: 0,
    message: '',
    uploadedDoc: null,
  });

  const handleFile = async (file) => {
    const clientError = validateClientFile(file);
    if (clientError) {
      setUploadState({
        status: 'error',
        progress: 0,
        filename: file?.name || '',
        fileSize: file?.size || 0,
        message: clientError,
        uploadedDoc: null,
      });
      return;
    }

    setUploadState({
      status: 'uploading',
      progress: 0,
      filename: file.name,
      fileSize: file.size,
      message: 'Uploading file...',
      uploadedDoc: null,
    });

    try {
      const doc = await uploadDocumentWithProgress(file, {
        onProgress: (percent) => {
          setUploadState((prev) => ({
            ...prev,
            progress: percent,
          }));
        },
        onStageChange: (stage) => {
          setUploadState((prev) => ({
            ...prev,
            status: stage,
            message:
              stage === 'extracting'
                ? 'Extracting document content and storing metadata...'
                : 'Uploading file...',
          }));
        },
      });

      const statusMessage =
        doc.processing_status === 'failed'
          ? doc.error_message || 'File uploaded, but extraction failed.'
          : doc.processing_status === 'scanned_no_text'
            ? doc.warning_message ||
              'PDF uploaded, but no extractable text layer was found.'
            : doc.warning_message || 'Document uploaded and extracted successfully.';

      setUploadState({
        status: doc.processing_status === 'failed' ? 'error' : 'success',
        progress: 100,
        filename: doc.original_filename,
        fileSize: doc.file_size_bytes,
        message: statusMessage,
        uploadedDoc: doc,
      });

      if (typeof onUploadComplete === 'function') {
        onUploadComplete(doc);
      }
    } catch (err) {
      setUploadState({
        status: 'error',
        progress: 0,
        filename: file.name,
        fileSize: file.size,
        message: err.message || 'Upload failed.',
        uploadedDoc: null,
      });
    } finally {
      if (inputRef.current) {
        inputRef.current.value = '';
      }
    }
  };

  const handleDrop = (event) => {
    event.preventDefault();
    event.stopPropagation();
    setIsDragging(false);
    const file = event.dataTransfer?.files?.[0];
    if (file) {
      handleFile(file);
    }
  };

  const handleBrowseChange = (event) => {
    const file = event.target.files?.[0];
    if (file) {
      handleFile(file);
    }
  };

  const isBusy =
    uploadState.status === 'uploading' || uploadState.status === 'extracting';

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            Upload DPR Document
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Accepted formats: PDF (`.pdf`) and Excel (`.xlsx`, `.xls`) up to 25 MB.
          </p>
        </div>
      </div>

      <div
        onDragEnter={(e) => {
          e.preventDefault();
          e.stopPropagation();
          if (!isBusy) setIsDragging(true);
        }}
        onDragOver={(e) => {
          e.preventDefault();
          e.stopPropagation();
          if (!isBusy) setIsDragging(true);
        }}
        onDragLeave={(e) => {
          e.preventDefault();
          e.stopPropagation();
          setIsDragging(false);
        }}
        onDrop={handleDrop}
        className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-8 text-center transition-colors ${
          isDragging
            ? 'border-sky-500 bg-sky-50'
            : 'border-slate-300 bg-slate-50/60 hover:border-slate-400'
        }`}
      >
        <div className="rounded-full bg-white p-3 shadow-xs ring-1 ring-slate-200">
          {isBusy ? (
            <Loader2 className="h-6 w-6 animate-spin text-sky-600" />
          ) : (
            <UploadCloud className="h-6 w-6 text-slate-600" />
          )}
        </div>

        <p className="mt-3 text-sm font-medium text-slate-900">
          Drag and drop a DPR PDF or Excel file here
        </p>
        <p className="mt-1 text-xs text-slate-500">
          or browse from your computer
        </p>

        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.xlsx,.xls"
          onChange={handleBrowseChange}
          disabled={isBusy}
          className="hidden"
          aria-label="Choose PDF or Excel file"
        />

        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          disabled={isBusy}
          className="mt-4 inline-flex items-center gap-2 rounded-lg bg-sky-600 px-4 py-2 text-xs font-medium text-white shadow-xs hover:bg-sky-700 disabled:cursor-not-allowed disabled:opacity-60"
        >
          <FileUp className="h-4 w-4" />
          Browse File
        </button>
      </div>

      {isBusy && (
        <div className="mt-4 rounded-lg border border-sky-200 bg-sky-50 p-4">
          <div className="flex items-center justify-between text-xs font-medium text-sky-900">
            <span className="truncate">
              {uploadState.filename} ({formatFileSize(uploadState.fileSize)})
            </span>
            <span>
              {uploadState.status === 'extracting'
                ? 'Extracting...'
                : `${uploadState.progress}%`}
            </span>
          </div>
          <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-sky-200">
            <div
              className="h-full rounded-full bg-sky-600 transition-all duration-200"
              style={{ width: `${uploadState.progress}%` }}
            />
          </div>
          <p className="mt-1.5 text-xs text-sky-700">{uploadState.message}</p>
        </div>
      )}

      {uploadState.status === 'success' && (
        <div
          className={`mt-4 flex items-start gap-3 rounded-lg border p-4 text-xs ${
            uploadState.uploadedDoc?.processing_status === 'scanned_no_text' ||
            uploadState.uploadedDoc?.warning_message
              ? 'border-amber-200 bg-amber-50 text-amber-900'
              : 'border-emerald-200 bg-emerald-50 text-emerald-900'
          }`}
        >
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            <p className="font-semibold">
              {uploadState.filename} ({formatFileSize(uploadState.fileSize)})
            </p>
            <p className="mt-0.5">{uploadState.message}</p>
          </div>
        </div>
      )}

      {uploadState.status === 'error' && (
        <div className="mt-4 flex items-start gap-3 rounded-lg border border-rose-200 bg-rose-50 p-4 text-xs text-rose-900">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            <p className="font-semibold">
              {uploadState.filename
                ? `Issue with ${uploadState.filename}`
                : 'Upload rejected'}
            </p>
            <p className="mt-0.5">{uploadState.message}</p>
          </div>
        </div>
      )}
    </section>
  );
}
