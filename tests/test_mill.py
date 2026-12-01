"""Tests for models/mill.py: mill speed and power (King Sec. 5.7, Eq. 5.61-5.75), the
energy laws with Bond's law (Eq. 5.29-5.34) and the ball-mill product (King Example 10.3,
unconfirmed), with the reference cases of Prompt 7."""

import inspect

import numpy as np
import pytest

from models import mill
from models.cyclone import FIG_10_8
from models.mill import (ENERGY_LAWS, FIG_10_12, UNCONFIRMED, ball_mill, bond_duty, bond_energy,
                         bond_law, bond_power, charge_alpha, charge_density, critical_speed, effective_length,
                         kick_law, law_constants, loading_factor, mill_product, mill_volume,
                         mixer_step, morrell_power, no_load_power, operating_work_index,
                         rittinger_law, selection_function, simple_power, speed_factor,
                         work_index_metric)
from models.sizes import SizeGrid, read_size_csv
from models.stream import ParticleType, Stream

# Power reference case: Dm 3.51 m, L 4.11 m, flat ends, Jt = Jb = 0.35, phi_c 0.70, E 0.4,
# U 1, phi_v 0.45, rho_S 3500, rho_b 7800 kg/m3, overflow discharge.
MILL = {"Dm": 3.51, "L": 4.11, "Jt": 0.35, "Jb": 0.35, "phi_c": 0.70}
CHARGE = {"phi_v": 0.45, "rho_S": 3500.0, "rho_b": 7800.0, "E": 0.4, "U": 1.0}
CONICAL = {"Lc": 5.11, "Dt": 1.0}
TOL = 0.005  # 0.5 %


def power(**changes: float | str) -> dict[str, float]:
    """The Morrell model for the reference case with some inputs changed."""
    args = {**MILL, **CHARGE, **changes}
    return morrell_power(args.pop("Dm"), args.pop("L"), args.pop("Jt"), args.pop("Jb"),
                         args.pop("phi_c"), **args)


def test_power_reference_case() -> None:
    r = power()
    expected = {"Nc": 22.58, "Vm": 39.77, "rho_c": 5530.0, "omega": 1.0263, "alpha": 0.2247,
                "phi_max": 0.9067, "delta": 0.6988, "net_kw": 657.5, "no_load_kw": 52.4,
                "gross_kw": 709.9}
    for name, value in expected.items():
        assert r[name] == pytest.approx(value, rel=TOL), name
    assert r["gross_kw"] == pytest.approx(r["net_kw"] + r["no_load_kw"], rel=1e-12)
    assert r["Ld"] == 0.0 and r["Le"] == pytest.approx(4.11)


def test_parts_of_the_reference_case() -> None:
    assert critical_speed(3.51) == pytest.approx(22.58, rel=TOL)
    assert mill_volume(3.51, 4.11) == pytest.approx(39.77, rel=TOL)
    assert charge_density(0.35, 0.35, 0.45, 3500.0, 7800.0) == pytest.approx(5530.0, rel=TOL)
    omega, alpha = charge_alpha(0.35, 0.70)
    assert (omega, alpha) == pytest.approx((1.0263, 0.2247), rel=TOL)
    assert speed_factor(0.35, 0.70) == pytest.approx((0.9067, 0.6988), rel=TOL)
    assert no_load_power(3.51, 4.11, None, 0.70) == pytest.approx(52.4, rel=TOL)


def test_grate_discharge() -> None:
    assert power(discharge="grate")["net_kw"] == pytest.approx(749.7, rel=TOL)


def test_simple_model() -> None:
    assert loading_factor(35.0, "wet overflow") == pytest.approx(4.75, rel=TOL)
    assert simple_power(3.51, 4.11, 0.70, 35.0, "wet overflow") == pytest.approx(630.9, rel=TOL)


def test_loading_factor_at_the_data_points() -> None:
    assert loading_factor(20.0, "dry grate") == 4.30
    assert loading_factor(48.0, "wet grate") == 5.84
    assert loading_factor(50.0, "wet overflow") == 5.20


@pytest.mark.parametrize("load, mill_type", [(19.9, "wet overflow"), (50.1, "dry grate"),
                                             (49.0, "wet grate"), (35.0, "wet cone")])
def test_loading_factor_outside_the_figure_raises(load: float, mill_type: str) -> None:
    with pytest.raises(ValueError):
        loading_factor(load, mill_type)


def test_conical_ends() -> None:
    r = power(**CONICAL)
    assert r["Vm"] == pytest.approx(44.18, rel=TOL)
    assert r["Ld"] == pytest.approx(0.5)
    assert r["Le"] == pytest.approx(4.369, rel=TOL)
    assert r["no_load_kw"] == pytest.approx(55.9, rel=TOL)
    assert r["net_kw"] == pytest.approx(699.0, rel=TOL)
    assert effective_length(4.11, 5.11, 0.35) == pytest.approx(4.369, rel=TOL)


def test_flat_ends_do_not_use_the_trunnion() -> None:
    assert mill_volume(3.51, 4.11, 4.11, 3.0) == pytest.approx(mill_volume(3.51, 4.11))


@pytest.mark.parametrize("phi_c, net", [(0.60, 570.1), (0.70, 657.5), (0.80, 766.9)])
def test_net_power_against_speed(phi_c: float, net: float) -> None:
    assert power(phi_c=phi_c)["net_kw"] == pytest.approx(net, rel=TOL)


def test_net_power_falls_near_the_critical_speed() -> None:
    assert power(phi_c=0.95)["net_kw"] < power(phi_c=0.90)["net_kw"]


@pytest.mark.parametrize("filling, net", [(0.20, 459.4), (0.30, 605.4), (0.40, 695.6), (0.50, 729.9)])
def test_net_power_against_filling(filling: float, net: float) -> None:
    assert power(Jt=filling, Jb=filling)["net_kw"] == pytest.approx(net, rel=TOL)


def test_rock_media_count_when_the_charge_holds_more_than_balls() -> None:
    light = power(Jb=0.25, rho_m=2000.0)["rho_c"]
    heavy = power(Jb=0.25, rho_m=4000.0)["rho_c"]
    assert light < heavy < power()["rho_c"]
    assert power(Jb=0.25)["rho_c"] == pytest.approx(power(Jb=0.25, rho_m=3500.0)["rho_c"])


@pytest.mark.parametrize("changes", [{"Jb": 0.4}, {"Jt": 0.04, "Jb": 0.04}, {"Jt": 0.51},
                                     {"phi_c": 0.39}, {"phi_c": 1.01}, {"Dm": 0.0}, {"L": -1.0},
                                     {"Lc": 4.0}, {"Lc": 5.11, "Dt": 3.51}, {"E": 1.0}, {"U": 1.2},
                                     {"phi_v": 1.5}, {"rho_b": 0.0}, {"discharge": "trunnion"}])
def test_bad_power_inputs_raise(changes: dict) -> None:
    with pytest.raises(ValueError):
        power(**changes)


def test_ball_filling_equal_to_the_charge_in_floating_point() -> None:
    # P25: 0.35*0.18/0.35 is larger than 0.18 in floating point; Jb = Jt must still be accepted
    Jb = 0.35 * 0.18 / 0.35
    assert Jb > 0.18
    assert power(Jt=0.18, Jb=Jb)["net_kw"] == pytest.approx(power(Jt=0.18, Jb=0.18)["net_kw"], rel=1e-12)


def test_no_net_power_when_the_charge_centrifuges_raises() -> None:
    with pytest.raises(ValueError, match="no net power"):
        power(Jt=0.5, Jb=0.5, phi_c=1.0)


def test_bond_energy_and_power() -> None:
    assert bond_energy(12.0, 10000.0, 100.0) == pytest.approx(10.8)
    assert bond_power(12.0, 10000.0, 100.0, 100.0) == pytest.approx(1080.0)
    assert bond_energy(12.0, 10000.0, 100.0, multiplier=1.2) == pytest.approx(12.96)


def test_bond_duty() -> None:
    duty = bond_duty(12.0, 10000.0, 100.0, 100.0)
    assert (duty["energy"], duty["power"], duty["reduction_ratio"]) == pytest.approx((10.8, 1080.0, 100.0))
    assert duty["constants"] == pytest.approx(law_constants(10000.0, 100.0, 10.8))


def test_operating_work_index_gives_wi_back() -> None:
    assert operating_work_index(1080.0, 100.0, 10000.0, 100.0) == pytest.approx(12.0)


@pytest.mark.parametrize("p80", [10000.0, 20000.0])
def test_p80_not_below_f80_raises(p80: float) -> None:
    with pytest.raises(ValueError):
        bond_energy(12.0, 10000.0, p80)
    with pytest.raises(ValueError):
        operating_work_index(1080.0, 100.0, 10000.0, p80)


def test_energy_laws() -> None:
    assert kick_law(1.0, 10000.0, 100.0) == pytest.approx(4.605, rel=1e-3)
    assert bond_law(1.0, 10000.0, 100.0) == pytest.approx(0.18)
    assert rittinger_law(1.0, 10000.0, 100.0) == pytest.approx(0.0099)


def test_laws_scaled_to_meet_at_one_point() -> None:
    constants = law_constants(10000.0, 100.0, 10.8)
    for name, law in ENERGY_LAWS.items():
        assert law(constants[name], 10000.0, 100.0) == pytest.approx(10.8)
    assert constants["Bond"] == pytest.approx(10.0 * 12.0 / 2.0)  # Bond's law with K = 5*Wi


def test_energy_laws_need_a_smaller_product() -> None:
    with pytest.raises(ValueError):
        kick_law(1.0, 100.0, 100.0)
    with pytest.raises(ValueError):
        rittinger_law(1.0, 100.0, [50.0, 0.0])


def test_work_index_per_short_ton() -> None:
    assert work_index_metric(10.0) == pytest.approx(11.02, rel=1e-3)


# Ball-mill reference case: Fig. 10.8 feed on 15 meshes from 6717 um, 254.8 t/h, the
# Fig. 10.12 values (616 kW), one mixer.
EXPECTED_SE = (0.9408, 0.9988, 0.9829, 0.8997, 0.7633, 0.6007, 0.4424, 0.3003, 0.1891, 0.1103,
               0.0597, 0.0300, 0.0140, 0.0061, 0.0)
PASSING = {300.0: 71.30, 150.0: 46.19, 75.0: 27.34, 53.0: 21.62}


def ball_feed(types: list[ParticleType] | None = None, mix: list[float] | None = None) -> Stream:
    """The ball-mill reference feed: Fig. 10.8 with 100 % passing 6717 um, 254.8 t/h."""
    meshes, passing = read_size_csv(FIG_10_8)
    grid = SizeGrid((6717.0, *meshes))
    feed = Stream.from_passing(grid, np.r_[100.0, passing], 254.8, 66.9, 3.5)
    if types is None:
        return feed
    return Stream.from_types(grid, types, feed.fractions, mix, 254.8, 66.9)


def grind(feed: Stream | None = None, **changes: float) -> tuple[Stream, dict]:
    """The ball mill of Fig. 10.12 with some inputs changed."""
    args = {**FIG_10_12, "mixers": 1, **changes}
    return ball_mill(feed or ball_feed(), args.pop("net_power_kw"), **args)


def test_ball_mill_reference_case() -> None:
    product, r = grind()
    assert r["specific_energy"] == pytest.approx(2.418, rel=1e-3)
    assert r["net_power_kw"] == 616.0
    assert r["SE"] == pytest.approx(EXPECTED_SE, abs=6e-5)
    assert r["b"][0, 0] == pytest.approx(0.2200, abs=5e-5)
    assert r["b"][1, 0] == pytest.approx(0.2524, abs=5e-5)
    assert r["F80"] == pytest.approx(557.7, rel=1e-3)
    assert r["P80"] == pytest.approx(386.7, rel=0.01)
    passing = dict(zip(product.grid.meshes, product.passing))
    for mesh, value in PASSING.items():
        assert passing[mesh] == pytest.approx(value, abs=0.1), mesh
    assert r["reduction_ratio"] == pytest.approx(r["F80"] / r["P80"])
    assert not r["warnings"]


def test_three_mixers() -> None:
    product, r = grind(mixers=3)
    assert r["P80"] == pytest.approx(373.3, rel=0.01)
    assert dict(zip(product.grid.meshes, product.passing))[75.0] == pytest.approx(27.66, abs=0.1)


def test_zero_power_returns_the_feed() -> None:
    feed = ball_feed()
    product, r = grind(feed, net_power_kw=0.0)
    assert product.solids == pytest.approx(feed.solids, abs=1e-12)
    assert r["P80"] == pytest.approx(r["F80"])


def test_more_power_gives_a_finer_product() -> None:
    p80 = [grind(net_power_kw=power)[1]["P80"] for power in (200.0, 400.0, 616.0, 900.0)]
    assert p80 == sorted(p80, reverse=True) and len(set(p80)) == 4


@pytest.mark.parametrize("mixers", [1, 3])
def test_ball_mill_mass_balance(mixers: int) -> None:
    types = [ParticleType("quartz", 2.65), ParticleType("galena", 7.5)]
    feed = ball_feed(types, [0.9, 0.1])
    product, _ = grind(feed, mixers=mixers)
    assert product.solids_tph == pytest.approx(feed.solids_tph, abs=1e-9)
    assert product.type_tph == pytest.approx(feed.type_tph, abs=1e-9)
    assert product.water_tph == feed.water_tph
    single, _ = grind(mixers=mixers)
    assert product.class_tph == pytest.approx(single.class_tph, abs=1e-9)  # types break alike


def test_selection_function() -> None:
    assert selection_function(1000.0, 0.6, 0.8, -0.312) == pytest.approx(0.6)
    with pytest.raises(ValueError):
        selection_function(0.0, 0.6, 0.8, -0.312)


def test_mixer_step_without_breakage_keeps_the_feed() -> None:
    feed = np.array([1.0, 2.0, 3.0])
    b = np.tril(np.full((3, 3), 0.5)) + np.diag([0.0, 0.0, 0.5])
    assert mixer_step(feed, np.zeros(3), b) == pytest.approx(feed)
    assert mill_product(feed, np.zeros(3), b, mixers=4) == pytest.approx(feed)


@pytest.mark.parametrize("changes", [{"net_power_kw": -1.0}, {"mixers": 0}, {"mixers": 1.5},
                                     {"S1E": -0.1}, {"K": 1.5}])
def test_bad_ball_mill_inputs_raise(changes: dict) -> None:
    with pytest.raises(ValueError):
        grind(**changes)


def test_ball_mill_functions_say_unconfirmed() -> None:
    for function in (selection_function, mixer_step, mill_product, ball_mill):
        assert UNCONFIRMED in inspect.getdoc(function)
    assert UNCONFIRMED in inspect.getdoc(mill)
