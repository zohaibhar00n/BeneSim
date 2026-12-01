"""Tests for models/massbal.py: flow reconciliation and the node balance (Prompt 15 A and B)."""

import numpy as np
import pytest

from models.massbal import (adjust, incidence_from_flowsheet, node_balance, reconcile_flows, solids_flows,
                            two_product)
from models.templates import grinding_circuit

# Streams fresh feed, mill discharge, cyclone feed, underflow, overflow; nodes sump, cyclone, mill.
GRINDING_A = [[1, 1, -1, 0, 0], [0, 0, 1, -1, -1], [0, -1, 0, 1, 0]]
GRINDING_X = np.array([160.0, 395.0, 560.0, 380.0, 166.0])


def test_single_node() -> None:
    r = reconcile_flows([100.0, 61.0, 41.0], [2.0, 1.0, 1.0], [[1, -1, -1]])
    assert r.reconciled == pytest.approx([101.333, 60.667, 40.667], abs=5e-4)
    assert r.j_value == pytest.approx(0.6667, abs=5e-5)
    assert r.j_limit == pytest.approx(3.8415, abs=5e-5)
    assert r.passed
    assert r.adjustments == pytest.approx(r.reconciled - r.measured)
    assert r.standardised == pytest.approx(np.abs(r.adjustments) / r.sigma)


def test_grinding_circuit() -> None:
    r = reconcile_flows(GRINDING_X, 0.02 * GRINDING_X, GRINDING_A)
    assert r.reconciled == pytest.approx([163.217, 389.057, 552.274, 389.057, 163.217], rel=1e-4)
    assert r.j_value == pytest.approx(4.175, abs=5e-4)
    assert r.j_limit == pytest.approx(7.8147, abs=5e-5)
    assert r.passed
    assert np.asarray(GRINDING_A) @ r.reconciled == pytest.approx(np.zeros(3), abs=1e-9)


def test_gross_error() -> None:
    x = GRINDING_X.copy()
    x[4] = 140.0
    names = ["fresh feed", "mill discharge", "cyclone feed", "underflow", "overflow"]
    r = reconcile_flows(x, 0.02 * x, GRINDING_A, names)
    assert r.j_value == pytest.approx(27.63, abs=5e-3)
    assert not r.passed
    assert r.suspects[0] == "overflow"


def test_rank_deficient_matrix_raises() -> None:
    with pytest.raises(ValueError, match="full row"):
        reconcile_flows([1.0, 1.0], [0.1, 0.1], [[1, -1], [-1, 1]])


def test_bad_sigma_raises() -> None:
    with pytest.raises(ValueError, match="standard deviation"):
        reconcile_flows([100.0, 61.0, 41.0], [2.0, 0.0, 1.0], [[1, -1, -1]])


def test_incidence_grinding_template() -> None:
    plant, _ = grinding_circuit()
    result = plant.solve()
    A, names = incidence_from_flowsheet(plant)
    assert names == ["fresh feed", "cyclone underflow", "mill discharge", "cyclone feed", "cyclone overflow"]
    assert A.shape == (3, 5)
    flows = solids_flows(result, names)
    assert np.max(np.abs(A @ flows)) / np.max(flows) < 1e-9


def test_two_product_prompt_10_bank() -> None:
    t = two_product(1.039, 11.28, 0.1144)
    assert t.split == pytest.approx(0.082808, abs=5e-7)
    assert 100.0 * t.recovery == pytest.approx(89.90, abs=5e-3)
    assert t.enrichment == pytest.approx(10.857, abs=5e-4)
    assert 100.0 * t.split == pytest.approx(8.280, abs=5e-3)  # 8.280 t/h of 100 t/h (Prompt 10)


def test_two_product_equal_assays_raise() -> None:
    with pytest.raises(ValueError, match="c = t"):
        two_product(1.0, 2.0, 2.0)


def test_three_components() -> None:
    n = node_balance([6.7, 14.6, 47.9], [19.6, 30.5, 10.2], [2.1, 9.8, 59.5])
    assert n.split == pytest.approx(0.237499, abs=5e-7)
    assert n.residuals == pytest.approx([0.44376, -0.11624, 0.10872], abs=5e-6)
    assert n.feed == pytest.approx([6.4291, 14.6710, 47.8336], abs=5e-5)
    assert 100.0 * n.recoveries == pytest.approx([72.643, 49.347, 5.072], abs=5e-4)
    closure = n.feed - n.split * n.first - (1.0 - n.split) * n.second
    assert np.max(np.abs(closure)) < 1e-12


def test_size_fractions_still_sum_to_one() -> None:
    f, c, t = np.array([0.2, 0.3, 0.5]), np.array([0.4, 0.35, 0.25]), np.array([0.05, 0.25, 0.7])
    n = node_balance(f, c, t, (1.0, 2.0, 0.5))
    for values in (n.feed, n.first, n.second):
        assert values.sum() == pytest.approx(1.0, abs=1e-12)


def test_adjust_with_given_split_closes() -> None:
    _, f, c, t = adjust(1.0, 3.0, 0.5, 0.4)
    assert f - 0.4 * c - 0.6 * t == pytest.approx(0.0, abs=1e-14)


# ---- Prompt 26: uncertainty of the reconciled flows ------------------------------------------


@pytest.mark.parametrize("x, sigma, A, reconciled, sd", [
    ([100.0, 61.0, 41.0], [2.0, 1.0, 1.0], [[1, -1, -1]], [101.333, 60.667, 40.667], [1.1547, 0.9129, 0.9129]),
    (GRINDING_X, 0.02 * GRINDING_X, GRINDING_A, [163.217, 389.057, 552.274, 389.057, 163.217],
     [2.2656, 4.9396, 5.2489, 4.9396, 2.2656]),
], ids=["single node", "grinding survey"])
def test_reconciled_flows_and_their_sd(x, sigma, A, reconciled, sd) -> None:
    r = reconcile_flows(x, sigma, A)
    assert r.reconciled == pytest.approx(reconciled, rel=1e-4)
    assert r.reconciled_sigma == pytest.approx(sd, rel=1e-4)
    assert r.reconciled_sigma == pytest.approx(np.sqrt(np.diag(r.covariance)))
    assert np.asarray(A, float) @ r.covariance @ np.asarray(A, float).T == pytest.approx(0.0, abs=1e-9)
    assert r.covariance == pytest.approx(r.covariance.T, abs=1e-12)
    assert np.all(r.reconciled_sigma <= r.sigma)  # the balances only add information


def test_single_node_j_value_unchanged() -> None:
    r = reconcile_flows([100.0, 61.0, 41.0], [2.0, 1.0, 1.0], [[1, -1, -1]])
    assert r.j_value == pytest.approx(0.6667, abs=5e-5)
