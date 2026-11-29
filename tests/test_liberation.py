"""Tests for models/liberation.py: the beta liberation distribution of King Example 3.1 and
Table 3.1, the Andrews-Mika diagram of King Example 3.2 and the grade-class feed."""

import numpy as np
import pytest
from scipy.integrate import quad

from models.checks import PASS, registered, run_all
from models.liberation import (CLASS_GRADES, EXAMPLE_3_1_TRUE_MEAN, EXAMPLE_3_2, EXAMPLE_3_2_PRINTED_DELTA,
                               am_boundaries, am_delta, beta_classes, beta_cumulative, beta_density,
                               beta_parameters, class_labels, cumulative_from_classes, fractional_liberation,
                               grade_class_types, liberated_feed, load_table_3_1, mean_from_classes,
                               mean_grade, mean_simpson, progeny, progeny_classes)
from models.sizes import SizeGrid

TABLE = load_table_3_1()["fraction"].to_numpy()
BOOK = 0.002  # tolerance on the book's three-figure values


def test_table_3_1_sums_to_one() -> None:
    assert len(TABLE) == 12
    assert round(TABLE.sum(), 4) == 1.0000


def test_table_3_1_means() -> None:
    assert mean_from_classes(TABLE) == pytest.approx(0.285, abs=0.0005)
    assert mean_simpson(TABLE) == pytest.approx(0.281, abs=0.0005)
    points = cumulative_from_classes(TABLE)
    assert points[0] == pytest.approx(0.2) and points[-1] == pytest.approx(0.9)


def test_table_3_1_liberation() -> None:
    mineral, gangue = fractional_liberation(TABLE[0], TABLE[-1], EXAMPLE_3_1_TRUE_MEAN)
    assert mineral == pytest.approx(0.364, abs=0.0005)
    assert gangue == pytest.approx(0.276, abs=0.0005)


@pytest.mark.parametrize("sd, a, b", [(0.1, 4.4375, 13.3125), (0.2, 0.9219, 2.7656), (0.3, 0.2708, 0.8125)])
def test_beta_parameters(sd: float, a: float, b: float) -> None:
    got = beta_parameters(0.25, sd**2)
    assert got == pytest.approx((a, b), abs=0.0001)
    assert got[0] / sum(got) == pytest.approx(0.25)


@pytest.mark.parametrize("variance", [0.1875, 0.2, 0.0, -0.01])
def test_beta_parameters_reject_large_variance(variance: float) -> None:
    with pytest.raises(ValueError, match="variance"):
        beta_parameters(0.25, variance)


def test_beta_distribution_integrates_and_has_its_mean() -> None:
    l0, l1, (a, b) = 0.2, 0.1, beta_parameters(0.3, 0.02)
    locked, _ = quad(lambda g: float(beta_density(g, l0, l1, a, b)), 0.0, 1.0)
    assert locked == pytest.approx(0.7, abs=1e-6)
    assert beta_cumulative([0.0, 1.0], l0, l1, a, b) == pytest.approx([0.2, 0.9])
    classes = beta_classes(l0, l1, a, b)
    assert classes.sum() == pytest.approx(1.0)
    assert mean_simpson(classes) == pytest.approx(mean_grade(l0, l1, 0.3), abs=0.002)


def test_liberated_fractions_must_leave_locked_particles() -> None:
    with pytest.raises(ValueError, match="L0 \\+ L1"):
        beta_classes(0.6, 0.4, 1.0, 1.0)


def test_class_layout() -> None:
    assert CLASS_GRADES == pytest.approx([0, 0.05, 0.15, 0.25, 0.35, 0.45, 0.55, 0.65, 0.75, 0.85, 0.95, 1])
    assert class_labels()[:2] == ["g = 0", "0.0-0.1"] and class_labels()[-1] == "g = 1"


def test_example_3_2_at_212() -> None:
    p = progeny(212.0, **EXAMPLE_3_2, as_in_example=True)
    assert (p.gu, p.gl, p.f, p.gam, p.a, p.b) == pytest.approx((0.878, 0.136, 0.485, 1.061, 0.535, 0.526), abs=BOOK)
    assert not p.liberated and p.l0 == 0.0 and p.l1 == 0.0


def test_example_3_2_at_53() -> None:
    p = progeny(53.0, **EXAMPLE_3_2, as_in_example=True)
    assert (p.gu, p.gl, p.f, p.gam) == pytest.approx((1.158, -0.140, 0.791, 0.265), abs=BOOK)
    assert (p.l0, p.l1, p.g_mean, p.a_m, p.b_m) == pytest.approx((0.382, 0.397, 0.484, 0.128, 0.137), abs=BOOK)


def test_example_3_2_delta_printed() -> None:
    assert am_delta(3394.0, 200.0, 2.0, 0.5) == pytest.approx(0.485, abs=0.0005)
    shape = {k: EXAMPLE_3_2[k] for k in ("dp1_um", "g1", "d_lib_um", "delta0", "x", "s")}
    for dp in (212.0, 53.0):
        assert am_boundaries(dp, **shape) == pytest.approx(
            am_boundaries(dp, **shape, delta=EXAMPLE_3_2_PRINTED_DELTA), abs=1e-12)


def test_default_form_at_212() -> None:
    p = progeny(212.0, **EXAMPLE_3_2)
    assert (p.a, p.b) == pytest.approx((0.5258, 0.5342), abs=0.0001)
    assert p.mean_grade == pytest.approx(0.504, abs=1e-12)


def test_default_form_at_53() -> None:
    p = progeny(53.0, **EXAMPLE_3_2)
    assert (p.l0, p.l1, p.g_mean) == pytest.approx((0.3896, 0.3887, 0.5202), abs=0.0001)
    assert p.mean_grade == pytest.approx(0.504, abs=1e-12)


@pytest.mark.parametrize("dp", [3000.0, 1000.0, 212.0, 100.0, 53.0, 20.0])
@pytest.mark.parametrize("as_in_example", [False, True])
def test_classes_sum_to_one(dp: float, as_in_example: bool) -> None:
    classes = progeny_classes(dp, **EXAMPLE_3_2, as_in_example=as_in_example)
    assert classes.shape == (12,) and np.all(classes >= 0)
    assert classes.sum() == pytest.approx(1.0, abs=1e-12)
    assert beta_classes(0.2, 0.1, *beta_parameters(0.25, 0.01)).sum() == pytest.approx(1.0, abs=1e-12)


def test_parent_finer_than_liberation_size_uses_delta() -> None:
    gu, gl = am_boundaries(50.0, 100.0, 0.4, 200.0)
    delta = am_delta(100.0, 200.0)
    assert gu == pytest.approx(0.4 * 2.0**delta) and 1.0 - gl == pytest.approx(0.6 * 2.0**delta)


def test_andrews_mika_bad_input() -> None:
    with pytest.raises(ValueError, match="below the parent size"):
        progeny(3394.0, **EXAMPLE_3_2)
    with pytest.raises(ValueError, match="outside 0 to 1"):
        progeny(10.0, **EXAMPLE_3_2)  # gM = (g1 - L1)/(1 - L0 - L1) = 1.008
    with pytest.raises(ValueError, match="Parent grade"):
        am_boundaries(100.0, 3394.0, 1.0, 200.0)


def test_liberated_feed() -> None:
    types = grade_class_types(7.5, 2.65, "galena")
    assert len(types) == 12
    assert types[0].density_t_m3 == pytest.approx(2.65) and types[-1].density_t_m3 == pytest.approx(7.5)
    assert types[-1].props == {"grade": 1.0, "galena_pct": pytest.approx(100.0)}
    grid = SizeGrid((1000.0, 500.0, 250.0))
    stream = liberated_feed(grid, [0.3, 0.5, 0.2], TABLE, 7.5, 2.65, "galena", 100.0, 60.0)
    assert stream.solids_tph == pytest.approx(100.0)
    assert stream.assay("grade") == pytest.approx(mean_from_classes(TABLE))
    by_class = stream.solids / stream.class_tph[:, None]
    assert np.allclose(by_class, TABLE)


def test_checks_pass() -> None:
    checks = [c for c in registered() if c.id in ("EX-3.1", "EX-3.2")]
    assert len(checks) == 2
    assert list(run_all(checks)["status"]) == [PASS, PASS]
