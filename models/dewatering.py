"""Dewatering: thickeners (King Sec. 6.1-6.2) and filters (King Sec. 6.3).

Solids concentrations C are in kg/m3, velocities in m/s, solids fluxes in kg/(m2 s),
times in s, pressures in Pa and viscosities in Pa s. Pages show fluxes in t/(m2 day):
multiply by T_M2_DAY = 86.4.
"""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple, Protocol

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from models.sizes import DATA_DIR, ArrayLike

T_M2_DAY = 86.4  # 1 kg/(m2 s) = 86.4 t/(m2 day)
KG_S_PER_T_H = 1000.0 / 3600.0  # 1 t/h = 0.2778 kg/s
WATER_KG_M3 = 1000.0
DIFF_STEP = 1e-4  # relative step of the central differences
SCAN_POINTS = 2000  # grid points that bracket a root before the root finder
WN_SEARCH = 10.0  # Wilhelm-Naide curves are searched up to 10 c0
EXAMPLE_6_2_CSV: Path = DATA_DIR / "example_6_2_filtration.csv"
# King Example 6.2: frame 0.40 m x 0.40 m; 12 kg of solids per m3 of water, used as Cs.
EXAMPLE_6_2: dict[str, float] = {"area_m2": 0.16, "cs_kg_m3": 12.0, "mu_pa_s": 0.001, "dp_pa": 1.5e5}


class SettlingModel(Protocol):
    """A hindered-settling model: velocity(C) in m/s and the largest concentration searched."""

    def velocity(self, c: ArrayLike) -> np.ndarray:
        """Settling velocity (m/s) at concentration c (kg/m3)."""
        ...

    @property
    def c_max(self) -> float:
        """Upper end (kg/m3) of the concentrations searched for roots."""
        ...


@dataclass(frozen=True)
class RichardsonZaki:
    """Richardson-Zaki settling, King (2012) Eq. 6.16: V = vTF (1 - rF C)^n.

    vtf_m_s: settling velocity of a single floc (m/s); rf_m3_kg: floc volume per kg of
    solids (m3/kg); n: exponent (-), 4.65 by default.
    """

    vtf_m_s: float
    rf_m3_kg: float
    n: float = 4.65

    def __post_init__(self) -> None:
        """Check the constants."""
        if self.vtf_m_s <= 0:
            raise ValueError(f"The floc settling velocity vTF must be above 0 m/s, got {self.vtf_m_s}.")
        if self.rf_m3_kg <= 0:
            raise ValueError(f"The constant rF must be above 0 m3/kg, got {self.rf_m3_kg}.")
        if self.n <= 1:
            raise ValueError(f"The Richardson-Zaki exponent n must be above 1, got {self.n}.")

    def velocity(self, c: ArrayLike) -> np.ndarray:
        """Settling velocity (m/s) at c (kg/m3); 0 from C = 1/rF up."""
        return self.vtf_m_s * np.clip(1.0 - self.rf_m3_kg * np.asarray(c, dtype=float), 0.0, None) ** self.n

    @property
    def c_max(self) -> float:
        """1/rF (kg/m3), where the flocs fill the space and V = 0."""
        return 1.0 / self.rf_m3_kg


@dataclass(frozen=True)
class WilhelmNaide:
    """Extended Wilhelm-Naide settling, King (2012) Eq. 6.19:
    vT/V = 1 + a1 (C/c0)^b1 + a2 (C/c0)^b2 + a3 (C/c0)^b3.

    vt_m_s: settling velocity at infinite dilution (m/s); c0_kg_m3: reference concentration
    (kg/m3); terms: the pairs (a, b) (-), one to three of them.
    """

    vt_m_s: float
    c0_kg_m3: float
    terms: tuple[tuple[float, float], ...]

    def __post_init__(self) -> None:
        """Check the constants."""
        if self.vt_m_s <= 0:
            raise ValueError(f"The settling velocity vT must be above 0 m/s, got {self.vt_m_s}.")
        if self.c0_kg_m3 <= 0:
            raise ValueError(f"The reference concentration c0 must be above 0 kg/m3, got {self.c0_kg_m3}.")
        if not 1 <= len(self.terms) <= 3:
            raise ValueError(f"The Wilhelm-Naide model takes one to three terms (a, b), got {len(self.terms)}.")
        for a, b in self.terms:
            if a < 0 or b <= 0:
                raise ValueError(f"Every Wilhelm-Naide term needs a of 0 or more and b above 0, got ({a}, {b}).")

    def velocity(self, c: ArrayLike) -> np.ndarray:
        """Settling velocity (m/s) at c (kg/m3)."""
        ratio = np.clip(np.asarray(c, dtype=float), 0.0, None) / self.c0_kg_m3
        return self.vt_m_s / (1.0 + sum(a * ratio ** b for a, b in self.terms))

    @property
    def c_max(self) -> float:
        """10 c0 (kg/m3): the curve has no natural end, so roots are searched up to here."""
        return WN_SEARCH * self.c0_kg_m3


@dataclass(frozen=True)
class DataSet:
    """A settling data set of King Fig. 6.5: label, source and model."""

    label: str
    source: str
    model: RichardsonZaki | WilhelmNaide


DATA_SETS: dict[str, DataSet] = {
    "gold_ore": DataSet("Flocculated quartzite (gold ore)", "Stolz and Scott 1972",
                        RichardsonZaki(0.778e-3, 0.973e-3, 4.65)),
    "coal_refuse_1": DataSet("Coal refuse 1", "Wilhelm and Naide 1981",
                             WilhelmNaide(10e-3, 1000.0, ((40.6, 0.341), (960.0, 2.73)))),
    "coal_refuse_2": DataSet("Coal refuse 2", "Wilhelm and Naide 1981",
                             WilhelmNaide(3e-3, 700.0, ((650.0, 1.58), (4e4, 5.02), (1e5, 9.3)))),
}


class Operating(NamedTuple):
    """A thickener operating point: feed flux fF (kg/(m2 s)), tangent concentration CM
    (kg/m3), underflow volume flux q (m/s), underflow concentration CD (kg/m3), inflexion
    CI (kg/m3) and maximum feed flux fmax (kg/(m2 s))."""

    feed_flux: float
    cm: float
    q: float
    cd: float
    ci: float
    fmax: float


def batch_flux(model: SettlingModel, c: ArrayLike) -> np.ndarray:
    """Batch settling flux, King (2012) Eq. 6.1: psi(C) = C V(C).

    model: the settling model; c: solids concentration (kg/m3). Returns kg/(m2 s).
    """
    c = np.asarray(c, dtype=float)
    return c * model.velocity(c)


def flux_slope(model: SettlingModel, c: ArrayLike) -> np.ndarray:
    """dpsi/dC (m/s) at c (kg/m3) by central differences."""
    c = np.asarray(c, dtype=float)
    h = DIFF_STEP * c
    return (batch_flux(model, c + h) - batch_flux(model, c - h)) / (2.0 * h)


def flux_curvature(model: SettlingModel, c: ArrayLike) -> np.ndarray:
    """d2psi/dC2 (m4/(kg s)) at c (kg/m3) by central differences."""
    c = np.asarray(c, dtype=float)
    h = DIFF_STEP * c
    return (batch_flux(model, c + h) - 2.0 * batch_flux(model, c) + batch_flux(model, c - h)) / h ** 2


def _first_root(f: Callable[[np.ndarray], np.ndarray], low: float, high: float, what: str) -> float:
    """The first root of f above low: a grid brackets it, then Brent's method finds it."""
    grid = np.geomspace(low, high, SCAN_POINTS)
    values = f(grid)
    if values[0] == 0:
        return float(low)
    changes = np.nonzero(np.sign(values[1:]) != np.sign(values[0]))[0]
    if changes.size == 0:
        raise ValueError(what)
    i = int(changes[0])
    return float(brentq(lambda x: float(f(np.asarray(x))), grid[i], grid[i + 1], xtol=1e-12, rtol=1e-14))


def flux_maximum(model: SettlingModel) -> tuple[float, float]:
    """Concentration (kg/m3) and value (kg/(m2 s)) of the maximum of the batch flux."""
    grid = np.geomspace(model.c_max * 1e-6, model.c_max, SCAN_POINTS)
    i = int(np.argmax(batch_flux(model, grid)))
    if not 0 < i < SCAN_POINTS - 1:
        raise ValueError("The batch flux curve has no maximum inside its range; check the settling constants.")
    c = brentq(lambda x: float(flux_slope(model, np.asarray(x))), grid[i - 1], grid[i + 1], xtol=1e-12)
    return float(c), float(batch_flux(model, c))


def max_feed_flux(model: SettlingModel) -> tuple[float, float]:
    """Inflexion CI (kg/m3) and maximum feed flux fmax (kg/(m2 s)), numerically, King (2012)
    Eq. 6.21: CI is the inflexion point of psi above its maximum; the tangent at CI gives
    fmax = psi(CI) - CI psi'(CI). Works for any settling model.
    """
    c_peak, _ = flux_maximum(model)
    ci = _first_root(lambda c: flux_curvature(model, c), c_peak * (1.0 + 1e-6), model.c_max,
                     "The batch flux curve has no inflexion point above its maximum, so this model "
                     "cannot size a thickener.")
    return ci, float(batch_flux(model, ci) - ci * flux_slope(model, ci))


def richardson_zaki_limits(vtf_m_s: float, rf_m3_kg: float, n: float = 4.65) -> tuple[float, float]:
    """Closed forms for Richardson-Zaki settling, King (2012) Eq. 6.22-6.25:
    CI = 2/(rF (n + 1)); fmax = (4 vTF/rF) n (n - 1)^(n - 1)/(n + 1)^(n + 1).

    vtf_m_s: floc settling velocity (m/s); rf_m3_kg: rF (m3/kg); n: exponent (-).
    Returns CI (kg/m3) and fmax (kg/(m2 s)).
    """
    RichardsonZaki(vtf_m_s, rf_m3_kg, n)
    ci = 2.0 / (rf_m3_kg * (n + 1.0))
    fmax = (4.0 * vtf_m_s / rf_m3_kg) * n * (n - 1.0) ** (n - 1.0) / (n + 1.0) ** (n + 1.0)
    return ci, fmax


def _operating(model: SettlingModel, feed_flux: float, cm: float, ci: float, fmax: float) -> Operating:
    """The operating point with its tangent at CM."""
    q = float(-flux_slope(model, cm))
    cd = feed_flux * cm / (feed_flux - float(batch_flux(model, cm)))
    return Operating(feed_flux, cm, q, cd, ci, fmax)


def rate_thickener(model: SettlingModel, feed_flux: float) -> Operating:
    """Rating of a thickener of given area, King (2012) Eq. 6.27-6.29.

    feed_flux: solids feed / area (kg/(m2 s)), at most fmax. CM > CI solves
    fF = psi(CM) - CM psi'(CM); then q = -psi'(CM) (m/s) and CD = fF CM/(fF - psi(CM))
    (kg/m3). The book prints Eq. 6.28 upside down; this is the form that follows from its
    own construction (the tangent at CM through (0, fF) and (CD, 0)).
    """
    if feed_flux <= 0:
        raise ValueError(f"The feed flux must be above 0 kg/(m2 s), got {feed_flux}.")
    ci, fmax = max_feed_flux(model)
    if feed_flux > fmax:
        raise ValueError(f"The feed flux {feed_flux:.4g} kg/(m2 s) is above the maximum of {fmax:.4g} kg/(m2 s): "
                         "the thickener is overloaded, increase the area.")
    cm = _first_root(lambda c: batch_flux(model, c) - c * flux_slope(model, c) - feed_flux, ci, model.c_max,
                     "No operating point was found for this feed flux; check the settling constants.")
    return _operating(model, feed_flux, cm, ci, fmax)


def lowest_underflow(model: SettlingModel) -> float:
    """The underflow concentration (kg/m3) at the maximum feed flux, CI - psi(CI)/psi'(CI):
    the lowest target that design_thickener accepts."""
    ci, _ = max_feed_flux(model)
    return float(ci - batch_flux(model, ci) / flux_slope(model, ci))


def design_thickener(model: SettlingModel, cd: float) -> Operating:
    """Design for a target underflow, King (2012) Eq. 6.27-6.29: CM > CI solves
    CD = CM - psi(CM)/psi'(CM); the feed flux is fF = psi(CM) - CM psi'(CM).

    cd: target underflow concentration (kg/m3), above the underflow at the maximum feed
    flux (lowest_underflow) and below the model's largest concentration.
    """
    ci, fmax = max_feed_flux(model)
    low = float(ci - batch_flux(model, ci) / flux_slope(model, ci))
    if not low < cd < model.c_max:
        raise ValueError(f"The target underflow must lie between {low:.4g} and {model.c_max:.4g} kg/m3 for this "
                         f"settling model, got {cd:.4g} kg/m3.")
    cm = _first_root(lambda c: c - batch_flux(model, c) / flux_slope(model, c) - cd, ci, model.c_max * (1 - 1e-9),
                     f"No thickener reaches an underflow of {cd:.4g} kg/m3 with this settling model.")
    feed_flux = float(batch_flux(model, cm) - cm * flux_slope(model, cm))
    return _operating(model, feed_flux, cm, ci, fmax)


def feed_flux_of(solids_tph: float, area_m2: float) -> float:
    """Solids feed flux (kg/(m2 s)) of solids_tph (t/h) on area_m2 (m2)."""
    if solids_tph <= 0 or area_m2 <= 0:
        raise ValueError(f"The solids feed and the area must be above 0, got {solids_tph} t/h and {area_m2} m2.")
    return solids_tph * KG_S_PER_T_H / area_m2


def thickener_area(solids_tph: float, feed_flux: float) -> float:
    """Area (m2) that takes solids_tph (t/h) at feed_flux (kg/(m2 s))."""
    if solids_tph <= 0 or feed_flux <= 0:
        raise ValueError(f"The solids feed and the feed flux must be above 0, got {solids_tph} t/h and {feed_flux}.")
    return solids_tph * KG_S_PER_T_H / feed_flux


def thickener_diameter(area_m2: float) -> float:
    """Diameter (m) of a round thickener of area_m2 (m2): sqrt(4 area/pi)."""
    return float(np.sqrt(4.0 * area_m2 / np.pi))


def underflow_solids(cd: float, rho_s_kg_m3: float) -> float:
    """Mass fraction of solids in the underflow: x = CD/(CD + (1 - CD/rho_s) 1000).

    cd: underflow concentration (kg/m3); rho_s_kg_m3: solid density (kg/m3).
    """
    if not 0 < cd < rho_s_kg_m3:
        raise ValueError(f"The underflow concentration must lie between 0 and the solid density "
                         f"({rho_s_kg_m3:.4g} kg/m3), got {cd:.4g} kg/m3.")
    return cd / (cd + (1.0 - cd / rho_s_kg_m3) * WATER_KG_M3)


# ---- Filtration (King Sec. 6.3) --------------------------------------------------------


class FilterFit(NamedTuple):
    """A constant-pressure filter test: slope (s/m6) and intercept (s/m3) of t/Vf against Vf,
    k1 (s/m2), k2 (s/m), specific cake resistance alpha (m/kg),
    medium resistance Rm (1/m) and R2 of the straight line."""

    slope: float
    intercept: float
    k1: float
    k2: float
    alpha: float
    rm: float
    r2: float


class DrumResult(NamedTuple):
    """A rotary drum filter: submergence time (s), filtrate per m2 per turn qf (m3/m2), drum
    area (m2), filtrate (m3/h) and dry cake (kg/h)."""

    submergence_s: float
    qf_m3_m2: float
    area_m2: float
    filtrate_m3_h: float
    cake_kg_h: float


def _check_filter_constants(area_m2: float, cs_kg_m3: float, mu_pa_s: float, dp_pa: float) -> None:
    """Plain ValueErrors for filter constants of 0 or less."""
    for name, value, unit in (("filter area", area_m2, "m2"), ("cake per filtrate Cs", cs_kg_m3, "kg/m3"),
                              ("filtrate viscosity", mu_pa_s, "Pa s"), ("pressure drop", dp_pa, "Pa")):
        if value <= 0:
            raise ValueError(f"The {name} must be above 0 {unit}, got {value}.")


def fit_filter_test(time_s: ArrayLike, volume_m3: ArrayLike, area_m2: float, cs_kg_m3: float,
                    mu_pa_s: float, dp_pa: float) -> FilterFit:
    """Filter constants from a constant-pressure test, King (2012) Eq. 6.55-6.57:
    t/Vf = (k1/(2 Ac^2)) Vf + k2/Ac, so k1 = 2 Ac^2 slope and k2 = Ac intercept; then
    alpha = k1 dP/(mu Cs) and Rm = k2 dP/mu.

    time_s: filtration times (s); volume_m3: filtrate volumes (m3); area_m2: filter area Ac
    (m2); cs_kg_m3: dry cake per m3 of filtrate Cs (kg/m3); mu_pa_s: filtrate viscosity
    (Pa s); dp_pa: pressure drop (Pa). Needs at least 3 points.
    """
    _check_filter_constants(area_m2, cs_kg_m3, mu_pa_s, dp_pa)
    t, v = np.asarray(time_s, dtype=float), np.asarray(volume_m3, dtype=float)
    if t.shape != v.shape or t.size < 3:
        raise ValueError("The filter test needs at least 3 pairs of time and filtrate volume.")
    if np.any(~np.isfinite(t)) or np.any(~np.isfinite(v)) or np.any(t <= 0) or np.any(v <= 0):
        raise ValueError("Every time and every filtrate volume of the filter test must be above 0.")
    if np.unique(v).size < 2:
        raise ValueError("The filtrate volumes of the filter test must not all be the same.")
    y = t / v
    slope, intercept = np.polyfit(v, y, 1)
    if slope <= 0:
        raise ValueError("t/V must rise with V in a constant-pressure test; check the test data.")
    spread = float(np.sum((y - y.mean()) ** 2))
    r2 = 1.0 - float(np.sum((y - slope * v - intercept) ** 2)) / spread if spread > 0 else 1.0
    k1, k2 = 2.0 * area_m2 ** 2 * slope, area_m2 * intercept
    return FilterFit(float(slope), float(intercept), float(k1), float(k2), float(k1 * dp_pa / (mu_pa_s * cs_kg_m3)),
                     float(k2 * dp_pa / mu_pa_s), r2)


def drum_filter(diameter_m: float, length_m: float, submerged_rad: float, speed_rev_s: float, dp_pa: float,
                alpha_m_kg: float, rm_1_m: float, mu_pa_s: float, cs_kg_m3: float) -> DrumResult:
    """Rotary drum vacuum filter, King (2012) Eq. 6.58: submergence time omega/(2 pi N); the
    filtrate per m2 per turn qf solves k1 qf^2 + 2 k2 qf = omega/(pi N) with k1 = alpha mu Cs/dP
    and k2 = mu Rm/dP; filtrate = qf x drum area x N x 3600 (m3/h); dry cake = filtrate x Cs.

    diameter_m, length_m: drum size (m); submerged_rad: submerged angle omega (rad, 0 to 2 pi);
    speed_rev_s: speed N (rev/s); dp_pa: pressure drop (Pa); alpha_m_kg: specific cake
    resistance (m/kg); rm_1_m: medium resistance (1/m, 0 or more); mu_pa_s: filtrate viscosity
    (Pa s); cs_kg_m3: dry cake per m3 of filtrate (kg/m3).
    """
    if diameter_m <= 0 or length_m <= 0:
        raise ValueError(f"The drum diameter and length must be above 0 m, got {diameter_m} m and {length_m} m.")
    if not 0 < submerged_rad < 2.0 * np.pi:
        raise ValueError(f"The submerged angle must lie between 0 and 360 degrees, got {np.degrees(submerged_rad):.4g}.")
    if speed_rev_s <= 0:
        raise ValueError(f"The drum speed must be above 0 rev/min, got {60.0 * speed_rev_s:.4g}.")
    if alpha_m_kg <= 0 or rm_1_m < 0:
        raise ValueError(f"The cake resistance must be above 0 m/kg and the medium resistance 0 1/m or more, "
                         f"got {alpha_m_kg:.4g} and {rm_1_m:.4g}.")
    _check_filter_constants(1.0, cs_kg_m3, mu_pa_s, dp_pa)
    k1, k2 = alpha_m_kg * mu_pa_s * cs_kg_m3 / dp_pa, mu_pa_s * rm_1_m / dp_pa
    rhs = submerged_rad / (np.pi * speed_rev_s)
    qf = (-k2 + np.sqrt(k2 ** 2 + k1 * rhs)) / k1
    area = np.pi * diameter_m * length_m
    filtrate = qf * area * speed_rev_s * 3600.0
    return DrumResult(float(submerged_rad / (2.0 * np.pi * speed_rev_s)), float(qf), float(area),
                      float(filtrate), float(filtrate * cs_kg_m3))


def load_example_6_2() -> pd.DataFrame:
    """The filter test of King Example 6.2 (columns time_s, volume_m3), from
    data/example_6_2_filtration.csv; the book's 11th volume 0.28 is read as 0.22."""
    return pd.read_csv(EXAMPLE_6_2_CSV, comment="#")
