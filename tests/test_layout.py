"""A demo tool page built from ui/layout.py runs in AppTest and its buttons work."""

from streamlit.testing.v1 import AppTest


def demo_tool_page() -> None:
    """Runs inside AppTest: every layout part in the order of the PAGE RULES."""
    import pandas as pd
    import streamlit as st

    from ui.charts import line_chart, show_chart
    from ui.equations import show_equations
    from ui.layout import (Kpi, book_badge, empty_state, example_button, kpi_row, page_actions,
                           page_header, result_tabs, section, settings_panel, show_error,
                           status_footer)

    page_header("Demo", "Show every page part", "King Ch. 2", "Particles", ":material/science:")
    settings, results = settings_panel()
    with settings:
        example_button("demo_example", {"demo_rate": 418.0})
        with section("Feed", ":material/input:"):
            rate = st.number_input("Feed rate (t/h)", 1.0, 5000.0, 100.0, 1.0, key="demo_rate",
                                   help="Dry solids fed to the unit.")
    with results:
        kpi_row([Kpi("Feed", rate, "t/h", "Solids feed."), Kpi("D80", 1074.2, "um", delta=-12.0),
                 {"label": "Water", "value": 206.8, "unit": "t/h", "sparkline": [1, 2, 3]}])
        tabs = result_tabs()
        with tabs.charts:
            fig, data = line_chart([1, 2], {"Feed": {"y": [1, 2], "role": "feed"}},
                                   "Size (um)", "Passing (%)")
            show_chart(fig, data)
        with tabs.table:
            empty_state(":material/table:", "No table", "Nothing yet.")
        with tabs.equations:
            show_equations([{"label": "Rosin-Rammler (King Eq. 2.2)", "latex": "P = 1",
                             "values": {"D632": (1074.0, "um"), "lam": 0.84}}])
        with tabs.check:
            book_badge("Example 2.1", 0.001, 0.005)
            book_badge("Example 2.2", 0.02, 0.005)
        with tabs.notes:
            show_error(ValueError("Feed rate must lie between 1 and 5000 t/h."))
        inputs = [("Feed rate", rate, "t/h")]
        page_actions("demo", "Demo", "King Ch. 2", inputs, {"D80": (1074.2, "um")},
                     tables={"Sizes": pd.DataFrame({"a": [1.0]})}, charts=[data],
                     check_ids=["T-2.1"], equations=[], sheets={"Sizes": pd.DataFrame({"a": [1.0]})})
        status_footer("Rosin-Rammler", "King Eq. 2.2", 0.0412)


def run_demo() -> AppTest:
    """Run the demo page once."""
    at = AppTest.from_function(demo_tool_page, default_timeout=30).run()
    assert not at.exception
    return at


def test_demo_page_shows_every_part() -> None:
    at = run_demo()
    assert at.title[0].value == "Demo"
    assert [m.value for m in at.metric] == ["100.0 t/h", "1,074 µm", "206.8 t/h"]
    assert at.metric[1].delta == "-12.00 µm"
    assert len(at.tabs) == 5
    assert at.error[0].value == "Feed rate must lie between 1 and 5000 t/h."
    assert at.caption[-1].value == "Model: Rosin-Rammler - King Eq. 2.2 - computed in 0.04 s"


def test_example_button_loads_values() -> None:
    at = run_demo()
    at.button(key="demo_example").click().run()
    assert at.number_input(key="demo_rate").value == 418.0
    assert at.metric[0].value == "418.0 t/h"


def test_add_to_report_and_save_case() -> None:
    at = run_demo()
    at.button(key="demo_add_report").click().run()
    assert at.session_state["report_items"][0]["inputs"][0]["value"] == 100.0
    assert at.button(key="demo_save_case").disabled
    at.text_input(key="demo_case_name").input("Base case").run()
    at.button(key="demo_save_case").click().run()
    assert not at.exception
    assert at.session_state["cases"][0]["name"] == "Base case"


def amber_card_page() -> None:
    """Runs inside AppTest: three cards, the last one amber."""
    from ui.layout import Kpi, kpi_row

    kpi_row([Kpi("Oversize", 31.17, "t/h"), Kpi("Efficiency", "83.8 %"),
             Kpi("AUF", 1.569, color="warning")])


def test_card_colour_comes_from_the_theme() -> None:
    at = AppTest.from_function(amber_card_page, default_timeout=30).run()
    assert [m.value for m in at.metric] == ["31.17 t/h", "83.8 %", ":orange[1.569]"]
