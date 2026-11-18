"""Tests for models/checks.py: the status rules of the book checks."""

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
