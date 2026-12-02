"""Sensitivity studies (models/sensitivity.py) and their targets (models/sensitivity_targets.py)."""

import math
from collections.abc import Mapping

import numpy as np
import pandas as pd
import pytest

from models.sensitivity import NOTE, NO_RESULT, evaluate, goal_seek, grid, sweep, tornado
from models.sensitivity_targets import (GROUPS, TARGETS, TargetParam, flowsheet_target, group_of, spec_with, target,
                                        target_titles, unit_target)
from models.templates import TEMPLATES, solve_template, summary, template_spec
from models.unit_library import LIBRARY


def f(params: Mapping[str, float]) -> float:
    """f(a, b) = a^2 b."""
    return params["a"] ** 2 * params["b"]


def value(results: float) -> float:
    """The metric of f: its value."""
    return results


BASE = {"a": 2.0, "b": 3.0}


def test_tornado_of_a2b() -> None:
    table = tornado(f, BASE, ["b", "a"], value, rel_step=0.10)
    assert list(table["parameter"]) == ["a", "b"]  # a has the larger swing
    a, b = table.iloc[0], table.iloc[1]
    assert a["base_metric"] == pytest.approx(12.0)
    assert (a["metric_low"], a["metric_high"]) == pytest.approx((9.72, 14.52))
    assert (b["metric_low"], b["metric_high"]) == pytest.approx((10.8, 13.2))
    assert (a["change_low"], a["change_high"]) == pytest.approx((-2.28, 2.52))
    assert a["swing"] == pytest.approx(4.8) and b["swing"] == pytest.approx(2.4)


def test_goal_seek_of_a2b() -> None:
    assert goal_seek(f, BASE, "a", 0.0, 5.0, value, 27.0, tol=1e-12) == pytest.approx(3.0, abs=1e-9)


def test_goal_seek_outside_the_range_raises() -> None:
    with pytest.raises(ValueError, match=r"does not lie between .* 0 at a = 0 and 75 at a = 5\. Try a wider range"):
        goal_seek(f, BASE, "a", 0.0, 5.0, value, 100.0)
    with pytest.raises(ValueError, match="low end below the high end"):
        goal_seek(f, BASE, "a", 5.0, 0.0, value, 27.0)


def test_bond_goal_seek() -> None:
    bond = target("tool:bond")
    assert bond.base["Wi"] == 12.0 and bond.base["F80"] == 10000.0
    p80 = goal_seek(bond.run, bond.base, "P80", 50.0, 500.0, bond.metric("energy"), 10.8, 1e-9)
    assert p80 == pytest.approx(100.0, abs=1e-6)


def test_grinding_sweep() -> None:
    grinding = target("flowsheet:grinding")
    table = sweep(grinding.run, grinding.base, "feed:fresh feed", [120.0, 163.2, 200.0],
                  {"load": grinding.metric("circulating_load")})
    assert list(table["load"]) == pytest.approx([193.7, 238.4, 278.7], rel=0.01)
    assert (table[NOTE] == "").all()


def test_grinding_goal_seek() -> None:
    grinding = target("flowsheet:grinding")
    rate = goal_seek(grinding.run, grinding.base, "feed:fresh feed", 120.0, 200.0,
                     grinding.metric("circulating_load"), 238.4, 1e-3)
    assert rate == pytest.approx(163.2, rel=0.005)


def test_grid_is_exact() -> None:
    result = grid(lambda p: p["x"] + p["y"], {"x": 0.0, "y": 0.0}, "x", [1.0, 2.0, 3.0], "y", [10.0, 20.0, 30.0],
                  value)
    assert result.values.shape == (3, 3)
    assert np.array_equal(result.values, np.add.outer([1.0, 2.0, 3.0], [10.0, 20.0, 30.0]))
    assert result.notes == []


def overloaded(params: Mapping[str, float]) -> float:
    """x + y, but a run with x + y above 25 raises ValueError like an overloaded thickener."""
    if params["x"] + params["y"] > 25:
        raise ValueError("the thickener is overloaded")
    return params["x"] + params["y"]


def test_grid_records_no_result() -> None:
    result = grid(overloaded, {"x": 0.0, "y": 0.0}, "x", [1.0, 2.0, 3.0], "y", [10.0, 20.0, 30.0], value)
    assert np.isnan(result.values[0, 2]) and np.isnan(result.values[2, 2])
    assert result.values[0, 0] == 11.0 and not np.isnan(result.values).all()
    assert np.count_nonzero(np.isnan(result.values)) == 3  # 1+30, 2+30, 3+30; never zero
    assert len(result.notes) == 3 and all(f"{NO_RESULT}: the thickener is overloaded" in n for n in result.notes)
    assert result.notes[0].startswith("x = 1, y = 30")


def test_sweep_records_no_result_as_nan_with_a_note() -> None:
    table = sweep(overloaded, {"x": 0.0, "y": 20.0}, "x", [1.0, 10.0], {"sum": value})
    assert table["sum"].iloc[0] == 21.0 and math.isnan(table["sum"].iloc[1])
    assert table[NOTE].iloc[0] == "" and "overloaded" in table[NOTE].iloc[1]


def test_evaluate_keeps_the_metrics_that_work() -> None:
    def bad(results: float) -> float:
        raise ValueError("no P80 here")
    values, note = evaluate(f, BASE, {"good": value, "bad": bad})
    assert values["good"] == 12.0 and math.isnan(values["bad"]) and "bad: no P80 here" in note


def test_unknown_parameter_and_same_parameters_raise() -> None:
    with pytest.raises(ValueError, match="Unknown parameter c"):
        sweep(f, BASE, "c", [1.0], {"v": value})
    with pytest.raises(ValueError, match="two different parameters"):
        grid(f, BASE, "a", [1.0], "a", [2.0], value)
    with pytest.raises(ValueError, match="Unknown parameter c"):
        tornado(f, BASE, ["c"], value)


def test_every_library_unit_and_template_is_a_target() -> None:
    assert {f"unit:{k}" for k in LIBRARY} <= set(TARGETS)
    assert {f"flowsheet:{k}" for k in TEMPLATES} <= set(TARGETS)
    tools = {"tool:bond", "tool:settling", "tool:screen", "tool:cyclone_plitt", "tool:cyclone_simple", "tool:jaw",
             "tool:cone", "tool:ball_mill", "tool:dense_medium", "tool:flotation", "tool:thickener_design",
             "tool:thickener_rating", "tool:drum_filter"}
    assert tools <= set(TARGETS)
    assert set(target_titles()) == set(TARGETS) and {group_of(k) for k in TARGETS} == set(GROUPS)


@pytest.mark.parametrize("key", [k for k in TARGETS if not k.startswith("flowsheet:")])
def test_single_targets_run_at_their_base(key: str) -> None:
    t = target(key)
    assert t.params and t.metrics and not t.flowsheet
    assert all(p.low <= p.default <= p.high and p.unit for p in t.params)
    assert all(m.unit for m in t.metrics)
    values, _ = evaluate(t.run, t.base, {m.name: t.metric(m.name) for m in t.metrics})
    assert math.isfinite(values[t.metrics[0].name])


def test_tool_targets_give_the_page_examples() -> None:
    assert target("tool:screen").run({}).products["oversize"].solids_tph == pytest.approx(28.28, rel=1e-3)
    assert target("tool:ball_mill").metric("discharge_p80")(target("tool:ball_mill").run({})) == pytest.approx(
        386.7, rel=1e-3)
    assert target("tool:dense_medium").run({})["floats_yield"] == pytest.approx(83.04, rel=1e-3)
    assert target("tool:flotation").run({})["metal_recovery_pct"] == pytest.approx(89.90, rel=1e-3)
    assert target("tool:thickener_design").run({})["area"] == pytest.approx(503.3, rel=1e-3)
    assert target("tool:drum_filter").run({}).filtrate_m3_h == pytest.approx(3.318, rel=1e-3)


def test_an_overloaded_thickener_is_no_result() -> None:
    rating = target("tool:thickener_rating")
    table = sweep(rating.run, rating.base, "area", [600.0, 100.0], {"cd": rating.metric("cd")})
    assert table["cd"].iloc[0] == pytest.approx(722.2, rel=1e-3)
    assert math.isnan(table["cd"].iloc[1]) and "overloaded" in table[NOTE].iloc[1]


def test_run_checks_ranges_and_rounds_whole_numbers() -> None:
    flotation = target("tool:flotation")
    assert flotation.run({"cells": 5.6})["cells"].shape[0] == 6
    with pytest.raises(ValueError, match=r"Number of cells \(-\) must lie between 1 and 50"):
        flotation.run({"cells": 60})
    with pytest.raises(ValueError, match="has no parameter 'size'"):
        flotation.run({"size": 1.0})


def test_sweep_range_stays_inside_the_limits() -> None:
    assert TargetParam("x", "X", "-", 0.8, 0.0, 1.0).sweep_range() == pytest.approx((0.4, 1.0))
    assert TargetParam("n", "N", "-", 4, 1, 50, integer=True).sweep_range() == (2.0, 6.0)
    assert TargetParam("z", "Z", "-", 0.0, 0.0, 0.5).sweep_range() == (0.0, 0.5)


def test_templates_match_their_summary() -> None:
    for key in TEMPLATES:
        t = target(f"flowsheet:{key}")
        assert t.flowsheet and t.params[0].name == "feed:fresh feed"
        load = t.metric("circulating_load")(t.run({}))
        assert load == pytest.approx(summary(key, solve_template(key))["circulating_load_pct"], rel=1e-9)


def test_flotation_template_has_grade_and_recovery() -> None:
    names = [m.name for m in target("flowsheet:flotation_circuit").metrics]
    assert "final concentrate:grade_Cu_pct" in names and "final concentrate:recovery_Cu_pct" in names
    assert not any(n.endswith(":p80") for n in names)  # one size class: no P80


def test_builder_flowsheet_uses_its_tear_streams_and_parameters() -> None:
    spec = template_spec("fig_10_1")
    t = flowsheet_target(spec, "builder", "Builder flowsheet")
    assert "classifier:fraction" in t.base and "circulating_load" in [m.name for m in t.metrics]
    changed = spec_with(spec, {"classifier:fraction": 0.5, "feed:fresh feed": 50.0})
    assert changed["units"][1]["params"]["fraction"] == 0.5 and spec["units"][1]["params"]["fraction"] == 0.6
    run = t.run({"feed:fresh feed": 50.0})
    assert run.result.streams["final concentrate"].solids_tph == pytest.approx(13.64, rel=1e-3)
    with pytest.raises(ValueError, match="cannot be studied"):
        flowsheet_target({**spec, "units": []}, "builder", "Broken")


def test_unit_target_with_another_feed() -> None:
    feed = target("unit:ball_mill").run({}).feed.scaled(0.5)
    t = unit_target("sump", feed, "half feed")
    assert t.base["feed_tph"] == pytest.approx(81.6) and "half feed" in t.title
    assert isinstance(sweep(t.run, t.base, "target_percent_solids", [50.0, 60.0],
                            {"w": t.metric("product_water")}), pd.DataFrame)


def test_grinding_template_has_underflow_volume_and_water_metrics() -> None:
    """P26: "<stream> solids by volume" of cyclone underflows and "Water added"."""
    t = target("flowsheet:grinding")
    names = [m.name for m in t.metrics]
    assert "cyclone underflow:solids_volume" in names and "water_added" in names
    run = t.run({})
    assert t.metric("cyclone underflow:solids_volume")(run) == pytest.approx(66.67, rel=1e-3)
    assert t.metric("water_added")(run) == pytest.approx(176.9, rel=1e-3)
