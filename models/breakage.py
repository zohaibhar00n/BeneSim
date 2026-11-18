"""Breakage function and breakage matrix, King (2012) Sec. 5.3, Eq. 5.11 and 5.52-5.53.

B(x; y) is the fraction of the progeny finer than size x when a parent particle of size
y breaks. Sizes x and y share one unit (mm or um); the matrix works on a SizeGrid in um.
"""

import math

import numpy as np

from models.sizes import ArrayLike, SizeGrid


def _check_parameters(K: float, n1: float, n2: float) -> None:
    """ValueError unless 0 <= K <= 1 and n1, n2 > 0."""
    if not (math.isfinite(K) and 0 <= K <= 1):
        raise ValueError(f"Breakage parameter K must lie between 0 and 1; got {K}.")
    for name, value in (("n1", n1), ("n2", n2)):
        if not (math.isfinite(value) and value > 0):
            raise ValueError(f"Breakage exponent {name} must be above 0; got {value}.")


def breakage_power(x: float | ArrayLike, y: float, K: float, n1: float, n2: float) -> np.ndarray:
    """Cumulative breakage function, power-law mixture, King (2012) Eq. 5.11:
    B(x; y) = K*(x/y)^n1 + (1 - K)*(x/y)^n2 for x < y, and B = 1 for x >= y.

    x: progeny size(s), 0 or more; y: parent size, above 0 (same unit as x, mm or um);
    K: weight of the first term, 0 to 1; n1, n2: exponents, above 0 (dimensionless).
    Returns B (0 to 1), the fraction of the progeny finer than x.
    """
    _check_parameters(K, n1, n2)
    if not (math.isfinite(y) and y > 0):
        raise ValueError(f"Parent size y must be above 0; got {y}.")
    size = np.asarray(x, dtype=float)
    if not np.all(np.isfinite(size)) or np.any(size < 0):
        raise ValueError("Progeny sizes x must all be numbers of 0 or more.")
    ratio = np.minimum(size / y, 1.0)
    return K * ratio**n1 + (1.0 - K) * ratio**n2


def breakage_matrix(grid: SizeGrid, K: float, n1: float, n2: float) -> np.ndarray:
    """Breakage matrix b on a size grid, King (2012) Eq. 5.52-5.53, with B from Eq. 5.11.

    b[i, j] is the fraction of the broken material of parent class j that lands in
    progeny class i (classes coarse to fine; parent size = representative size of
    class j, in um):
      b_ij = B(upper_i; rep_j) - B(lower_i; rep_j) for i > j (B at size 0 is 0),
      b_jj = 1 - B(lower_j; rep_j) (1 for the last class), b_ij = 0 for i < j.
    K, n1 and n2 as in breakage_power. Every column sums to 1.
    """
    _check_parameters(K, n1, n2)
    b = np.zeros((grid.n, grid.n))
    for j, parent in enumerate(grid.rep):
        b[j, j] = 1.0 - float(breakage_power(grid.lower[j], parent, K, n1, n2))
        below = slice(j + 1, grid.n)
        b[below, j] = (breakage_power(grid.upper[below], parent, K, n1, n2)
                       - breakage_power(grid.lower[below], parent, K, n1, n2))
    return b
