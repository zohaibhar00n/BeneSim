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

from models.screen import TABLE_10_1, screen_karra
from models.settling import (size_for_velocity, sphericity, terminal_velocity,
                             terminal_velocity_nonspherical, volume_diameter)
from models.sizes import TABLE_2_1, SizeGrid, fit_model, read_size_csv
from models.stream import Stream
from models.units import FOOT_M, INCH_MM, LB_FT3_KG_M3, SHORT_TON_T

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


# Settling velocity, King Sec. 4.5: glass (2820 kg/m3) in a fluid of 982 kg/m3 and
# 0.0013 Pa s. The models work in SI; the checks show mm/s and um.
_GLASS, _RHO_F, _MU = 2820.0, 982.0, 0.0013


def _example_4_1(method: str, as_printed: bool = False) -> float:
    """Terminal velocity of the 0.1 mm glass sphere of King Example 4.1, in mm/s."""
    return terminal_velocity(1e-4, _GLASS, _RHO_F, _MU, method, as_printed)["vT"] * 1e3


def _example_4_2() -> float:
    """Size of the glass sphere that settles at 7.4 mm/s (King Example 4.2), in um."""
    return size_for_velocity(7.4e-3, _GLASS, _RHO_F, _MU, "eq494")["dp"] * 1e6


def _example_4_4() -> float:
    """Terminal velocity of the 0.1 mm glass cube of King Example 4.4, in mm/s."""
    vp, ap = 1e-12, 6e-8
    de, psi = volume_diameter(vp), sphericity(vp, ap)
    return terminal_velocity_nonspherical(de, psi, _GLASS, _RHO_F, _MU)["vT"] * 1e3


_ARCHIMEDES_NOTE = (
    "BeneSim uses the Archimedes number Ar = 0.75*Phi1 in Karamanev's Eq. 4.93. The book "
    "prints Phi1 in its place; as printed the equation does not reduce to Stokes' law "
    "(CD*Rep tends to 20.8, not 24) and gives velocities up to 15 % too high, so the "
    "book's 7.89 mm/s is higher.")

register(Check(
    id="EX-4.1", title="Terminal velocity, Karamanev as printed", source="King Example 4.1",
    page="", quantity="Terminal velocity of a 0.1 mm glass sphere", unit="mm/s",
    book_value=7.89, expected=7.89, tolerance=0.005,
    note="Uses Eq. 4.93 as the book prints it (Phi1 in place of Ar), only to reproduce the "
         "book; BeneSim's default form is check EX-4.1b.",
    compute=lambda: _example_4_1("karamanev", as_printed=True),
))
register(Check(
    id="EX-4.1b", title="Terminal velocity, Karamanev with the Archimedes number",
    source="King Example 4.1", page="", quantity="Terminal velocity of a 0.1 mm glass sphere",
    unit="mm/s", book_value=7.89, expected=6.96, tolerance=0.005, note=_ARCHIMEDES_NOTE,
    compute=lambda: _example_4_1("karamanev"),
))
register(Check(
    id="EX-4.2", title="Size from terminal velocity (route 2)", source="King Example 4.2",
    page="", quantity="Size of a glass sphere settling at 7.4 mm/s", unit="um",
    book_value=104.0, expected=103.5, tolerance=0.005,
    note="Route 2: Phi2 = VT*^3, CD from Eq. 4.94, Rep = CD*Phi2. Concha-Almendra "
         "(Eq. 4.109) gives 104.0 um.",
    compute=_example_4_2,
))
register(Check(
    id="EX-4.3", title="Terminal velocity, Stokes' law", source="King Example 4.3", page="",
    quantity="Terminal velocity of a 0.1 mm glass sphere", unit="mm/s", book_value=7.71,
    expected=7.71, tolerance=0.005,
    note="Stokes' law, Eq. 4.113; Rep = 0.582 is below 1, so the law applies.",
    compute=lambda: _example_4_1("stokes"),
))
register(Check(
    id="EX-4.4", title="Terminal velocity of a cube, Concha-Barrientos", source="King Example 4.4",
    page="", quantity="Terminal velocity of a glass cube of side 0.1 mm", unit="mm/s",
    book_value=8.57, expected=8.69, tolerance=0.005,
    note="The book prints 8.57e-3 m/s, which does not follow from its own VT* of 0.273 "
         "(that gives 8.70e-3 m/s). BeneSim gets VT* = 0.272 and 8.69e-3 m/s.",
    compute=_example_4_4,
))


# Vibrating screen, King Sec. 4.2 (Karra model): King Example 10.1.


def _example_10_1_oversize() -> float:
    """Oversize of the screen of King Example 10.1 (simulator width 0.8 ft), in short t/h."""
    meshes, passing = read_size_csv(TABLE_10_1, "feed")
    feed = Stream.from_passing(SizeGrid(tuple(meshes)), passing, 99.4 * SHORT_TON_T, 100.0, 2.65)
    oversize, _, _ = screen_karra(feed, 1.25 * INCH_MM, 0.5 * INCH_MM, 20.0, 16 * FOOT_M,
                                  0.8 * FOOT_M, 110 * LB_FT3_KG_M3)
    return oversize.solids_tph / SHORT_TON_T


register(Check(
    id="EX-10.1", title="Vibrating screen, Karra model", source="King Example 10.1", page="",
    quantity="Oversize of a dry woven-wire screen fed 99.4 short t/h", unit="short t/h",
    book_value=31.3, expected=31.2, tolerance=0.01,
    note="Fig. 10.5 (the simulator form) gives the width as 0.8 ft, the text 0.88 ft; 0.8 ft "
         "reproduces the book (oversize 31.3, undersize 68.1 short t/h, AUF 1.58). With "
         "0.88 ft the oversize is 30.6 short t/h and the AUF 1.44.",
    compute=_example_10_1_oversize,
))
