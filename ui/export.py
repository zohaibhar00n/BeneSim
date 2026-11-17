"""Excel export: one workbook per page in the BeneSim house style."""

import io
import math
import re
from collections.abc import Mapping
from datetime import date

import pandas as pd
import streamlit as st
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from ui.about import APP_NAME
from ui.theme import COLORS

TITLE_ROW = 1
HEADER_ROW = 3
XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _sheet_name(name: str, used: set[str]) -> str:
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


def _write_sheet(ws: Worksheet, df: pd.DataFrame, heading: str) -> None:
    """Write one table with a title row, a bold grey header, a frozen header and number formats."""
    ws.cell(TITLE_ROW, 1, heading).font = Font(bold=True, size=13)
    fill = PatternFill("solid", fgColor=COLORS["surface"].lstrip("#"))
    for j, column in enumerate(df.columns, start=1):
        cell = ws.cell(HEADER_ROW, j, str(column))
        cell.font, cell.fill = Font(bold=True), fill
        series = df[column]
        numeric = pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series)
        fmt_code = number_format(series) if numeric else None
        for i, value in enumerate(series.tolist(), start=HEADER_ROW + 1):
            if isinstance(value, float) and math.isnan(value):
                value = None
            cell = ws.cell(i, j, value)
            if fmt_code:
                cell.number_format = fmt_code
        width = max([len(str(column))] + [len(str(v)) for v in series.tolist()])
        ws.column_dimensions[get_column_letter(j)].width = min(max(width + 2, 10), 50)
    ws.freeze_panes = ws.cell(HEADER_ROW + 1, 1)


def build_workbook(sheets: Mapping[str, pd.DataFrame], title: str) -> bytes:
    """Return the .xlsx bytes; sheets are written in order (the first should be the inputs)."""
    if not sheets:
        raise ValueError("Excel export needs at least one table.")
    wb = Workbook()
    wb.remove(wb.active)
    heading = f"{APP_NAME} - {title} - {date.today().isoformat()}"
    used: set[str] = set()
    for name, df in sheets.items():
        _write_sheet(wb.create_sheet(_sheet_name(name, used)), df, heading)
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def excel_download(sheets: Mapping[str, pd.DataFrame], file_name: str, title: str,
                   key: str | None = None) -> None:
    """Offer the workbook with st.download_button; it is built only when clicked."""
    st.download_button(
        "Download Excel",
        data=lambda: build_workbook(sheets, title),
        file_name=file_name if file_name.endswith(".xlsx") else f"{file_name}.xlsx",
        mime=XLSX_MIME,
        icon=":material/download:",
        on_click="ignore",
        key=key,
    )
