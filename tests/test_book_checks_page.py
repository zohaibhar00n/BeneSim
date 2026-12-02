"""The Book checks page, the Home tour and figures, and the Help corrections, in AppTest."""

import io
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from models.checks import FAIL, PASS, registered, run_all, status_counts
from ui import layout
from ui.export import build_workbook
from ui.registry import PAGES, chapters_covered, equations_implemented, tool_of_check, tools

ROOT = Path(__file__).resolve().parent.parent
TIMEOUT = 60


@pytest.fixture(scope="module")
def page() -> AppTest:
    """The Book checks page after Run all checks."""
    at = AppTest.from_file(str(ROOT / "app_pages" / "book_checks.py"), default_timeout=TIMEOUT).run()
    at.button(key="book_checks_run").click().run()
    return at


def test_every_check_belongs_to_a_tool() -> None:
    assert [c.id for c in registered() if not tool_of_check(c.id)] == []
    assert tool_of_check("EX-10.2") == "Hydrocyclone"
    assert tool_of_check("RG-14.1") == "Bubbles and froth"
    assert tool_of_check("no such check") == ""


def test_book_checks_page_is_registered() -> None:
    info = next(p for p in PAGES if p.file == "app_pages/book_checks.py")
    assert (info.title, info.section, info.icon, info.tool) == ("Book checks", "Evidence", ":material/verified:",
                                                                 False)


def test_page_before_the_run_shows_an_empty_state() -> None:
    at = AppTest.from_file(str(ROOT / "app_pages" / "book_checks.py"), default_timeout=TIMEOUT).run()
    assert not at.exception
    assert at.title[0].value == "Book checks"
    assert not at.metric
    assert "Every comparison between BeneSim and King's printed results" in at.markdown[0].value


def test_cards_and_table(page: AppTest) -> None:
    counts = status_counts(run_all())
    assert [m.value for m in page.metric] == [str(n) for n in counts.values()]  # P25: one card per status
    table = page.dataframe[0].value
    assert list(table.columns) == ["ID", "Tool", "Source in King", "Quantity", "Unit", "Book value",
                                   "BeneSim value", "Difference", "Status"]
    assert len(table) == len(registered())
    row = table.set_index("ID").loc["EX-4.4"]
    assert (row["Tool"], row["Book value"], row["Status"]) == ("Settling velocity", 8.57, "Differs, explained")
    assert row["Difference"] == pytest.approx(abs(8.69 - 8.57) / 8.57, rel=0.01)


def test_status_words_are_coloured(page: AppTest) -> None:
    styler = page.dataframe[0].proto.arrow_data  # the Styler's CSS travels with the table
    assert styler.styler.styles  # some cells carry a colour
    assert "font-weight: 600" in styler.styler.styles


def test_filters_by_tool_and_status(page: AppTest) -> None:
    page.pills(key="book_checks_tools").set_value(["Settling velocity"]).run()  # P25: filters are pills
    page.pills(key="book_checks_statuses").set_value([PASS]).run()
    table = page.dataframe[0].value
    assert set(table["ID"]) == {"EX-4.1", "EX-4.2", "EX-4.3"}
    assert "Showing 3 of" in " ".join(c.value for c in page.caption)
    page.pills(key="book_checks_tools").set_value([]).run()
    page.pills(key="book_checks_statuses").set_value([]).run()


def test_a_chosen_row_shows_its_note(page: AppTest) -> None:
    ids = list(page.dataframe[0].value["ID"])
    page.session_state["book_checks_table"] = {"selection": {"rows": [ids.index("EX-6.2b")], "columns": [],
                                                             "cells": []}}
    page.run()
    text = " ".join(m.value for m in page.markdown)
    assert "EX-6.2b: Differs, explained" in text
    assert "area instead of the area squared" in text


def test_excel_holds_the_notes(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: list[dict[str, pd.DataFrame]] = []
    monkeypatch.setattr(layout, "excel_download", lambda sheets, *args, **kwargs: captured.append(dict(sheets)))
    at = AppTest.from_file(str(ROOT / "app_pages" / "book_checks.py"), default_timeout=TIMEOUT).run()
    at.button(key="book_checks_run").click().run()
    workbook = build_workbook(captured[-1], "Book checks")
    sheet = pd.read_excel(io.BytesIO(workbook), sheet_name="Book checks", header=None)
    text = sheet.astype(str).to_string()
    assert "Note" in text and "Expected value" in text
    assert "misprinted" in text  # the note of EX-6.2a
    assert len(captured[-1]["Book checks"]) == len(registered())


def test_home_figures_come_from_the_code() -> None:
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=TIMEOUT).run()
    counts = status_counts(run_all())
    values = {m.label: m.value for m in at.metric}
    # P25: the hero numbers; failing checks instead of "passed", which read as 26 failures
    assert values == {"Tools": str(len(tools())),
                      "Equations": str(equations_implemented()),
                      "King chapters": str(chapters_covered()),
                      "Checks failing": f"{counts[FAIL]} of {sum(counts.values())}"}


def test_equations_are_counted_from_docstrings_only(tmp_path: Path) -> None:
    (tmp_path / "m.py").write_text('"""King Eq. 2.1."""\n\n\ndef f() -> None:\n    """Eqs. 3.1-3.4."""\n'
                                   '    note = "Eq. 9.9 in a string, not a docstring"\n# Eq. 8.8 in a comment\n')
    assert equations_implemented(tmp_path) == 3


def test_tour_has_five_steps_with_links() -> None:
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=TIMEOUT).run()
    at.button(key="home_tour").click().run()
    assert not at.exception
    labels = [link.proto.label for link in at.get("page_link")]
    assert labels[-5:] == ["Open Home", "Open Hydrocyclone", "Open Flowsheet studio", "Open Book checks",
                           "Open Report"]


def test_help_lists_the_corrections_to_the_book() -> None:
    at = AppTest.from_file(str(ROOT / "app_pages" / "help.py"), default_timeout=TIMEOUT).run()
    assert not at.exception
    assert ":material/edit_note: Corrections to the printed book" in [t.label for t in at.tabs]
    lines = [m.value for m in at.markdown if m.value.startswith("- **")]
    places = [line.split("**")[1] for line in lines]
    assert places == ["Eq. 4.93", "Example 4.4", "Example 10.1", "Cone crusher", "Eq. 5.69", "Eq. 6.28",
                      "Example 6.2", "Example 3.2", "Example 9.1", "Example 9.2"]
    text = " ".join(lines)
    for words in ("0.75*Phi1", "8.57", "8.69", "0.8 ft", "0.88 ft", ">= d2", "1/3", "upside down", "square",
                  "delta", "stops after one step", "0.28"):
        assert words in text, words


def book_badges(at: AppTest) -> list[str]:
    """The texts of the "Matches King", "Differs from King" and "explained difference" badges on a page."""
    words = ("atches King", "Differs from King", "explained difference")
    return [m.value for m in at.markdown if any(w in m.value for w in words)]


def test_book_badge_shows_while_the_example_is_loaded() -> None:
    at = AppTest.from_file(str(ROOT / "app_pages" / "hydrocyclone.py"), default_timeout=TIMEOUT).run()
    assert book_badges(at) == []  # not before the button is pressed
    at.button(key="hydrocyclone_example").click().run()
    # P25: an explained difference is a blue info badge that points to the Book check tab
    assert book_badges(at) == [
        ":blue-badge[:material/info: Example 10.2: explained difference of 1.4 % - see Book check]"]
    at.number_input(key="hydrocyclone_Dc").set_value(0.5).run()
    assert book_badges(at) == []


def test_book_badge_of_a_passing_example() -> None:
    at = AppTest.from_file(str(ROOT / "app_pages" / "screen.py"), default_timeout=TIMEOUT).run()
    at.button(key="screen_example").click().run()
    assert book_badges(at) == [":green-badge[:material/check_circle: Matches King Example 10.1 within 1.0 %]"]


def test_help_says_how_beneSim_was_made() -> None:
    """P26: the About box names the AI coding assistant, the book and how results were checked."""
    at = AppTest.from_file(str(ROOT / "app_pages" / "help.py"), default_timeout=TIMEOUT).run()
    assert not at.exception
    credit = ("Developed by Zohaib, 2023-MIN-06 with the help of an AI coding assistant; models from King (2012); "
              "results checked against the book or by tests.")
    assert credit in [m.value for m in at.markdown]
