"""The Thickening and filtration page with the example loaded (King Fig. 6.5 gold ore and
Example 6.2), in AppTest."""

from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

PAGE = Path(__file__).resolve().parent.parent / "app_pages" / "dewatering.py"
DESIGN_CARDS = ["8.169 t/(m² d)", "503.3 m²", "25.31 m", "586.9 kg/m³", "7.884e-5 m/s"]
FILTER_CARDS = ["26,110 s/m⁶", "17,030 s/m³", "1.671e10 m/kg", "4.087e11 1/m", "3.318 m³/h"]


@pytest.fixture
def at() -> AppTest:
    """The page with Load book example pressed."""
    app = AppTest.from_file(str(PAGE), default_timeout=60).run()
    app.button(key="dewatering_example").click().run()
    assert not app.exception
    return app


def cards(app: AppTest) -> list[str]:
    """The values on the result cards."""
    return [m.value for m in app.metric]


def report_item(app: AppTest) -> dict:
    """Press Add to report and return the item it stored."""
    app.button(key="dewatering_add_report").click().run()
    return app.session_state["report_items"][-1]


def result(item: dict, name: str) -> float:
    """A result value of a report item, by name."""
    return next(r["value"] for r in item["results"] if r["name"] == name)


def to_filter(app: AppTest) -> None:
    """Switch to the filter tool."""
    app.segmented_control(key="dewatering_tool").set_value("filter").run()
    assert not app.exception


def test_design_cards(at: AppTest) -> None:
    assert cards(at) == DESIGN_CARDS
    assert [m.label for m in at.metric] == ["Maximum feed flux", "Thickener area", "Diameter",
                                            "Critical concentration CM", "Underflow flux q"]
    assert not at.error and not at.warning


def test_rating_cards(at: AppTest) -> None:
    at.radio(key="dewatering_mode").set_value("rating").run()
    assert cards(at)[1:3] == ["722.2 kg/m³", "49.8 %"]
    item = report_item(at)
    assert result(item, "Underflow concentration CD") == pytest.approx(722.2, rel=1e-3)
    assert result(item, "Underflow solids") == pytest.approx(49.82, rel=1e-3)
    assert result(item, "Minimum area") == pytest.approx(293.8, rel=1e-3)


def test_overloaded_thickener_shows_an_error(at: AppTest) -> None:
    at.radio(key="dewatering_mode").set_value("rating").run()
    at.number_input(key="dewatering_area").set_value(250.0).run()
    assert not at.exception and "overloaded, increase the area" in at.error[0].value


def test_design_report_holds_three_charts(at: AppTest) -> None:
    item = report_item(at)
    assert item["title"] == "Thickening and filtration: thickener" and item["check_ids"] == ["RG-10.1"]
    flux, velocity, what_if = item["charts"]
    assert [s["name"] for s in flux["series"]] == ["Batch flux ψ", "Operating line", "Inflexion CI",
                                                   "Tangent point CM", "Underflow CD"]
    assert flux["y_title"] == "Solids flux (t/(m² d))"
    assert flux["series"][2]["x"][0] == pytest.approx(363.8, rel=1e-3)
    assert flux["series"][4]["x"][0] == pytest.approx(700.0, rel=1e-6)
    assert velocity["log_x"] and velocity["log_y"]
    assert what_if["x_title"] == "Target underflow concentration (kg/m³)"
    assert result(item, "Thickener area") == pytest.approx(503.3, rel=1e-3)
    assert set(item["tables"]) == {"Flux curve", "What if target underflow"}


def test_data_set_fills_the_constants(at: AppTest) -> None:
    at.radio(key="dewatering_mode").set_value("rating").run()
    at.number_input(key="dewatering_area").set_value(1000.0).run()
    at.selectbox(key="dewatering_data_set").set_value("coal_refuse_1").run()
    assert not at.exception and at.session_state["dewatering_model_type"] == "wn"
    assert at.session_state["dewatering_wn_a2"] == 960.0
    assert cards(at)[0] == "6.860 t/(m² d)"  # 0.07940 kg/(m2 s)
    assert at.number_input(key="dewatering_wn_vt").disabled


def test_own_parameters_can_be_edited(at: AppTest) -> None:
    at.selectbox(key="dewatering_data_set").set_value("own").run()
    assert not at.number_input(key="dewatering_rz_n").disabled
    at.number_input(key="dewatering_rz_n").set_value(4.0).run()
    assert not at.exception and cards(at)[0] != DESIGN_CARDS[0]


def test_target_below_range_shows_an_error(at: AppTest) -> None:
    at.number_input(key="dewatering_target_cd").set_value(500.0).run()
    assert not at.exception and "target underflow must lie between" in at.error[0].value


def test_filter_cards(at: AppTest) -> None:
    to_filter(at)
    assert cards(at) == FILTER_CARDS
    item = report_item(at)
    assert result(item, "Specific cake resistance alpha") == pytest.approx(1.671e10, rel=1e-3)
    assert result(item, "Drum dry cake") == pytest.approx(39.8, rel=1e-3)
    assert result(item, "Submergence time") == pytest.approx(20.0)
    test, speed = item["charts"]
    assert test["x_title"] == "Filtrate volume V (m³)" and len(test["series"][1]["x"]) == 12
    assert speed["x_title"] == "Drum speed (rev/min)"
    assert item["check_ids"] == ["EX-6.2a", "EX-6.2b"]


def test_drum_speed(at: AppTest) -> None:
    to_filter(at)
    at.number_input(key="dewatering_speed").set_value(2.0).run()
    assert cards(at)[4] == "3.319 m³/h"


def test_test_table_survives_a_tool_switch(at: AppTest) -> None:
    to_filter(at)
    table: pd.DataFrame = at.session_state["dewatering_test_saved"].copy().iloc[:6]
    at.session_state["dewatering_test_saved"] = table
    at.session_state["dewatering_version"] = at.session_state["dewatering_version"] + 1
    at.run()
    changed = cards(at)
    assert changed != FILTER_CARDS
    at.segmented_control(key="dewatering_tool").set_value("thickener").run()
    to_filter(at)
    assert cards(at) == changed


def test_book_check_tabs(at: AppTest) -> None:
    assert "RG-10.1: Reference value" in " ".join(m.value for m in at.markdown)
    to_filter(at)
    badges = " ".join(m.value for m in at.markdown)
    assert "EX-6.2a: Pass" in badges and "EX-6.2b: Differs, explained" in badges
