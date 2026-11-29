"""Froth transmission (models/froth.py) against the froth reference case of Prompt 21 (assumed
values: H' 0.6, Wh' 0.3, alpha 0.3, delta' 0.01), within 1 %."""

import numpy as np
import pytest

from models.checks import REFERENCE as REFERENCE_STATUS
from models.checks import registered, run_all
from models.froth import (REFERENCE, carried, exit_height, front_wall, lamellar_water, stream_function, trace,
                          transmission, weir_streamlines)

REL = 0.01
RATES = (0.0, 0.2, 0.4, 0.6)


@pytest.fixture(scope="module")
def lines():
    """The weir streamlines of the reference froth."""
    r = REFERENCE
    return weir_streamlines(stream_function(r["height"], r["weir"], r["alpha"]))


@pytest.mark.parametrize("sigma, expected", [
    (0.0, (0.700, 0.6388, 0.5775, 0.5163)),
    (0.5, (0.700, 0.6685, 0.6351, 0.5991)),
    (1.0, (0.700, 0.700, 0.700, 0.700)),
])
def test_reference_transmission(lines, sigma: float, expected: tuple[float, ...]) -> None:
    values = [transmission(lines, rb, sigma) for rb in RATES]
    assert values == pytest.approx(list(expected), rel=REL)


def test_reference_lamellar_water(lines) -> None:
    values = [lamellar_water(lines, rb, REFERENCE["delta"]) for rb in RATES]
    assert values == pytest.approx([0.0210, 0.01916, 0.01733, 0.01549], rel=REL)


def test_weir_streamline_residence_times(lines) -> None:
    assert lines.tau.min() == pytest.approx(0.199, rel=REL)
    assert lines.tau.max() == pytest.approx(0.888, rel=REL)
    assert lines.psi[0] == REFERENCE["alpha"] and lines.psi[-1] == 1.0


def test_unstable_froth() -> None:
    r = REFERENCE
    unstable = weir_streamlines(stream_function(r["height"], r["weir"], 0.8))
    values = [transmission(unstable, 0.2, sigma) for sigma in (0.0, 0.5, 1.0)]
    assert values == pytest.approx([0.1838, 0.1917, 0.2000], rel=REL)


def test_gamma_is_one_minus_alpha_without_breakage_or_with_sticky_films(lines) -> None:
    for rb in (0.0, 0.3, 1.0):
        assert transmission(lines, rb, 1.0) == pytest.approx(0.7, rel=1e-9)
    for sigma in (0.0, 0.3, 0.8):
        assert transmission(lines, 0.0, sigma) == pytest.approx(0.7, rel=1e-9)


def test_gamma_falls_with_breakage_and_as_sigma_falls(lines) -> None:
    by_rate = [transmission(lines, rb, 0.5) for rb in np.linspace(0.0, 1.0, 6)]
    by_sigma = [transmission(lines, 0.4, sigma) for sigma in np.linspace(1.0, 0.0, 6)]
    assert np.all(np.diff(by_rate) < 0) and np.all(np.diff(by_sigma) < 0)


def test_boundary_values_and_gas_velocity() -> None:
    r = REFERENCE
    field = stream_function(r["height"], r["weir"], r["alpha"])
    assert field.psi[0] == pytest.approx(field.x) and field.psi[-1] == pytest.approx(r["alpha"] * field.x)
    assert np.all(field.psi[:, 0] == 0.0)
    assert field.psi[:, -1] == pytest.approx(front_wall(field.y, r["height"], r["weir"], r["alpha"]))
    assert field.velocity(0.5, 0.0)[1] == pytest.approx(1.0, rel=1e-3)


def test_streamline_leaves_at_the_weir_wall() -> None:
    r = REFERENCE
    field = stream_function(r["height"], r["weir"], r["alpha"])
    tau, x, y = trace(field, 0.65)
    assert x[0] == 0.65 and x[-1] == pytest.approx(1.0, abs=1e-3)
    assert y[-1] == pytest.approx(exit_height(0.65, r["height"], r["weir"], r["alpha"])) and tau > 0


def test_broken_streamlines_carry_nothing() -> None:
    assert list(carried(np.array([0.5, 2.0, 5.0]), 0.5, 0.0)) == [0.75, 0.0, 0.0]


@pytest.mark.parametrize("call, words", [
    (lambda: stream_function(0.3, 0.4, 0.3), "weir height"),
    (lambda: stream_function(0.6, 0.3, 1.0), "alpha"),
    (lambda: carried(0.5, -0.1, 0.0), "breakage rate"),
    (lambda: carried(0.5, 0.1, 1.5), "sigma"),
])
def test_bad_input_is_explained(call, words: str) -> None:
    with pytest.raises(ValueError, match=words):
        call()


def test_check_registered() -> None:
    checks = [c for c in registered() if c.id == "RG-14.1"]
    assert run_all(checks).set_index("id")["status"].to_dict() == {"RG-14.1": REFERENCE_STATUS}
