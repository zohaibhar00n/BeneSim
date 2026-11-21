"""Flotation: batch tests and a bank of perfectly mixed cells (King Sec. 9.8).

Times are in minutes, rate constants in 1/min, flows in t/h, densities in t/m3 and
assays in % metal. Water has a density of 1 t/m3. Each mineral floats in rate classes:
(fraction of the mineral, rate constant k); k = 0 is the non-floating part.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, NamedTuple

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

from models.sizes import ArrayLike

RESIDENCE_MODES: tuple[str, ...] = ("tailing", "feed")
TAU_TOLERANCE = 1e-12  # m3/min, the change of the tailing flow that ends the iteration
MAX_ITERATIONS = 500
FRACTION_TOLERANCE = 1e-6  # rate-class fractions and feed fractions must add to 1 within this
WATER_ROUNDING = (1e-9, 1e-12)  # a tailing water below 0 by less than 1e-9 x feed water + 1e-12 t/h is 0


@dataclass(frozen=True)
class Mineral:
    """A mineral of the feed: name, mass fraction of the feed solids (0-1), density (t/m3),
    metal assay (%) and rate classes (fraction of the mineral, k in 1/min)."""

    name: str
    feed_fraction: float
    density: float
    assay_pct: float
    classes: tuple[tuple[float, float], ...]

    def __post_init__(self) -> None:
        """Check the inputs; the rate-class fractions of one mineral add to 1."""
        if not 0.0 <= self.feed_fraction <= 1.0:
            raise ValueError(f"The feed fraction of {self.name} must lie between 0 and 1, "
                             f"got {self.feed_fraction}.")
        if self.density <= 0:
            raise ValueError(f"The density of {self.name} must be above 0 t/m3, got {self.density}.")
        if not 0.0 <= self.assay_pct <= 100.0:
            raise ValueError(f"The assay of {self.name} must lie between 0 and 100 %, got {self.assay_pct}.")
        if not self.classes:
            raise ValueError(f"{self.name} needs at least one rate class.")
        for fraction, k in self.classes:
            if fraction < 0 or k < 0:
                raise ValueError(f"The rate classes of {self.name} need fractions and rate constants of "
                                 f"0 or more, got ({fraction}, {k}).")
        total = sum(f for f, _ in self.classes)
        if abs(total - 1.0) > FRACTION_TOLERANCE:
            raise ValueError(f"The rate-class fractions of {self.name} must add to 1, but they add to "
                             f"{total:.6g}.")

    @property
    def fractions(self) -> np.ndarray:
        """The fraction of the mineral in each rate class."""
        return np.array([f for f, _ in self.classes], dtype=float)

    @property
    def rates(self) -> np.ndarray:
        """The rate constant of each class (1/min)."""
        return np.array([k for _, k in self.classes], dtype=float)


class BatchFit(NamedTuple):
    """Fitted batch test: ultimate recovery Rinf (0-1), rate constant K (1/min), root-mean-square
    error of the recovery (fraction) and the coefficient of determination R2."""

    r_inf: float
    k: float
    rmse: float
    r2: float


def batch_recovery(t: ArrayLike, r_inf: float, k: float) -> np.ndarray:
    """Recovery of a batch flotation test, King (2012) Eq. 9.113-9.114:
    R(t) = Rinf (1 - exp(-K t)).

    t: flotation time (min); r_inf: ultimate recovery (fraction, 0-1); k: rate constant (1/min).
    Returns the recovery as a fraction.
    """
    return r_inf * (1.0 - np.exp(-k * np.asarray(t, dtype=float)))


def fit_batch(t: ArrayLike, r: ArrayLike) -> BatchFit:
    """Fit King (2012) Eq. 9.113-9.114 to a batch test by least squares (0 < Rinf <= 1, K > 0).

    t: flotation times (min); r: recoveries (fractions, 0-1). Needs at least 3 points.
    """
    times, rec = np.asarray(t, dtype=float), np.asarray(r, dtype=float)
    if times.shape != rec.shape or times.size < 3:
        raise ValueError("The batch test needs at least 3 pairs of time and recovery.")
    if np.any(times <= 0) or np.any(~np.isfinite(times)):
        raise ValueError("Every flotation time must be above 0 min.")
    if np.any(rec < 0) or np.any(rec > 1) or np.any(~np.isfinite(rec)):
        raise ValueError("Every recovery must lie between 0 and 100 %.")
    start = (min(max(rec.max(), 1e-3), 1.0), 1.0 / float(np.median(times)))
    (r_inf, k), _ = curve_fit(batch_recovery, times, rec, p0=start, bounds=([1e-12, 1e-12], [1.0, np.inf]),
                              xtol=1e-15, ftol=1e-15, gtol=1e-15, max_nfev=10000)
    residual = rec - batch_recovery(times, r_inf, k)
    spread = float(np.sum((rec - rec.mean()) ** 2))
    r2 = 1.0 - float(np.sum(residual ** 2)) / spread if spread > 0 else 1.0
    return BatchFit(float(r_inf), float(k), float(np.sqrt(np.mean(residual ** 2))), r2)


def cell_recovery(k: ArrayLike, tau_min: float, gamma: float = 1.0) -> np.ndarray:
    """Fraction of a rate class floated in one perfectly mixed cell, King (2012) Eq. 9.125
    with K = k: gamma k tau / (1 + gamma k tau).

    k: rate constants (1/min); tau_min: residence time (min); gamma: froth transmission (0-1).
    """
    x = gamma * np.asarray(k, dtype=float) * tau_min
    return x / (1.0 + x)


def check_minerals(minerals: Sequence[Mineral]) -> None:
    """The feed fractions of the minerals must add to 1."""
    if not minerals:
        raise ValueError("Give at least one mineral.")
    total = sum(m.feed_fraction for m in minerals)
    if abs(total - 1.0) > FRACTION_TOLERANCE:
        raise ValueError(f"The feed fractions of the minerals must add to 100 %, but they add to "
                         f"{100.0 * total:.6g} %.")


def pulp_flow_m3_min(solids: Sequence[np.ndarray], densities: Sequence[float], water_tph: float) -> float:
    """Pulp flow (m3/min) of solids by mineral and class (t/h) with water (t/h, 1 t/m3)."""
    return (sum(float(s.sum()) / rho for s, rho in zip(solids, densities)) + water_tph) / 60.0


def _split(feed: Sequence[np.ndarray], minerals: Sequence[Mineral], tau: float,
           gamma: float) -> tuple[list[np.ndarray], list[np.ndarray]]:
    """Concentrate and tailing solids (t/h) by mineral and class at residence time tau (min)."""
    tail = [f / (1.0 + gamma * m.rates * tau) for f, m in zip(feed, minerals)]
    return [f - t for f, t in zip(feed, tail)], tail


def _waters(conc: Sequence[np.ndarray], feed_water: float, conc_solids_pct: float) -> tuple[float, float]:
    """Concentrate and tailing water (t/h), King (2012) Eq. 9.129-9.131.

    A feed at the concentrate % solids gives a tailing at it too, so its water can come out a
    rounding error below 0; a shortfall within WATER_ROUNDING counts as 0.
    """
    conc_water = sum(float(c.sum()) for c in conc) * (100.0 - conc_solids_pct) / conc_solids_pct
    tail_water = feed_water - conc_water
    if tail_water < -(WATER_ROUNDING[0] * feed_water + WATER_ROUNDING[1]):
        raise ValueError(f"The concentrate is set too wet: at {conc_solids_pct:g} % solids it takes more water "
                         "than the feed brings, so set a higher concentrate % solids.")
    if tail_water < 0:
        return feed_water, 0.0
    return conc_water, tail_water


def flotation_cell(feed: Sequence[np.ndarray], feed_water_tph: float, minerals: Sequence[Mineral],
                   v_cell_m3: float, gamma: float = 1.0, conc_solids_pct: float = 35.0,
                   residence: str = "tailing", tau_min: float | None = None) -> dict[str, Any]:
    """One perfectly mixed flotation cell, King (2012) Eq. 9.122-9.125 and 9.129-9.131.

    feed: solids (t/h) by mineral, one array of rate classes each; feed_water_tph: water (t/h);
    v_cell_m3: effective pulp volume (m3); gamma: froth transmission (0-1); conc_solids_pct:
    concentrate % solids (by mass); residence: "tailing" (tau = V/Q_T, iterated from the feed
    flow until Q_T changes by less than 1e-12 m3/min) or "feed" (tau = V/Q_F); tau_min fixes
    the residence time (min) instead. Returns conc and tail solids by mineral and class (t/h),
    conc_water and tail_water (t/h) and tau (min).
    """
    densities = [m.density for m in minerals]
    flow = pulp_flow_m3_min(feed, densities, feed_water_tph)
    tau = tau_min if tau_min is not None else v_cell_m3 / flow
    conc, tail = _split(feed, minerals, tau, gamma)
    conc_water, tail_water = _waters(conc, feed_water_tph, conc_solids_pct)
    if tau_min is None and residence == "tailing":
        for _ in range(MAX_ITERATIONS):
            new_flow = pulp_flow_m3_min(tail, densities, tail_water)
            if new_flow <= 0:
                raise ValueError("The tailing carries no pulp, so the residence time is not defined.")
            change, flow = abs(new_flow - flow), new_flow
            tau = v_cell_m3 / flow
            conc, tail = _split(feed, minerals, tau, gamma)
            conc_water, tail_water = _waters(conc, feed_water_tph, conc_solids_pct)
            if change < TAU_TOLERANCE:
                break
        else:
            raise ValueError("The residence time from the tailing flow did not converge.")
    return {"conc": conc, "tail": tail, "conc_water": conc_water, "tail_water": tail_water, "tau": tau}


def _check_bank(feed_tph: float, percent_solids: float, n_cells: int, v_cell_m3: float, gamma: float,
                conc_solids_pct: float, residence: str) -> None:
    """Plain ValueErrors for bank inputs out of range."""
    if feed_tph <= 0:
        raise ValueError(f"The feed rate must be above 0 t/h, got {feed_tph}.")
    if not 0 < percent_solids < 100:
        raise ValueError(f"The feed % solids must lie between 0 and 100 %, got {percent_solids}.")
    if n_cells < 1 or int(n_cells) != n_cells:
        raise ValueError(f"The number of cells must be a whole number of 1 or more, got {n_cells}.")
    if v_cell_m3 <= 0:
        raise ValueError(f"The effective volume per cell must be above 0 m3, got {v_cell_m3}.")
    if not 0 < gamma <= 1:
        raise ValueError(f"The froth transmission gamma must lie between 0 and 1, got {gamma}.")
    if not 0 < conc_solids_pct < 100:
        raise ValueError(f"The concentrate % solids must lie between 0 and 100 %, got {conc_solids_pct}.")
    if residence not in RESIDENCE_MODES:
        raise ValueError(f"The residence time comes from the 'tailing' or the 'feed' flow, got '{residence}'.")


def metal(solids: Sequence[np.ndarray], minerals: Sequence[Mineral]) -> float:
    """Metal (t/h) in solids by mineral and class: sum of mineral mass x assay / 100."""
    return sum(float(s.sum()) * m.assay_pct / 100.0 for s, m in zip(solids, minerals))


def grade_pct(solids: Sequence[np.ndarray], minerals: Sequence[Mineral]) -> float:
    """Grade (% metal) = sum(mineral mass x assay) / total mass; 0 for no solids."""
    total = sum(float(s.sum()) for s in solids)
    return 100.0 * metal(solids, minerals) / total if total > 0 else 0.0


def _ratio(part: float, whole: float) -> float:
    """100 x part / whole, or 0 when whole is 0."""
    return 100.0 * part / whole if whole > 0 else 0.0


def _cell_row(n: int, cell: dict[str, Any], cell_feed: Sequence[np.ndarray], conc_total: Sequence[np.ndarray],
              feed: Sequence[np.ndarray], minerals: Sequence[Mineral]) -> dict[str, float]:
    """One row of the cell table: flows of this cell and the cumulative recovery and grade."""
    row: dict[str, float] = {"cell": n, "tau_min": cell["tau"],
                             "feed_solids_tph": sum(float(f.sum()) for f in cell_feed)}
    for m, c in zip(minerals, cell["conc"]):
        row[f"conc_{m.name}_tph"] = float(c.sum())
    row |= {"conc_solids_tph": sum(float(c.sum()) for c in cell["conc"]), "conc_water_tph": cell["conc_water"],
            "conc_grade_pct": grade_pct(cell["conc"], minerals),
            "tail_solids_tph": sum(float(t.sum()) for t in cell["tail"]), "tail_water_tph": cell["tail_water"],
            "tail_grade_pct": grade_pct(cell["tail"], minerals),
            "cum_recovery_pct": _ratio(metal(conc_total, minerals), metal(feed, minerals)),
            "cum_grade_pct": grade_pct(conc_total, minerals)}
    return row


def flotation_bank(feed_tph: float, percent_solids: float, minerals: Sequence[Mineral], n_cells: int,
                   v_cell_m3: float, gamma: float = 1.0, conc_solids_pct: float = 35.0,
                   residence: str = "tailing") -> dict[str, Any]:
    """A bank of n perfectly mixed cells in series (King (2012) Sec. 9.8, Eq. 9.122-9.131): the
    tailing of one cell feeds the next and the concentrates combine.

    feed_tph: feed solids (t/h); percent_solids: feed % solids by mass; minerals: the feed
    minerals (feed fractions add to 1); n_cells: number of cells; v_cell_m3: effective pulp
    volume per cell (m3); gamma: froth transmission (0-1, default 1); conc_solids_pct:
    concentrate % solids; residence: "tailing" or "feed" (see flotation_cell).
    Returns "cells" (a DataFrame, one row per cell), "minerals" (recovery of each mineral),
    the overall flows (t/h), grades (% metal), metal recovery and mass pull (%), and the
    solids and water balance errors (t/h).
    """
    _check_bank(feed_tph, percent_solids, n_cells, v_cell_m3, gamma, conc_solids_pct, residence)
    check_minerals(minerals)
    feed = [feed_tph * m.feed_fraction * m.fractions for m in minerals]
    feed_water = feed_tph * (100.0 - percent_solids) / percent_solids
    stream, water = feed, feed_water
    conc_total = [np.zeros_like(f) for f in feed]
    conc_water, rows, taus = 0.0, [], []
    for n in range(1, int(n_cells) + 1):
        cell = flotation_cell(stream, water, minerals, v_cell_m3, gamma, conc_solids_pct, residence)
        conc_total = [a + c for a, c in zip(conc_total, cell["conc"])]
        conc_water += cell["conc_water"]
        rows.append(_cell_row(n, cell, stream, conc_total, feed, minerals))
        taus.append(cell["tau"])
        stream, water = cell["tail"], cell["tail_water"]
    return _bank_summary(feed, feed_water, conc_total, conc_water, stream, water, minerals, rows, taus)


def _bank_summary(feed: list[np.ndarray], feed_water: float, conc: list[np.ndarray], conc_water: float,
                  tail: list[np.ndarray], tail_water: float, minerals: Sequence[Mineral],
                  rows: list[dict[str, float]], taus: list[float]) -> dict[str, Any]:
    """The overall results of a bank."""
    feed_solids = sum(float(f.sum()) for f in feed)
    conc_solids = sum(float(c.sum()) for c in conc)
    tail_solids = sum(float(t.sum()) for t in tail)
    by_mineral = pd.DataFrame({
        "mineral": [m.name for m in minerals],
        "feed_tph": [float(f.sum()) for f in feed],
        "conc_tph": [float(c.sum()) for c in conc],
        "tail_tph": [float(t.sum()) for t in tail],
        "recovery_pct": [_ratio(float(c.sum()), float(f.sum())) for c, f in zip(conc, feed)],
    })
    return {
        "cells": pd.DataFrame(rows), "minerals": by_mineral, "tau_min": np.array(taus),
        "feed_solids_tph": feed_solids, "feed_water_tph": feed_water,
        "conc_solids_tph": conc_solids, "conc_water_tph": conc_water,
        "tail_solids_tph": tail_solids, "tail_water_tph": tail_water,
        "metal_recovery_pct": _ratio(metal(conc, minerals), metal(feed, minerals)),
        "feed_grade_pct": grade_pct(feed, minerals), "conc_grade_pct": grade_pct(conc, minerals),
        "tail_grade_pct": grade_pct(tail, minerals), "mass_pull_pct": _ratio(conc_solids, feed_solids),
        "solids_balance_error": abs(feed_solids - conc_solids - tail_solids),
        "water_balance_error": abs(feed_water - conc_water - tail_water),
    }


def size_factor(dp_um: ArrayLike, dpm_um: float, dpmax_um: float) -> np.ndarray:
    """Effect of particle size on flotation, King (2012) Eq. 9.126 and 9.128:
    Phi(dp) = 2.33 (eps/dp^2)^0.5 exp(-eps/dp^2) (1 - (dp/dp_max)^1.5), eps = 0.5 dpm^2,
    and Phi = 0 above dp_max.

    dp_um: particle size (um); dpm_um: size of fastest flotation (um); dpmax_um: largest
    size that floats (um).
    """
    if dpm_um <= 0 or dpmax_um <= dpm_um:
        raise ValueError(f"The size of fastest flotation must lie above 0 um and below dp_max; got "
                         f"dpm {dpm_um} um and dp_max {dpmax_um} um.")
    dp = np.asarray(dp_um, dtype=float)
    if np.any(dp <= 0):
        raise ValueError("Every particle size must be above 0 um.")
    ratio = 0.5 * dpm_um ** 2 / dp ** 2
    phi = 2.33 * np.sqrt(ratio) * np.exp(-ratio) * (1.0 - np.minimum(dp / dpmax_um, 1.0) ** 1.5)
    return np.where(dp > dpmax_um, 0.0, phi)
