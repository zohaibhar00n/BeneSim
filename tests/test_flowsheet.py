"""Flowsheet engine (models/flowsheet.py): King Fig. 10.1 with simple units, and the rules."""

import numpy as np
import pytest

from models.flowsheet import Flowsheet, FlowsheetError, identity, splitter, stream_table, sump
from models.flowsheet import fig_10_1 as king_fig_10_1
from models.sizes import SizeGrid
from models.stream import Stream

GRID = SizeGrid((1000.0, 500.0, 250.0, 125.0))


def fresh(tph: float = 100.0) -> Stream:
    """A feed of `tph` t/h at 60 % solids."""
    return Stream.from_passing(GRID, [100.0, 70.0, 40.0, 15.0], tph, 60.0, 2.7)


def fig_10_1() -> Flowsheet:
    """King Fig. 10.1 with simple units, fed 100 t/h."""
    return king_fig_10_1(fresh())


def tph(result, name: str) -> float:
    """Solids of stream `name` in t/h."""
    return result.streams[name].solids_tph


def test_fig_10_1_has_two_tear_streams_one_the_rougher_feed() -> None:
    structure = fig_10_1().structure()
    assert len(structure.tears) == 2
    assert "rougher feed" in structure.tears
    assert len(structure.loops) == 3
    assert sorted(structure.order) == sorted(fig_10_1().units)


def test_fig_10_1_flows() -> None:
    result = fig_10_1().solve()
    assert result.converged
    assert tph(result, "mill product") == pytest.approx(250.0, abs=1e-6)
    assert tph(result, "classifier coarse") == pytest.approx(150.0, abs=1e-6)
    assert tph(result, "rougher feed") == pytest.approx(129.870, abs=1e-3)
    assert tph(result, "rougher feed") == pytest.approx(100.0 / 0.77, abs=1e-6)
    assert tph(result, "final tailing") == pytest.approx(72.727, abs=1e-3)
    assert tph(result, "final tailing") == pytest.approx(56.0 / 0.77, abs=1e-6)
    assert tph(result, "final concentrate") == pytest.approx(27.273, abs=1e-3)
    assert tph(result, "final concentrate") == pytest.approx(21.0 / 0.77, abs=1e-6)


def test_fig_10_1_balance_and_history() -> None:
    result = fig_10_1().solve()
    assert result.balance_error < 1e-9
    assert np.max(np.abs(result.balance_solids)) < 1e-7 and abs(result.balance_water) < 1e-7
    assert result.passes == len(result.changes) and result.changes[-1] < 1e-10
    assert result.changes[0] == pytest.approx(1.0)  # the tears start empty
    assert set(result.products) == {"final tailing", "final concentrate"}


def test_no_recycle_equals_units_by_hand() -> None:
    plant = Flowsheet()
    plant.add_unit("split", splitter, {"fraction": 0.25}, ("a", "b"))
    plant.add_unit("sump", sump, {"target_percent_solids": 40.0})
    plant.add_feed("feed", fresh(), "split")
    plant.connect("split", "a", "sump")
    plant.add_product("a diluted", "sump", "product")
    plant.add_product("b", "split", "b")
    result = plant.solve()
    a, b = splitter(fresh(), 0.25)
    diluted, details = sump(a, 40.0)
    assert result.tears == [] and result.passes == 1 and result.order == ["split", "sump"]
    np.testing.assert_allclose(result.streams["a diluted"].solids, diluted.solids, rtol=1e-12)
    np.testing.assert_allclose(result.streams["b"].solids, b.solids, rtol=1e-12)
    assert result.streams["a diluted"].water_tph == pytest.approx(diluted.water_tph)
    assert result.water_added_tph == pytest.approx(details["water_added_tph"])
    assert result.balance_error < 1e-12


def test_result_does_not_depend_on_the_start() -> None:
    plant = fig_10_1()
    tears = plant.structure().tears
    start = {tears[0]: fresh(400.0), tears[1]: fresh(20.0)}
    empty, started = plant.solve(), plant.solve(start=start)
    for name, stream in empty.streams.items():
        np.testing.assert_allclose(started.streams[name].solids, stream.solids, atol=1e-6)
        assert started.streams[name].water_tph == pytest.approx(stream.water_tph, abs=1e-6)


def test_damping_gives_the_same_answer() -> None:
    plain, damped = fig_10_1().solve(), fig_10_1().solve(damping=0.5)
    assert tph(damped, "final concentrate") == pytest.approx(tph(plain, "final concentrate"), abs=1e-6)
    assert damped.passes > plain.passes


def test_a_splitter_that_returns_all_its_feed_to_itself_raises() -> None:
    plant = Flowsheet()
    plant.add_unit("loop", splitter, {"fraction": 1.0}, ("back", "out"))
    plant.add_feed("feed", fresh(), "loop")
    plant.connect("loop", "back", "loop")
    plant.add_product("out", "loop", "out")
    with pytest.raises(FlowsheetError, match="500 passes") as info:
        plant.solve()
    assert isinstance(info.value, ValueError)
    assert info.value.stream == "loop back" and info.value.passes == 500
    assert "damping to 0.5" in str(info.value)


def test_an_unconnected_port_raises() -> None:
    plant = fig_10_1()
    plant.links = [l for l in plant.links if l.name != "final tailing"]
    with pytest.raises(ValueError, match="Port 'tailing' of unit 'scavenger' is not connected"):
        plant.solve()


@pytest.mark.parametrize("change, message", [
    (lambda p: p.add_unit("mill", identity), "unit name 'mill' is used twice"),
    (lambda p: p.connect("mill", "product", "rougher"), "stream name 'mill product' is used twice"),
    (lambda p: p.add_unit("idle", identity, ports=("product",)), "Unit 'idle' has no feed"),
    (lambda p: p.add_feed("extra", fresh(), "nowhere"), "unit 'nowhere', which does not exist"),
    (lambda p: p.add_product("x", "mill", "fines"), "Unit 'mill' has no port 'fines'"),
    (lambda p: p.add_product("again", "cleaner", "concentrate"), "used 2 times"),
    (lambda p: p.add_unit("big", identity, ports=("a", "b", "c", "d")), "1 to 3 products"),
])
def test_validation_names_the_problem(change, message: str) -> None:
    plant = fig_10_1()
    with pytest.raises(ValueError, match=message):
        change(plant)
        plant.validate()


def test_a_flowsheet_needs_a_feed() -> None:
    plant = Flowsheet()
    plant.add_unit("mill", identity)
    plant.add_product("out", "mill", "product")
    with pytest.raises(ValueError, match="at least one feed"):
        plant.solve()


def test_unit_errors_name_the_unit() -> None:
    plant = Flowsheet()
    plant.add_unit("sump", sump, {"target_percent_solids": 150.0})
    plant.add_feed("feed", fresh(), "sump")
    plant.add_product("out", "sump", "product")
    with pytest.raises(ValueError, match="Unit 'sump': Sump target"):
        plant.solve()


def test_sump_adds_water_only_when_needed() -> None:
    product, details = sump(fresh(), 50.0)
    assert product.percent_solids == pytest.approx(50.0)
    assert details["water_added_tph"] == pytest.approx(100.0 - 100.0 * 40.0 / 60.0)
    wetter, none = sump(fresh(), 70.0)
    assert wetter.water_tph == fresh().water_tph and none["water_added_tph"] == 0.0


def test_splitter_checks_its_fraction() -> None:
    first, second = splitter(fresh(), 0.3)
    assert first.solids_tph == pytest.approx(30.0) and second.water_tph == pytest.approx(0.7 * fresh().water_tph)
    with pytest.raises(ValueError, match="between 0 and 1"):
        splitter(fresh(), 1.2)


def test_solve_checks_its_settings() -> None:
    with pytest.raises(ValueError, match="Damping"):
        fig_10_1().solve(damping=0.0)
    with pytest.raises(ValueError, match="start can only be given"):
        fig_10_1().solve(start={"final tailing": fresh()})


def test_stream_table() -> None:
    table = stream_table(fig_10_1().solve())
    assert list(table.columns) == ["Stream", "Solids (t/h)", "Water (t/h)", "Solids by mass (%)", "P80 (um)"]
    row = table.set_index("Stream").loc["final concentrate"]
    assert row["Solids by mass (%)"] == pytest.approx(60.0)
    assert row["P80 (um)"] == pytest.approx(fresh().d80)


def test_recycle_streams_are_the_streams_on_loops() -> None:
    result = fig_10_1().solve()
    assert set(result.recycles) == {"mill feed", "mill product", "classifier coarse", "rougher feed",
                                    "rougher tailing", "rougher concentrate", "scavenger concentrate",
                                    "cleaner tailing", "regrind product"}
    assert set(result.tears) <= set(result.recycles)


def finer(feed: Stream) -> Stream:
    """A stand-in mill: moves half of each class but the last one class finer."""
    moved = 0.5 * feed.solids[:-1]
    solids = feed.solids.copy()
    solids[:-1] -= moved
    solids[1:] += moved
    return Stream(feed.grid, feed.types, solids, feed.water_tph)


def test_balance_counts_the_size_change_of_a_mill() -> None:
    plant = Flowsheet()
    plant.add_unit("mill", finer)
    plant.add_unit("classifier", splitter, {"fraction": 0.5}, ("coarse", "fine"))
    plant.add_feed("fresh feed", fresh(), "mill")
    plant.connect("mill", "product", "classifier")
    plant.connect("classifier", "coarse", "mill")
    plant.add_product("fine", "classifier", "fine")
    result = plant.solve()
    assert tph(result, "fine") == pytest.approx(100.0)
    assert result.balance_error < 1e-9
    assert not np.allclose(result.streams["fine"].solids, fresh().solids)  # the sizes did change
