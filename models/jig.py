"""Jig stratification, King (2012) Sec. 7.3: the stratification of a bed of particles of
several densities, the velocity profile of a continuous jig and the split of the bed into a
light and a heavy product at a cut height.

h is the relative height in the bed (0 = bottom, 1 = top); C_i is the volume fraction of
density component i; alpha is the stratification constant (m3/kg; about 0.001 poor to 0.5
very sharp). Densities are in kg/m3. The model is for one particle size: size effects are
not modelled.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from scipy.special import expit

from models.stream import Stream

ArrayLike = Sequence[float] | np.ndarray

N_POINTS = 2001
H = np.linspace(0.0, 1.0, N_POINTS)  # relative height in the bed (-)
TOLERANCE = 1e-10  # largest change of rho_bar (kg/m3) between passes at convergence
DAMPING = 0.5  # share of the old rho_bar kept in each pass
MAX_PASSES = 20000
PRODUCTS: tuple[str, ...] = ("light", "heavy")
_DH = 1.0 / (N_POINTS - 1)
_SIMPSON = np.where(np.arange(N_POINTS) % 2 == 1, 4.0, 2.0) * _DH / 3.0  # composite Simpson weights on H
_SIMPSON[[0, -1]] = _DH / 3.0
# King Fig. 7.7 values (Prompt 20): two components in a batch jig, cut at 0.8.
FIG_7_7: dict[str, Any] = {"densities": (3300.0, 2670.0), "cf": (0.8, 0.2), "alpha": 0.02, "cut_height": 0.8,
                           "delta": 0.0}


def simpson_integral(f: np.ndarray) -> np.ndarray:
    """Integral of f over h from 0 to 1 on the points H by Simpson's rule (along the last axis)."""
    return f @ _SIMPSON


def cumulative_integral(f: np.ndarray) -> np.ndarray:
    """Integral of f from 0 to each point of H (along the last axis), by Simpson's rule: each
    interval from the parabola through its pair of intervals, so that every pair adds up to the
    composite rule (as scipy.integrate.cumulative_simpson for equal steps)."""
    a, b, c = f[..., 0:-1:2], f[..., 1::2], f[..., 2::2]
    parts = np.empty(f.shape[:-1] + (N_POINTS - 1,))
    parts[..., 0::2] = 5.0 * a + 8.0 * b - c
    parts[..., 1::2] = -a + 8.0 * b + 5.0 * c
    out = np.zeros(f.shape)
    out[..., 1:] = np.cumsum(parts, axis=-1) * (_DH / 12.0)
    return out


def _check_alpha(alpha: float) -> None:
    """ValueError unless the stratification constant is a finite number above 0."""
    if not (math.isfinite(alpha) and alpha > 0):
        raise ValueError(f"The stratification constant alpha (m3/kg) must be above 0; got {alpha}.")


def _check_fraction(value: float, name: str) -> None:
    """ValueError unless `value` lies between 0 and 1."""
    if not (math.isfinite(value) and 0.0 <= value <= 1.0):
        raise ValueError(f"{name} must lie between 0 and 1; got {value}.")


def velocity_profile(h: float | ArrayLike, kappa: float | None = None) -> np.ndarray:
    """Flow velocity profile of a continuous jig, King (2012) Eq. 7.43-7.48:
    v(h) = kappa h + (1 - kappa) h^2.

    h: relative height (0-1); kappa: shape of the profile (0 to 1, 1 = linear). kappa None
    means no velocity profile (a batch jig): v = 1 at every height.
    """
    heights = np.asarray(h, dtype=float)
    if kappa is None:
        return np.ones_like(heights)
    _check_fraction(kappa, "The velocity profile constant kappa")
    return kappa * heights + (1.0 - kappa) * heights**2


def _binary_log_constant(alpha: float, rho_heavy: float, rho_light: float, cf_heavy: float) -> tuple[float, float]:
    """(a, ln R) of the two-component bed, King (2012) Eq. 7.32-7.34, in a form that does not
    overflow for a sharp bed."""
    _check_alpha(alpha)
    if not (math.isfinite(rho_light) and 0 < rho_light < rho_heavy and math.isfinite(rho_heavy)):
        raise ValueError(f"The heavy density ({rho_heavy} kg/m3) must be above the light density "
                         f"({rho_light} kg/m3), and both above 0.")
    if not 0 < cf_heavy < 1:
        raise ValueError(f"The feed fraction of the heavy component must lie between 0 and 1; got {cf_heavy}.")
    a = alpha * (rho_heavy - rho_light)
    return a, a + math.log1p(-math.exp(-a * cf_heavy)) - math.log(math.expm1(a * (1.0 - cf_heavy)))


def binary_constant(alpha: float, rho_heavy: float, rho_light: float, cf_heavy: float) -> float:
    """The constant R of a two-component bed, King (2012) Eq. 7.32-7.34:
    R = exp(a)(1 - exp(-a Cf1))/(exp(a Cf2) - 1), a = alpha (rho1 - rho2).

    alpha: stratification constant (m3/kg); rho_heavy, rho_light: densities rho1 > rho2
    (kg/m3); cf_heavy: feed volume fraction Cf1 of the heavy component (0-1), Cf2 = 1 - Cf1.
    """
    return math.exp(min(_binary_log_constant(alpha, rho_heavy, rho_light, cf_heavy)[1], 709.0))


def binary_profile(h: float | ArrayLike, alpha: float, rho_heavy: float, rho_light: float,
                   cf_heavy: float) -> float | np.ndarray:
    """Volume fraction of the heavy component at height h in a two-component bed, King (2012)
    Eq. 7.32-7.34: C1(h) = R exp(-a h)/(1 + R exp(-a h)).

    h: relative height (0 = bottom, 1 = top); alpha (m3/kg), densities (kg/m3) and cf_heavy
    as in binary_constant.
    """
    a, log_r = _binary_log_constant(alpha, rho_heavy, rho_light, cf_heavy)
    c1 = expit(log_r - a * np.asarray(h, dtype=float))
    return float(c1) if np.ndim(h) == 0 else c1


def volume_fractions(masses: ArrayLike, densities_kg_m3: ArrayLike) -> np.ndarray:
    """Volume fractions (sum 1) from mass fractions (any scale, 0 or more) and densities (kg/m3)."""
    masses, rho = _components(masses, densities_kg_m3, "mass fractions")
    volumes = masses / rho
    return volumes / volumes.sum()


def mass_fractions(volumes: ArrayLike, densities_kg_m3: ArrayLike) -> np.ndarray:
    """Mass fractions (sum 1) from volume fractions (any scale, 0 or more) and densities (kg/m3)."""
    volumes, rho = _components(volumes, densities_kg_m3, "volume fractions")
    masses = volumes * rho
    return masses / masses.sum()


def _components(fractions: ArrayLike, densities_kg_m3: ArrayLike, name: str) -> tuple[np.ndarray, np.ndarray]:
    """Fractions and densities as arrays; ValueError for a bad component table."""
    cf = np.asarray(fractions, dtype=float)
    rho = np.asarray(densities_kg_m3, dtype=float)
    if cf.ndim != 1 or cf.shape != rho.shape or cf.size == 0:
        raise ValueError("Give one density and one feed fraction for each component.")
    if not np.all(np.isfinite(rho) & (rho > 0)):
        raise ValueError("Every component density (kg/m3) must be above 0.")
    if not np.all(np.isfinite(cf) & (cf >= 0)) or cf.sum() <= 0:
        raise ValueError(f"The feed {name} must be 0 or more, with at least one above 0.")
    return cf, rho


@dataclass(frozen=True)
class Stratification:
    """A stratified bed: densities (kg/m3), feed volume fractions Cf, alpha (m3/kg), kappa
    (None = no velocity profile), the volume fractions C[i, k] at heights H[k], the mean
    density rho_bar(h) (kg/m3), the number of passes and whether the iteration converged."""

    densities: np.ndarray
    cf: np.ndarray
    alpha: float
    kappa: float | None
    c: np.ndarray
    rho_bar: np.ndarray
    passes: int
    converged: bool

    @property
    def v(self) -> np.ndarray:
        """The velocity profile v(H) that weights the integrals (1 for a batch jig)."""
        return velocity_profile(H, self.kappa)


def perfect_bed(densities_kg_m3: np.ndarray, cf: np.ndarray) -> np.ndarray:
    """rho_bar(H) (kg/m3) of the perfectly stratified bed: the heaviest component at the
    bottom, each in a layer as thick as its feed volume fraction."""
    order = np.argsort(-densities_kg_m3, kind="stable")
    tops = np.cumsum(cf[order])
    layer = np.minimum(np.searchsorted(tops, H, side="left"), len(order) - 1)
    return densities_kg_m3[order][layer]


def _profiles(rho: np.ndarray, log_cf: np.ndarray, alpha: float, rho_bar: np.ndarray, w: np.ndarray,
              w_mean: float) -> np.ndarray:
    """C[i, k] for the mean density rho_bar, King (2012) Eq. 7.24-7.27 and 7.41-7.42: C_i is
    proportional to Cf_i exp(-alpha rho_i h + alpha int_0^h rho_bar du), each scaled so that its
    flow-weighted mean is Cf_i, then normalised to sum to 1 at every h (in logs, so that a
    sharp bed does not underflow)."""
    potential = alpha * (cumulative_integral(rho_bar)[None, :] - rho[:, None] * H[None, :])
    peak = potential.max(axis=1, keepdims=True)
    log_mean = peak[:, 0] + np.log(simpson_integral(np.exp(potential - peak) * w) / w_mean)
    log_c = log_cf[:, None] + potential - log_mean[:, None]
    c = np.exp(log_c - log_c.max(axis=0, keepdims=True))
    return c / c.sum(axis=0, keepdims=True)


def stratify(densities_kg_m3: ArrayLike, cf: ArrayLike, alpha: float, kappa: float | None = None) -> Stratification:
    """The stratified bed of several density components by iteration, King (2012)
    Eq. 7.24-7.27 and 7.41-7.42; with a velocity profile, the continuous jig of
    Eq. 7.43-7.48.

    densities_kg_m3: density of each component (kg/m3); cf: feed volume fraction of each
    (0 or more, adding up to 1); alpha: stratification constant (m3/kg); kappa: velocity
    profile constant (0-1), None for no profile. rho_bar(h) = sum C_i rho_i starts from the
    perfectly stratified bed and is damped by half each pass until it changes by less than
    1e-10 kg/m3. With a profile v(h) the integrals are weighted by v, so the flow-weighted
    mean of C_i is Cf_i. 2001 points on h, Simpson's rule.
    """
    fractions, rho = _components(cf, densities_kg_m3, "volume fractions")
    if abs(fractions.sum() - 1.0) > 1e-6:
        raise ValueError(f"The feed volume fractions must add up to 1; they add up to {fractions.sum():.6g}.")
    _check_alpha(alpha)
    fractions = fractions / fractions.sum()
    w = velocity_profile(H, kappa)
    w_mean = float(simpson_integral(w))
    with np.errstate(divide="ignore"):
        log_cf = np.log(fractions)
    rho_bar = perfect_bed(rho, fractions)
    for passes in range(1, MAX_PASSES + 1):
        c = _profiles(rho, log_cf, alpha, rho_bar, w, w_mean)
        new = DAMPING * rho_bar + (1.0 - DAMPING) * (rho @ c)
        change = float(np.max(np.abs(new - rho_bar)))
        rho_bar = new
        if change < TOLERANCE:
            break
    return Stratification(rho, fractions, alpha, kappa, c, rho_bar, passes, change < TOLERANCE)


@dataclass(frozen=True)
class JigSplit:
    """The split of a bed at cut_height with a mixed zone of half-width delta: the light-product
    yield by mass and each component's recovery to the light product (fractions 0-1; NaN for a
    component absent from the feed)."""

    cut_height: float
    delta: float
    yield_light: float
    recoveries: np.ndarray

    @property
    def yield_heavy(self) -> float:
        """Heavy-product yield by mass (0-1)."""
        return 1.0 - self.yield_light


def _light_share(f: np.ndarray, low: float, high: float) -> np.ndarray:
    """[0.5 int(low..high) f dh + int(high..1) f dh]/int(0..1) f dh for each row of f, from the
    cumulative Simpson integral; NaN for a row whose whole integral is 0."""
    cum = np.atleast_2d(cumulative_integral(f))
    total = cum[:, -1]
    ends = np.array([np.interp(low, H, row) + np.interp(high, H, row) for row in cum])
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(total > 0, 1.0 - ends / (2.0 * total), np.nan)


def split(bed: Stratification, cut_height: float, delta: float = 0.0) -> JigSplit:
    """Light and heavy products of a stratified bed, King (2012) Eq. 7.49-7.51:
    Y = [0.5 int(hs-delta..hs+delta) rho_bar v dh + int(hs+delta..1) rho_bar v dh]
        / int(0..1) rho_bar v dh,
    and the same with C_i for the recovery R_i of each component to the light product.

    cut_height: splitter height hs (0-1); delta: half-width of the mixed zone (0-0.5); the
    mixed zone is cut off at the bottom and the top of the bed.
    """
    _check_fraction(cut_height, "The cut height hs")
    if not (math.isfinite(delta) and 0.0 <= delta <= 0.5):
        raise ValueError(f"The half-width delta of the mixed zone must lie between 0 and 0.5; got {delta}.")
    low, high = max(cut_height - delta, 0.0), min(cut_height + delta, 1.0)
    v = bed.v
    yield_light = float(_light_share(bed.rho_bar * v, low, high)[0])
    return JigSplit(cut_height, delta, yield_light, _light_share(bed.c * v[None, :], low, high))


def jig(feed: Stream, alpha: float, cut_height: float, delta: float = 0.0, continuous: bool = False,
        kappa: float = 0.5) -> tuple[Stream, Stream, dict[str, Any]]:
    """A jig, King (2012) Sec. 7.3, Eq. 7.24-7.27 and 7.41-7.51: every particle type of `feed`
    is a density component, with Cf its share of the volume (t/h / density) of the whole feed;
    the bed stratifies and splits at the cut height.

    alpha: stratification constant (m3/kg); cut_height: splitter height hs (0-1); delta:
    half-width of the mixed zone (0-0.5); continuous: weight the bed by the velocity profile
    of kappa (0-1). The model is for one particle size: every size class of a type splits
    alike (size effects are not modelled). The water splits like the solids (without solids
    it goes to the heavy product). Returns (light, heavy, results).
    """
    if feed.solids_tph <= 0:
        light, heavy = feed.split(0.0, 0.0)
        return light, heavy, {"light_yield_pct": 0.0, "recovery_to_light_by_type": {}, "passes": 0, "warnings": []}
    rho = 1000.0 * np.array([t.density_t_m3 for t in feed.types])
    volume = feed.type_tph / rho
    bed = stratify(rho, volume / volume.sum(), alpha, kappa if continuous else None)
    cut = split(bed, cut_height, delta)
    r = np.nan_to_num(cut.recoveries)
    c = np.tile(r, (feed.grid.n, 1))
    to_light = float((feed.solids * c).sum() / feed.solids_tph)
    light, heavy = feed.split(c, to_light)
    warnings = [] if bed.converged else [f"The jig stratification did not converge in {bed.passes} passes."]
    return light, heavy, {"light_yield_pct": 100.0 * to_light, "passes": bed.passes, "warnings": warnings,
                          "recovery_to_light_by_type": dict(zip(feed.type_names, r))}
