"""Tests for models/units.py: metric and imperial values of each quantity."""

import numpy as np
import pytest

from models.units import QUANTITIES, to_display, to_metric, unit


def test_prompt_factors() -> None:
    assert to_metric(99.4, "rate", True) == pytest.approx(90.17416)
    assert to_metric(1.25, "size_mm", True) == pytest.approx(31.75)
    assert to_metric(0.25, "size_um", True) == pytest.approx(6350.0)
    assert to_metric(16.0, "length", True) == pytest.approx(4.8768)
    assert to_metric(110.0, "density_kg_m3", True) == pytest.approx(1762.03093)
    assert to_metric(110.0, "density_t_m3", True) == pytest.approx(1.76203093)
    assert to_metric(1.0, "area", True) == pytest.approx(0.09290304)


@pytest.mark.parametrize("name", list(QUANTITIES))
def test_round_trip_and_metric_is_unchanged(name: str) -> None:
    values = np.array([0.5, 2.0, 37.5])
    np.testing.assert_allclose(to_metric(to_display(values, name, True), name, True), values)
    assert to_display(12.5, name, False) == 12.5 and to_metric(12.5, name, False) == 12.5


def test_unit_names() -> None:
    assert unit("rate", True) == "short t/h" and unit("rate", False) == "t/h"
    assert unit("size_um", True) == "in" and unit("density_kg_m3", True) == "lb/ft3"


def test_unknown_quantity_raises() -> None:
    with pytest.raises(ValueError, match="Unknown quantity"):
        unit("speed", True)
