# Sample Data Directory

Place local test DPR PDF files and Excel workbooks (BOQs, schedules, quantity tables) in this folder for development and manual testing.

## Synthetic Validation Test Fixtures (`sample_data/synthetic/`)

**SYNTHETIC — NOT OFFICIAL NHAI DATA.**

- `synthetic/synthetic_dpr_report.pdf`: 2-page synthetic PDF report containing bridge and culvert entries for testing extraction, unit normalization, missing records, and conflicts.
- `synthetic/synthetic_bridge_schedule.xlsx`: Synthetic Excel workbook containing matching records, deliberate conflicts, missing-unit values, duplicate IDs, and missing entries.
- `synthetic/expected_outcomes.json`: Expected match counts, rules, and classifications verified by `backend/tests/test_validation_engine.py`.
- `generate_synthetic_samples.py`: Reproducible generator script for the synthetic fixtures above.
