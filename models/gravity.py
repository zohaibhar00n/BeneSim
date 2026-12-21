"""Gravity concentrators for the flowsheet: spirals and shaking tables as density separators
whose cut density can change with particle size (Gottfried-Jacobsen), King (2012) Sec. 7.2,
Table 7.1, Eq. 7.6, 7.8 and 7.53-7.54, applied to every size class and particle type of a
Stream.

The heavy product (King's sinks) is the concentrate and the light product (King's floats)
is the tailing. Densities in t/m3, sizes in um unless a docstring says mm, flows in t/h.
"""

import math
from typing import Any

import numpy as np

from models.dense_medium import cut_point_constants, cut_points_by_size, partition, short_circuit
from models.stream import Stream

NO_SIZE_EFFECT = "none"
# The choices of the cut point by size: none, or a separator of King Table 7.5.
SIZE_EFFECTS: tuple[str, ...] = (NO_SIZE_EFFECT, *cut_point_constants())


def cut_densities(feed: Stream, rho50: float, size_effect: str = NO_SIZE_EFFECT) -> tuple[np.ndarray, float]:
    """Cut density (t/m3) of each size class of `feed`, and the mean size d_mean (mm).

    size_effect "none": rho50 in every class (d_mean NaN). Otherwise Gottfried-Jacobsen,
    King (2012) Eq. 7.53-7.54: rho50_s = rho50 (a + b exp(-c d_s/d_mean)), with a, b and c
    of the separator `size_effect` in King Table 7.5, d_s the representative size of class
    s (King Eq. 2.45, in mm) and d_mean the mass-weighted mean of d_s over the feed. A feed
    without solids gets rho50 in every class.

    rho50: cut density (t/m3, above 0); size_effect: one of SIZE_EFFECTS.
    """
    if not (math.isfinite(rho50) and rho50 > 0):
        raise ValueError(f"Cut density rho50 (t/m3) must be above 0; got {rho50}.")
    if size_effect not in SIZE_EFFECTS:
        raise ValueError(f"Cut point by size must be one of {', '.join(SIZE_EFFECTS)}; got '{size_effect}'.")
    if size_effect == NO_SIZE_EFFECT or not feed.solids_tph > 0:
        return np.full(feed.grid.n, float(rho50)), math.nan
    return cut_points_by_size(rho50, 100.0 * feed.fractions, feed.grid.rep / 1000.0, size_effect)


def light_fraction(feed: Stream, rho50: float, form: int, Ic: float, n: float = 2.0, alpha: float = 0.0,
                   beta: float = 0.0, size_effect: str = NO_SIZE_EFFECT) -> tuple[np.ndarray, np.ndarray, float]:
    """Fraction of each size class and particle type of `feed` that goes to the LIGHT product.

    R = beta + (1 - alpha - beta) Rc(rho_j/rho50_s): Rc from curve `form` of King (2012)
    Table 7.1 with imperfection Ic (Eq. 7.8), short circuits by Eq. 7.6 (alpha to the heavy
    product regardless, beta to the light product regardless), rho_j the density of
    particle type j and rho50_s the cut density of size class s (cut_densities).

    rho50: cut density (t/m3); form: 1-9; Ic: imperfection (-); n: power of form 9;
    alpha, beta: 0-1. Returns (R [size class, particle type], cut densities (t/m3), d_mean (mm)).
    """
    cuts, d_mean = cut_densities(feed, rho50, size_effect)
    rho = np.array([t.density_t_m3 for t in feed.types])
    rc = partition(rho[None, :] / cuts[:, None], int(form), Ic, n)
    return short_circuit(rc, alpha, beta), cuts, d_mean


def gravity_concentrator(feed: Stream, rho50: float, form: int, Ic: float, size_effect: str,
                         conc_solids_pct: float, n: float = 2.0, alpha: float = 0.0,
                         beta: float = 0.0) -> tuple[Stream, Stream, dict[str, Any]]:
    """Concentrate (heavy) and tailing (light) of a spiral or shaking table, King (2012)
    Sec. 7.2: the partition of light_fraction on every size class and particle type.

    rho50: cut density (t/m3); form: curve of King Table 7.1 (1-9); Ic: imperfection (-,
    Eq. 7.8); size_effect: "none" or a separator of King Table 7.5 (Eq. 7.53-7.54);
    conc_solids_pct: solids in the concentrate (% by mass, above 0 and below 100), the rest
    of the water goes to the tailing (when the feed holds too little water for that, all of
    it goes to the concentrate and a warning says so); n: power of form 9; alpha, beta:
    short circuits (0-1, Eq. 7.6). Returns (concentrate, tailing, results) with
    rho50_by_size (t/m3), d_mean_mm, recovery_by_type_pct (to the concentrate),
    mass_pull_pct and warnings.
    """
    if not 0 < conc_solids_pct < 100:
        raise ValueError(f"Concentrate solids must lie between 0 and 100 %; got {conc_solids_pct}.")
    light, cuts, d_mean = light_fraction(feed, rho50, form, Ic, n, alpha, beta, size_effect)
    heavy = feed.solids * (1.0 - light)
    heavy_tph = float(heavy.sum())
    water = heavy_tph * (100.0 - conc_solids_pct) / conc_solids_pct
    warnings = []
    if water > feed.water_tph:
        warnings.append(f"The feed ({feed.percent_solids:.4g} % solids) holds too little water for a concentrate "
                        f"at {conc_solids_pct:.4g} % solids, so all its water goes to the concentrate.")
        water = feed.water_tph
    concentrate = Stream(feed.grid, feed.types, heavy, water)
    tailing = Stream(feed.grid, feed.types, feed.solids - heavy, feed.water_tph - water)
    fed = feed.type_tph
    recovery = np.divide(100.0 * concentrate.type_tph, fed, out=np.zeros_like(fed), where=fed > 0)
    total = feed.solids_tph
    return concentrate, tailing, {
        "rho50_by_size": cuts, "d_mean_mm": d_mean,
        "recovery_by_type_pct": dict(zip(feed.type_names, recovery.tolist())),
        "mass_pull_pct": 100.0 * heavy_tph / total if total > 0 else 0.0, "warnings": warnings}
