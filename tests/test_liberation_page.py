"""The Liberation page with the book example loaded (King Table 3.1 and Example 3.2), in AppTest,
and the liberated feed in the flowsheet builder."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from models.builder import solve_spec, stream_from_dict, stream_to_dict
from models.liberation import liberated_feed, load_table_3_1, mean_from_classes
from models.templates import template_spec

PAGE = Path(__file__).resolve().parent.parent / "app_pages" / "liberation.py"
TABLE = load_table_3_1()["fraction"].to_numpy()


@pytest.fixture
def at() -> AppTest:
    """The page with Load book example pressed."""
    app = AppTest.from_file(str(PAGE), default_timeout=60).run()
    app.button(key="liberation_example").click().run()
    assert not app.exception
    return app


def andrews_mika(app: AppTest) -> AppTest:
    """Switch the page to the Andrews-Mika diagram."""
    app.segmented_control(key="liberation_tool").set_value("andrews_mika").run()
    assert not app.exception
    return app


def report_item(app: AppTest) -> dict:
    """Press Add to report and return the item it stored."""
    app.button(key="liberation_add_report").click().run()
    return app.session_state["report_items"][-1]


def result(item: dict, name: str) -> float:
    """A result value of a report item, by name."""
    return next(r["value"] for r in item["results"] if r["name"] == name)


def test_spectrum_example_cards(at: AppTest) -> None:
    assert [(m.label, m.value) for m in at.metric] == [
        ("Mean grade", "0.2750"), ("Liberation of mineral", "36.4 %"), ("Liberation of gangue", "27.6 %"),
        ("Locked particles", "70.0 %")]
    assert not at.error and not at.warning


def test_spectrum_report_holds_the_means_and_two_charts(at: AppTest) -> None:
    item = report_item(at)
    assert item["title"] == "Liberation" and item["check_ids"] == ["EX-3.1"]
    assert result(item, "Mean grade, class midpoints (Eq. 3.12)") == pytest.approx(0.285, abs=0.0005)
    assert result(item, "Mean grade, Simpson's rule (Eq. 3.13)") == pytest.approx(0.281, abs=0.0005)
    histogram, cumulative = item["charts"]
    assert histogram["kind"] == "bar" and len(histogram["series"][0]["x"]) == 12
    assert cumulative["x_title"] == "Grade (-)"


def test_beta_spectrum(at: AppTest) -> None:
    at.segmented_control(key="liberation_source").set_value("beta").run()
    item = report_item(at)
    assert (result(item, "Beta parameter a"), result(item, "Beta parameter b")) == pytest.approx((4.4375, 13.3125))
    assert len(item["charts"][1]["series"]) == 2
    at.number_input(key="liberation_sd").set_value(0.45).run()
    assert not at.exception and "variance" in at.error[0].value


def test_use_as_feed_stores_the_grade_classes(at: AppTest) -> None:
    at.button(key="liberation_use_feed").click().run()
    stream = at.session_state["feeds"]["Liberated feed"]["stream"]
    assert len(stream.types) == 12 and stream.solids_tph == pytest.approx(100.0)
    assert stream.assay("grade") == pytest.approx(mean_from_classes(TABLE))


def test_andrews_mika_example(at: AppTest) -> None:
    andrews_mika(at)
    assert [m.value for m in at.metric] == ["1.158", "-0.1396", "39.7 %", "38.2 %", "0.5040"]
    item = report_item(at)
    assert item["check_ids"] == ["EX-3.2"] and len(item["charts"]) == 2
    assert result(item, "Mean grade of the locked progeny gM") == pytest.approx(0.484, abs=0.002)
    region = item["charts"][0]
    assert region["log_x"] and region["x_title"] == "Progeny size (µm)"


def test_andrews_mika_default_form_and_bad_input(at: AppTest) -> None:
    andrews_mika(at)
    at.toggle(key="liberation_as_in_example").set_value(False).run()
    assert result(report_item(at), "Liberated gangue L0") == pytest.approx(0.3896, abs=0.0001)
    at.number_input(key="liberation_dp").set_value(5000.0).run()
    assert not at.exception and "below the parent size" in at.error[0].value


def test_builder_lists_and_reads_the_liberated_feed() -> None:
    def script() -> None:
        import streamlit as st

        from models.liberation import liberated_feed, load_table_3_1
        from ui.flowsheet_builder import LIBERATED, SOURCES, example_feed, feed_stream
        from ui.inputs import LIBERATED_FEED, keep_feed

        base = example_feed()
        keep_feed(LIBERATED_FEED, liberated_feed(base.grid, base.fractions, load_table_3_1()["fraction"],
                                                 7.5, 2.65, "galena", 100.0, 60.0), "test")
        st.session_state["found"] = (LIBERATED in SOURCES, feed_stream(LIBERATED, "Fresh feed", {}, None))

    app = AppTest.from_function(script).run()
    listed, data = app.session_state["found"]
    assert listed and len(stream_from_dict(data).types) == 12


def test_liberated_feed_solves_in_a_template() -> None:
    spec = template_spec("fig_10_1")
    base = stream_from_dict(spec["feeds"][0]["stream"])
    feed = liberated_feed(base.grid, base.fractions, TABLE, 7.5, 2.65, "galena", base.solids_tph,
                          base.percent_solids)
    spec["feeds"][0]["stream"] = stream_to_dict(feed)
    result = solve_spec(spec)
    products = [result.streams[name] for name in result.products]
    assert sum(p.solids_tph for p in products) == pytest.approx(feed.solids_tph, rel=1e-9)
    for product in products:  # the splitters act on size only, so every grade class splits alike
        assert product.assay("grade") == pytest.approx(feed.assay("grade"), rel=1e-9)
