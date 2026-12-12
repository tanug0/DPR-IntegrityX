/**
 * API client helpers for validation runs, tolerances, and findings.
 */

export async function getValidationDefaults() {
  const response = await fetch('/api/validation/defaults');
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || `Failed to load defaults (HTTP ${response.status})`);
  }
  return payload.tolerances;
}

export async function runValidation({ pdfDocumentId, excelDocumentId, tolerances }) {
  const response = await fetch('/api/validation/run', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      pdf_document_id: Number(pdfDocumentId),
      excel_document_id: Number(excelDocumentId),
      tolerances,
    }),
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || `Validation failed (HTTP ${response.status})`);
  }
  return payload;
}

export async function listValidationRuns() {
  const response = await fetch('/api/validation/runs');
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || `Failed to load validation runs (HTTP ${response.status})`);
  }
  return payload;
}

export async function getValidationRun(runId) {
  const response = await fetch(`/api/validation/runs/${runId}`);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || `Failed to load run details (HTTP ${response.status})`);
  }
  return payload;
}

export async function listFindings(filters = {}) {
  const params = new URLSearchParams();
  if (filters.runId && filters.runId !== 'all') params.set('run_id', filters.runId);
  if (filters.severity && filters.severity !== 'all') params.set('severity', filters.severity);
  if (filters.reviewStatus && filters.reviewStatus !== 'all') {
    params.set('review_status', filters.reviewStatus);
  }
  if (filters.findingCategory && filters.findingCategory !== 'all') {
    params.set('finding_category', filters.findingCategory);
  }
  if (filters.search && filters.search.trim()) {
    params.set('search', filters.search.trim());
  }

  const query = params.toString();
  const response = await fetch(`/api/findings${query ? `?${query}` : ''}`);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || `Failed to load findings (HTTP ${response.status})`);
  }
  return payload;
}

export async function updateFindingStatus(findingId, reviewStatus) {
  const response = await fetch(`/api/findings/${findingId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ review_status: reviewStatus }),
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || `Failed to update status (HTTP ${response.status})`);
  }
  return payload;
}
