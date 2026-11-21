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
    assert any(t.label.endswith("Builder") for t in at.tabs)


def test_report_has_the_charts_and_tables(at: AppTest) -> None:
    item = report_item(template(at, "grinding"))
    assert item["title"] == "Flowsheet studio" and item["check_ids"] == ["FIG-10.1", "RG-7.1", "RG-7.2", "RG-7.3"]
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
    assert "RG-7.3: Reference value" in badges


def test_fig_10_1_template(at: AppTest) -> None:
    assert cards(template(at, "fig_10_1")) == ["27.27 t/h", "150.0 %", "630.0 µm", "46"]
    diagram = report_item(at)["charts"][0]
    assert any(len(a["x"]) == 4 for a in diagram["arrows"])  # recycles routed underneath


def test_flotation_template(at: AppTest) -> None:
    template(at, "flotation_circuit")
    assert [m.label for m in at.metric][:5] == ["Concentrate", "Cu grade", "Cu recovery", "Recycle", "Passes"]
    assert cards(at) == ["8.429 t/h", "11.09 %", "90.0 %", "0.7063 t/h"]
    assert any("cleaner raises recovery but not grade" in i.value for i in at.info)
    assert not at.error and not at.warning


def builder_cards(app: AppTest) -> list[str]:
    """The values of the builder's cards (after the Templates tab's five)."""
    return [m.value for m in app.metric][5:]


def test_builder_example_checks_and_solves(at: AppTest) -> None:
    at.button(key="flowsheet_builder_example").click().run()
    assert builder_cards(at) == []
    at.button(key="flowsheet_builder_check").click().run()
    assert any(i.value.startswith("No problems found: 6 units") for i in at.info)
    at.button(key="flowsheet_builder_solve").click().run()
    assert not at.exception
    assert builder_cards(at)[:4] == ["100.0 t/h", "100.0 t/h", "379.9 t/h", "46"]
    assert float(builder_cards(at)[4]) < 1e-9
    at.button(key="flowsheet_builder_add_report").click().run()
    item = at.session_state["report_items"][-1]
    assert item["title"] == "Flowsheet builder" and item["charts"][0]["kind"] == "drawing"
    assert set(item["tables"]) == {"Streams", "Units", "Passes"}


def test_builder_starts_from_a_template(at: AppTest) -> None:
    at.selectbox(key="flowsheet_builder_template").select("flotation_circuit").run()
    at.button(key="flowsheet_builder_copy").click().run()
    at.button(key="flowsheet_builder_solve").click().run()
    assert not at.exception and builder_cards(at)[1] == "100.0 t/h" and builder_cards(at)[3] == "12"


def test_builder_unit_form_shows_the_parameters(at: AppTest) -> None:
    at.selectbox(key="flowsheet_builder_edit").select("rougher").run()
    labels = [n.label for n in at.number_input]
    assert "Effective volume per cell (m³)" in labels and "Concentrate solids (%)" in labels


def test_builder_refuses_an_unconnected_port(at: AppTest) -> None:
    spec = at.session_state["flowsheet_builder_spec"]
    broken = {**spec, "connections": [c for c in spec["connections"] if c["port"] != "tailing"
                                      or c["from"] != "scavenger"]}
    at.session_state["flowsheet_builder_spec"] = broken
    at.session_state["flowsheet_builder_version"] += 1
    at.run()
    at.button(key="flowsheet_builder_check").click().run()
    assert "The flowsheet has 1 problem" in at.error[0].value
    assert any("Port 'tailing' of unit 'scavenger' is not connected" in m.value for m in at.markdown)
    at.button(key="flowsheet_builder_solve").click().run()
    assert not at.exception and "cannot be solved yet" in at.error[0].value
