"""Every page runs without an exception (streamlit.testing AppTest): on its own, inside the app,
with its book example loaded (every tool of a page with several), and with the demo project."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from models.validity import UF_LIMIT_MESSAGE
from ui.about import APP_HEADLINE
from ui.registry import existing_pages, tools

ROOT = Path(__file__).resolve().parent.parent
PAGE_FILES = sorted((ROOT / "app_pages").glob("*.py"))
TIMEOUT = 60
# Pages with several tools: page file name -> (key of the tool control, its values).
TOOLS: dict[str, tuple[str, tuple[str, ...]]] = {
    "dewatering": ("tool", ("thickener", "filter")),
    "flotation": ("tool", ("batch", "bank")),
    "froth": ("tool", ("rise", "capture", "froth")),
    "grinding": ("tool", ("power", "product", "bond")),
    "hydrocyclone": ("mode", ("plitt", "simple")),
    "liberation": ("tool", ("spectrum", "andrews_mika")),
    "magnetic": ("tool", ("force", "circuit", "drum", "whims")),
    "mass_balance": ("mode", ("flows", "node", "cyclone")),
    "sensitivity": ("mode", ("sweep", "map", "tornado", "goal")),
}


def example_cases() -> list[tuple[str, str | None]]:
    """(page file name, tool) for every tool page and each of its tools; tool pages have a Load
    book example button."""
    return [(p.path.stem, tool) for p in tools() for tool in TOOLS.get(p.path.stem, ("", (None,)))[1]]


def press_example(at: AppTest, stem: str) -> None:
    """Press the page's example button (the Load demo survey button where the tool has that one)."""
    buttons = [b for b in at.button if b.key in (f"{stem}_example", f"{stem}_demo")]
    assert buttons, f"{stem}: no Load book example button"
    buttons[0].click().run()


def test_app_runs() -> None:
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=TIMEOUT).run()
    assert not at.exception
    assert at.title[0].value == APP_HEADLINE  # P25: Home opens with the hero headline
    assert [m.label for m in at.metric] == ["Tools", "Equations", "King chapters", "Checks failing"]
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


@pytest.mark.parametrize(("stem", "tool"), example_cases(), ids=lambda v: str(v))
def test_page_runs_with_its_book_example(stem: str, tool: str | None) -> None:
    # The session state the button sets is written by its callback; the tool is chosen before
    # and after, as one example button may load the example of another tool of the page.
    at = AppTest.from_file(str(ROOT / "app_pages" / f"{stem}.py"), default_timeout=TIMEOUT)
    control = f"{stem}_{TOOLS[stem][0]}" if tool else ""
    if tool:
        at.session_state[control] = tool
    at.run()
    press_example(at, stem)
    if tool:
        at.session_state[control] = tool
        at.run()
    run = [b for b in at.button if b.key == f"{stem}_run"]
    if run:  # slow work waits for its Run button
        run[0].click().run()
    assert not at.exception
    # P26: a validity error (the grinding template's underflow is 66.7 % solids by volume) is an
    # intended result message, not a failure of the page
    errors = [e.value for e in at.error if UF_LIMIT_MESSAGE not in e.value]
    assert not errors, errors
    assert at.metric, "no result cards"


def test_book_checks_page_runs_all_checks() -> None:
    at = AppTest.from_file(str(ROOT / "app_pages" / "book_checks.py"), default_timeout=TIMEOUT).run()
    at.button(key="book_checks_run").click().run()
    assert not at.exception and not at.error
    assert [m.label for m in at.metric] == ["Pass", "Differs explained", "Reference", "Fail"]  # P25: status cards
    assert at.metric[3].value == "0"


@pytest.mark.parametrize("page", existing_pages(), ids=lambda p: p.title)
def test_demo_project_and_reset_from_every_page(page) -> None:
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=TIMEOUT).run()
    at.switch_page(page.file).run()
    at.button(key="project_demo").click().run()
    assert not at.exception
    assert at.session_state["project_name"] == "BeneSim demo project"
    assert at.title[0].value == (APP_HEADLINE if page.default else page.title)
    at.button(key="app_reset_all").click().run()
    assert at.button(key="app_reset_yes").label == "Reset all"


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
