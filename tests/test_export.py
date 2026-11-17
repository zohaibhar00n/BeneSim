"""Tests for ui/export.py: the Excel house style."""

import io

import pandas as pd
import pytest
from openpyxl import load_workbook

from ui.export import HEADER_ROW, TITLE_ROW, build_workbook, number_format


def test_workbook_layout() -> None:
    inputs = pd.DataFrame({"Quantity": ["Feed rate"], "Value": [552.27], "Unit": ["t/h"]})
    sizes = pd.DataFrame({"Mesh (um)": [1074.2, 500.0], "Classes": [1, 2]})
    wb = load_workbook(io.BytesIO(build_workbook({"Inputs": inputs, "Sizes": sizes}, "Demo")))
    assert wb.sheetnames == ["Inputs", "Sizes"]
    ws = wb["Sizes"]
    assert ws.cell(TITLE_ROW, 1).value.startswith("BeneSim - Demo - ")
    header = ws.cell(HEADER_ROW, 1)
    assert header.value == "Mesh (um)" and header.font.bold
    assert header.fill.fgColor.rgb.endswith("F1F5F9")
    assert ws.freeze_panes == f"A{HEADER_ROW + 1}"
    assert ws.cell(HEADER_ROW + 1, 1).value == 1074.2
    assert ws.cell(HEADER_ROW + 1, 1).number_format == "#,##0"
    assert ws.cell(HEADER_ROW + 1, 2).number_format == "#,##0"
    assert ws.column_dimensions["A"].width >= len("Mesh (um)")


def test_number_format_keeps_four_significant_figures() -> None:
    assert number_format(pd.Series([552.27, 10.0])) == "#,##0.0"
    assert number_format(pd.Series([0.0012346])) == "#,##0.000000"


def test_empty_export_is_refused() -> None:
    with pytest.raises(ValueError):
        build_workbook({}, "Demo")
