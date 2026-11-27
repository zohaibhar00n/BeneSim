"""Hydrocyclone survey -> partition curve -> Plitt calibration (Prompt 15 C).

King (2012) Sec. 10.2: models only show trends until they are calibrated against plant
data. A cyclone survey gives the size distributions and % solids of the feed, underflow
and overflow. The size fractions are reconciled with the node balance of
models/massbal.py, the actual partition curve is found and fitted with the Rosin-Rammler
form of King Eq. 4.146-4.160, the water is balanced, and the Plitt factors kS, kD and kL
(King Eq. 4.161, 4.168, 4.169) are set so that the model reproduces the survey.
"""

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import least_squares

from models.cyclone import cyclone_plitt, efficiency_rr, plitt_water_split, si_from_lam
from models.massbal import adjust, node_balance
from models.sizes import DATA_DIR, ArrayLike, SizeGrid, check_points, fractions_from_passing
from models.stream import Stream

SURVEY_DEMO = DATA_DIR / "survey_demo_cyclone.csv"
SURVEY_STREAMS = ("feed", "underflow", "overflow")
# % solids, feed solids (t/h), ore density (t/m3) and cyclones of the demo survey (its second
# comment line); the cyclones are those of King Example 10.2 (Prompt 5).
SURVEY_DEMO_CONDITIONS: dict[str, float] = {"feed_pct_solids": 66.9, "underflow_pct_solids": 83.6,
                                            "overflow_pct_solids": 50.4, "feed_tph": 417.96,
                                            "density_t_m3": 3.5}
EXAMPLE_10_2_DIMENSIONS: dict[str, float] = {"Dc": 0.38, "Di": 0.100, "Do": 0.152, "Du": 0.076,
                                             "h": 1.281, "head_m": 3.81, "n_cyclones": 3}
MIN_FRACTION = 0.005  # classes with less of the reconciled feed are left out of the fit
ALPHA_BOUNDS = (0.0, 0.99)
LAM_BOUNDS = (0.1, 10.0)


@dataclass(frozen=True)
class Survey:
    """A cyclone survey: meshes in um (coarse to fine, 100 % passing at the top) and the %
    passing of the feed, underflow and overflow at each mesh."""

    meshes_um: np.ndarray
    feed: np.ndarray
    underflow: np.ndarray
    overflow: np.ndarray


def read_survey(path: str | Path = SURVEY_DEMO) -> Survey:
    """Read a survey CSV: comment lines start with #; columns mesh_um, feed, underflow and
    overflow (% passing)."""
    table = pd.read_csv(path, comment="#")
    missing = [c for c in ("mesh_um", *SURVEY_STREAMS) if c not in table]
    if missing:
        raise ValueError(f"{Path(path).name} needs the columns mesh_um, feed, underflow and overflow; "
                         f"{', '.join(missing)} is missing.")
    return survey_from_table(table)


def survey_from_table(table: pd.DataFrame) -> Survey:
    """A Survey from a table with the columns mesh_um, feed, underflow and overflow (% passing);
    the rows are sorted coarse to fine and each column is checked."""
    data = {name: check_points(table["mesh_um"], table[name]) for name in SURVEY_STREAMS}
    meshes = data["feed"][0]
    return Survey(meshes, *(data[name][1] for name in SURVEY_STREAMS))


def parse_survey_text(text: str) -> pd.DataFrame:
    """A survey table (mesh_um, feed, underflow, overflow) from pasted text: one mesh per line
    with four numbers (mesh in um and the three % passing) separated by commas, semicolons, tabs
    or spaces; lines that are not four numbers (headers, comments) are skipped."""
    rows = []
    for line in text.splitlines():
        parts = [p for p in re.split(r"[,;\s]+", line.strip()) if p]
        try:
            numbers = [float(p) for p in parts]
        except ValueError:
            continue
        if len(numbers) == 4:
            rows.append(numbers)
    if len(rows) < 4:
        raise ValueError(f"The pasted text gives {len(rows)} lines of four numbers (mesh in um, feed, "
                         "underflow and overflow % passing); a survey needs at least 4.")
    return pd.DataFrame(rows, columns=["mesh_um", *SURVEY_STREAMS])


def rosin_rammler_partition(d_um: ArrayLike, alpha: float, d50c_um: float, lam: float) -> np.ndarray:
    """Actual partition to underflow c = alpha + (1 - alpha)(1 - exp(-0.693 (d/d50c)^lam)),
    King (2012) Eq. 4.146-4.160 (0.693 = ln 2, as in efficiency_rr).

    d_um: particle sizes in um; alpha: bypass (0 to 1); d50c_um: corrected cut size in um;
    lam: sharpness (above 0).
    """
    return alpha + (1.0 - alpha) * efficiency_rr(np.asarray(d_um, dtype=float) / d50c_um, lam)


def _start_d50c(d: np.ndarray, corrected: np.ndarray) -> float:
    """Start for d50c in um: log interpolation of the corrected curve at 0.5 between the first
    two neighbouring sizes (fine to coarse) that bracket it; the geometric mean size otherwise."""
    order = np.argsort(d)
    x, y = np.log(d[order]), corrected[order]
    for k in range(len(y) - 1):
        if (y[k] - 0.5) * (y[k + 1] - 0.5) <= 0 and y[k] != y[k + 1]:
            return float(np.exp(x[k] + (0.5 - y[k]) * (x[k + 1] - x[k]) / (y[k + 1] - y[k])))
    return float(np.exp(x.mean()))


@dataclass(frozen=True)
class PartitionFit:
    """Fitted actual partition curve: bypass alpha, d50c (um), lam and SI = exp(-1.572/lam)."""

    alpha: float
    d50c_um: float
    lam: float
    si: float


def fit_partition(d_um: ArrayLike, c: ArrayLike) -> PartitionFit:
    """Fit c = alpha + (1 - alpha)(1 - exp(-0.693 (d/d50c)^lam)) (King Eq. 4.146-4.160) to
    measured partition values c at sizes d_um (um) by scipy.optimize.least_squares on the
    unweighted residuals (Prompt 15 C step 4).

    Unknowns alpha (0 to 0.99), ln(d50c) and lam (0.1 to 10). Start: alpha = the smallest c,
    d50c from log interpolation of the corrected curve (c - alpha)/(1 - alpha) at 0.5, lam = 1.
    """
    d = np.asarray(d_um, dtype=float)
    values = np.asarray(c, dtype=float)
    if d.size < 3 or d.size != values.size:
        raise ValueError(f"The partition curve needs at least 3 size classes to fit alpha, d50c and "
                         f"lam; {d.size} classes carry at least {MIN_FRACTION:.1%} of the feed.")
    alpha0 = float(np.clip(values.min(), *ALPHA_BOUNDS))
    start = [alpha0, math.log(_start_d50c(d, (values - alpha0) / (1.0 - alpha0))), 1.0]
    low, high = [ALPHA_BOUNDS[0], -np.inf, LAM_BOUNDS[0]], [ALPHA_BOUNDS[1], np.inf, LAM_BOUNDS[1]]
    fit = least_squares(lambda p: rosin_rammler_partition(d, p[0], math.exp(p[1]), p[2]) - values,
                        np.clip(start, low, high), bounds=(low, high), xtol=1e-15, ftol=1e-15, gtol=1e-15)
    alpha, d50c, lam = float(fit.x[0]), math.exp(fit.x[1]), float(fit.x[2])
    return PartitionFit(alpha, d50c, lam, si_from_lam(lam, "rosin_rammler"))


def water_ratio(percent_solids: float, name: str) -> float:
    """Tonnes of water per tonne of solids, w = (100 - x)/x, for x % solids by mass (above 0 up to 100)."""
    if not (math.isfinite(percent_solids) and 0 < percent_solids <= 100):
        raise ValueError(f"{name} solids by mass must lie above 0 and up to 100 %; got {percent_solids}.")
    return (100.0 - percent_solids) / percent_solids


@dataclass(frozen=True)
class SizeBalance:
    """The reconciled size distributions of a survey (Prompt 15 C, steps 1 to 3).

    split: s = U/F; measured and adjusted: class fractions by stream ("feed", "underflow",
    "overflow"), coarse to fine; passing: the adjusted % passing at each mesh; residuals:
    r_i of the measured fractions; adjustments_pct: adjusted - measured class fractions in
    % points; c: actual partition to underflow s u'_i / f'_i; used: the classes with
    f'_i >= 0.005 (in the fit); flagged: c outside 0 to 1 (drawn hollow).
    """

    split: float
    measured: dict[str, np.ndarray]
    adjusted: dict[str, np.ndarray]
    passing: dict[str, np.ndarray]
    residuals: np.ndarray
    adjustments_pct: dict[str, np.ndarray]
    c: np.ndarray
    used: np.ndarray
    flagged: np.ndarray

    @property
    def largest_adjustment_pct(self) -> float:
        """Largest change of a class fraction, in % points, over the three streams."""
        return float(max(np.max(np.abs(change)) for change in self.adjustments_pct.values()))


@dataclass(frozen=True)
class WaterBalance:
    """The water of a survey (Prompt 15 C, steps 5 and 6): w = t water per t solids, measured
    and adjusted by stream; rf: water split to underflow; s_volume: measured volumetric split S."""

    measured: dict[str, float]
    adjusted: dict[str, float]
    rf: float
    s_volume: float


@dataclass(frozen=True)
class Calibration:
    """Everything calibrate_plitt finds (Prompt 15 C).

    grid: the survey meshes; sizes: the reconciled size balance; fit: the fitted partition
    curve; water: the water balance; feed_tph and underflow_tph (t/h); s_model1: S of the
    model with kS = 1; kS, kD, kL: the calibration factors; model_d50c_um and model_lam: the
    model with the calibrated kS and kD = kL = 1; reconciled_feed: the Stream the model is
    run on; predicted_underflow, predicted_overflow and predicted_results: cyclone_plitt with
    the calibrated factors; rms_pct: RMS of the % passing differences of both products at
    every mesh but the top one, against the reconciled data.
    """

    grid: SizeGrid
    sizes: SizeBalance
    fit: PartitionFit
    water: WaterBalance
    feed_tph: float
    underflow_tph: float
    s_model1: float
    kS: float
    kD: float
    kL: float
    model_d50c_um: float
    model_lam: float
    reconciled_feed: Stream
    predicted_underflow: Stream
    predicted_overflow: Stream
    predicted_results: dict
    rms_pct: float

    @property
    def split(self) -> float:
        """Solids split to underflow s = U/F."""
        return self.sizes.split

    @property
    def factors(self) -> dict[str, float]:
        """The calibration factors kS, kD and kL by name."""
        return {"kS": self.kS, "kD": self.kD, "kL": self.kL}


def cumulative_passing(fractions: Mapping[str, np.ndarray]) -> dict[str, np.ndarray]:
    """% passing at each mesh from class fractions by stream. Unlike passing_from_fractions it
    accepts the small negative fractions that the adjustment can give a product (Prompt 15 B)."""
    return {name: 100.0 * np.cumsum(np.asarray(p)[::-1])[::-1] for name, p in fractions.items()}


def _check_survey(survey: Survey) -> None:
    """ValueError unless the survey has at least 4 meshes and the three streams one value each."""
    n = len(survey.meshes_um)
    if n < 4:
        raise ValueError(f"A survey needs at least 4 meshes; got {n}.")
    for name in SURVEY_STREAMS:
        if len(getattr(survey, name)) != n:
            raise ValueError(f"The {name} needs one % passing value at each of the {n} meshes.")


def size_balance(survey: Survey, sigmas: Sequence[float] = (1.0, 1.0, 1.0)) -> SizeBalance:
    """Steps 1 to 3 of Prompt 15 C: class fractions of the three streams
    (fractions_from_passing), s = U/F and the adjusted fractions with node_balance
    (components = size classes; sigmas: sF, sC, sT), and c_i = s u'_i / f'_i."""
    _check_survey(survey)
    measured = {name: fractions_from_passing(getattr(survey, name)) for name in SURVEY_STREAMS}
    balance = node_balance(measured["feed"], measured["underflow"], measured["overflow"], sigmas)
    s = balance.split
    if not 0 < s < 1:
        raise ValueError(f"The size balance gives an underflow split U/F of {s:.3g}, outside 0 to 1: "
                         "check that the underflow is coarser than the feed and the overflow finer.")
    adjusted = dict(zip(SURVEY_STREAMS, (balance.feed, balance.first, balance.second)))
    if np.any(adjusted["feed"] < 0):
        raise ValueError("The size balance gives the feed a negative fraction in a size class: check the "
                         "survey data for a large error.")
    with np.errstate(divide="ignore", invalid="ignore"):
        c = np.where(adjusted["feed"] > 0, s * adjusted["underflow"] / adjusted["feed"], np.nan)
    changes = {name: 100.0 * (adjusted[name] - measured[name]) for name in SURVEY_STREAMS}
    return SizeBalance(s, measured, adjusted, cumulative_passing(adjusted), balance.residuals, changes, c,
                       adjusted["feed"] >= MIN_FRACTION, ~((c >= 0) & (c <= 1)))


def water_balance(pct_solids: Sequence[float], s: float, density_t_m3: float) -> WaterBalance:
    """Steps 5 and 6 of Prompt 15 C. pct_solids: % solids by mass of feed, underflow and
    overflow; s: solids split U/F; density_t_m3: ore density in t/m3 (water 1 t/m3).

    w = (100 - x)/x; w_F = s w_U + (1 - s) w_O closed with adjust() (equal weights);
    Rf = s w'_U / w'_F; S = s (1/rho_s + w'_U) / ((1 - s)(1/rho_s + w'_O)).
    """
    if len(pct_solids) != 3:
        raise ValueError("Give the % solids of the feed, the underflow and the overflow.")
    labels = ("Feed", "Underflow", "Overflow")
    w = {name: water_ratio(x, label) for name, x, label in zip(SURVEY_STREAMS, pct_solids, labels)}
    _, *closed = adjust(w["feed"], w["underflow"], w["overflow"], s)
    water = {name: float(value) for name, value in zip(SURVEY_STREAMS, closed)}
    if water["feed"] <= 0:
        raise ValueError("The water balance leaves the feed without water: check the % solids.")
    volume = 1.0 / density_t_m3
    split = s * (volume + water["underflow"]) / ((1.0 - s) * (volume + water["overflow"]))
    return WaterBalance(w, water, s * water["underflow"] / water["feed"], split)


def calibrate_plitt(survey: Survey, pct_solids: Sequence[float], feed_tph: float, density_t_m3: float,
                    dimensions: Mapping[str, float],
                    sigmas: Sequence[float] = (1.0, 1.0, 1.0)) -> Calibration:
    """Calibrate the Plitt hydrocyclone model on a survey (Prompt 15 C, steps 1 to 8).

    survey: % passing of feed, underflow and overflow at the same meshes (um, 100 at the
    top); pct_solids: % solids by mass of feed, underflow and overflow; feed_tph: feed
    solids in t/h; density_t_m3: ore density in t/m3; dimensions: Dc, Di, Do, Du, h (m),
    head_m (m of slurry) and n_cyclones as for cyclone_plitt; sigmas: one standard
    deviation per stream for the size balance (default 1).

    Steps 1-3 size_balance; 4 fit_partition on the classes used; 5-6 water_balance;
    7 kS = S/S(kS = 1) (King Eq. 4.161), then with that kS kD = d50c(fit)/d50c(kD = 1)
    (Eq. 4.168) and kL = lam(fit)/lam(kL = 1) (Eq. 4.169), with cyclone_plitt on the
    reconciled feed; 8 the calibrated products and the RMS of their % passing differences.
    """
    if not (math.isfinite(feed_tph) and feed_tph > 0):
        raise ValueError(f"Feed solids must be above 0 t/h; got {feed_tph}.")
    if not (math.isfinite(density_t_m3) and density_t_m3 > 1.0):
        raise ValueError(f"Ore density must be above 1 t/m3 (the water); got {density_t_m3}.")
    sizes = size_balance(survey, sigmas)
    grid = SizeGrid(tuple(survey.meshes_um))
    fit = fit_partition(grid.rep[sizes.used], sizes.c[sizes.used])
    water = water_balance(pct_solids, sizes.split, density_t_m3)
    feed = Stream.from_passing(grid, sizes.passing["feed"], feed_tph, 100.0 / (1.0 + water.adjusted["feed"]),
                               density_t_m3)
    dims = {name: float(dimensions[name]) for name in ("Dc", "Di", "Do", "Du", "h", "head_m")}
    n = int(dimensions["n_cyclones"])
    phi = feed.solids_volume_m3_h / feed.volume_flow_m3_h
    s_model1, _ = plitt_water_split(dims["Dc"], dims["Do"], dims["Du"], dims["h"], dims["head_m"], phi, 1.0)
    k_s = water.s_volume / s_model1
    _, _, model = cyclone_plitt(feed, **dims, n_cyclones=n, kS=k_s)
    k_d, k_l = fit.d50c_um / model["d50c"], fit.lam / model["lam"]
    under, over, predicted = cyclone_plitt(feed, **dims, n_cyclones=n, kS=k_s, kD=k_d, kL=k_l)
    gaps = np.r_[under.passing[1:] - sizes.passing["underflow"][1:],
                 over.passing[1:] - sizes.passing["overflow"][1:]]
    return Calibration(grid, sizes, fit, water, float(feed_tph), sizes.split * feed_tph, s_model1, k_s, k_d,
                       k_l, model["d50c"], model["lam"], feed, under, over, predicted,
                       float(np.sqrt(np.mean(gaps**2))))


def demo_survey() -> tuple[Survey, tuple[float, float, float], float, float]:
    """The demo survey (data/survey_demo_cyclone.csv) with its % solids (feed, underflow,
    overflow), feed solids in t/h and ore density in t/m3."""
    d = SURVEY_DEMO_CONDITIONS
    return (read_survey(), (d["feed_pct_solids"], d["underflow_pct_solids"], d["overflow_pct_solids"]),
            d["feed_tph"], d["density_t_m3"])
