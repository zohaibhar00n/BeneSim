"""The Flowsheet studio page with its examples loaded (the grinding and crushing circuit
templates), in AppTest."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

PAGE = Path(__file__).resolve().parent.parent / "app_pages" / "flowsheet.py"
GRINDING_CARDS = ["163.2 t/h", "238.5 %", "400.4 µm", "103"]
CRUSHING_CARDS = ["150.0 t/h", "89.4 %", "11.04 mm", "19"]


@pytest.fixture(scope="module")
def at() -> AppTest:
    """The page with Load book example pressed (grinding circuit)."""
    app = AppTest.from_file(str(PAGE), default_timeout=120).run()
    app.button(key="flowsheet_example").click().run()
    assert not app.exception
    return app


def cards(app: AppTest) -> list[str]:
    """The values on the first four result cards."""
    return [m.value for m in app.metric][:4]


def template(app: AppTest, name: str) -> AppTest:
    """Choose a template."""
    app.selectbox(key="flowsheet_template").select(name).run()
    assert not app.exception
    return app


def report_item(app: AppTest) -> dict:
    """Press Add to report and return the item it stored."""
    app.button(key="flowsheet_add_report").click().run()
    return app.session_state["report_items"][-1]


def test_grinding_example(at: AppTest) -> None:
    template(at, "grinding")
    assert cards(at) == GRINDING_CARDS
    assert [m.label for m in at.metric] == ["Product", "Circulating load", "Product P80", "Passes",
                                            "Balance error"]
    assert float(at.metric[4].value) < 1e-9
    assert "is an assumption" in at.info[0].value  # the page says the fresh feed is assumed
    assert not at.error and not at.warning


def test_header_and_templates_tab(at: AppTest) -> None:
    assert at.title[0].value == "Flowsheet studio"
    assert at.tabs[0].label.endswith("Templates")


def test_report_has_the_charts_and_tables(at: AppTest) -> None:
    item = report_item(template(at, "grinding"))
    assert item["title"] == "Flowsheet studio" and item["check_ids"] == ["FIG-10.1", "RG-7.1", "RG-7.2"]
    diagram, sizes, history, load, p80 = item["charts"]
    assert diagram["kind"] == "drawing" and len(diagram["polygons"]) == 3
    assert [s["name"] for s in sizes["series"]] == ["Fresh feed", "Cyclone underflow", "Cyclone overflow"]
    assert sizes["log_x"] and history["log_y"]
    assert len(load["series"][0]["x"]) == 5 and load["series"][1]["x"] == [pytest.approx(163.2)]
    assert p80["y_title"] == "Product P80 (µm)"
    assert set(item["tables"]) == {"Streams", "Units", "What if feed rate", "Passes"}
    streams = item["tables"]["Streams"]
    assert streams["columns"] == ["Stream", "Solids (t/h)", "Water (t/h)", "Solids by mass (%)", "P80 (um)"]


def test_crushing_example(at: AppTest) -> None:
    assert cards(template(at, "crushing")) == CRUSHING_CARDS
    item = report_item(at)
    assert item["charts"][0]["arrows"][1]["dash"] == "dash"  # the screen oversize is torn
    assert item["tables"]["Streams"]["columns"][-1] == "P80 (mm)"


def test_changed_settings_wait_for_run(at: AppTest) -> None:
    template(at, "crushing").number_input(key="flowsheet_crushing_screen_aperture_mm").set_value(12.0).run()
    assert cards(at) == CRUSHING_CARDS
    assert "press Run" in at.info[0].value
    at.button(key="flowsheet_run").click().run()
    assert cards(at)[1] == "144.4 %"
    template(template(at, "grinding"), "crushing")  # the hidden template keeps its inputs
    assert at.number_input(key="flowsheet_crushing_screen_aperture_mm").value == 12.0


def test_no_convergence_shows_a_plain_error(at: AppTest) -> None:
    template(at, "grinding").number_input(key="flowsheet_max_passes").set_value(10).run()
    at.button(key="flowsheet_run").click().run()
    assert not at.exception and not at.metric
    assert "did not settle after 10 passes" in at.error[0].value
    assert "damping to 0.5" in at.error[0].value


def test_book_check_tab(at: AppTest) -> None:
    at.button(key="flowsheet_example").click().run()
    badges = " ".join(m.value for m in at.markdown)
    assert "FIG-10.1: Pass" in badges
    assert "RG-7.1: Reference value" in badges and "RG-7.2: Reference value" in badges
