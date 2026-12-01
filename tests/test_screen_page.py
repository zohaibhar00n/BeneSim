"""The Vibrating screen page with the book example loaded (King Example 10.1), in AppTest."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from models.sizes import SizeGrid
from models.stream import Stream

PAGE = Path(__file__).resolve().parent.parent / "app_pages" / "screen.py"
INPUTS = ("screen_aperture", "screen_wire", "screen_length", "screen_width", "screen_bulk_density",
          "screen_feed_solids")


@pytest.fixture
def at() -> AppTest:
    """The page with Load book example pressed (metric units)."""
    app = AppTest.from_file(str(PAGE), default_timeout=60).run()
    app.button(key="screen_example").click().run()
    assert not app.exception
    return app


def imperial(app: AppTest, on: bool = True) -> AppTest:
    """Switch the page to imperial (or back to metric) units."""
    app.toggle(key="screen_imperial").set_value(on).run()
    assert not app.exception
    return app


def cards(app: AppTest) -> list[str]:
    """The values on the result cards (not the Basic capacity A card above the factor chart, P25)."""
    return [m.value for m in app.metric if m.label != "Basic capacity A"]


def number(card: str) -> float:
    """The number on a card such as "31.17 short t/h" or ":orange[1.569]"."""
    return float(card.removeprefix(":orange[").removesuffix("]").split()[0].replace(",", ""))


def report_item(app: AppTest) -> dict:
    """Press Add to report and return the item it stored."""
    app.button(key="screen_add_report").click().run()
    return app.session_state["report_items"][-1]


def result(item: dict, name: str) -> float:
    """A result value of a report item, by name."""
    return next(r["value"] for r in item["results"] if r["name"] == name)


def test_example_10_1_metric_cards(at: AppTest) -> None:
    assert cards(at) == ["28.28 t/h", "61.90 t/h", "83.8 %", "23.64 mm", ":orange[1.569]"]
    assert "overloaded" in at.warning[0].value
    assert not at.error


def test_example_10_1_in_imperial_matches_the_book(at: AppTest) -> None:
    over, under, _, d50, auf = cards(imperial(at))
    assert over.endswith("short t/h") and number(over) == pytest.approx(31.2, rel=0.01)
    assert number(under) == pytest.approx(68.2, rel=0.01)
    assert d50.endswith(" in") and number(d50) * 25.4 == pytest.approx(23.6, rel=0.01)
    assert auf.startswith(":orange[") and number(auf) == pytest.approx(1.57, rel=0.01)


def test_unit_switch_converts_inputs_and_keeps_the_case(at: AppTest) -> None:
    metric_cards = cards(at)
    imperial(at)
    values = [at.number_input(key=k).value for k in INPUTS]
    assert values == pytest.approx([1.25, 0.5, 16.0, 0.8, 110.0, 99.4])
    assert at.number_input(key="screen_aperture").label == "Aperture (in)"
    assert at.number_input(key="screen_bulk_density").label == "Bulk density (lb/ft³)"
    imperial(at, False)
    values = [at.number_input(key=k).value for k in INPUTS]
    assert values == pytest.approx([31.75, 12.7, 4.8768, 0.24384, 1762.0309, 90.17416])
    assert cards(at) == metric_cards
    assert at.selectbox(key="screen_feed_source").value == "King Table 10.1"


def test_text_width_of_0_88_ft(at: AppTest) -> None:
    imperial(at).number_input(key="screen_width").set_value(0.88).run()
    over, *_, auf = cards(at)
    assert number(over) == pytest.approx(30.6, rel=0.01)
    assert number(auf) == pytest.approx(1.44, rel=0.01)


def test_example_loads_in_the_units_shown(at: AppTest) -> None:
    imperial(at).number_input(key="screen_width").set_value(2.0).run()
    at.number_input(key="screen_angle").set_value(10.0).run()
    at.button(key="screen_example").click().run()
    assert at.number_input(key="screen_width").value == 0.8
    assert at.number_input(key="screen_angle").value == 20.0
    assert at.toggle(key="screen_imperial").value


def test_wide_screen_is_not_overloaded(at: AppTest) -> None:
    at.number_input(key="screen_width").set_value(2.0).run()
    auf = cards(at)[4]
    assert not auf.startswith(":orange[") and number(auf) < 1
    assert not at.warning


def test_wet_screening_uses_the_wet_factor(at: AppTest) -> None:
    at.segmented_control(key="screen_mode").set_value("wet").run()
    assert not at.exception
    assert result(report_item(at), "E") == pytest.approx(1.15)  # T = 1.26 hT = 36.6, above 32


def test_add_to_report_holds_five_charts(at: AppTest) -> None:
    item = report_item(at)
    assert item["title"] == "Vibrating screen" and item["check_ids"] == ["EX-10.1"]
    part, sizes, factors, efficiency, auf = item["charts"]
    assert part["x_title"] == "Particle size (mm)" and part["log_x"]
    assert "Feed, King Table 10.1" in [s["name"] for s in sizes["series"]]
    # P25: A (with a unit, about 18) has its own card; the chart holds the dimensionless B to G
    assert factors["series"][0]["x"] == ["B", "C", "D", "E", "F", "G = Gc"]
    assert next(m.value for m in at.metric if m.label == "Basic capacity A").endswith("t/h per m²")
    assert efficiency["x_title"] == "Width (m)" and auf["y_title"] == "AUF (-)"
    assert result(item, "AUF") == pytest.approx(1.569, rel=0.001)


def test_imperial_charts_use_inches_and_feet(at: AppTest) -> None:
    part, sizes, factors, efficiency, _ = report_item(imperial(at))["charts"]
    assert part["x_title"] == sizes["x_title"] == "Particle size (in)"
    assert efficiency["x_title"] == "Width (ft)"
    assert next(m.value for m in at.metric if m.label == "Basic capacity A").endswith("short t/h per ft²")


def test_measured_points_only_for_the_book_feed(at: AppTest) -> None:
    at.selectbox(key="screen_feed_source").select("King Table 2.1").run()
    assert not at.exception
    names = [s["name"] for s in report_item(at)["charts"][1]["series"]]
    assert names == ["Feed", "Oversize", "Undersize"]


def test_too_small_aperture_shows_a_plain_error(at: AppTest) -> None:
    at.number_input(key="screen_aperture").set_value(1.0).run()
    assert not at.exception
    assert "too small" in at.error[0].value
    assert not at.metric


def test_stored_feed_is_the_default() -> None:
    app = AppTest.from_file(str(PAGE), default_timeout=60)
    app.session_state["feed"] = Stream.from_passing(SizeGrid((50000.0, 25000.0, 12500.0)),
                                                    [100.0, 60.0, 20.0], 80.0, 100.0, 2.7)
    app.session_state["feed_source"] = "Size analysis"
    app.run()
    assert not app.exception
    assert app.selectbox(key="screen_feed_source").value == "Stored feed (Size analysis)"
    assert len(cards(app)) == 5


def test_book_check_tab(at: AppTest) -> None:
    badges = " ".join(m.value for m in at.markdown)
    assert "EX-10.1: Pass" in badges
