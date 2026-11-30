"""Bubbles in flotation, King Sec. 9.2-9.5: the rise velocity of a clean or loaded bubble,
and the collision, attachment and detachment of particles that give the flotation rate
constant.

SI units throughout: lengths in m, velocities in m/s, densities and bubble loads in kg/m3,
viscosity in Pa s, surface tension in N/m and times in s.
"""

import math
from dataclasses import dataclass

import numpy as np
from scipy.integrate import quad
from scipy.special import gammainc

G = 9.81  # acceleration of gravity (m/s2)
PHI_LIMIT = 1.14e4  # Phi from which CD is constant (King Eq. 9.58)
CD_LARGE = 0.98  # drag coefficient of a large bubble (King Eq. 9.58)
DAMPING = 0.5  # share of the old ratio Dbe/Dbh kept in each pass
TOLERANCE = 1e-10  # largest change of the ratio between passes at convergence
MAX_PASSES = 1000
SHAPES: tuple[str, ...] = ("cube", "sphere")

# King Example 9.1: a butanol solution (Prompt 21).
EXAMPLE_9_1: dict[str, float] = {"rho": 999.1, "mu": 0.001, "sigma_s": 0.052}
EXAMPLE_9_1_BUBBLES_M: tuple[float, ...] = (0.5e-3, 12e-3, 2e-3)
# King Example 9.2: a 0.5 mm bubble carrying 5 galena cubes of 100 um.
EXAMPLE_9_2: dict[str, float | int | str] = {"d_be": 0.5e-3, "n_particles": 5, "size_m": 100e-6,
                                             "rho_particle": 7500.0, "shape": "cube"}
# King Example 9.3: galena on a 0.5 mm bubble; Ub is the book's value.
EXAMPLE_9_3: dict[str, float] = {"dp": 100e-6, "db": 0.5e-3, "ub": 0.016, "vt": 0.022, "gv": 0.013, "tau_b": 5.0,
                                 "mean": 0.1, "variance": 0.09}


def _check_positive(value: float, name: str) -> None:
    """ValueError unless `value` is a finite number above 0."""
    if not (math.isfinite(value) and value > 0):
        raise ValueError(f"{name} must be above 0; got {value}.")


def _check_liquid(rho: float, mu: float) -> None:
    """ValueError unless the liquid density and viscosity are above 0."""
    _check_positive(rho, "The liquid density rho (kg/m3)")
    _check_positive(mu, "The viscosity mu (Pa s)")


def _check_load(load: float, rho: float) -> None:
    """ValueError unless the bubble load lies from 0 to below the liquid density."""
    if not (math.isfinite(load) and 0.0 <= load < rho):
        raise ValueError(f"The bubble load L*Lmax (kg/m3) must lie from 0 to below the liquid density {rho:g} "
                         f"kg/m3, or the bubble sinks; got {load}.")


# ---- A: bubble rise velocity (King Sec. 9.4) ----------------------------------------------------


@dataclass(frozen=True)
class BubbleRise:
    """The rise of one bubble: Morton number Mo, Phi, drag coefficient CD, ratio Dbe/Dbh, rise
    velocity Ub (m/s), Reynolds number Re, Ta, the passes of the iteration and whether it
    converged."""

    mo: float
    phi: float
    cd: float
    ratio: float
    ub: float
    re: float
    ta: float
    passes: int
    converged: bool


def morton_number(rho: float, mu: float, sigma_s: float) -> float:
    """Morton number, King (2012) Eq. 9.54: Mo = g mu^4/(rho sigma_s^3).

    rho: liquid density (kg/m3); mu: viscosity (Pa s); sigma_s: surface tension (N/m).
    """
    _check_liquid(rho, mu)
    _check_positive(sigma_s, "The surface tension sigma_s (N/m)")
    return G * mu**4 / (rho * sigma_s**3)


def phi_number(d_be: float, rho: float, mu: float, load: float = 0.0) -> float:
    """Phi of King (2012) Eq. 9.59: Phi = (4/3)(rho - L Lmax) rho g Dbe^3/mu^2.

    d_be: equivalent bubble diameter (m); rho: liquid density (kg/m3); mu: viscosity (Pa s);
    load: bubble load L Lmax per unit bubble volume (kg/m3, 0 for a clean bubble).
    """
    _check_positive(d_be, "The bubble diameter Dbe (m)")
    _check_liquid(rho, mu)
    _check_load(load, rho)
    return 4.0 / 3.0 * (rho - load) * rho * G * d_be**3 / mu**2


def drag_coefficient(phi: float) -> float:
    """Drag coefficient of a bubble, King (2012) Eq. 9.58:
    CD = 0.28 {[(1 + 0.0921 Phi^0.5)^0.5 + 1]/[(1 + 0.0921 Phi^0.5)^0.5 - 1]}^2 for Phi < 1.14e4,
    else 0.98.

    phi: Phi of Eq. 9.59 (-).
    """
    _check_positive(phi, "Phi")
    if phi >= PHI_LIMIT:
        return CD_LARGE
    s = math.sqrt(1.0 + 0.0921 * math.sqrt(phi))
    return 0.28 * ((s + 1.0) / (s - 1.0)) ** 2


def diameter_ratio(ta: float) -> float:
    """Ratio of the equivalent to the horizontal bubble diameter, King (2012) Eq. 9.50:
    Dbe/Dbh = (1 + 0.60 Ta^3)/(1 + Ta^3).

    ta: Ta = Re Mo^0.23 of Eq. 9.51 (-).
    """
    return (1.0 + 0.60 * ta**3) / (1.0 + ta**3)


def particle_volume(size_m: float, shape: str = "cube") -> float:
    """Volume (m3) of one particle: a cube of side `size_m` (m) or a sphere of diameter `size_m`."""
    _check_positive(size_m, "The particle size (m)")
    if shape not in SHAPES:
        raise ValueError(f"The particle shape must be one of {', '.join(SHAPES)}; got '{shape}'.")
    return size_m**3 if shape == "cube" else math.pi / 6.0 * size_m**3


def bubble_load(n_particles: float, size_m: float, rho_particle: float, d_be: float, shape: str = "cube") -> float:
    """Bubble load L Lmax (kg/m3): the mass of the attached particles per unit bubble volume.

    n_particles: number of particles on the bubble (0 or more); size_m: particle size (m);
    rho_particle: particle density (kg/m3); d_be: equivalent bubble diameter (m); shape: "cube"
    or "sphere".
    """
    if not (math.isfinite(n_particles) and n_particles >= 0):
        raise ValueError(f"The number of particles on the bubble must be 0 or more; got {n_particles}.")
    _check_positive(rho_particle, "The particle density (kg/m3)")
    _check_positive(d_be, "The bubble diameter Dbe (m)")
    return n_particles * particle_volume(size_m, shape) * rho_particle / (math.pi / 6.0 * d_be**3)


def rise_velocity(d_be: float, rho: float, mu: float, sigma_s: float, load: float = 0.0) -> BubbleRise:
    """Rise velocity of a clean or loaded bubble, King (2012) Eq. 9.50-9.59:
    Ub = (Dbe/Dbh)[4(rho - L Lmax) g Dbe/(3 CD rho)]^0.5 (Eq. 9.55), with CD from Phi (Eq. 9.58-9.59)
    and Dbe/Dbh from Ta = Re Mo^0.23, Re = Dbe Ub rho/mu (Eq. 9.50-9.51, 9.54).

    Ub and the ratio depend on each other: starting at a ratio of 1, the ratio is damped by
    half each pass until it changes by less than 1e-10.

    d_be: equivalent bubble diameter (m); rho: liquid density (kg/m3); mu: viscosity (Pa s);
    sigma_s: surface tension (N/m); load: bubble load L Lmax (kg/m3, 0 for a clean bubble).
    """
    mo = morton_number(rho, mu, sigma_s)
    phi = phi_number(d_be, rho, mu, load)
    cd = drag_coefficient(phi)
    still = math.sqrt(4.0 * (rho - load) * G * d_be / (3.0 * cd * rho))  # Ub at a ratio of 1
    ratio, passes, converged = 1.0, 0, False
    while passes < MAX_PASSES and not converged:
        passes += 1
        ta = d_be * ratio * still * rho / mu * mo**0.23
        new = DAMPING * ratio + (1.0 - DAMPING) * diameter_ratio(ta)
        converged = abs(new - ratio) < TOLERANCE
        ratio = new
    ub = ratio * still
    re = d_be * ub * rho / mu
    return BubbleRise(mo, phi, cd, ratio, ub, re, re * mo**0.23, passes, converged)


# ---- B: collision and attachment (King Sec. 9.2-9.5) --------------------------------------------


@dataclass(frozen=True)
class Collision:
    """Collision of particles with a bubble: bubble Reynolds number Re_b, rp = Rp/Rb, alpha,
    the sliding velocity Ub_star (m/s) and the collision efficiency EC."""

    re_b: float
    rp: float
    alpha: float
    ub_star: float
    ec: float


@dataclass(frozen=True)
class Attachment:
    """Attachment by sliding: theta_p and theta_L (rad), the longest sliding time ts_max (s), the
    attachment efficiency EA and the fraction of particles that can never attach."""

    theta_p: float
    theta_l: float
    ts_max: float
    ea: float
    never: float


@dataclass(frozen=True)
class Capture:
    """The flotation rate constant K (1/s) with its collision, attachment and detachment
    (efficiency ED) parts."""

    collision: Collision
    attachment: Attachment
    ed: float
    k: float


def _check_radii(rp_m: float, rb_m: float) -> None:
    """ValueError unless the particle and bubble radii are above 0."""
    _check_positive(rp_m, "The particle radius Rp (m)")
    _check_positive(rb_m, "The bubble radius Rb (m)")


def collision(rp_m: float, rb_m: float, ub: float, rho: float, mu: float) -> Collision:
    """Collision efficiency of particles with a rising bubble, King (2012) Eq. 9.8, 9.14 and
    9.25-9.26: Re_b = 2 Rb Ub rho/mu; alpha = exp(-(4 Re_b^0.72/45)(rp/(1 + rp)));
    Ub_star = Ub (1.5(1 - alpha + alpha rp) + (0.5 - 0.75 alpha) rp^2);
    EC = 3(1 - alpha) rp + 1.5 alpha rp^2, with rp = Rp/Rb.

    rp_m, rb_m: particle and bubble radii (m); ub: bubble rise velocity (m/s); rho: liquid
    density (kg/m3); mu: viscosity (Pa s).
    """
    _check_radii(rp_m, rb_m)
    _check_positive(ub, "The bubble rise velocity Ub (m/s)")
    _check_liquid(rho, mu)
    rp = rp_m / rb_m
    re_b = 2.0 * rb_m * ub * rho / mu
    alpha = math.exp(-(4.0 * re_b**0.72 / 45.0) * (rp / (1.0 + rp)))
    ub_star = ub * (1.5 * (1.0 - alpha + alpha * rp) + (0.5 - 0.75 * alpha) * rp**2)
    ec = 3.0 * (1.0 - alpha) * rp + 1.5 * alpha * rp**2
    return Collision(re_b, rp, alpha, ub_star, ec)


def contact_angles(rp_m: float, rb_m: float) -> tuple[float, float]:
    """(theta_p, theta_L) in rad: theta_p = Rp/(Rb + Rp) and theta_L = pi/2 + theta_p, the
    angle at which a sliding particle leaves a bubble that is less than half loaded
    (King Sec. 9.3, Eq. 9.27-9.28).

    rp_m, rb_m: particle and bubble radii (m).
    """
    _check_radii(rp_m, rb_m)
    theta_p = rp_m / (rb_m + rp_m)
    return theta_p, math.pi / 2.0 + theta_p


def sliding_time(thc: float | np.ndarray, rp_m: float, rb_m: float, ub_star: float,
                 vt: float) -> float | np.ndarray:
    """Time a particle that collides at angle thc slides on the bubble, King (2012) Eq. 9.27-9.28:
    ts = (Rb + Rp)/(2(Ub_star + vT)) ln{[(1 - cos theta_L)/(1 + cos theta_L)]
    [(1 + cos(thc + theta_p))/(1 - cos(thc + theta_p))]}, 0 when the log argument is 1 or less.

    thc: collision angle (rad, 0 to pi/2); rp_m, rb_m: particle and bubble radii (m);
    ub_star: sliding velocity of Eq. 9.25-9.26 (m/s); vt: particle settling velocity (m/s).
    """
    if not (math.isfinite(vt) and vt >= 0):
        raise ValueError(f"The particle settling velocity vT (m/s) must be 0 or more; got {vt}.")
    if not (math.isfinite(ub_star) and ub_star + vt > 0):
        raise ValueError(f"Ub_star + vT (m/s) must be above 0; got {ub_star + vt}.")
    theta_p, theta_l = contact_angles(rp_m, rb_m)
    angle = np.asarray(thc, dtype=float) + theta_p
    arg = (1.0 - math.cos(theta_l)) / (1.0 + math.cos(theta_l)) * (1.0 + np.cos(angle)) / (1.0 - np.cos(angle))
    ts = np.where(arg > 1.0, (rb_m + rp_m) / (2.0 * (ub_star + vt)) * np.log(np.maximum(arg, 1.0)), 0.0)
    return float(ts) if np.ndim(thc) == 0 else ts


def gamma_parameters(mean: float, variance: float) -> tuple[float, float]:
    """(beta, tau) of the gamma distribution of induction times, King (2012) Eq. 9.36-9.40:
    beta = mean^2/variance, tau = variance/mean.

    mean: mean induction time (s); variance: variance of the induction times (s2).
    """
    _check_positive(mean, "The mean induction time (s)")
    _check_positive(variance, "The variance of the induction times (s2)")
    return mean**2 / variance, variance / mean


def induction_cdf(t: float | np.ndarray, mean: float, variance: float) -> float | np.ndarray:
    """Fraction of particles whose induction time is t or less, King (2012) Eq. 9.36-9.40:
    F(t) = P(beta, t/tau), the regularised lower incomplete gamma function (scipy gammainc).

    t: time (s, 0 or more); mean: mean induction time (s); variance: its variance (s2).
    """
    beta, tau = gamma_parameters(mean, variance)
    f = gammainc(beta, np.maximum(np.asarray(t, dtype=float), 0.0) / tau)
    return float(f) if np.ndim(t) == 0 else f


def attachment(rp_m: float, rb_m: float, ub_star: float, vt: float, mean: float, variance: float) -> Attachment:
    """Attachment efficiency by sliding, King (2012) Eq. 9.44:
    EA = integral from 0 to pi/2 of cos(thc) F(ts(thc)) dthc, with ts of Eq. 9.27-9.28 and F of
    Eq. 9.36-9.40; ts_max = ts(0) and the fraction that can never attach is 1 - F(ts_max).

    rp_m, rb_m: particle and bubble radii (m); ub_star: sliding velocity (m/s); vt: particle
    settling velocity (m/s); mean: mean induction time (s); variance: its variance (s2).
    """
    theta_p, theta_l = contact_angles(rp_m, rb_m)
    gamma_parameters(mean, variance)

    def integrand(thc: float) -> float:
        """cos(theta_c) times the share attached within the sliding time at theta_c (Eq. 9.44)."""
        return math.cos(thc) * induction_cdf(sliding_time(thc, rp_m, rb_m, ub_star, vt), mean, variance)

    ea = quad(integrand, 0.0, math.pi / 2.0, limit=200)[0]
    ts_max = sliding_time(0.0, rp_m, rb_m, ub_star, vt)
    return Attachment(theta_p, theta_l, ts_max, ea, 1.0 - induction_cdf(ts_max, mean, variance))


def detachment(dp_m: float, dp_max_m: float | None = None) -> float:
    """Detachment efficiency, King (2012) Eq. 9.65: ED = (dp/dp_max)^1.5 when the largest
    floatable size dp_max is given, else 0; ED is at most 1.

    dp_m: particle diameter (m); dp_max_m: largest particle that stays attached (m) or None.
    """
    _check_positive(dp_m, "The particle diameter dp (m)")
    if dp_max_m is None:
        return 0.0
    _check_positive(dp_max_m, "The largest floatable size dp_max (m)")
    return min((dp_m / dp_max_m) ** 1.5, 1.0)


def rate_constant(dp_m: float, db_m: float, ub: float, vt: float, gv: float, tau_b: float, mean: float,
                  variance: float, rho: float = EXAMPLE_9_1["rho"], mu: float = EXAMPLE_9_1["mu"],
                  dp_max_m: float | None = None) -> Capture:
    """Flotation rate constant, King (2012) Eq. 9.33-9.34:
    K = 1.5(1 + rp)^2 (Ub + vT) EC EA (1 - ED) Gv tau_b/(2 Rb), with EC (Eq. 9.8, 9.14), EA
    (Eq. 9.44) and ED (Eq. 9.65).

    dp_m, db_m: particle and bubble diameters (m); ub: bubble rise velocity (m/s); vt: particle
    settling velocity (m/s); gv: aeration rate (m3 of air per m3 of pulp per s); tau_b: bubble
    residence time in the pulp (s); mean, variance: of the induction times (s, s2); rho: liquid
    density (kg/m3); mu: viscosity (Pa s); dp_max_m: largest floatable size (m) or None.
    """
    _check_positive(gv, "The aeration rate Gv (1/s)")
    _check_positive(tau_b, "The bubble residence time tau_b (s)")
    rp_m, rb_m = dp_m / 2.0, db_m / 2.0
    col = collision(rp_m, rb_m, ub, rho, mu)
    att = attachment(rp_m, rb_m, col.ub_star, vt, mean, variance)
    ed = detachment(dp_m, dp_max_m)
    k = 1.5 * (1.0 + col.rp) ** 2 * (ub + vt) * col.ec * att.ea * (1.0 - ed) * gv * tau_b / (2.0 * rb_m)
    return Capture(col, att, ed, k)
