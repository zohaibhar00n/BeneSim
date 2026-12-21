"""Tests for ui/mineral_feed.py (Prompt 29): the mineral feed editor in AppTest."""

import pytest
from streamlit.testing.v1 import AppTest

from models.mineral_feed import DESIGN_SOLIDS_TPH
from ui.inputs import FEEDS_KEY


def editor_app() -> None:
    """Runs inside AppTest: the mineral feed editor on its own, its feed kept in the session."""
    import streamlit as st

    from ui.mineral_feed import mineral_feed_editor

    st.session_state["result"] = mineral_feed_editor("t_mineral")


def run_editor() -> AppTest:
    """Run the editor once."""
    at = AppTest.from_function(editor_app, default_timeout=30).run()
    assert not at.exception
    return at


def test_editor_starts_on_the_attock_feed() -> None:
    at = run_editor()
    feed = at.session_state["result"]
    assert feed.solids_tph == pytest.approx(DESIGN_SOLIDS_TPH) and feed.percent_solids == pytest.approx(20.0)
    assert len(feed.types) == 8 and feed.grid.n == 13
    assert any("Placeholders" in info.value for info in at.info)


def test_editor_feed_rate_and_keep_in_library() -> None:
    at = run_editor()
    at.number_input(key="t_mineral_solids").set_value(50.0).run()
    assert at.session_state["result"].solids_tph == pytest.approx(50.0)
    at.button(key="t_mineral_keep").click().run()
    assert not at.exception
    from ui.inputs import stored_feeds  # noqa: F401 (the library lives in the session)
    assert "Attock placer sand" in at.session_state["feeds"]
