"""Partition curves and the hydrocyclone, King (2012) Sec. 4.6, Eq. 4.145-4.176.

c(dp) is the fraction of the feed of size dp that goes to the UNDERFLOW (the coarse
product); e(x) is the corrected partition curve, x = dp/d50c. Particle sizes and d50c
are in um; the Plitt model takes SI units (m, m3/s, kg/m3, head in m of slurry).

Prompt 26 adds Plitt's (1976) pressure equation, which links the flow to one cyclone with the
pressure drop (L.R. Plitt, "A mathematical model of the hydrocyclone classifier", CIM Bulletin
69(776), 1976, as given on the SysCAD help page "Cyclone"), so that a battery can take its feed
head from its own feed (cyclone_plitt_flow) instead of a fixed head.

The book shortens three constants of the partition functions: 0.693 is ln 2 (so that
e = 0.5 at x = 1), 1.572 is ln(ln 4/ln(4/3)) = 1.5725 and 2.1972 is 2 ln 3 (so that
d25/d75 equals SI). BeneSim uses the full values; the results differ from the book's
in the fourth significant figure at most.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import numpy as np
from scipy.optimize import brentq

from models.sizes import DATA_DIR, ArrayLike
from models.stream import WATER_DENSITY_T_M3, Stream

FIG_10_8 = DATA_DIR / "fig_10_8_cyclone_feed.csv"
G = 9.81  # m/s2
WATER_KG_M3 = 1000.0 * WATER_DENSITY_T_M3
LN2 = math.log(2.0)  # 0.693 in the book
RR_SI = math.log(math.log(4.0) / math.log(4.0 / 3.0))  # 1.5725; 1.572 in the book
LOGISTIC_SI = 2.0 * math.log(3.0)  # 2.1972 in the book
EXPSUM_SI_LIMITS = (1.0 / 9.0, 1.0)  # SI of the exponential sum as lam goes to 0 and to infinity


def _positive(value: float, name: str) -> float:
    """`value` as a float; ValueError unless it is a number above 0."""
    if not (math.isfinite(value) and value > 0):
        raise ValueError(f"{name} must be above 0; got {value}.")
    return float(value)


def _fraction(value: float, name: str) -> float:
    """`value` as a float; ValueError unless it lies between 0 and 1."""
    if not (math.isfinite(value) and 0 <= value <= 1):
        raise ValueError(f"{name} must lie between 0 and 1; got {value}.")
    return float(value)


def _sharpness(si: float) -> float:
    """SI as a float; ValueError unless 0 < SI < 1."""
    if not (math.isfinite(si) and 0 < si < 1):
        raise ValueError(f"Sharpness index SI must lie between 0 and 1 (1 = a perfect cut); got {si}.")
    return float(si)


def _x(x: float | ArrayLike) -> np.ndarray:
    """x = dp/d50c as an array; ValueError for a negative value."""
    values = np.asarray(x, dtype=float)
    if np.any(values < 0):
        raise ValueError("Relative size x = dp/d50c must be 0 or more.")
    return values


def efficiency_rr(x: float | ArrayLike, lam: float) -> np.ndarray:
    """Corrected partition, Rosin-Rammler form, King (2012) Eq. 4.146-4.160:
    e = 1 - exp(-0.693*x^lam), with 0.693 = ln 2.

    x = dp/d50c (dimensionless, 0 or more); lam: sharpness, above 0. Returns e (0 to 1).
    """
    lam = _positive(lam, "lam")
    with np.errstate(over="ignore"):  # a huge x^lam gives e = 1, as it should
        return 1.0 - np.exp(-LN2 * _x(x) ** lam)


def efficiency_logistic(x: float | ArrayLike, lam: float) -> np.ndarray:
    """Corrected partition, logistic form, King (2012) Eq. 4.146-4.160:
    e = 1/(1 + x^(-lam)).

    x = dp/d50c (dimensionless, 0 or more); lam: sharpness, above 0. Returns e (0 to 1).
    """
    lam = _positive(lam, "lam")
    with np.errstate(divide="ignore", over="ignore"):  # x = 0 or a huge x^(-lam) gives e = 0
        return 1.0 / (1.0 + _x(x) ** (-lam))


def efficiency_expsum(x: float | ArrayLike, lam: float) -> np.ndarray:
    """Corrected partition, exponential-sum form, King (2012) Eq. 4.146-4.160:
    e = (exp(lam*x) - 1)/(exp(lam*x) + exp(lam) - 2).

    x = dp/d50c (dimensionless, 0 or more); lam: sharpness, above 0. Returns e (0 to 1).
    Numerator and denominator are divided by exp(max(lam*x, lam)) so that a large lam
    does not overflow.
    """
    lam = _positive(lam, "lam")
    lx = lam * _x(x)
    top = np.maximum(lx, lam)
    return (np.exp(lx - top) - np.exp(-top)) / (np.exp(lx - top) + np.exp(lam - top) - 2.0 * np.exp(-top))


def _si_expsum(lam: float) -> float:
    """SI = ln((exp(lam) + 2)/3)/ln(3*exp(lam) - 2) of the exponential sum (stable form)."""
    if lam < 30.0:
        grow = math.expm1(lam)
        return math.log1p(grow / 3.0) / math.log1p(3.0 * grow)
    tail = math.exp(-lam)
    return (lam + math.log((1.0 + 2.0 * tail) / 3.0)) / (lam + math.log(3.0 - 2.0 * tail))


def _lam_expsum(si: float) -> float:
    """lam of the exponential sum for a sharpness index SI (solved with brentq)."""
    low, high = EXPSUM_SI_LIMITS
    if not low < si < high:
        raise ValueError(f"The exponential-sum curve needs a sharpness index SI between {low:.4f} "
                         f"(1/9) and 1; got {si}.")
    upper = 1.0
    while _si_expsum(upper) < si:
        upper *= 2.0
    return brentq(lambda lam: _si_expsum(lam) - si, 1e-9, upper, xtol=1e-14, rtol=1e-15)


@dataclass(frozen=True)
class Curve:
    """A corrected partition function e(x, lam) and its links between lam and SI."""

    name: str
    efficiency: Callable[[float | ArrayLike, float], np.ndarray]
    lam_from_si: Callable[[float], float]
    si_from_lam: Callable[[float], float]


CURVES: dict[str, Curve] = {
    "rosin_rammler": Curve("Rosin-Rammler", efficiency_rr, lambda si: -RR_SI / math.log(si),
                           lambda lam: math.exp(-RR_SI / lam)),
    "logistic": Curve("Logistic", efficiency_logistic, lambda si: -LOGISTIC_SI / math.log(si),
                      lambda lam: math.exp(-LOGISTIC_SI / lam)),
    "expsum": Curve("Exponential sum", efficiency_expsum, _lam_expsum, _si_expsum),
}


def _curve(model: str) -> Curve:
    """Look up a partition curve by key; ValueError for an unknown key."""
    if model not in CURVES:
        raise ValueError(f"Unknown partition curve '{model}'; use one of {', '.join(CURVES)}.")
    return CURVES[model]


def lam_from_si(si: float, model: str) -> float:
    """Sharpness lam of curve `model` (a key of CURVES) for a sharpness index SI = d25/d75,
    King (2012) Eq. 4.146-4.160.

    Rosin-Rammler lam = -1.572/ln(SI); logistic lam = -2.1972/ln(SI); exponential sum:
    SI = ln((exp(lam) + 2)/3)/ln(3*exp(lam) - 2) solved for lam. SI between 0 and 1.
    """
    curve = _curve(model)
    return float(curve.lam_from_si(_sharpness(si)))


def si_from_lam(lam: float, model: str) -> float:
    """Sharpness index SI = d25/d75 of curve `model` (a key of CURVES) with sharpness lam
    (above 0), King (2012) Eq. 4.146-4.160; the inverse of lam_from_si."""
    curve = _curve(model)
    return float(curve.si_from_lam(_positive(lam, "lam")))


def actual_partition(e: float | ArrayLike, alpha: float) -> np.ndarray:
    """Actual partition to underflow c = alpha + (1 - alpha)*e, King (2012) Eq. 4.146-4.160.

    e: corrected partition (0 to 1); alpha: bypass of the feed to the underflow (0 to 1).
    """
    return _fraction(alpha, "Bypass") + (1.0 - alpha) * np.asarray(e, dtype=float)


def d50c_for_density(d50c_ref: float, rho_ref: float, rho_new: float, m: float,
                     rho_f: float = WATER_KG_M3) -> float:
    """Cut size for particles of another density, King (2012) Eq. 4.145:
    d50c is proportional to (rho_s - rho_f)^(-m).

    d50c_ref in um (the result has the same unit); rho_ref, rho_new and rho_f in kg/m3
    (both solids denser than the fluid); m: 0.5 in the Stokes regime up to 1.0 in
    turbulent flow.
    """
    if not (math.isfinite(m) and 0.5 <= m <= 1.0):
        raise ValueError(f"Exponent m must lie from 0.5 (Stokes regime) to 1.0 (turbulent flow); "
                         f"got {m}.")
    for rho, name in ((rho_ref, "Reference density"), (rho_new, "New density")):
        if not rho > rho_f:
            raise ValueError(f"{name} ({rho} kg/m3) must be above the fluid density ({rho_f} kg/m3).")
    d50c = _positive(d50c_ref, "Reference cut size d50c (um)")
    return d50c * ((rho_new - rho_f) / (rho_ref - rho_f)) ** (-m)


def head_from_pressure(pressure_kpa: float, pulp_density_t_m3: float) -> float:
    """Feed head in m of slurry from the feed pressure: H = p/(rho_pulp*g), g = 9.81 m/s2.

    pressure_kpa: feed pressure in kPa (gauge); pulp_density_t_m3: pulp density in t/m3.
    """
    return _positive(pressure_kpa, "Feed pressure (kPa)") / (
        _positive(pulp_density_t_m3, "Pulp density (t/m3)") * G)


def plitt_pressure_kpa(q_m3_h: float, phi: float, Dc: float, Di: float, Do: float, Du: float, h: float,
                       kP: float = 1.0) -> float:
    """Pressure drop of one cyclone in kPa, Plitt (1976) pressure equation in its original units:
    dP = kP*1.88*Q^1.78*exp(0.0055*Cv)/(Dc^0.37*Di^0.94*h^0.28*(Du^2 + Do^2)^0.87), with Q in
    L/min, Dc, Di, Do, Du and h in cm and Cv the feed solids in % by volume; free discharge of
    both products. Source: L.R. Plitt, "A mathematical model of the hydrocyclone classifier",
    CIM Bulletin 69(776), 1976, as given on the SysCAD help page "Cyclone" (Plitt pressure drop).

    q_m3_h: feed to one cyclone in m3/h; phi: volume fraction of solids in the feed (0 to 1);
    Dc, Di, Do, Du, h: cyclone, inlet, vortex-finder and spigot diameters and the height from
    the vortex finder to the spigot, in m; kP: calibration factor (default 1.0). The
    conversion to Plitt's units happens here.
    """
    _check_dimensions(Dc, Di, Do, Du, h)
    q_l_min = _positive(q_m3_h, "Feed to one cyclone (m3/h)") * 1000.0 / 60.0
    cv = 100.0 * _fraction(phi, "Feed solids volume fraction phi")
    k = _positive(kP, "Calibration factor kP")
    dc, di, do, du, hh = (100.0 * size for size in (Dc, Di, Do, Du, h))
    return (k * 1.88 * q_l_min**1.78 * math.exp(0.0055 * cv)
            / (dc**0.37 * di**0.94 * hh**0.28 * (du**2 + do**2) ** 0.87))


def plitt_head_m(feed: Stream, Dc: float, Di: float, Do: float, Du: float, h: float, n_cyclones: int = 1,
                 kP: float = 1.0) -> float:
    """Feed head in m of slurry that the Plitt (1976) pressure equation (plitt_pressure_kpa)
    needs for `feed`: H = dP/(rho_pulp*g), g = 9.81 m/s2, as head_from_pressure.

    feed: the battery's feed Stream (t/h); Dc, Di, Do, Du, h in m; n_cyclones: cyclones in the
    battery (the feed divides equally); kP: calibration factor (default 1.0).
    """
    return head_from_pressure(_feed_pressure_kpa(feed, Dc, Di, Do, Du, h, n_cyclones, kP), feed.pulp_density_t_m3)


def _feed_pressure_kpa(feed: Stream, Dc: float, Di: float, Do: float, Du: float, h: float, n_cyclones: int,
                       kP: float) -> float:
    """plitt_pressure_kpa for `feed` divided equally over `n_cyclones` (sizes in m)."""
    if int(n_cyclones) != n_cyclones or n_cyclones < 1:
        raise ValueError(f"Number of cyclones must be a whole number of 1 or more; got {n_cyclones}.")
    if not feed.solids_tph > 0:
        raise ValueError("The feed carries no solids, so there is nothing to classify.")
    phi = feed.solids_volume_m3_h / feed.volume_flow_m3_h
    return plitt_pressure_kpa(feed.volume_flow_m3_h / int(n_cyclones), phi, Dc, Di, Do, Du, h, kP)


def calibrate_kP(measured_head_m: float, feed: Stream, Dc: float, Di: float, Do: float, Du: float, h: float,
                 n_cyclones: int = 1) -> float:
    """Calibration factor kP of Plitt's (1976) pressure equation from a measured feed head:
    kP = measured head / head with kP = 1 (plitt_head_m; the head is proportional to kP).

    measured_head_m: feed head measured on the plant, in m of slurry; feed: the battery's feed
    Stream (t/h); Dc, Di, Do, Du, h in m; n_cyclones: cyclones in the battery.
    """
    measured = _positive(measured_head_m, "Measured feed head (m)")
    return measured / plitt_head_m(feed, Dc, Di, Do, Du, h, n_cyclones, 1.0)


def _split(feed: Stream, c: np.ndarray, water: float,
           results: dict[str, Any]) -> tuple[Stream, Stream, dict[str, Any]]:
    """Split `feed` with c [n_size, n_type] and the water fraction to underflow; add c and
    the water fraction to `results`."""
    underflow, overflow = feed.split(c, water)
    return underflow, overflow, {**results, "c": c, "water_to_underflow": water}


def cyclone_simple(feed: Stream, d50c_um: float, si: float, bypass: float,
                   model: str = "rosin_rammler") -> tuple[Stream, Stream, dict[str, Any]]:
    """Split a feed with a given partition curve, King (2012) Eq. 4.146-4.160.

    feed: the feed Stream; d50c_um: corrected cut size in um; si: sharpness index d25/d75
    (0 to 1); bypass: fraction alpha of the feed that bypasses to the underflow (0 to 1);
    model: curve shape, a key of CURVES. Every particle type of a size class splits alike;
    the water splits like the bypass (fraction alpha to the underflow).

    Returns (underflow, overflow, results); results holds the curve model, d50c and
    d50c_types (um), SI, lam, the bypass, e and c (size classes x particle types) and
    water_to_underflow.
    """
    d50c = _positive(d50c_um, "Cut size d50c (um)")
    lam = lam_from_si(si, model)
    alpha = _fraction(bypass, "Bypass")
    e = CURVES[model].efficiency(feed.grid.rep / d50c, lam)
    e = np.repeat(e[:, None], len(feed.types), axis=1)
    results = {"model": model, "d50c": d50c, "d50c_types": np.full(len(feed.types), d50c),
               "SI": float(si), "lam": lam, "bypass": alpha, "e": e}
    return _split(feed, actual_partition(e, alpha), alpha, results)


def _check_dimensions(Dc: float, Di: float, Do: float, Du: float, h: float) -> None:
    """ValueError unless every size is above 0, Du < Do, and Di, Do and Du are below Dc."""
    for value, name in ((Dc, "Cyclone diameter Dc"), (Di, "Inlet diameter Di"),
                        (Do, "Vortex-finder diameter Do"), (Du, "Spigot diameter Du"),
                        (h, "Height h from the vortex finder to the spigot")):
        _positive(value, f"{name} (m)")
    if Du >= Do:
        raise ValueError(f"The spigot diameter Du ({Du:g} m) must be smaller than the vortex-finder "
                         f"diameter Do ({Do:g} m).")
    for value, name in ((Di, "inlet diameter Di"), (Do, "vortex-finder diameter Do"),
                        (Du, "spigot diameter Du")):
        if value >= Dc:
            raise ValueError(f"The {name} ({value:g} m) must be smaller than the cyclone diameter "
                             f"Dc ({Dc:g} m).")


def plitt_water_split(Dc: float, Do: float, Du: float, h: float, head_m: float, phi: float,
                      kS: float = 1.0) -> tuple[float, float]:
    """Plitt's volume split S and Rv, King (2012) Eq. 4.161-4.162.

    S = kS*3.79*(Du/Do)^3.31*(Du^2 + Do^2)^0.36*h^0.54*exp(0.54*phi)/(Dc^1.11*H^0.24) is
    the underflow/overflow volume ratio and Rv = S/(S + 1) the fraction of the slurry
    volume to the underflow. Dc, Do, Du, h in m; head_m: feed head H in m of slurry; phi:
    volume fraction of solids in the feed; kS: calibration factor (default 1.0).
    """
    s = (kS * 3.79 * (Du / Do) ** 3.31 * (Du**2 + Do**2) ** 0.36 * h**0.54 * math.exp(0.54 * phi)
         / (Dc**1.11 * head_m**0.24))
    return s, s / (s + 1.0)


def plitt_d50c(Dc: float, Di: float, Do: float, Du: float, h: float, q_m3_s: float, phi: float,
               rho_s: float, kD: float = 1.0, rho_f: float = WATER_KG_M3) -> float:
    """Plitt's corrected cut size in um, King (2012) Eq. 4.168:
    d50c = kD*2.69e3*Dc^0.46*Di^0.6*Do^1.21*exp(6.3*phi)/(Du^0.71*h^0.38*Q^0.45*(rho_s - rho_f)^0.5).

    Dc, Di, Do, Du, h in m; q_m3_s: feed rate Q to one cyclone in m3/s; phi: volume
    fraction of solids; rho_s, rho_f: solid and fluid densities in kg/m3; kD: calibration
    factor (default 1.0). The book does not print the units; SI units turn Plitt's original
    constant into the book's 2.69e3 and give d50c in um.
    """
    if not rho_s > rho_f:
        raise ValueError(f"Solid density ({rho_s:g} kg/m3) must be above the fluid density "
                         f"({rho_f:g} kg/m3) for the solids to classify.")
    return (kD * 2.69e3 * Dc**0.46 * Di**0.6 * Do**1.21 * math.exp(6.3 * phi)
            / (Du**0.71 * h**0.38 * q_m3_s**0.45 * (rho_s - rho_f) ** 0.5))


def plitt_lambda(Dc: float, h: float, q_m3_s: float, rv: float, kL: float = 1.0) -> float:
    """Plitt's sharpness lam = kL*2.96*(Dc^2*h/Q)^0.15*exp(-1.58*Rv), King (2012) Eq. 4.169.

    Dc, h in m; q_m3_s: feed rate Q to one cyclone in m3/s; rv: fraction of the slurry
    volume to the underflow; kL: calibration factor (default 1.0). (Eq. 4.170 of the book is not
    used: it disagrees with Eq. 4.155 and 4.169.)
    """
    return kL * 2.96 * (Dc**2 * h / q_m3_s) ** 0.15 * math.exp(-1.58 * rv)


def cyclone_plitt(feed: Stream, Dc: float, Di: float, Do: float, Du: float, h: float,
                  head_m: float, n_cyclones: int = 1, kS: float = 1.0, kD: float = 1.0,
                  kL: float = 1.0) -> tuple[Stream, Stream, dict[str, Any]]:
    """Split a feed in a battery of hydrocyclones with the Plitt model, King (2012)
    Eq. 4.161-4.172 and, for several particle types, Eq. 4.175-4.176.

    feed: the feed Stream (t/h); Dc, Di, Do, Du: cyclone, inlet, vortex-finder and
    spigot diameters in m; h: distance from the bottom of the vortex finder to the spigot
    in m; head_m: feed head H in m of slurry; n_cyclones: cyclones in the battery (the
    feed divides equally); kS, kD, kL: calibration factors (default 1.0).

    SI units throughout (lengths in m, Q in m3/s, densities in kg/m3, H in m of slurry;
    d50c comes out in um). The book does not print the units; SI units turn Plitt's
    original constants into the book's.

    Order: S, Rv, lam, d50c, e, Rf, c, products; nothing is iterated. Each particle type
    j gets its own d50c_j from its density; e_ij = 1 - exp(-0.693*(dp_i/d50c_j)^lam);
    Rf = (Rv - phi*E)/(1 - phi*E) (Eq. 4.167) with E = sum of e_ij*p_ij*(rho_mean/rho_j);
    c_ij = Rf + (1 - Rf)*e_ij; the fraction Rf of the water goes to the underflow.

    Returns (underflow, overflow, results); results holds the curve model
    ("rosin_rammler"), phi, Q (m3/s per cyclone), S, Rv, lam, SI, d50c (um, first
    particle type), d50c_types (um, one per type), E, Rf (also as bypass), e and c (size
    classes x particle types) and water_to_underflow.
    """
    _check_dimensions(Dc, Di, Do, Du, h)
    head = _positive(head_m, "Feed head H (m)")
    if int(n_cyclones) != n_cyclones or n_cyclones < 1:
        raise ValueError(f"Number of cyclones must be a whole number of 1 or more; got {n_cyclones}.")
    for value, name in ((kS, "kS"), (kD, "kD"), (kL, "kL")):
        _positive(value, f"Calibration factor {name}")
    if not feed.solids_tph > 0:
        raise ValueError("The feed carries no solids, so there is nothing to classify.")
    phi = feed.solids_volume_m3_h / feed.volume_flow_m3_h
    q = feed.volume_flow_m3_h / 3600.0 / int(n_cyclones)
    s, rv = plitt_water_split(Dc, Do, Du, h, head, phi, kS)
    lam = plitt_lambda(Dc, h, q, rv, kL)
    densities = np.array([1000.0 * t.density_t_m3 for t in feed.types])
    d50c = np.array([plitt_d50c(Dc, Di, Do, Du, h, q, phi, rho, kD) for rho in densities])
    e = efficiency_rr(feed.grid.rep[:, None] / d50c[None, :], lam)
    p = feed.solids / feed.solids_tph
    big_e = float(np.sum(e * p * 1000.0 * feed.mean_density_t_m3 / densities))
    rf = (rv - phi * big_e) / (1.0 - phi * big_e)  # King Eq. 4.167
    if not 0 <= rf <= 1:
        raise ValueError(f"The water split Rf = {rf:.3g} lies outside 0 to 1: the underflow volume "
                         "cannot carry the solids classified to it. Widen the spigot Du or lower "
                         "the solids content of the feed.")
    results = {"model": "rosin_rammler", "phi": phi, "Q": q, "S": s, "Rv": rv, "lam": lam,
               "SI": si_from_lam(lam, "rosin_rammler"), "d50c": float(d50c[0]), "d50c_types": d50c,
               "E": big_e, "Rf": rf, "bypass": rf, "e": e}
    return _split(feed, actual_partition(e, rf), rf, results)


def cyclone_plitt_flow(feed: Stream, Dc: float, Di: float, Do: float, Du: float, h: float, n_cyclones: int = 1,
                       kS: float = 1.0, kD: float = 1.0, kL: float = 1.0,
                       kP: float = 1.0) -> tuple[Stream, Stream, dict[str, Any]]:
    """A battery of Plitt hydrocyclones whose feed head comes from its own feed: the pressure drop
    of Plitt's (1976) pressure equation (plitt_pressure_kpa, with the calibration factor kP) gives
    H = dP/(rho_pulp*g), and cyclone_plitt (King (2012) Eq. 4.161-4.176) runs unchanged with it.

    feed: the feed Stream (t/h); Dc, Di, Do, Du, h in m; n_cyclones: cyclones in the battery;
    kS, kD, kL, kP: calibration factors (default 1.0). Returns (underflow, overflow, results);
    results are those of cyclone_plitt plus "head_m" (m of slurry), "pressure_kpa" (kPa) and "kP".
    """
    pressure = _feed_pressure_kpa(feed, Dc, Di, Do, Du, h, n_cyclones, kP)
    head = head_from_pressure(pressure, feed.pulp_density_t_m3)
    underflow, overflow, results = cyclone_plitt(feed, Dc, Di, Do, Du, h, head, n_cyclones, kS, kD, kL)
    return underflow, overflow, {**results, "head_m": head, "pressure_kpa": pressure, "kP": float(kP)}
