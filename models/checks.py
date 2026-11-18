"""Book checks: BeneSim's values compared with King's worked examples.

Each tool registers its checks here. run_all() computes every check and gives it a
status:
- Pass: within tolerance of the expected value and of the book value.
- Differs, explained: within tolerance of the expected value; the book value differs
  and the note explains why.
- Reference: there is no book value; within tolerance of the expected value (a
  reference value computed for this project).
- Fail: anything else, including a calculation error.
Tolerances are relative (0.005 = 0.5 %).
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass

import pandas as pd

from models.sizes import TABLE_2_1, fit_model, read_size_csv

PASS = "Pass"
EXPLAINED = "Differs, explained"
REFERENCE = "Reference"
FAIL = "Fail"
STATUSES: tuple[str, ...] = (PASS, EXPLAINED, REFERENCE, FAIL)

COLUMNS: list[str] = [
    "id", "title", "source", "page", "quantity", "unit", "book_value", "expected", "value",
    "diff_expected", "diff_book", "tolerance", "status", "note", "error",
]


@dataclass(frozen=True)
class Check:
    """One comparison of a BeneSim result with a value from King (2012).

    expected is the value BeneSim must reproduce; book_value is the value printed in the
    book (None when the book prints none); tolerance is relative; compute returns
    BeneSim's value in `unit`.
    """

    id: str
    title: str
    source: str
    page: str
    quantity: str
    unit: str
    book_value: float | None
    expected: float
    tolerance: float
    note: str
    compute: Callable[[], float]


_REGISTRY: dict[str, Check] = {}


def register(check: Check) -> Check:
    """Add a check (a check with the same id is replaced) and return it."""
    if check.tolerance < 0:
        raise ValueError(f"Check {check.id}: tolerance must be 0 or more, got {check.tolerance}.")
    _REGISTRY[check.id] = check
    return check


def registered() -> list[Check]:
    """Return the registered checks in the order they were added."""
    return list(_REGISTRY.values())


def rel_diff(value: float, reference: float) -> float:
    """Relative difference |value - reference| / |reference| (absolute when reference is 0)."""
    gap = abs(value - reference)
    return gap / abs(reference) if reference != 0 else gap


def status_of(check: Check, value: float) -> str:
    """Return the status of `check` for BeneSim's `value` (see the module docstring)."""
    if rel_diff(value, check.expected) > check.tolerance:
        return FAIL
    if check.book_value is None:
        return REFERENCE
    if rel_diff(value, check.book_value) <= check.tolerance:
        return PASS
    return EXPLAINED if check.note.strip() else FAIL


def _evaluate(check: Check) -> dict[str, object]:
    """Compute one check and describe the result as a table row."""
    row: dict[str, object] = {name: getattr(check, name) for name in COLUMNS if hasattr(check, name)}
    try:
        value = float(check.compute())
    except Exception as exc:  # a broken model must show as Fail, not stop the whole table
        return {**row, "value": None, "status": FAIL, "error": f"{type(exc).__name__}: {exc}"}
    book = check.book_value
    return {**row, "value": value, "diff_expected": rel_diff(value, check.expected),
            "diff_book": None if book is None else rel_diff(value, book),
            "status": status_of(check, value), "error": ""}


def run_all(checks: Iterable[Check] | None = None) -> pd.DataFrame:
    """Compute every check (default: all registered) and return one row per check."""
    rows = [_evaluate(c) for c in (registered() if checks is None else checks)]
    return pd.DataFrame(rows, columns=COLUMNS)


def status_counts(results: pd.DataFrame) -> dict[str, int]:
    """Count the checks in each status, in the order Pass, Differs explained, Reference, Fail."""
    counts = results["status"].value_counts() if len(results) else pd.Series(dtype=int)
    return {status: int(counts.get(status, 0)) for status in STATUSES}


# ---- Registered book checks, one block per tool -------------------------------------


def _rosin_rammler_d632_table_2_1() -> float:
    """Rosin-Rammler D632 fitted to King Table 2.1, in mm."""
    return fit_model(*read_size_csv(TABLE_2_1), "rosin_rammler").params["D632"] / 1000.0


register(Check(
    id="T-2.1", title="Rosin-Rammler fit of a sieve analysis", source="King Table 2.1", page="",
    quantity="Rosin-Rammler D632", unit="mm", book_value=None, expected=1.074, tolerance=0.005,
    note="The book prints the data only; the expected value was computed for this project.",
    compute=_rosin_rammler_d632_table_2_1,
))
