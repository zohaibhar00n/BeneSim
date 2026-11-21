"""The flowsheet builder (models/builder.py), the unit library and the template specs:
the reference values of Prompt 13."""

import numpy as np
import pytest

from models.builder import (PRODUCT, build, empty_spec, from_json, layout, problems, solve_spec, stream_from_dict,
                            stream_to_dict, to_json)
from models.checks import registered, run_all
from models.flowsheet import FlowsheetResult
from models.sizes import SizeGrid, gates_gaudin_schuhmann, fractions_from_passing
from models.stream import ParticleType, Stream
from models.templates import FLOTATION_DEFAULTS, flotation_feed, solve_template, summary, template_spec
from models.unit_library import LIBRARY, checked_params, flotation_bank_unit

GRID = SizeGrid.root2(64000.0, 21)
REL = 0.002  # the flotation reference values hold within 0.2 %


def two_types() -> Stream:
    """100 t/h at 30 % solids of two particle types with rate classes and an assay."""
    passing = 100.0 * np.asarray(gates_gaudin_schuhmann(GRID.meshes, 64000.0, 0.6))
    types = [ParticleType("ore", 2.7, {"rate_classes": [[0.5, 1.0], [0.5, 0.0]], "Cu_pct": 1.0}),
             ParticleType("heavy", 4.5, {"rate_classes": [[1.0, 2.0]], "Cu_pct": 30.0})]
    return Stream.from_types(GRID, types, fractions_from_passing(passing), [0.8, 0.2], 100.0, 30.0)


def run_unit(type_key: str, feed: Stream) -> tuple[list[Stream], dict]:
    """Products and results of a library unit with its default parameters."""
    t = LIBRARY[type_key]
    out = t.function(feed, **checked_params(type_key))
    out = (out,) if isinstance(out, Stream) else tuple(out)
    details = out[-1] if isinstance(out[-1], dict) else {}
    products = [s for s in out if isinstance(s, Stream)]
    assert len(products) == len(t.ports)
    return products, details


@pytest.mark.parametrize("type_key", list(LIBRARY))
def test_every_library_unit_closes_its_mass_balance(type_key: str) -> None:
    feed = two_types()
    products, details = run_unit(type_key, feed)
    by_type = sum(p.type_tph for p in products)
    np.testing.assert_allclose(by_type, feed.type_tph, rtol=1e-9, atol=1e-9)
    water_in = feed.water_tph + details.get("water_added_tph", 0.0)
    assert sum(p.water_tph for p in products) == pytest.approx(water_in, rel=1e-9)
    if type_key not in ("jaw_crusher", "cone_crusher", "ball_mill"):  # these change sizes
        np.testing.assert_allclose(sum(p.solids for p in products), feed.solids, rtol=1e-9, atol=1e-9)


@pytest.fixture(scope="module")
def grinding() -> FlowsheetResult:
    """The grinding template, solved."""
    return solve_template("grinding")


def test_grinding_template_rebuilt_through_json_is_identical(grinding: FlowsheetResult) -> None:
    rebuilt = solve_spec(from_json(to_json(template_spec("grinding"))))
    assert rebuilt.passes == grinding.passes and rebuilt.tears == grinding.tears
    assert set(rebuilt.streams) == set(grinding.streams)
    for name, stream in grinding.streams.items():
        np.testing.assert_array_equal(rebuilt.streams[name].solids, stream.solids)
        assert rebuilt.streams[name].water_tph == stream.water_tph


def test_save_then_open_returns_the_same_flowsheet() -> None:
    for key in ("grinding", "crushing", "fig_10_1", "flotation_circuit"):
        spec = template_spec(key)
        assert from_json(to_json(spec)) == spec


def test_stream_round_trip() -> None:
    feed = two_types()
    back = stream_from_dict(stream_to_dict(feed))
    np.testing.assert_array_equal(back.solids, feed.solids)
    assert back.types == feed.types
    assert back.water_tph == feed.water_tph and back.grid == feed.grid


def test_fig_10_1_template_gives_the_prompt_8_flows() -> None:
    result = solve_template("fig_10_1")
    flows = {"mill product": 250.0, "classifier coarse": 150.0, "rougher feed": 100.0 / 0.77,
             "final tailing": 56.0 / 0.77, "final concentrate": 21.0 / 0.77}
    for name, value in flows.items():
        assert result.streams[name].solids_tph == pytest.approx(value, abs=1e-6)
    assert len(result.tears) == 2 and "rougher feed" in result.tears
    assert result.balance_error < 1e-9


@pytest.fixture(scope="module")
def flotation() -> tuple[FlowsheetResult, dict]:
    """The rougher-scavenger-cleaner circuit and its summary."""
    result = solve_template("flotation_circuit")
    return result, summary("flotation_circuit", result)


def test_flotation_circuit_reference(flotation: tuple[FlowsheetResult, dict]) -> None:
    result, values = flotation
    assert 9 <= result.passes <= 13  # "settles in about 11 passes" (12 here, tolerance 1e-10)
    assert values["product_tph"] == pytest.approx(8.429, rel=REL)
    assert values["grade_pct"] == pytest.approx(11.09, rel=REL)
    assert values["recovery_pct"] == pytest.approx(89.98, rel=REL)
    assert values["tailing_grade_pct"] == pytest.approx(0.1137, rel=REL)
    assert values["recycle_tph"] == pytest.approx(0.706, rel=REL)
    assert result.balance_error < 1e-9


def test_rougher_bank_alone_on_the_fresh_feed() -> None:
    feed = flotation_feed(100.0, 30.0)
    conc, _, _ = flotation_bank_unit(feed, **FLOTATION_DEFAULTS["rougher"])
    recovery = 100.0 * conc.solids_tph * conc.assay("Cu_pct") / (feed.solids_tph * feed.assay("Cu_pct"))
    assert recovery == pytest.approx(89.38, rel=REL)
    assert conc.assay("Cu_pct") == pytest.approx(11.89, rel=REL)


def test_a_flowsheet_with_an_unconnected_port_is_refused() -> None:
    spec = template_spec("crushing")
    spec["connections"] = [c for c in spec["connections"] if c["port"] != "undersize"]
    found = problems(spec)
    assert found == ["Port 'undersize' of unit 'screen' is not connected: connect it to a unit or make it a product."]
    with pytest.raises(ValueError, match="cannot be solved yet. Port 'undersize' of unit 'screen' is not connected"):
        build(spec)


def test_check_names_the_problems_in_plain_words() -> None:
    spec = template_spec("crushing")
    spec["units"].append({"name": "idle", "type": "pass_through", "params": {}})
    spec["units"].append({"name": "odd", "type": "mixer", "params": {}})
    spec["connections"].append({"from": "nowhere", "port": "product", "to": "screen", "name": ""})
    spec["connections"].append({"from": "idle", "port": "product", "to": "silo", "name": ""})
    found = problems(spec)
    assert "Unit 'odd': Unknown unit type 'mixer'; choose one of " + ", ".join(LIBRARY) + "." in found
    assert "A connection comes from unit 'nowhere', which does not exist." in found
    assert any("goes to 'silo', which is not a unit" in p for p in found)
    assert "Unit 'idle' has no feed: connect a stream or a feed to it." in found
    assert problems(empty_spec())[:2] == ["The flowsheet needs at least one feed.",
                                          "The flowsheet needs at least one unit."]


def test_bad_parameters_and_files_are_refused() -> None:
    spec = template_spec("fig_10_1")
    spec["units"][1]["params"]["fraction"] = 1.5
    assert problems(spec) == ["Unit 'classifier': Fraction to the first product (-) must lie between 0 and 1; "
                              "got 1.5."]
    with pytest.raises(ValueError, match="not valid JSON"):
        from_json("{units")
    with pytest.raises(ValueError, match="lists of feeds, units and connections"):
        from_json('{"units": []}')


def test_products_are_named_by_to() -> None:
    spec = template_spec("crushing")
    names = solve_spec(spec).products
    assert names == ["screen undersize"] and spec["connections"][-1]["to"] == PRODUCT + "screen undersize"


def test_layout_left_to_right_with_recycles_underneath() -> None:
    plant = build(template_spec("flotation_circuit"))
    lay = layout(plant)
    order = plant.structure().order
    xs = [lay.positions[u][0] for u in order]
    assert xs == sorted(xs) and len(set(xs)) == len(xs)
    for name in ("cleaner tailing", "scavenger concentrate"):  # the recycles
        assert all(y < 0 for _, y in lay.routes[name])
    assert set(plant.units) | set(plant.feeds) | set(plant.products) <= set(lay.positions)


def test_check_rg_7_3() -> None:
    check = next(c for c in registered() if c.id == "RG-7.3")
    assert check.expected == 89.98 and check.book_value is None and "illustrative" in check.note
    assert run_all([check])["status"].iloc[0] == "Reference"
