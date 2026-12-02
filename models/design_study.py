"""Design study of the cyclone battery of the grinding circuit (Prompt 26).

The grinding template of models/templates.py (King Examples 10.2-10.4) is solved for every
combination of the number of cyclones, the spigot diameter Du and the solids content the sump
sets for the cyclone feed, with a fixed feed head (King) or the head from the flow (Plitt's
pressure equation, models/cyclone.cyclone_plitt_flow). Each point is judged against "my design
limits": product P80, underflow solids by volume and circulating load. The requirements
conflict: diluting the cyclone feed makes the product finer but raises the circulating load,
the water and the flow; a bigger spigot thins the underflow but coarsens the product; more
cyclones handle the flow but cost money.
"""

import itertools
import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import pandas as pd

from models.cyclone import plitt_head_m
from models.templates import GRINDING_DEFAULTS, HEAD_MODES, solve_template
from models.validity import CL_WARN, UF_LIMIT, UF_WARN

DEFAULT_N: tuple[int, ...] = (3, 4, 5, 6)
DEFAULT_DU_M: tuple[float, ...] = (0.076, 0.085, 0.090, 0.095, 0.100)
DEFAULT_SUMP_PCT: tuple[float, ...] = (60.0, 62.0, 64.0, 66.9)
DEFAULT_P80_UM = 400.0
YES, NO, NO_RESULT = "yes", "no", "no result"
DIMENSIONS = ("Dc", "Di", "Do", "Du", "h")

MODE = "Head mode"
N = "Cyclones (-)"
DU = "Spigot Du (mm)"
SUMP = "Cyclone feed solids (% by mass)"
CL = "Circulating load (%)"
UF_MASS = "Underflow solids (% by mass)"
UF_VOL = "Underflow solids (% by volume)"
P80 = "Product P80 (um)"
WATER = "Water added (t/h)"
OF_MASS = "Overflow solids (% by mass)"
Q = "Flow per cyclone (m3/h)"
HEAD = "Feed head used (m)"
PLITT_HEAD = "Head Plitt needs (m, kP 1)"
PASSES = "Passes"
MEETS = "Meets my limits"
REASONS = "Reasons"
COLUMNS: tuple[str, ...] = (MODE, N, DU, SUMP, CL, UF_MASS, UF_VOL, P80, WATER, OF_MASS, Q, HEAD, PLITT_HEAD,
                            PASSES, MEETS, REASONS)


@dataclass(frozen=True)
class DesignLimits:
    """My design limits: the product P80 at most p80_max_um (um), the underflow at most uf_max
    solids by volume (fraction, default UF_WARN) and the circulating load at most cl_max_pct (%,
    default CL_WARN)."""

    p80_max_um: float = DEFAULT_P80_UM
    uf_max: float = UF_WARN
    cl_max_pct: float = CL_WARN

    def __post_init__(self) -> None:
        if not (self.p80_max_um > 0 and 0 < self.uf_max <= 1 and self.cl_max_pct > 0):
            raise ValueError("My design limits must be above 0: P80 in um, the underflow as a solids volume "
                             "fraction up to 1 and the circulating load in %.")


def parse_values(text: str, name: str, low: float, high: float, whole: bool = False) -> tuple[float, ...]:
    """The numbers of a list typed as text, e.g. "76, 85, 90", in the order given and without
    repeats; ValueError naming the input `name` and its range [low, high] for an empty list, a
    word, a number out of range or (whole=True) a number that is not whole."""
    parts = [part.strip() for part in str(text).replace(";", ",").split(",") if part.strip()]
    if not parts:
        raise ValueError(f"{name}: type at least one number, separated by commas.")
    values = []
    for part in parts:
        try:
            value = float(part)
        except ValueError:
            raise ValueError(f"{name}: '{part}' is not a number; type numbers separated by commas.") from None
        if not (math.isfinite(value) and low <= value <= high) or (whole and value != int(value)):
            kind = "whole numbers" if whole else "numbers"
            raise ValueError(f"{name}: {part} is outside the allowed range; use {kind} from {low:g} to {high:g}.")
        values.append(value)
    return tuple(dict.fromkeys(values))


def _settings(fresh_tph: float, n: int, du_m: float, sump_pct: float, head_mode: str, kP: float) -> dict:
    """The grinding template settings of one design point."""
    return {"feed": {"solids_tph": fresh_tph}, "sump": {"target_percent_solids": sump_pct},
            "cyclones": {"n_cyclones": n, "Du": du_m, "head_mode": head_mode, "kP": kP}}


def reasons(row: Mapping[str, Any], limits: DesignLimits = DesignLimits()) -> list[str]:
    """Why a solved design point (a row of run_grid) fails my limits; empty when it meets them. An
    underflow above UF_LIMIT also names the error level of models/validity.py."""
    found = []
    if row[P80] > limits.p80_max_um:
        found.append(f"P80 {row[P80]:.1f} um above {limits.p80_max_um:g} um")
    if row[UF_VOL] > 100.0 * limits.uf_max:
        found.append(f"underflow {row[UF_VOL]:.1f} % by volume above {100.0 * limits.uf_max:g} %")
    if row[CL] > limits.cl_max_pct:
        found.append(f"circulating load {row[CL]:.1f} % above {limits.cl_max_pct:g} %")
    if row[UF_VOL] > 100.0 * UF_LIMIT:
        found.append("error level: the underflow is denser than a random packing of equal spheres")
    return found


def run_point(fresh_tph: float, n: int, du_m: float, sump_pct: float, head_mode: str = "fixed", kP: float = 1.0,
              limits: DesignLimits = DesignLimits(), max_passes: int = 2000) -> dict[str, Any]:
    """One design point: the grinding template solved with `n` cyclones, spigot `du_m` (m) and the
    cyclone feed at `sump_pct` % solids by mass, fresh feed `fresh_tph` (t/h), head_mode "fixed"
    or "flow" with calibration factor kP. Returns one row (keys COLUMNS); a point that does not
    converge or has no answer (ValueError) gives "no result" and the reason."""
    row: dict[str, Any] = {MODE: head_mode, N: n, DU: 1000.0 * du_m, SUMP: sump_pct}
    try:
        result = solve_template("grinding", _settings(fresh_tph, n, du_m, sump_pct, head_mode, kP),
                                max_passes=max_passes)
    except ValueError as exc:
        return {**dict.fromkeys(COLUMNS, math.nan), **row, MEETS: NO_RESULT, REASONS: str(exc)}
    s = result.streams
    uf, of, cf = s["cyclone underflow"], s["cyclone overflow"], s["cyclone feed"]
    dims = [{**GRINDING_DEFAULTS["cyclones"], "Du": du_m}[name] for name in DIMENSIONS]
    used = plitt_head_m(cf, *dims, n, kP) if head_mode == "flow" else GRINDING_DEFAULTS["cyclones"]["head_m"]
    row |= {CL: 100.0 * uf.solids_tph / fresh_tph, UF_MASS: uf.percent_solids,
            UF_VOL: 100.0 * uf.solids_volume_m3_h / uf.volume_flow_m3_h, P80: of.d80,
            WATER: result.water_added_tph, OF_MASS: of.percent_solids, Q: cf.volume_flow_m3_h / n, HEAD: used,
            PLITT_HEAD: plitt_head_m(cf, *dims, n, 1.0), PASSES: result.passes}
    found = reasons(row, limits)
    return {**row, MEETS: NO if found else YES, REASONS: "; ".join(found)}


def apply_limits(grid: pd.DataFrame, limits: DesignLimits) -> pd.DataFrame:
    """A copy of a run_grid table judged again against other design limits (no new solving);
    "no result" rows keep their reason."""
    judged = grid.copy()
    solved = judged[MEETS] != NO_RESULT
    for index in judged.index[solved]:
        found = reasons(judged.loc[index], limits)
        judged.loc[index, MEETS], judged.loc[index, REASONS] = (NO if found else YES), "; ".join(found)
    return judged


def grid_points(n_values: Sequence[int], du_values_m: Sequence[float],
                sump_values_pct: Sequence[float]) -> list[tuple[int, float, float]]:
    """Every combination (cyclones, spigot Du in m, cyclone feed solids in % by mass), in that order."""
    if not (n_values and du_values_m and sump_values_pct):
        raise ValueError("The design study needs at least one value in each list.")
    return [(int(n), float(du), float(sp)) for n, du, sp in itertools.product(n_values, du_values_m, sump_values_pct)]


def grid_frame(rows: Sequence[Mapping[str, Any]]) -> pd.DataFrame:
    """The rows of run_point as a design grid table (columns COLUMNS)."""
    return pd.DataFrame(list(rows), columns=list(COLUMNS))


def run_grid(fresh_tph: float = 163.2, n_values: Sequence[int] = DEFAULT_N,
             du_values_m: Sequence[float] = DEFAULT_DU_M, sump_values_pct: Sequence[float] = DEFAULT_SUMP_PCT,
             head_mode: str = "fixed", kP: float = 1.0, limits: DesignLimits = DesignLimits(),
             max_passes: int = 2000, progress: Callable[[int, int], None] | None = None) -> pd.DataFrame:
    """Every combination of n_values (cyclones), du_values_m (spigot Du in m) and sump_values_pct
    (cyclone feed solids, % by mass), in that order, as run_point rows of a DataFrame (columns
    COLUMNS). head_mode "fixed" (King) or "flow" (Plitt's pressure equation with kP); limits: my
    design limits; progress(done, total) is called after each point."""
    if head_mode not in HEAD_MODES:
        raise ValueError(f"Head mode must be one of {', '.join(HEAD_MODES)}; got '{head_mode}'.")
    if not fresh_tph > 0:
        raise ValueError(f"The fresh feed must be above 0 t/h; got {fresh_tph}.")
    points = grid_points(n_values, du_values_m, sump_values_pct)
    rows = []
    for done, (n, du, sump_pct) in enumerate(points, start=1):
        rows.append(run_point(fresh_tph, n, du, sump_pct, head_mode, kP, limits, max_passes))
        if progress is not None:
            progress(done, len(points))
    return grid_frame(rows)
