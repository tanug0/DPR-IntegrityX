"""Deterministic cross-document matching and discrepancy validation engine."""

from collections import defaultdict

from app import config
from app.services.normalizer import are_structure_types_compatible_generic


def resolve_tolerances(overrides: dict | None = None) -> dict:
    """Merge optional caller tolerances with justified configuration defaults."""
    tolerances = dict(config.DEFAULT_VALIDATION_TOLERANCES)
    if overrides:
        for key in tolerances:
            if key in overrides and overrides[key] is not None:
                val = float(overrides[key])
                if val < 0:
                    raise ValueError(f"Tolerance '{key}' cannot be negative.")
                tolerances[key] = val
    return tolerances


def _format_source_label(source: dict) -> str:
    if source.get("source_type") == "pdf":
        return f"{source['filename']} (Page {source['page_number']})"
    cell_refs = source.get("cell_refs") or {}
    refs_str = f" [{', '.join(cell_refs.values())}]" if cell_refs else ""
    return f"{source['filename']} ({source['sheet_name']} Row {source['row_number']}{refs_str})"


def _make_finding(
    *,
    index: int,
    structure_id: str,
    parameter: str,
    pdf_value: str | None,
    excel_value: str | None,
    pdf_source: dict | None,
    excel_source: dict | None,
    rule: str,
    finding_category: str,
    severity: str,
    confidence: str,
    explanation: str,
    suggested_action: str,
) -> dict:
    return {
        "finding_code": f"FND-{index:04d}",
        "structure_id": structure_id or "(Unassigned ID)",
        "parameter": parameter,
        "pdf_value": pdf_value,
        "excel_value": excel_value,
        "pdf_source": pdf_source,
        "excel_source": excel_source,
        "rule": rule,
        "finding_category": finding_category,
        "severity": severity,
        "confidence": confidence,
        "explanation": explanation,
        "suggested_action": suggested_action,
        "review_status": "open",
    }


def _compare_matched_pair(
    pdf_rec: dict,
    excel_rec: dict,
    tolerances: dict,
    next_index_fn,
) -> list[dict]:
    """Compare all extracted parameters for a matched PDF/Excel structure pair."""
    findings: list[dict] = []
    structure_id = (
        pdf_rec["structure_id"]["raw"]
        or excel_rec["structure_id"]["raw"]
        or "(Unassigned ID)"
    )
    pdf_src = pdf_rec["source"]
    xls_src = excel_rec["source"]

    # 1. Chainage comparison
    p_ch = pdf_rec["chainage"]
    e_ch = excel_rec["chainage"]
    if p_ch["raw"] is not None or e_ch["raw"] is not None:
        if p_ch["raw"] is None or e_ch["raw"] is None:
            findings.append(
                _make_finding(
                    index=next_index_fn(),
                    structure_id=structure_id,
                    parameter="chainage",
                    pdf_value=p_ch["raw"] or "Missing",
                    excel_value=e_ch["raw"] or "Missing",
                    pdf_source=pdf_src,
                    excel_source=xls_src,
                    rule="CHECK_CHAINAGE_MISSING",
                    finding_category="missing_attribute",
                    severity="medium",
                    confidence="medium",
                    explanation=(
                        f"Chainage is present in only one source for {structure_id}: "
                        f"PDF='{p_ch['raw'] or 'Missing'}', Excel='{e_ch['raw'] or 'Missing'}'."
                    ),
                    suggested_action="Verify and populate the missing chainage in the source document.",
                )
            )
        elif p_ch["unit_known"] and e_ch["unit_known"]:
            diff = abs(p_ch["normalized_m"] - e_ch["normalized_m"])
            tol = tolerances["chainage_tolerance_m"]
            if diff > tol:
                findings.append(
                    _make_finding(
                        index=next_index_fn(),
                        structure_id=structure_id,
                        parameter="chainage",
                        pdf_value=p_ch["raw"],
                        excel_value=e_ch["raw"],
                        pdf_source=pdf_src,
                        excel_source=xls_src,
                        rule="CHECK_CHAINAGE_CONFLICT",
                        finding_category="confirmed_conflict",
                        severity="high",
                        confidence="high",
                        explanation=(
                            f"Chainage mismatch for {structure_id}: PDF reports '{p_ch['raw']}' "
                            f"({p_ch['normalized_m']:g} m) vs Excel '{e_ch['raw']}' "
                            f"({e_ch['normalized_m']:g} m); difference is {diff:g} m "
                            f"(tolerance: ±{tol:g} m)."
                        ),
                        suggested_action="Confirm alignment survey chainage and reconcile both documents.",
                    )
                )
        else:
            findings.append(
                _make_finding(
                    index=next_index_fn(),
                    structure_id=structure_id,
                    parameter="chainage",
                    pdf_value=p_ch["raw"],
                    excel_value=e_ch["raw"],
                    pdf_source=pdf_src,
                    excel_source=xls_src,
                    rule="CHECK_CHAINAGE_UNCERTAIN_UNIT",
                    finding_category="uncertain_extraction",
                    severity="medium",
                    confidence="low",
                    explanation=(
                        f"Cannot deterministically compare chainage for {structure_id} "
                        f"(PDF='{p_ch['raw']}', Excel='{e_ch['raw']}') because at least one "
                        "value lacks an explicit unit (km/m/+ notation) and units were not assumed."
                    ),
                    suggested_action="Clarify explicit chainage units in the source table or report.",
                )
            )

    # 2. Structure Type comparison
    p_type = pdf_rec["structure_type"]
    e_type = excel_rec["structure_type"]
    if p_type["raw"] is not None or e_type["raw"] is not None:
        if p_type["raw"] is None or e_type["raw"] is None:
            findings.append(
                _make_finding(
                    index=next_index_fn(),
                    structure_id=structure_id,
                    parameter="structure_type",
                    pdf_value=p_type["raw"] or "Missing",
                    excel_value=e_type["raw"] or "Missing",
                    pdf_source=pdf_src,
                    excel_source=xls_src,
                    rule="CHECK_STRUCTURE_TYPE_MISSING",
                    finding_category="missing_attribute",
                    severity="low",
                    confidence="medium",
                    explanation=(
                        f"Structure type is missing in one source for {structure_id}: "
                        f"PDF='{p_type['raw'] or 'Missing'}', Excel='{e_type['raw'] or 'Missing'}'."
                    ),
                    suggested_action="Add explicit structure classification to both records.",
                )
            )
        elif p_type["canonical"] != e_type["canonical"]:
            if are_structure_types_compatible_generic(p_type, e_type):
                findings.append(
                    _make_finding(
                        index=next_index_fn(),
                        structure_id=structure_id,
                        parameter="structure_type",
                        pdf_value=p_type["raw"],
                        excel_value=e_type["raw"],
                        pdf_source=pdf_src,
                        excel_source=xls_src,
                        rule="CHECK_STRUCTURE_TYPE_SPECIFICITY",
                        finding_category="uncertain_extraction",
                        severity="low",
                        confidence="medium",
                        explanation=(
                            f"Structure type specificity differs for {structure_id}: "
                            f"PDF='{p_type['raw']}' vs Excel='{e_type['raw']}'. "
                            "One source uses a generic category."
                        ),
                        suggested_action="Confirm the exact structural classification across both sources.",
                    )
                )
            else:
                findings.append(
                    _make_finding(
                        index=next_index_fn(),
                        structure_id=structure_id,
                        parameter="structure_type",
                        pdf_value=p_type["raw"],
                        excel_value=e_type["raw"],
                        pdf_source=pdf_src,
                        excel_source=xls_src,
                        rule="CHECK_STRUCTURE_TYPE_CONFLICT",
                        finding_category="confirmed_conflict",
                        severity="high",
                        confidence="high",
                        explanation=(
                            f"Conflicting structure type for {structure_id}: PDF states "
                            f"'{p_type['raw']}' while Excel schedule states '{e_type['raw']}'."
                        ),
                        suggested_action="Verify approved structural design type and correct the inconsistent record.",
                    )
                )

    # 3. Length & 4. Width comparisons (same unit-safe numeric tolerance logic)
    for param_key, tol_key, label in (
        ("length", "length_tolerance_m", "Length"),
        ("width", "width_tolerance_m", "Width"),
    ):
        p_dim = pdf_rec[param_key]
        e_dim = excel_rec[param_key]
        if p_dim["raw"] is None and e_dim["raw"] is None:
            continue
        if p_dim["raw"] is None or e_dim["raw"] is None:
            findings.append(
                _make_finding(
                    index=next_index_fn(),
                    structure_id=structure_id,
                    parameter=param_key,
                    pdf_value=p_dim["raw"] or "Missing",
                    excel_value=e_dim["raw"] or "Missing",
                    pdf_source=pdf_src,
                    excel_source=xls_src,
                    rule=f"CHECK_{param_key.upper()}_MISSING",
                    finding_category="missing_attribute",
                    severity="low",
                    confidence="medium",
                    explanation=(
                        f"{label} is present in only one source for {structure_id}: "
                        f"PDF='{p_dim['raw'] or 'Missing'}', Excel='{e_dim['raw'] or 'Missing'}'."
                    ),
                    suggested_action=f"Confirm {label.lower()} from drawings and populate both documents.",
                )
            )
            continue

        if p_dim["unit_known"] and e_dim["unit_known"]:
            diff = abs(p_dim["normalized_m"] - e_dim["normalized_m"])
            tol = tolerances[tol_key]
            if diff > tol:
                findings.append(
                    _make_finding(
                        index=next_index_fn(),
                        structure_id=structure_id,
                        parameter=param_key,
                        pdf_value=p_dim["raw"],
                        excel_value=e_dim["raw"],
                        pdf_source=pdf_src,
                        excel_source=xls_src,
                        rule=f"CHECK_{param_key.upper()}_CONFLICT",
                        finding_category="confirmed_conflict",
                        severity="high",
                        confidence="high",
                        explanation=(
                            f"{label} conflict for {structure_id}: PDF='{p_dim['raw']}' "
                            f"({p_dim['normalized_m']:g} m) vs Excel='{e_dim['raw']}' "
                            f"({e_dim['normalized_m']:g} m); difference is {diff:g} m "
                            f"(tolerance: ±{tol:g} m)."
                        ),
                        suggested_action=f"Reconcile {label.lower()} against structural drawings and BOQ quantities.",
                    )
                )
        else:
            findings.append(
                _make_finding(
                    index=next_index_fn(),
                    structure_id=structure_id,
                    parameter=param_key,
                    pdf_value=p_dim["raw"],
                    excel_value=e_dim["raw"],
                    pdf_source=pdf_src,
                    excel_source=xls_src,
                    rule=f"CHECK_{param_key.upper()}_UNCERTAIN_UNIT",
                    finding_category="uncertain_extraction",
                    severity="medium",
                    confidence="low",
                    explanation=(
                        f"Cannot confirm {label.lower()} match for {structure_id} "
                        f"(PDF='{p_dim['raw']}', Excel='{e_dim['raw']}') because at least one "
                        "source is missing an explicit unit and no unit was assumed."
                    ),
                    suggested_action=f"Add explicit units (e.g., m, mm) for {label.lower()} in the source document.",
                )
            )

    # 5. Span Count comparison
    p_sc = pdf_rec["span_count"]
    e_sc = excel_rec["span_count"]
    if p_sc["raw"] is not None or e_sc["raw"] is not None:
        if p_sc["raw"] is None or e_sc["raw"] is None:
            findings.append(
                _make_finding(
                    index=next_index_fn(),
                    structure_id=structure_id,
                    parameter="span_count",
                    pdf_value=p_sc["raw"] or "Missing",
                    excel_value=e_sc["raw"] or "Missing",
                    pdf_source=pdf_src,
                    excel_source=xls_src,
                    rule="CHECK_SPAN_COUNT_MISSING",
                    finding_category="missing_attribute",
                    severity="low",
                    confidence="medium",
                    explanation=(
                        f"Span count is missing in one source for {structure_id}: "
                        f"PDF='{p_sc['raw'] or 'Missing'}', Excel='{e_sc['raw'] or 'Missing'}'."
                    ),
                    suggested_action="Verify span count against GAD/structural drawings.",
                )
            )
        elif p_sc["valid"] and e_sc["valid"]:
            if p_sc["count"] != e_sc["count"]:
                findings.append(
                    _make_finding(
                        index=next_index_fn(),
                        structure_id=structure_id,
                        parameter="span_count",
                        pdf_value=p_sc["raw"],
                        excel_value=e_sc["raw"],
                        pdf_source=pdf_src,
                        excel_source=xls_src,
                        rule="CHECK_SPAN_COUNT_CONFLICT",
                        finding_category="confirmed_conflict",
                        severity="high",
                        confidence="high",
                        explanation=(
                            f"Span count conflict for {structure_id}: PDF specifies "
                            f"{p_sc['count']} span(s) ('{p_sc['raw']}') whereas Excel "
                            f"specifies {e_sc['count']} span(s) ('{e_sc['raw']}')."
                        ),
                        suggested_action="Reconcile number of spans with structural General Arrangement Drawing.",
                    )
                )
        else:
            findings.append(
                _make_finding(
                    index=next_index_fn(),
                    structure_id=structure_id,
                    parameter="span_count",
                    pdf_value=p_sc["raw"],
                    excel_value=e_sc["raw"],
                    pdf_source=pdf_src,
                    excel_source=xls_src,
                    rule="CHECK_SPAN_COUNT_UNCERTAIN",
                    finding_category="uncertain_extraction",
                    severity="low",
                    confidence="low",
                    explanation=(
                        f"Could not parse span count as an integer on at least one source "
                        f"for {structure_id}: PDF='{p_sc['raw']}', Excel='{e_sc['raw']}'."
                    ),
                    suggested_action="Review raw span count formatting in the source table.",
                )
            )

    # 6. Span Arrangement comparison
    p_sa = pdf_rec["span_arrangement"]
    e_sa = excel_rec["span_arrangement"]
    if p_sa["raw"] is not None or e_sa["raw"] is not None:
        if p_sa["raw"] is None or e_sa["raw"] is None:
            findings.append(
                _make_finding(
                    index=next_index_fn(),
                    structure_id=structure_id,
                    parameter="span_arrangement",
                    pdf_value=p_sa["raw"] or "Missing",
                    excel_value=e_sa["raw"] or "Missing",
                    pdf_source=pdf_src,
                    excel_source=xls_src,
                    rule="CHECK_SPAN_ARRANGEMENT_MISSING",
                    finding_category="missing_attribute",
                    severity="low",
                    confidence="medium",
                    explanation=(
                        f"Span arrangement is missing in one source for {structure_id}: "
                        f"PDF='{p_sa['raw'] or 'Missing'}', Excel='{e_sa['raw'] or 'Missing'}'."
                    ),
                    suggested_action="Verify and complete span arrangement in both documents.",
                )
            )
        elif p_sa["unit_known"] and e_sa["unit_known"]:
            if p_sa["canonical"] != e_sa["canonical"]:
                findings.append(
                    _make_finding(
                        index=next_index_fn(),
                        structure_id=structure_id,
                        parameter="span_arrangement",
                        pdf_value=p_sa["raw"],
                        excel_value=e_sa["raw"],
                        pdf_source=pdf_src,
                        excel_source=xls_src,
                        rule="CHECK_SPAN_ARRANGEMENT_CONFLICT",
                        finding_category="confirmed_conflict",
                        severity="high",
                        confidence="high",
                        explanation=(
                            f"Span arrangement conflict for {structure_id}: PDF='{p_sa['raw']}' "
                            f"(normalized: {p_sa['canonical']}) vs Excel='{e_sa['raw']}' "
                            f"(normalized: {e_sa['canonical']})."
                        ),
                        suggested_action="Check structural drawings to confirm the exact span configuration.",
                    )
                )
        else:
            findings.append(
                _make_finding(
                    index=next_index_fn(),
                    structure_id=structure_id,
                    parameter="span_arrangement",
                    pdf_value=p_sa["raw"],
                    excel_value=e_sa["raw"],
                    pdf_source=pdf_src,
                    excel_source=xls_src,
                    rule="CHECK_SPAN_ARRANGEMENT_UNCERTAIN",
                    finding_category="uncertain_extraction",
                    severity="medium",
                    confidence="low",
                    explanation=(
                        f"Span arrangement for {structure_id} could not be compared reliably "
                        f"(PDF='{p_sa['raw']}', Excel='{e_sa['raw']}') due to missing units or "
                        "non-standard notation."
                    ),
                    suggested_action="Clarify span arrangement notation and units in the source records.",
                )
            )

    return findings


def run_cross_document_validation(
    pdf_records: list[dict],
    excel_records: list[dict],
    tolerances: dict | None = None,
) -> dict:
    """Match PDF & Excel structure records and generate evidence-linked findings."""
    tol = resolve_tolerances(tolerances)
    finding_counter = 0

    def next_index() -> int:
        nonlocal finding_counter
        finding_counter += 1
        return finding_counter

    findings: list[dict] = []
    matched_structures: list[dict] = []
    used_pdf_indices: set[int] = set()
    used_excel_indices: set[int] = set()
    ambiguous_count = 0

    # --- Phase A: Match on normalized Structure ID ---
    pdf_by_id: dict[str, list[int]] = defaultdict(list)
    excel_by_id: dict[str, list[int]] = defaultdict(list)

    for idx, rec in enumerate(pdf_records):
        norm_id = rec["structure_id"]["normalized"]
        if norm_id:
            pdf_by_id[norm_id].append(idx)

    for idx, rec in enumerate(excel_records):
        norm_id = rec["structure_id"]["normalized"]
        if norm_id:
            excel_by_id[norm_id].append(idx)

    all_ids = sorted(set(pdf_by_id.keys()) | set(excel_by_id.keys()))
    for norm_id in all_ids:
        p_indices = pdf_by_id.get(norm_id, [])
        e_indices = excel_by_id.get(norm_id, [])

        if len(p_indices) == 1 and len(e_indices) == 1:
            p_idx, e_idx = p_indices[0], e_indices[0]
            used_pdf_indices.add(p_idx)
            used_excel_indices.add(e_idx)
            p_rec = pdf_records[p_idx]
            e_rec = excel_records[e_idx]
            pair_findings = _compare_matched_pair(p_rec, e_rec, tol, next_index)
            findings.extend(pair_findings)

            matched_structures.append(
                {
                    "structure_id": p_rec["structure_id"]["raw"] or e_rec["structure_id"]["raw"],
                    "match_method": "structure_id",
                    "match_confidence": "high",
                    "conflict_count": sum(
                        1 for f in pair_findings if f["finding_category"] == "confirmed_conflict"
                    ),
                    "finding_count": len(pair_findings),
                    "pdf_record": p_rec,
                    "excel_record": e_rec,
                }
            )
        elif p_indices and e_indices and (len(p_indices) > 1 or len(e_indices) > 1):
            # Never force an ambiguous multi-record Structure ID match.
            used_pdf_indices.update(p_indices)
            used_excel_indices.update(e_indices)
            ambiguous_count += 1
            p_labels = "; ".join(_format_source_label(pdf_records[i]["source"]) for i in p_indices)
            e_labels = "; ".join(_format_source_label(excel_records[i]["source"]) for i in e_indices)
            findings.append(
                _make_finding(
                    index=next_index(),
                    structure_id=norm_id,
                    parameter="record_matching",
                    pdf_value=f"{len(p_indices)} record(s): {p_labels}",
                    excel_value=f"{len(e_indices)} record(s): {e_labels}",
                    pdf_source=pdf_records[p_indices[0]]["source"],
                    excel_source=excel_records[e_indices[0]]["source"],
                    rule="AMBIGUOUS_STRUCTURE_ID_MATCH",
                    finding_category="ambiguous_match",
                    severity="high",
                    confidence="low",
                    explanation=(
                        f"Duplicate records share Structure ID '{norm_id}' "
                        f"({len(p_indices)} in PDF, {len(e_indices)} in Excel). "
                        "Match was flagged as ambiguous instead of forcing a pair."
                    ),
                    suggested_action=(
                        "Inspect duplicate Structure ID entries in both sources and assign "
                        "unique IDs before re-running validation."
                    ),
                )
            )
        elif len(p_indices) > 1 and not e_indices:
            # Duplicate Structure ID within PDF and missing from Excel
            used_pdf_indices.update(p_indices)
            ambiguous_count += 1
            p_labels = "; ".join(_format_source_label(pdf_records[i]["source"]) for i in p_indices)
            findings.append(
                _make_finding(
                    index=next_index(),
                    structure_id=norm_id,
                    parameter="record_matching",
                    pdf_value=f"{len(p_indices)} duplicate record(s): {p_labels}",
                    excel_value="Not present",
                    pdf_source=pdf_records[p_indices[0]]["source"],
                    excel_source=None,
                    rule="DUPLICATE_PDF_STRUCTURE_ID",
                    finding_category="ambiguous_match",
                    severity="high",
                    confidence="low",
                    explanation=(
                        f"Structure ID '{norm_id}' appears {len(p_indices)} times in the PDF "
                        "and is absent from the Excel schedule."
                    ),
                    suggested_action="Deduplicate Structure ID in the PDF and add to Excel schedule if applicable.",
                )
            )
        elif len(e_indices) > 1 and not p_indices:
            used_excel_indices.update(e_indices)
            ambiguous_count += 1
            e_labels = "; ".join(_format_source_label(excel_records[i]["source"]) for i in e_indices)
            findings.append(
                _make_finding(
                    index=next_index(),
                    structure_id=norm_id,
                    parameter="record_matching",
                    pdf_value="Not present",
                    excel_value=f"{len(e_indices)} duplicate record(s): {e_labels}",
                    pdf_source=None,
                    excel_source=excel_records[e_indices[0]]["source"],
                    rule="DUPLICATE_EXCEL_STRUCTURE_ID",
                    finding_category="ambiguous_match",
                    severity="high",
                    confidence="low",
                    explanation=(
                        f"Structure ID '{norm_id}' appears {len(e_indices)} times in the Excel "
                        "schedule and is absent from the PDF report."
                    ),
                    suggested_action="Deduplicate Structure ID in the Excel schedule and verify against the DPR report.",
                )
            )

    # --- Phase B: Secondary match on Chainage + Supporting Attributes ---
    # Only match remaining unmatched records when at least one side has no Structure ID,
    # and never force a match when multiple candidates fall within the chainage window.
    rem_pdf = [i for i in range(len(pdf_records)) if i not in used_pdf_indices]
    rem_excel = [i for i in range(len(excel_records)) if i not in used_excel_indices]
    window_m = tol["chainage_match_window_m"]

    candidate_pairs: dict[int, list[int]] = defaultdict(list)
    reverse_candidates: dict[int, list[int]] = defaultdict(list)

    for p_idx in rem_pdf:
        p_rec = pdf_records[p_idx]
        if not p_rec["chainage"]["unit_known"]:
            continue
        for e_idx in rem_excel:
            e_rec = excel_records[e_idx]
            if not e_rec["chainage"]["unit_known"]:
                continue
            # Do not merge two records that explicitly carry different non-empty IDs.
            if p_rec["structure_id"]["normalized"] and e_rec["structure_id"]["normalized"]:
                continue
            diff = abs(p_rec["chainage"]["normalized_m"] - e_rec["chainage"]["normalized_m"])
            if diff <= window_m:
                candidate_pairs[p_idx].append(e_idx)
                reverse_candidates[e_idx].append(p_idx)

    for p_idx, e_list in candidate_pairs.items():
        if p_idx in used_pdf_indices:
            continue
        if len(e_list) == 1 and len(reverse_candidates[e_list[0]]) == 1:
            e_idx = e_list[0]
            if e_idx in used_excel_indices:
                continue
            used_pdf_indices.add(p_idx)
            used_excel_indices.add(e_idx)
            p_rec = pdf_records[p_idx]
            e_rec = excel_records[e_idx]
            pair_findings = _compare_matched_pair(p_rec, e_rec, tol, next_index)
            findings.extend(pair_findings)
            matched_structures.append(
                {
                    "structure_id": (
                        p_rec["structure_id"]["raw"]
                        or e_rec["structure_id"]["raw"]
                        or f"Chainage {p_rec['chainage']['raw'] or e_rec['chainage']['raw']}"
                    ),
                    "match_method": "chainage_and_attributes",
                    "match_confidence": "medium",
                    "conflict_count": sum(
                        1 for f in pair_findings if f["finding_category"] == "confirmed_conflict"
                    ),
                    "finding_count": len(pair_findings),
                    "pdf_record": p_rec,
                    "excel_record": e_rec,
                }
            )
        elif len(e_list) > 1 or any(len(reverse_candidates[e_idx]) > 1 for e_idx in e_list):
            # Flag ambiguous chainage match without forcing.
            used_pdf_indices.add(p_idx)
            used_excel_indices.update(e_list)
            ambiguous_count += 1
            p_rec = pdf_records[p_idx]
            e_labels = "; ".join(_format_source_label(excel_records[e_i]["source"]) for e_i in e_list)
            findings.append(
                _make_finding(
                    index=next_index(),
                    structure_id=p_rec["structure_id"]["raw"] or "(Unassigned ID)",
                    parameter="record_matching",
                    pdf_value=f"{p_rec['chainage']['raw']} ({_format_source_label(p_rec['source'])})",
                    excel_value=f"{len(e_list)} candidate(s): {e_labels}",
                    pdf_source=p_rec["source"],
                    excel_source=excel_records[e_list[0]]["source"],
                    rule="AMBIGUOUS_CHAINAGE_MATCH",
                    finding_category="ambiguous_match",
                    severity="high",
                    confidence="low",
                    explanation=(
                        f"Multiple candidate records fall within ±{window_m:g} m of chainage "
                        f"'{p_rec['chainage']['raw']}'. No match was forced."
                    ),
                    suggested_action="Assign explicit Structure IDs to disambiguate co-located structures.",
                )
            )

    # --- Phase C: Missing Records ---
    missing_count = 0
    for p_idx, p_rec in enumerate(pdf_records):
        if p_idx in used_pdf_indices:
            continue
        missing_count += 1
        sid = p_rec["structure_id"]["raw"] or "(Unassigned ID)"
        findings.append(
            _make_finding(
                index=next_index(),
                structure_id=sid,
                parameter="record_presence",
                pdf_value=(
                    f"{p_rec['structure_type']['raw'] or 'Structure'} at "
                    f"{p_rec['chainage']['raw'] or 'unknown chainage'}"
                ),
                excel_value="Not present in selected Excel schedule",
                pdf_source=p_rec["source"],
                excel_source=None,
                rule="CHECK_MISSING_IN_SCHEDULE",
                finding_category="missing_record",
                severity="high",
                confidence="high",
                explanation=(
                    f"Structure '{sid}' was extracted from {_format_source_label(p_rec['source'])}, "
                    "but no matching record was found in the selected Excel schedule."
                ),
                suggested_action="Verify whether this structure was omitted from the Excel technical schedule.",
            )
        )

    for e_idx, e_rec in enumerate(excel_records):
        if e_idx in used_excel_indices:
            continue
        missing_count += 1
        sid = e_rec["structure_id"]["raw"] or "(Unassigned ID)"
        findings.append(
            _make_finding(
                index=next_index(),
                structure_id=sid,
                parameter="record_presence",
                pdf_value="Not present in selected PDF report",
                excel_value=(
                    f"{e_rec['structure_type']['raw'] or 'Structure'} at "
                    f"{e_rec['chainage']['raw'] or 'unknown chainage'}"
                ),
                pdf_source=None,
                excel_source=e_rec["source"],
                rule="CHECK_MISSING_IN_REPORT",
                finding_category="missing_record",
                severity="high",
                confidence="high",
                explanation=(
                    f"Structure '{sid}' was extracted from {_format_source_label(e_rec['source'])}, "
                    "but no matching record was found in the selected PDF report."
                ),
                suggested_action="Verify whether this structure is missing from the DPR PDF report.",
            )
        )

    confirmed_conflicts = sum(
        1 for f in findings if f["finding_category"] == "confirmed_conflict"
    )
    uncertain_findings = sum(
        1
        for f in findings
        if f["finding_category"] in {"uncertain_extraction", "ambiguous_match", "missing_attribute"}
    )

    return {
        "tolerances": tol,
        "summary": {
            "pdf_records_count": len(pdf_records),
            "excel_records_count": len(excel_records),
            "matched_count": len(matched_structures),
            "ambiguous_count": ambiguous_count,
            "missing_count": missing_count,
            "findings_count": len(findings),
            "confirmed_conflicts_count": confirmed_conflicts,
            "uncertain_findings_count": uncertain_findings,
        },
        "matched_structures": matched_structures,
        "findings": findings,
    }
