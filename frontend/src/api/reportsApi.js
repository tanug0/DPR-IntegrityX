/**
 * Download helpers for PDF and CSV audit report exports.
 */

function extractDownloadFilename(contentDisposition, fallbackName) {
  if (!contentDisposition) return fallbackName;
  const match = contentDisposition.match(/filename="?([^"]+)"?/i);
  return match && match[1] ? match[1] : fallbackName;
}

async function triggerFileDownload(url, fallbackFilename) {
  const response = await fetch(url);
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(
      payload.detail || `Download failed with status HTTP ${response.status}.`
    );
  }

  const blob = await response.blob();
  const filename = extractDownloadFilename(
    response.headers.get('Content-Disposition'),
    fallbackFilename
  );

  const objectUrl = URL.createObjectURL(blob);
  try {
    const link = document.createElement('a');
    link.href = objectUrl;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
  } finally {
    URL.revokeObjectURL(objectUrl);
  }
}

export function downloadAuditReportPdf(runId) {
  return triggerFileDownload(
    `/api/reports/runs/${runId}/pdf`,
    `dpr_integrityx_audit_run_${runId}.pdf`
  );
}

export function downloadFindingsCsv(runId) {
  return triggerFileDownload(
    `/api/reports/runs/${runId}/csv`,
    `dpr_integrityx_findings_run_${runId}.csv`
  );
}
