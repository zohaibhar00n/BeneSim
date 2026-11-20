"""Tests for models/dense_medium.py: washability and dense-medium partition curves with
the coal of King Table 10.6."""

import numpy as np
import pandas as pd
import pytest
from scipy.optimize import brentq

from models.dense_medium import (FORMS, composite_washability, cut_density_for_ash,
                                 cut_points_by_size, density_labels, ideal_partition, lam_for,
                                 load_table_10_6, partition, separate, short_circuit, size_labels,
                                 washability_curves, yield_at_ash)

COAL = load_table_10_6()
WEIGHTS = COAL.sizes["weight_pct"].to_numpy()
SG_REP = COAL.densities["sg_rep"].to_numpy()
ASH = COAL.densities["ash_pct"].to_numpy()
DATA = (COAL.washability, WEIGHTS, COAL.rep_sizes_mm, SG_REP, ASH)
COMPOSITE = composite_washability(WEIGHTS, COAL.washability)
CURVES = washability_curves(COMPOSITE, ASH)


def floats_at(sg_float: float) -> pd.Series:
    """The cumulative floats row whose upper density limit is `sg_float`."""
    return CURVES[COAL.densities["sg_float"].to_numpy() == sg_float].iloc[0]


def test_book_data_shapes() -> None:
    assert COAL.washability.shape == (10, 7)
    assert np.allclose(COAL.washability.sum(axis=0), 100.0, atol=0.02)
    assert WEIGHTS.sum() == pytest.approx(100.0)
    assert size_labels(COAL.sizes)[0] == "+1.5 in" and size_labels(COAL.sizes)[-1] == "-200 mesh"
    assert density_labels(COAL.densities)[:2] == ["-1.30", "1.30-1.35"]
    assert density_labels(COAL.densities)[-1] == "+2.17"


def test_composite_washability() -> None:
    expected = [45.53, 25.75, 6.76, 3.49, 1.91, 3.54, 2.49, 1.77, 4.10, 4.66]
    assert COMPOSITE == pytest.approx(expected, abs=0.01)


def test_whole_coal_ash() -> None:
    assert COMPOSITE @ ASH / 100.0 == pytest.approx(13.58, abs=0.01)
    assert WEIGHTS @ COAL.sizes["ash_pct"].to_numpy() / 100.0 == pytest.approx(13.59, abs=0.01)
    assert CURVES["floats_ash"].iloc[-1] == pytest.approx(13.58, abs=0.01)
    assert CURVES["sinks_ash"].iloc[0] == pytest.approx(13.58, abs=0.01)


def test_cumulative_floats() -> None:
    at_140, at_150 = floats_at(1.40), floats_at(1.50)
    assert (at_140["floats_yield"], at_140["floats_ash"]) == pytest.approx((78.04, 4.64), abs=0.01)
    assert (at_150["floats_yield"], at_150["floats_ash"]) == pytest.approx((83.43, 5.53), abs=0.01)


def test_cumulative_sinks_from_the_heavy_end() -> None:
    assert CURVES["sinks_yield"].iloc[0] == pytest.approx(100.0)
    assert CURVES["sinks_yield"].iloc[-1] == pytest.approx(COMPOSITE[-1])
    assert CURVES["sinks_ash"].iloc[-1] == pytest.approx(ASH[-1])
    # floats up to fraction n and sinks from fraction n + 1 make up the whole coal
    assert (CURVES["floats_yield"].iloc[:-1].to_numpy() + CURVES["sinks_yield"].iloc[1:].to_numpy()
            == pytest.approx(100.0))


def test_yield_at_ash_interpolates_the_floats_points() -> None:
    at_140, at_150 = floats_at(1.40), floats_at(1.50)
    assert yield_at_ash(CURVES, at_140["floats_ash"]) == pytest.approx(at_140["floats_yield"])
    middle = (at_140["floats_ash"] + floats_at(1.45)["floats_ash"]) / 2.0
    assert yield_at_ash(CURVES, middle) == pytest.approx(
        (at_140["floats_yield"] + floats_at(1.45)["floats_yield"]) / 2.0)
    assert yield_at_ash(CURVES, at_150["floats_ash"]) == pytest.approx(83.43, abs=0.01)
    with pytest.raises(ValueError, match="ash"):
        yield_at_ash(CURVES, 2.0)


@pytest.mark.parametrize("form", FORMS)
def test_every_form_cuts_at_half(form: int) -> None:
    assert float(partition(1.0, form, 0.02)) == pytest.approx(0.5, abs=1e-12)
    rc = partition([0.9, 0.99, 1.01, 1.1], form, 0.02)
    assert np.all(np.diff(rc) < 0)  # less goes to floats as the density rises


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize("ic", [0.01, 0.02, 0.1])
def test_ic_read_back_from_each_curve(form: int, ic: float) -> None:
    def x_at(rc: float) -> float:
        return brentq(lambda x: float(partition(x, form, ic)) - rc, 0.2, 5.0, xtol=1e-14)

    epm_over_rho50 = (x_at(0.25) - x_at(0.75)) / 2.0  # Eq. 7.8 with rho50 = 1
    assert epm_over_rho50 == pytest.approx(ic, rel=1e-3)


def test_lambda_for_ic_0_02() -> None:
    expected = [33.70, 33.70, 54.95, 54.95, 39.22, 39.43, 54.93, 50.00, 27.48]
    assert [lam_for(form, 0.02, n=2) for form in FORMS] == pytest.approx(expected, abs=0.01)


def test_sharp_cut_reproduces_washability() -> None:
    result = separate(*DATA, rho50=1.40, Ic=1e-4, form=3)
    assert (result["floats_yield"], result["floats_ash"]) == pytest.approx((78.04, 4.64), abs=0.01)


@pytest.mark.parametrize("form, alpha, yield_pct, ash_pct", [
    (3, 0.0, 83.04, 5.53), (1, 0.0, 83.17, 5.53), (4, 0.0, 83.11, 5.54), (3, 0.05, 78.89, 5.53)])
def test_reference_separation(form: int, alpha: float, yield_pct: float, ash_pct: float) -> None:
    result = separate(*DATA, rho50=1.50, Ic=0.02, form=form, alpha=alpha)
    assert (result["floats_yield"], result["floats_ash"]) == pytest.approx((yield_pct, ash_pct), abs=0.01)
    assert result["floats_yield"] + result["sinks_yield"] == pytest.approx(100.0)


def test_reference_separation_reject_ash_and_organic_efficiency() -> None:
    result = separate(*DATA, rho50=1.50, Ic=0.02, form=3)
    assert result["sinks_ash"] == pytest.approx(52.98, abs=0.01)
    assert result["organic_efficiency"] == pytest.approx(99.54, abs=0.01)
    assert (result["ideal_yield"], result["ideal_ash"]) == pytest.approx((83.43, 5.53), abs=0.01)
    feed_ash = (result["floats_yield"] * result["floats_ash"]
                + result["sinks_yield"] * result["sinks_ash"]) / 100.0
    assert feed_ash == pytest.approx(13.58, abs=0.01)


def test_tables_by_size_and_density_add_up() -> None:
    result = separate(*DATA, rho50=1.50, Ic=0.02, form=3)
    by_size, by_density = result["by_size"], result["by_density"]
    assert by_size["feed_pct"].to_numpy() == pytest.approx(WEIGHTS)
    assert by_size["floats_pct"].sum() == pytest.approx(result["floats_yield"])
    assert by_density["feed_pct"].to_numpy() == pytest.approx(COMPOSITE)
    assert (by_density["floats_pct"] + by_density["sinks_pct"]).to_numpy() == pytest.approx(COMPOSITE)


def test_size_effect() -> None:
    ratios, d_mean = cut_points_by_size(1.0, WEIGHTS, COAL.rep_sizes_mm, "dense-medium cyclone")
    assert d_mean == pytest.approx(17.84, abs=0.01)
    assert ratios == pytest.approx([0.9808, 0.9888, 1.0096, 1.0606, 1.0773, 1.0790, 1.0795], abs=1e-4)
    result = separate(*DATA, rho50=1.50, Ic=0.02, form=3, size_unit="dense-medium cyclone")
    assert (result["floats_yield"], result["floats_ash"]) == pytest.approx((83.95, 5.77), abs=0.01)
    assert result["rho50_by_size"] == pytest.approx(1.5 * ratios)


def test_cut_density_for_6_percent_ash() -> None:
    rho50 = cut_density_for_ash(6.00, *DATA, Ic=0.02, form=3)
    assert rho50 == pytest.approx(1.548, abs=5e-4)
    result = separate(*DATA, rho50=rho50, Ic=0.02, form=3)
    assert result["floats_ash"] == pytest.approx(6.00, abs=1e-6)
    assert result["floats_yield"] == pytest.approx(85.02, abs=0.01)


def test_ideal_partition_and_short_circuits() -> None:
    assert ideal_partition([0.9, 1.0, 1.1]).tolist() == [1.0, 0.5, 0.0]
    assert short_circuit([0.0, 1.0], alpha=0.05, beta=0.02).tolist() == pytest.approx([0.02, 0.95])


@pytest.mark.parametrize("call, message", [
    (lambda: partition(1.0, 10, 0.02), "form must be 1 to 9"),
    (lambda: partition(1.0, 3, 0.0), "Ic must be above 0"),
    (lambda: lam_for(9, 0.8), "Ic is too large"),
    (lambda: short_circuit(0.5, alpha=0.6, beta=0.5), "add up to 1 or less"),
    (lambda: cut_points_by_size(1.5, WEIGHTS, COAL.rep_sizes_mm, "jig"), "separator must be one of"),
    (lambda: separate(*DATA, rho50=0.0, Ic=0.02, form=3), "cut density"),
    (lambda: composite_washability(WEIGHTS[:3], COAL.washability), "one column per size fraction"),
    (lambda: washability_curves([50.0, 50.0], [2.0]), "one value for each density fraction"),
    (lambda: cut_density_for_ash(1.0, *DATA, Ic=0.02, form=3), "No cut density"),
])
def test_bad_input_raises_a_plain_error(call, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        call()
