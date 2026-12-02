"""The Flowsheet studio page with its examples loaded (the grinding and crushing circuit
templates), in AppTest. Since Prompt 14 the cards sit on the Overview tab of the plant
dashboard, with the specific energy, and the passes in the status footer."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

PAGE = Path(__file__).resolve().parent.parent / "app_pages" / "flowsheet.py"
GRINDING_CARDS = ["163.2 t/h", "238.5 %", "400.4 µm", "3.775 kWh/t"]
CRUSHING_CARDS = ["150.0 t/h", "89.4 %", "11.04 mm"]
RESULT_TABS = ["Overview", "Diagram", "Sankey", "Streams", "Water balance", "Convergence", "Equations",
               "Model notes", "Book check"]


@pytest.fixture(scope="module")
def at() -> AppTest:
    """The page with Load book example pressed (grinding circuit)."""
    app = AppTest.from_file(str(PAGE), default_timeout=120).run()
    app.button(key="flowsheet_example").click().run()
    assert not app.exception
    return app


def tab(app: AppTest, name: str):
    """The Templates or Builder tab."""
    return next(t for t in app.tabs if t.label.endswith(name))


def overview_metrics(app: AppTest, name: str = "Templates") -> list:
    """The cards of the Overview results tab of the Templates (or Builder) tab."""
    overview = [t for t in tab(app, name).tabs if t.label.endswith("Overview")]
    return list(overview[0].metric) if overview else []


def cards(app: AppTest, n: int = 4) -> list[str]:
    """The values on the first `n` result cards of the Templates tab."""
    return [m.value for m in overview_metrics(app)][:n]


def footer(app: AppTest, name: str = "Templates") -> str:
    """The status footer of the Templates (or Builder) tab."""
    return next(c.value for c in tab(app, name).caption if c.value.startswith("Model:"))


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
    assert [m.label for m in overview_metrics(at)] == ["Product", "Circulating load", "Product P80",
                                                       "Specific energy", "Balance error"]
    assert overview_metrics(at)[4].value == "below 1e-9 (closed)"  # P25: the card says it in words
    assert "103 passes" in footer(at)
    assert "is an assumption" in at.info[0].value  # the page says the fresh feed is assumed
    # P26: the underflow is 66.7 % solids by volume (red), and Plitt's pressure equation needs 7.04 m of head
    assert len(at.error) == 1 and "Underflow denser than a random packing" in at.error[0].value
    assert any("needs about 7.04 m of head" in i.value for i in at.info) and not at.warning


def test_header_and_templates_tab(at: AppTest) -> None:
    assert at.title[0].value == "Flowsheet studio"
    assert at.tabs[0].label.endswith("Templates")
    assert any(t.label.endswith("Builder") for t in at.tabs)


def test_what_if_waits_for_its_button() -> None:
    # Since Prompt 22 the what-if (five more solutions of the circuit) runs only on its button.
    app = AppTest.from_file(str(PAGE), default_timeout=120).run()
    assert app.button(key="flowsheet_what_if").label == "Run what-if"
    assert "What if feed rate" not in report_item(app)["tables"]
    app.button(key="flowsheet_what_if").click().run()
    assert not app.exception
    assert not [b for b in app.button if b.key == "flowsheet_what_if"]


def test_report_has_the_charts_and_tables(at: AppTest) -> None:
    template(at, "grinding").button(key="flowsheet_what_if").click().run()
    item = report_item(at)
    assert item["title"] == "Flowsheet studio" and item["check_ids"] == ["FIG-10.1", "RG-7.1", "RG-7.2", "RG-7.3"]
    diagram, sizes, history, load, p80 = item["charts"]
    assert diagram["kind"] == "drawing" and len(diagram["polygons"]) == 3
    assert [s["name"] for s in sizes["series"]] == ["Fresh feed", "Cyclone underflow", "Cyclone overflow"]
    assert sizes["log_x"] and history["log_y"]
    assert len(load["series"][0]["x"]) == 5 and load["series"][1]["x"] == [pytest.approx(163.2)]
    assert p80["y_title"] == "Product P80 (µm)"
    assert set(item["tables"]) == {"Streams", "Units", "What if feed rate", "Passes"}
    streams = item["tables"]["Streams"]
    assert streams["columns"] == ["Stream", "Solids (t/h)", "Water (t/h)", "Solids by mass (%)",
                                  "Solids (% by volume)", "P80 (um)"]  # P26: solids by volume
    assert "Underflow denser than a random packing" in item["validity"][0]  # P26: the report's Validity


def test_crushing_example(at: AppTest) -> None:
    assert cards(template(at, "crushing"), 3) == CRUSHING_CARDS
    assert "19 passes" in footer(at)
    item = report_item(at)
    assert item["charts"][0]["arrows"][1]["dash"] == "dash"  # the screen oversize is torn
    assert item["tables"]["Streams"]["columns"][-1] == "P80 (mm)"


def test_changed_settings_wait_for_run(at: AppTest) -> None:
    template(at, "crushing").number_input(key="flowsheet_crushing_screen_aperture_mm").set_value(12.0).run()
    assert cards(at, 3) == CRUSHING_CARDS
    assert "press Run" in at.info[0].value
    at.button(key="flowsheet_run").click().run()
    assert cards(at)[1] == "144.4 %"
    template(template(at, "grinding"), "crushing")  # the hidden template keeps its inputs
    assert at.number_input(key="flowsheet_crushing_screen_aperture_mm").value == 12.0


def test_no_convergence_shows_a_plain_error(at: AppTest) -> None:
    template(at, "grinding").number_input(key="flowsheet_max_passes").set_value(10).run()
    at.button(key="flowsheet_run").click().run()
    assert not at.exception and not overview_metrics(at)
    assert "did not settle after 10 passes" in at.error[0].value
    assert "damping to 0.5" in at.error[0].value


def test_book_check_tab(at: AppTest) -> None:
    at.button(key="flowsheet_example").click().run()
    badges = " ".join(m.value for m in at.markdown)
    assert "FIG-10.1: Pass" in badges
    assert "RG-7.1: Reference value" in badges and "RG-7.2: Reference value" in badges
    assert "RG-7.3: Reference value" in badges


def test_fig_10_1_template(at: AppTest) -> None:
    assert cards(template(at, "fig_10_1"), 3) == ["27.27 t/h", "150.0 %", "630.0 µm"]
    assert "46 passes" in footer(at)
    diagram = report_item(at)["charts"][0]
    assert any(len(a["x"]) == 4 for a in diagram["arrows"])  # recycles routed underneath


def test_flotation_template(at: AppTest) -> None:
    template(at, "flotation_circuit")
    assert [m.label for m in overview_metrics(at)] == ["Concentrate", "Circulating load", "Cu grade", "Cu recovery",
                                                       "Balance error"]
    assert cards(at) == ["8.429 t/h", "0.7 %", "11.09 %", "90.0 %"]
    assert "12 passes" in footer(at)
    recycle = next(r["value"] for r in report_item(at)["results"] if r["name"] == "Recycle")
    assert f"{recycle:.4g}" == "0.7063"
    assert any("cleaner raises recovery but not grade" in i.value for i in at.info)
    assert not at.error and not at.warning


def builder_cards(app: AppTest) -> list[str]:
    """The values of the builder's cards."""
    return [m.value for m in overview_metrics(app, "Builder")]


def test_builder_example_checks_and_solves(at: AppTest) -> None:
    at.button(key="flowsheet_builder_example").click().run()
    assert builder_cards(at) == []
    at.button(key="flowsheet_builder_check").click().run()
    assert any(i.value.startswith("No problems found: 6 units") for i in at.info)
    at.button(key="flowsheet_builder_solve").click().run()
    assert not at.exception
    assert builder_cards(at)[:2] == ["100.0 t/h", "379.9 %"]  # products; tear streams over the fresh feed
    assert builder_cards(at)[2] == "below 1e-9 (closed)" and "46 passes" in footer(at, "Builder")
    at.button(key="flowsheet_builder_add_report").click().run()
    item = at.session_state["report_items"][-1]
    assert item["title"] == "Flowsheet builder" and item["charts"][0]["kind"] == "drawing"
    assert set(item["tables"]) == {"Streams", "Units", "Passes"}


def test_builder_starts_from_a_template(at: AppTest) -> None:
    at.selectbox(key="flowsheet_builder_template").select("flotation_circuit").run()
    at.button(key="flowsheet_builder_copy").click().run()
    at.button(key="flowsheet_builder_solve").click().run()
    assert not at.exception and builder_cards(at)[0] == "8.429 t/h" and "12 passes" in footer(at, "Builder")
    at.button(key="flowsheet_builder_add_report").click().run()
    results = at.session_state["report_items"][-1]["results"]
    assert sum(r["value"] for r in results if r["name"].startswith("Product '")) == pytest.approx(100.0)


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


def results_tabs(app: AppTest) -> dict:
    """The results tabs of the Templates tab by name."""
    return {t.label.split(" ", 1)[1]: t for t in tab(app, "Templates").tabs}


@pytest.mark.parametrize("name", ["grinding", "crushing", "fig_10_1", "flotation_circuit"])
def test_every_template_and_results_tab(at: AppTest, name: str) -> None:
    template(at, name)
    tabs = results_tabs(at)
    assert list(tabs) == RESULT_TABS
    assert len(tabs["Overview"].metric) >= 3 and tabs["Overview"].dataframe
    assert tabs["Diagram"].get("plotly_chart") and tabs["Diagram"].selectbox
    assert tabs["Diagram"].metric[0].label == "Solids"  # the stream inspector
    assert tabs["Sankey"].get("plotly_chart")
    assert tabs["Streams"].dataframe and tabs["Water balance"].dataframe
    assert tabs["Water balance"].get("plotly_chart") and tabs["Convergence"].get("plotly_chart")
    assert tabs["Equations"].get("latex") or tabs["Equations"].markdown
    assert tabs["Model notes"].markdown and tabs["Book check"].markdown
    assert not at.exception
    errors = [e.value for e in tab(at, "Templates").error]  # P26: only the grinding underflow is too dense
    assert errors == [] if name != "grinding" else len(errors) == 1 and "random packing" in errors[0]


def test_inspector_opens_a_stream_and_acts_on_it(at: AppTest) -> None:
    template(at, "grinding")
    at.selectbox(key="flowsheet_inspect").select(("stream", "cyclone feed")).run()
    assert results_tabs(at)["Diagram"].metric[0].value == "552.4 t/h"
    at.button(key="flowsheet_use_feed").click().run()
    assert at.session_state["feed"].solids_tph == pytest.approx(552.4, rel=1e-3)
    at.button(key="flowsheet_add_stream").click().run()
    item = at.session_state["report_items"][-1]
    assert item["title"].startswith("Stream cyclone feed") and item["charts"][0]["log_x"]
    at.selectbox(key="flowsheet_inspect").select(("unit", "ball mill")).run()
    assert not at.exception and results_tabs(at)["Diagram"].metric[0].value == "389.2 t/h"


def test_sankey_bases(at: AppTest) -> None:
    template(at, "flotation_circuit")
    for basis in ("assay:Cu_pct", "water", "solids"):
        at.button_group(key="flowsheet_basis").set_value(basis).run()
        assert not at.exception and results_tabs(at)["Sankey"].get("plotly_chart")
    template(at, "crushing").button_group(key="flowsheet_basis").set_value("water").run()
    # P25: the message is an empty state (its text in a caption), not an info box
    assert any("carries water" in c.value for c in results_tabs(at)["Sankey"].caption)


def test_builder_canvas_view(at: AppTest) -> None:
    at.button(key="flowsheet_builder_example").click().run()
    at.button_group(key="flowsheet_builder_view").set_value("Canvas").run()
    assert not at.exception
    spec = at.session_state["flowsheet_builder_spec"]
    assert "unit:classifier" in spec["positions"] and len(spec["connections"]) == 10
    assert any("Drag a unit" in c.value for c in tab(at, "Builder").caption)
    at.button_group(key="flowsheet_builder_view").set_value("Results").run()
    assert not at.exception


def test_grinding_head_from_flow_switch(at: AppTest) -> None:
    """P26: the Feed head switch of the grinding cyclones; from the flow the circulating load is 225.9 %."""
    template(at, "grinding").segmented_control(key="flowsheet_grinding_cyclones_head_mode").set_value("flow").run()
    assert not at.exception
    assert at.number_input(key="flowsheet_grinding_cyclones_kP").value == 1.0
    assert not [n for n in at.number_input if n.key == "flowsheet_grinding_cyclones_head_m"]
    at.button(key="flowsheet_run").click().run()
    assert cards(at, 2)[1] == "225.9 %"
    assert not any("needs about" in i.value for i in at.info)  # no head note when the head comes from the flow
    item = report_item(at)
    assert ("Cyclones: Feed head", "From flow (Plitt 1976)") in [(r["name"], r["value"]) for r in item["inputs"]]
    assert any(r["name"] == "Cyclone feed head H (Plitt 1976)" for r in item["results"])
    at.segmented_control(key="flowsheet_grinding_cyclones_head_mode").set_value("fixed").run()
    at.button(key="flowsheet_run").click().run()
    assert cards(at, 2)[1] == "238.5 %"
