"""Tests for models/settling.py: King (2012) Examples 4.1-4.4 and the model checks of P03.

Fluid 982 kg/m3 with viscosity 0.0013 Pa s; glass 2820 kg/m3 (the book's examples).
"""

import pytest

from models.settling import (drag_coefficient, flow_regime, size_for_velocity, sphericity,
                             terminal_velocity, terminal_velocity_nonspherical, volume_diameter)

RHO_F = 982.0
MU = 0.0013
GLASS = 2820.0
TOL = 0.005  # 0.5 %
SIZES = [10e-6, 50e-6, 1e-4, 5e-4, 1e-3, 5e-3]


def velocity(dp: float, method: str = "karamanev", rho_s: float = GLASS, **options) -> dict:
    """Terminal velocity of a glass sphere in the book's fluid."""
    return terminal_velocity(dp, rho_s, RHO_F, MU, method, **options)


def test_example_4_1_as_printed() -> None:
    r = velocity(1e-4, as_printed=True)
    assert r["Phi1"] == pytest.approx(13.97, rel=TOL)
    assert r["CD"] == pytest.approx(39.36, rel=TOL)
    assert r["Rep"] == pytest.approx(0.596, rel=TOL)
    assert r["vT"] == pytest.approx(7.89e-3, rel=TOL)


def test_example_4_1_default_form() -> None:
    r = velocity(1e-4)
    assert r["CD"] == pytest.approx(50.52, rel=TOL)
    assert r["Rep"] == pytest.approx(0.526, rel=TOL)
    assert r["vT"] == pytest.approx(6.96e-3, rel=TOL)
    assert r["Ar"] == pytest.approx(0.75 * r["Phi1"])


def test_example_4_1_concha_almendra() -> None:
    r = velocity(1e-4, "concha_almendra")
    assert r["dp*"] == pytest.approx(2.408, rel=TOL)
    assert r["VT*"] == pytest.approx(0.217, rel=TOL)
    assert r["vT"] == pytest.approx(6.90e-3, rel=TOL)
    assert r["vT"] == pytest.approx(6.91e-3, rel=TOL)  # the book's value


@pytest.mark.parametrize("dp", SIZES)
def test_route_1_drag_close_to_turton_levenspiel(dp: float) -> None:
    r = velocity(dp)
    assert r["CD"] == pytest.approx(drag_coefficient(r["Rep"], "turton_levenspiel"), rel=0.03)


def test_small_sphere_follows_stokes() -> None:
    assert velocity(10e-6)["vT"] == pytest.approx(velocity(10e-6, "stokes")["vT"], rel=0.01)


def test_example_4_2_size_from_velocity() -> None:
    assert size_for_velocity(7.4e-3, GLASS, RHO_F, MU, "eq494")["dp"] == pytest.approx(1.035e-4, rel=TOL)
    assert size_for_velocity(7.4e-3, GLASS, RHO_F, MU, "eq494")["dp"] == pytest.approx(1.04e-4, rel=TOL)
    r = size_for_velocity(7.4e-3, GLASS, RHO_F, MU, "concha_almendra")
    assert r["dp"] == pytest.approx(1.040e-4, rel=TOL)


def test_example_4_3_stokes() -> None:
    r = velocity(1e-4, "stokes")
    assert r["vT"] == pytest.approx(7.71e-3, rel=TOL)
    assert r["Rep"] == pytest.approx(0.582, rel=TOL)
    assert "warning" not in r


def test_example_4_4_glass_cube() -> None:
    vp, ap = 1e-12, 6e-8  # cube of side 0.1 mm
    de, psi = volume_diameter(vp), sphericity(vp, ap)
    assert de == pytest.approx(1.241e-4, rel=TOL)
    assert psi == pytest.approx(0.806, rel=TOL)
    r = terminal_velocity_nonspherical(de, psi, GLASS, RHO_F, MU)
    assert r["fA"] == pytest.approx(2.375, rel=TOL)
    assert r["fB"] == pytest.approx(0.676, rel=TOL)
    assert r["VT*"] == pytest.approx(0.272, rel=TOL)
    assert r["vT"] == pytest.approx(8.69e-3, rel=TOL)


@pytest.mark.parametrize("dp", SIZES)
def test_route_1_then_route_2_returns_the_size(dp: float) -> None:
    v = velocity(dp)["vT"]
    assert size_for_velocity(v, GLASS, RHO_F, MU, "eq494")["dp"] == pytest.approx(dp, rel=0.03)


@pytest.mark.parametrize("method", ["karamanev", "concha_almendra", "stokes"])
def test_velocity_rises_with_size_and_solid_density(method: str) -> None:
    by_size = [velocity(dp, method)["vT"] for dp in SIZES]
    assert all(a < b for a, b in zip(by_size, by_size[1:]))
    by_density = [velocity(1e-4, method, rho_s)["vT"] for rho_s in (1500.0, 2650.0, 7500.0)]
    assert all(a < b for a, b in zip(by_density, by_density[1:]))


def test_dimensionless_groups_are_consistent() -> None:
    for r in (velocity(5e-4), velocity(5e-4, "concha_almendra"),
              size_for_velocity(0.05, GLASS, RHO_F, MU, "eq494")):
        assert r["Rep"] == pytest.approx(r["dp*"] * r["VT*"])
        assert r["Phi1"] == pytest.approx(r["CD"] * r["Rep"] ** 2)
        assert r["Phi2"] == pytest.approx(r["Rep"] / r["CD"])


def test_stokes_above_rep_1_warns() -> None:
    r = velocity(5e-4, "stokes")
    assert r["Rep"] > 1 and "Rep < 1" in r["warning"]


def test_sphere_shape_is_close_to_concha_almendra() -> None:
    sphere = terminal_velocity_nonspherical(1e-4, 1.0, GLASS, RHO_F, MU)
    assert sphere["vT"] == pytest.approx(velocity(1e-4, "concha_almendra")["vT"], rel=0.01)


def test_drag_curves_reduce_to_stokes() -> None:
    assert 1e-6 * drag_coefficient(1e-6, "turton_levenspiel") == pytest.approx(24.0, rel=1e-3)
    tiny = velocity(0.1e-6)  # Rep about 1e-8
    assert tiny["CD"] * tiny["Rep"] == pytest.approx(24.0, rel=1e-3)
    printed = velocity(0.1e-6, as_printed=True)
    assert printed["CD"] * printed["Rep"] == pytest.approx(20.8, rel=TOL)  # not 24 (prompt)


def test_drag_curve_ranges() -> None:
    assert drag_coefficient(2999.0, "abraham") > 0 and drag_coefficient(1.9e5) > 0
    with pytest.raises(ValueError, match="below 3,000"):
        drag_coefficient(5e3, "abraham")
    with pytest.raises(ValueError, match="one of"):
        drag_coefficient(10.0, "newton")


def test_flow_regime() -> None:
    assert [flow_regime(r) for r in (0.5, 50.0, 5e3)] == ["Stokes", "Intermediate", "Newton"]


@pytest.mark.parametrize("rho_s", [982.0, 500.0])
def test_solid_not_denser_than_fluid_raises(rho_s: float) -> None:
    with pytest.raises(ValueError, match="greater than the fluid density"):
        velocity(1e-4, rho_s=rho_s)
    with pytest.raises(ValueError, match="greater than the fluid density"):
        size_for_velocity(1e-3, rho_s, RHO_F, MU)
    with pytest.raises(ValueError, match="greater than the fluid density"):
        terminal_velocity_nonspherical(1e-4, 0.8, rho_s, RHO_F, MU)


def test_bad_inputs_raise() -> None:
    with pytest.raises(ValueError, match="Particle size"):
        velocity(0.0)
    with pytest.raises(ValueError, match="Method"):
        velocity(1e-4, "newton")
    with pytest.raises(ValueError, match="Method"):
        size_for_velocity(1e-3, GLASS, RHO_F, MU, "stokes")
    with pytest.raises(ValueError, match="Sphericity"):
        terminal_velocity_nonspherical(1e-4, 0.05, GLASS, RHO_F, MU)
    with pytest.raises(ValueError, match="smaller than that of a sphere"):
        sphericity(1e-12, 1e-8)
