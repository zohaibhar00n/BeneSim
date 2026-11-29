"""Jig stratification (models/jig.py): the two-component bed of King Fig. 7.7, the
many-component iteration, the continuous jig and the jig unit."""

import numpy as np
import pytest

from models.checks import REFERENCE, registered, run_all
from models.jig import (FIG_7_7, H, binary_constant, binary_profile, cumulative_integral, jig, mass_fractions,
                        perfect_bed, simpson_integral, split, stratify, velocity_profile, volume_fractions)
from models.sizes import SizeGrid
from models.stream import ParticleType, Stream
from models.unit_library import LIBRARY, checked_params

BINARY = {"alpha": 0.02, "rho_heavy": 3300.0, "rho_light": 2670.0, "cf_heavy": 0.8}
FOUR = {"densities_kg_m3": [1400.0, 1600.0, 2000.0, 2600.0], "cf": [0.4, 0.2, 0.2, 0.2], "alpha": 0.03}
UNIT = {"alpha": 0.02, "cut_height": 0.8, "delta": 0.0, "continuous": False, "kappa": 0.5}


# ---- two components (King Fig. 7.7) ----------------------------------------------------------


def test_binary_fig_7_7() -> None:
    assert binary_constant(**BINARY) == pytest.approx(25948, abs=0.5)
    c1 = binary_profile([0.0, 0.5, 1.0], **BINARY)
    np.testing.assert_allclose(c1, [0.99996, 0.9794, 0.0805], atol=5e-5)
    assert binary_profile(1.0, **BINARY) == pytest.approx(0.0805, abs=5e-5)


def test_iteration_gives_the_binary_profile() -> None:
    bed = stratify([3300.0, 2670.0], [0.8, 0.2], 0.02)
    assert bed.converged
    np.testing.assert_allclose(bed.c[0], binary_profile(H, **BINARY), atol=1e-6)


def test_binary_cut_at_0_8() -> None:
    cut = split(stratify([3300.0, 2670.0], [0.8, 0.2], 0.02), 0.8)
    assert cut.yield_light == pytest.approx(0.1785, abs=5e-5)
    np.testing.assert_allclose(cut.recoveries, [0.0647, 0.7412], atol=5e-5)
    assert cut.yield_heavy == pytest.approx(1.0 - cut.yield_light)


def test_sharp_binary_bed_does_not_overflow() -> None:
    c1 = binary_profile(H, 0.5, 3300.0, 2670.0, 0.8)
    assert np.all(np.isfinite(c1)) and c1[0] == pytest.approx(1.0) and c1[-1] == pytest.approx(0.0, abs=1e-12)


# ---- many components ---------------------------------------------------------------------------


def test_four_components() -> None:
    bed = stratify(**FOUR)
    np.testing.assert_allclose(bed.c[:, -1], [0.9393, 0.0606, 0.0001, 0.0], atol=5e-5)
    cut = split(bed, 0.5)
    assert cut.yield_light == pytest.approx(0.4069, abs=5e-5)
    np.testing.assert_allclose(cut.recoveries, [0.9119, 0.6097, 0.0664, 0.0001], atol=5e-5)


def test_four_components_continuous_jig() -> None:
    bed = stratify(**FOUR, kappa=0.5)
    cut = split(bed, 0.5)
    assert cut.yield_light == pytest.approx(0.7219, abs=5e-5)
    np.testing.assert_allclose(cut.recoveries, [0.9992, 0.9926, 0.8546, 0.1545], atol=5e-5)
    v = velocity_profile(H, 0.5)
    np.testing.assert_allclose(simpson_integral(bed.c * v) / simpson_integral(v), FOUR["cf"], atol=1e-9)


def test_bed_sums_to_one_and_keeps_the_feed() -> None:
    bed = stratify(**FOUR)
    np.testing.assert_allclose(bed.c.sum(axis=0), 1.0, atol=1e-12)
    np.testing.assert_allclose(simpson_integral(bed.c), FOUR["cf"], atol=1e-9)
    np.testing.assert_allclose(bed.rho_bar, np.asarray(FOUR["densities_kg_m3"]) @ bed.c, atol=1e-8)


def test_perfect_bed_puts_the_heaviest_at_the_bottom() -> None:
    rho_bar = perfect_bed(np.array([1400.0, 2600.0]), np.array([0.25, 0.75]))
    assert rho_bar[0] == 2600.0 and rho_bar[1000] == 2600.0 and rho_bar[-1] == 1400.0


def test_very_sharp_bed_converges() -> None:
    bed = stratify(**{**FOUR, "alpha": 0.5})
    assert bed.converged and np.all(np.isfinite(bed.c))


def test_component_absent_from_the_feed() -> None:
    cut = split(stratify([3000.0, 2000.0, 1500.0], [0.5, 0.5, 0.0], 0.02), 0.5)
    assert np.isnan(cut.recoveries[2]) and np.all(np.isfinite(cut.recoveries[:2]))


# ---- velocity profile, integrals and the split --------------------------------------------------


def test_velocity_profile() -> None:
    np.testing.assert_allclose(velocity_profile(H), 1.0)
    np.testing.assert_allclose(velocity_profile(H, 1.0), H)
    np.testing.assert_allclose(velocity_profile([0.5], 0.5), [0.375])
    with pytest.raises(ValueError, match="kappa"):
        velocity_profile(H, 1.5)


def test_simpson_integrals() -> None:
    assert simpson_integral(H**3) == pytest.approx(0.25, abs=1e-14)
    np.testing.assert_allclose(cumulative_integral(H**2), H**3 / 3, atol=1e-14)


def test_cut_at_the_ends_and_the_mixed_zone() -> None:
    bed = stratify([3300.0, 2670.0], [0.8, 0.2], 0.02)
    assert split(bed, 0.0).yield_light == pytest.approx(1.0) and split(bed, 1.0).yield_light == pytest.approx(0.0)
    sharp, mixed = split(bed, 0.5), split(bed, 0.5, 0.1)
    assert mixed.yield_light != pytest.approx(sharp.yield_light)
    assert 0 < split(bed, 0.95, 0.1).yield_light < split(bed, 0.9).yield_light  # zone cut off at the top
    with pytest.raises(ValueError, match="delta"):
        split(bed, 0.5, 0.6)
    with pytest.raises(ValueError, match="cut height"):
        split(bed, 1.2)


def test_mass_and_volume_fractions() -> None:
    masses = mass_fractions(FOUR["cf"], FOUR["densities_kg_m3"])
    assert masses.sum() == pytest.approx(1.0)
    np.testing.assert_allclose(volume_fractions(masses, FOUR["densities_kg_m3"]), FOUR["cf"])


@pytest.mark.parametrize(("args", "match"), [
    ({"densities_kg_m3": [3300.0], "cf": [0.5, 0.5], "alpha": 0.02}, "one density"),
    ({"densities_kg_m3": [3300.0, -1.0], "cf": [0.5, 0.5], "alpha": 0.02}, "above 0"),
    ({"densities_kg_m3": [3300.0, 2670.0], "cf": [0.5, 0.4], "alpha": 0.02}, "add up to 1"),
    ({"densities_kg_m3": [3300.0, 2670.0], "cf": [0.8, 0.2], "alpha": 0.0}, "alpha"),
])
def test_bad_input_is_refused(args: dict, match: str) -> None:
    with pytest.raises(ValueError, match=match):
        stratify(**args)


def test_binary_needs_the_heavy_component_first() -> None:
    with pytest.raises(ValueError, match="heavy density"):
        binary_constant(0.02, 2670.0, 3300.0, 0.8)


# ---- the jig unit ------------------------------------------------------------------------------


def four_feed() -> Stream:
    """100 t/h at 40 % solids of the four components (1.4 to 2.6 t/m3, volume fractions 0.4,
    0.2, 0.2 and 0.2) in three size classes."""
    rho = FOUR["densities_kg_m3"]
    types = [ParticleType(f"{r:g} kg/m3", r / 1000.0) for r in rho]
    return Stream.from_types(SizeGrid((1000.0, 300.0, 100.0)), types, [0.4, 0.3, 0.3],
                             mass_fractions(FOUR["cf"], rho), 100.0, 40.0)


def test_jig_unit_closes_its_mass_balance() -> None:
    feed = four_feed()
    light, heavy, results = jig(feed, 0.03, 0.5)
    np.testing.assert_allclose(light.solids + heavy.solids, feed.solids, rtol=1e-9, atol=1e-9)
    assert light.water_tph + heavy.water_tph == pytest.approx(feed.water_tph, rel=1e-9)
    assert light.percent_solids == pytest.approx(40.0)
    np.testing.assert_allclose(list(results["recovery_to_light_by_type"].values()),
                               [0.9119, 0.6097, 0.0664, 0.0001], atol=5e-5)
    assert results["light_yield_pct"] == pytest.approx(40.69, abs=5e-3)
    np.testing.assert_allclose(light.passing, feed.passing)  # size effects are not modelled


def test_jig_unit_continuous() -> None:
    _, _, results = jig(four_feed(), 0.03, 0.5, continuous=True, kappa=0.5)
    assert results["light_yield_pct"] == pytest.approx(72.19, abs=5e-3)


def test_jig_unit_without_solids() -> None:
    feed = four_feed()
    empty = Stream(feed.grid, feed.types, np.zeros_like(feed.solids), 10.0)
    light, heavy, _ = jig(empty, 0.03, 0.5)
    assert light.water_tph == 0.0 and heavy.water_tph == pytest.approx(10.0)


def test_jig_unit_in_the_library() -> None:
    t = LIBRARY["jig"]
    assert t.ports == ("light", "heavy") and "size effects are not modelled" in t.note
    assert checked_params("jig") == UNIT
    assert UNIT["alpha"] == FIG_7_7["alpha"] and UNIT["cut_height"] == FIG_7_7["cut_height"]
    assert len(t.function(four_feed(), **checked_params("jig"))) == 3


def test_check_registered() -> None:
    checks = [c for c in registered() if c.id == "RG-13.1"]
    assert run_all(checks).set_index("id")["status"].to_dict() == {"RG-13.1": REFERENCE}
