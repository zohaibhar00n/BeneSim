"""Spirals and shaking tables (models/gravity.py): King (2012) Sec. 7.2, Table 7.1, Eq. 7.6,
7.8 and 7.53-7.54 applied to every size class and particle type of a Stream."""

import math

import numpy as np
import pytest

from models.dense_medium import cut_point_constants, load_table_10_6, partition, separate
from models.gravity import NO_SIZE_EFFECT, SIZE_EFFECTS, cut_densities, gravity_concentrator, light_fraction
from models.sizes import SizeGrid
from models.stream import ParticleType, Stream
from models.unit_library import LIBRARY, checked_params, dense_medium_separator

GRID = SizeGrid((1000.0, 500.0, 250.0))
COAL = load_table_10_6()
COAL_MESHES_MM = (76.2, 38.1, 19.05, 9.525, 0.600, 0.150, 0.075)  # Table 10.6a limits (Prompt 9)


def sand() -> Stream:
    """60 t/h at 25 % solids of a light (2.65 t/m3) and a heavy (5.0 t/m3) type."""
    types = [ParticleType("light", 2.65), ParticleType("heavy", 5.0, {"Fe_pct": 70.0})]
    return Stream.from_types(GRID, types, [0.3, 0.4, 0.3], [0.9, 0.1], 60.0, 25.0)


def coal_by_size() -> Stream:
    """King Table 10.6 as 100 t/h of dry coal: one type per density fraction, each size class
    with its own washability (the feed of separate())."""
    weights = COAL.sizes["weight_pct"].to_numpy(float)
    types = [ParticleType(f"{r.sg_rep:g}", float(r.sg_rep), {"ash_pct": float(r.ash_pct)})
             for r in COAL.densities.itertuples()]
    solids = (COAL.washability * weights / 100.0).T
    return Stream(SizeGrid(tuple(1000.0 * m for m in COAL_MESHES_MM)), types, solids, 0.0)


def test_size_effects_are_none_and_table_7_5() -> None:
    assert SIZE_EFFECTS == (NO_SIZE_EFFECT, *cut_point_constants())
    assert "shaking table" in SIZE_EFFECTS


def test_without_size_effect_it_is_the_dense_medium_partition() -> None:
    conc, tail, results = gravity_concentrator(sand(), 3.0, 3, 0.05, NO_SIZE_EFFECT, 50.0)
    floats, sinks, _ = dense_medium_separator(sand(), 3.0, 3, 0.05)
    np.testing.assert_allclose(tail.solids, floats.solids)
    np.testing.assert_allclose(conc.solids, sinks.solids)
    expected = 1.0 - partition(np.array([2.65, 5.0]) / 3.0, 3, 0.05)
    assert results["recovery_by_type_pct"]["heavy"] == pytest.approx(100.0 * expected[1])
    assert math.isnan(results["d_mean_mm"]) and np.all(results["rho50_by_size"] == 3.0)


def test_shaking_table_matches_the_coal_separation_of_the_dense_medium_page() -> None:
    weights = COAL.sizes["weight_pct"].to_numpy(float)
    sg, ash = COAL.densities["sg_rep"].to_numpy(float), COAL.densities["ash_pct"].to_numpy(float)
    book = separate(COAL.washability, weights, COAL.rep_sizes_mm, sg, ash, rho50=1.5, Ic=0.02, form=3,
                    size_unit="shaking table")
    feed = coal_by_size()
    conc, tail, results = gravity_concentrator(feed, 1.5, 3, 0.02, "shaking table", 99.0)
    assert 100.0 * tail.solids_tph / feed.solids_tph == pytest.approx(book["floats_yield"], abs=0.01)
    assert tail.assay("ash_pct") == pytest.approx(book["floats_ash"], abs=0.01)
    assert results["mass_pull_pct"] == pytest.approx(book["sinks_yield"], abs=0.01)
    assert results["rho50_by_size"] == pytest.approx(book["rho50_by_size"], rel=1e-3)
    assert results["d_mean_mm"] == pytest.approx(book["d_mean"], rel=1e-3)


def test_cut_density_rises_for_fine_particles() -> None:
    cuts, d_mean = cut_densities(sand(), 3.0, "shaking table")
    a, b, c = cut_point_constants()["shaking table"]
    reps_mm = GRID.rep / 1000.0
    assert d_mean == pytest.approx(float(np.dot([0.3, 0.4, 0.3], reps_mm)))
    np.testing.assert_allclose(cuts, 3.0 * (a + b * np.exp(-c * reps_mm / d_mean)))
    assert np.all(np.diff(cuts) > 0)  # classes run coarse to fine


def test_light_fraction_has_a_value_per_class_and_type() -> None:
    light, cuts, _ = light_fraction(sand(), 3.0, 3, 0.05, alpha=0.1, beta=0.2, size_effect="shaking table")
    assert light.shape == (3, 2) and cuts.shape == (3,)
    assert np.all((light >= 0.2) & (light <= 0.9))  # Eq. 7.6: beta to 1 - alpha


def test_mass_balance_and_concentrate_water() -> None:
    feed = sand()
    conc, tail, results = gravity_concentrator(feed, 3.0, 3, 0.05, "shaking table", 40.0)
    np.testing.assert_allclose(conc.solids + tail.solids, feed.solids, rtol=1e-12, atol=1e-12)
    assert conc.water_tph + tail.water_tph == pytest.approx(feed.water_tph)
    assert conc.percent_solids == pytest.approx(40.0) and not results["warnings"]
    assert conc.assay("Fe_pct") > feed.assay("Fe_pct")


def test_too_little_water_sends_it_all_to_the_concentrate() -> None:
    conc, tail, results = gravity_concentrator(sand(), 1.0, 3, 0.05, NO_SIZE_EFFECT, 10.0)  # needs 540 t/h
    assert conc.water_tph == pytest.approx(sand().water_tph) and tail.water_tph == 0.0
    assert "too little water" in results["warnings"][0]


def test_library_entries() -> None:
    for key, size_effect in (("spiral", NO_SIZE_EFFECT), ("shaking_table", "shaking table")):
        t = LIBRARY[key]
        assert t.ports == ("concentrate", "tailing") and t.function is gravity_concentrator
        assert checked_params(key)["size_effect"] == size_effect
        products = t.function(sand(), **checked_params(key, {"rho50": 3.0}))
        assert products[0].type_tph[1] > products[1].type_tph[1]
    with pytest.raises(ValueError, match="Cut point by size .* must be one of none"):
        checked_params("spiral", {"size_effect": "spiral"})


@pytest.mark.parametrize("call, message", [
    (lambda: gravity_concentrator(sand(), 0.0, 3, 0.05, NO_SIZE_EFFECT, 40.0), "Cut density rho50"),
    (lambda: gravity_concentrator(sand(), 3.0, 3, 0.05, "spiral", 40.0), "Cut point by size must be one of"),
    (lambda: gravity_concentrator(sand(), 3.0, 3, 0.05, NO_SIZE_EFFECT, 100.0), "Concentrate solids"),
    (lambda: gravity_concentrator(sand(), 3.0, 3, 0.05, NO_SIZE_EFFECT, 40.0, alpha=0.7, beta=0.5),
     "short circuits"),
])
def test_bad_input(call, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        call()
