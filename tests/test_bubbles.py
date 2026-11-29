"""Bubble rise, collision and attachment (models/bubbles.py) against King Examples 9.1-9.3 with
the values of Prompt 21. The prompt prints its values to 3 or 4 figures; they are compared
within 0.5 %."""

import math

import numpy as np
import pytest

from models.bubbles import (CD_LARGE, EXAMPLE_9_1, EXAMPLE_9_2, EXAMPLE_9_3, attachment, bubble_load, collision,
                            detachment, diameter_ratio, drag_coefficient, induction_cdf, morton_number, phi_number,
                            rate_constant, rise_velocity, sliding_time)
from models.checks import EXPLAINED, PASS, registered, run_all

REL = 5e-3
LIQUID = EXAMPLE_9_1


def close(value: float, expected: float) -> bool:
    """True when `value` is within 0.5 % of the printed `expected` value."""
    return value == pytest.approx(expected, rel=REL)


def test_example_9_1_small_bubble() -> None:
    rise = rise_velocity(0.5e-3, **LIQUID)
    assert close(rise.phi, 1632.0) and close(rise.cd, 2.049) and close(rise.ub, 0.0565)
    assert rise.converged


def test_example_9_1_large_bubble() -> None:
    assert close(rise_velocity(12e-3, **LIQUID).ub, 0.240)


def test_example_9_1_two_mm_bubble() -> None:
    rise = rise_velocity(2e-3, **LIQUID)
    assert rise.cd == CD_LARGE and close(rise.ratio, 0.760) and close(rise.ub, 0.124)


def test_ratio_is_the_fixed_point_of_eq_9_50() -> None:
    rise = rise_velocity(2e-3, **LIQUID)
    assert abs(diameter_ratio(rise.ta) - rise.ratio) < 1e-9
    assert rise.re == pytest.approx(2e-3 * rise.ub * LIQUID["rho"] / LIQUID["mu"])
    assert rise.mo == pytest.approx(morton_number(**LIQUID))


def test_example_9_2_loaded_bubble() -> None:
    e = EXAMPLE_9_2
    load = bubble_load(e["n_particles"], e["size_m"], e["rho_particle"], e["d_be"], e["shape"])
    assert close(load, 573.0)
    rise = rise_velocity(e["d_be"], **LIQUID, load=load)
    assert close(rise.phi, 696.0) and close(rise.cd, 3.14) and close(rise.ub, 0.0298)


def test_drag_coefficient_switches_at_the_limit() -> None:
    assert drag_coefficient(1.14e4) == CD_LARGE
    assert drag_coefficient(1.0e3) > drag_coefficient(1.0e4) > CD_LARGE * 0.5


def test_example_9_3_collision() -> None:
    e = EXAMPLE_9_3
    col = collision(e["dp"] / 2, e["db"] / 2, e["ub"], LIQUID["rho"], LIQUID["mu"])
    assert close(col.re_b, 7.99) and close(col.alpha, 0.936) and close(col.ub_star, 0.0059)
    assert close(col.ec, 0.0946) and col.rp == pytest.approx(0.2)


def test_example_9_3_attachment_and_rate_constant() -> None:
    e = EXAMPLE_9_3
    capture = rate_constant(e["dp"], e["db"], e["ub"], e["vt"], e["gv"], e["tau_b"], e["mean"], e["variance"])
    att = capture.attachment
    assert close(att.theta_p, 0.167) and close(att.ts_max, 0.0285) and close(att.ea, 0.651)
    assert close(att.never, 0.2827) and close(capture.k, 0.657) and capture.ed == 0.0
    assert att.theta_l == pytest.approx(math.pi / 2 + att.theta_p)


def test_sliding_time_falls_to_zero_at_the_equator() -> None:
    e = EXAMPLE_9_3
    col = collision(e["dp"] / 2, e["db"] / 2, e["ub"], LIQUID["rho"], LIQUID["mu"])
    ts = sliding_time(np.linspace(0.0, math.pi / 2, 11), e["dp"] / 2, e["db"] / 2, col.ub_star, e["vt"])
    assert np.all(np.diff(ts) < 0) and ts[-1] == pytest.approx(0.0, abs=1e-12)


def test_induction_times_and_attachment_limits() -> None:
    assert induction_cdf(0.0, 0.1, 0.09) == 0.0 and induction_cdf(100.0, 0.1, 0.09) == pytest.approx(1.0)
    fast = attachment(50e-6, 250e-6, 0.0059, 0.022, 1e-6, 1e-12)
    assert fast.ea == pytest.approx(1.0, abs=1e-3) and fast.never == pytest.approx(0.0, abs=1e-6)


def test_detachment() -> None:
    assert detachment(100e-6) == 0.0
    assert detachment(100e-6, 400e-6) == pytest.approx(0.125)
    assert detachment(500e-6, 400e-6) == 1.0
    e = EXAMPLE_9_3
    args = (e["dp"], e["db"], e["ub"], e["vt"], e["gv"], e["tau_b"], e["mean"], e["variance"])
    assert rate_constant(*args, dp_max_m=400e-6).k == pytest.approx(0.875 * rate_constant(*args).k)


@pytest.mark.parametrize("call, words", [
    (lambda: rise_velocity(-1e-3, **LIQUID), "bubble diameter"),
    (lambda: phi_number(1e-3, 999.1, 0.001, load=1200.0), "bubble load"),
    (lambda: morton_number(999.1, 0.001, 0.0), "surface tension"),
    (lambda: collision(50e-6, 250e-6, 0.0, 999.1, 0.001), "rise velocity"),
    (lambda: induction_cdf(0.1, 0.1, -1.0), "variance"),
    (lambda: bubble_load(5, 1e-4, 7500.0, 5e-4, "disc"), "shape"),
])
def test_bad_input_is_explained(call, words: str) -> None:
    with pytest.raises(ValueError, match=words):
        call()


def test_checks_registered() -> None:
    ids = ("EX-9.1a", "EX-9.1b", "EX-9.2", "EX-9.3")
    results = run_all([c for c in registered() if c.id in ids]).set_index("id")["status"].to_dict()
    assert results == {"EX-9.1a": PASS, "EX-9.1b": EXPLAINED, "EX-9.2": EXPLAINED, "EX-9.3": PASS}
