"""The unit library (models/unit_library.py): entries, parameter checks and the new wrappers."""

import numpy as np
import pytest

from models.dense_medium import partition
from models.sizes import SizeGrid
from models.stream import ParticleType, Stream
from models.unit_library import (LIBRARY, checked_params, dense_medium_separator, flotation_bank_unit,
                                 separator_by_type, thickener, unit_type)

GRID = SizeGrid((1000.0, 500.0, 250.0))


def coal() -> Stream:
    """60 t/h at 40 % solids of a light (1.3 t/m3) and a heavy (2.0 t/m3) type."""
    types = [ParticleType("clean", 1.3), ParticleType("shale", 2.0)]
    return Stream.from_types(GRID, types, [0.3, 0.4, 0.3], [0.75, 0.25], 60.0, 40.0)


def test_every_entry_has_ports_defaults_in_range_and_help() -> None:
    for key, t in LIBRARY.items():
        assert t.key == key and 1 <= len(t.ports) <= 3
        assert checked_params(key) == {p.name: p.default for p in t.params}
        assert all(p.help and p.unit for p in t.params)


def test_checked_params_merges_and_checks() -> None:
    assert checked_params("splitter", {"fraction": 0.25}) == {"fraction": 0.25}
    assert checked_params("ball_mill", {"mixers": 3.0})["mixers"] == 3
    with pytest.raises(ValueError, match=r"Fraction to the first product \(-\) must lie between 0 and 1"):
        checked_params("splitter", {"fraction": -0.1})
    with pytest.raises(ValueError, match="has no parameter 'size'"):
        checked_params("sump", {"size": 1.0})
    with pytest.raises(ValueError, match="must be a whole number"):
        checked_params("flotation_bank", {"n_cells": 2.5})
    with pytest.raises(ValueError, match="must be one of tailing, feed"):
        checked_params("flotation_bank", {"residence": "air"})
    with pytest.raises(ValueError, match="Unknown unit type 'mixer'"):
        unit_type("mixer")


def test_dense_medium_applies_table_7_1_to_each_density() -> None:
    floats, sinks, results = dense_medium_separator(coal(), 1.5, 3, 0.02)
    expected = partition(np.array([1.3, 2.0]) / 1.5, 3, 0.02)
    np.testing.assert_allclose(floats.type_tph / coal().type_tph, expected)
    assert floats.percent_solids == pytest.approx(40.0) and sinks.percent_solids == pytest.approx(40.0)
    assert results["floats_yield_pct"] == pytest.approx(100.0 * floats.solids_tph / 60.0)


def test_thickener_sends_all_solids_to_the_underflow() -> None:
    underflow, overflow, results = thickener(coal(), 60.0)
    assert underflow.solids_tph == pytest.approx(60.0) and overflow.solids_tph == 0.0
    assert underflow.percent_solids == pytest.approx(60.0)
    assert overflow.water_tph == pytest.approx(90.0 - 40.0) and not results["warnings"]
    thick, _, too_dry = thickener(coal(), 20.0)
    assert thick.water_tph == pytest.approx(90.0) and "already thicker" in too_dry["warnings"][0]


def test_separator_by_type() -> None:
    first, second, _ = separator_by_type(coal(), {"shale": 0.9}, other_recovery=0.1, water_to_first=0.0)
    np.testing.assert_allclose(first.type_tph, [0.1 * 45.0, 0.9 * 15.0])
    assert first.water_tph == 0.0
    with pytest.raises(ValueError, match="name gold, which the feed does not carry"):
        separator_by_type(coal(), {"gold": 0.5})


def test_flotation_bank_needs_rate_classes() -> None:
    with pytest.raises(ValueError, match="Particle type 'clean' has no rate classes"):
        flotation_bank_unit(coal(), 4, 20.0)
