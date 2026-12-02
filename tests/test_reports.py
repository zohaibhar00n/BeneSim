"""The Word report (UET CEP format), its figures, the Excel workbook and the Report page."""

import io
import json
import subprocess
import sys
import zipfile
from datetime import date
from pathlib import Path

import docx
import pandas as pd
import pytest
from openpyxl import load_workbook
from PIL import Image
from streamlit.testing.v1 import AppTest

from models.checks import registered, run_all
from models.templates import grinding_circuit
from reports import uet_builder
from reports.excel_report import build_report_workbook
from reports.figures import chart_png
from reports.word_report import (DEFAULT_META, LITERAL_STAR, build_report, build_report_and_warnings,
                                 default_abstract, item_blocks, outline, report_date, safe)
from ui.charts import bar_chart, donut_chart, line_chart, scatter_chart, size_curve_chart
from ui.diagrams import cyclone_geometry, flowsheet_geometry, mill_section_geometry
from ui.report import king_number, make_report_item
from ui.state import to_plain

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "app_pages" / "report.py"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


@pytest.fixture(scope="module")
def checks() -> pd.DataFrame:
    """Every registered book check, run once for this file."""
    return run_all()


def dummy_item(title: str, check_id: str) -> dict:
    """A report item with inputs, results, a table, one chart, one equation and one check."""
    _, chart = line_chart([10.0, 100.0, 1000.0], {"Feed": [5.0, 40.0, 95.0], "Product": [20.0, 80.0, 100.0]},
                          "Particle size (um)", "Cumulative passing (%)", log_x=True, title=f"{title} sizes")
    return make_report_item(
        "demo", title, "King Ch. 2", [("Feed rate", 552.27, "t/h"), ("Density", 2.65, "t/m3")],
        {"D80": (1074.2, "um")}, tables={"Sizes": pd.DataFrame({"Size (um)": [10.0], "Passing (%)": [5.0]})},
        charts=[chart], equations=[{"label": "Rosin-Rammler (King Eq. 2.2)",
                                    "latex": r"P(D) = 1 - \exp\left[-(D/D_{63.2})^{\lambda}\right]"}],
        check_ids=[check_id], purpose="A dummy tool for the tests")


@pytest.fixture
def items() -> list[dict]:
    """Two dummy report items, one figure each."""
    return [dummy_item("First tool", "T-2.1"), dummy_item("Second tool", "EX-4.1")]


def document_xml(data: bytes) -> str:
    """The word/document.xml text of a .docx."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return z.read("word/document.xml").decode("utf-8")


def no_pandoc(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make the builder believe that pandoc and LibreOffice are not installed."""
    monkeypatch.setattr(uet_builder.shutil, "which", lambda name: None)


def test_build_report_in_the_uet_format(items: list[dict], checks: pd.DataFrame, tmp_path: Path) -> None:
    data = build_report(items, {}, checks, tmp_path)
    document = docx.Document(io.BytesIO(data))  # python-docx opens it
    xml = document_xml(data)
    for text in ("University of Engineering", "COMPLEX ENGINEERING PROBLEM", "Zohaib", "2023-MIN-06"):
        assert text in xml, text
    assert xml.count("SEQ Figure") == 2
    table = next(t for t in document.tables if t.rows[0].cells[0].text == "ID")
    assert len(table.rows) == len(registered()) + 1
    assert [c.text for c in table.rows[0].cells] == ["ID", "Quantity", "Book value", "BeneSim value", "Status"]


def test_report_defaults_and_chapters(items: list[dict], checks: pd.DataFrame, tmp_path: Path) -> None:
    xml = document_xml(build_report(items, {"date": date(2026, 11, 21)}, checks, tmp_path))
    for text in ("Mineral Processing", "[Course code]", "BeneSim: Mineral Processing Simulation Suite",
                 DEFAULT_META["supervisor"], "21-November-2026", "[Write your acknowledgement here.]",
                 "Introduction", "Input data for First tool", "King Eq. 2.2: Rosin-Rammler",
                 "Comparison with the Book", "Book Checks", "References", "King, R.P. (2012)"):
        assert text in xml, text


def test_cover_from_meta(items: list[dict], checks: pd.DataFrame, tmp_path: Path) -> None:
    meta = {"course_name": "Mineral Dressing", "course_code": "MinE-350", "title": "My plant",
            "supervisor": "Dr. Teacher", "students": [["Ali", "2023-MIN-01"], ["Sara", "2023-MIN-02"]],
            "date": "01-December-2026", "acknowledgement": "Thanks.\n\nMore thanks.",
            "abstract": "Short abstract.", "introduction": "Own introduction."}
    xml = document_xml(build_report(items, meta, checks, tmp_path))
    for text in ("Mineral Dressing", "MinE-350", "My plant", "Dr. Teacher", "Ali | 2023-MIN-01",
                 "Sara | 2023-MIN-02", "01-December-2026", "More thanks.", "Short abstract.", "Own introduction."):
        assert text in xml, text
    assert "[Course code]" not in xml


def test_without_logos_and_pandoc_warns(items: list[dict], checks: pd.DataFrame, tmp_path: Path,
                                        monkeypatch: pytest.MonkeyPatch) -> None:
    no_pandoc(monkeypatch)
    built = build_report_and_warnings(items, {}, checks, tmp_path)
    docx.Document(io.BytesIO(built.docx))
    assert len(built.warnings) == 2
    assert any("no logos" in w for w in built.warnings)
    assert any("Pandoc is not installed" in w and "plain text" in w for w in built.warnings)
    assert "D_{63.2}" in document_xml(built.docx)  # the equation as plain (linear) text


def test_logos_on_the_cover(items: list[dict], checks: pd.DataFrame, tmp_path: Path,
                            monkeypatch: pytest.MonkeyPatch) -> None:
    no_pandoc(monkeypatch)
    for side in ("left", "right"):
        Image.new("RGB", (40, 40), "white").save(tmp_path / f"{side}.png")
    meta = {"logo_left": str(tmp_path / "left.png"), "logo_right": str(tmp_path / "right.png")}
    built = build_report_and_warnings(items, meta, checks, tmp_path)
    assert not any("no logos" in w for w in built.warnings)
    assert document_xml(built.docx).count('name="Logo ') == 2
    earlier = tmp_path / "earlier.docx"
    earlier.write_bytes(built.docx)
    again = build_report_and_warnings(items, {"logos_from_docx": str(earlier)}, checks, tmp_path)
    assert not any("no logos" in w for w in again.warnings)


@pytest.mark.parametrize("kind", ["line", "size", "bar", "donut", "cyclone", "mill", "flowsheet", "scatter"])
def test_every_chart_type_draws_to_png(kind: str) -> None:
    data = chart_data(kind)
    png = chart_png(data)
    assert png.startswith(PNG_SIGNATURE)
    with Image.open(io.BytesIO(png)) as image:
        assert image.size[0] == 1200  # 6 in at 200 dpi


def chart_data(kind: str) -> dict:
    """Stored data of one chart of each kind that pages store."""
    if kind == "line":
        series = {"A": [1.0, float("nan")], "B": {"y": [2.0, 3.0], "markers": True}}
        return to_plain(line_chart([1.0, 2.0], series, "x (m)", "y (m)", log_y=True)[1])  # NaN stored as None
    if kind == "size":
        return size_curve_chart({"Feed": {"x": [100.0, 10.0], "y": [90.0, 10.0], "role": "recycle"}})[1]
    if kind == "bar":
        return bar_chart(["a", "b"], {"S1": [1.0, 2.0], "S2": [2.0, 1.0]}, "Bars", "Name", "Value (t/h)")[1]
    if kind == "donut":
        return donut_chart(["Pass", "Fail"], [3, 1], ["pass", "fail"], "Checks")[1]
    if kind == "cyclone":
        return cyclone_geometry(0.5, 0.2, 0.15, 0.1, 1.2)
    if kind == "mill":
        return mill_section_geometry(3.5, 0.35)
    if kind == "scatter":  # P26: the design study
        groups = {"Meets": {"x": [300.0], "y": [390.0], "c": [52.0], "hover": ["a"]},
                  "Fails": {"x": [240.0, 430.0], "y": [400.0, 357.0], "c": [66.7, 64.5], "hover": ["b", "c"],
                            "symbol": "x"}}
        return scatter_chart(groups, "Circulating load (%)", "Product P80 (um)", "Underflow (% by volume)", "Points")[1]
    plant, positions = grinding_circuit()
    return flowsheet_geometry(plant, plant.solve(), positions)


def test_unknown_chart_kind_raises() -> None:
    with pytest.raises(ValueError, match="Chart kind"):
        chart_png({"kind": "radar"})


def test_excel_workbook_has_a_sheet_per_item_and_checks(items: list[dict], checks: pd.DataFrame) -> None:
    wb = load_workbook(io.BytesIO(build_report_workbook(items, checks)))
    assert wb.sheetnames == ["First tool", "Second tool", "Checks"]
    first = [c.value for c in wb["First tool"]["A"] if c.value is not None]
    assert {"Inputs", "Results", "Sizes", "Feed rate", "D80"} <= set(first)
    assert wb["Checks"].max_row == 3 + len(registered())


def test_safe_escapes_only_markup() -> None:
    assert safe("VT* = 8.69 mm/s") == "VT* = 8.69 mm/s"
    assert safe("a *b* c") == f"a {LITERAL_STAR}b{LITERAL_STAR} c"
    assert safe("x_{50} and 2 ** 3") == "x_{50} and 2 ** 3"


def test_date_outline_abstract_and_king_number(items: list[dict], checks: pd.DataFrame) -> None:
    assert report_date(date(2026, 3, 5)) == "05-March-2026"
    assert outline(items)[5:8] == ["1) Introduction", "2) First tool", "2.1 Purpose"]
    assert outline(items)[-2:] == ["4) Book Checks", "References"]
    abstract = default_abstract(items, checks)
    assert "2 BeneSim tools: First tool and Second tool" in abstract
    assert f"({len(checks)} checks: " in abstract and "match King's printed result" in abstract  # P25 wording
    assert king_number("Cut size (King Eq. 4.43)") == "King Eq. 4.43"
    assert items[0]["equations"][0]["king"] == "King Eq. 2.2"


def test_validity_paragraph_of_a_flowsheet(checks: pd.DataFrame, tmp_path: Path) -> None:
    """P26: an item with validity sentences gets a Validity section before the book comparison."""
    item = {**dummy_item("Flowsheet", "RG-7.1"), "validity": ["Cyclone underflow: too dense.", "Basis: physics."]}
    blocks = item_blocks(item, checks, tmp_path, 1, [])
    headings = [b["h2"] for b in blocks if "h2" in b]
    assert headings[-2:] == ["Validity", "Comparison with the Book"]
    assert {"bullets": item["validity"]} in blocks
    assert outline([item])[-4:-2] == ["2.5 Validity", "2.6 Comparison with the Book"]
    plain = make_report_item("demo", "Tool", "King", [], [])
    assert "validity" not in plain and "Validity" not in outline([plain])


def test_reports_do_not_import_streamlit() -> None:
    code = ("import sys, reports.figures, reports.word_report, reports.excel_report, reports.uet_builder; "
            "print('streamlit' in sys.modules)")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"


def kit_assets() -> Path:
    """kit_assets/ of the project, or development/kit_assets/ in an unzipped hand-in copy (P26)."""
    for folder in (ROOT / "kit_assets", ROOT / "development" / "kit_assets"):
        if folder.is_dir():
            return folder
    pytest.skip("kit_assets/ is not part of this copy (hand-in zip built with --no-development)")


def test_builder_is_the_kit_copy() -> None:
    kit = (kit_assets() / "uet_builder.py").read_text(encoding="utf-8")
    copy = (ROOT / "reports" / "uet_builder.py").read_text(encoding="utf-8")
    first, rest = copy.split("\n", 1)
    assert first.startswith("# ") and "kit_assets/uet_builder.py" in first
    assert rest == kit


def test_report_page_runs_empty() -> None:
    at = AppTest.from_file(str(PAGE), default_timeout=60).run()
    assert not at.exception
    assert at.title[0].value == "Report"
    assert at.button(key="report_build_word").disabled
    assert any("No results in the report yet" in m.value for m in at.markdown)


def test_report_page_with_two_items(items: list[dict], monkeypatch: pytest.MonkeyPatch) -> None:
    at = AppTest.from_file(str(PAGE), default_timeout=120)
    at.session_state["report_items"] = json.loads(json.dumps(items))
    at.run()
    assert not at.exception
    assert [m.value for m in at.metric][:3] == ["2", "2", "2"]
    first_down = next(b for b in at.button if b.key.startswith("report_down_"))
    first_down.click().run()
    assert [i["title"] for i in at.session_state["report_items"]] == ["Second tool", "First tool"]
    at.button(key="report_build_excel").click().run()
    at.button(key="report_build_word").click().run()
    assert not at.exception
    # The page warns "no logos" only while assets/uet_logo.png and assets/dept_logo.png are missing.
    logos_present = all((PAGE.parent.parent / "assets" / name).exists() for name in ("uet_logo.png", "dept_logo.png"))
    assert any("no logos" in w.value for w in at.warning) != logos_present
    assert "report_built_docx" in at.session_state and "report_built_xlsx" in at.session_state
    assert any("update the fields" in i.value for i in at.info)
