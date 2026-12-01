"""Tests for models/validity.py (Prompt 26 Stage 1): the physical validity checks of the
grinding template (fixed head) and of King Example 10.2. The numbers are those of Prompt 26,
computed with BeneSim's engine and kit_assets/p26/p26_reference.py."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from models.cyclone import cyclone_plitt, plitt_head_m
from models.sensitivity_targets import fig_10_8_feed
from models.templates import grinding_circuit
from models.validity import (CL_BASIS, ERROR, HEAD_BASIS, INFO, UF_LIMIT_BASIS, UF_WARN_BASIS, WARNING, Limits,
                             check_plant, check_unit, solids_volume_fraction)

REL = 1e-3
PAGE = Path(__file__).resolve().parent.parent / "app_pages" / "flowsheet.py"
EXAMPLE_10_2 = {"Dc": 0.38, "Di": 0.100, "Do": 0.152, "Du": 0.076, "h": 1.281, "head_m": 3.81, "n_cyclones": 3}


def solved(du_m: float | None = None) -> tuple:
    """The grinding template (fixed head), optionally with another spigot Du in m: (plant, result)."""
    plant, _ = grinding_circuit({"cyclones": {"Du": du_m}} if du_m else None)
    return plant, plant.solve(max_passes=2000)


def by_quantity(findings: list) -> dict:
    """The findings by quantity."""
    return {f.quantity: f for f in findings}


def load_pct(result) -> float:
    """Circulating load of the grinding template in %."""
    return 100.0 * result.streams["cyclone underflow"].solids_tph / result.streams["fresh feed"].solids_tph


def test_default_template() -> None:
    plant, result = solved()
    assert solids_volume_fraction(result.streams["cyclone underflow"]) == pytest.approx(0.6667, rel=REL)
    assert load_pct(result) == pytest.approx(238.5, rel=REL)
    found = check_plant(plant, result)
    assert [f.level for f in found].count(ERROR) == 1  # only the error, not the warning as well
    uf = by_quantity(found)["Underflow solids by volume"]
    assert (uf.level, uf.where, uf.limit, uf.basis) == (ERROR, "cyclone underflow", 0.64, UF_LIMIT_BASIS)
    assert uf.value == pytest.approx(0.6667, rel=REL)
    assert "Circulating load" not in by_quantity(found)
    head = by_quantity(found)["Feed head"]
    assert (head.level, head.where, head.basis) == (INFO, "cyclones", HEAD_BASIS)
    assert head.value == pytest.approx(7.04, rel=REL) and head.limit == 3.81
    assert head.value / head.limit - 1.0 == pytest.approx(0.85, abs=5e-3)
    assert "needs about 7.04 m of head; the model uses 3.81 m" in head.message
    assert len(found) == 2


@pytest.mark.parametrize("du, uf, level", [(0.085, 0.5721, WARNING), (0.090, 0.5350, None),
                                           (0.100, 0.4827, None), (0.060, 0.9966, ERROR)])
def test_spigot_sizes(du: float, uf: float, level: str | None) -> None:
    plant, result = solved(du)
    assert solids_volume_fraction(result.streams["cyclone underflow"]) == pytest.approx(uf, rel=REL)
    finding = by_quantity(check_plant(plant, result)).get("Underflow solids by volume")
    assert (finding.level if finding else None) == level
    if level == WARNING:
        assert finding.basis == UF_WARN_BASIS and finding.message == "Dense underflow: roping is likely"


def test_large_spigot_gives_a_circulating_load_warning() -> None:
    plant, result = solved(0.100)
    assert load_pct(result) == pytest.approx(455.0, rel=REL)
    load = by_quantity(check_plant(plant, result))["Circulating load"]
    assert (load.level, load.where, load.limit, load.basis) == (WARNING, "cyclone underflow", 400.0, CL_BASIS)
    assert load.message == "Very high circulating load: check mill and pump capacity"


def test_small_spigot_raises_the_cyclone_error() -> None:
    with pytest.raises(ValueError, match="lies outside 0 to 1"):
        solved(0.050)


def test_example_10_2_needs_no_head_info() -> None:
    feed = fig_10_8_feed(417.96)
    underflow, _, _ = cyclone_plitt(feed, 0.38, 0.100, 0.152, 0.076, 1.281, 3.81, 3, 2.0, 1.0, 0.362)
    needed = plitt_head_m(feed, 0.38, 0.100, 0.152, 0.076, 1.281, 3)
    assert needed == pytest.approx(4.286, rel=REL)  # "4.29 m" in Stage 1, 4.286 m in Stage 3 of Prompt 26
    assert needed / 3.81 - 1.0 == pytest.approx(0.125, abs=5e-3)
    found = check_unit(feed, underflow, EXAMPLE_10_2)
    assert "Feed head" not in by_quantity(found)


def test_limits_are_adjustable_and_checked() -> None:
    plant, result = solved(0.090)
    found = by_quantity(check_plant(plant, result, Limits(uf_warn=0.50)))
    assert found["Underflow solids by volume"].level == WARNING
    with pytest.raises(ValueError, match="underflow warning"):
        Limits(uf_warn=0.7, uf_limit=0.64)
    with pytest.raises(ValueError, match="circulating load"):
        Limits(cl_warn=0.0)


def test_flowsheet_studio_shows_the_spigot_error_without_traceback() -> None:
    app = AppTest.from_file(str(PAGE), default_timeout=120).run()
    app.button(key="flowsheet_example").click().run()
    assert any("Underflow denser than a random packing" in e.value for e in app.error)
    app.number_input(key="flowsheet_grinding_cyclones_Du").set_value(0.050).run()
    app.button(key="flowsheet_run").click().run()
    assert not app.exception
    assert "lies outside 0 to 1" in app.error[0].value
