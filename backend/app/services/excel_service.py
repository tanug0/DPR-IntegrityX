"""Excel inspection and structured sheet/row extraction via Pandas and openpyxl."""

from datetime import date, datetime
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.utils import get_column_letter
import pandas as pd


def _serialize_cell_value(value: Any) -> Any:
    """Convert Pandas/openpyxl cell values into JSON-safe primitives."""
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except TypeError:
        pass

    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value
    return str(value)


def inspect_workbook(file_path: Path) -> dict:
    """Return sheet names and basic row/column dimensions for an Excel file."""
    workbook = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
    try:
        sheet_names = list(workbook.sheetnames)
    finally:
        workbook.close()

    sheets = []
    excel_file = pd.ExcelFile(file_path, engine="openpyxl")
    try:
        for name in sheet_names:
            df = pd.read_excel(excel_file, sheet_name=name)
            sheets.append(
                {
                    "name": name,
                    "rows": int(df.shape[0]),
                    "columns": int(df.shape[1]),
                }
            )
    finally:
        excel_file.close()

    return {
        "filename": file_path.name,
        "sheet_count": len(sheet_names),
        "sheets": sheets,
    }


def extract_excel_workbook(
    file_path: Path,
    file_type: str,
    max_preview_rows: int = 500,
) -> dict:
    """Extract sheet names, headers, rows, and cell references from XLSX or XLS."""
    engine = "openpyxl" if file_type == "xlsx" else "xlrd"

    try:
        excel_file = pd.ExcelFile(file_path, engine=engine)
    except Exception as exc:
        return {
            "status": "failed",
            "sheet_count": None,
            "sheets": [],
            "warning_message": None,
            "error_message": f"Unable to open Excel workbook ({file_type}): {exc}",
        }

    try:
        sheet_names = list(excel_file.sheet_names)
        if not sheet_names:
            return {
                "status": "failed",
                "sheet_count": 0,
                "sheets": [],
                "warning_message": None,
                "error_message": "Excel workbook contains no sheets.",
            }

        sheets = []
        non_empty_sheets = 0
        truncated_sheets = []

        for sheet_index, sheet_name in enumerate(sheet_names, start=1):
            df = pd.read_excel(
                excel_file,
                sheet_name=sheet_name,
                header=None,
                dtype=object,
            )
            total_rows = int(df.shape[0])
            total_columns = int(df.shape[1])

            if total_rows > 0 and total_columns > 0:
                non_empty_sheets += 1

            raw_rows = [
                [_serialize_cell_value(cell) for cell in row]
                for row in df.itertuples(index=False, name=None)
            ]

            header_row_number = None
            headers: list[str] = []
            for row_idx, row_vals in enumerate(raw_rows, start=1):
                if any(v is not None and str(v).strip() != "" for v in row_vals):
                    header_row_number = row_idx
                    headers = [
                        str(val).strip()
                        if val is not None and str(val).strip() != ""
                        else f"Column {get_column_letter(col_idx)}"
                        for col_idx, val in enumerate(row_vals, start=1)
                    ]
                    break

            if not headers and total_columns > 0:
                headers = [
                    f"Column {get_column_letter(col_idx)}"
                    for col_idx in range(1, total_columns + 1)
                ]

            truncated = total_rows > max_preview_rows
            if truncated:
                truncated_sheets.append(sheet_name)

            structured_rows = []
            for row_number, row_vals in enumerate(raw_rows[:max_preview_rows], start=1):
                cells = []
                for col_idx, cell_val in enumerate(row_vals, start=1):
                    col_letter = get_column_letter(col_idx)
                    cells.append(
                        {
                            "col_index": col_idx,
                            "col_letter": col_letter,
                            "cell_ref": f"{col_letter}{row_number}",
                            "header": (
                                headers[col_idx - 1]
                                if col_idx - 1 < len(headers)
                                else f"Column {col_letter}"
                            ),
                            "value": cell_val,
                        }
                    )
                structured_rows.append(
                    {
                        "row_number": row_number,
                        "cells": cells,
                    }
                )

            sheets.append(
                {
                    "sheet_index": sheet_index,
                    "sheet_name": str(sheet_name),
                    "total_rows": total_rows,
                    "total_columns": total_columns,
                    "header_row_number": header_row_number,
                    "headers": headers,
                    "rows": structured_rows,
                    "truncated": truncated,
                }
            )

        warnings = []
        if non_empty_sheets == 0:
            warnings.append("Workbook parsed successfully, but all sheets are empty.")
        if truncated_sheets:
            warnings.append(
                f"Preview row limit ({max_preview_rows} rows) reached on sheet(s): "
                + ", ".join(truncated_sheets)
                + "."
            )

        return {
            "status": "extracted",
            "sheet_count": len(sheets),
            "sheets": sheets,
            "warning_message": " ".join(warnings) if warnings else None,
            "error_message": None,
        }
    except Exception as exc:
        return {
            "status": "failed",
            "sheet_count": None,
            "sheets": [],
            "warning_message": None,
            "error_message": f"Excel extraction error: {exc}",
        }
    finally:
        excel_file.close()
