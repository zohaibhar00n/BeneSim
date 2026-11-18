"""Size classes, size distributions and the four distribution models of King (2012) Ch. 2.

Sizes run from coarse to fine (CLAUDE.md, MODEL RULES 5). Cumulative passing is in %
(0 to 100) in the public functions; the distribution models return the fraction passing
P (0 to 1), as in the book.
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.interpolate import PchipInterpolator
from scipy.optimize import brentq, least_squares
from scipy.special import ndtr, ndtri

from models.units import INCH_MM

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
TABLE_2_1 = DATA_DIR / "table_2_1_sieve.csv"
ROOT2 = math.sqrt(2.0)
_TOL = 1e-9  # % points of round-off allowed in passing data

ArrayLike = Sequence[float] | np.ndarray


def _vector(values: ArrayLike, name: str) -> np.ndarray:
    """Return `values` as a 1-D float array; ValueError if empty or not all numbers."""
    try:
        array = np.array(values, dtype=float).ravel()
    except (TypeError, ValueError):
        raise ValueError(f"{name} must all be numbers.") from None
    if array.size == 0:
        raise ValueError(f"{name}: at least one value is needed.")
    if not np.all(np.isfinite(array)):
        raise ValueError(f"{name} has an empty cell or a value that is not a number.")
    return array


def _check_passing(passing: np.ndarray, meshes: np.ndarray | None = None) -> None:
    """ValueError if % passing lies outside 0 to 100 or rises as the size falls."""
    outside = passing[(passing < -_TOL) | (passing > 100 + _TOL)]
    if outside.size:
        raise ValueError(f"Passing (%) must lie between 0 and 100; {outside[0]:g} is outside.")
    rises = np.flatnonzero(np.diff(passing) > _TOL)
    if rises.size:
        i = rises[0]
        where = f"{meshes[i + 1]:g} um" if meshes is not None else f"mesh {i + 2}"
        raise ValueError(f"Passing (%) rises from {passing[i]:g} to {passing[i + 1]:g} at {where}; "
                         "it must fall (or stay the same) as the size falls.")


@dataclass(frozen=True)
class SizeGrid:
    """Size classes between sieve meshes (King Sec. 2.2), coarse to fine.

    meshes_um: mesh sizes in um, above 0 and strictly decreasing. n meshes give n
    classes: class i lies between meshes[i] (upper) and meshes[i+1] (lower); the last
    class is everything finer than the smallest mesh.
    """

    meshes_um: tuple[float, ...]

    def __post_init__(self) -> None:
        meshes = _vector(self.meshes_um, "Mesh sizes (um)")
        if np.any(meshes <= 0):
            raise ValueError("Mesh sizes (um) must all be above 0.")
        if np.any(np.diff(meshes) >= 0):
            raise ValueError("Mesh sizes (um) must fall strictly from the top (coarsest) mesh "
                             "to the smallest mesh.")
        object.__setattr__(self, "meshes_um", tuple(float(m) for m in meshes))

    @classmethod
    def root2(cls, top_um: float, n: int) -> "SizeGrid":
        """n meshes in the root-2 series top, top/sqrt(2), top/2, ... (King Sec. 2.2); top in um."""
        if not top_um > 0:
            raise ValueError(f"Top size must be above 0 um; got {top_um}.")
        if int(n) != n or n < 1:
            raise ValueError(f"Number of meshes must be a whole number of 1 or more; got {n}.")
        return cls(tuple(top_um / ROOT2**k for k in range(int(n))))

    @property
    def n(self) -> int:
        """Number of size classes (equal to the number of meshes)."""
        return len(self.meshes_um)

    @property
    def meshes(self) -> np.ndarray:
        """Mesh sizes in um, coarse to fine."""
        return np.array(self.meshes_um)

    @property
    def upper(self) -> np.ndarray:
        """Upper size of each class in um (its mesh)."""
        return self.meshes

    @property
    def lower(self) -> np.ndarray:
        """Lower size of each class in um; 0 for the last class."""
        return np.append(self.meshes[1:], 0.0)

    @property
    def rep(self) -> np.ndarray:
        """Representative size of each class in um, King (2012) Eq. 2.45: sqrt(upper x lower).

        The last class, which has no lower size, uses its upper mesh / sqrt(2).
        """
        rep = np.sqrt(self.upper * self.lower)
        rep[-1] = self.meshes[-1] / ROOT2
        return rep


def fractions_from_passing(passing_pct: ArrayLike) -> np.ndarray:
    """Class mass fractions from cumulative % passing at each mesh of a SizeGrid.

    passing_pct: % passing at each mesh, coarse to fine, with 100 at the top mesh.
    Returns p_i = (P_i - P_(i+1)) / 100 and, for the last class, P_(n-1) / 100.
    """
    passing = _vector(passing_pct, "Passing (%)")
    _check_passing(passing)
    if abs(passing[0] - 100.0) > 1e-6:
        raise ValueError(f"The top mesh must have 100 % passing (got {passing[0]:g} %): add a "
                         "larger mesh with 100 % passing above it.")
    passing = np.minimum.accumulate(np.clip(passing, 0.0, 100.0))
    passing[0] = 100.0
    return np.append(passing[:-1] - passing[1:], passing[-1]) / 100.0


def passing_from_fractions(p: ArrayLike) -> np.ndarray:
    """Cumulative % passing at each mesh from class mass fractions p (coarse to fine, sum 1)."""
    fractions = _vector(p, "Size fractions")
    if np.any(fractions < 0):
        raise ValueError("Size fractions must all be 0 or more.")
    if abs(fractions.sum() - 1.0) > 1e-6:
        raise ValueError(f"Size fractions must add up to 1; they add up to {fractions.sum():.6g}.")
    return 100.0 * np.cumsum(fractions[::-1])[::-1]


def check_points(meshes_um: ArrayLike, passing_pct: ArrayLike) -> tuple[np.ndarray, np.ndarray]:
    """Check a sieve analysis and return it sorted coarse to fine.

    meshes_um: sieve sizes in um, above 0, each size once; passing_pct: % passing at
    each sieve, 0 to 100, never rising as the size falls.
    """
    meshes = _vector(meshes_um, "Mesh sizes (um)")
    passing = _vector(passing_pct, "Passing (%)")
    if meshes.size != passing.size:
        raise ValueError(f"Each mesh size needs one % passing value; got {meshes.size} sizes "
                         f"and {passing.size} values.")
    if np.any(meshes <= 0):
        raise ValueError("Mesh sizes (um) must all be above 0.")
    if np.unique(meshes).size != meshes.size:
        raise ValueError("Each mesh size may appear only once.")
    order = np.argsort(-meshes)
    meshes, passing = meshes[order], passing[order]
    _check_passing(passing, meshes)
    return meshes, passing


def size_at(meshes: ArrayLike, passing: ArrayLike, fraction: float) -> float:
    """Size at which `fraction` (0 to 1) of the solids passes, e.g. 0.8 for D80.

    meshes: sizes in um (the result has the same unit); passing: % passing at each size.
    Monotone PCHIP interpolation of passing against ln(size)
    (scipy.interpolate.PchipInterpolator), solved for the size. There is no
    extrapolation: the fraction must lie within the range of the data.
    """
    sizes, pct = check_points(meshes, passing)
    if sizes.size < 2:
        raise ValueError("At least two sieve points are needed to find a size.")
    if not 0 < fraction < 1:
        raise ValueError(f"Fraction passing must lie between 0 and 1 (e.g. 0.8 for D80); got {fraction}.")
    x, y = np.log(sizes[::-1]), pct[::-1]
    target = 100.0 * fraction
    if not y[0] <= target <= y[-1]:
        raise ValueError(f"The data run from {y[0]:g} to {y[-1]:g} % passing, so D{target:g} "
                         "cannot be found without extrapolating.")
    k = int(np.searchsorted(y, target, side="left"))
    if y[k] == target:
        return float(np.exp(x[k]))
    curve = PchipInterpolator(x, y)
    return float(np.exp(brentq(lambda z: float(curve(z)) - target, x[k - 1], x[k], xtol=1e-14)))


def passing_at(meshes: ArrayLike, passing: ArrayLike, size: float) -> float:
    """% passing at `size`, the inverse of size_at.

    meshes: sizes in um (size in the same unit); passing: % passing at each size. Monotone
    PCHIP interpolation of passing against ln(size), as in size_at. There is no
    extrapolation: the size must lie within the range of the meshes.
    """
    sizes, pct = check_points(meshes, passing)
    if sizes.size < 2:
        raise ValueError("At least two sieve points are needed to find the passing at a size.")
    if not sizes[-1] <= size <= sizes[0]:
        raise ValueError(f"The data run from {sizes[-1]:g} to {sizes[0]:g} um, so the passing at "
                         f"{size:g} um cannot be found without extrapolating.")
    curve = PchipInterpolator(np.log(sizes[::-1]), pct[::-1])
    return float(np.clip(curve(math.log(size)), 0.0, 100.0))


def rosin_rammler(size: ArrayLike, d632: float, lam: float) -> np.ndarray:
    """Rosin-Rammler fraction passing, King (2012) Eq. 2.2: P = 1 - exp(-(D/D632)^lam).

    size and d632 (size at 63.2 % passing) in the same unit, um in BeneSim; lam:
    spread, dimensionless. Returns P (0 to 1).
    """
    return 1.0 - np.exp(-((np.asarray(size, dtype=float) / d632) ** lam))


def log_normal(size: ArrayLike, d50: float, sigma: float) -> np.ndarray:
    """Log-normal fraction passing, King (2012) Eqs. 2.3-2.5: P = G(ln(D/D50)/sigma).

    G is the standard normal distribution function (scipy.special.ndtr). size and d50
    in the same unit, um in BeneSim; sigma: spread, dimensionless. Returns P (0 to 1).
    """
    return ndtr(np.log(np.asarray(size, dtype=float) / d50) / sigma)


def logistic(size: ArrayLike, d50: float, lam: float) -> np.ndarray:
    """Logistic fraction passing, King (2012) Eq. 2.6: P = 1 / (1 + (D/D50)^(-lam)).

    size and d50 in the same unit, um in BeneSim; lam: spread, dimensionless.
    Returns P (0 to 1).
    """
    return 1.0 / (1.0 + (np.asarray(size, dtype=float) / d50) ** (-lam))


def gates_gaudin_schuhmann(size: ArrayLike, dmax: float, lam: float) -> np.ndarray:
    """Gates-Gaudin-Schuhmann fraction passing, King (2012) Eq. 2.13: P = (D/Dmax)^lam.

    P = 1 above Dmax. size and dmax in the same unit, um in BeneSim; lam: spread,
    dimensionless. Returns P (0 to 1).
    """
    return np.minimum(np.asarray(size, dtype=float) / dmax, 1.0) ** lam


@dataclass(frozen=True)
class DistributionModel:
    """A size distribution model: its name, King equation, parameters, P(D) and the
    ordinate y(P) that plots as a straight line against ln D (`linear_title` names it).

    spread_from_slope turns the slope of that line into the spread parameter.
    """

    name: str
    equation: str
    params: tuple[str, str]
    passing: Callable[..., np.ndarray]
    linear: Callable[[np.ndarray], np.ndarray]
    linear_title: str
    spread_from_slope: Callable[[float], float]


def _same(slope: float) -> float:
    """The slope itself is the spread parameter."""
    return slope


MODELS: dict[str, DistributionModel] = {
    "rosin_rammler": DistributionModel("Rosin-Rammler", "Eq. 2.2", ("D632", "lam"), rosin_rammler,
                                       lambda p: np.log(-np.log1p(-p)), "ln(-ln(1 - P))", _same),
    "log_normal": DistributionModel("Log-normal", "Eqs. 2.3-2.5", ("D50", "sigma"), log_normal,
                                    ndtri, "Ginv(P)", lambda slope: 1.0 / slope),
    "logistic": DistributionModel("Logistic", "Eq. 2.6", ("D50", "lam"), logistic,
                                  lambda p: np.log(p / (1.0 - p)), "ln(P/(1 - P))", _same),
    "ggs": DistributionModel("Gates-Gaudin-Schuhmann", "Eq. 2.13", ("Dmax", "lam"),
                             gates_gaudin_schuhmann, np.log, "ln P", _same),
}


def _model(model: str) -> DistributionModel:
    """Look up a model by key; ValueError for an unknown key."""
    if model not in MODELS:
        raise ValueError(f"Unknown size distribution model '{model}'; use one of {', '.join(MODELS)}.")
    return MODELS[model]


def linear_coordinate(model: str, passing_pct: ArrayLike) -> np.ndarray:
    """The model's straight-line ordinate y(P) for % passing values (NaN at 0 and 100 %)."""
    p = np.asarray(passing_pct, dtype=float) / 100.0
    inside = (p > 0) & (p < 1)
    y = np.full(p.shape, np.nan)
    y[inside] = _model(model).linear(p[inside])
    return y


@dataclass(frozen=True)
class FitResult:
    """One fitted model. params: size parameter (unit of the sizes, um in BeneSim) and
    spread; sse: sum of squared errors in (% points)^2; max_error: largest absolute
    error in % points; residuals: model minus data in % points at `sizes` (coarse to fine).
    """

    model: str
    params: dict[str, float]
    sse: float
    max_error: float
    sizes: tuple[float, ...]
    residuals: tuple[float, ...]

    @property
    def name(self) -> str:
        """Display name of the model, e.g. "Rosin-Rammler"."""
        return MODELS[self.model].name

    def passing(self, sizes: ArrayLike) -> np.ndarray:
        """Model % passing at `sizes` (same unit as the fitted sizes)."""
        return 100.0 * MODELS[self.model].passing(np.asarray(sizes, dtype=float), *self.params.values())


def fit_model(sizes: ArrayLike, passing: ArrayLike, model: str) -> FitResult:
    """Fit one distribution model (a key of MODELS) to a sieve analysis (King Ch. 2).

    sizes in um (the size parameter comes back in the same unit); passing in % at each
    size. A straight line in the model's linear coordinates (points with 0 < P < 1)
    gives the starting guess; scipy.optimize.least_squares on P then refines it with
    both parameters kept positive.
    """
    spec = _model(model)
    d, pct = check_points(sizes, passing)
    p = pct / 100.0
    inside = (p > 0) & (p < 1)
    if inside.sum() < 2:
        raise ValueError("At least two points must lie strictly between 0 and 100 % passing.")
    slope, intercept = np.polyfit(np.log(d[inside]), spec.linear(p[inside]), 1)
    if not slope > 0:
        raise ValueError("Passing does not rise with size, so no distribution model can be fitted.")
    start = [math.exp(-intercept / slope), spec.spread_from_slope(slope)]
    fit = least_squares(lambda q: spec.passing(d, *q) - p, start, bounds=(0.0, np.inf),
                        x_scale="jac", ftol=1e-15, xtol=1e-15, gtol=1e-15)
    residuals = 100.0 * fit.fun
    return FitResult(model, dict(zip(spec.params, (float(v) for v in fit.x))),
                     float(np.sum(residuals**2)), float(np.max(np.abs(residuals))),
                     tuple(float(v) for v in d), tuple(float(v) for v in residuals))


def fit_all(sizes: ArrayLike, passing: ArrayLike) -> list[FitResult]:
    """Fit all four models of MODELS and rank them by SSE, best first (3 points or more)."""
    if np.size(sizes) < 3:
        raise ValueError(f"At least 3 sieve points are needed to fit the models; got {np.size(sizes)}.")
    return sorted((fit_model(sizes, passing, m) for m in MODELS), key=lambda f: f.sse)


def passing_from_retained(retained: ArrayLike, pan: float = 0.0) -> np.ndarray:
    """Cumulative % passing at each sieve from the mass retained on each sieve.

    retained: mass on each sieve, coarse to fine (any mass unit); pan: mass below the
    smallest sieve (same unit). Passing at a sieve = mass on the finer sieves and in
    the pan, as % of the total mass.
    """
    mass = _vector(retained, "Mass retained")
    if np.any(mass < 0) or pan < 0:
        raise ValueError("Mass retained must be 0 or more on every sieve and in the pan.")
    total = mass.sum() + pan
    if not total > 0:
        raise ValueError("The total mass is 0: enter the mass retained on each sieve.")
    finer = np.cumsum(mass[::-1])[::-1] - mass + pan
    return 100.0 * finer / total


def retained_from_passing(passing_pct: ArrayLike) -> tuple[np.ndarray, float]:
    """Mass retained on each sieve and in the pan, in % of the total, from % passing.

    passing_pct: % passing at each sieve, coarse to fine. The top sieve retains
    100 - P_0; the pan holds the % passing the smallest sieve.
    """
    passing = _vector(passing_pct, "Passing (%)")
    _check_passing(passing)
    return -np.diff(np.concatenate([[100.0], passing])), float(passing[-1])


def add_top_mesh(meshes_um: ArrayLike, passing_pct: ArrayLike) -> tuple[np.ndarray, np.ndarray]:
    """Return the sieve points with 100 % passing at the top mesh, as SizeGrid streams need.

    If the coarsest point is below 100 %, a mesh one root-2 step larger (King Sec. 2.2)
    is put above it with 100 % passing. Sizes in um, passing in %, coarse to fine.
    """
    meshes, passing = check_points(meshes_um, passing_pct)
    if passing[0] >= 100.0 - 1e-6:
        return meshes, passing
    return np.insert(meshes, 0, meshes[0] * ROOT2), np.insert(passing, 0, 100.0)


MESH_COLUMNS: dict[str, float] = {"mesh_um": 1.0, "mesh_mm": 1000.0, "mesh_in": INCH_MM * 1000.0}


def read_size_csv(path: str | Path, column: str = "percent_passing") -> tuple[np.ndarray, np.ndarray]:
    """Read a sieve analysis from a CSV in data/: lines starting with # are comments;
    a column mesh_um, mesh_mm or mesh_in (1 in = 25.4 mm), and the % passing in `column`.
    Returns (meshes in um, % passing), coarse to fine.
    """
    table = pd.read_csv(path, comment="#")
    mesh = next((name for name in MESH_COLUMNS if name in table), None)
    if mesh is None:
        raise ValueError(f"{Path(path).name} needs a column mesh_um, mesh_mm or mesh_in.")
    meshes = np.round(table[mesh].to_numpy(dtype=float) * MESH_COLUMNS[mesh], 9)
    if column not in table:
        raise ValueError(f"{Path(path).name} needs a column {column}.")
    return check_points(meshes, table[column].to_numpy(dtype=float))
