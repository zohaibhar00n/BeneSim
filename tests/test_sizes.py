"""Tests for models/sizes.py: size grid, passing and fractions, D50/D80 and the model fits."""

import math

import numpy as np
import pytest

from models.checks import REFERENCE, registered, run_all
from models.sizes import (MODELS, TABLE_2_1, SizeGrid, add_top_mesh, check_points, fit_all,
                          fit_model, fractions_from_passing, linear_coordinate, passing_from_fractions,
                          passing_from_retained, read_size_csv, retained_from_passing, size_at)


@pytest.fixture(scope="module")
def table_2_1() -> tuple[np.ndarray, np.ndarray]:
    """King Table 2.1: meshes in um and % passing."""
    return read_size_csv(TABLE_2_1)


@pytest.fixture(scope="module")
def ranked(table_2_1: tuple[np.ndarray, np.ndarray]) -> dict:
    """The four fits of Table 2.1 by model key, plus the ranking."""
    fits = fit_all(*table_2_1)
    return {"order": [f.model for f in fits], **{f.model: f for f in fits}}


# ---- Size grid -----------------------------------------------------------------------

def test_grid_classes_and_representative_sizes() -> None:
    grid = SizeGrid((1000.0, 500.0, 250.0))
    assert grid.n == 3
    np.testing.assert_allclose(grid.upper, [1000.0, 500.0, 250.0])
    np.testing.assert_allclose(grid.lower, [500.0, 250.0, 0.0])
    np.testing.assert_allclose(grid.rep, [math.sqrt(500_000), math.sqrt(125_000), 250 / math.sqrt(2)])


@pytest.mark.parametrize("meshes", [(500.0, 1000.0), (1000.0, 1000.0), (1000.0, 0.0), (1000.0, -5.0), ()])
def test_grid_rejects_bad_meshes(meshes: tuple[float, ...]) -> None:
    with pytest.raises(ValueError):
        SizeGrid(meshes)


def test_root2_series() -> None:
    grid = SizeGrid.root2(1000.0, 5)
    np.testing.assert_allclose(grid.meshes, [1000.0, 1000 / math.sqrt(2), 500.0, 500 / math.sqrt(2), 250.0])
    with pytest.raises(ValueError):
        SizeGrid.root2(1000.0, 0)


# ---- Passing and fractions -----------------------------------------------------------

def test_fractions_round_trip() -> None:
    passing = np.array([100.0, 93.3, 76.8, 55.0, 36.7, 23.5, 13.9, 7.1, 5.0])
    fractions = fractions_from_passing(passing)
    assert fractions.sum() == pytest.approx(1.0, abs=1e-12)
    np.testing.assert_allclose(fractions[:2], [0.067, 0.165], atol=1e-12)
    assert fractions[-1] == pytest.approx(0.05, abs=1e-12)
    np.testing.assert_allclose(passing_from_fractions(fractions), passing, atol=1e-12)


@pytest.mark.parametrize("passing", [[100.0, 80.0, 85.0], [100.0, 120.0, 50.0], [100.0, 50.0, -1.0],
                                     [99.5, 80.0, 50.0]])
def test_bad_passing_raises(passing: list[float]) -> None:
    with pytest.raises(ValueError):
        fractions_from_passing(passing)


def test_fractions_must_sum_to_one() -> None:
    with pytest.raises(ValueError):
        passing_from_fractions([0.5, 0.2])


def test_retained_and_passing_convert_both_ways(table_2_1: tuple[np.ndarray, np.ndarray]) -> None:
    _, passing = table_2_1
    retained, pan = retained_from_passing(passing)
    assert retained[0] == pytest.approx(0.5) and pan == pytest.approx(5.0)
    np.testing.assert_allclose(passing_from_retained(retained, pan), passing, atol=1e-12)
    np.testing.assert_allclose(passing_from_retained([0.0, 30.0, 50.0], 20.0), [100.0, 70.0, 20.0])


def test_check_points_sorts_and_rejects_duplicates() -> None:
    meshes, passing = check_points([100.0, 400.0, 200.0], [20.0, 90.0, 50.0])
    np.testing.assert_allclose(meshes, [400.0, 200.0, 100.0])
    np.testing.assert_allclose(passing, [90.0, 50.0, 20.0])
    with pytest.raises(ValueError):
        check_points([400.0, 400.0], [90.0, 50.0])


def test_add_top_mesh(table_2_1: tuple[np.ndarray, np.ndarray]) -> None:
    meshes, passing = add_top_mesh(*table_2_1)
    assert meshes[0] == pytest.approx(6800.0 * math.sqrt(2))
    assert passing[0] == 100.0 and meshes.size == 17
    same_meshes, _ = add_top_mesh([1000.0, 500.0], [100.0, 40.0])
    assert same_meshes.size == 2


# ---- Table 2.1: data, D50/D80 and fits ------------------------------------------------

def test_table_2_1_file(table_2_1: tuple[np.ndarray, np.ndarray]) -> None:
    meshes, passing = table_2_1
    assert TABLE_2_1.read_text(encoding="utf-8").startswith("#")
    assert meshes.size == 16
    assert meshes[0] == pytest.approx(6800.0) and meshes[-1] == pytest.approx(38.0)
    assert passing[0] == 99.5 and passing[-1] == 5.0


def test_read_size_csv_in_inches_and_other_columns(tmp_path) -> None:
    path = tmp_path / "sieves.csv"
    path.write_text("# test\nmesh_in,feed,oversize\n1.0,100,90\n0.5,40,10\n", encoding="utf-8")
    meshes, passing = read_size_csv(path, "oversize")
    np.testing.assert_allclose(meshes, [25400.0, 12700.0])
    np.testing.assert_allclose(passing, [90.0, 10.0])
    with pytest.raises(ValueError, match="column undersize"):
        read_size_csv(path, "undersize")


def test_d50_and_d80_from_data(table_2_1: tuple[np.ndarray, np.ndarray]) -> None:
    assert size_at(*table_2_1, 0.5) / 1000 == pytest.approx(0.718, rel=0.005)
    assert size_at(*table_2_1, 0.8) / 1000 == pytest.approx(1.886, rel=0.005)


def test_size_at_returns_a_data_point_exactly() -> None:
    assert size_at([1000.0, 500.0, 250.0], [100.0, 50.0, 20.0], 0.5) == pytest.approx(500.0)


def test_size_at_does_not_extrapolate(table_2_1: tuple[np.ndarray, np.ndarray]) -> None:
    with pytest.raises(ValueError):
        size_at(*table_2_1, 0.02)
    with pytest.raises(ValueError):
        size_at(*table_2_1, 1.5)


def test_rosin_rammler_reference(ranked: dict) -> None:
    fit = ranked["rosin_rammler"]
    assert fit.params["D632"] / 1000 == pytest.approx(1.074, rel=0.005)
    assert fit.params["lam"] == pytest.approx(0.840, rel=0.005)
    assert fit.max_error == pytest.approx(1.02, abs=0.005)


@pytest.mark.parametrize("model, size_mm, spread", [
    ("log_normal", 0.617, 1.399), ("logistic", 0.623, 1.204), ("ggs", 2.769, 0.560)])
def test_other_model_references(ranked: dict, model: str, size_mm: float, spread: float) -> None:
    size_name, spread_name = MODELS[model].params
    assert ranked[model].params[size_name] / 1000 == pytest.approx(size_mm, rel=0.01)
    assert ranked[model].params[spread_name] == pytest.approx(spread, rel=0.01)


def test_rosin_rammler_ranks_first(ranked: dict) -> None:
    assert ranked["order"][0] == "rosin_rammler"
    assert len(ranked["order"]) == 4


@pytest.mark.parametrize("model, params", [
    ("rosin_rammler", (1000.0, 0.9)), ("log_normal", (600.0, 1.2)), ("logistic", (650.0, 1.5)),
    ("ggs", (3000.0, 0.6))])
def test_model_data_fit_back_to_their_parameters(table_2_1: tuple[np.ndarray, np.ndarray], model: str,
                                                 params: tuple[float, float]) -> None:
    meshes, _ = table_2_1
    passing = 100 * MODELS[model].passing(meshes, *params)
    fit = fit_model(meshes, passing, model)
    np.testing.assert_allclose(list(fit.params.values()), params, rtol=1e-6)
    assert fit.sse < 1e-12


def test_fit_all_needs_three_points() -> None:
    with pytest.raises(ValueError):
        fit_all([1000.0, 500.0], [80.0, 40.0])


def test_unknown_model_raises(table_2_1: tuple[np.ndarray, np.ndarray]) -> None:
    with pytest.raises(ValueError):
        fit_model(*table_2_1, "weibull")


def test_linear_coordinate_is_straight_for_its_model() -> None:
    sizes = np.array([2000.0, 1000.0, 500.0, 250.0])
    y = linear_coordinate("rosin_rammler", 100 * MODELS["rosin_rammler"].passing(sizes, 800.0, 1.1))
    slopes = np.diff(y) / np.diff(np.log(sizes))
    np.testing.assert_allclose(slopes, 1.1)
    assert np.isnan(linear_coordinate("logistic", [0.0, 100.0])).all()


def test_check_t_2_1_registered_as_reference() -> None:
    check = next(c for c in registered() if c.id == "T-2.1")
    assert check.book_value is None and check.expected == 1.074 and check.unit == "mm"
    assert run_all([check]).loc[0, "status"] == REFERENCE
