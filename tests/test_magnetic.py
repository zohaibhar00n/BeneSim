"""Magnetic separation (models/magnetic.py): King Examples 8.1 and 8.2, the drum reference case of
Prompt 19, the WHIMS recovery of Dobby and Finch and the magnetic drum unit."""

import math

import numpy as np
import pytest

from models.checks import PASS, REFERENCE, registered, run_all
from models.liberation import grade_class_types
from models.magnetic import (DOBBY_FINCH, DRUM_REFERENCE, EXAMPLE_8_1, EXAMPLE_8_2, MU0, composite_magnetic_volume,
                             composite_ratio, detachment_angle, detachment_sine, drum_capacity, drum_force_density,
                             drum_particle, drum_product, example_8_2_parts, magnetic_circuit, magnetic_drum,
                             magnetic_volume, magnetite_feed, rpm_to_rad_s, sphere_volume, type_magnetic_ratio, volume_susceptibility,
                             whims_limits, whims_recovery, wire_field_gradient, wire_force)
from models.sizes import SizeGrid
from models.stream import ParticleType, Stream
from models.unit_library import LIBRARY, checked_params

DRUM = {k: v for k, v in DRUM_REFERENCE.items() if k != "speed_rpm"}
UNIT = {"R_m": 0.3, "phi0_rad": 0.2, "H0_A_m": 8e4, "speed_rpm": 45.0, "phi_T_deg": 20.0, "kappa_mineral": 3.0}


def particle(content: float, rpm: float):
    """A reference-case particle with `content` (volume fraction) of magnetite at `rpm`."""
    return drum_particle(content, speed_rpm=rpm, **DRUM)


# ---- King Example 8.1 ---------------------------------------------------------------------------


def test_example_8_1() -> None:
    e = EXAMPLE_8_1
    f = wire_force(e["d_m"], e["kappa"], e["a_m"], e["Hs"], e["H0"], e["r_m"], e["phi_rad"])
    assert f.dh2_dr == pytest.approx(-3.327e10, rel=5e-4)
    assert f.dh2_dphi_r == pytest.approx(0.0, abs=1e-6)
    assert f.vm == pytest.approx(3.559e-16, rel=5e-4)
    assert f.fm == pytest.approx(4.18e4, rel=5e-3)
    assert f.force == pytest.approx(1.49e-11, rel=5e-3)


def test_wire_gradient_matches_a_numerical_derivative() -> None:
    from models.magnetic import wire_field_squared
    args = (1e-3, 2e3, 3e3)
    r, phi, h = 1.3e-3, 0.4, 1e-9
    radial, angular = wire_field_gradient(r, phi, *args)
    assert radial == pytest.approx((wire_field_squared(r + h, phi, *args) - wire_field_squared(r - h, phi, *args))
                                   / (2 * h), rel=1e-5)
    d_phi = (wire_field_squared(r, phi + 1e-7, *args) - wire_field_squared(r, phi - 1e-7, *args)) / 2e-7
    assert angular == pytest.approx(d_phi / r, rel=1e-5)


def test_inside_the_wire_is_refused() -> None:
    with pytest.raises(ValueError, match="at least the wire radius"):
        wire_force(1e-4, 1e-3, 1e-3, 2e3, 3e3, 0.9e-3, 0.0)


def test_susceptibility_and_magnetic_volume() -> None:
    assert volume_susceptibility(5000.0, 2e-4) == pytest.approx(1.0)
    assert sphere_volume(1e-4) == pytest.approx(math.pi * 1e-12 / 6)
    assert magnetic_volume(1.0, 3.0) == pytest.approx(1.5 / (1 + 0.999))
    assert MU0 == pytest.approx(4 * math.pi * 1e-7)


# ---- King Example 8.2 ---------------------------------------------------------------------------


def test_example_8_2() -> None:
    e = EXAMPLE_8_2
    parts = example_8_2_parts(e["gap_m"], e["width_m"], e["depth_m"], e["path_m"], e["mu_r"])
    assert parts[1].length_m == pytest.approx(0.598)
    c = magnetic_circuit(e["B_T"], e["width_m"] * e["depth_m"], parts, e["turns"])
    assert c.flux == pytest.approx(2.40e-3)
    assert c.ampere_turns == pytest.approx(3813, abs=0.5)
    assert c.current == pytest.approx(4.77, abs=0.005)
    assert sum(c.part_ampere_turns.values()) == pytest.approx(c.ampere_turns)


def test_circuit_refuses_a_gap_longer_than_the_path() -> None:
    with pytest.raises(ValueError, match="longer than the air gap"):
        example_8_2_parts(0.7, 0.05, 0.04, 0.6, 300.0)


# ---- drum reference case ------------------------------------------------------------------------


def test_drum_force_density() -> None:
    assert drum_force_density(8e4, 0.2, 0.3) == pytest.approx(8.422e5, rel=5e-4)


def test_drum_two_percent_magnetite() -> None:
    assert composite_ratio(0.02, 3.0) == pytest.approx(0.02941, abs=5e-6)
    p = particle(0.02, 45.0)
    assert p.critical_rpm == pytest.approx(52.80, abs=0.005)
    assert [particle(0.02, rpm).angle_deg for rpm in (45.0, 60.0)] == pytest.approx([14.83, -15.80], abs=0.005)
    # At 30 rev/min the full-precision Vm/vp gives 39.286 degrees; the prompt's 39.28 follows from its
    # rounded Vm/vp 0.02941 (docs/QUESTIONS.md).
    sine = detachment_sine(0.02941, p.rho_p, float(rpm_to_rad_s(30.0)), 8e4, 0.2, 0.3)
    assert detachment_angle(sine) == pytest.approx(39.28, abs=0.005)


def test_drum_products_at_45_rev_min() -> None:
    found = [particle(c, 45.0) for c in (0.01, 0.02, 0.03, 0.05)]
    assert [p.product for p in found] == ["tailing", "tailing", "middlings", "magnetics"]
    assert [p.angle_deg for p in found[:3]] == pytest.approx([-11.68, 14.83, 44.18], abs=0.005)
    assert found[3].sine >= 1.0 and found[3].angle_deg == 90.0


def test_drum_product_rules() -> None:
    assert drum_product(1.0, 20.0) == "magnetics"
    assert drum_product(math.sin(math.radians(19.9)), 20.0) == "tailing"
    assert drum_product(math.sin(math.radians(20.0)), 20.0) == "middlings"
    assert detachment_angle(-3.0) == -90.0
    with pytest.raises(ValueError, match="splitter angle"):
        drum_product(0.5, 120.0)


def test_drum_capacity() -> None:
    assert drum_capacity(2.0, 0.3, 1600.0, 0.01) == pytest.approx(9.6)


def test_composite_rule_adds_components() -> None:
    one = composite_magnetic_volume(1.0, [0.02], [3.0])
    assert one == pytest.approx(0.5 * 0.02 * 3.0 / (1 + 0.333 * 0.06))
    two = composite_magnetic_volume(1.0, [0.02, 0.1], [3.0, 0.5])
    assert two == pytest.approx(0.5 * (0.06 + 0.05) / (1 + 0.333 * 0.11))
    with pytest.raises(ValueError, match="add up to 1"):
        composite_magnetic_volume(1.0, [0.8, 0.5], [3.0, 0.0])


# ---- WHIMS --------------------------------------------------------------------------------------


def test_whims_recovery() -> None:
    m50 = DOBBY_FINCH["M50"]
    rm = whims_recovery(np.array([0.1, 0.5, 1.0, 2.0, 10.0]) * m50, m50, 0.383)
    np.testing.assert_allclose(rm, [0.117, 0.385, 0.5, 0.615, 0.883], atol=5e-4)


def test_whims_plateaus() -> None:
    low, high = whims_limits(DOBBY_FINCH["M50"], DOBBY_FINCH["B"])
    assert whims_recovery(low * 0.99) == 0.05 and whims_recovery(high * 1.01) == 0.95
    assert whims_recovery(low) == pytest.approx(0.05) and whims_recovery(high) == pytest.approx(0.95)
    with pytest.raises(ValueError, match="above 0"):
        whims_recovery(0.0)


# ---- particle types and the drum unit -----------------------------------------------------------


def test_type_ratio_from_chi_and_grade() -> None:
    chi = ParticleType("magnetite", 5.18, {"chi": 3.0 / 5180.0})
    assert type_magnetic_ratio(chi, 0.0) == pytest.approx(1.5 / (1 + 0.999))
    grade = ParticleType("Grade 0.0-0.1", 2.7, {"grade": 0.02})
    assert type_magnetic_ratio(grade, 3.0) == pytest.approx(0.02941, abs=5e-6)
    assert type_magnetic_ratio(ParticleType("quartz", 2.65), 3.0) == 0.0


def reference_feed() -> Stream:
    """100 t/h at 40 % solids of the four reference particles (1, 2, 3 and 5 % magnetite by
    volume) and a chi type, in three size classes."""
    types = [ParticleType(f"{100 * c:g} %",(c * 5180 + (1 - c) * 2650) / 1000, {"grade": c})
             for c in (0.01, 0.02, 0.03, 0.05)]
    types.append(ParticleType("quartz", 2.65, {"chi": 0.0}))
    return Stream.from_types(SizeGrid((1000.0, 300.0, 100.0)), types, [0.4, 0.3, 0.3],
                             [0.2, 0.2, 0.2, 0.2, 0.2], 100.0, 40.0)


def test_drum_unit_splits_by_type_and_closes_its_mass_balance() -> None:
    feed = reference_feed()
    magnetics, middlings, tailing, results = magnetic_drum(feed, **UNIT)
    assert results["product_by_type"] == {"1 %": "tailing", "2 %": "tailing", "3 %": "middlings",
                                          "5 %": "magnetics", "quartz": "tailing"}
    np.testing.assert_allclose(magnetics.solids + middlings.solids + tailing.solids, feed.solids, rtol=1e-9,
                               atol=1e-9)
    assert magnetics.water_tph + middlings.water_tph + tailing.water_tph == pytest.approx(feed.water_tph, rel=1e-9)
    assert magnetics.solids_tph == pytest.approx(20.0) and middlings.solids_tph == pytest.approx(20.0)
    assert magnetics.percent_solids == pytest.approx(40.0)
    assert sum(results["yield_pct"].values()) == pytest.approx(100.0)
    np.testing.assert_allclose(magnetics.passing, feed.passing)  # the split does not depend on size


def test_drum_unit_in_the_library() -> None:
    t = LIBRARY["magnetic_drum"]
    assert t.ports == ("magnetics", "middlings", "tailing")
    assert set(t.defaults) == set(UNIT) and checked_params("magnetic_drum") == UNIT
    out = t.function(magnetite_feed(reference_feed()), **checked_params("magnetic_drum"))
    assert len(out) == 4


def test_magnetite_feed_holds_the_grade_classes() -> None:
    feed = magnetite_feed(reference_feed())
    assert feed.type_names == tuple(t.name for t in grade_class_types(5.18, 2.65, "magnetite"))
    assert feed.solids_tph == pytest.approx(100.0)


def test_checks_registered() -> None:
    checks = [c for c in registered() if c.id in ("EX-8.1", "EX-8.2", "RG-12.1")]
    results = run_all(checks).set_index("id")["status"].to_dict()
    assert results == {"EX-8.1": PASS, "EX-8.2": PASS, "RG-12.1": REFERENCE}
