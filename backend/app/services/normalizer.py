"""Deterministic normalization helpers for structure attributes and units.

All functions preserve original values and never assume missing units.
"""

import re
from typing import Any

_UNIT_MULTIPLIERS_TO_M = {
    "m": 1.0,
    "meter": 1.0,
    "meters": 1.0,
    "metre": 1.0,
    "metres": 1.0,
    "km": 1000.0,
    "kilometer": 1000.0,
    "kilometers": 1000.0,
    "kilometre": 1000.0,
    "kilometres": 1000.0,
    "cm": 0.01,
    "mm": 0.001,
}

_HEADER_UNIT_RE = re.compile(
    r"(?:\(|\[|\bin\s+|\b)(km|kilometres?|kilometers?|metres?|meters?|mm|cm|m)(?:\)|\]|\b)",
    re.IGNORECASE,
)

_CHAINAGE_PLUS_RE = re.compile(
    r"^(?:km\.?|ch\.?|chainage)?\s*(\d+)\s*\+\s*(\d+(?:\.\d+)?)\s*(km|m)?$",
    re.IGNORECASE,
)
_VALUE_WITH_UNIT_RE = re.compile(
    r"^(?:km\.?|ch\.?)?\s*([-+]?\d+(?:,\d{3})*(?:\.\d+)?)\s*([a-zA-Z]+)?$",
    re.IGNORECASE,
)
_PREFIX_KM_RE = re.compile(
    r"^(?:km\.?)\s*([-+]?\d+(?:,\d{3})*(?:\.\d+)?)$",
    re.IGNORECASE,
)

_STRUCTURE_TYPE_ALIASES = {
    "major bridge": ("major_bridge", "Major Bridge", False),
    "mjb": ("major_bridge", "Major Bridge", False),
    "minor bridge": ("minor_bridge", "Minor Bridge", False),
    "mnb": ("minor_bridge", "Minor Bridge", False),
    "box culvert": ("box_culvert", "Box Culvert", False),
    "rcc box culvert": ("box_culvert", "Box Culvert", False),
    "box": ("box_culvert", "Box Culvert", False),
    "pipe culvert": ("pipe_culvert", "Pipe Culvert", False),
    "hume pipe culvert": ("pipe_culvert", "Pipe Culvert", False),
    "hpc": ("pipe_culvert", "Pipe Culvert", False),
    "slab culvert": ("slab_culvert", "Slab Culvert", False),
    "rob": ("rob", "ROB", False),
    "road over bridge": ("rob", "ROB", False),
    "rub": ("rub", "RUB", False),
    "road under bridge": ("rub", "RUB", False),
    "vup": ("vup", "VUP", False),
    "vehicular underpass": ("vup", "VUP", False),
    "pup": ("pup", "PUP", False),
    "pedestrian underpass": ("pup", "PUP", False),
    "lvup": ("lvup", "LVUP", False),
    "flyover": ("flyover", "Flyover", False),
    "causeway": ("causeway", "Causeway", False),
    "bridge": ("bridge", "Bridge", True),
    "culvert": ("culvert", "Culvert", True),
}

_GENERIC_COMPATIBLE_GROUPS = {
    "bridge": {"major_bridge", "minor_bridge", "rob", "flyover", "bridge"},
    "culvert": {"box_culvert", "pipe_culvert", "slab_culvert", "culvert"},
}


def clean_raw_text(value: Any) -> str | None:
    """Convert non-empty cell or text values into trimmed strings."""
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() in {"nan", "none", "null", "-", "—", "n/a", "na"}:
        return None
    return re.sub(r"\s+", " ", text)


def _canonical_unit(unit_token: str | None) -> str | None:
    if not unit_token:
        return None
    lower = unit_token.strip().lower()
    if lower in {"m", "meter", "meters", "metre", "metres"}:
        return "m"
    if lower in {"km", "kilometer", "kilometers", "kilometre", "kilometres"}:
        return "km"
    if lower in {"mm", "cm"}:
        return lower
    return None


def extract_unit_from_header(header_text: str | None) -> str | None:
    """Extract an explicit unit like (m) or (km) from a column header."""
    if not header_text:
        return None
    matches = _HEADER_UNIT_RE.findall(header_text)
    if not matches:
        return None
    # Prefer the last explicit unit token in the header (e.g. 'Length (m)').
    return _canonical_unit(matches[-1])


def normalize_structure_id(raw: Any) -> dict:
    """Normalize a structure ID for matching while preserving the raw string."""
    raw_str = clean_raw_text(raw)
    if not raw_str:
        return {"raw": None, "normalized": None, "compact": None}
    upper = raw_str.upper()
    normalized = re.sub(r"\s+", "-", upper)
    normalized = re.sub(r"-{2,}", "-", normalized)
    compact = re.sub(r"[^A-Z0-9]", "", upper)
    return {
        "raw": raw_str,
        "normalized": normalized,
        "compact": compact or None,
    }


def normalize_structure_type(raw: Any) -> dict:
    """Map known structure type synonyms while preserving raw wording."""
    raw_str = clean_raw_text(raw)
    if not raw_str:
        return {
            "raw": None,
            "canonical": None,
            "display": None,
            "is_generic": False,
        }

    key = re.sub(r"[_-]+", " ", raw_str.lower()).strip()
    key = re.sub(r"\s+", " ", key)
    if key in _STRUCTURE_TYPE_ALIASES:
        canonical, display, is_generic = _STRUCTURE_TYPE_ALIASES[key]
        return {
            "raw": raw_str,
            "canonical": canonical,
            "display": display,
            "is_generic": is_generic,
        }

    return {
        "raw": raw_str,
        "canonical": re.sub(r"[^a-z0-9]+", "_", key).strip("_"),
        "display": raw_str,
        "is_generic": False,
    }


def are_structure_types_compatible_generic(type_a: dict, type_b: dict) -> bool:
    """Return True if one type is a generic parent (e.g. Culvert) of the other."""
    canon_a = type_a.get("canonical")
    canon_b = type_b.get("canonical")
    if not canon_a or not canon_b or canon_a == canon_b:
        return False
    if type_a.get("is_generic") and canon_b in _GENERIC_COMPATIBLE_GROUPS.get(canon_a, set()):
        return True
    if type_b.get("is_generic") and canon_a in _GENERIC_COMPATIBLE_GROUPS.get(canon_b, set()):
        return True
    return False


def normalize_chainage(raw: Any, header_unit: str | None = None) -> dict:
    """Normalize explicit highway chainages to meters without guessing missing units."""
    raw_str = clean_raw_text(raw)
    if not raw_str:
        return {
            "raw": None,
            "normalized_m": None,
            "unit": None,
            "unit_known": False,
            "note": None,
        }

    plus_match = _CHAINAGE_PLUS_RE.match(raw_str)
    if plus_match:
        km_part = int(plus_match.group(1))
        m_part = float(plus_match.group(2))
        if m_part >= 1000:
            return {
                "raw": raw_str,
                "normalized_m": None,
                "unit": None,
                "unit_known": False,
                "note": "Chainage meter offset >= 1000 is non-standard; could not normalize safely.",
            }
        total_m = round(km_part * 1000.0 + m_part, 3)
        return {
            "raw": raw_str,
            "normalized_m": total_m,
            "unit": "km+m",
            "unit_known": True,
            "note": None,
        }

    prefix_km = _PREFIX_KM_RE.match(raw_str)
    if prefix_km:
        num = float(prefix_km.group(1).replace(",", ""))
        return {
            "raw": raw_str,
            "normalized_m": round(num * 1000.0, 3),
            "unit": "km",
            "unit_known": True,
            "note": None,
        }

    val_match = _VALUE_WITH_UNIT_RE.match(raw_str)
    if val_match:
        num = float(val_match.group(1).replace(",", ""))
        inline_unit = _canonical_unit(val_match.group(2))
        if val_match.group(2) and inline_unit is None:
            return {
                "raw": raw_str,
                "normalized_m": None,
                "unit": val_match.group(2),
                "unit_known": False,
                "note": f"Unrecognized chainage unit '{val_match.group(2)}'.",
            }
        effective_unit = inline_unit or _canonical_unit(header_unit)
        if effective_unit in {"km", "m"}:
            return {
                "raw": raw_str,
                "normalized_m": round(num * _UNIT_MULTIPLIERS_TO_M[effective_unit], 3),
                "unit": effective_unit,
                "unit_known": True,
                "note": None,
            }
        return {
            "raw": raw_str,
            "normalized_m": None,
            "unit": None,
            "unit_known": False,
            "note": "Chainage unit is missing (no km/m/+ notation); value was not assumed.",
        }

    return {
        "raw": raw_str,
        "normalized_m": None,
        "unit": None,
        "unit_known": False,
        "note": "Could not parse chainage format deterministically.",
    }


def normalize_dimension_m(raw: Any, header_unit: str | None = None) -> dict:
    """Normalize a linear dimension (length or width) to meters if unit is explicit."""
    raw_str = clean_raw_text(raw)
    if not raw_str:
        return {
            "raw": None,
            "normalized_m": None,
            "unit": None,
            "unit_known": False,
            "note": None,
        }

    match = _VALUE_WITH_UNIT_RE.match(raw_str)
    if not match:
        return {
            "raw": raw_str,
            "normalized_m": None,
            "unit": None,
            "unit_known": False,
            "note": "Dimension format could not be parsed numerically.",
        }

    num = float(match.group(1).replace(",", ""))
    inline_unit_raw = match.group(2)
    inline_unit = _canonical_unit(inline_unit_raw)
    if inline_unit_raw and inline_unit is None:
        return {
            "raw": raw_str,
            "normalized_m": None,
            "unit": inline_unit_raw,
            "unit_known": False,
            "note": f"Unrecognized unit '{inline_unit_raw}'.",
        }

    effective_unit = inline_unit or _canonical_unit(header_unit)
    if not effective_unit:
        return {
            "raw": raw_str,
            "normalized_m": None,
            "unit": None,
            "unit_known": False,
            "note": "Unit is missing; numeric value preserved without assuming meters.",
        }

    multiplier = _UNIT_MULTIPLIERS_TO_M[effective_unit]
    return {
        "raw": raw_str,
        "normalized_m": round(num * multiplier, 4),
        "unit": effective_unit,
        "unit_known": True,
        "note": None,
    }


def normalize_span_count(raw: Any) -> dict:
    """Extract an integer span count where explicitly stated."""
    raw_str = clean_raw_text(raw)
    if not raw_str:
        return {"raw": None, "count": None, "valid": False, "note": None}

    match = re.match(r"^(\d+)(?:\s*(?:spans?|nos?\.?|cells?|vents?))?$", raw_str, re.IGNORECASE)
    if match:
        return {
            "raw": raw_str,
            "count": int(match.group(1)),
            "valid": True,
            "note": None,
        }

    # Handle float-formatted integers from Excel like '4.0'
    float_match = re.match(r"^(\d+)\.0+$", raw_str)
    if float_match:
        return {
            "raw": raw_str,
            "count": int(float_match.group(1)),
            "valid": True,
            "note": None,
        }

    return {
        "raw": raw_str,
        "count": None,
        "valid": False,
        "note": "Span count is not an unambiguous integer.",
    }


def normalize_span_arrangement(raw: Any, header_unit: str | None = None) -> dict:
    """Normalize span arrangement expressions (e.g. '3 x 15 m', '2x20m + 1x25m')."""
    raw_str = clean_raw_text(raw)
    if not raw_str:
        return {
            "raw": None,
            "segments": [],
            "total_spans": None,
            "total_length_m": None,
            "unit": None,
            "unit_known": False,
            "canonical": None,
            "note": None,
        }

    # Check for trailing unit across the whole expression, e.g. '2 x 20 + 1 x 25 m'
    trailing_unit_match = re.search(
        r"\b(km|kilometres?|kilometers?|metres?|meters?|mm|cm|m)\s*$",
        raw_str,
        re.IGNORECASE,
    )
    trailing_unit = _canonical_unit(trailing_unit_match.group(1)) if trailing_unit_match else None
    fallback_unit = trailing_unit or _canonical_unit(header_unit)

    # Handle box culvert 3-part ventway format like '2 x 4.0 x 3.0 m'
    vent_match = re.match(
        r"^(\d+)\s*[xX×*]\s*(\d+(?:\.\d+)?)\s*[xX×*]\s*(\d+(?:\.\d+)?)\s*(km|mm|cm|m|metres?|meters?)?$",
        raw_str,
    )
    if vent_match:
        count = int(vent_match.group(1))
        width_val = float(vent_match.group(2))
        height_val = float(vent_match.group(3))
        unit = _canonical_unit(vent_match.group(4)) or _canonical_unit(header_unit)
        if unit:
            mult = _UNIT_MULTIPLIERS_TO_M[unit]
            w_m = round(width_val * mult, 3)
            h_m = round(height_val * mult, 3)
            return {
                "raw": raw_str,
                "segments": [{"count": count, "length_m": w_m, "height_m": h_m}],
                "total_spans": count,
                "total_length_m": round(count * w_m, 3),
                "unit": unit,
                "unit_known": True,
                "canonical": f"{count} x {w_m:g} x {h_m:g} m",
                "note": None,
            }
        return {
            "raw": raw_str,
            "segments": [],
            "total_spans": count,
            "total_length_m": None,
            "unit": None,
            "unit_known": False,
            "canonical": None,
            "note": "Ventway dimensions lack an explicit unit; meters not assumed.",
        }

    parts = [p.strip() for p in re.split(r"\s*\+\s*", raw_str) if p.strip()]
    segments = []
    any_missing_unit = False
    resolved_unit = None

    seg_mul_re = re.compile(
        r"^(\d+)\s*(?:[xX×*@]|spans?\s*(?:of)?)\s*(\d+(?:\.\d+)?)\s*(km|mm|cm|m|metres?|meters?)?$",
        re.IGNORECASE,
    )
    seg_single_re = re.compile(
        r"^(\d+(?:\.\d+)?)\s*(km|mm|cm|m|metres?|meters?)?$",
        re.IGNORECASE,
    )

    for part in parts:
        mul_m = seg_mul_re.match(part)
        if mul_m:
            cnt = int(mul_m.group(1))
            val = float(mul_m.group(2))
            u = _canonical_unit(mul_m.group(3)) or fallback_unit
            if not u:
                any_missing_unit = True
                segments.append({"count": cnt, "length_raw": val})
            else:
                resolved_unit = u
                segments.append(
                    {"count": cnt, "length_m": round(val * _UNIT_MULTIPLIERS_TO_M[u], 3)}
                )
            continue

        single_m = seg_single_re.match(part)
        if single_m:
            val = float(single_m.group(1))
            u = _canonical_unit(single_m.group(2)) or fallback_unit
            if not u:
                any_missing_unit = True
                segments.append({"count": 1, "length_raw": val})
            else:
                resolved_unit = u
                segments.append(
                    {"count": 1, "length_m": round(val * _UNIT_MULTIPLIERS_TO_M[u], 3)}
                )
            continue

        return {
            "raw": raw_str,
            "segments": [],
            "total_spans": None,
            "total_length_m": None,
            "unit": None,
            "unit_known": False,
            "canonical": None,
            "note": "Span arrangement could not be parsed into standard segments.",
        }

    total_spans = sum(seg["count"] for seg in segments)
    if any_missing_unit or not segments:
        return {
            "raw": raw_str,
            "segments": segments,
            "total_spans": total_spans or None,
            "total_length_m": None,
            "unit": None,
            "unit_known": False,
            "canonical": None,
            "note": "Span arrangement unit is missing; span lengths were not assumed to be meters.",
        }

    total_length_m = round(sum(seg["count"] * seg["length_m"] for seg in segments), 3)
    canonical = " + ".join(f"{seg['count']} x {seg['length_m']:g} m" for seg in segments)
    return {
        "raw": raw_str,
        "segments": segments,
        "total_spans": total_spans,
        "total_length_m": total_length_m,
        "unit": resolved_unit,
        "unit_known": True,
        "canonical": canonical,
        "note": None,
    }
