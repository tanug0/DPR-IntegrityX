"""Deterministic extraction of bridge and culvert records from PDF & Excel."""

import json
from pathlib import Path
import re

import pymupdf

from app.services.normalizer import (
    clean_raw_text,
    extract_unit_from_header,
    normalize_chainage,
    normalize_dimension_m,
    normalize_span_arrangement,
    normalize_span_count,
    normalize_structure_id,
    normalize_structure_type,
)

# Column/label aliases mapped to canonical attribute keys.
_FIELD_ALIASES = {
    "structure_id": (
        "structure id",
        "str id",
        "str. id",
        "structure no",
        "structure no.",
        "bridge id",
        "culvert id",
        "bridge / culvert id",
        "bridge/culvert id",
    ),
    "structure_type": (
        "structure type",
        "type of structure",
        "bridge type",
        "culvert type",
        "category",
        "proposed structure",
        "type",
    ),
    "chainage": (
        "design chainage",
        "chainage",
        "existing chainage",
        "ch.",
        "location chainage",
    ),
    "length": (
        "total length",
        "overall length",
        "bridge length",
        "structure length",
        "length",
    ),
    "span_count": (
        "number of spans",
        "no. of spans",
        "no of spans",
        "no. of span",
        "no of span",
        "span count",
        "spans",
    ),
    "span_arrangement": (
        "span arrangement",
        "span configuration",
        "span config",
        "arrangement",
        "ventway",
        "size / span",
        "span / ventway",
    ),
    "width": (
        "overall width",
        "deck width",
        "roadway width",
        "carriageway width",
        "structure width",
        "width",
    ),
}

_SUMMARY_ROW_PREFIXES = ("total", "grand total", "sub total", "subtotal", "note", "notes")

_KV_LINE_RE = re.compile(r"^\s*([A-Za-z0-9 ./_-]{2,40}?)\s*[:\-]\s*(.+?)\s*$")


def _match_field_alias(header_text: str | None) -> str | None:
    """Match a column or label name to a canonical structure attribute."""
    if not header_text:
        return None
    cleaned = re.sub(r"\([^)]*\)|\[[^\]]*\]", "", header_text).strip().lower()
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" :.-")
    if not cleaned:
        return None

    for field_name, aliases in _FIELD_ALIASES.items():
        if cleaned in aliases:
            return field_name

    # Substring fallback ordered carefully so 'span arrangement' matches before 'spans'.
    if "structure" in cleaned and "id" in cleaned:
        return "structure_id"
    if "structure" in cleaned and "type" in cleaned:
        return "structure_type"
    if "chainage" in cleaned:
        return "chainage"
    if "span" in cleaned and ("arrangement" in cleaned or "config" in cleaned):
        return "span_arrangement"
    if "span" in cleaned and ("no" in cleaned or "number" in cleaned or "count" in cleaned):
        return "span_count"
    if "length" in cleaned and "span" not in cleaned:
        return "length"
    if "width" in cleaned:
        return "width"
    return None


def _build_normalized_record(raw_fields: dict, header_units: dict, source: dict) -> dict:
    """Create a normalized, traceable structure record from raw extracted strings."""
    sid = normalize_structure_id(raw_fields.get("structure_id"))
    stype = normalize_structure_type(raw_fields.get("structure_type"))
    chainage = normalize_chainage(
        raw_fields.get("chainage"),
        header_unit=header_units.get("chainage"),
    )
    length = normalize_dimension_m(
        raw_fields.get("length"),
        header_unit=header_units.get("length"),
    )
    span_count = normalize_span_count(raw_fields.get("span_count"))
    span_arr = normalize_span_arrangement(
        raw_fields.get("span_arrangement"),
        header_unit=header_units.get("span_arrangement"),
    )
    width = normalize_dimension_m(
        raw_fields.get("width"),
        header_unit=header_units.get("width"),
    )

    # Derive span_count only if span_arrangement explicitly yielded an integer count
    # and span_count was omitted, flagging derivation honestly in notes.
    notes = []
    for item in (chainage, length, span_count, span_arr, width):
        if item.get("note"):
            notes.append(item["note"])

    return {
        "structure_id": sid,
        "structure_type": stype,
        "chainage": chainage,
        "length": length,
        "span_count": span_count,
        "span_arrangement": span_arr,
        "width": width,
        "raw_fields": {k: clean_raw_text(v) for k, v in raw_fields.items() if clean_raw_text(v)},
        "extraction_notes": notes,
        "source": source,
    }


def _find_excel_header_row(rows: list[dict]) -> tuple[int | None, dict[int, tuple[str, str | None]]]:
    """Scan Excel rows to locate the true structure-table header row."""
    best_row_idx = None
    best_mapping: dict[int, tuple[str, str | None]] = {}

    for idx, row in enumerate(rows):
        mapping: dict[int, tuple[str, str | None]] = {}
        for cell in row.get("cells", []):
            val_str = clean_raw_text(cell.get("value"))
            if not val_str:
                continue
            field_name = _match_field_alias(val_str)
            if field_name and field_name not in {m[0] for m in mapping.values()}:
                header_unit = extract_unit_from_header(val_str)
                mapping[cell["col_index"]] = (field_name, header_unit)

        if len(mapping) >= 2 and len(mapping) > len(best_mapping):
            best_mapping = mapping
            best_row_idx = idx

    return best_row_idx, best_mapping


def extract_structures_from_excel_rows(
    document: dict,
    sheet_rows: list[dict],
) -> list[dict]:
    """Extract normalized structure records from persisted SQLite Excel sheets."""
    records = []

    for sheet in sheet_rows:
        sheet_name = sheet["sheet_name"]
        rows = json.loads(sheet["rows_json"])
        if not rows:
            continue

        header_idx, col_mapping = _find_excel_header_row(rows)
        if header_idx is None or not col_mapping:
            continue

        header_units = {
            field_name: unit
            for field_name, unit in col_mapping.values()
            if unit is not None
        }

        for row in rows[header_idx + 1 :]:
            row_number = row["row_number"]
            raw_fields: dict[str, str | None] = {}
            cell_refs: dict[str, str] = {}

            for cell in row.get("cells", []):
                col_idx = cell["col_index"]
                if col_idx not in col_mapping:
                    continue
                field_name, _ = col_mapping[col_idx]
                val_str = clean_raw_text(cell.get("value"))
                if val_str is not None:
                    raw_fields[field_name] = val_str
                    cell_refs[field_name] = cell["cell_ref"]

            if not raw_fields:
                continue

            # Skip obvious summary/footer rows or rows that only have a serial/empty note
            first_text = " ".join(str(v).lower() for v in raw_fields.values())
            if any(first_text.startswith(prefix) for prefix in _SUMMARY_ROW_PREFIXES):
                continue

            # Require at least a structure_id OR (chainage + another technical attribute)
            has_identity = bool(raw_fields.get("structure_id")) or (
                bool(raw_fields.get("chainage")) and len(raw_fields) >= 2
            )
            if not has_identity:
                continue

            source = {
                "document_id": document["id"],
                "filename": document["original_filename"],
                "source_type": "excel",
                "sheet_name": sheet_name,
                "row_number": row_number,
                "cell_refs": cell_refs,
            }
            records.append(_build_normalized_record(raw_fields, header_units, source))

    return records


def _parse_kv_blocks_from_page(
    text: str,
    document: dict,
    page_number: int,
) -> list[dict]:
    """Parse labeled key-value structure blocks on a PDF page."""
    records = []
    current_fields: dict[str, str] = {}
    current_units: dict[str, str] = {}
    current_lines: list[str] = []

    def flush():
        nonlocal current_fields, current_units, current_lines
        if not current_fields:
            return
        has_identity = bool(current_fields.get("structure_id")) or (
            bool(current_fields.get("chainage")) and len(current_fields) >= 2
        )
        if has_identity:
            source = {
                "document_id": document["id"],
                "filename": document["original_filename"],
                "source_type": "pdf",
                "page_number": page_number,
                "excerpt": "\n".join(current_lines[:10]),
            }
            records.append(_build_normalized_record(current_fields, current_units, source))
        current_fields = {}
        current_units = {}
        current_lines = []

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            flush()
            continue

        match = _KV_LINE_RE.match(stripped)
        if not match:
            continue

        label, value = match.group(1), match.group(2)
        field_name = _match_field_alias(label)
        if not field_name:
            continue

        # Starting a new Structure ID or repeating an already-populated field
        # indicates a new record block even if PyMuPDF omits blank lines.
        if field_name in current_fields:
            flush()

        current_fields[field_name] = value
        unit = extract_unit_from_header(label)
        if unit:
            current_units[field_name] = unit
        current_lines.append(stripped)

    flush()
    return records


def _parse_delimited_tables_from_page(
    text: str,
    document: dict,
    page_number: int,
) -> list[dict]:
    """Parse pipe- or multi-space-delimited tabular lines on a PDF page."""
    records = []
    lines = [ln.rstrip() for ln in text.splitlines() if ln.strip()]

    active_mapping: dict[int, tuple[str, str | None]] = {}
    header_units: dict[str, str] = {}
    delimiter_mode = None  # 'pipe' | 'spaces'

    def split_line(line_str: str, mode: str) -> list[str]:
        if mode == "pipe":
            parts = [p.strip() for p in line_str.strip().strip("|").split("|")]
            return parts
        return [p.strip() for p in re.split(r"\s{2,}|\t+", line_str.strip()) if p.strip()]

    for line in lines:
        if "|" in line:
            parts = split_line(line, "pipe")
            mode = "pipe"
        else:
            parts = split_line(line, "spaces")
            mode = "spaces"

        if len(parts) < 2:
            active_mapping = {}
            header_units = {}
            continue

        # Check whether this line is a header row.
        candidate_mapping: dict[int, tuple[str, str | None]] = {}
        for idx, col in enumerate(parts):
            field_name = _match_field_alias(col)
            if field_name and field_name not in {m[0] for m in candidate_mapping.values()}:
                candidate_mapping[idx] = (field_name, extract_unit_from_header(col))

        if len(candidate_mapping) >= 2:
            active_mapping = candidate_mapping
            delimiter_mode = mode
            header_units = {
                fn: u for fn, u in candidate_mapping.values() if u is not None
            }
            continue

        if not active_mapping or mode != delimiter_mode:
            continue

        raw_fields: dict[str, str] = {}
        for idx, (field_name, _) in active_mapping.items():
            if idx < len(parts):
                val = clean_raw_text(parts[idx])
                if val is not None:
                    raw_fields[field_name] = val

        if not raw_fields:
            continue

        has_identity = bool(raw_fields.get("structure_id")) or (
            bool(raw_fields.get("chainage")) and len(raw_fields) >= 2
        )
        if not has_identity:
            continue

        source = {
            "document_id": document["id"],
            "filename": document["original_filename"],
            "source_type": "pdf",
            "page_number": page_number,
            "excerpt": line.strip(),
        }
        records.append(_build_normalized_record(raw_fields, header_units, source))

    return records


def _parse_pymupdf_tables_on_file(
    pdf_path: Path,
    document: dict,
) -> list[dict]:
    """Use PyMuPDF table detection for bordered PDF tables when file exists."""
    if not pdf_path.exists():
        return []

    records = []
    try:
        doc = pymupdf.open(pdf_path)
    except Exception:
        return []

    try:
        for page_number, page in enumerate(doc, start=1):
            try:
                finder = page.find_tables()
            except Exception:
                continue

            for table in finder.tables:
                rows = table.extract() or []
                if len(rows) < 2:
                    continue

                header_idx = None
                col_mapping: dict[int, tuple[str, str | None]] = {}
                for idx, row in enumerate(rows):
                    mapping: dict[int, tuple[str, str | None]] = {}
                    for col_idx, cell_val in enumerate(row):
                        txt = clean_raw_text(cell_val)
                        if not txt:
                            continue
                        field_name = _match_field_alias(txt)
                        if field_name and field_name not in {m[0] for m in mapping.values()}:
                            mapping[col_idx] = (field_name, extract_unit_from_header(txt))
                    if len(mapping) >= 2 and len(mapping) > len(col_mapping):
                        col_mapping = mapping
                        header_idx = idx

                if header_idx is None or not col_mapping:
                    continue

                header_units = {
                    fn: u for fn, u in col_mapping.values() if u is not None
                }

                for row in rows[header_idx + 1 :]:
                    raw_fields: dict[str, str] = {}
                    row_cells_text = []
                    for col_idx, (field_name, _) in col_mapping.items():
                        if col_idx < len(row):
                            val = clean_raw_text(row[col_idx])
                            if val is not None:
                                raw_fields[field_name] = val
                                row_cells_text.append(val)

                    if not raw_fields:
                        continue
                    has_identity = bool(raw_fields.get("structure_id")) or (
                        bool(raw_fields.get("chainage")) and len(raw_fields) >= 2
                    )
                    if not has_identity:
                        continue

                    source = {
                        "document_id": document["id"],
                        "filename": document["original_filename"],
                        "source_type": "pdf",
                        "page_number": page_number,
                        "excerpt": " | ".join(row_cells_text),
                    }
                    records.append(_build_normalized_record(raw_fields, header_units, source))
    finally:
        doc.close()

    return records


def extract_structures_from_pdf_pages(
    document: dict,
    page_rows: list[dict],
) -> list[dict]:
    """Extract normalized structure records from PDF pages (tables + KV blocks)."""
    # 1. Bordered PDF tables via PyMuPDF find_tables() if stored file is present
    storage_path_str = document.get("storage_path") or ""
    table_records = (
        _parse_pymupdf_tables_on_file(Path(storage_path_str), document)
        if storage_path_str
        else []
    )

    # 2. Key-value blocks and text-delimited tables from extracted pdf_pages text
    text_records = []
    for page in page_rows:
        if not page.get("has_text"):
            continue
        page_num = page["page_number"]
        text = page["text_content"]
        text_records.extend(_parse_kv_blocks_from_page(text, document, page_num))
        text_records.extend(_parse_delimited_tables_from_page(text, document, page_num))

    # Merge without duplicating the same structure extracted twice on the same page.
    combined: list[dict] = []
    seen_keys: set[tuple[int, str]] = set()

    for rec in table_records + text_records:
        page_num = rec["source"]["page_number"]
        norm_id = rec["structure_id"]["normalized"]
        chain_m = rec["chainage"]["normalized_m"]
        dedup_token = norm_id or f"CH:{chain_m}:{rec['structure_type']['canonical']}"

        # Note: if a document genuinely has duplicate IDs on DIFFERENT rows/pages,
        # only deduplicate if both source excerpts look identical on the same page
        # (e.g. PyMuPDF table + text parser hitting the same table).
        excerpt_sig = re.sub(r"\s+", " ", rec["source"].get("excerpt", "")).strip()
        key = (page_num, f"{dedup_token}::{excerpt_sig[:80]}")
        if norm_id and any(
            existing["source"]["page_number"] == page_num
            and existing["structure_id"]["normalized"] == norm_id
            and (
                existing in table_records and rec in text_records
            )
            for existing in combined
        ):
            continue
        if key in seen_keys:
            continue
        seen_keys.add(key)
        combined.append(rec)

    return combined
