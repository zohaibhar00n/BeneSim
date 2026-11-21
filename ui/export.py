"""Excel export: one workbook per page in the BeneSim house style (reports/excel_report.py)."""

from collections.abc import Mapping

import pandas as pd
import streamlit as st

from reports.excel_report import HEADER_ROW, TITLE_ROW, build_page_workbook, number_format

__all__ = ["HEADER_ROW", "TITLE_ROW", "XLSX_MIME", "build_workbook", "excel_download", "number_format"]

XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def build_workbook(sheets: Mapping[str, pd.DataFrame], title: str) -> bytes:
    """Return the .xlsx bytes; sheets are written in order (the first should be the inputs)."""
    return build_page_workbook(sheets, title)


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
