"""Tests for ui/diagrams.py: the hydrocyclone drawing, to scale, the schematic mill
section and the flowsheet diagram."""

import itertools
import math

import numpy as np
import pytest

from models.builder import layout
from models.templates import TEMPLATES, crushing_circuit, flotation_circuit, grinding_circuit
from ui import diagrams
from ui.diagrams import (cyclone_drawing, cyclone_geometry, drawing_figure, flowsheet_diagram,
                         flowsheet_geometry, mill_section, mill_section_geometry, segment_angle, symbol_kind,
                         unit_symbol_shape)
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


@pytest.fixture(scope="module")
def grinding_drawing() -> dict:
    """The drawing of the solved grinding circuit template."""
    plant, positions = grinding_circuit()
    return flowsheet_diagram(plant, plant.solve(), positions)[1]


def test_flowsheet_has_a_box_per_unit_and_an_arrow_per_stream(grinding_drawing: dict) -> None:
    assert [p["name"] for p in grinding_drawing["polygons"]] == ["sump", "cyclones", "ball mill"]
    assert {a["name"] for a in grinding_drawing["arrows"]} == {
        "fresh feed", "cyclone feed", "cyclone underflow", "cyclone overflow", "mill discharge"}
    assert not grinding_drawing["axes"]


def test_flowsheet_tears_dashed_and_recycles_amber(grinding_drawing: dict) -> None:
    arrows = {a["name"]: a for a in grinding_drawing["arrows"]}
    assert arrows["cyclone underflow"]["dash"] == "dash"
    assert arrows["mill discharge"]["dash"] == "solid"
    for name in ("cyclone underflow", "mill discharge", "cyclone feed"):
        assert arrows[name]["color"] == COLORS["recycle"]
    assert arrows["cyclone overflow"]["color"] == COLORS["product1"]
    assert arrows["fresh feed"]["color"] == COLORS["feed"]


def test_flowsheet_streams_are_labelled(grinding_drawing: dict) -> None:
    texts = [label["text"] for label in grinding_drawing["labels"]]
    overflow = next(t for t in texts if "cyclone overflow" in t)
    assert "163.2 t/h" in overflow and "42.8 % solids" in overflow and "P80 400.4 µm" in overflow


def test_flowsheet_arrows_stop_at_the_boxes(grinding_drawing: dict) -> None:
    feed = next(a for a in grinding_drawing["arrows"] if a["name"] == "fresh feed")
    assert feed["x"] == pytest.approx([0.0, 1.5]) and feed["y"] == pytest.approx([0.0, 0.0])


def test_flowsheet_streams_between_the_same_units_are_drawn_apart() -> None:
    plant, positions = crushing_circuit()
    data = flowsheet_geometry(plant, plant.solve(), positions, "mm")
    arrows = {a["name"]: a for a in data["arrows"]}
    assert arrows["screen oversize"]["y"][0] > arrows["crusher product"]["y"][0]
    assert "P80 11.04 mm" in next(l["text"] for l in data["labels"] if "screen undersize" in l["text"])


def test_flowsheet_needs_every_position() -> None:
    plant, positions = grinding_circuit()
    del positions["ball mill"]
    with pytest.raises(ValueError, match="no position for ball mill"):
        flowsheet_geometry(plant, plant.solve(), positions)


def test_dashed_arrow_is_a_dashed_line_with_a_head(grinding_drawing: dict) -> None:
    fig = drawing_figure(grinding_drawing)
    assert [s.line.dash for s in fig.layout.shapes if s.type == "line"] == ["dash"]
    assert not fig.layout.xaxis.visible


def test_routed_recycles_run_under_the_units() -> None:
    plant, positions = flotation_circuit()
    lay = layout(plant)
    data = flowsheet_diagram(plant, plant.solve(), positions, routes=lay.routes)[1]
    arrow = next(a for a in data["arrows"] if a["name"] == "scavenger concentrate")
    assert len(arrow["x"]) == 4 and arrow["x"][0] == arrow["x"][1] and arrow["x"][2] == arrow["x"][3]
    assert max(arrow["y"][1:3]) < -0.25 and arrow["color"] == COLORS["recycle"]  # below the boxes
    assert data["y_range"][0] < min(arrow["y"])
    label = next(l for l in data["labels"] if l["text"].startswith("scavenger concentrate"))
    assert label["valign"] == "top" and label["y"] < arrow["y"][1]
    drawing_figure(data)  # the polyline draws


def test_units_get_their_symbols() -> None:
    plant, _ = grinding_circuit()
    assert [symbol_kind(u) for u in plant.units.values()] == ["sump", "cyclone", "mill"]
    plant, _ = crushing_circuit()
    assert [symbol_kind(u) for u in plant.units.values()] == ["screen", "crusher"]
    plant, _ = flotation_circuit()
    assert {symbol_kind(u) for u in plant.units.values()} == {"flotation"}
    sump, _ = unit_symbol_shape("sump", 0.0, 0.0)
    assert sump[0][1] > 0 and abs(sump[0][0]) < abs(sump[3][0])  # narrower at the top
    crusher, (v,) = unit_symbol_shape("crusher", 0.0, 0.0)
    assert abs(crusher[0][0]) > abs(crusher[3][0]) and len(v) == 3  # wider at the top, with a V
    _, walls = unit_symbol_shape("flotation", 0.0, 0.0)
    assert len(walls) == 3  # four squares in a row
    box, strokes = unit_symbol_shape("box", 0.0, 0.0)
    assert len(box) == 16 and not strokes  # rounded corners


def test_diagram_has_a_selection_point_per_unit_and_stream(grinding_drawing: dict) -> None:
    kinds = [(p["kind"], p["name"]) for p in grinding_drawing["points"]]
    assert kinds[:3] == [("unit", "sump"), ("unit", "cyclones"), ("unit", "ball mill")]
    assert len(kinds) == 3 + len(grinding_drawing["arrows"])
    assert [l["text"] for l in grinding_drawing["labels"][:3]] == ["sump", "cyclones", "ball mill"]
    assert grinding_drawing["labels"][0]["y"] < 0  # the name sits under the symbol
    plant, positions = grinding_circuit()
    fig, _ = flowsheet_diagram(plant, plant.solve(), positions)
    marks = fig.data[-1]
    assert marks.marker.opacity == 0 and list(marks.customdata[0]) == ["unit", "sump"]


# ---- P25: label boxes, leaders and size ---------------------------------------------------------


def template_drawing(key: str) -> tuple:
    """(drawing data, unit count, scale estimate in px per drawing unit) of a template's diagram."""
    template = TEMPLATES[key]
    plant, positions = template.build()
    routes = layout(plant).routes if template.auto_layout else {}
    data = flowsheet_geometry(plant, plant.solve(), positions, routes=routes)
    points = [*positions.values(), *(p for route in routes.values() for p in route)]
    return data, len(plant.units), diagrams._plot_scale(*diagrams._ranges(points, []))


@pytest.mark.parametrize("key", ["grinding", "crushing", "fig_10_1", "flotation_circuit"])
def test_stream_labels_are_boxed_and_keep_clear(key: str) -> None:
    # Boxes clear of each other and of the unit names; the 11 labels of Fig. 10.1 at 1366 px are
    # only kept clear of the names (two boxes may touch there: docs/QUESTIONS.md)
    data, units, scale = template_drawing(key)
    boxed = [l for l in data["labels"] if l.get("box")]
    names = [l for l in data["labels"] if not l.get("box")]
    assert len(boxed) == len(data["arrows"]) and len(names) == units
    rects = [diagrams._rect(l["x"], l["y"], diagrams.label_size(l["text"], scale), l["align"], l["valign"])
             for l in boxed]
    name_rects = [diagrams._rect(l["x"], l["y"], diagrams.label_size(l["text"], scale, 13, 0.0), "center", "top")
                  for l in names]
    assert not any(diagrams._overlap(a, b) for a in rects for b in name_rects)
    if key != "fig_10_1":
        assert not any(diagrams._overlap(a, b) for a, b in itertools.combinations(rects, 2))


def test_flowsheet_figure_is_tall_and_its_labels_boxed() -> None:
    plant, positions = grinding_circuit()
    fig, data = flowsheet_diagram(plant, plant.solve(), positions)
    assert fig.layout.height >= 520
    assert fig.layout.xaxis.autorange and fig.layout.yaxis.autorange  # the ranges follow the width
    boxed = [a for a in fig.layout.annotations if a.bgcolor]
    assert len(boxed) == len(data["arrows"]) and all(a.bordercolor == COLORS["grid"] for a in boxed)
    assert boxed[0].bgcolor == "rgba(255, 255, 255, 0.85)"  # the light page colour at 85 % outside a run


def test_unit_names_sit_a_gap_under_their_symbols(grinding_drawing: dict) -> None:
    name = grinding_drawing["labels"][0]
    assert name["text"] == "sump" and name["valign"] == "top"
    assert min(polygon(grinding_drawing, "sump")["y"]) - name["y"] == pytest.approx(0.06)


def test_moved_labels_have_a_leader_in_their_stream_colour() -> None:
    data, _, _ = template_drawing("flotation_circuit")
    colours = {a["name"]: a["color"] for a in data["arrows"]}
    leaders = [l for l in data["labels"] if l.get("leader")]
    assert leaders
    for label in leaders:
        assert label["leader"][2] == colours[label["text"].split("<br>")[0]]
