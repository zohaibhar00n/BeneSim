"""Crushers, King (2012) Sec. 5.5-5.6: jaw and gyratory crushers (Eq. 5.35-5.40) and the
cone crusher classification-and-breakage model (Eq. 5.46-5.53).

Crusher settings (OSS, CSS, d_star) and sizes in the formulas are in mm; the stream grid
is in um and is converted at the input. Flows are in t/h. A crusher acts on size only,
so every particle type gets the same size change (CLAUDE.md, MODEL RULES 6), and the
water passes through.
"""

import math
from typing import Any

import numpy as np
import pandas as pd

from models.breakage import breakage_matrix
from models.sizes import DATA_DIR, ArrayLike, passing_at, size_at
from models.stream import Stream

TABLE_5_3 = DATA_DIR / "table_5_3_product_type.csv"
JAW_MODELS: dict[str, str] = {"king": "King, Eq. 5.35-5.39", "simple": "Simple, Eq. 5.40"}
JAW_BRANCH_R = 0.5  # P(D) changes form at r = D/OSS = 0.5
SIMPLE_TOP_R = 1.25  # Eq. 5.40: P = 1 above r = 1.25
# Typical cone crusher parameters that King gives: (low, high).
TYPICAL_CONE: dict[str, tuple[float, float]] = {"alpha1": (0.5, 0.95), "alpha2": (1.7, 3.5),
                                                "n": (1.0, 3.0)}

# The cone reference case of Prompt 6 (computed for this project, not a King example).
CONE_REFERENCE_MESHES_MM = (64.0, 45.25, 32.0, 22.63, 16.0, 11.31, 8.0, 5.657, 4.0, 2.828)
CONE_REFERENCE_PASSING = (100.0, 82.0, 58.0, 38.0, 24.0, 15.0, 10.0, 6.5, 4.2, 2.7)
CONE_REFERENCE_SETTINGS: dict[str, float] = {"css_mm": 12.0, "alpha1": 0.6, "alpha2": 2.0, "n": 2.0,
                                             "K": 0.3, "n1": 0.5, "n2": 2.5, "d_star": 0.0}
# The jaw example feed of the Crushers page: Gates-Gaudin-Schuhmann with Dmax 400 mm and slope 1
# (median 200 mm, above the OSS), chosen for this project, as the prompt gives no jaw feed.
JAW_EXAMPLE_MESHES_MM = (400.0, 300.0, 200.0, 150.0, 100.0, 75.0, 50.0, 25.0, 12.5)
JAW_EXAMPLE_DMAX_MM = 400.0
JAW_EXAMPLE_SLOPE = 1.0


def _positive(value: float, name: str) -> float:
    """`value` as a float; ValueError unless it is a number above 0."""
    if not (math.isfinite(value) and value > 0):
        raise ValueError(f"{name} must be above 0; got {value}.")
    return float(value)


def product_types() -> dict[str, float]:
    """King (2012) Table 5.3: product type PT (fraction of the product passing the OSS)
    for each ore type, read from data/table_5_3_product_type.csv."""
    table = pd.read_csv(TABLE_5_3, comment="#")
    return dict(zip(table["ore_type"], table["pt"].astype(float)))


def jaw_constants(pt: float) -> tuple[float, float, float]:
    """KU, Pb and KL of the jaw and gyratory crusher product, King (2012) Eq. 5.35-5.39:
    KU = [ln(1/(1 - PT))]^(-0.67), Pb = 1 - exp(-(0.5/KU)^1.5),
    KL = 0.5*[ln(1/(1 - Pb))]^(-1.18).

    pt: product type PT, the fraction of the product passing the OSS (Table 5.3),
    strictly between 0 and 1. KU, Pb and KL are dimensionless.
    """
    if not (math.isfinite(pt) and 0 < pt < 1):
        raise ValueError(f"Product type PT must lie between 0 and 1 (the fraction of the product "
                         f"passing the OSS, 0.75 to 0.90 in King Table 5.3); got {pt}.")
    ku = math.log(1.0 / (1.0 - pt)) ** -0.67
    pb = 1.0 - math.exp(-((JAW_BRANCH_R / ku) ** 1.5))
    kl = 0.5 * math.log(1.0 / (1.0 - pb)) ** -1.18
    return ku, pb, kl


def jaw_passing(D: float | ArrayLike, oss: float, pt: float, model: str = "king") -> np.ndarray:
    """Fraction of a jaw or gyratory crusher product passing size D, King (2012)
    Eq. 5.35-5.40, with r = D/OSS.

    model "king" (Eq. 5.35-5.39): P = 1 - exp(-(r/KU)^1.5) for r > 0.5 and
    P = 1 - exp(-(r/KL)^0.85) for r <= 0.5, with KU and KL from jaw_constants(pt).
    model "simple" (Eq. 5.40): P = (r/1.25)^0.843 for r <= 1.25, 1 above (PT is not used).
    D: size(s), 0 or more; oss: open-side setting, above 0 (same unit as D, mm in
    BeneSim); pt: product type PT, 0 to 1. Returns P (0 to 1).
    """
    if model not in JAW_MODELS:
        raise ValueError(f"Unknown jaw crusher model '{model}'; use one of {', '.join(JAW_MODELS)}.")
    ku, _, kl = jaw_constants(pt)
    size = np.asarray(D, dtype=float)
    if not np.all(np.isfinite(size)) or np.any(size < 0):
        raise ValueError("Sizes D must all be numbers of 0 or more.")
    r = size / _positive(oss, "Open-side setting OSS (mm)")
    if model == "simple":
        return np.minimum(r / SIMPLE_TOP_R, 1.0) ** 0.843
    return np.where(r > JAW_BRANCH_R, 1.0 - np.exp(-((r / ku) ** 1.5)),
                    1.0 - np.exp(-((r / kl) ** 0.85)))


def classification_function(rep_mm: float | ArrayLike, css: float, alpha1: float, alpha2: float,
                            n: float, d_star: float = 0.0) -> np.ndarray:
    """Fraction c of each size that the cone crusher catches and breaks again, King (2012)
    Eq. 5.46-5.53 (classification function):
    c = 0 for rep <= d1, c = 1 - ((rep - d2)/(d1 - d2))^n for d1 < rep < d2, c = 1 for
    rep >= d2, with d1 = alpha1*CSS and d2 = alpha2*CSS + d_star.

    rep_mm: representative size(s) of the classes in mm; css: closed-side setting in mm,
    above 0; alpha1 (above 0) and alpha2 (above alpha1): dimensionless (typical 0.5 to
    0.95 and 1.7 to 3.5); n: above 0 (about 2); d_star: in mm, 0 or more (typical 0).
    """
    css = _positive(css, "Closed-side setting CSS (mm)")
    alpha1 = _positive(alpha1, "alpha1")
    if not (math.isfinite(alpha2) and alpha2 > alpha1):
        raise ValueError(f"alpha2 must be larger than alpha1 ({alpha1:g}); got {alpha2}.")
    n = _positive(n, "Exponent n")
    if not (math.isfinite(d_star) and d_star >= 0):
        raise ValueError(f"d_star (mm) must be 0 or more; got {d_star}.")
    size = np.asarray(rep_mm, dtype=float)
    if not np.all(np.isfinite(size)) or np.any(size < 0):
        raise ValueError("Particle sizes must all be numbers of 0 mm or more.")
    d1, d2 = alpha1 * css, alpha2 * css + d_star
    return 1.0 - np.clip((size - d2) / (d1 - d2), 0.0, 1.0) ** n


def _feed_rate(feed: Stream) -> float:
    """Feed solids in t/h; ValueError when the feed carries none."""
    rate = feed.solids_tph
    if not rate > 0:
        raise ValueError("The feed carries no solids, so there is nothing to crush.")
    return rate


def _size_mm(stream: Stream, fraction: float) -> float:
    """Size in mm that `fraction` (0 to 1) of the stream passes (size_at); NaN when it lies
    outside the size data."""
    try:
        return size_at(stream.grid.meshes, stream.passing, fraction) / 1000.0
    except ValueError:
        return math.nan


def _passing_mm(stream: Stream, size_mm: float) -> float:
    """% of the stream passing `size_mm`: 100 above the top mesh, NaN below the smallest."""
    meshes = stream.grid.meshes
    if size_mm * 1000.0 >= meshes[0]:
        return 100.0
    if size_mm * 1000.0 < meshes[-1]:
        return math.nan
    return passing_at(meshes, stream.passing, size_mm * 1000.0)


def _sizes(feed: Stream, product: Stream, capacity_tph: float | None) -> dict[str, Any]:
    """F80, P80 (mm), the reduction ratio F80/P80 and warnings for both crushers."""
    f80, p80 = _size_mm(feed, 0.8), _size_mm(product, 0.8)
    warnings = [f"The {name} lies below the smallest mesh ({feed.grid.meshes[-1]:g} um), so it "
                "cannot be found: add finer meshes to the feed." for name, value in
                (("feed's F80", f80), ("product's P80", p80)) if math.isnan(value)]
    if capacity_tph is not None:
        capacity = _positive(capacity_tph, "Rated capacity (t/h)")
        if feed.solids_tph > capacity:
            warnings.append(f"The feed rate of {feed.solids_tph:.4g} t/h exceeds the rated capacity "
                            f"of {capacity:.4g} t/h.")
    return {"F80": f80, "P80": p80, "reduction_ratio": f80 / p80, "warnings": warnings}


def crusher_jaw(feed: Stream, oss_mm: float, pt: float, model: str = "king",
                capacity_tph: float | None = None) -> tuple[Stream, dict[str, Any]]:
    """Product of a jaw or gyratory crusher, King (2012) Eq. 5.35-5.40.

    feed: the feed Stream (t/h); oss_mm: open-side setting OSS in mm; pt: product type PT
    (Table 5.3), 0 to 1; model: "king" (Eq. 5.35-5.39) or "simple" (Eq. 5.40);
    capacity_tph: rated capacity in t/h (optional; a warning when the feed exceeds it).

    The product has the feed's solids rate of every particle type, with the size
    distribution P(D) at the grid meshes; anything above the top mesh goes into the top
    class. Water passes through. Returns (product, results); results holds KU, Pb, KL,
    passing_setting (% passing the OSS), P (fraction passing each mesh), F80 and P80 (mm),
    reduction_ratio, feed_d50 (mm, NaN below the data) and warnings.
    """
    _feed_rate(feed)
    passing = jaw_passing(feed.grid.meshes / 1000.0, oss_mm, pt, model)
    passing[0] = 1.0  # anything above the top mesh goes into the top class
    fractions = passing - np.append(passing[1:], 0.0)
    product = Stream(feed.grid, feed.types, fractions[:, None] * feed.type_tph[None, :], feed.water_tph)
    ku, pb, kl = jaw_constants(pt)
    median = _size_mm(feed, 0.5)
    results = {"model": model, "KU": ku, "Pb": pb, "KL": kl, "P": passing, "feed_d50": median,
               "passing_setting": 100.0 * float(jaw_passing(oss_mm, oss_mm, pt, model)),
               **_sizes(feed, product, capacity_tph)}
    if not median > oss_mm:  # NaN: the median lies below the smallest mesh
        shown = f"{median:.4g} mm" if not math.isnan(median) else "below the smallest mesh"
        results["warnings"].insert(0, f"The median size of the feed ({shown}) is not larger than the "
                                      f"OSS ({oss_mm:.4g} mm); King's jaw crusher model applies only "
                                      "when it is.")
    return product, results


def _cone_holdup(p_feed: np.ndarray, c: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Hold-up m of each class, King (2012) Eq. 5.46, solved once from the coarsest class:
    m_i = (pF_i + sum over j < i of c_j*m_j*b_ij)/(1 - c_i*b_ii).

    p_feed: feed by size class (rows, coarse to fine; columns optional); c: classification
    function; b: breakage matrix. m has the shape and unit of p_feed.
    """
    m = np.zeros_like(p_feed, dtype=float)
    for i in range(len(c)):
        stay = c[i] * b[i, i]
        if stay >= 1.0:
            raise ValueError("The crusher catches and breaks all of the finest size class, so nothing "
                             "can leave it: widen the CSS, or add finer meshes to the feed.")
        m[i] = (p_feed[i] + (b[i, :i] * c[:i]) @ m[:i]) / (1.0 - stay)
    return m


def crusher_cone(feed: Stream, css_mm: float, alpha1: float, alpha2: float, n: float, K: float,
                 n1: float, n2: float, d_star: float = 0.0,
                 capacity_tph: float | None = None) -> tuple[Stream, dict[str, Any]]:
    """Product of a cone crusher, classification-and-breakage model, King (2012)
    Eq. 5.46-5.53.

    feed: the feed Stream (t/h); css_mm: closed-side setting CSS in mm; alpha1, alpha2,
    n, d_star (mm): the classification function (classification_function); K, n1, n2:
    the breakage function, Eq. 5.11 (n1 about 0.5; n2 about 2.5 short head, 4.5
    standard); capacity_tph: rated capacity in t/h (optional; a warning when the feed
    exceeds it).

    Solved once from the coarsest class to the finest: m_i by Eq. 5.46, product
    pP_i = (1 - c_i)*m_i by Eq. 5.47, the same for every particle type. Water passes
    through. Returns (product, results); results holds c, b (breakage matrix), m (hold-up
    per unit feed), d1 and d2 (mm), passing_setting (% of the product passing the CSS),
    F80 and P80 (mm), reduction_ratio, warnings and notes (parameters outside King's
    typical ranges).
    """
    rate = _feed_rate(feed)
    c = classification_function(feed.grid.rep / 1000.0, css_mm, alpha1, alpha2, n, d_star)
    b = breakage_matrix(feed.grid, K, n1, n2)
    holdup = _cone_holdup(feed.solids, c, b)
    product = Stream(feed.grid, feed.types, (1.0 - c)[:, None] * holdup, feed.water_tph)
    notes = [f"{name} = {value:g} lies outside the typical range {low:g} to {high:g} that King gives."
             for name, value in (("alpha1", alpha1), ("alpha2", alpha2), ("n", n))
             for low, high in [TYPICAL_CONE[name]] if not low <= value <= high]
    results = {"c": c, "b": b, "m": holdup.sum(axis=1) / rate, "d1": alpha1 * css_mm,
               "d2": alpha2 * css_mm + d_star, "passing_setting": _passing_mm(product, css_mm),
               **_sizes(feed, product, capacity_tph), "notes": notes}
    return product, results

