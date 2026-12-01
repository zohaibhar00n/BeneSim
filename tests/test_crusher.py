"""Tests for models/crusher.py: King Table 5.3, the jaw and gyratory crusher (King
Eq. 5.35-5.40) and the cone crusher model (Eq. 5.46-5.53) with the reference cases of
Prompt 6."""

import math

import numpy as np
import pytest

from models.crusher import (classification_function, crusher_cone, crusher_jaw, jaw_constants,
                            jaw_passing, product_types)
from models.sizes import SizeGrid, passing_at
from models.stream import ParticleType, Stream

# Cone reference case: meshes (mm), feed % passing, then CSS (mm), alpha1, alpha2, n, K,
# n1, n2, d_star (mm).
MESHES_MM = (64.0, 45.25, 32.0, 22.63, 16.0, 11.31, 8.0, 5.657, 4.0, 2.828)
FEED_PASSING = (100.0, 82.0, 58.0, 38.0, 24.0, 15.0, 10.0, 6.5, 4.2, 2.7)
CONE = {"css_mm": 12.0, "alpha1": 0.6, "alpha2": 2.0, "n": 2.0, "K": 0.3, "n1": 0.5, "n2": 2.5,
        "d_star": 0.0}
EXPECTED_C = (1.0, 1.0, 1.0, 0.9124, 0.6058, 0.2563, 0.0, 0.0, 0.0, 0.0)
EXPECTED_PRODUCT = (0.0, 0.0, 0.0, 0.0440, 0.1653, 0.2091, 0.1716, 0.1031, 0.0678, 0.2391)
JAW_SIZES_MM = (200.0, 150.0, 100.0, 75.0, 50.0, 25.0, 12.5)
JAW_PASSING = (99.86, 98.57, 90.10, 77.73, 55.82, 36.44, 22.23)


def cone_feed(types: list[ParticleType] | None = None, type_fractions: list[float] | None = None,
              water: float = 100.0) -> Stream:
    """The cone reference feed, 100 t/h of solids at `water` % solids."""
    grid = SizeGrid(tuple(1000.0 * m for m in MESHES_MM))
    sizes = Stream.from_passing(grid, FEED_PASSING, 100.0, water, 2.65)
    if types is None:
        return sizes
    return Stream.from_types(grid, types, sizes.fractions, type_fractions, 100.0, water)


def jaw_feed() -> Stream:
    """A feed on meshes 400 mm and the reference sizes, median 200 mm (above OSS 100 mm)."""
    meshes = (400.0, 300.0, *JAW_SIZES_MM)
    grid = SizeGrid(tuple(1000.0 * m for m in meshes))
    return Stream.from_passing(grid, [100.0 * m / 400.0 for m in meshes], 100.0, 100.0, 2.65)


def test_table_5_3() -> None:
    assert product_types() == {"soft": 0.90, "soft spongy": 0.85, "average": 0.90,
                               "average spongy": 0.85, "hard brittle": 0.90, "hard tough": 0.82,
                               "hard slabby": 0.75}


def test_jaw_constants_pt_090() -> None:
    ku, pb, kl = jaw_constants(0.90)
    assert ku == pytest.approx(0.5719, abs=5e-5)
    assert pb == pytest.approx(0.5585, abs=5e-5)
    assert kl == pytest.approx(0.6342, abs=5e-5)


def test_jaw_passing_reference_values() -> None:
    passing = 100.0 * jaw_passing(JAW_SIZES_MM, 100.0, 0.90)
    assert passing == pytest.approx(JAW_PASSING, abs=0.02)


@pytest.mark.parametrize("pt", [0.75, 0.82, 0.85, 0.90])
def test_jaw_passing_at_the_oss_is_pt(pt: float) -> None:
    assert float(jaw_passing(100.0, 100.0, pt)) == pytest.approx(pt, abs=0.002)


@pytest.mark.parametrize("pt", [0.75, 0.82, 0.85, 0.90])
def test_jaw_branches_meet_at_half_the_oss(pt: float) -> None:
    ku, _, kl = jaw_constants(pt)
    upper = 1.0 - math.exp(-((0.5 / ku) ** 1.5))
    lower = 1.0 - math.exp(-((0.5 / kl) ** 0.85))
    assert upper == pytest.approx(lower, abs=0.001)
    assert float(jaw_passing(50.0, 100.0, pt)) == pytest.approx(lower)  # r <= 0.5: lower branch


def test_jaw_simple_model() -> None:
    assert float(jaw_passing(100.0, 100.0, 0.9, "simple")) == pytest.approx(0.8285, abs=5e-5)
    assert float(jaw_passing(125.0, 100.0, 0.9, "simple")) == 1.0
    assert float(jaw_passing(300.0, 100.0, 0.9, "simple")) == 1.0


def test_crusher_jaw_product() -> None:
    feed = jaw_feed()
    product, r = crusher_jaw(feed, 100.0, 0.90)
    assert product.passing[2:] == pytest.approx(JAW_PASSING, abs=0.02)
    # anything above the top mesh is in the top class (approx: 99.99999999999999 on Linux, P25)
    assert product.passing[0] == pytest.approx(100.0, abs=1e-9)
    assert product.solids_tph == pytest.approx(feed.solids_tph, abs=1e-9)
    assert product.water_tph == feed.water_tph
    assert r["passing_setting"] == pytest.approx(90.10, abs=0.02)
    assert r["KU"] == pytest.approx(0.5719, abs=5e-5)
    assert r["feed_d50"] == pytest.approx(200.0) and r["warnings"] == []
    assert r["reduction_ratio"] == pytest.approx(r["F80"] / r["P80"])


def test_crusher_jaw_warns_when_the_feed_median_is_below_the_oss() -> None:
    _, r = crusher_jaw(cone_feed(), 100.0, 0.90)  # median about 37 mm
    assert "median size of the feed" in r["warnings"][0]


def test_crusher_jaw_keeps_each_particle_type() -> None:
    types = [ParticleType("quartz", 2.65), ParticleType("galena", 7.5)]
    feed = cone_feed(types, [0.8, 0.2], water=95.0)
    product, _ = crusher_jaw(feed, 20.0, 0.85)
    assert product.type_tph == pytest.approx(feed.type_tph, abs=1e-9)
    assert product.water_tph == feed.water_tph
    shares = product.solids / product.class_tph[:, None]
    assert np.allclose(shares[product.class_tph > 0], [0.8, 0.2])


def test_classification_function_reference_case() -> None:
    grid = SizeGrid(tuple(1000.0 * m for m in MESHES_MM))
    c = classification_function(grid.rep / 1000.0, 12.0, 0.6, 2.0, 2.0, 0.0)
    assert c == pytest.approx(EXPECTED_C, abs=5e-5)


def test_classification_function_ends() -> None:
    c = classification_function([7.2, 24.0, 30.0, 1.0], 12.0, 0.6, 2.0, 2.0, 0.0)  # d1 7.2, d2 24
    assert list(c) == [0.0, 1.0, 1.0, 0.0]
    shifted = classification_function([25.0, 26.0], 12.0, 0.6, 2.0, 2.0, 2.0)  # d2 = 26 mm
    assert 0 < shifted[0] < 1 and shifted[1] == 1.0


def test_cone_reference_case() -> None:
    feed = cone_feed()
    product, r = crusher_cone(feed, **CONE)
    assert r["c"] == pytest.approx(EXPECTED_C, abs=5e-5)
    assert product.fractions == pytest.approx(EXPECTED_PRODUCT, abs=0.0005)
    assert r["F80"] == pytest.approx(43.8, rel=0.01)
    assert r["P80"] == pytest.approx(11.5, rel=0.01)
    assert r["reduction_ratio"] == pytest.approx(3.81, rel=0.01)
    assert (r["d1"], r["d2"]) == (pytest.approx(7.2), pytest.approx(24.0))
    expected = passing_at(feed.grid.meshes, product.passing, 12000.0)
    assert r["passing_setting"] == pytest.approx(expected)
    assert r["warnings"] == [] and r["notes"] == []


def test_cone_holdup_and_product() -> None:
    feed = cone_feed()
    product, r = crusher_cone(feed, **CONE)
    assert np.all(r["m"] >= feed.fractions - 1e-12)  # broken material adds to the feed
    assert product.fractions == pytest.approx((1.0 - r["c"]) * r["m"], abs=1e-12)  # Eq. 5.47


def test_cone_far_above_the_top_size_returns_the_feed() -> None:
    feed = cone_feed()
    product, r = crusher_cone(feed, **{**CONE, "css_mm": 500.0})
    assert np.all(r["c"] == 0)
    assert np.array_equal(product.solids, feed.solids)
    assert product.water_tph == feed.water_tph


@pytest.mark.parametrize("css", [6.0, 12.0, 20.0, 40.0])
def test_cone_mass_balance(css: float) -> None:
    types = [ParticleType("quartz", 2.65), ParticleType("galena", 7.5)]
    feed = cone_feed(types, [0.7, 0.3], water=97.0)
    product, _ = crusher_cone(feed, **{**CONE, "css_mm": css, "n2": 4.5})
    assert np.allclose(product.type_tph, feed.type_tph, rtol=0.0, atol=1e-9)
    assert product.solids_tph == pytest.approx(feed.solids_tph, abs=1e-9)
    assert product.water_tph == feed.water_tph


def test_jaw_mass_balance() -> None:
    feed = jaw_feed()
    for oss in (25.0, 100.0, 300.0):
        product, _ = crusher_jaw(feed, oss, 0.82)
        assert abs(product.solids_tph - feed.solids_tph) < 1e-9


def test_rated_capacity() -> None:
    _, r = crusher_cone(cone_feed(), **CONE, capacity_tph=80.0)
    assert "exceeds the rated capacity" in r["warnings"][-1]
    _, r = crusher_jaw(jaw_feed(), 100.0, 0.9, capacity_tph=150.0)
    assert r["warnings"] == []
    with pytest.raises(ValueError, match="Rated capacity"):
        crusher_jaw(jaw_feed(), 100.0, 0.9, capacity_tph=0.0)


def test_typical_range_notes() -> None:
    _, r = crusher_cone(cone_feed(), **{**CONE, "alpha1": 0.3, "n": 4.0})
    assert len(r["notes"]) == 2 and "alpha1 = 0.3" in r["notes"][0]


@pytest.mark.parametrize("pt", [0.0, 1.0, -0.2, 1.5, math.nan])
def test_pt_outside_0_to_1_raises(pt: float) -> None:
    with pytest.raises(ValueError, match="Product type PT"):
        jaw_passing(50.0, 100.0, pt)
    with pytest.raises(ValueError, match="Product type PT"):
        crusher_jaw(jaw_feed(), 100.0, pt)


@pytest.mark.parametrize("setting", [0.0, -5.0])
def test_setting_not_above_0_raises(setting: float) -> None:
    with pytest.raises(ValueError, match="OSS"):
        crusher_jaw(jaw_feed(), setting, 0.9)
    with pytest.raises(ValueError, match="CSS"):
        crusher_cone(cone_feed(), **{**CONE, "css_mm": setting})


@pytest.mark.parametrize("alpha2", [0.6, 0.5])
def test_alpha2_not_above_alpha1_raises(alpha2: float) -> None:
    with pytest.raises(ValueError, match="alpha2"):
        crusher_cone(cone_feed(), **{**CONE, "alpha2": alpha2})


def test_other_bad_inputs_raise() -> None:
    with pytest.raises(ValueError, match="jaw crusher model"):
        jaw_passing(50.0, 100.0, 0.9, "linear")
    with pytest.raises(ValueError, match="d_star"):
        crusher_cone(cone_feed(), **{**CONE, "d_star": -1.0})
    with pytest.raises(ValueError, match="no solids"):
        crusher_jaw(Stream(SizeGrid((1000.0, 500.0)), [ParticleType("ore", 2.65)], [[0.0], [0.0]], 5.0),
                    1.0, 0.9)
    with pytest.raises(ValueError, match="finest size class"):
        crusher_cone(cone_feed(), **{**CONE, "css_mm": 0.5})


def test_passing_at_is_the_inverse_of_size_at() -> None:
    product, r = crusher_cone(cone_feed(), **CONE)
    assert passing_at(product.grid.meshes, product.passing, 1000.0 * r["P80"]) == pytest.approx(80.0)
    with pytest.raises(ValueError, match="extrapolating"):
        passing_at(product.grid.meshes, product.passing, 1000.0)
