"""The Flotation page with the example loaded (the reference bank of Prompt 10), in AppTest."""

from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

PAGE = Path(__file__).resolve().parent.parent / "app_pages" / "flotation.py"
BANK_CARDS = ["89.9 %", "11.28 % metal", "0.1144 % metal", "8.3 %", "4.702 min"]


@pytest.fixture
def at() -> AppTest:
    """The page with Load book example pressed."""
    app = AppTest.from_file(str(PAGE), default_timeout=60).run()
    app.button(key="flotation_example").click().run()
    assert not app.exception
    return app


def cards(app: AppTest) -> list[str]:
    """The values on the result cards."""
    return [m.value for m in app.metric]


def report_item(app: AppTest) -> dict:
    """Press Add to report and return the item it stored."""
    app.button(key="flotation_add_report").click().run()
    return app.session_state["report_items"][-1]


def result(item: dict, name: str) -> float:
    """A result value of a report item, by name."""
    return next(r["value"] for r in item["results"] if r["name"] == name)


def set_minerals(app: AppTest, table: pd.DataFrame) -> None:
    """Put a new minerals table in the editor (as a user's edits would) and rerun."""
    app.session_state["flotation_minerals_saved"] = table
    app.session_state["flotation_version"] = app.session_state["flotation_version"] + 1
    app.run()


def example_minerals(app: AppTest) -> pd.DataFrame:
    """A copy of the example minerals table."""
    return app.session_state["flotation_minerals_saved"].copy()


def test_bank_cards(at: AppTest) -> None:
    assert cards(at) == BANK_CARDS
    assert [m.label for m in at.metric] == ["Metal recovery", "Concentrate grade", "Tailing grade", "Mass pull",
                                            "Mean residence time"]
    assert not at.error and not at.warning
    assert "illustrative, not from the book" in " ".join(c.value for c in at.caption)


def test_bank_results(at: AppTest) -> None:
    item = report_item(at)
    assert result(item, "Metal recovery") == pytest.approx(89.90, rel=1e-3)
    assert result(item, "Concentrate grade") == pytest.approx(11.28, rel=1e-3)
    assert result(item, "Tailing grade") == pytest.approx(0.1144, rel=1e-3)
    assert result(item, "Concentrate solids") == pytest.approx(8.280, rel=1e-3)
    assert result(item, "Concentrate water") == pytest.approx(15.38, rel=1e-3)
    assert result(item, "Solids balance error") < 1e-9 and result(item, "Water balance error") < 1e-9


def test_add_to_report_holds_five_charts_and_three_tables(at: AppTest) -> None:
    item = report_item(at)
    assert item["title"] == "Flotation: bank of cells" and item["check_ids"] == ["RG-9.1"]
    cumulative, grade_recovery, recovery, grade, size = item["charts"]
    assert [s["name"] for s in cumulative["series"]] == ["Cumulative metal recovery", "Cumulative concentrate grade"]
    assert grade_recovery["x_title"] == "Metal recovery (%)"
    assert recovery["series"][0]["x"] == list(range(1, 13)) and grade["y_title"] == "Concentrate grade (% metal)"
    assert recovery["series"][0]["y"][0] == pytest.approx(86.28, rel=1e-3)
    assert size["log_x"] and size["x_title"] == "Particle size (µm)"
    assert set(item["tables"]) == {"Flows per cell", "Minerals", "What if number of cells"}
    cells = item["tables"]["Flows per cell"]
    assert "Concentrate chalcopyrite (t/h)" in cells["columns"] and len(cells["rows"]) == 6


def test_batch_test(at: AppTest) -> None:
    at.segmented_control(key="flotation_tool").set_value("batch").run()
    assert not at.exception
    assert cards(at)[:2] == ["90.0 %", "0.8000 1/min"]
    assert [m.label for m in at.metric] == ["Ultimate recovery R∞", "Rate constant K", "Fit error"]
    item = report_item(at)
    assert result(item, "Rate constant K") == pytest.approx(0.8, abs=1e-5)
    assert len(item["charts"]) == 1 and item["charts"][0]["x_title"] == "Time (min)"


def test_tables_survive_a_tool_switch(at: AppTest) -> None:
    table = example_minerals(at)
    table.loc[0, "Fast k (1/min)"] = 3.0
    set_minerals(at, table)
    changed = cards(at)
    assert changed != BANK_CARDS
    at.segmented_control(key="flotation_tool").set_value("batch").run()
    at.segmented_control(key="flotation_tool").set_value("bank").run()
    assert cards(at) == changed


def test_same_total_volume_in_one_cell(at: AppTest) -> None:
    at.number_input(key="flotation_cells").set_value(1).run()
    at.number_input(key="flotation_volume").set_value(120.0).run()
    assert cards(at)[0] == "86.3 %"


def test_fractions_above_one_show_an_error(at: AppTest) -> None:
    table = example_minerals(at)
    table.loc[0, "Fast fraction (-)"] = 0.9
    set_minerals(at, table)
    assert not at.exception and "add to more than 1" in at.error[0].value


def test_feed_not_adding_to_100_shows_an_error(at: AppTest) -> None:
    table = example_minerals(at)
    table.loc[0, "Feed (%)"] = 5.0
    set_minerals(at, table)
    assert not at.exception and "add to 100 %" in at.error[0].value


def test_too_wet_concentrate_shows_an_error(at: AppTest) -> None:
    at.number_input(key="flotation_conc_solids").set_value(1.0).run()
    assert not at.exception and "too wet" in at.error[0].value


def test_book_check_tab(at: AppTest) -> None:
    badges = " ".join(m.value for m in at.markdown)
    assert "RG-9.1: Reference value" in badges
