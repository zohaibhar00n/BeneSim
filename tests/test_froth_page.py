"""The Bubbles and froth page with the book example loaded (King Examples 9.1-9.3 and the froth
reference case of Prompt 21), and the froth transmission it sends to the Flotation page and to
new flotation banks of the flowsheet builder, in AppTest."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from reports.figures import chart_png

PAGES = Path(__file__).resolve().parent.parent / "app_pages"
PAGE = PAGES / "froth.py"
REL = 5e-3


@pytest.fixture
def at() -> AppTest:
    """The page with Load book example pressed."""
    app = AppTest.from_file(str(PAGE), default_timeout=60).run()
    app.button(key="froth_example").click().run()
    assert not app.exception and not app.error
    return app


def switch(app: AppTest, tool: str) -> AppTest:
    """Switch the page to `tool`."""
    app.segmented_control(key="froth_tool").set_value(tool).run()
    assert not app.exception and not app.error
    return app


def cards(app: AppTest) -> dict[str, str]:
    """Value of each result card by label."""
    return {m.label: m.value for m in app.metric}


def report_item(app: AppTest) -> dict:
    """Press Add to report and return the item it stored."""
    app.button(key="froth_add_report").click().run()
    return app.session_state["report_items"][-1]


def result(item: dict, name: str) -> float:
    """A result value of a report item, by name."""
    return next(r["value"] for r in item["results"] if r["name"] == name)


def test_rise_example_9_1(at: AppTest) -> None:
    shown = cards(at)
    assert shown["Drag coefficient CD"] == "2.049" and shown["Φ"] == "1,632"
    item = report_item(at)
    assert item["check_ids"] == ["EX-9.1a", "EX-9.1b", "EX-9.2"] and len(item["charts"]) == 2
    assert result(item, "Rise velocity Ub") == pytest.approx(0.0565, rel=REL)
    at.number_input(key="froth_d_mm").set_value(2.0).run()
    item = report_item(at)
    assert result(item, "Drag coefficient CD") == 0.98
    assert result(item, "Diameter ratio Dbe/Dbh") == pytest.approx(0.760, rel=REL)
    assert result(item, "Rise velocity Ub") == pytest.approx(0.124, rel=REL)


def test_rise_example_9_2(at: AppTest) -> None:
    at.number_input(key="froth_n_particles").set_value(5).run()
    assert not at.exception and cards(at)["Bubble load"] == "573.0 kg/m³"
    item = report_item(at)
    assert result(item, "Phi") == pytest.approx(696, rel=REL)
    assert result(item, "Drag coefficient CD") == pytest.approx(3.14, rel=REL)
    assert result(item, "Rise velocity Ub") == pytest.approx(0.0298, rel=REL)
    assert [s["name"] for s in item["charts"][0]["series"]][:2] == ["Clean bubble", "Loaded bubble"]


def test_capture_example_9_3(at: AppTest) -> None:
    switch(at, "capture")
    shown = cards(at)
    assert shown["Never attach"] == "0.2827" and shown["ts_max"] == "0.02849 s"
    item = report_item(at)
    assert item["check_ids"] == ["EX-9.3"] and len(item["charts"]) == 2
    expected = {"Bubble Reynolds number Re_b": 7.99, "alpha": 0.936, "Ub_star": 0.0059,
                "Collision efficiency EC": 0.0946, "theta_p": 0.167, "Attachment efficiency EA": 0.651,
                "Rate constant K": 0.657}
    for name, value in expected.items():
        assert result(item, name) == pytest.approx(value, rel=1e-2), name


def test_capture_detachment(at: AppTest) -> None:
    switch(at, "capture")
    at.toggle(key="froth_detach").set_value(True).run()
    item = report_item(at)
    assert result(item, "Detachment efficiency ED") == pytest.approx(0.5 ** 1.5)


def test_froth_reference_case(at: AppTest) -> None:
    switch(at, "froth")
    shown = cards(at)
    assert shown["Froth transmission γ"] == "0.6388" and shown["Lamellar water Qw/G"] == "0.01916"
    item = report_item(at)
    assert item["check_ids"] == ["RG-14.1"] and len(item["charts"]) == 3
    contour = item["charts"][0]
    assert contour["kind"] == "contour" and contour["marker"] == "Weir lip" and contour["base"] == [1.0, 0.3]
    assert chart_png(contour)[:4] == b"\x89PNG"
    assert result(item, "Shortest tau' over the weir") == pytest.approx(0.199, rel=1e-2)
    assert result(item, "Longest tau' over the weir") == pytest.approx(0.888, rel=1e-2)
    assert any("Plateau-border" in c.value for c in at.caption)


def test_froth_bad_input_is_explained(at: AppTest) -> None:
    switch(at, "froth")
    at.number_input(key="froth_weir").set_value(0.8).run()
    assert not at.exception and "weir height" in at.error[0].value


def test_gamma_reaches_the_flotation_page(at: AppTest) -> None:
    switch(at, "froth")
    at.button(key="froth_send_gamma").click().run()
    sent = at.session_state["froth_gamma"]
    assert sent["gamma"] == pytest.approx(0.6388, rel=1e-3) and sent["version"] == 1
    flotation = AppTest.from_file(str(PAGES / "flotation.py"), default_timeout=60)
    flotation.session_state["froth_gamma"] = sent
    flotation.run()
    assert not flotation.exception
    assert flotation.number_input(key="flotation_gamma").value == pytest.approx(sent["gamma"])
    assert any("Last γ from the Bubbles and froth page: 0.6388" in c.value for c in flotation.caption)


def builder_script() -> None:
    """A new and a loaded flotation bank in the builder's parameter store."""
    import streamlit as st

    from ui.flowsheet_builder import froth_defaults, key

    st.session_state.setdefault(key("params"), {"rougher": {}})
    froth_defaults([{"name": "new bank", "type": "flotation_bank"}, {"name": "rougher", "type": "flotation_bank"}],
                   {"rougher"})


def test_new_flotation_bank_takes_the_sent_gamma() -> None:
    app = AppTest.from_function(builder_script)
    app.session_state["froth_gamma"] = {"gamma": 0.6, "source": "test", "version": 1}
    app.run()
    assert not app.exception
    assert app.session_state["flowsheet_builder_params"] == {"rougher": {}, "new bank": {"gamma": 0.6}}
