"""Every page runs without an exception (streamlit.testing AppTest)."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from ui.registry import existing_pages

ROOT = Path(__file__).resolve().parent.parent
PAGE_FILES = sorted((ROOT / "app_pages").glob("*.py"))
TIMEOUT = 60


def test_app_runs() -> None:
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=TIMEOUT).run()
    assert not at.exception
    assert at.title[0].value == "BeneSim"
    assert [m.label for m in at.metric] == [
        "Tools available", "Book checks passed", "Chapters covered", "Equations implemented"]
    assert "Report items: 0" in at.sidebar.caption[0].value


@pytest.mark.parametrize("page", PAGE_FILES, ids=lambda p: p.name)
def test_page_runs_on_its_own(page: Path) -> None:
    at = AppTest.from_file(str(page), default_timeout=TIMEOUT).run()
    assert not at.exception


@pytest.mark.parametrize("page", [p for p in existing_pages() if not p.default],
                         ids=lambda p: p.title)
def test_page_runs_inside_the_app(page) -> None:
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=TIMEOUT).run()
    at.switch_page(page.file).run()
    assert not at.exception
    assert at.title[0].value == page.title


def test_every_page_file_is_registered() -> None:
    registered = {p.path for p in existing_pages()}
    assert set(PAGE_FILES) <= registered


def test_reset_all_asks_first() -> None:
    # A click inside the dialog reruns only the dialog (a fragment) in the real app, which
    # AppTest does not simulate; reset_all itself is tested below.
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=TIMEOUT).run()
    at.session_state["report_items"] = [{"title": "x"}]
    at.button(key="app_reset_all").click().run()
    assert not at.exception
    assert at.button(key="app_reset_yes").label == "Reset all"
    assert "report_items" in at.session_state


def clear_session() -> None:
    """Runs inside AppTest: fill the session once, then reset everything."""
    import streamlit as st

    from ui.state import reset_all

    if not st.session_state.get("filled_once"):
        st.session_state.update({"report_items": [1], "cases": [2], "demo_rate": 3})
        reset_all()
        st.session_state["filled_once"] = True


def test_reset_all_clears_everything() -> None:
    at = AppTest.from_function(clear_session).run()
    for key in ("report_items", "cases", "demo_rate"):
        assert key not in at.session_state
    assert at.session_state["filled_once"]
