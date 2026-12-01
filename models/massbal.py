"""Mass balancing of plant survey data by least squares.

King (2012) Sec. 10.2 warns that models only show trends until they are calibrated against
plant data; the measurements must first be reconciled so that mass is conserved. The
methods are the standard least-squares mass-balance methods of mineral processing (for
example Wills and Finch, Mineral Processing Technology, 8th ed., 2016, Ch. 3), written out
in Prompt 15:

A - flow reconciliation of any network: measured flows x (t/h) with standard deviations
    sigma, node balances A x = 0, V = diag(sigma^2):
    r = A x, lambda = (A V A^T)^-1 r, x^ = x - V A^T lambda, J = r^T (A V A^T)^-1 r.
    Prompt 26 adds the covariance of the reconciled flows, V^ = V - V A^T (A V A^T)^-1 A V
    (the standard covariance of least-squares reconciled values, e.g. Narasimhan and Jordache,
    Data Reconciliation and Gross Error Detection, 2000).
B - one node with assays (one feed, two products): the two-product formula, and the
    least-squares split s with adjusted values that close every balance.
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from scipy.stats import chi2

from models.flowsheet import Flowsheet, FlowsheetResult
from models.sizes import ArrayLike

CONFIDENCE = 0.95  # of the global chi-square test
SUSPECTS = 3  # streams listed when the global test finds a gross error


@dataclass(frozen=True)
class FlowReconciliation:
    """Result of reconcile_flows: flows in t/h by stream (same order as names).

    standardised = |reconciled - measured| / sigma; j_value is the global test J, j_limit
    the 95 % value of chi-square with one degree of freedom per node; passed is
    J <= j_limit; suspects are the streams with the largest standardised adjustment
    (largest first), the likely gross errors when the test fails. covariance (n x n, (t/h)^2)
    is V^ of the reconciled flows and reconciled_sigma (t/h) the square root of its diagonal.
    """

    names: tuple[str, ...]
    measured: np.ndarray
    sigma: np.ndarray
    reconciled: np.ndarray
    adjustments: np.ndarray
    standardised: np.ndarray
    residuals: np.ndarray
    j_value: float
    j_limit: float
    passed: bool
    suspects: tuple[str, ...]
    covariance: np.ndarray
    reconciled_sigma: np.ndarray


def _numbers(values: ArrayLike, name: str) -> np.ndarray:
    """`values` as a 1-D float array; ValueError for an empty list or a cell that is not a number."""
    try:
        array = np.array(values, dtype=float).ravel()
    except (TypeError, ValueError):
        raise ValueError(f"{name} must all be numbers.") from None
    if array.size == 0 or not np.all(np.isfinite(array)):
        raise ValueError(f"{name} needs a number in every cell.")
    return array


def reconcile_flows(x: ArrayLike, sigma: ArrayLike, A: ArrayLike | Sequence[Sequence[float]],
                    names: Sequence[str] | None = None) -> FlowReconciliation:
    """Reconcile measured flows so that every node balances (least squares, Prompt 15 A).

    x: measured flows in t/h, one per stream; sigma: their standard deviations in t/h (each
    above 0); A: node incidence matrix, one row per node and one column per stream (+1 for
    a stream entering the node, -1 for one leaving it); names: stream names (default
    "Stream 1", ...). With V = diag(sigma^2): r = A x, lambda = (A V A^T)^-1 r,
    x^ = x - V A^T lambda and J = r^T (A V A^T)^-1 r, compared with
    scipy.stats.chi2.ppf(0.95, number of nodes). The covariance of the reconciled flows is
    V^ = V - V A^T (A V A^T)^-1 A V (covariance of least-squares reconciled values, Narasimhan and
    Jordache, Data Reconciliation and Gross Error Detection, 2000); tiny negative diagonal
    values from rounding are set to 0.
    """
    flows = _numbers(x, "Measured flows (t/h)")
    sd = _numbers(sigma, "Standard deviations (t/h)")
    matrix = np.atleast_2d(np.array(A, dtype=float))
    labels = tuple(names) if names is not None else tuple(f"Stream {k + 1}" for k in range(flows.size))
    if sd.size != flows.size or len(labels) != flows.size:
        raise ValueError(f"Each of the {flows.size} streams needs one measured flow, one standard "
                         "deviation and one name.")
    if np.any(sd <= 0):
        raise ValueError("Every standard deviation must be above 0 t/h.")
    if matrix.shape[1] != flows.size or not np.all(np.isfinite(matrix)):
        raise ValueError(f"The incidence matrix needs one column per stream ({flows.size}); "
                         f"it has {matrix.shape[1]}.")
    if np.linalg.matrix_rank(matrix) < matrix.shape[0]:
        raise ValueError("The node balances are not independent (the incidence matrix has no full row "
                         "rank): remove a node whose balance follows from the others, or a node "
                         "without streams.")
    v = sd**2
    residuals = matrix @ flows
    m = (matrix * v) @ matrix.T
    lam = np.linalg.solve(m, residuals)
    reconciled = flows - v * (matrix.T @ lam)
    adjustments = reconciled - flows
    standardised = np.abs(adjustments) / sd
    j_value = float(residuals @ lam)
    j_limit = float(chi2.ppf(CONFIDENCE, matrix.shape[0]))
    order = np.argsort(-standardised, kind="stable")[:SUSPECTS]
    covariance = _reconciled_covariance(matrix, v, m)
    return FlowReconciliation(labels, flows, sd, reconciled, adjustments, standardised, residuals,
                              j_value, j_limit, j_value <= j_limit, tuple(labels[k] for k in order),
                              covariance, np.sqrt(np.diag(covariance)))


def _reconciled_covariance(matrix: np.ndarray, v: np.ndarray, m: np.ndarray) -> np.ndarray:
    """V^ = V - V A^T (A V A^T)^-1 A V with V = diag(v) and m = A V A^T, in (t/h)^2; tiny
    negative diagonal values from rounding are set to 0."""
    va = (matrix * v).T  # V A^T
    covariance = np.diag(v) - va @ np.linalg.solve(m, va.T)
    np.fill_diagonal(covariance, np.clip(np.diag(covariance), 0.0, None))
    return covariance


def incidence_from_flowsheet(flowsheet: Flowsheet) -> tuple[np.ndarray, list[str]]:
    """Node incidence matrix of a Flowsheet (Prompt 8) for its solids flows, and the stream names.

    One row per unit (in the order the units were added) and one column per stream: the
    fresh feeds, then the port streams in connection order (plant products included). A
    stream gets +1 in the row of the unit it enters and -1 in the row of the unit it
    leaves. Where several streams enter a unit, they all enter its row (the mixing point
    belongs to the unit). Units that add water or change sizes still conserve solids.
    """
    flowsheet.validate()
    units = list(flowsheet.units)
    row = {name: k for k, name in enumerate(units)}
    names = list(flowsheet.feeds) + [link.name for link in flowsheet.links]
    matrix = np.zeros((len(units), len(names)))
    for k, (_, to_unit) in enumerate(flowsheet.feeds.values()):
        matrix[row[to_unit], k] = 1.0
    for k, link in enumerate(flowsheet.links, start=len(flowsheet.feeds)):
        matrix[row[link.from_unit], k] = -1.0
        if link.to_unit is not None:
            matrix[row[link.to_unit], k] = 1.0
    return matrix, names


def solids_flows(result: FlowsheetResult, names: Sequence[str]) -> np.ndarray:
    """Solids flows in t/h of the streams `names` of a solved flowsheet."""
    return np.array([result.streams[name].solids_tph for name in names])


@dataclass(frozen=True)
class TwoProduct:
    """Two-product formula: mass split C/F, recovery (fraction) and enrichment ratio c/f."""

    split: float
    recovery: float
    enrichment: float


def two_product(f: float, c: float, t: float) -> TwoProduct:
    """The two-product formula for one assay (Prompt 15 B).

    f, c, t: assay of the feed, the first product (concentrate) and the second product
    (tailing), in the same unit (e.g. % Cu). C/F = (f - t)/(c - t);
    recovery = c (f - t)/(f (c - t)); enrichment ratio = c/f.
    """
    f, c, t = (float(v) for v in _numbers([f, c, t], "Assays f, c and t"))
    if c == t:
        raise ValueError("The first and second products have the same assay (c = t), so the split "
                         "cannot be found: the assays must differ.")
    if f == 0:
        raise ValueError("The feed assay f is 0, so recovery and enrichment ratio cannot be found.")
    return TwoProduct((f - t) / (c - t), c * (f - t) / (f * (c - t)), c / f)


@dataclass(frozen=True)
class NodeBalance:
    """Result of node_balance, one value per component j (arrays) unless noted.

    split: s = first product / feed (one number); residuals r_j = f_j - s c_j - (1 - s) t_j
    of the measured values; feed, first and second: the adjusted values f'_j, c'_j and t'_j;
    recoveries: s c'_j / f'_j to the first product (fractions).
    """

    split: float
    residuals: np.ndarray
    feed: np.ndarray
    first: np.ndarray
    second: np.ndarray
    recoveries: np.ndarray


def _sigmas(sigmas: Sequence[float]) -> tuple[float, float, float]:
    """The three standard deviations (feed, first, second product); ValueError unless each is above 0."""
    values = _numbers(sigmas, "Standard deviations sF, sC and sT")
    if values.size != 3 or np.any(values <= 0):
        raise ValueError("Give three standard deviations above 0: sF (feed), sC (first product) and "
                         "sT (second product).")
    return float(values[0]), float(values[1]), float(values[2])


def adjust(f: ArrayLike, c: ArrayLike, t: ArrayLike, s: float,
           sigmas: Sequence[float] = (1.0, 1.0, 1.0)) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Adjust the values of one node to close every balance for a given split s (Prompt 15 B).

    f, c, t: values of each component j in the feed, first and second product; s: split
    first product / feed; sigmas: one standard deviation per stream (sF, sC, sT).
    r_j = f_j - s c_j - (1 - s) t_j; lambda_j = r_j / (sF^2 + s^2 sC^2 + (1 - s)^2 sT^2);
    f'_j = f_j - sF^2 lambda_j, c'_j = c_j + s sC^2 lambda_j, t'_j = t_j + (1 - s) sT^2 lambda_j.
    Returns (residuals, f', c', t').
    """
    sf, sc, st = _sigmas(sigmas)
    f, c, t = (np.asarray(v, dtype=float) for v in (f, c, t))
    residuals = f - s * c - (1.0 - s) * t
    lam = residuals / (sf**2 + s**2 * sc**2 + (1.0 - s) ** 2 * st**2)
    return residuals, f - sf**2 * lam, c + s * sc**2 * lam, t + (1.0 - s) * st**2 * lam


def node_balance(f: ArrayLike, c: ArrayLike, t: ArrayLike,
                 sigmas: Sequence[float] = (1.0, 1.0, 1.0)) -> NodeBalance:
    """Balance one node (one feed, two products) on several components (Prompt 15 B).

    f, c, t: values of each component j (assays, or the size-class fractions of a stream)
    in the feed, first and second product; sigmas: one standard deviation per stream
    (sF, sC, sT; default 1). s = sum_j (f_j - t_j)(c_j - t_j) / sum_j (c_j - t_j)^2, then the
    adjustment of adjust(). Size fractions that summed to 1 still sum to 1.
    """
    feed = _numbers(f, "Feed values")
    first = _numbers(c, "First product values")
    second = _numbers(t, "Second product values")
    if not feed.size == first.size == second.size:
        raise ValueError(f"Feed, first and second product need the same number of components; got "
                         f"{feed.size}, {first.size} and {second.size}.")
    spread = float(np.sum((first - second) ** 2))
    if spread == 0:
        raise ValueError("The first and second products have the same values for every component, so "
                         "the split cannot be found.")
    s = float(np.sum((feed - second) * (first - second)) / spread)
    residuals, f_adj, c_adj, t_adj = adjust(feed, first, second, s, sigmas)
    with np.errstate(divide="ignore", invalid="ignore"):
        recoveries = np.where(f_adj != 0, s * c_adj / f_adj, np.nan)
    return NodeBalance(s, residuals, f_adj, c_adj, t_adj, recoveries)
