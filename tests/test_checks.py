"""Tests for models/checks.py: the status rules of the book checks."""

import re
from pathlib import Path

import pytest

from models import checks
from models.checks import EXPLAINED, FAIL, PASS, REFERENCE, Check, register, run_all


def make_check(check_id: str, value: float, book_value: float | None, expected: float = 10.0,
               note: str = "") -> Check:
    """A dummy check whose compute returns `value`."""
    return Check(id=check_id, title="Dummy", source="Test", page="none", quantity="x",
                 unit="um", book_value=book_value, expected=expected, tolerance=0.01,
                 note=note, compute=lambda: value)


@pytest.fixture
def empty_registry(monkeypatch: pytest.MonkeyPatch) -> None:
    """Run a test with an empty registry and restore the real one afterwards."""
    monkeypatch.setattr(checks, "_REGISTRY", {})


def test_registered_checks_have_unique_ids_and_none_fails() -> None:
    results = run_all()
    assert "T-2.1" in set(results["id"])
    assert results["id"].is_unique
    assert FAIL not in set(results["status"])


def test_dummy_check_passes(empty_registry: None) -> None:
    register(make_check("T-0.1", value=10.05, book_value=10.0))
    result = run_all()
    assert result.loc[0, "status"] == PASS
    assert result.loc[0, "value"] == pytest.approx(10.05)


def test_check_outside_tolerance_fails(empty_registry: None) -> None:
    register(make_check("T-0.2", value=12.0, book_value=10.0))
    assert run_all().loc[0, "status"] == FAIL


def test_check_without_book_value_is_reference(empty_registry: None) -> None:
    register(make_check("T-0.3", value=10.0, book_value=None))
    assert run_all().loc[0, "status"] == REFERENCE


def test_book_value_differs_with_note_is_explained() -> None:
    check = make_check("T-0.4", value=10.0, book_value=11.0, note="The book rounds early.")
    assert run_all([check]).loc[0, "status"] == EXPLAINED


def test_book_value_differs_without_note_fails() -> None:
    assert run_all([make_check("T-0.5", value=10.0, book_value=11.0)]).loc[0, "status"] == FAIL


def test_compute_error_is_fail_not_crash() -> None:
    broken = Check(id="T-0.6", title="Broken", source="Test", page="none", quantity="x",
                   unit="", book_value=1.0, expected=1.0, tolerance=0.01, note="",
                   compute=lambda: 1 / 0)
    row = run_all([broken]).iloc[0]
    assert row["status"] == FAIL
    assert "ZeroDivisionError" in row["error"]


def test_status_counts_has_every_status() -> None:
    results = run_all([make_check("a", 10.0, 10.0), make_check("b", 10.0, None)])
    assert checks.status_counts(results) == {PASS: 1, EXPLAINED: 0, REFERENCE: 1, FAIL: 0}


THROUGH_P11 = ("T-2.1", "EX-4.1", "EX-4.1b", "EX-4.2", "EX-4.3", "EX-4.4", "EX-4.5", "EX-10.1", "EX-10.2",
               "EX-5.2", "RG-5.1", "RG-5.2", "T-10.3", "RG-6.1", "RG-6.2", "FIG-10.1", "RG-7.1", "RG-7.2",
               "T-10.6", "RG-8.1", "RG-9.1", "EX-6.2a", "EX-6.2b", "RG-10.1")
LATER = {"P13": ("RG-7.3",), "P15": ("MB-1", "MB-2", "CAL-1"), "P18": ("EX-3.1", "EX-3.2"),
         "P19": ("EX-8.1", "EX-8.2", "RG-12.1"), "P20": ("RG-13.1",),
         "P21": ("EX-9.1a", "EX-9.1b", "EX-9.2", "EX-9.3", "RG-14.1"), "E1": ("EX-6.1",)}
PROGRESS = Path(__file__).resolve().parent.parent / "docs" / "PROGRESS.md"


def prompts_done() -> set[str]:
    """The prompts marked done in the table of docs/PROGRESS.md, e.g. {"P01", ..., "P21"}."""
    return set(re.findall(r"^\|\s*(\w+)\s*\|\s*done\s*\|", PROGRESS.read_text(encoding="utf-8"), re.MULTILINE))


def test_progress_table_is_read() -> None:
    assert {"P11", "P21"} <= prompts_done()


def test_every_check_of_the_built_prompts_is_registered_with_a_note_and_none_fails() -> None:
    done = prompts_done()
    wanted = set(THROUGH_P11).union(*(ids for prompt, ids in LATER.items() if prompt in done))
    results = run_all().set_index("id")
    assert wanted <= set(results.index), sorted(wanted - set(results.index))
    assert FAIL not in set(results["status"])
    assert results.loc[sorted(wanted), "note"].str.strip().ne("").all()


def test_report_notes_hold_the_current_checks_table() -> None:
    # docs/REPORT_NOTES.md is refreshed with .venv/Scripts/python.exe tests/make_report_notes.py
    from tests.make_report_notes import BEGIN, END, NOTES, checks_section

    text = NOTES.read_text(encoding="utf-8")
    assert text.index(BEGIN) < text.index(END)
    assert checks_section(run_all()) in text
