"""Generate synthetic PDF & Excel bridge/culvert fixtures for testing.

SYNTHETIC — NOT OFFICIAL NHAI DATA.
"""

import json
from pathlib import Path

import openpyxl
import pymupdf

OUTPUT_DIR = Path(__file__).resolve().parent / "synthetic"
DISCLAIMER = "SYNTHETIC — NOT OFFICIAL NHAI DATA"


def build_synthetic_pdf(target_path: Path) -> None:
    """Create a 2-page synthetic DPR PDF with labeled bridge/culvert entries."""
    doc = pymupdf.open()

    page1_lines = [
        DISCLAIMER,
        "DPR Technical Report — Structures Chapter (Synthetic Test Fixture)",
        "",
        "Structure ID: MJB-01",
        "Structure Type: Major Bridge",
        "Design Chainage: Km 12+450",
        "Total Length: 120.0 m",
        "Number of Spans: 4 spans",
        "Span Arrangement: 4 x 30.0 m",
        "Overall Width: 12.5 m",
        "",
        "Structure ID: MNB-02",
        "Structure Type: Minor Bridge",
        "Design Chainage: Km 18+200",
        "Total Length: 45.0 m",
        "Number of Spans: 3",
        "Span Arrangement: 3 x 15.0 m",
        "Overall Width: 12.0 m",
        "",
        "Structure ID: BOX-03",
        "Structure Type: Box Culvert",
        "Design Chainage: Km 24+100",
        "Total Length: 12.0 m",
        "Number of Spans: 2",
        "Span Arrangement: 2 x 6.0 m",
        "Overall Width: 12.0 m",
    ]

    page2_lines = [
        DISCLAIMER,
        "DPR Technical Report — Culverts & Secondary Structures (Page 2)",
        "",
        "Structure ID: PIPE-04",
        "Structure Type: Pipe Culvert",
        "Design Chainage: Km 29+800",
        "Total Length: 10.0 m",
        "Number of Spans: 1",
        "Span Arrangement: 1 x 1.2 m",
        "Overall Width: 12.0 m",
        "",
        "Structure ID: MNB-06",
        "Structure Type: Minor Bridge",
        "Design Chainage: Km 40+100",
        "Total Length: 30.0 m",
        "Number of Spans: 2",
        "Span Arrangement: 2 x 15.0 m",
        "Overall Width: 12.0 m",
        "",
        "Structure Type: Box Culvert",
        "Design Chainage: Km 45+000",
        "Total Length: 8.0 m",
        "Number of Spans: 2",
        "Span Arrangement: 2 x 4.0 m",
        "Overall Width: 12.0 m",
    ]

    for page_lines in (page1_lines, page2_lines):
        page = doc.new_page()
        y = 48
        for line in page_lines:
            page.insert_text((48, y), line, fontsize=10)
            y += 16

    target_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(target_path)
    doc.close()


def build_synthetic_xlsx(target_path: Path) -> None:
    """Create a synthetic multi-sheet Excel bridge & culvert schedule."""
    wb = openpyxl.Workbook()

    ws1 = wb.active
    ws1.title = "Structures Schedule"
    ws1.append([DISCLAIMER])
    ws1.append(
        [
            "Structure ID",
            "Structure Type",
            "Chainage",
            "Length",
            "No. of Spans",
            "Span Arrangement",
            "Width (m)",
        ]
    )
    # Row 3: Clean match after unit normalization (12.450 km == Km 12+450, 120000 mm == 120.0 m)
    ws1.append(["MJB-01", "Major Bridge", "12.450 km", "120000 mm", 4, "4 x 30 m", 12.5])
    # Row 4: Confirmed conflicts across type, chainage, length, span count, arrangement, width
    ws1.append(["MNB-02", "Box Culvert", "18+500", "60.0 m", 4, "4 x 15.0 m", 14.5])
    # Row 5: Missing unit in 'Length' column (header has no unit, cell is bare '12')
    ws1.append(["BOX-03", "Box Culvert", "24+100", 12, 2, "2 x 6.0 m", 12.0])
    # Row 6: Present in Excel, missing in PDF
    ws1.append(["VUP-05", "VUP", "33+600", "25.0 m", 1, "1 x 25.0 m", 12.0])
    # Rows 7 & 8: Duplicate Structure ID MNB-06 -> must trigger AMBIGUOUS_STRUCTURE_ID_MATCH
    ws1.append(["MNB-06", "Minor Bridge", "40+100", "30.0 m", 2, "2 x 15.0 m", 12.0])
    ws1.append(["MNB-06", "Minor Bridge", "40+250", "30.0 m", 2, "2 x 15.0 m", 12.0])
    # Row 9: Matches ID-less PDF record at Km 45+000 via chainage, with length conflict
    ws1.append(["CUL-07", "Box Culvert", "45+000", "10.0 m", 2, "2 x 4.0 m", 12.0])

    ws2 = wb.create_sheet(title="Metadata")
    ws2.append(["Notice", DISCLAIMER])
    ws2.append(["Purpose", "Deterministic cross-document validation test fixture"])

    target_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(target_path)


def build_expected_outcomes(target_path: Path) -> None:
    """Write machine-readable expected outcomes for automated verification."""
    outcomes = {
        "disclaimer": DISCLAIMER,
        "summary": {
            "pdf_records_count": 6,
            "excel_records_count": 7,
            "matched_count": 4,
            "ambiguous_count": 1,
            "missing_count": 2,
            "confirmed_conflicts_count": 7,
        },
        "expected_cases": [
            {
                "structure_id": "MJB-01",
                "outcome": "clean_match_after_unit_normalization",
                "expected_findings": 0,
            },
            {
                "structure_id": "MNB-02",
                "outcome": "confirmed_conflicts",
                "expected_rules": [
                    "CHECK_CHAINAGE_CONFLICT",
                    "CHECK_STRUCTURE_TYPE_CONFLICT",
                    "CHECK_LENGTH_CONFLICT",
                    "CHECK_WIDTH_CONFLICT",
                    "CHECK_SPAN_COUNT_CONFLICT",
                    "CHECK_SPAN_ARRANGEMENT_CONFLICT",
                ],
            },
            {
                "structure_id": "BOX-03",
                "outcome": "uncertain_missing_unit",
                "expected_rules": ["CHECK_LENGTH_UNCERTAIN_UNIT"],
            },
            {
                "structure_id": "PIPE-04",
                "outcome": "missing_in_excel_schedule",
                "expected_rules": ["CHECK_MISSING_IN_SCHEDULE"],
            },
            {
                "structure_id": "VUP-05",
                "outcome": "missing_in_pdf_report",
                "expected_rules": ["CHECK_MISSING_IN_REPORT"],
            },
            {
                "structure_id": "MNB-06",
                "outcome": "ambiguous_duplicate_id",
                "expected_rules": ["AMBIGUOUS_STRUCTURE_ID_MATCH"],
            },
            {
                "structure_id": "CUL-07",
                "outcome": "matched_via_chainage_with_length_conflict",
                "expected_rules": ["CHECK_LENGTH_CONFLICT"],
            },
        ],
    }
    target_path.write_text(json.dumps(outcomes, indent=2), encoding="utf-8")


if __name__ == "__main__":
    build_synthetic_pdf(OUTPUT_DIR / "synthetic_dpr_report.pdf")
    build_synthetic_xlsx(OUTPUT_DIR / "synthetic_bridge_schedule.xlsx")
    build_expected_outcomes(OUTPUT_DIR / "expected_outcomes.json")
    print(f"Generated synthetic test fixtures in {OUTPUT_DIR}")
