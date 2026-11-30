"""Dense-medium separation of coal: washability (King Sec. 2.7) and density partition
curves with short circuits and a cut point that changes with size (King Sec. 7.2).

Masses are in % of the feed, ash in %, densities as specific gravities (numerically
t/m3) and particle sizes in mm. The partition Rc is the fraction of a density class that
goes to the FLOATS (the clean coal); x = rho/rho50.
"""

from functools import cache
from typing import Any, NamedTuple

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.special import expit, ndtr

from models.sizes import DATA_DIR, ArrayLike

TABLE_10_6A = DATA_DIR / "table_10_6a_coal_size.csv"
TABLE_10_6B = DATA_DIR / "table_10_6b_coal_density.csv"
TABLE_10_6C = DATA_DIR / "table_10_6c_coal_washability.csv"
TABLE_7_5 = DATA_DIR / "table_7_5_cutpoint_by_size.csv"

# Representative sizes (mm) of the Table 10.6a size fractions, from the limits 76.2, 38.1,
# 19.05, 9.525, 0.600, 0.150 and 0.075 mm (as given in Prompt 9).
REP_SIZES_MM: tuple[float, ...] = (53.88, 26.94, 13.47, 2.391, 0.300, 0.106, 0.053)

# The partition-curve forms of King Table 7.1, by number.
FORMS: dict[int, str] = {
    1: "Normal",
    2: "Log-normal",
    3: "Logistic",
    4: "Log-logistic",
    5: "Rosin-Rammler",
    6: "Reversed Rosin-Rammler",
    7: "Exponential sum",
    8: "Arctangent",
    9: "Logistic in x to the power n",
}
LN2 = float(np.log(2.0))  # Table 7.1 prints 0.693 in forms 5 and 6; ln 2 gives Rc = 0.5 at x = 1
_LAM_LIMIT = 1e9  # largest lambda the solver looks for (Ic about 1e-9)


class CoalData(NamedTuple):
    """King Table 10.6: size fractions (10.6a), density fractions (10.6b) and the weight %
    of each density fraction in each size fraction (10.6c, density rows by size columns)."""

    sizes: pd.DataFrame
    densities: pd.DataFrame
    washability: np.ndarray
    rep_sizes_mm: np.ndarray


def load_table_10_6() -> CoalData:
    """The raw coal of King Table 10.6, read from the three data/table_10_6*.csv files."""
    sizes = pd.read_csv(TABLE_10_6A, comment="#", keep_default_na=False)
    densities = pd.read_csv(TABLE_10_6B, comment="#")
    table = pd.read_csv(TABLE_10_6C, comment="#").to_numpy(float)
    return CoalData(sizes, densities, table, np.array(REP_SIZES_MM))


def size_labels(sizes: pd.DataFrame) -> list[str]:
    """Names of the size fractions of Table 10.6a, e.g. "1.5 in x 0.75 in", "+1.5 in"."""
    labels = []
    for passed, retained in zip(sizes["passed"], sizes["retained"]):
        labels.append(f"+{retained}" if not passed else f"-{passed}" if not retained
                      else f"{passed} x {retained}")
    return labels


def density_labels(densities: pd.DataFrame) -> list[str]:
    """Names of the density fractions of Table 10.6b, e.g. "1.30-1.35", "-1.30", "+2.17"."""
    labels = []
    for sink, flt in zip(densities["sg_sink"], densities["sg_float"]):
        labels.append(f"-{flt:.2f}" if np.isnan(sink) else f"+{sink:.2f}" if np.isnan(flt)
                      else f"{sink:.2f}-{flt:.2f}")
    return labels


def cut_point_constants() -> dict[str, tuple[float, float, float]]:
    """a, b and c of the cut point by size for each separator, King Table 7.5."""
    return dict(_table_7_5())


@cache
def _table_7_5() -> tuple[tuple[str, tuple[float, float, float]], ...]:
    """King Table 7.5, read once from data/table_7_5_cutpoint_by_size.csv."""
    table = pd.read_csv(TABLE_7_5, comment="#")
    return tuple((row.unit, (float(row.a), float(row.b), float(row.c))) for row in table.itertuples())


def _as_table(table: ArrayLike, n_sizes: int) -> np.ndarray:
    """The washability table as a 2-D array with one column per size fraction."""
    values = np.asarray(table, dtype=float)
    if values.ndim != 2 or values.shape[1] != n_sizes:
        raise ValueError(f"The washability table needs one column per size fraction ({n_sizes}), "
                         f"but has shape {values.shape}.")
    if np.any(values < 0):
        raise ValueError("The washability table must not hold negative weight %.")
    return values


def composite_washability(size_weights: ArrayLike, table: ArrayLike) -> np.ndarray:
    """Mass % of each density fraction in the whole coal (King Sec. 2.7):
    sum over sizes s of (size weight_s/100 * washability_js).

    size_weights: weight % of each size fraction; table: weight % of each density fraction
    (rows) in each size fraction (columns).
    """
    weights = np.asarray(size_weights, dtype=float)
    if np.any(weights < 0):
        raise ValueError("The size weights (%) must be 0 or more.")
    return _as_table(table, len(weights)) @ weights / 100.0


def washability_curves(mass_pct: ArrayLike, ash_pct: ArrayLike) -> pd.DataFrame:
    """Cumulative floats and sinks for each density fraction (King Sec. 2.7).

    mass_pct: mass % of each density fraction, light to heavy; ash_pct: ash % of each.
    Floats up to fraction n: yield = sum of mass 1..n, ash = sum(mass*ash)/yield. Sinks
    from fraction n: the same over fractions n..last (from the heavy end).
    """
    mass, ash = np.asarray(mass_pct, dtype=float), np.asarray(ash_pct, dtype=float)
    if mass.shape != ash.shape or mass.ndim != 1 or len(mass) == 0:
        raise ValueError("mass_pct and ash_pct need one value for each density fraction.")
    if np.any(mass < 0) or np.any((ash < 0) | (ash > 100)):
        raise ValueError("The mass % must be 0 or more and the ash % between 0 and 100.")
    floats_yield, floats_ashmass = np.cumsum(mass), np.cumsum(mass * ash)
    sinks_yield, sinks_ashmass = np.cumsum(mass[::-1])[::-1], np.cumsum((mass * ash)[::-1])[::-1]
    with np.errstate(invalid="ignore", divide="ignore"):
        return pd.DataFrame({"mass_pct": mass, "ash_pct": ash,
                             "floats_yield": floats_yield, "floats_ash": floats_ashmass / floats_yield,
                             "sinks_yield": sinks_yield, "sinks_ash": sinks_ashmass / sinks_yield})


def yield_at_ash(curves: pd.DataFrame, ash: float) -> float:
    """Cumulative floats yield (%) at a clean-coal ash (%), by linear interpolation between
    the cumulative floats points of washability_curves (King Sec. 2.7)."""
    points = curves[curves["floats_yield"] > 0]
    ashes, yields = points["floats_ash"].to_numpy(), points["floats_yield"].to_numpy()
    if np.any(np.diff(ashes) < 0):
        raise ValueError("The cumulative floats ash must rise from light to heavy fractions.")
    if not ashes[0] <= ash <= ashes[-1]:
        raise ValueError(f"The ash ({ash:.4g} %) must lie between {ashes[0]:.4g} % and "
                         f"{ashes[-1]:.4g} %, the ash of the lightest floats and of the whole coal.")
    return float(np.interp(ash, ashes, yields))


def imperfection(epm: float, rho50: float) -> float:
    """Imperfection Ic = EPM/rho50, King Eq. 7.8, with EPM = (rho25 - rho75)/2.

    epm: Ecart probable moyen (t/m3); rho50: cut density (t/m3).
    """
    if not epm > 0 or not rho50 > 0:
        raise ValueError(f"The EPM ({epm} t/m3) and the cut density ({rho50} t/m3) must be above 0.")
    return epm / rho50


def _solve_lam(gap: Any, low: float) -> float:
    """lambda from 0 = gap(lambda), with gap falling from positive (low) to negative."""
    if gap(low) <= 0:
        raise ValueError("The imperfection Ic is too large for this curve form; choose a smaller Ic.")
    return float(brentq(gap, low, _LAM_LIMIT, xtol=1e-12, rtol=1e-12))


def lam_for(form: int, Ic: float, n: float = 2.0) -> float:
    """Sharpness lambda of curve `form` (1 to 9) for the imperfection Ic, King Table 7.1
    (Ic = EPM/rho50, Eq. 7.8). n is the power of form 9 (default 2).

    Forms 5, 6, 7 and 9 solve their Table 7.1 relation for lambda.
    """
    _check_form(form, Ic, n)
    if form in (1, 2):
        return 0.674 / (Ic if form == 1 else np.arcsinh(Ic))
    if form in (3, 4):
        return 1.099 / (Ic if form == 3 else np.arcsinh(Ic))
    if form == 8:
        return 1.0 / Ic
    if form == 5:
        return _solve_lam(lambda lam: 2.0 ** (1 / lam) - 0.415 ** (1 / lam) - 2 * Ic, 1e-2)
    if form == 6:
        return _solve_lam(lambda lam: 2.411 ** (1 / lam) - 0.5 ** (1 / lam) - 2 * Ic, 1e-2)
    if form == 7:  # ln((9e^lam - 6)/(e^lam + 2)), written without overflow for large lambda
        return _solve_lam(lambda lam: (np.log(9 - 6 * np.exp(-lam)) - np.log1p(2 * np.exp(-lam)))
                          / (2 * lam) - Ic, 1e-6)
    return _solve_lam(lambda lam: (1 + 1.099 / lam) ** (1 / n) - (1 - 1.099 / lam) ** (1 / n) - 2 * Ic,
                      1.099)


def _check_form(form: int, Ic: float, n: float) -> None:
    """Raise ValueError for a form outside 1 to 9, Ic not above 0 or n not above 0."""
    if form not in FORMS:
        raise ValueError(f"The curve form must be 1 to 9, got {form}.")
    if not Ic > 0:
        raise ValueError(f"The imperfection Ic must be above 0, got {Ic}.")
    if not n > 0:
        raise ValueError(f"The power n of form 9 must be above 0, got {n}.")


def partition(x: ArrayLike | float, form: int, Ic: float, n: float = 2.0) -> np.ndarray:
    """Fraction Rc to FLOATS at relative density x = rho/rho50 by curve `form` of King
    Table 7.1, with lambda from Ic (lam_for). Every form gives Rc = 0.5 at x = 1.

    x: relative density (-); Ic: imperfection (-), Eq. 7.8; n: power of form 9.
    """
    x = np.asarray(x, dtype=float)
    if np.any(x <= 0):
        raise ValueError("The relative density x = rho/rho50 must be above 0.")
    lam = lam_for(form, Ic, n)
    with np.errstate(over="ignore", invalid="ignore"):
        if form == 1:
            return ndtr(lam * (1 - x))
        if form == 2:
            return ndtr(-lam * np.log(x))
        if form == 3:
            return expit(-lam * (x - 1))
        if form == 4:
            return expit(-lam * np.log(x))
        if form == 5:
            return np.exp(-LN2 * x ** lam)
        if form == 6:
            return -np.expm1(-LN2 * x ** (-lam))
        if form == 7:  # (e^lam - 1)/(e^lam + e^(lam*x) - 2), divided through by e^lam
            return -np.expm1(-lam) / (1 + np.exp(lam * (x - 1)) - 2 * np.exp(-lam))
        if form == 8:
            return 0.5 - np.arctan(lam * (x - 1)) / np.pi
        return expit(-lam * (x ** n - 1))


def ideal_partition(x: ArrayLike | float) -> np.ndarray:
    """The ideal step: all of a density class to floats below rho50 (x < 1), none above,
    half at x = 1."""
    x = np.asarray(x, dtype=float)
    return np.where(x < 1, 1.0, np.where(x > 1, 0.0, 0.5))


def short_circuit(rc: ArrayLike | float, alpha: float = 0.0, beta: float = 0.0) -> np.ndarray:
    """Actual partition to floats with short circuits, King Eq. 7.6:
    R = beta + (1 - alpha - beta)*Rc.

    alpha: fraction of every density class sent to sinks regardless; beta: sent to floats.
    """
    if not (0 <= alpha <= 1 and 0 <= beta <= 1 and alpha + beta <= 1):
        raise ValueError(f"The short circuits alpha ({alpha}) and beta ({beta}) must lie between 0 "
                         "and 1 and add up to 1 or less.")
    return beta + (1 - alpha - beta) * np.asarray(rc, dtype=float)


def cut_points_by_size(rho50: float, size_weights: ArrayLike, rep_sizes_mm: ArrayLike,
                       unit: str) -> tuple[np.ndarray, float]:
    """Cut density of each size class, Gottfried-Jacobsen, King Eq. 7.53-7.54:
    rho50_s = rho50*(a + b*exp(-c*rep_s/d_mean)), with a, b, c of `unit` (King Table 7.5).

    rho50: target cut density (t/m3); size_weights: weight % of each size class;
    rep_sizes_mm: representative sizes (mm); d_mean (returned, mm) = mass-weighted mean of
    the representative sizes.
    """
    constants = cut_point_constants()
    if unit not in constants:
        raise ValueError(f"The separator must be one of {list(constants)}, got '{unit}'.")
    weights, sizes = np.asarray(size_weights, dtype=float), np.asarray(rep_sizes_mm, dtype=float)
    if weights.shape != sizes.shape or weights.sum() <= 0 or np.any(sizes <= 0):
        raise ValueError("Each size class needs a weight % (adding up to more than 0) and a "
                         "representative size above 0 mm.")
    a, b, c = constants[unit]
    d_mean = float(weights @ sizes / weights.sum())
    return rho50 * (a + b * np.exp(-c * sizes / d_mean)), d_mean


def _yield_and_ash(mass: np.ndarray, ash: np.ndarray) -> tuple[Any, Any]:
    """Mass and ash % (NaN for no mass) of mass[density] (a total) or mass[density, size]
    (one value per size class)."""
    total = mass.sum(axis=0)
    with np.errstate(invalid="ignore", divide="ignore"):
        return total, ash @ mass / total


def separate(table: ArrayLike, size_weights: ArrayLike, rep_sizes_mm: ArrayLike, sg_rep: ArrayLike,
             ash: ArrayLike, rho50: float, Ic: float, form: int, alpha: float = 0.0,
             beta: float = 0.0, size_unit: str | None = None, n: float = 2.0) -> dict[str, Any]:
    """Floats (clean coal) and sinks of a dense-medium separator, King Sec. 7.2.

    Each density class j of size class s goes to floats with R(rho_j/rho50_s) from the
    partition `form` (King Table 7.1) and the short circuits alpha, beta (Eq. 7.6); with a
    `size_unit` of King Table 7.5 the cut density changes with size (Eq. 7.53-7.54).

    table: weight % of each density fraction (rows) in each size fraction (columns);
    size_weights: weight % of each size fraction; rep_sizes_mm: representative sizes (mm);
    sg_rep: representative density of each density fraction (t/m3); ash: ash % of each
    density fraction; rho50: (target) cut density (t/m3); Ic: imperfection (-).
    Returns yields in % of the feed and ash in %, in total and by size, the organic
    efficiency = 100 * yield / washability yield at the same ash, and the ideal yield and
    ash of a perfect cut at rho50.
    """
    weights = np.asarray(size_weights, dtype=float)
    feed = _as_table(table, len(weights)) * weights / 100.0  # % of the whole feed
    rho, ash = np.asarray(sg_rep, dtype=float), np.asarray(ash, dtype=float)
    if rho.shape != ash.shape or len(rho) != feed.shape[0]:
        raise ValueError("sg_rep and ash need one value for each density fraction (row) of the table.")
    if not rho50 > 0:
        raise ValueError(f"The cut density rho50 must be above 0 t/m3, got {rho50}.")
    if size_unit is None:
        cuts, d_mean = np.full(len(weights), float(rho50)), float("nan")
    else:
        cuts, d_mean = cut_points_by_size(rho50, weights, rep_sizes_mm, size_unit)
    x = rho[:, None] / cuts[None, :]
    floats = feed * short_circuit(partition(x, form, Ic, n), alpha, beta)
    sinks = feed - floats
    composite = feed.sum(axis=1)
    floats_yield, floats_ash = _yield_and_ash(floats.sum(axis=1), ash)
    sinks_yield, sinks_ash = _yield_and_ash(sinks.sum(axis=1), ash)
    ideal_yield, ideal_ash = _yield_and_ash(composite * ideal_partition(rho / rho50), ash)
    return {
        "floats_yield": float(floats_yield), "floats_ash": float(floats_ash),
        "sinks_yield": float(sinks_yield), "sinks_ash": float(sinks_ash),
        "organic_efficiency": organic_efficiency(composite, ash, float(floats_yield), float(floats_ash)),
        "ideal_yield": float(ideal_yield), "ideal_ash": float(ideal_ash),
        "lam": lam_for(form, Ic, n), "rho50_by_size": cuts, "d_mean": d_mean,
        "by_size": _by_size(feed, floats, ash, cuts), "by_density": _by_density(feed, floats),
        "floats": floats, "sinks": sinks,
    }


def organic_efficiency(composite: np.ndarray, ash: np.ndarray, floats_yield: float,
                       floats_ash: float) -> float:
    """100 * actual clean-coal yield / washability yield at the same ash (King Sec. 7.2);
    NaN when there is no clean coal or its ash lies outside the washability curve."""
    curves = washability_curves(composite, ash)
    points = curves.loc[curves["floats_yield"] > 0, "floats_ash"]
    if not floats_yield > 0 or not points.iloc[0] <= floats_ash <= points.iloc[-1]:
        return float("nan")
    return 100.0 * floats_yield / yield_at_ash(curves, floats_ash)


def _by_size(feed: np.ndarray, floats: np.ndarray, ash: np.ndarray, cuts: np.ndarray) -> pd.DataFrame:
    """One row per size class: feed %, cut density, clean-coal yield (% of the size class)
    and the ash of feed, floats and sinks."""
    feed_mass, feed_ash = _yield_and_ash(feed, ash)
    floats_mass, floats_ash = _yield_and_ash(floats, ash)
    _, sinks_ash = _yield_and_ash(feed - floats, ash)
    with np.errstate(invalid="ignore", divide="ignore"):
        return pd.DataFrame({"feed_pct": feed_mass, "rho50": cuts, "feed_ash": feed_ash,
                             "floats_yield": 100.0 * floats_mass / feed_mass, "floats_pct": floats_mass,
                             "floats_ash": floats_ash, "sinks_ash": sinks_ash})


def _by_density(feed: np.ndarray, floats: np.ndarray) -> pd.DataFrame:
    """One row per density class: feed %, % of the class to floats, floats and sinks mass
    (% of the feed)."""
    feed_mass, floats_mass = feed.sum(axis=1), floats.sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return pd.DataFrame({"feed_pct": feed_mass, "to_floats_pct": 100.0 * floats_mass / feed_mass,
                             "floats_pct": floats_mass, "sinks_pct": feed_mass - floats_mass})


def cut_density_for_ash(target_ash: float, table: ArrayLike, size_weights: ArrayLike,
                        rep_sizes_mm: ArrayLike, sg_rep: ArrayLike, ash: ArrayLike, Ic: float,
                        form: int, alpha: float = 0.0, beta: float = 0.0,
                        size_unit: str | None = None, n: float = 2.0) -> float:
    """Cut density rho50 (t/m3) at which the clean coal of separate() has `target_ash` (%),
    searched between the lightest and the heaviest representative density."""
    rho = np.asarray(sg_rep, dtype=float)

    def gap(rho50: float) -> float:
        """Clean-coal ash at the cut density rho50 less the target ash (%)."""
        result = separate(table, size_weights, rep_sizes_mm, rho, ash, rho50, Ic, form, alpha, beta,
                          size_unit, n)
        return result["floats_ash"] - target_ash

    low, high = float(rho.min()), float(rho.max())
    if not gap(low) < 0 < gap(high):
        raise ValueError(f"No cut density between {low:.4g} and {high:.4g} t/m3 gives a clean coal "
                         f"of {target_ash:.4g} % ash.")
    return float(brentq(gap, low, high, xtol=1e-10))

