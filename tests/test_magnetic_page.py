"""The Magnetic separation page with the book example loaded (King Examples 8.1 and 8.2, the drum
reference case of Prompt 19 and the WHIMS of Dobby and Finch), in AppTest."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from reports.figures import chart_png

PAGE = Path(__file__).resolve().parent.parent / "app_pages" / "magnetic.py"


@pytest.fixture
def at() -> AppTest:
    """The page with Load book example pressed."""
    app = AppTest.from_file(str(PAGE), default_timeout=60).run()
    app.button(key="magnetic_example").click().run()
    assert not app.exception
    return app


def switch(app: AppTest, tool: str) -> AppTest:
    """Switch the page to `tool`."""
    app.segmented_control(key="magnetic_tool").set_value(tool).run()
    assert not app.exception and not app.error
    return app


def cards(app: AppTest) -> list[tuple[str, str]]:
    """Label and value of each result card."""
    return [(m.label, m.value) for m in app.metric]


def report_item(app: AppTest) -> dict:
    """Press Add to report and return the item it stored."""
    app.button(key="magnetic_add_report").click().run()
    return app.session_state["report_items"][-1]


def result(item: dict, name: str) -> float:
    """A result value of a report item, by name."""
    return next(r["value"] for r in item["results"] if r["name"] == name)


def test_force_example_8_1(at: AppTest) -> None:
    assert cards(at) == [("dH²/dr", "-33,270,000,000 A²/m³"), ("Magnetic volume Vm", "3.559e-16 m³"),
                         ("Force density fm", "41,810 N/m³"), ("Force F", "1.488e-11 N")]
    item = report_item(at)
    assert item["check_ids"] == ["EX-8.1"] and len(item["charts"]) == 2
    assert result(item, "Force F") == pytest.approx(1.49e-11, rel=5e-3)


def test_force_from_chi_gives_the_same_force(at: AppTest) -> None:
    at.segmented_control(key="magnetic_source").set_value("chi").run()
    assert not at.exception and cards(at)[3] == ("Force F", "1.488e-11 N")


def test_circuit_example_8_2(at: AppTest) -> None:
    switch(at, "circuit")
    assert cards(at)[:3] == [("Flux Φ", "0.002400 Wb"), ("Ampere-turns", "3,813 A"), ("Coil current", "4.767 A")]
    item = report_item(at)
    assert item["check_ids"] == ["EX-8.2"]
    assert result(item, "Ampere-turns") == pytest.approx(3813, abs=0.5)


def test_drum_reference_case(at: AppTest) -> None:
    switch(at, "drum")
    shown = dict(cards(at))
    assert shown["Critical speed"] == "52.80 rev/min" and shown["Detachment angle"] == "14.83°"
    assert shown["Product of the particle"] == "Tailing"
    item = report_item(at)
    assert item["check_ids"] == ["RG-12.1"]
    detach, split = item["charts"]
    assert [b["name"] for b in detach["bands"]] == ["Tailing", "Middlings", "Magnetics"]
    assert 2.0 < detach["bands"][0]["x1"] < 3.0  # 2 % goes to the tailing, 3 % to the middlings
    assert 3.0 < detach["bands"][1]["x1"] < 5.0  # and 5 % to the magnetics
    assert [s["name"] for s in split["series"]][:3] == ["Magnetics", "Middlings", "Tailing"]
    assert chart_png(detach)[:4] == b"\x89PNG"


def test_drum_speed_changes_the_product(at: AppTest) -> None:
    switch(at, "drum")
    at.number_input(key="magnetic_speed_rpm").set_value(30.0).run()
    shown = dict(cards(at))
    assert shown["Detachment angle"] == "39.29°" and shown["Product of the particle"] == "Middlings"


def test_whims(at: AppTest) -> None:
    switch(at, "whims")
    assert cards(at)[:2] == [("Recovery to the magnetics", "50.0 %"), ("ML/M50", "1.000")]
    at.number_input(key="magnetic_ml").set_value(2 * 2.63e-2).run()
    assert cards(at)[0] == ("Recovery to the magnetics", "61.5 %")
    assert report_item(at)["check_ids"] == []
