export function SeverityBadge({ severity }) {
  const styles = {
    high: 'bg-rose-50 text-rose-700 ring-rose-200',
    medium: 'bg-amber-50 text-amber-800 ring-amber-200',
    low: 'bg-slate-100 text-slate-700 ring-slate-200',
  };
  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium capitalize ring-1 ring-inset ${
        styles[severity] || styles.low
      }`}
    >
      {severity}
    </span>
  );
}

export function CategoryBadge({ category }) {
  const map = {
    confirmed_conflict: {
      label: 'Confirmed Conflict',
      cls: 'bg-rose-50 text-rose-700 ring-rose-200',
    },
    missing_record: {
      label: 'Missing Record',
      cls: 'bg-orange-50 text-orange-800 ring-orange-200',
    },
    ambiguous_match: {
      label: 'Ambiguous Match',
      cls: 'bg-purple-50 text-purple-800 ring-purple-200',
    },
    uncertain_extraction: {
      label: 'Uncertain Extraction',
      cls: 'bg-amber-50 text-amber-800 ring-amber-200',
    },
    missing_attribute: {
      label: 'Missing Attribute',
      cls: 'bg-slate-100 text-slate-700 ring-slate-200',
    },
  };
  const info = map[category] || {
    label: category,
    cls: 'bg-slate-100 text-slate-700 ring-slate-200',
  };
  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${info.cls}`}
    >
      {info.label}
    </span>
  );
}

export function ConfidenceBadge({ confidence }) {
  const styles = {
    high: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
    medium: 'bg-sky-50 text-sky-700 ring-sky-200',
    low: 'bg-amber-50 text-amber-800 ring-amber-200',
  };
  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium capitalize ring-1 ring-inset ${
        styles[confidence] || styles.medium
      }`}
    >
      {confidence} conf.
    </span>
  );
}

export function ReviewStatusBadge({ status }) {
  const styles = {
    open: 'bg-sky-50 text-sky-700 ring-sky-200',
    acknowledged: 'bg-amber-50 text-amber-800 ring-amber-200',
    resolved: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
    dismissed: 'bg-slate-100 text-slate-600 ring-slate-200',
  };
  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium capitalize ring-1 ring-inset ${
        styles[status] || styles.open
      }`}
    >
      {status}
    </span>
  );
}

export function formatSourceCitation(source) {
  if (!source) return 'Not present';
  if (source.source_type === 'pdf') {
    return `${source.filename} · Page ${source.page_number}`;
  }
  const refs = source.cell_refs ? Object.values(source.cell_refs).join(', ') : '';
  return `${source.filename} · ${source.sheet_name} Row ${source.row_number}${refs ? ` (${refs})` : ''}`;
}
