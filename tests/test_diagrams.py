"""Tests for ui/diagrams.py: the hydrocyclone drawing, to scale, and the schematic mill
section."""

import math

import numpy as np
import pytest

from ui.diagrams import (cyclone_drawing, cyclone_geometry, drawing_figure, mill_section,
                         mill_section_geometry, segment_angle)
from ui.theme import COLORS

DIMS = {"Dc": 0.38, "Di": 0.100, "Do": 0.152, "Du": 0.076, "h": 1.281}  # King Example 10.2


def polygon(data: dict, name: str) -> dict:
    """A polygon of the drawing by name."""
    return next(p for p in data["polygons"] if p["name"] == name)


def test_parts_are_to_scale() -> None:
    data = cyclone_geometry(**DIMS)
    body = polygon(data, "Cylinder and cone")
    assert body["x"][1] - body["x"][0] == pytest.approx(0.38)  # roof = Dc
    assert body["x"][3] - body["x"][4] == pytest.approx(0.076) and body["y"][3] == 0.0  # spigot = Du at 0
    vortex = polygon(data, "Vortex finder")
    assert vortex["x"][1] - vortex["x"][0] == pytest.approx(0.152) and vortex["y"][0] == pytest.approx(1.281)
    inlet = polygon(data, "Inlet")
    assert inlet["y"][2] - inlet["y"][0] == pytest.approx(0.100)


def test_every_part_is_labelled_with_its_size() -> None:
    texts = [label["text"].strip() for label in cyclone_geometry(**DIMS)["labels"]]
    for text in ("Dc = 0.3800 m", "Di = 0.1000 m", "Do = 0.1520 m", "Du = 0.07600 m", "h = 1.281 m",
                 "Feed", "Overflow", "Underflow"):
        assert text in texts


def test_overflow_goes_up_and_underflow_down() -> None:
    arrows = {a["name"]: a for a in cyclone_geometry(**DIMS)["arrows"]}
    assert arrows["Overflow"]["y"][1] > arrows["Overflow"]["y"][0]
    assert arrows["Underflow"]["y"][1] < arrows["Underflow"]["y"][0]
    assert arrows["Overflow"]["color"] == COLORS["product2"]
    assert arrows["Underflow"]["color"] == COLORS["product1"]


def test_figure_uses_shapes_and_equal_scales() -> None:
    fig, data = cyclone_drawing(**DIMS)
    assert len(fig.layout.shapes) == len(data["polygons"]) + len(data["lines"])
    assert fig.layout.yaxis.scaleanchor == "x" and fig.layout.yaxis.scaleratio == 1
    assert fig.layout.xaxis.title.text == "Width (m)" and fig.layout.title.text == data["title"]
    assert len(drawing_figure(data).layout.annotations) == len(data["arrows"]) + len(data["labels"])


def area(shape: dict) -> float:
    """Area of a closed polygon (shoelace formula)."""
    x, y = np.array(shape["x"]), np.array(shape["y"])
    return 0.5 * abs(float(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1))))


@pytest.mark.parametrize("filling", [0.05, 0.35, 0.5])
def test_mill_charge_fills_the_fraction_jt(filling: float) -> None:
    data = mill_section_geometry(3.51, filling)
    shell, charge = polygon(data, "Shell"), polygon(data, "Charge")
    assert max(shell["x"]) - min(shell["x"]) == pytest.approx(3.51)
    assert area(shell) == pytest.approx(math.pi * 3.51**2 / 4.0, rel=1e-3)
    assert area(charge) / area(shell) == pytest.approx(filling, abs=1e-3)
    assert charge["fill"] == COLORS["charge"]


def test_segment_angle() -> None:
    assert segment_angle(0.5) == pytest.approx(math.pi)
    assert segment_angle(0.0) == 0.0
    with pytest.raises(ValueError):
        segment_angle(1.5)


def test_mill_section_is_labelled_schematic() -> None:
    fig, data = mill_section(3.51, 0.35)
    assert "schematic" in data["title"].lower()
    texts = [label["text"] for label in data["labels"]]
    assert "Dm = 3.510 m" in texts and "Charge Jt = 35.0 %" in texts
    assert any("Schematic" in text for text in texts)
    assert fig.layout.yaxis.scaleanchor == "x"
