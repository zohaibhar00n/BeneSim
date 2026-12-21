"""Tests of models/mineral_feed.py (Prompt 29): mineral feeds and the Attock placer sand data."""

import numpy as np
import pandas as pd
import pytest

from models.mineral_feed import (DESIGN_SOLIDS_TPH, FE_IN_FE2O3, Mineral, attock_feed, class_shares, mineral_feed,
                                 read_minerals, read_sieve, read_xrf, shares_pct, shares_table, sinkfloat_shares)
from models.sizes import SizeGrid

MINERALS = [Mineral("gangue", 2.65, 0.0, "%"), Mineral("heavy", 4.0, 1.0, "%"), Mineral("gold", 19.3, 2.0, "g/t")]


def test_sieve_adds_a_top_mesh_and_scales_to_one() -> None:
    grid, fractions = read_sieve()
    assert grid.n == 13 and grid.meshes[0] == pytest.approx(1000.0 * np.sqrt(2.0)) and grid.meshes[-1] == 75.0
    assert fractions.sum() == pytest.approx(1.0)
    assert fractions[0] == pytest.approx(12.72 / 100.02) and fractions[-1] == pytest.approx(8.28 / 100.02)


def test_shares_in_percent_and_g_per_t() -> None:
    shares = shares_pct(MINERALS)
    assert shares["heavy"] == 1.0 and shares["gold"] == pytest.approx(2.0e-4)
    assert shares["gangue"] == pytest.approx(100.0 - 1.0 - 2.0e-4)


def test_xrf_shares_take_the_whole_oxide_and_the_fe_left() -> None:
    minerals, xrf = read_minerals(), read_xrf()
    by_name = {m.name: m for m in minerals}
    shares = shares_pct(minerals, xrf)
    assert shares["ilmenite"] == pytest.approx(100.0 * xrf["TiO2"] / by_name["ilmenite"].props["TiO2_pct"])
    assert shares["zircon"] == pytest.approx(100.0 * xrf["ZrO2"] / by_name["zircon"].props["ZrO2_pct"])
    fe_left = xrf["Fe2O3"] * FE_IN_FE2O3 - sum(shares[n] * by_name[n].props["Fe_pct"] / 100.0
                                               for n in ("ilmenite", "garnet"))
    assert shares["magnetite"] == pytest.approx(100.0 * fe_left / by_name["magnetite"].props["Fe_pct"])
    assert sum(shares.values()) == pytest.approx(100.0)


def test_attock_feed_is_the_design_feed() -> None:
    feed = attock_feed()
    assert feed.solids_tph == pytest.approx(DESIGN_SOLIDS_TPH) and feed.percent_solids == pytest.approx(20.0)
    assert feed.type_names[0] == "quartz and feldspar" and "gold" in feed.type_names
    gold = feed.type_tph[feed.type_names.index("gold")]
    assert 1e6 * gold / feed.solids_tph == pytest.approx(0.5)  # 0.5 g/t
    assert feed.types[feed.type_names.index("magnetite")].props["chi"] == pytest.approx(5.79e-4)


def test_by_size_shares_and_gangue_rest() -> None:
    grid = SizeGrid((1000.0, 500.0, 250.0))
    by_size = pd.DataFrame({"heavy": [0.5, 1.0, 3.0]})
    table = class_shares(MINERALS, grid.n, by_size=by_size)
    assert np.allclose(table.sum(axis=1), 1.0)
    assert np.allclose(table[:, 1], [0.005, 0.01, 0.03]) and np.allclose(table[:, 2], 2.0e-6)
    feed = mineral_feed(grid, [0.2, 0.5, 0.3], MINERALS, 10.0, 25.0, by_size=by_size)
    assert feed.type_tph[1] == pytest.approx(10.0 * (0.2 * 0.005 + 0.5 * 0.01 + 0.3 * 0.03))


def test_sinkfloat_gives_magnetite_and_other_heavies() -> None:
    minerals = [Mineral("quartz", 2.65, 0.0, "%"), Mineral("other heavies", 3.2, 0.0, "%"),
                Mineral("magnetite", 5.18, 0.0, "%"), Mineral("zircon", 4.68, 0.1, "%")]
    table = pd.DataFrame({"mass_g": [100.0, 50.0], "floats_g": [95.0, 49.0], "sinks_g": [5.0, 1.0],
                          "magnetic_sinks_g": [1.0, 0.2]})
    shares = sinkfloat_shares(table, minerals)
    assert np.allclose(shares["magnetite"], [1.0, 0.4])
    assert np.allclose(shares["other heavies"], [5.0 - 1.0 - 0.1, 2.0 - 0.4 - 0.1])
    feed = class_shares(minerals, 2, by_size=shares)
    assert np.allclose(feed[:, 0], [0.95, 0.98])


def test_sinkfloat_without_magnet_puts_all_sinks_in_other_heavies() -> None:
    minerals = [Mineral("quartz", 2.65, 0.0, "%"), Mineral("other heavies", 3.2, 0.0, "%")]
    table = pd.DataFrame({"mass_g": [10.0], "floats_g": [9.0], "sinks_g": [1.0]})
    assert sinkfloat_shares(table, minerals)["other heavies"].tolist() == pytest.approx([10.0])


def test_shares_table_lists_every_mineral() -> None:
    table = shares_table(read_minerals(), read_xrf())
    assert table["Share (%)"].sum() == pytest.approx(100.0)
    assert set(table["Status"]) <= {"rest", "data", "upper bound", "placeholder"}


@pytest.mark.parametrize("minerals, message", [
    ([Mineral("gangue", 2.65, 0.0, "%")], "at least one more"),
    ([Mineral("a", 2.65, 0.0, "%"), Mineral("a", 3.0, 1.0, "%")], "own name"),
    ([Mineral("a", 2.65, 0.0, "%"), Mineral("b", 3.0, 1.0, "ppm")], "one of"),
    ([Mineral("a", 2.65, 0.0, "%"), Mineral("b", 3.0, 120.0, "%")], "above 100"),
    ([Mineral("a", 2.65, 0.0, "%"), Mineral("b", 3.0, 0.0, "xrf", {"TiO2_pct": 50.0})], "no XRF"),
])
def test_bad_mineral_lists(minerals: list[Mineral], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        shares_pct(minerals)


def test_fe_left_cannot_be_negative() -> None:
    minerals = [Mineral("a", 2.65, 0.0, "%"), Mineral("b", 3.0, 5.0, "%", {"Fe_pct": 30.0}),
                Mineral("magnetite", 5.18, 0.0, "xrf", {"Fe_pct": 72.36})]
    with pytest.raises(ValueError, match="nothing is left"):
        shares_pct(minerals, {"Fe2O3": 0.5})


def test_bad_sinkfloat_tables() -> None:
    minerals = [Mineral("quartz", 2.65, 0.0, "%"), Mineral("other heavies", 3.2, 0.0, "%")]
    with pytest.raises(ValueError, match="floats plus sinks"):
        sinkfloat_shares(pd.DataFrame({"mass_g": [10.0], "floats_g": [5.0], "sinks_g": [1.0]}), minerals)
    with pytest.raises(ValueError, match="Fill the column"):
        sinkfloat_shares(pd.DataFrame({"mass_g": [10.0], "floats_g": [None], "sinks_g": [1.0]}), minerals)
    with pytest.raises(ValueError, match="one row for each"):
        class_shares(minerals, 3, by_size=pd.DataFrame({"other heavies": [1.0]}))
