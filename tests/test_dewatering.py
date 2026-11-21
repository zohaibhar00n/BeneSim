"""Tests of models/dewatering.py: thickeners (King Sec. 6.1-6.2) and filters (Sec. 6.3)."""

import math

import numpy as np
import pytest

from models import dewatering as dw
from models.checks import registered, run_all

GOLD = dw.DATA_SETS["gold_ore"].model
COAL_1 = dw.DATA_SETS["coal_refuse_1"].model


def test_richardson_zaki_velocity() -> None:
    assert GOLD.velocity(0.0) == pytest.approx(0.778e-3)
    assert GOLD.velocity(100.0) == pytest.approx(0.778e-3 * (1 - 0.0973) ** 4.65)
    assert GOLD.velocity(1100.0) == 0.0
    assert dw.RichardsonZaki(1e-3, 1e-3).n == 4.65


def test_wilhelm_naide_velocity() -> None:
    expected = 10e-3 / (1 + 40.6 * 0.5 ** 0.341 + 960 * 0.5 ** 2.73)
    assert COAL_1.velocity(500.0) == pytest.approx(expected)


def test_batch_flux() -> None:
    assert dw.batch_flux(GOLD, 200.0) == pytest.approx(200.0 * GOLD.velocity(200.0))


def test_gold_ore_flux_maximum() -> None:
    c, psi = dw.flux_maximum(GOLD)
    assert c == pytest.approx(181.9, rel=1e-3)
    assert psi == pytest.approx(0.05721, rel=1e-3)


def test_gold_ore_inflexion_and_fmax() -> None:
    ci, fmax = dw.richardson_zaki_limits(0.778e-3, 0.973e-3, 4.65)
    ci_num, fmax_num = dw.max_feed_flux(GOLD)
    assert ci == pytest.approx(363.8, rel=1e-3) and fmax == pytest.approx(0.09455, rel=1e-3)
    assert fmax * dw.T_M2_DAY == pytest.approx(8.169, rel=1e-3)
    assert ci_num == pytest.approx(ci, rel=1e-3) and fmax_num == pytest.approx(fmax, rel=1e-3)


@pytest.mark.parametrize("flux, cm, q, cd", [(0.05, 606.2, 7.014e-5, 712.8), (0.08, 487.5, 1.250e-4, 640.0)])
def test_rating(flux: float, cm: float, q: float, cd: float) -> None:
    point = dw.rate_thickener(GOLD, flux)
    assert point.cm == pytest.approx(cm, rel=2e-3)
    assert point.q == pytest.approx(q, rel=2e-3)
    assert point.cd == pytest.approx(cd, rel=2e-3)
    assert point.cd * point.q == pytest.approx(flux, rel=1e-9)  # all the solids leave in the underflow


def test_overloaded_thickener_raises() -> None:
    with pytest.raises(ValueError, match="overloaded, increase the area"):
        dw.rate_thickener(GOLD, 0.1)


def test_design() -> None:
    point = dw.design_thickener(GOLD, 700.0)
    area = dw.thickener_area(100.0, point.feed_flux)
    assert point.cm == pytest.approx(586.9, rel=1e-3)
    assert point.feed_flux == pytest.approx(0.05519, rel=1e-3)
    assert area == pytest.approx(503.3, rel=1e-3)
    assert dw.thickener_diameter(area) == pytest.approx(25.31, rel=1e-3)
    assert point.cd == pytest.approx(700.0, rel=1e-9)


def test_design_and_rating_agree() -> None:
    point = dw.design_thickener(GOLD, 700.0)
    assert dw.rate_thickener(GOLD, point.feed_flux).cd == pytest.approx(700.0, rel=1e-6)


def test_design_target_out_of_range_raises() -> None:
    low = dw.lowest_underflow(GOLD)
    assert low == pytest.approx(598.8, rel=1e-3)
    for cd in (500.0, 1100.0):
        with pytest.raises(ValueError, match="target underflow must lie between"):
            dw.design_thickener(GOLD, cd)


def test_rating_100_tph_on_600_m2() -> None:
    point = dw.rate_thickener(GOLD, dw.feed_flux_of(100.0, 600.0))
    assert point.cd == pytest.approx(722.2, rel=1e-3)
    assert dw.underflow_solids(point.cd, 2650.0) == pytest.approx(0.4982, rel=1e-3)
    assert dw.thickener_area(100.0, point.fmax) == pytest.approx(293.8, rel=1e-3)


def test_coal_refuse_1() -> None:
    ci, fmax = dw.max_feed_flux(COAL_1)
    assert ci == pytest.approx(321.8, rel=1e-3)
    assert fmax == pytest.approx(0.07940, rel=1e-3)


def test_coal_refuse_2_has_an_operating_point() -> None:
    model = dw.DATA_SETS["coal_refuse_2"].model
    ci, fmax = dw.max_feed_flux(model)
    point = dw.rate_thickener(model, 0.5 * fmax)
    assert point.cm > ci and point.cd > point.cm


def test_bad_settling_constants_raise() -> None:
    with pytest.raises(ValueError, match="vTF"):
        dw.RichardsonZaki(0.0, 1e-3)
    with pytest.raises(ValueError, match="one to three terms"):
        dw.WilhelmNaide(1e-3, 100.0, ())
    with pytest.raises(ValueError, match="solid density"):
        dw.underflow_solids(3000.0, 2650.0)


def example_fit() -> dw.FilterFit:
    """The fit of King Example 6.2."""
    data = dw.load_example_6_2()
    return dw.fit_filter_test(data["time_s"], data["volume_m3"], **dw.EXAMPLE_6_2)


def test_example_6_2_data() -> None:
    data = dw.load_example_6_2()
    assert len(data) == 12 and data["volume_m3"].iloc[10] == pytest.approx(0.22)
    assert dw.EXAMPLE_6_2["area_m2"] == pytest.approx(0.40 * 0.40)


def test_example_6_2_fit() -> None:
    fit = example_fit()
    assert fit.slope == pytest.approx(26109, rel=1e-4)
    assert fit.intercept == pytest.approx(17030, rel=1e-4)
    assert fit.k1 == pytest.approx(1336.8, rel=1e-4)
    assert fit.k2 == pytest.approx(2724.8, rel=1e-4)
    assert fit.alpha == pytest.approx(1.671e10, rel=1e-3)
    assert fit.rm == pytest.approx(4.087e11, rel=1e-3)
    assert fit.slope == pytest.approx(2.54e4, rel=0.03)  # the book's graph reading
    assert fit.intercept == pytest.approx(17160, rel=0.03)


def test_bad_filter_test_raises() -> None:
    with pytest.raises(ValueError, match="at least 3"):
        dw.fit_filter_test([1.0, 2.0], [0.1, 0.2], **dw.EXAMPLE_6_2)
    with pytest.raises(ValueError, match="viscosity"):
        dw.fit_filter_test([1.0, 2.0, 3.0], [0.1, 0.2, 0.3], 0.16, 12.0, 0.0, 1e5)


def drum(rpm: float) -> dw.DrumResult:
    """The reference drum (2 m by 3 m, 120 degrees, 60 kPa) with the Example 6.2 cake."""
    fit = example_fit()
    return dw.drum_filter(2.0, 3.0, math.radians(120.0), rpm / 60.0, 6e4, fit.alpha, fit.rm,
                          dw.EXAMPLE_6_2["mu_pa_s"], dw.EXAMPLE_6_2["cs_kg_m3"])


def test_drum_reference() -> None:
    result = drum(1.0)
    assert result.submergence_s == pytest.approx(20.0)
    assert result.qf_m3_m2 == pytest.approx(2.934e-3, rel=1e-3)
    assert result.filtrate_m3_h == pytest.approx(3.318, rel=1e-3)
    assert result.cake_kg_h == pytest.approx(39.8, rel=1e-3)
    assert result.area_m2 == pytest.approx(np.pi * 6.0)


def test_drum_speeds() -> None:
    assert drum(0.5).filtrate_m3_h == pytest.approx(3.316, rel=1e-3)
    assert drum(2.0).filtrate_m3_h == pytest.approx(3.319, rel=1e-3)


def test_drum_bad_angle_raises() -> None:
    with pytest.raises(ValueError, match="submerged angle"):
        dw.drum_filter(2.0, 3.0, 0.0, 1 / 60, 6e4, 1e10, 1e11, 1e-3, 12.0)


@pytest.mark.parametrize("check_id, status", [("RG-10.1", "Reference"), ("EX-6.2a", "Pass"),
                                              ("EX-6.2b", "Differs, explained")])
def test_checks(check_id: str, status: str) -> None:
    check = next(c for c in registered() if c.id == check_id)
    assert run_all([check])["status"].iloc[0] == status


def test_check_values() -> None:
    checks = {c.id: c for c in registered()}
    assert checks["RG-10.1"].expected == 0.09455 and checks["RG-10.1"].book_value is None
    assert checks["EX-6.2a"].book_value == 2.54e4 and checks["EX-6.2a"].tolerance == 0.03
    assert checks["EX-6.2b"].book_value == 1.02e11 and checks["EX-6.2b"].expected == 1.671e10
