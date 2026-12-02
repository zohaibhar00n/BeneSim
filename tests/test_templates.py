"""Templates of the Flowsheet studio (models/templates.py): the Geco grinding circuit and the
closed crushing circuit, with the reference values of Prompt 8 (within 1 %)."""

import pytest

from models.flowsheet import Flowsheet, FlowsheetResult, p80_um
from models.templates import (TEMPLATES, crushing_circuit, grinding_circuit, percent_passing,
                              solve_template, summary, template, what_if_feed_rate)

REL = 0.01


@pytest.fixture(scope="module")
def grinding() -> FlowsheetResult:
    """The grinding circuit with its default settings, solved from an empty start."""
    return solve_template("grinding")


@pytest.fixture(scope="module")
def crushing() -> FlowsheetResult:
    """The crushing circuit with its default settings."""
    return solve_template("crushing")


def tph(result: FlowsheetResult, name: str) -> float:
    """Solids of stream `name` in t/h."""
    return result.streams[name].solids_tph


def circulating_load(key: str, settings: dict) -> float:
    """Circulating load in % of template `key` with `settings`."""
    return summary(key, solve_template(key, settings))["circulating_load_pct"]


def test_templates_return_a_flowsheet_and_positions() -> None:
    for build in (grinding_circuit, crushing_circuit):
        plant, positions = build()
        assert isinstance(plant, Flowsheet)
        names = set(plant.units) | set(plant.feeds) | set(plant.products)
        assert names <= set(positions)


def test_grinding_cyclone_feed_and_underflow(grinding: FlowsheetResult) -> None:
    assert tph(grinding, "cyclone feed") == pytest.approx(552.3, rel=REL)
    underflow = grinding.streams["cyclone underflow"]
    assert underflow.solids_tph == pytest.approx(389.05, rel=REL)
    assert underflow.percent_solids == pytest.approx(87.5, rel=REL)
    assert summary("grinding", grinding)["circulating_load_pct"] == pytest.approx(238.4, rel=REL)


def test_grinding_overflow(grinding: FlowsheetResult) -> None:
    overflow = grinding.streams["cyclone overflow"]
    assert overflow.solids_tph == pytest.approx(163.2, rel=REL)
    assert overflow.percent_solids == pytest.approx(42.9, rel=REL)
    assert p80_um(overflow) == pytest.approx(400.5, rel=REL)
    assert percent_passing(overflow, 75.0) == pytest.approx(27.06, rel=REL)


def test_grinding_cut_size_water_and_passes(grinding: FlowsheetResult) -> None:
    assert grinding.unit_results["cyclones"]["d50c"] == pytest.approx(215.0, rel=REL)
    assert grinding.water_added_tph == pytest.approx(176.8, rel=REL)
    assert grinding.passes < 150 and grinding.changes[0] == pytest.approx(1.0)  # empty start


def test_grinding_other_feed_rates() -> None:
    assert circulating_load("grinding", {"feed": {"solids_tph": 120.0}}) == pytest.approx(193.7, rel=REL)
    assert circulating_load("grinding", {"feed": {"solids_tph": 200.0}}) == pytest.approx(278.7, rel=REL)


def test_grinding_three_mixers() -> None:
    result = solve_template("grinding", {"ball mill": {"mixers": 3}})
    assert tph(result, "cyclone underflow") == pytest.approx(369.4, rel=REL)


def test_crushing_flows(crushing: FlowsheetResult) -> None:
    assert tph(crushing, "screen feed") == pytest.approx(284.1, rel=REL)
    assert tph(crushing, "screen oversize") == pytest.approx(134.1, rel=REL)
    assert summary("crushing", crushing)["circulating_load_pct"] == pytest.approx(89.4, rel=REL)


def test_crushing_screen_and_product(crushing: FlowsheetResult) -> None:
    screen = crushing.unit_results["screen"]
    assert screen["d50"] == pytest.approx(14.86, rel=REL)
    assert screen["AUF"] == pytest.approx(0.557, rel=REL)
    assert p80_um(crushing.streams["screen undersize"]) / 1000.0 == pytest.approx(11.04, rel=REL)


def test_crushing_other_feed_rates_and_aperture() -> None:
    assert circulating_load("crushing", {"feed": {"solids_tph": 100.0}}) == pytest.approx(84.3, rel=REL)
    assert circulating_load("crushing", {"feed": {"solids_tph": 200.0}}) == pytest.approx(93.2, rel=REL)
    assert circulating_load("crushing", {"screen": {"aperture_mm": 12.0}}) == pytest.approx(144.5, rel=REL)


@pytest.mark.parametrize("key", list(TEMPLATES))
def test_both_balance(key: str) -> None:
    result = solve_template(key)
    assert result.balance_error < 1e-9
    assert summary(key, result)["balance_error"] == result.balance_error


def test_what_if_feed_rate_runs_from_60_to_125_percent() -> None:
    table = what_if_feed_rate("crushing")
    assert list(table.columns) == ["Fresh feed (t/h)", "Circulating load (%)", "Product P80 (um)"]
    assert table["Fresh feed (t/h)"].tolist() == pytest.approx([90.0, 114.375, 138.75, 163.125, 187.5])
    assert table["Circulating load (%)"].is_monotonic_increasing


def test_unknown_template_and_unit_raise() -> None:
    with pytest.raises(ValueError, match="Unknown template"):
        template("flotation")
    with pytest.raises(ValueError, match="has no unit 'mill'"):
        grinding_circuit({"mill": {"net_power_kw": 500.0}})


# ---- Prompt 26: the grinding cyclones' head from the flow ------------------------------------

from models.builder import solve_spec  # noqa: E402
from models.templates import GRINDING_TEMPLATE_DEFAULTS, cyclone_unit, grinding_spec  # noqa: E402

FLOW = {"cyclones": {"head_mode": "flow", "kP": 1.0}}


def test_grinding_head_from_flow() -> None:
    result = solve_template("grinding", FLOW, max_passes=2000)
    s = result.streams
    uf = s["cyclone underflow"]
    values = summary("grinding", result)
    assert values["circulating_load_pct"] == pytest.approx(225.9, rel=1e-3)
    assert uf.percent_solids == pytest.approx(89.65, rel=1e-3)
    assert 100.0 * uf.solids_volume_m3_h / uf.volume_flow_m3_h == pytest.approx(71.22, rel=1e-3)
    assert values["product_p80_um"] == pytest.approx(392.2, rel=1e-3)
    assert result.water_added_tph == pytest.approx(179.8, rel=1e-3)
    assert result.unit_results["cyclones"]["head_m"] == pytest.approx(6.581, rel=1e-3)


def test_fixed_head_is_unchanged() -> None:
    plain = solve_template("grinding")
    fixed = solve_template("grinding", {"cyclones": {"head_mode": "fixed", "kP": 0.5}})
    for name, stream in plain.streams.items():
        assert fixed.streams[name].solids == pytest.approx(stream.solids, rel=0, abs=0)
        assert fixed.streams[name].water_tph == stream.water_tph
    assert fixed.passes == plain.passes == 103
    assert GRINDING_TEMPLATE_DEFAULTS["cyclones"]["head_mode"] == "fixed"


def test_head_mode_in_the_builder_spec_and_bad_mode() -> None:
    spec = grinding_spec(FLOW)
    cyclones = next(u for u in spec["units"] if u["name"] == "cyclones")
    assert cyclones["type"] == "cyclone_plitt_flow" and "head_m" not in cyclones["params"]
    assert solve_spec(spec).unit_results["cyclones"]["head_m"] == pytest.approx(6.581, rel=1e-3)
    assert cyclone_unit({"head_m": 3.81})[0] == "cyclone_plitt"
    with pytest.raises(ValueError, match="head mode"):
        cyclone_unit({"head_mode": "pressure"})
