"""The Design study page (Prompt 26 Stage 4) in AppTest: the default grid in both head modes, my
design limits judged again without new solving, the scatter chart, the export and a bad list."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

PAGE = Path(__file__).resolve().parent.parent / "app_pages" / "design_study.py"


@pytest.fixture(scope="module")
def at() -> AppTest:
    """The page with Load book example and Run pressed (fixed head, 80 points)."""
    app = AppTest.from_file(str(PAGE), default_timeout=300).run()
    assert not app.exception
    assert app.title[0].value == "Design study"
    assert not app.metric  # waits for Run
    app.button(key="design_study_example").click().run()
    app.button(key="design_study_run").click().run()
    assert not app.exception and not app.error
    return app


def cards(app: AppTest) -> dict[str, str]:
    """Card label -> shown value."""
    return {m.label: m.value for m in app.metric}


def test_default_grid_fixed_head(at: AppTest) -> None:
    shown = cards(at)
    assert shown["Design points"] == "80" and "3" in shown["Meet my limits"] and shown["No result"] == "0"
    assert shown["Finest product that meets"] == "391.6 µm"
    chart = at.get("plotly_chart")
    assert len(chart) == 1
    assert any("How to use this in your CEP" in e.label for e in at.expander)
    item = (at.button(key="design_study_add_report").click().run(), at.session_state["report_items"][-1])[1]
    assert item["charts"][0]["kind"] == "scatter" and {s["name"] for s in item["charts"][0]["series"]} == {
        "Meets my limits", "Fails"}
    grid = item["tables"]["Design grid"]
    assert len(grid["rows"]) == 80 and "Meets my limits" in grid["columns"]
    assert at.get("download_button")  # CSV, Excel


def test_my_limits_judge_again_and_head_from_flow(at: AppTest) -> None:
    at.number_input(key="design_study_p80_max").set_value(500.0).run()
    assert "19" in cards(at)["Meet my limits"]  # 19 of the 80 reference points have P80 at most 500 um
    at.number_input(key="design_study_p80_max").set_value(400.0).run()
    at.segmented_control(key="design_study_head_mode").set_value("flow").run()
    assert at.number_input(key="design_study_kP").value == 1.0 and not at.metric  # waits for Run
    at.button(key="design_study_run").click().run()
    shown = cards(at)
    assert "3" in shown["Meet my limits"] and shown["Finest product that meets"] == "376.0 µm"
    assert not at.exception


def test_bad_list_gives_a_plain_error(at: AppTest) -> None:
    at.text_input(key="design_study_du_values").input("76, x").run()
    assert not at.exception
    assert at.error[0].value == "Spigot diameters Du (mm): 'x' is not a number; type numbers separated by commas."
    at.text_input(key="design_study_du_values").input("76, 85, 90, 95, 100").run()
