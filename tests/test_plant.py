"""Plant dashboard numbers (models/plant.py) on the Flowsheet studio templates."""

import math

import numpy as np
import pytest

from models.mill import FIG_10_12, ball_mill
from models.plant import (WATER_COLUMN, WATER_NODE, assay_names, basis_value, component_tph, plant_kpis,
                          sankey_bases, sankey_data, stream_summary, unit_power, water_balance)
from models.sizes import SizeGrid
from models.stream import Stream
from models.templates import GRINDING_FEED_PASSING, GRINDING_MESHES_UM, TEMPLATES, flotation_feed

TOL = 1e-10


def solved(key: str):
    """The plant and result of template `key` with its defaults."""
    plant, _ = TEMPLATES[key].build(None)
    return plant, plant.solve(tol=TOL)


@pytest.fixture(scope="module")
def grinding():
    """The grinding circuit template, solved once for the module."""
    return solved("grinding")


def test_grinding_kpis(grinding) -> None:
    plant, result = grinding
    kpis = plant_kpis(plant, result)
    assert kpis["fresh_feed_tph"] == pytest.approx(163.2)
    assert kpis["power_kw"] == pytest.approx(616.0)
    assert kpis["specific_energy_kwh_t"] == pytest.approx(3.775, rel=1e-3)  # 616 kW / 163.2 t/h
    (tear, load), = kpis["circulating_load_pct"].items()
    assert tear == "cyclone underflow"
    assert load == pytest.approx(238.4, rel=0.01)
    assert set(kpis["products_tph"]) == {"cyclone overflow"}
    assert kpis["products_tph"]["cyclone overflow"] == pytest.approx(163.2, rel=1e-6)
    assert kpis["balance_error"] < 1e-9 and "grade_pct" not in kpis


def test_grinding_water_balance(grinding) -> None:
    _, result = grinding
    table = water_balance(result).set_index("Item")[WATER_COLUMN]
    assert table["Feed: fresh feed"] == pytest.approx(40.8, rel=0.005)
    assert table["Water added: sump"] == pytest.approx(176.8, rel=0.005)
    assert table["Water in"] == pytest.approx(217.6, rel=0.005)
    assert abs(table["Water in"] - table["Water out"]) / table["Water in"] < 1e-6
    assert table["Product: cyclone overflow"] == pytest.approx(table["Water out"])


def test_unit_power_and_ball_mill_results(grinding) -> None:
    _, result = grinding
    assert unit_power(result) == {"ball mill": pytest.approx(616.0)}
    assert unit_power(solved("crushing")[1]) == {}


def test_ball_mill_reports_its_power() -> None:
    feed = Stream.from_passing(SizeGrid(GRINDING_MESHES_UM), GRINDING_FEED_PASSING, 100.0, 70.0, 3.5)
    params = {**FIG_10_12, "mixers": 1}
    product, details = ball_mill(feed, **params)
    assert details["net_power_kw"] == pytest.approx(616.0)
    assert product.solids_tph == pytest.approx(100.0) and product.water_tph == pytest.approx(feed.water_tph)


def test_flotation_kpis() -> None:
    plant, result = solved("flotation_circuit")
    kpis = plant_kpis(plant, result, assay="Cu_pct", product="final concentrate")
    assert kpis["recovery_pct"] == pytest.approx(89.98, rel=0.002)
    assert kpis["grade_pct"] == pytest.approx(11.09, rel=0.002)
    assert math.isnan(kpis["specific_energy_kwh_t"]) and kpis["power_kw"] == 0.0


def test_kpis_refuse_an_unknown_product(grinding) -> None:
    plant, result = grinding
    with pytest.raises(ValueError, match="not a plant product"):
        plant_kpis(plant, result, "Cu_pct", "tailing")


def test_stream_summary_water() -> None:
    stream = Stream.from_passing(SizeGrid(GRINDING_MESHES_UM), GRINDING_FEED_PASSING, 418.0, 66.9, 3.5)
    summary = stream_summary(stream)
    assert summary["water_tph"] == pytest.approx(206.8, rel=1e-3)
    assert summary["pulp_tph"] == pytest.approx(418.0 + summary["water_tph"])
    assert summary["percent_solids"] == pytest.approx(66.9)
    assert summary["pulp_density_t_m3"] == pytest.approx(stream.pulp_density_t_m3)
    assert summary["volume_m3_h"] == pytest.approx(418.0 / 3.5 + summary["water_tph"])
    assert summary["d50_um"] < summary["d80_um"] and summary["assays"] == {}


def test_stream_summary_of_water_only_and_assays() -> None:
    feed = flotation_feed(100.0, 30.0)
    summary = stream_summary(feed)
    assert summary["assays"]["Cu_pct"] == pytest.approx(0.03 * 34.63)
    assert math.isnan(summary["d80_um"])  # one size class
    water = Stream(feed.grid, feed.types, np.zeros_like(feed.solids), 5.0)
    empty = stream_summary(water)
    assert empty["pulp_density_t_m3"] == 1.0 and empty["percent_solids"] == 0.0
    assert math.isnan(empty["assays"]["Cu_pct"])


def test_component_and_bases() -> None:
    feed = flotation_feed(100.0, 30.0)
    assert assay_names(feed) == ["Cu_pct"]
    assert component_tph(feed, "Cu_pct") == pytest.approx(3.0 * 34.63 / 100.0)
    assert basis_value(feed, "assay:Cu_pct") == pytest.approx(component_tph(feed, "Cu_pct"))
    with pytest.raises(ValueError, match="Sankey basis"):
        basis_value(feed, "volume")
    with pytest.raises(ValueError, match="not a number"):
        component_tph(feed, "rate_classes")


def unit_balances(data: dict) -> list[tuple[float, float]]:
    """(in, out) of every unit node of a Sankey."""
    pairs = []
    for i, node in enumerate(data["nodes"]):
        if node["kind"] == "unit":
            pairs.append((sum(l["value"] for l in data["links"] if l["target"] == i),
                          sum(l["value"] for l in data["links"] if l["source"] == i)))
    return pairs


@pytest.mark.parametrize("key", list(TEMPLATES))
def test_sankey_balances(key: str) -> None:
    plant, result = solved(key)
    for basis in sankey_bases(result):
        data = sankey_data(plant, result, basis)
        for flow_in, flow_out in unit_balances(data):
            assert abs(flow_in - flow_out) <= 1e-9 * max(flow_in, flow_out, 1e-300)
    water = sankey_data(plant, result, "water")
    has_water_node = any(n["name"] == WATER_NODE for n in water["nodes"])
    assert has_water_node == (key in ("grinding", "attock_placer"))  # the templates whose sump adds water (P30)


def test_sankey_nodes_and_kinds(grinding) -> None:
    plant, result = grinding
    data = sankey_data(plant, result, "solids")
    assert [(n["name"], n["kind"]) for n in data["nodes"]] == [
        ("fresh feed", "feed"), ("sump", "unit"), ("cyclones", "unit"), ("ball mill", "unit"),
        ("cyclone overflow", "product")]
    kinds = {l["stream"]: l["kind"] for l in data["links"]}
    assert kinds == {"fresh feed": "feed", "cyclone underflow": "recycle", "mill discharge": "internal",
                     "cyclone feed": "internal", "cyclone overflow": "product"}
    water = sankey_data(plant, result, "water")
    assert water["links"][-1]["kind"] == "water" and water["links"][-1]["value"] == pytest.approx(176.8, rel=0.005)


def test_flotation_recycles_into_a_torn_mixed_feed() -> None:
    plant, result = solved("flotation_circuit")
    assert result.tears == ["rougher feed"]
    kinds = {l["stream"]: l["kind"] for l in sankey_data(plant, result, "assay:Cu_pct")["links"]}
    assert kinds["cleaner tailing"] == kinds["scavenger concentrate"] == "recycle"
    assert kinds["rougher concentrate"] == "internal"
