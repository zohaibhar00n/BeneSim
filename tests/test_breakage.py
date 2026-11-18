"""Tests for models/breakage.py: the breakage function (King Eq. 5.11), King Example 5.2 and
the breakage matrix (Eq. 5.52-5.53)."""

import math

import numpy as np
import pytest

from models.breakage import breakage_matrix, breakage_power
from models.sizes import SizeGrid

EXAMPLE_5_2 = (0.3, 0.45, 3.2)  # K, n1, n2


def test_example_5_2() -> None:
    parent = math.sqrt(13.4 * 9.5)  # mm, representative size of the class 13.4 to 9.5 mm
    b = breakage_power(7.5, parent, *EXAMPLE_5_2) - breakage_power(5.6, parent, *EXAMPLE_5_2)
    assert b == pytest.approx(0.1458, abs=5e-5)
    assert b == pytest.approx(0.1459, abs=2e-4)  # the book's value


def test_example_5_2_from_the_matrix() -> None:
    grid = SizeGrid((13400.0, 9500.0, 7500.0, 5600.0))  # um
    assert breakage_matrix(grid, *EXAMPLE_5_2)[2, 0] == pytest.approx(0.1458, abs=5e-5)


def test_breakage_function_limits() -> None:
    assert breakage_power(0.0, 10.0, *EXAMPLE_5_2) == 0.0
    assert np.all(breakage_power([10.0, 12.0, 100.0], 10.0, *EXAMPLE_5_2) == 1.0)
    x = np.linspace(0.0, 10.0, 50)
    assert np.all(np.diff(breakage_power(x, 10.0, *EXAMPLE_5_2)) > 0)


def test_breakage_function_is_the_power_law_mixture() -> None:
    assert breakage_power(2.0, 8.0, 0.3, 0.5, 2.5) == pytest.approx(0.3 * 0.25**0.5 + 0.7 * 0.25**2.5)


@pytest.mark.parametrize("parameters", [(0.3, 0.5, 2.5), (0.3, 0.5, 4.5), (0.0, 1.0, 3.0),
                                        (1.0, 0.7, 2.0), EXAMPLE_5_2])
@pytest.mark.parametrize("grid", [SizeGrid.root2(64000.0, 10), SizeGrid.root2(1000.0, 25),
                                  SizeGrid((13400.0, 9500.0, 7500.0, 5600.0))])
def test_breakage_matrix_columns_sum_to_one(grid: SizeGrid, parameters: tuple) -> None:
    b = breakage_matrix(grid, *parameters)
    assert b.shape == (grid.n, grid.n)
    assert np.allclose(b.sum(axis=0), 1.0, rtol=0.0, atol=1e-12)
    assert np.all(b >= 0)
    assert np.all(np.triu(b, k=1) == 0)  # nothing above the diagonal
    assert b[-1, -1] == 1.0


@pytest.mark.parametrize("K, n1, n2", [(-0.1, 0.5, 2.5), (1.1, 0.5, 2.5), (0.3, 0.0, 2.5),
                                       (0.3, 0.5, -1.0), (math.nan, 0.5, 2.5)])
def test_bad_parameters_raise(K: float, n1: float, n2: float) -> None:
    with pytest.raises(ValueError):
        breakage_power(1.0, 2.0, K, n1, n2)
    with pytest.raises(ValueError):
        breakage_matrix(SizeGrid.root2(1000.0, 5), K, n1, n2)


def test_bad_sizes_raise() -> None:
    with pytest.raises(ValueError, match="Parent size"):
        breakage_power(1.0, 0.0, *EXAMPLE_5_2)
    with pytest.raises(ValueError, match="Progeny sizes"):
        breakage_power(-1.0, 2.0, *EXAMPLE_5_2)
