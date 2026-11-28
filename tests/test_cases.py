"""Case comparison (ui/cases.py) and the Library and Case manager pages in AppTest."""

import io
import zipfile
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from models.checks import run_all
from models.project import from_json
from reports.excel_report import build_report_workbook
from reports.word_report import build_report
from models.sizes import DATA_DIR
from ui.cases import (CHANGED, QUANTITY, case_table, column_names, compare_inputs, compare_results, comparison_rows,
                      difference_columns, overlay_charts)
from ui.report import make_report_item

ROOT = Path(__file__).resolve().parent.parent
TIMEOUT = 120
LOAD = "Circulating load"


@pytest.fixture(scope="module")
def demo_cases() -> list[dict]:
    """The three grinding cases of the demo project: 120, 163.2 and 200 t/h."""
    return from_json((DATA_DIR / "demo_project.benesim").read_text(encoding="utf-8"))["cases"]


def row(table, quantity: str):
    """The row of `quantity`."""
    return table[table[QUANTITY] == quantity].iloc[0]


def test_163_2_against_120_base(demo_cases: list[dict]) -> None:
    base, case = demo_cases[0], demo_cases[1]
    results = compare_results([base, case])
    units, percent = difference_columns(case["name"])
    load = row(results, LOAD)
    assert load["Unit"] == "%"
    assert load[units] == pytest.approx(44.7, abs=0.05)  # percentage points
    assert load[percent] == pytest.approx(23.1, abs=0.05)
    assert row(results, "Product")[units] == pytest.approx(43.2, rel=1e-3)  # fresh feed 163.2 - 120 t/h
    assert row(results, "Tear streams")[units] is None  # text: no difference


def test_three_cases_side_by_side(demo_cases: list[dict]) -> None:
    results = compare_results(demo_cases)
    names = column_names(demo_cases)
    assert list(results.columns[:3]) == [QUANTITY, "Unit", names[0]]
    assert [row(results, LOAD)[n] for n in names] == pytest.approx([193.7, 238.4, 278.7], rel=0.01)
    assert row(results, LOAD)[difference_columns(names[2])[0]] == pytest.approx(85.0, abs=0.1)


def test_changed_inputs_are_marked(demo_cases: list[dict]) -> None:
    inputs = compare_inputs(demo_cases[:2])
    changed = inputs[inputs[CHANGED]][QUANTITY].tolist()
    assert changed == ["Feed: Fresh feed rate"]
    assert not row(inputs, "Template")[CHANGED]


def test_case_table_shows_three_key_results(demo_cases: list[dict]) -> None:
    table = case_table(demo_cases, {"flowsheet": "Flowsheet studio"})
    assert list(table.columns) == ["Name", "Tool", "Time", "Result 1", "Result 2", "Result 3"]
    assert table["Tool"].tolist() == ["Flowsheet studio"] * 3
    assert table.loc[1, "Result 3"] == "Circulating load 238.5 %"


def test_overlay_charts_draw_the_cases_over_each_other(demo_cases: list[dict]) -> None:
    charts = overlay_charts(demo_cases)
    titles = [c["title"] for c in charts]
    assert "Size distributions of the fresh feed, recycle and product (cases compared)" in titles
    assert not any(c["kind"] == "drawing" for c in charts)
    sizes = charts[titles.index("Size distributions of the fresh feed, recycle and product (cases compared)")]
    assert len(sizes["series"]) == 9  # three series of three cases
    assert len({s["color"] for s in sizes["series"]}) == 3
    assert sizes["series"][0]["name"].startswith(demo_cases[0]["name"])


def test_no_overlay_without_charts_of_the_same_kind(demo_cases: list[dict]) -> None:
    bare = {**demo_cases[1], "charts": []}
    assert overlay_charts([demo_cases[0], bare]) == []


def test_repeated_names_get_numbers() -> None:
    assert column_names([{"name": "A"}, {"name": "A"}, {"name": "B"}]) == ["A", "A (2)", "B"]


def test_comparison_rows_for_the_report(demo_cases: list[dict]) -> None:
    rows = comparison_rows(compare_results(demo_cases[:2]), demo_cases[:2])
    load = [r for r in rows if r[0] == f"{LOAD}: {demo_cases[1]['name']} vs base"]
    assert load and load[0][1] == pytest.approx(44.7, abs=0.05) and load[0][2] == "%"


def test_comparison_goes_into_the_word_report_and_workbook(demo_cases: list[dict], tmp_path: Path) -> None:
    chosen = demo_cases[:2]
    results = compare_results(chosen)
    item = make_report_item("cases", "Case comparison: Flowsheet studio", "King (2012)", [("Base case", "A", "")],
                            comparison_rows(results, chosen), tables={"Inputs compared": compare_inputs(chosen),
                                                                      "Results compared": results},
                            charts=overlay_charts(chosen))
    checks = run_all([])
    with zipfile.ZipFile(io.BytesIO(build_report([item], {}, checks, tmp_path))) as z:
        assert "Case comparison" in z.read("word/document.xml").decode("utf-8")
    assert build_report_workbook([item], checks)[:2] == b"PK"


# ---- pages ---------------------------------------------------------------------------------------


def page(name: str, demo: bool) -> AppTest:
    """app_pages/<name>.py in AppTest, with Load demo project pressed when `demo`."""
    app = AppTest.from_file(str(ROOT / "app_pages" / f"{name}.py"), default_timeout=TIMEOUT).run()
    assert not app.exception
    if demo:
        app.button(key=f"{name}_demo").click().run()
        assert not app.exception
    return app


def test_library_runs_empty() -> None:
    app = page("library", demo=False)
    assert [t.label.split(" ", 1)[1] for t in app.tabs[:2]] == ["Feeds", "Minerals"]
    assert [m.value for m in app.metric][:3] == ["3", "3", "0"]  # feeds, book feeds, stored feeds
    assert app.dataframe[0].value["Name"].tolist() == ["King Table 2.1", "King Table 10.1", "King Fig. 10.8"]
    assert len(app.dataframe[1].value) == 7  # the minerals of the prompts


def test_library_with_the_demo_project() -> None:
    app = page("library", demo=True)
    assert [m.value for m in app.metric][:3] == ["5", "3", "2"]
    assert "Demo: King Fig. 10.8" in app.dataframe[0].value["Name"].tolist()
    app.selectbox(key="library_stored").select("Demo: King Table 2.1").run()
    app.text_input(key="library_new_name").input("Sieve test").run()
    app.button(key="library_rename").click().run()
    assert not app.exception
    assert "Sieve test" in app.session_state["feeds"]
    app.button(key="library_delete").click().run()
    assert "Sieve test" not in app.session_state["feeds"]


def test_library_adds_a_mineral() -> None:
    app = page("library", demo=False)
    app.text_input(key="library_m_name").input("pyrite").run()
    app.button(key="library_m_add").click().run()
    assert not app.exception
    added = app.session_state["library_minerals"]
    assert added[-1]["name"] == "pyrite" and added[-1]["source"] == "user"
    assert len(app.dataframe[1].value) == 8


def test_case_manager_runs_empty() -> None:
    app = page("cases", demo=False)
    assert any("No saved cases yet" in m.value for m in app.markdown)


def test_case_manager_with_the_demo_project() -> None:
    app = page("cases", demo=True)
    assert [m.value for m in app.metric] == ["3", "1", "2", "1"]  # saved, tools, compared, inputs changed
    assert app.button(key="cases_add_report").label == "Add comparison to report"
    app.button(key="cases_add_report").click().run()
    assert not app.exception
    item = app.session_state["report_items"][-1]
    assert item["title"] == "Case comparison: Flowsheet studio"
    assert set(item["tables"]) == {"Inputs compared", "Results compared"}


def test_case_manager_rename_and_delete() -> None:
    app = page("cases", demo=True)
    uid = app.session_state["cases"][2]["uid"]
    app.selectbox(key="cases_edit").select(uid).run()
    app.text_input(key="cases_new_name").input("High feed").run()
    app.button(key="cases_rename").click().run()
    assert app.session_state["cases"][2]["name"] == "High feed"
    app.button(key="cases_delete").click().run()
    assert not app.exception
    assert len(app.session_state["cases"]) == 2
