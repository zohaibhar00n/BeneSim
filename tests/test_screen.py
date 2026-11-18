"""Tests for models/screen.py: the Karra vibrating screen model with King Example 10.1."""

import math

import numpy as np
import pytest

from models.screen import (TABLE_10_1, WET_RANGES, effective_aperture, factor_a, factor_b, factor_c,
                           factor_d, factor_e, factor_f, fraction_passing, near_size_factor, partition,
                           screen_karra, standard_open_area, woven_wire_open_area)
from models.sizes import SizeGrid, read_size_csv
from models.stream import ParticleType, Stream
from models.units import FOOT_M, INCH_MM, LB_FT3_KG_M3, SHORT_TON_T


def example_feed(percent_solids: float = 100.0) -> Stream:
    """King Example 10.1 feed: 99.4 short t/h, Table 10.1 on a grid of its nine meshes."""
    meshes, passing = read_size_csv(TABLE_10_1, "feed")
    return Stream.from_passing(SizeGrid(tuple(meshes)), passing, 99.4 * SHORT_TON_T,
                               percent_solids, 2.65)


def example_10_1(width_ft: float = 0.8, feed: Stream | None = None, **options):
    """Example 10.1: woven wire, 1.25 in aperture, 0.5 in wire, 20 degrees, 110 lb/ft3,
    top deck, 16 ft long, dry unless options say otherwise."""
    return screen_karra(feed or example_feed(), 1.25 * INCH_MM, 0.5 * INCH_MM, 20.0, 16 * FOOT_M,
                        width_ft * FOOT_M, 110 * LB_FT3_KG_M3, **options)


def short_tph(stream: Stream) -> float:
    """Solids of a stream in short t/h."""
    return stream.solids_tph / SHORT_TON_T


def test_example_10_1_simulator_width() -> None:
    oversize, undersize, r = example_10_1(0.8)
    assert r["hT"] == pytest.approx(29.07, rel=0.01)
    assert r["d50"] == pytest.approx(23.6, rel=0.01)
    assert short_tph(oversize) == pytest.approx(31.2, rel=0.01)
    assert short_tph(undersize) == pytest.approx(68.2, rel=0.01)
    assert r["AUF"] == pytest.approx(1.57, rel=0.01)


def test_example_10_1_matches_the_book_result() -> None:
    oversize, undersize, r = example_10_1(0.8)
    assert short_tph(oversize) == pytest.approx(31.3, rel=0.01)
    assert short_tph(undersize) == pytest.approx(68.1, rel=0.01)
    assert r["AUF"] == pytest.approx(1.58, rel=0.01)


def test_example_10_1_text_width() -> None:
    oversize, _, r = example_10_1(0.88)
    assert short_tph(oversize) == pytest.approx(30.6, rel=0.01)
    assert r["AUF"] == pytest.approx(1.44, rel=0.01)


def test_simulated_products_follow_table_10_1() -> None:
    oversize, undersize, _ = example_10_1(0.8)
    for column, stream in (("oversize", oversize), ("undersize", undersize)):
        meshes, measured = read_size_csv(TABLE_10_1, column)
        np.testing.assert_allclose(stream.grid.meshes, meshes)
        assert np.max(np.abs(stream.passing - measured)) <= 4.0, column


def test_results_hold_every_factor() -> None:
    feed = example_feed()
    _, _, r = example_10_1(feed=feed)
    for name in ("hT", "A", "B", "C", "D", "E", "F", "Gc", "K", "d50", "efficiency", "AUF"):
        assert math.isfinite(r[name]), name
    assert r["c"].shape == (feed.grid.n,)
    assert np.all(np.diff(r["c"]) <= 0)  # coarse classes go to the oversize
    assert r["Th"] == pytest.approx(r["A"] * r["B"] * r["C"] * r["D"] * r["E"] * r["F"] * r["Gc"]
                                    * r["area"])
    assert r["warnings"] == []


@pytest.mark.parametrize("width_ft, wet", [(0.8, False), (0.88, True), (3.0, True)])
def test_mass_balance(width_ft: float, wet: bool) -> None:
    feed = Stream.from_types(example_feed().grid, [ParticleType("coal", 1.4), ParticleType("shale", 2.4)],
                             example_feed().fractions, [0.7, 0.3], 90.0, 60.0)
    oversize, undersize, r = example_10_1(width_ft, feed=feed, wet=wet)
    np.testing.assert_allclose(oversize.solids + undersize.solids, feed.solids, rtol=0, atol=1e-9)
    assert oversize.water_tph + undersize.water_tph == pytest.approx(feed.water_tph, abs=1e-9)
    shares = oversize.solids / feed.solids  # the same split for both particle types
    np.testing.assert_allclose(shares[:, 0], shares[:, 1], atol=1e-12)
    np.testing.assert_allclose(shares[:, 0], r["c"], atol=1e-12)


def test_water_split_defaults_and_choice() -> None:
    feed = example_feed(percent_solids=80.0)
    over, under, _ = example_10_1(feed=feed, wet=True)
    assert under.water_tph == pytest.approx(feed.water_tph) and over.water_tph == 0.0
    over, under, _ = example_10_1(feed=feed)
    assert over.water_tph == pytest.approx(feed.water_tph) and under.water_tph == 0.0
    _, under, _ = example_10_1(feed=feed, water_to_undersize=0.25)
    assert under.water_tph == pytest.approx(0.25 * feed.water_tph)


def test_wet_factor_is_continuous_at_every_step() -> None:
    for t_limit, _, _ in WET_RANGES[:-1]:
        ht = t_limit / 1.26
        below, above = factor_e(ht * (1 - 1e-12), True), factor_e(ht * (1 + 1e-12), True)
        assert below == pytest.approx(above, abs=1e-9), t_limit


def test_wet_factor_values() -> None:
    assert factor_e(10.0, False) == 1.0
    assert factor_e(0.5 / 1.26, True) == 1.0
    assert factor_e(5.0 / 1.26, True) == pytest.approx(2.5)
    assert factor_e(40.0 / 1.26, True) == pytest.approx(1.15)


def test_factors() -> None:
    assert effective_aperture(31.75, 12.7, 20.0) == pytest.approx(44.45 * math.cos(math.radians(20)) - 12.7)
    assert effective_aperture(10.0, 2.0, 0.0) == pytest.approx(10.0)
    assert standard_open_area(10.0) == pytest.approx(58.5)
    assert woven_wire_open_area(3.0, 1.0) == pytest.approx(56.25)
    assert factor_a(60.0, 60.0, 0.0) == pytest.approx((0.34 * 60 + 14.41) * 100 / standard_open_area(60.0))
    assert factor_b(0.5) == pytest.approx(1.0) and factor_b(0.9) == pytest.approx(0.45)
    assert factor_c(0.2) == pytest.approx(0.94) and factor_c(0.9) == pytest.approx(3.0)
    assert factor_c(0.4) == pytest.approx(2.053 * 0.4**0.564)
    assert factor_c(0.7) == pytest.approx(3.35 * 0.7**1.37)
    assert factor_d(1) == pytest.approx(1.0) and factor_d(3) == pytest.approx(0.8)
    assert factor_f(1600.0) == 1.0
    assert near_size_factor(0.0) == 0.975


def test_partition_is_half_at_d50() -> None:
    assert partition(20.0, 20.0) == pytest.approx(1 - math.exp(-0.693))
    assert partition([1.0, 100.0], 20.0) == pytest.approx([0.0, 1.0], abs=1e-6)


def test_fraction_passing_is_linear_in_log_size() -> None:
    meshes, passing = [1000.0, 100.0], [100.0, 50.0]
    assert fraction_passing(meshes, passing, math.sqrt(1000 * 100)) == pytest.approx(0.75)
    assert fraction_passing(meshes, passing, 5000.0) == pytest.approx(1.0)
    assert fraction_passing(meshes, passing, 10.0) == pytest.approx(0.5)


def test_sizes_below_the_feed_data_warn() -> None:
    grid = SizeGrid((76200.0, 50800.0, 38100.0, 31750.0, 25400.0, 19050.0))
    feed = Stream.from_passing(grid, [100.0, 95.52, 88.58, 81.87, 72.73, 61.0], 90.0, 100.0, 2.65)
    *_, r = example_10_1(feed=feed)
    assert "0.5*hT" in r["warnings"][0]


@pytest.mark.parametrize("aperture", [0.0, -1.0])
def test_aperture_of_zero_or_less_raises(aperture: float) -> None:
    with pytest.raises(ValueError, match="Aperture"):
        screen_karra(example_feed(), aperture, 12.7, 20.0, 4.0, 1.0, 1700.0)


@pytest.mark.parametrize("args, match", [
    ((31.75, 12.7, 85.0, 4.0, 1.0, 1700.0), "effective aperture"),
    ((0.5, 0.0, 0.0, 4.0, 1.0, 1700.0), "too small"),
    ((31.75, 12.7, 20.0, 0.0, 1.0, 1700.0), "length"),
    ((31.75, 12.7, 20.0, 4.0, 1.0, -5.0), "Bulk density"),
])
def test_bad_inputs_raise(args: tuple, match: str) -> None:
    with pytest.raises(ValueError, match=match):
        screen_karra(example_feed(), *args)


def test_feed_without_fines_raises() -> None:
    coarse = Stream.from_passing(SizeGrid((76200.0, 50800.0)), [100.0, 0.0], 90.0, 100.0, 2.65)
    with pytest.raises(ValueError, match="no material finer"):
        example_10_1(feed=coarse)


def test_bad_deck_and_water_raise() -> None:
    with pytest.raises(ValueError, match="Deck"):
        example_10_1(deck=0)
    with pytest.raises(ValueError, match="Water to undersize"):
        example_10_1(water_to_undersize=1.5)
