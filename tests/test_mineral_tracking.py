"""Mineral tracking (models/mineral_tracking.py) on a rougher-cleaner spiral circuit whose cleaner
tailing returns to the rougher."""

import numpy as np
import pytest

from models.builder import PRODUCT, build, empty_spec, stream_to_dict
from models.flowsheet import FlowsheetResult
from models.mineral_tracking import (GPT_PER_FRACTION, fresh_feed_tph, mineral_balance, mineral_table,
                                     product_table, stream_kind)
from models.sizes import SizeGrid
from models.stream import ParticleType, Stream

GRID = SizeGrid((1000.0, 500.0, 250.0, 125.0))
MINERALS = ("heavy", "gold")


def feed() -> Stream:
    """40 t/h at 20 % solids: light 2.65, heavy 5.0 and a trace of gold 19.3 t/m3 (2 g/t)."""
    types = [ParticleType("light", 2.65), ParticleType("heavy", 5.0), ParticleType("gold", 19.3)]
    return Stream.from_types(GRID, types, [0.1, 0.3, 0.4, 0.2], [0.989998, 0.01, 2e-6], 40.0, 20.0)


def circuit():
    """Rougher and cleaner spirals (ρ50 3.0 and 3.5 t/m3, Ic 0.1); the cleaner tailing goes back
    to the rougher. Returns (plant, result)."""
    spec = empty_spec("Spiral test circuit")
    spec["feeds"] = [{"name": "fresh feed", "to": "rougher", "stream": stream_to_dict(feed())}]
    spec["units"] = [{"name": "rougher", "type": "spiral", "params": {"rho50": 3.0, "Ic": 0.1}},
                     {"name": "cleaner", "type": "spiral", "params": {"rho50": 3.5, "Ic": 0.1}}]
    spec["connections"] = [
        {"from": "rougher", "port": "concentrate", "to": "cleaner", "name": "rougher concentrate"},
        {"from": "rougher", "port": "tailing", "to": PRODUCT + "tailing"},
        {"from": "cleaner", "port": "concentrate", "to": PRODUCT + "concentrate"},
        {"from": "cleaner", "port": "tailing", "to": "rougher", "name": "cleaner tailing"}]
    plant = build(spec)
    return plant, plant.solve(tol=1e-12, max_passes=2000)


@pytest.fixture(scope="module")
def solved():
    """The solved circuit."""
    return circuit()


def test_recoveries_and_mass_pulls_of_the_products_add_up(solved) -> None:
    plant, result = solved
    products = product_table(plant, result, MINERALS, gpt=("gold",))
    assert sorted(products["Stream"]) == ["concentrate", "tailing"]
    assert products["Mass pull (%)"].sum() == pytest.approx(100.0, abs=1e-6)
    for mineral in MINERALS:
        assert products[f"{mineral} recovery (%)"].sum() == pytest.approx(100.0, abs=1e-6)
    concentrate = products.set_index("Stream").loc["concentrate"]
    assert concentrate["gold recovery (%)"] > 99.0 and concentrate["heavy recovery (%)"] > 50.0


def test_grades_in_percent_and_in_grams_per_tonne(solved) -> None:
    plant, result = solved
    table = mineral_table(plant, result, MINERALS, gpt=("gold",)).set_index("Stream")
    feed_row = table.loc["fresh feed"]
    assert feed_row["gold grade (g/t)"] == pytest.approx(2.0, rel=1e-6)
    assert feed_row["heavy grade (%)"] == pytest.approx(1.0, rel=1e-6)
    assert feed_row["Mass pull (%)"] == pytest.approx(100.0) and feed_row["Solids (%)"] == pytest.approx(20.0)
    conc = result.streams["concentrate"]
    assert table.loc["concentrate", "gold grade (g/t)"] == pytest.approx(
        GPT_PER_FRACTION * conc.type_tph[2] / conc.solids_tph)
    assert "gold grade (%)" not in table.columns


def test_every_mineral_balances_around_every_unit(solved) -> None:
    plant, result = solved
    balance = mineral_balance(plant, result, ("light", *MINERALS))
    assert len(balance) == 2 * 3 and set(balance["Unit"]) == {"rougher", "cleaner"}
    assert balance["Error (%)"].max() < 1e-6


def test_stream_kinds(solved) -> None:
    plant, result = solved
    kinds = {name: stream_kind(plant, result, name) for name in result.streams}
    assert kinds["fresh feed"] == "Feed" and kinds["concentrate"] == "Product"
    assert kinds["cleaner tailing"] == "Recycle" and kinds["rougher feed"] in ("Recycle", "Mixed feed")
    np.testing.assert_allclose(fresh_feed_tph(result), feed().type_tph)


def test_unknown_mineral(solved) -> None:
    plant, result = solved
    with pytest.raises(ValueError, match="carries no particle type silver; its types are light, heavy, gold"):
        mineral_table(plant, result, ("silver",))
    with pytest.raises(ValueError, match="no particle type silver"):
        mineral_balance(plant, result, ("silver",))
