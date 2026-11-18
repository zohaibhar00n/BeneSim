"""Tests for ui/inputs.py: pasted data, editor tables and the feed editor in AppTest."""

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from models.sizes import SizeGrid
from models.stream import Stream
from ui.inputs import (MESH, OWN_DATA, VALUE, FeedSpec, UnitField, book_feeds, parse_pasted,
                       read_rows)


def test_parse_pasted_excel_columns_with_heading() -> None:
    table = parse_pasted("Mesh (um)\tPassing (%)\n1,180\t65.8\n850\t55.0\t\n\n600\t45.1\n")
    np.testing.assert_allclose(table[MESH], [1180.0, 850.0, 600.0])
    np.testing.assert_allclose(table[VALUE], [65.8, 55.0, 45.1])


def test_parse_pasted_other_separators_and_pan() -> None:
    table = parse_pasted("1000;0\n500;30\npan;20")
    assert np.isnan(table[MESH].iloc[-1]) and table[VALUE].iloc[-1] == 20.0
    assert parse_pasted("1000, 100\n500, 40")[VALUE].tolist() == [100.0, 40.0]
    assert parse_pasted("1000 100\n500 40")[MESH].tolist() == [1000.0, 500.0]


@pytest.mark.parametrize("text", ["1000\t100\t5\n500\t40\t2", "1000\t100\n500\tforty", "", "a\tb"])
def test_parse_pasted_rejects_bad_text(text: str) -> None:
    with pytest.raises(ValueError):
        parse_pasted(text)


def test_read_rows_passing_sorts_and_skips_empty_rows() -> None:
    table = pd.DataFrame({MESH: [500.0, np.nan, 1000.0], VALUE: [40.0, np.nan, 100.0]})
    meshes, passing = read_rows(table, retained=False)
    np.testing.assert_allclose(meshes, [1000.0, 500.0])
    np.testing.assert_allclose(passing, [100.0, 40.0])


def test_read_rows_mass_retained_with_pan() -> None:
    table = pd.DataFrame({MESH: [1000.0, 500.0, np.nan], VALUE: [0.0, 30.0, 20.0]})
    meshes, passing = read_rows(table, retained=True)
    np.testing.assert_allclose(meshes, [1000.0, 500.0])
    np.testing.assert_allclose(passing, [100.0, 40.0])


@pytest.mark.parametrize("retained, table", [
    (False, pd.DataFrame({MESH: [1000.0, 500.0], VALUE: [100.0, np.nan]})),
    (False, pd.DataFrame({MESH: [np.nan, 500.0], VALUE: [100.0, 40.0]})),
    (False, pd.DataFrame({MESH: [1000.0, 500.0], VALUE: [40.0, 100.0]})),
    (True, pd.DataFrame({MESH: [1000.0, np.nan, 0.0], VALUE: [5.0, 1.0, 2.0]})),
])
def test_read_rows_rejects_bad_tables(retained: bool, table: pd.DataFrame) -> None:
    with pytest.raises(ValueError):
        read_rows(table, retained)


def test_book_feeds_hold_table_2_1() -> None:
    spec = book_feeds()["King Table 2.1"]
    assert len(spec.meshes_um) == 16 and spec.passing_pct[0] == 99.5
    assert (spec.solids_tph, spec.percent_solids, spec.density_t_m3) == (100.0, 60.0, 2.65)


def editor_app() -> None:
    """Runs inside AppTest: the feed editor on its own, its Stream kept in the session."""
    import streamlit as st

    from ui.inputs import book_feeds, feed_editor, measured_points

    st.session_state["result"] = feed_editor("t_feed", book_feeds()["King Table 2.1"])
    st.session_state["points"] = measured_points("t_feed")


def run_editor() -> AppTest:
    """Run the feed editor once."""
    at = AppTest.from_function(editor_app, default_timeout=30).run()
    assert not at.exception
    return at


def test_editor_starts_on_the_default_feed() -> None:
    at = run_editor()
    stream = at.session_state["result"]
    assert stream.grid.n == 17 and stream.solids_tph == pytest.approx(100.0)
    assert stream.percent_solids == pytest.approx(60.0)
    assert len(at.session_state["points"][0]) == 16
    assert "top mesh" in at.info[0].value


def test_editor_mass_retained_gives_the_same_feed() -> None:
    at = run_editor()
    before = at.session_state["result"].passing
    at.toggle(key="t_feed_retained").set_value(True).run()
    np.testing.assert_allclose(at.session_state["result"].passing, before, atol=1e-9)


def test_editor_paste_from_excel() -> None:
    at = run_editor()
    at.text_area(key="t_feed_paste").input("Mesh\tPassing\n1000\t100\n500\t60\n250\t30").run()
    at.button(key="t_feed_paste_use").click().run()
    assert not at.exception
    assert at.selectbox(key="t_feed_source").value == OWN_DATA
    stream = at.session_state["result"]
    np.testing.assert_allclose(stream.grid.meshes, [1000.0, 500.0, 250.0])
    np.testing.assert_allclose(stream.passing, [100.0, 60.0, 30.0])


def test_editor_paste_error_is_shown() -> None:
    at = run_editor()
    at.text_area(key="t_feed_paste").input("1000\t100\n500\tabc").run()
    at.button(key="t_feed_paste_use").click().run()
    assert "Line 2" in at.error[0].value
    assert at.selectbox(key="t_feed_source").value == "King Table 2.1"


def test_editor_bad_own_data_returns_none_with_a_message() -> None:
    at = run_editor()
    at.session_state["t_feed_own"] = FeedSpec(OWN_DATA, (1000.0, 500.0), (40.0, 60.0))
    at.selectbox(key="t_feed_source").select(OWN_DATA).run()
    assert at.session_state["result"] is None
    assert "rises" in at.error[0].value


def test_editor_offers_the_stored_feed() -> None:
    at = run_editor()
    stored = Stream.from_passing(SizeGrid((1000.0, 500.0)), [100.0, 40.0], 50.0, 50.0, 3.0)
    at.session_state["feed"] = stored
    at.session_state["feed_source"] = "Test page"
    at.run()
    label = "Stored feed (Test page)"
    assert label in at.selectbox(key="t_feed_source").options
    at.selectbox(key="t_feed_source").select(label).run()
    assert at.session_state["result"] is stored


def test_book_feeds_hold_table_10_1() -> None:
    spec = book_feeds()["King Table 10.1"]
    assert spec.meshes_um[0] == 76200.0 and spec.meshes_um[-1] == 6350.0
    assert spec.passing_pct[:2] == (100.0, 95.52)
    assert spec.solids_tph == pytest.approx(99.4 * 0.90718474)
    assert spec.percent_solids == 100.0


def test_book_feeds_hold_fig_10_8() -> None:
    spec = book_feeds()["King Fig. 10.8"]
    assert len(spec.meshes_um) == 14 and spec.meshes_um[0] == 4750.0 and spec.meshes_um[-1] == 53.0
    assert spec.passing_pct[0] == 99.98 and spec.passing_pct[-1] == 17.10
    assert (spec.solids_tph, spec.percent_solids, spec.density_t_m3) == (417.96, 66.9, 3.5)


def test_unit_field_limits_in_both_systems() -> None:
    field = UnitField("t_width", "Screen width", "length", 0.05, 10.0, 0.05, "Width.")
    assert field.limits(False) == pytest.approx((0.05, 10.0, 0.05))
    low, high, step = field.limits(True)
    assert (low, high) == pytest.approx((0.05 / 0.3048, 10.0 / 0.3048)) and step == 0.2
    assert field.display(0.3048, True) == pytest.approx(1.0)


def unit_editor_app() -> None:
    """Runs inside AppTest: a unit switch and the feed editor on Table 10.1, as on the screen page."""
    import streamlit as st

    from ui.inputs import UnitField, book_feeds, feed_editor, feed_units_changed

    default = book_feeds()["King Table 10.1"]
    width = UnitField("t_width", "Screen width", "length", 0.05, 10.0, 0.05, "Width.")

    def switch() -> None:
        width.convert(st.session_state["t_imperial"])
        feed_units_changed("t_feed", default, st.session_state["t_imperial"])

    imperial = st.toggle("Imperial units", key="t_imperial", on_change=switch)
    st.session_state.setdefault("t_width", 10.0)
    st.session_state["width_m"] = width.show(imperial)
    st.session_state["result"] = feed_editor("t_feed", default, imperial=imperial, prefer_stored=True)


def run_unit_editor(stored: Stream | None = None) -> AppTest:
    """Run the unit editor app once, with a stored feed when one is given."""
    at = AppTest.from_function(unit_editor_app, default_timeout=30)
    if stored is not None:
        at.session_state["feed"] = stored
        at.session_state["feed_source"] = "Test page"
    at.run()
    assert not at.exception
    return at


def test_editor_in_imperial_units_gives_the_same_feed() -> None:
    at = run_unit_editor()
    metric = at.session_state["result"]
    at.toggle(key="t_imperial").set_value(True).run()
    stream = at.session_state["result"]
    np.testing.assert_allclose(stream.grid.meshes, metric.grid.meshes)
    np.testing.assert_allclose(stream.solids, metric.solids)
    assert at.number_input(key="t_feed_solids").label == "Solids feed rate (short t/h)"
    assert at.number_input(key="t_feed_solids").value == pytest.approx(99.4)
    assert at.number_input(key="t_feed_density").label == "Solid density (lb/ft³)"
    assert at.selectbox(key="t_feed_source").value == "King Table 10.1"


def test_unit_switch_keeps_values_within_the_limits() -> None:
    at = run_unit_editor()
    at.toggle(key="t_imperial").set_value(True).run()
    at.toggle(key="t_imperial").set_value(False).run()
    assert at.session_state["width_m"] == 10.0  # the largest width survives the round trip


def test_unit_switch_keeps_an_edited_table_as_own_data() -> None:
    at = run_unit_editor()
    at.session_state["t_feed_points"] = (np.array([76200.0, 25400.0]), np.array([100.0, 50.0]))
    at.toggle(key="t_imperial").set_value(True).run()
    assert at.selectbox(key="t_feed_source").value == OWN_DATA
    np.testing.assert_allclose(at.session_state["result"].grid.meshes, [76200.0, 25400.0])


def test_paste_in_inches() -> None:
    at = run_unit_editor()
    at.toggle(key="t_imperial").set_value(True).run()
    at.text_area(key="t_feed_paste").input("1.0\t100\n0.5\t40").run()
    at.button(key="t_feed_paste_use").click().run()
    np.testing.assert_allclose(at.session_state["result"].grid.meshes, [25400.0, 12700.0])


def test_editor_prefers_the_stored_feed() -> None:
    stored = Stream.from_passing(SizeGrid((1000.0, 500.0)), [100.0, 40.0], 50.0, 50.0, 3.0)
    at = run_unit_editor(stored)
    assert at.selectbox(key="t_feed_source").value == "Stored feed (Test page)"
    assert at.session_state["result"] is stored
