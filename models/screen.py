"""Vibrating screen: the Karra model, King (2012) Sec. 4.2, Eq. 4.30-4.48.

c(dp) is the fraction of the feed of size dp that goes to the OVERSIZE. The aperture h,
the effective aperture hT, the wire diameter dw and the cut size d50 are in mm; flows in
t/h; capacities in t/h per m2; screen length and width in m; bulk density in kg/m3.
P(x) is the fraction of the feed passing size x, interpolated linearly against ln(size)
between the feed's % passing at its meshes.
"""

import math
from typing import Any

import numpy as np

from models.sizes import DATA_DIR, ArrayLike
from models.stream import Stream

TABLE_10_1 = DATA_DIR / "table_10_1_screen.csv"
A_FORM_CHANGE_MM = 51.0  # A changes form at hT = 51 mm
LARGEST_DECK = 10  # D = 1.1 - 0.1*S stays above 0 up to the tenth deck
WET_RANGES: tuple[tuple[float, float, float], ...] = (
    # (upper limit of T, a, b): E = a + b*T for T below the limit, 1.26*hT = T
    (1.0, 1.0, 0.0), (2.0, 0.0, 1.0), (4.0, 1.5, 0.25), (6.0, 2.5, 0.0), (10.0, 3.25, -0.125),
    (12.0, 4.5, -0.25), (16.0, 2.1, -0.05), (24.0, 1.5, -0.0125), (32.0, 1.35, -0.00625),
    (math.inf, 1.15, 0.0),
)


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


def effective_aperture(aperture_mm: float, wire_mm: float, angle_deg: float) -> float:
    """Effective aperture hT in mm, King (2012) Eq. 4.31: hT = (h + dw)*cos(theta) - dw.

    aperture_mm: aperture h in mm; wire_mm: wire diameter dw in mm (0 or more);
    angle_deg: deck angle theta in degrees, 0 to below 90.
    """
    h = _positive(aperture_mm, "Aperture (mm)")
    if not (math.isfinite(wire_mm) and wire_mm >= 0):
        raise ValueError(f"Wire diameter (mm) must be 0 or more; got {wire_mm}.")
    if not (math.isfinite(angle_deg) and 0 <= angle_deg < 90):
        raise ValueError(f"Deck angle (degrees) must lie from 0 to below 90; got {angle_deg}.")
    ht = (h + wire_mm) * math.cos(math.radians(angle_deg)) - wire_mm
    if not ht > 0:
        raise ValueError(f"The effective aperture hT = (h + dw)*cos(angle) - dw is {ht:.4g} mm: "
                         "reduce the deck angle or the wire diameter, or widen the aperture.")
    return ht


def standard_open_area(aperture_mm: float) -> float:
    """Standard open area in % for aperture h in mm, King (2012) Sec. 4.2 (Karra model):
    21.5*log10(h) + 37."""
    return 21.5 * math.log10(_positive(aperture_mm, "Aperture (mm)")) + 37.0


def woven_wire_open_area(aperture_mm: float, wire_mm: float) -> float:
    """Open area in % of woven wire cloth, King (2012) Sec. 4.2 (Karra model):
    100*(h/(h + dw))^2, with aperture h and wire diameter dw in mm."""
    h = _positive(aperture_mm, "Aperture (mm)")
    return 100.0 * (h / (h + wire_mm)) ** 2


def factor_a(ht_mm: float, aperture_mm: float, wire_mm: float) -> float:
    """Basic capacity A in t/h per m2 for woven wire, King (2012) Sec. 4.2 (Karra model).

    A = 12.13*hT^0.32 - 10.3 for hT < 51 mm, A = 0.34*hT + 14.41 for hT >= 51 mm, times
    (actual open area %)/(standard open area %). hT, h and dw in mm.
    """
    ht = _positive(ht_mm, "Effective aperture hT (mm)")
    basic = 12.13 * ht**0.32 - 10.3 if ht < A_FORM_CHANGE_MM else 0.34 * ht + 14.41
    standard = standard_open_area(aperture_mm)
    if not (basic > 0 and standard > 0):
        raise ValueError(f"The effective aperture hT = {ht:.4g} mm is too small for the Karra "
                         "capacity A to be positive: widen the aperture.")
    return basic * woven_wire_open_area(aperture_mm, wire_mm) / standard


def factor_b(q: float) -> float:
    """Oversize factor B, King (2012) Sec. 4.2 (Karra model); q = fraction of the feed
    coarser than hT (0 to 1): B = 1.6 - 1.2*Q for Q <= 0.87, else 4.275 - 4.25*Q."""
    q = _fraction(q, "Fraction coarser than hT (Q)")
    return 1.6 - 1.2 * q if q <= 0.87 else 4.275 - 4.25 * q


def factor_c(x: float) -> float:
    """Half-size factor C, King (2012) Sec. 4.2 (Karra model); x = fraction of the feed
    finer than 0.5*hT (0 to 1), in four ranges split at 0.3, 0.55 and 0.8."""
    x = _fraction(x, "Fraction finer than half hT (X)")
    if x <= 0.3:
        return 0.7 + 1.2 * x
    if x <= 0.55:
        return 2.053 * x**0.564
    if x <= 0.8:
        return 3.35 * x**1.37
    return 5.0 * x - 1.5


def factor_d(deck: int) -> float:
    """Deck position factor D = 1.1 - 0.1*S, King (2012) Sec. 4.2 (Karra model);
    deck S = 1 for the top deck, a whole number from 1 to 10."""
    if int(deck) != deck or not 1 <= deck <= LARGEST_DECK:
        raise ValueError(f"Deck position must be a whole number from 1 (top deck) to "
                         f"{LARGEST_DECK}; got {deck}.")
    return 1.1 - 0.1 * int(deck)


def factor_e(ht_mm: float, wet: bool) -> float:
    """Wet screening factor E, King (2012) Sec. 4.2 (Karra model); hT in mm.

    E = 1.0 dry. Wet, with T = 1.26*hT, E follows the ten ranges of WET_RANGES (from
    E = 1.0 for T < 1 to E = 1.15 above T = 32).
    """
    ht = _positive(ht_mm, "Effective aperture hT (mm)")
    if not wet:
        return 1.0
    t = 1.26 * ht
    a, b = next((a, b) for upper, a, b in WET_RANGES if t < upper)
    return a + b * t


def factor_f(bulk_density: float) -> float:
    """Bulk density factor F = bulk density/1600, King (2012) Sec. 4.2 (Karra model);
    bulk_density in kg/m3."""
    return _positive(bulk_density, "Bulk density (kg/m3)") / 1600.0


def near_size_factor(n: float) -> float:
    """Near-size factor Gc = 0.975*(1 - N)^0.511, King (2012) Eq. 4.40; n = near-size
    fraction P(1.25*hT) - P(0.75*hT), 0 to 1."""
    return 0.975 * (1.0 - _fraction(n, "Near-size fraction (N)")) ** 0.511


def cut_size(ht_mm: float, gc: float, k: float) -> float:
    """Cut size d50 = hT*Gc/K^0.148 in mm, King (2012) Eq. 4.43; hT in mm, Gc and K
    dimensionless (K above 0)."""
    return ht_mm * gc / _positive(k, "Load ratio K") ** 0.148


def partition(dp_mm: float | ArrayLike, d50_mm: float) -> np.ndarray:
    """Fraction to oversize c(dp) = 1 - exp(-0.693*(dp/d50)^5.9), King (2012) Eq. 4.41;
    dp and d50 in mm."""
    d50 = _positive(d50_mm, "Cut size d50 (mm)")
    return 1.0 - np.exp(-0.693 * (np.asarray(dp_mm, dtype=float) / d50) ** 5.9)


def fraction_passing(meshes_um: ArrayLike, passing_pct: ArrayLike,
                     size_um: float | ArrayLike) -> np.ndarray:
    """P(x): fraction of the feed passing size x (0 to 1), King (2012) Sec. 4.2.

    Linear interpolation against ln(size) between the % passing at the meshes (sizes in
    um, coarse to fine). Above the top mesh P is its passing (100 % for a stream); below
    the smallest mesh P is held at the passing of the smallest mesh.
    """
    meshes = np.asarray(meshes_um, dtype=float)[::-1]
    passing = np.asarray(passing_pct, dtype=float)[::-1]
    size = np.asarray(size_um, dtype=float)
    return np.interp(np.log(size), np.log(meshes), passing) / 100.0


def _sizes_below_data(feed: Stream, ht_mm: float) -> list[str]:
    """Names of the sizes that P(x) is read at (0.5, 0.75, 1 and 1.25 hT) that lie below
    the feed's smallest mesh."""
    smallest = feed.grid.meshes[-1] / 1000.0
    names = {"0.5*hT": 0.5, "0.75*hT": 0.75, "hT": 1.0, "1.25*hT": 1.25}
    return [name for name, k in names.items() if k * ht_mm < smallest]


def screen_karra(feed: Stream, aperture_mm: float, wire_mm: float, angle_deg: float,
                 length_m: float, width_m: float, bulk_density: float, deck: int = 1,
                 wet: bool = False,
                 water_to_undersize: float | None = None) -> tuple[Stream, Stream, dict[str, Any]]:
    """Split a feed on a woven-wire vibrating screen with the Karra model, King (2012)
    Sec. 4.2, Eq. 4.30-4.48.

    feed: the feed Stream (t/h); aperture_mm: aperture h in mm; wire_mm: wire diameter
    in mm; angle_deg: deck angle in degrees; length_m, width_m: screen size in m;
    bulk_density: bulk density of the feed in kg/m3; deck: 1 = top deck; wet: wet
    screening; water_to_undersize: fraction of the feed water that goes to the
    undersize (default 1.0 wet, 0.0 dry).

    Returns (oversize, undersize, results). Every particle type of a size class splits
    alike with c. results holds hT, A, B, C, D, E, F, Gc, K, d50 (mm), efficiency, AUF and
    c (one value per size class), plus Q, X, N, P(hT), P(h), the open areas, Th (t/h),
    the area (m2) and warnings (a list of plain sentences).
    """
    ht = effective_aperture(aperture_mm, wire_mm, angle_deg)
    area = _positive(length_m, "Screen length (m)") * _positive(width_m, "Screen width (m)")
    default_water = 1.0 if wet else 0.0
    water = _fraction(default_water if water_to_undersize is None else water_to_undersize,
                      "Water to undersize")
    rate = feed.solids_tph
    if not rate > 0:
        raise ValueError("The feed carries no solids, so there is nothing to screen.")
    p = {name: float(fraction_passing(feed.grid.meshes, feed.passing, k * ht * 1000.0))
         for name, k in (("P(0.5hT)", 0.5), ("P(0.75hT)", 0.75), ("P(hT)", 1.0), ("P(1.25hT)", 1.25))}
    p["P(h)"] = float(fraction_passing(feed.grid.meshes, feed.passing, aperture_mm * 1000.0))
    if not p["P(hT)"] > 0:
        raise ValueError(f"The feed has no material finer than the effective aperture hT = "
                         f"{ht:.4g} mm, so the Karra model cannot be used.")
    q, x, n = 1.0 - p["P(hT)"], p["P(0.5hT)"], p["P(1.25hT)"] - p["P(0.75hT)"]
    factors = {"A": factor_a(ht, aperture_mm, wire_mm), "B": factor_b(q), "C": factor_c(x),
               "D": factor_d(deck), "E": factor_e(ht, wet), "F": factor_f(bulk_density)}
    product = math.prod(factors.values())
    gc = near_size_factor(n)
    k = (rate * p["P(hT)"] / area) / product  # King Eq. 4.42
    d50 = cut_size(ht, gc, k)
    c = partition(feed.grid.rep / 1000.0, d50)
    oversize, undersize = feed.split(c, 1.0 - water)
    efficiency = undersize.solids_tph / (rate * p["P(h)"])
    th = product * gc * area
    below = _sizes_below_data(feed, ht)
    warnings = [f"The feed's size data stop at {feed.grid.meshes[-1]:.4g} um, above "
                f"{', '.join(below)}; P there is taken as the passing at the smallest mesh."] if below else []
    results = {"hT": ht, **factors, "Gc": gc, "K": k, "d50": d50, "efficiency": efficiency,
               "AUF": rate * p["P(h)"] * efficiency / th, "c": c, "Q": q, "X": x, "N": n, **p,
               "open_area": woven_wire_open_area(aperture_mm, wire_mm),
               "open_area_standard": standard_open_area(aperture_mm), "Th": th, "area": area,
               "warnings": warnings}
    return oversize, undersize, results
