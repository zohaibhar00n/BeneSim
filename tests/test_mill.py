"""Tests for models/mill.py: mill speed and power (King Sec. 5.7, Eq. 5.61-5.75) and the
energy laws with Bond's law (Eq. 5.29-5.34), with the reference cases of Prompt 7."""

import pytest

from models.mill import (ENERGY_LAWS, bond_energy, bond_law, bond_power, charge_alpha, charge_density,
                         critical_speed, effective_length, kick_law, law_constants, loading_factor,
                         mill_volume, morrell_power, no_load_power, operating_work_index,
                         rittinger_law, simple_power, speed_factor, work_index_metric)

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


def test_no_net_power_when_the_charge_centrifuges_raises() -> None:
    with pytest.raises(ValueError, match="no net power"):
        power(Jt=0.5, Jb=0.5, phi_c=1.0)


def test_bond_energy_and_power() -> None:
    assert bond_energy(12.0, 10000.0, 100.0) == pytest.approx(10.8)
    assert bond_power(12.0, 10000.0, 100.0, 100.0) == pytest.approx(1080.0)
    assert bond_energy(12.0, 10000.0, 100.0, multiplier=1.2) == pytest.approx(12.96)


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
