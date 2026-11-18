"""Tests for models/cyclone.py: partition curves, King Example 4.5 and the Plitt model with
King Example 10.2."""

import numpy as np
import pytest
from scipy.optimize import brentq

from models.cyclone import (CURVES, FIG_10_8, LN2, LOGISTIC_SI, RR_SI, actual_partition,
                            cyclone_plitt, cyclone_simple, d50c_for_density, efficiency_logistic,
                            head_from_pressure, lam_from_si, si_from_lam)
from models.sizes import SizeGrid, read_size_csv
from models.stream import ParticleType, Stream

ORE = 3.5  # t/m3; the book does not give the ore density of Example 10.2
# Example 10.2: Dc, Di, Do, Du, h (m), head (m), cyclones, kS, kD, kL (King Fig. 10.9)
EXAMPLE_10_2 = (0.38, 0.100, 0.152, 0.076, 1.281, 3.81, 3, 2.0, 1.0, 0.362)


def example_feed(types: list[ParticleType] | None = None,
                 type_fractions: list[float] | None = None) -> Stream:
    """King Example 10.2 feed: 417.96 t/h at 66.9 % solids, Fig. 10.8 on 6717 um + 14 meshes."""
    meshes, passing = read_size_csv(FIG_10_8)
    grid = SizeGrid((6717.0, *meshes))
    sizes = Stream.from_passing(grid, np.r_[100.0, passing], 417.96, 66.9, ORE)
    if types is None:
        return sizes
    return Stream.from_types(grid, types, sizes.fractions, type_fractions, 417.96, 66.9)


def example_10_2(feed: Stream | None = None):
    """King Example 10.2 with the Plitt model."""
    return cyclone_plitt(feed or example_feed(), *EXAMPLE_10_2)


def test_fig_10_8_feed_file() -> None:
    meshes, passing = read_size_csv(FIG_10_8)
    assert len(meshes) == 14 and meshes[0] == 4750 and meshes[-1] == 53
    assert passing[0] == 99.98 and passing[-1] == 17.10


@pytest.mark.parametrize("model", list(CURVES))
@pytest.mark.parametrize("si", [0.2, 0.45, 0.72, 0.9, 0.99])
def test_corrected_curves_half_at_one_and_si_from_the_curve(model: str, si: float) -> None:
    curve = CURVES[model]
    lam = lam_from_si(si, model)
    assert curve.efficiency(1.0, lam) == pytest.approx(0.5, abs=1e-12)
    x25 = brentq(lambda x: curve.efficiency(x, lam) - 0.25, 1e-9, 1.0, xtol=1e-15, rtol=1e-15)
    x75 = brentq(lambda x: curve.efficiency(x, lam) - 0.75, 1.0, 1e4, xtol=1e-15, rtol=1e-15)
    assert x25 / x75 == pytest.approx(si, abs=1e-6)
    assert si_from_lam(lam, model) == pytest.approx(si, abs=1e-12)


@pytest.mark.parametrize("model", list(CURVES))
def test_corrected_curves_rise_from_0_to_1(model: str) -> None:
    x = np.geomspace(1e-3, 1e3, 200)
    e = CURVES[model].efficiency(x, lam_from_si(0.6, model))
    assert np.all(np.diff(e) >= 0) and e[0] < 0.01 and e[-1] > 0.99


def test_full_constants_agree_with_the_books() -> None:
    assert LN2 == pytest.approx(0.693, abs=5e-4)
    assert RR_SI == pytest.approx(1.572, abs=1e-3)  # 1.5725, cut to 1.572 in the book
    assert LOGISTIC_SI == pytest.approx(2.1972, abs=5e-5)


def test_example_4_5_magnetite() -> None:
    d50c = d50c_for_density(16.5, 2670.0, 5010.0, 0.5)
    lam = lam_from_si(0.72, "logistic")
    assert d50c == pytest.approx(10.65, rel=0.001)
    assert lam == pytest.approx(6.689, rel=0.001)
    to_underflow = actual_partition(efficiency_logistic(10.0 / d50c, lam), 0.185)
    assert 1.0 - to_underflow == pytest.approx(0.492, abs=0.0005)


def test_example_4_5_in_simple_mode() -> None:
    grid = SizeGrid((10.0 * np.sqrt(2.0), 10.0 / np.sqrt(2.0)))  # class 1 represents 10 um
    feed = Stream.from_passing(grid, [100.0, 50.0], 10.0, 50.0, 5.01)
    d50c = d50c_for_density(16.5, 2670.0, 5010.0, 0.5)
    _, overflow, r = cyclone_simple(feed, d50c, 0.72, 0.185, "logistic")
    assert grid.rep[0] == pytest.approx(10.0)
    assert overflow.class_tph[0] / feed.class_tph[0] == pytest.approx(0.492, abs=0.0005)
    assert r["water_to_underflow"] == 0.185
    assert overflow.water_tph == pytest.approx(0.815 * feed.water_tph)


def test_example_10_2_reference_values() -> None:
    underflow, overflow, r = example_10_2()
    reference = {"phi": 0.366, "S": 0.631, "Rv": 0.387, "d50c": 243.7, "lam": 0.763, "Rf": 0.253}
    for name, value in reference.items():
        assert r[name] == pytest.approx(value, rel=0.01), name
    assert underflow.solids_tph == pytest.approx(258.5, rel=0.01)
    assert underflow.percent_solids == pytest.approx(83.2, rel=0.01)
    assert overflow.solids_tph == pytest.approx(159.5, rel=0.01)
    assert overflow.percent_solids == pytest.approx(50.8, rel=0.01)


def test_example_10_2_against_the_book() -> None:
    underflow, overflow, _ = example_10_2()
    assert underflow.solids_tph == pytest.approx(254.8, rel=0.03)
    assert underflow.percent_solids == pytest.approx(82.9, rel=0.03)
    assert overflow.solids_tph == pytest.approx(163.2, rel=0.03)
    assert overflow.percent_solids == pytest.approx(51.4, rel=0.03)


def test_underflow_carries_rv_of_the_slurry_volume() -> None:
    feed = example_feed()
    underflow, _, r = example_10_2(feed)
    assert underflow.volume_flow_m3_h / feed.volume_flow_m3_h == pytest.approx(r["Rv"], rel=1e-12)
    assert r["Q"] == pytest.approx(feed.volume_flow_m3_h / 3600.0 / 3)


def check_balance(feed: Stream, underflow: Stream, overflow: Stream) -> None:
    """Solids of every class and type, and water, balance to 1e-9 t/h."""
    np.testing.assert_allclose(underflow.solids + overflow.solids, feed.solids, rtol=0, atol=1e-9)
    assert underflow.water_tph + overflow.water_tph == pytest.approx(feed.water_tph, abs=1e-9)


def two_types(density_2: float) -> Stream:
    """The Example 10.2 feed as 40 % of type A (3.5 t/m3) and 60 % of type B."""
    return example_feed([ParticleType("A", ORE), ParticleType("B", density_2)], [0.4, 0.6])


@pytest.mark.parametrize("model", list(CURVES))
def test_mass_balance_simple(model: str) -> None:
    feed = two_types(5.0)
    check_balance(feed, *cyclone_simple(feed, 150.0, 0.6, 0.2, model)[:2])


def test_mass_balance_plitt() -> None:
    for feed in (example_feed(), two_types(5.0)):
        check_balance(feed, *example_10_2(feed)[:2])


def test_two_types_of_equal_density_reproduce_one_type() -> None:
    one_under, one_over, one = example_10_2()
    two_under, two_over, two = example_10_2(two_types(ORE))
    np.testing.assert_allclose(two_under.class_tph, one_under.class_tph, rtol=1e-12)
    assert two_over.water_tph == pytest.approx(one_over.water_tph, rel=1e-12)
    for name in ("phi", "S", "Rv", "d50c", "lam", "Rf"):
        assert two[name] == pytest.approx(one[name], rel=1e-12), name
    simple_one, _, _ = cyclone_simple(example_feed(), 150.0, 0.6, 0.2)
    simple_two, _, _ = cyclone_simple(two_types(ORE), 150.0, 0.6, 0.2)
    np.testing.assert_allclose(simple_two.class_tph, simple_one.class_tph, rtol=1e-12)


def test_denser_type_gets_a_smaller_cut_size() -> None:
    _, _, r = example_10_2(two_types(5.0))
    ratio = r["d50c_types"][1] / r["d50c_types"][0]
    assert ratio == pytest.approx(((3500 - 1000) / (5000 - 1000)) ** 0.5, rel=1e-12)
    assert ratio == pytest.approx(0.791, abs=0.0005)
    assert np.all(r["e"][:, 1] >= r["e"][:, 0])  # the denser type goes more to the underflow


def test_several_types_keep_the_volume_split() -> None:
    feed = two_types(5.0)
    underflow, _, r = example_10_2(feed)
    assert underflow.volume_flow_m3_h / feed.volume_flow_m3_h == pytest.approx(r["Rv"], rel=1e-12)


def test_calibration_factors_scale_s_d50c_and_lam() -> None:
    _, _, base = cyclone_plitt(example_feed(), *EXAMPLE_10_2[:7])
    _, _, tuned = example_10_2()
    assert tuned["S"] / base["S"] == pytest.approx(2.0)
    assert tuned["lam"] / base["lam"] == pytest.approx(0.362 * np.exp(-1.58 * (tuned["Rv"] - base["Rv"])))


def test_head_from_pressure() -> None:
    assert head_from_pressure(9.81 * 1.5 * 4.0, 1.5) == pytest.approx(4.0)


@pytest.mark.parametrize("dims, match", [
    ((0.38, 0.100, 0.152, 0.152, 1.281), "spigot diameter Du"),
    ((0.38, 0.100, 0.152, 0.200, 1.281), "spigot diameter Du"),
    ((0.38, 0.400, 0.152, 0.076, 1.281), "inlet diameter Di"),
    ((0.15, 0.100, 0.152, 0.076, 1.281), "vortex-finder diameter Do"),
    ((0.38, 0.100, 0.152, 0.0, 1.281), "Spigot diameter Du"),
    ((0.38, 0.100, 0.152, 0.076, -1.0), "Height h"),
])
def test_bad_dimensions_raise(dims: tuple, match: str) -> None:
    with pytest.raises(ValueError, match=match):
        cyclone_plitt(example_feed(), *dims, 3.81, 3)


def test_bad_inputs_raise() -> None:
    feed = example_feed()
    with pytest.raises(ValueError, match="Sharpness index"):
        cyclone_simple(feed, 100.0, 1.0, 0.2)
    with pytest.raises(ValueError, match="1/9"):
        cyclone_simple(feed, 100.0, 0.1, 0.2, "expsum")
    with pytest.raises(ValueError, match="Bypass"):
        cyclone_simple(feed, 100.0, 0.5, 1.2)
    with pytest.raises(ValueError, match="Unknown partition curve"):
        cyclone_simple(feed, 100.0, 0.5, 0.2, "normal")
    with pytest.raises(ValueError, match="Number of cyclones"):
        cyclone_plitt(feed, *EXAMPLE_10_2[:6], 0)
    with pytest.raises(ValueError, match="Exponent m"):
        d50c_for_density(16.5, 2670.0, 5010.0, 2.0)
    with pytest.raises(ValueError, match="above the fluid density"):
        d50c_for_density(16.5, 2670.0, 900.0, 0.5)


def test_too_small_spigot_for_the_solids_raises() -> None:
    with pytest.raises(ValueError, match="water split Rf"):
        cyclone_plitt(example_feed(), 0.38, 0.100, 0.152, 0.02, 1.281, 3.81, 3)
