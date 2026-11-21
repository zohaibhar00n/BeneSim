"""Excel workbooks in the BeneSim house style: the page downloads (ui/export.py) and the
report workbook with one sheet per report item plus a Checks sheet."""

import io
import math
import re
from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from ui.about import APP_NAME
from ui.theme import COLORS

TITLE_ROW = 1
HEADER_ROW = 3
MIN_WIDTH, MAX_WIDTH = 10, 50
CHECKS_SHEET = "Checks"
CHECK_COLUMNS: dict[str, str] = {
    "id": "Check", "source": "Source", "quantity": "Quantity", "unit": "Unit",
    "book_value": "Book", "expected": "Expected", "value": "BeneSim",
    "diff_expected": "Difference", "status": "Status", "note": "Note",
}


def sheet_name(name: str, used: set[str]) -> str:
    """Make a valid, unique Excel sheet name (max 31 characters, no []:*?/\\)."""
    base = re.sub(r"[\[\]:*?/\\]", "-", name).strip() or "Sheet"
    candidate, n = base[:31], 2
    while candidate in used:
        candidate = f"{base[:27]} ({n})"
        n += 1
    used.add(candidate)
    return candidate


def number_format(values: pd.Series) -> str:
    """Excel number format showing 4 significant figures of the column's largest value."""
    if pd.api.types.is_integer_dtype(values):
        return "#,##0"
    largest = values.abs().max()
    if not largest or not math.isfinite(largest):
        return "General"
    decimals = max(0, 3 - math.floor(math.log10(largest)))
    return "#,##0" + ("." + "0" * decimals if decimals else "")


def _widen(ws: Worksheet, column: int, texts: Sequence[Any]) -> None:
    """Make a column wide enough for its longest text (10 to 50 characters), never narrower."""
    letter = get_column_letter(column)
    width = min(max(max(len(str(t)) for t in texts) + 2, MIN_WIDTH), MAX_WIDTH)
    ws.column_dimensions[letter].width = max(ws.column_dimensions[letter].width or 0, width)


def write_table(ws: Worksheet, df: pd.DataFrame, header_row: int) -> int:
    """Write a table with a bold grey header at `header_row` and number formats; return the
    first row below it."""
    fill = PatternFill("solid", fgColor=COLORS["surface"].lstrip("#"))
    for j, column in enumerate(df.columns, start=1):
        cell = ws.cell(header_row, j, str(column))
        cell.font, cell.fill = Font(bold=True), fill
        series = df[column]
        numeric = pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series)
        fmt_code = number_format(series) if numeric else None
        for i, value in enumerate(series.tolist(), start=header_row + 1):
            if isinstance(value, float) and math.isnan(value):
                value = None
            cell = ws.cell(i, j, value)
            if fmt_code:
                cell.number_format = fmt_code
        _widen(ws, j, [column, *series.tolist()])
    return header_row + 1 + len(df)


def write_sheet(ws: Worksheet, df: pd.DataFrame, heading: str) -> None:
    """Write one table under a title row, with a frozen header."""
    ws.cell(TITLE_ROW, 1, heading).font = Font(bold=True, size=13)
    write_table(ws, df, HEADER_ROW)
    ws.freeze_panes = ws.cell(HEADER_ROW + 1, 1)


def workbook_heading(title: str) -> str:
    """The title row of every sheet: app name, title and today's date."""
    return f"{APP_NAME} - {title} - {date.today().isoformat()}"


def _save(wb: Workbook) -> bytes:
    """The workbook as .xlsx bytes."""
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def rows_table(rows: Sequence[Mapping[str, Any]]) -> pd.DataFrame:
    """Stored inputs or results ({"name", "value", "unit"}) as a Quantity / Value / Unit table."""
    return pd.DataFrame({"Quantity": [r["name"] for r in rows], "Value": [r["value"] for r in rows],
                         "Unit": [r["unit"] for r in rows]})


def stored_table(table: Mapping[str, Any]) -> pd.DataFrame:
    """A table stored in a report item ({"columns", "rows"}) as a DataFrame."""
    return pd.DataFrame(table["rows"], columns=table["columns"])


def item_tables(item: Mapping[str, Any]) -> dict[str, pd.DataFrame]:
    """The inputs, results and stored tables of a report item, in that order."""
    tables = {"Inputs": rows_table(item.get("inputs", [])), "Results": rows_table(item.get("results", []))}
    for name, table in item.get("tables", {}).items():
        tables[name] = stored_table(table)
    return tables


def write_item_sheet(ws: Worksheet, item: Mapping[str, Any]) -> None:
    """One report item on one sheet: a title row, then each table under its bold name."""
    ws.cell(TITLE_ROW, 1, workbook_heading(item["title"])).font = Font(bold=True, size=13)
    row = HEADER_ROW
    for name, df in item_tables(item).items():
        ws.cell(row, 1, name).font = Font(bold=True, size=12)
        row = write_table(ws, df, row + 1) + 1


def check_frame(check_table: pd.DataFrame) -> pd.DataFrame:
    """The registered checks (models.checks.run_all) with readable column names."""
    columns = [c for c in CHECK_COLUMNS if c in check_table.columns]
    return check_table[columns].rename(columns=CHECK_COLUMNS)


def build_report_workbook(items: Sequence[Mapping[str, Any]], check_table: pd.DataFrame) -> bytes:
    """Return the report workbook: a sheet per report item (inputs, results, tables) and a
    Checks sheet with every registered book check."""
    wb = Workbook()
    wb.remove(wb.active)
    used: set[str] = {CHECKS_SHEET}
    for item in items:
        write_item_sheet(wb.create_sheet(sheet_name(item["title"], used)), item)
    write_sheet(wb.create_sheet(CHECKS_SHEET), check_frame(check_table), workbook_heading("Book checks"))
    return _save(wb)


def build_page_workbook(sheets: Mapping[str, pd.DataFrame], title: str) -> bytes:
    """Return a page's .xlsx bytes; sheets are written in order (the first should be the inputs)."""
    if not sheets:
        raise ValueError("Excel export needs at least one table.")
    wb = Workbook()
    wb.remove(wb.active)
    used: set[str] = set()
    for name, df in sheets.items():
        write_sheet(wb.create_sheet(sheet_name(name, used)), df, workbook_heading(title))
    return _save(wb)
