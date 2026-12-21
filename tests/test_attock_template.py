"""The Attock placer sand template (Prompt 30): the wet gravity plant of the CEP in models/templates.py, and its
page in the Flowsheet studio (AppTest)."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from models.builder import build, stream_from_dict
from models.flowsheet import FlowsheetResult
from models.mineral_feed import DESIGN_SOLIDS_TPH, attock_feed
from models.mineral_tracking import mineral_balance, mineral_table
from models.templates import ATTOCK_DEFAULTS, attock_circuit, attock_spec, solve_template, summary, template

PAGE = Path(__file__).resolve().parent.parent / "app_pages" / "flowsheet.py"
KEY = "attock_placer"
MINERALS = ["quartz and feldspar", "other heavies", "garnet", "magnetite", "ilmenite", "zircon", "monazite", "gold"]


@pytest.fixture(scope="module")
def solved() -> FlowsheetResult:
    """The template solved with its defaults."""
    return solve_template(KEY, tol=1e-10, max_passes=500)


def test_template_solves_and_balances(solved: FlowsheetResult) -> None:
    assert solved.converged and solved.tears == ["spiral feed"]
    assert abs(solved.balance_error) < 1e-9
    plant, _ = attock_circuit()
    assert mineral_balance(plant, solved, MINERALS)["Error (%)"].abs().max() < 1e-6
    assert solved.streams["fresh feed"].solids_tph == pytest.approx(DESIGN_SOLIDS_TPH)
    assert solved.streams["fresh feed"].percent_solids == pytest.approx(20.0)


def test_spec_and_circuit_are_the_same_plant(solved: FlowsheetResult) -> None:
    again = build(attock_spec()).solve(tol=1e-10, max_passes=500)
    for name, stream in solved.streams.items():
        assert again.streams[name].solids_tph == pytest.approx(stream.solids_tph, rel=1e-9, abs=1e-15)


def test_summary_gives_gold_recovery_and_grade(solved: FlowsheetResult) -> None:
    values = summary(KEY, solved)
    gold = solved.streams["fresh feed"].type_tph[MINERALS.index("gold")]
    to_product = solved.streams["gold concentrate"].type_tph[MINERALS.index("gold")]
    assert values["recovery_pct"] == pytest.approx(100.0 * to_product / gold)
    assert values["grade_pct"] > 100.0 * solved.streams["fresh feed"].assay("Au_pct")
    load = 100.0 * solved.streams["cleaner tailing"].solids_tph / DESIGN_SOLIDS_TPH
    assert values["circulating_load_pct"] == pytest.approx(load)


def test_products_take_the_minerals_where_the_models_send_them(solved: FlowsheetResult) -> None:
    magnetics = solved.streams["magnetite concentrate"]
    assert magnetics.type_tph[MINERALS.index("magnetite")] == pytest.approx(magnetics.solids_tph)
    out = sum(solved.streams[p].solids_tph for p in ("screen oversize", "slimes", "spiral tailing",
                                                      "magnetite concentrate", "LIMS middlings", "gold concentrate",
                                                      "non-magnetic heavy minerals"))
    assert out == pytest.approx(DESIGN_SOLIDS_TPH, rel=1e-9)
    plant, _ = attock_circuit()
    table = mineral_table(plant, solved, ["gold"], ["gold"]).set_index("Stream")
    assert table.loc["fresh feed", "gold grade (g/t)"] == pytest.approx(0.5)


def test_settings_change_the_plant() -> None:
    finer = solve_template(KEY, {"desliming cyclone": {"d50c_um": 45.0}}, tol=1e-10, max_passes=500)
    base = solve_template(KEY, tol=1e-10, max_passes=500)
    assert finer.streams["slimes"].solids_tph < base.streams["slimes"].solids_tph
    assert ATTOCK_DEFAULTS["desliming cyclone"]["d50c_um"] == 75.0  # the defaults are not changed
    with pytest.raises(ValueError, match="no unit 'mill'"):
        solve_template(KEY, {"mill": {"x": 1.0}})


def test_template_feed_is_the_attock_feed() -> None:
    feed = stream_from_dict(attock_spec()["feeds"][0]["stream"])
    expected = attock_feed()
    assert feed.type_names == expected.type_names
    assert feed.type_tph == pytest.approx(expected.type_tph)
    assert template(KEY).minerals == ("magnetite", "monazite", "gold") and template(KEY).minerals_gpt == ("gold",)



def test_page_solves_the_attock_template() -> None:
    app = AppTest.from_file(str(PAGE), default_timeout=180).run()
    app.selectbox(key="flowsheet_template").select(KEY).run()
    assert not app.exception
    labels = [m.label for t in app.tabs if t.label.endswith("Templates") for r in t.tabs
              if r.label.endswith("Overview") for m in r.metric]
    assert labels[:4] == ["Concentrate", "Circulating load", "Au grade", "Au recovery"]
    assert any("Task 6 sink-float" in i.value for i in app.info)
    assert app.multiselect(key="flowsheet_minerals").value == ["magnetite", "monazite", "gold"]
    assert not app.error
    app.selectbox(key="flowsheet_template").select("flotation_circuit").run()  # back to a one-mineral plant
    assert not app.exception
