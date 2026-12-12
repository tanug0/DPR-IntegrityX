/**
 * API client helpers for document upload, listing, preview, and deletion.
 */

const ALLOWED_EXTENSIONS = ['.pdf', '.xlsx', '.xls'];
export const MAX_UPLOAD_SIZE_BYTES = 25 * 1024 * 1024; // 25 MB

export function formatFileSize(bytes) {
  if (typeof bytes !== 'number' || Number.isNaN(bytes)) return '—';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function formatTimestamp(value) {
  if (!value) return '—';
  const normalized = value.includes('T') ? value : `${value.replace(' ', 'T')}Z`;
  const parsed = new Date(normalized);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleString();
}

export function validateClientFile(file) {
  if (!file) {
    return 'Please choose a file to upload.';
  }
  const lowerName = file.name.toLowerCase();
  const hasAllowedExt = ALLOWED_EXTENSIONS.some((ext) => lowerName.endsWith(ext));
  if (!hasAllowedExt) {
    return 'Unsupported file type. Only .pdf, .xlsx, and .xls files are allowed.';
  }
  if (file.size === 0) {
    return 'The selected file is empty (0 bytes).';
  }
  if (file.size > MAX_UPLOAD_SIZE_BYTES) {
    return 'File exceeds the 25 MB maximum upload limit.';
  }
  return null;
}

export async function listDocuments() {
  const response = await fetch('/api/documents');
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || `Failed to load documents (HTTP ${response.status})`);
  }
  return payload;
}

export async function getDocumentPreview(documentId) {
  const response = await fetch(`/api/documents/${documentId}/preview`);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || `Failed to load document preview (HTTP ${response.status})`);
  }
  return payload;
}

export async function deleteDocument(documentId) {
  const response = await fetch(`/api/documents/${documentId}`, {
    method: 'DELETE',
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || `Failed to delete document (HTTP ${response.status})`);
  }
  return payload;
}

export function uploadDocumentWithProgress(file, { onProgress, onStageChange } = {}) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', '/api/documents/upload');

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && typeof onProgress === 'function') {
        const percent = Math.round((event.loaded / event.total) * 100);
        onProgress(percent);
        if (percent >= 100 && typeof onStageChange === 'function') {
          onStageChange('extracting');
        }
      }
    };

    xhr.onload = () => {
      let payload = {};
      try {
        payload = JSON.parse(xhr.responseText || '{}');
      } catch {
        payload = {};
      }

      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(payload);
      } else {
        reject(
          new Error(
            payload.detail || `Upload failed with status HTTP ${xhr.status}.`
          )
        );
      }
    };

    xhr.onerror = () => {
      reject(new Error('Network error while uploading file to backend.'));
    };

    const formData = new FormData();
    formData.append('file', file);
    if (typeof onStageChange === 'function') {
      onStageChange('uploading');
    }
    xhr.send(formData);
  });
}
