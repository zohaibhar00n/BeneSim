"""Equipment drawings to scale, made of Plotly shapes.

A drawing function returns (fig, data) like ui/charts.py, and the page shows it with
charts.show_chart. `data` is a plain description (kind "drawing": polygons, lines,
arrows and labels in metres, with their colours) so the report can redraw it.
"""

from collections.abc import Mapping
from typing import Any

import plotly.graph_objects as go

from ui.charts import base_layout
from ui.format import fmt
from ui.theme import COLORS

PIPE = 0.25  # overflow pipe above the roof, and half the inlet pipe, in cyclone diameters
ARROW = 0.6  # arrow length in cyclone diameters
DRAWING_HEIGHT = 560  # px


def _polygon(name: str, x: list[float], y: list[float]) -> dict[str, Any]:
    """A closed outline with the equipment fill."""
    return {"name": name, "x": x, "y": y, "line": COLORS["feed"], "fill": COLORS["equipment"]}


def _line(x: list[float], y: list[float]) -> dict[str, Any]:
    """A thin dotted dimension line."""
    return {"x": x, "y": y, "color": COLORS["feed"], "dash": "dot"}


def _label(x: float, y: float, text: str, align: str = "left") -> dict[str, Any]:
    """Text at (x, y); align is the side of the text that sits at x: left, center or right."""
    return {"x": x, "y": y, "text": text, "align": align}


def cyclone_geometry(Dc: float, Di: float, Do: float, Du: float, h: float) -> dict[str, Any]:
    """The plain drawing of a hydrocyclone in side section, to scale; sizes in m.

    Dc, Di, Do, Du: cyclone, inlet, vortex-finder and spigot diameters; h: distance from
    the bottom of the vortex finder to the spigot. The cylinder length and the
    vortex-finder length are not model inputs: the cylinder is drawn one Dc long (at
    most half the height) and the vortex finder reaches Di below the roof, level with
    the bottom of the inlet. The spigot sits at height 0.
    """
    r, top, pipe, arrow = Dc / 2.0, h + Di, PIPE * Dc, ARROW * Dc
    joint = top - min(Dc, top / 2.0)  # bottom of the cylinder, top of the cone
    inlet_end, inlet_mid = r + 2.0 * pipe, top - Di / 2.0
    h_line = -r - pipe
    polygons = [
        _polygon("Cylinder and cone", [-r, r, r, Du / 2, -Du / 2, -r, -r],
                 [top, top, joint, 0.0, 0.0, joint, top]),
        _polygon("Inlet", [r, inlet_end, inlet_end, r, r], [top - Di, top - Di, top, top, top - Di]),
        _polygon("Vortex finder", [-Do / 2, Do / 2, Do / 2, -Do / 2, -Do / 2],
                 [h, h, top + pipe, top + pipe, h]),
    ]
    lines = [_line([-r, r], [top + 0.3 * pipe] * 2), _line([h_line, h_line], [0.0, h]),
             _line([h_line, -Do / 2], [h, h]), _line([h_line, -Du / 2], [0.0, 0.0])]
    arrows = [
        {"name": "Feed", "x": [inlet_end + arrow, inlet_end], "y": [inlet_mid, inlet_mid],
         "color": COLORS["feed"]},
        {"name": "Overflow", "x": [0.0, 0.0], "y": [top + pipe, top + pipe + arrow],
         "color": COLORS["product2"]},
        {"name": "Underflow", "x": [0.0, 0.0], "y": [0.0, -arrow], "color": COLORS["product1"]},
    ]
    gap = 0.04 * top
    labels = [
        _label(-r, top + 0.3 * pipe, f"Dc = {fmt(Dc, 'm')}  ", "right"),
        _label(inlet_end, top - Di - gap, f"  Di = {fmt(Di, 'm')}"),
        _label(Do / 2, top + pipe, f"  Do = {fmt(Do, 'm')}"),
        _label(Du / 2, -gap, f"  Du = {fmt(Du, 'm')}"),
        _label(h_line, h / 2.0, f"h = {fmt(h, 'm')}  ", "right"),
        _label(inlet_end + arrow, inlet_mid, "  Feed"),
        _label(0.0, top + pipe + arrow + gap, "Overflow", "center"),
        _label(0.0, -arrow - gap, "Underflow", "center"),
    ]
    return {"kind": "drawing", "title": "Hydrocyclone to scale (side section)",
            "x_title": "Width (m)", "y_title": "Height above the spigot (m)",
            "x_range": [h_line - 1.5 * Dc, inlet_end + arrow + 1.5 * Dc],
            "y_range": [-arrow - 3.0 * gap, top + pipe + arrow + 3.0 * gap],
            "polygons": polygons, "lines": lines, "arrows": arrows, "labels": labels}


def _path(x: list[float], y: list[float]) -> str:
    """SVG path through the points, closed."""
    return "M " + " L ".join(f"{a},{b}" for a, b in zip(x, y)) + " Z"


def drawing_figure(data: Mapping[str, Any]) -> go.Figure:
    """The Plotly figure of a plain drawing: equal scales on both axes, no legend."""
    fig = go.Figure()
    for shape in data["polygons"]:
        fig.add_shape(type="path", path=_path(shape["x"], shape["y"]), fillcolor=shape["fill"],
                      line={"color": shape["line"], "width": 2})
    for line in data["lines"]:
        fig.add_shape(type="line", x0=line["x"][0], y0=line["y"][0], x1=line["x"][1], y1=line["y"][1],
                      line={"color": line["color"], "dash": line["dash"], "width": 1.5})
    for arrow in data["arrows"]:
        fig.add_annotation(x=arrow["x"][1], y=arrow["y"][1], ax=arrow["x"][0], ay=arrow["y"][0],
                           xref="x", yref="y", axref="x", ayref="y", text="", showarrow=True,
                           arrowhead=2, arrowsize=1.2, arrowwidth=2.5, arrowcolor=arrow["color"])
    for label in data["labels"]:
        fig.add_annotation(x=label["x"], y=label["y"], text=label["text"], showarrow=False,
                           xanchor=label["align"], yanchor="middle")
    fig.update_layout(**base_layout(hovermode=False))
    fig.update_layout(title_text=data["title"], showlegend=False, height=DRAWING_HEIGHT)
    fig.update_xaxes(title_text=data["x_title"], range=data["x_range"], showgrid=False)
    fig.update_yaxes(title_text=data["y_title"], range=data["y_range"], scaleanchor="x", scaleratio=1,
                     showgrid=False)
    return fig


def cyclone_drawing(Dc: float, Di: float, Do: float, Du: float, h: float) -> tuple[go.Figure, dict[str, Any]]:
    """A hydrocyclone in side section, to scale (sizes in m): cylinder, cone down to the
    spigot, vortex finder and inlet, each labelled with its size; overflow arrow up,
    underflow arrow down. Returns (fig, data) like ui/charts.py."""
    data = cyclone_geometry(Dc, Di, Do, Du, h)
    return drawing_figure(data), data
