"""Unit conversions between BeneSim's metric units and imperial (US customary) units.

The factors are those of Prompt 4: 1 short ton = 0.90718474 t, 1 in = 25.4 mm,
1 ft = 0.3048 m, 1 lb/ft3 = 16.018463 kg/m3. Models always work in metric; pages convert
only at their inputs and outputs.
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

SHORT_TON_T = 0.90718474
INCH_MM = 25.4
FOOT_M = 0.3048
LB_FT3_KG_M3 = 16.018463

ArrayLike = Sequence[float] | np.ndarray


@dataclass(frozen=True)
class Quantity:
    """A quantity shown in either unit system: plain unit names and the number of metric
    units in one imperial unit."""

    metric: str
    imperial: str
    factor: float


QUANTITIES: dict[str, Quantity] = {
    "rate": Quantity("t/h", "short t/h", SHORT_TON_T),
    "size_mm": Quantity("mm", "in", INCH_MM),
    "size_um": Quantity("um", "in", INCH_MM * 1000.0),
    "length": Quantity("m", "ft", FOOT_M),
    "area": Quantity("m2", "ft2", FOOT_M**2),
    "density_kg_m3": Quantity("kg/m3", "lb/ft3", LB_FT3_KG_M3),
    "density_t_m3": Quantity("t/m3", "lb/ft3", LB_FT3_KG_M3 / 1000.0),
    "capacity": Quantity("t/h per m2", "short t/h per ft2", SHORT_TON_T / FOOT_M**2),
}


def _quantity(name: str) -> Quantity:
    """Look up a quantity by name; ValueError for an unknown name."""
    if name not in QUANTITIES:
        raise ValueError(f"Unknown quantity '{name}'; use one of {', '.join(QUANTITIES)}.")
    return QUANTITIES[name]


def unit(name: str, imperial: bool) -> str:
    """Plain unit name of quantity `name` in the chosen system, e.g. ("rate", True) -> "short t/h"."""
    q = _quantity(name)
    return q.imperial if imperial else q.metric


def to_display(value: float | ArrayLike, name: str, imperial: bool) -> float | np.ndarray:
    """A metric value (or array) of quantity `name` in the chosen system's unit."""
    factor = _quantity(name).factor if imperial else 1.0
    return value / factor if np.isscalar(value) else np.asarray(value, dtype=float) / factor


def to_metric(value: float | ArrayLike, name: str, imperial: bool) -> float | np.ndarray:
    """A value (or array) of quantity `name` in the chosen system's unit, back in metric."""
    factor = _quantity(name).factor if imperial else 1.0
    return value * factor if np.isscalar(value) else np.asarray(value, dtype=float) * factor
