"""Equipment drawings to scale and flowsheet diagrams, made of Plotly shapes.

A drawing function returns (fig, data) like ui/charts.py, and the page shows it with
charts.show_chart. `data` is a plain description (kind "drawing": polygons, lines,
arrows and labels in metres, with their colours) so the report can redraw it.
"""

import math
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
import plotly.graph_objects as go
from scipy.optimize import brentq

from models.flowsheet import Flowsheet, FlowsheetResult, Unit, p80_um
from models.stream import Stream
from models.unit_library import LIBRARY
from ui.charts import add_animation, base_layout
from ui.format import fmt, fmt_pct
from ui.theme import COLORS

PIPE = 0.25  # overflow pipe above the roof, and half the inlet pipe, in cyclone diameters
ARROW = 0.6  # arrow length in cyclone diameters
DRAWING_HEIGHT = 560  # px
CIRCLE_POINTS = 181  # points on a drawn circle or arc
HEAD = 0.1  # share of a dashed arrow drawn solid under its head
BOX = (1.0, 0.5)  # width and height of a unit box in a flowsheet, in drawing units
PAIR_OFFSET = 0.1  # two streams between the same two units are drawn this far off centre
LABEL_GAP = 0.1  # stream label distance from its arrow
FLOWSHEET_MARGIN = (1.3, 0.8)  # space around the units for the labels
FLOWSHEET_HEIGHT = 460  # px
SIZE_UNITS: dict[str, float] = {"um": 1.0, "mm": 1000.0}
SYMBOL = (0.4, 0.16, 0.07)  # half width, half height and rise of a unit symbol in its box
NAME_DROP = 0.17  # unit name below the box centre
ROUND = 0.05  # corner radius of the rounded rectangle
BANK_CELLS = 4  # squares drawn for a flotation bank
MARKER_SIZE = 22  # px of the invisible selection markers
# Symbol of each unit type of models/unit_library.py; other types get a rounded rectangle.
SYMBOLS: dict[str, str] = {"sump": "sump", "cyclone_plitt": "cyclone", "cyclone_simple": "cyclone",
                           "ball_mill": "mill", "screen": "screen", "jaw_crusher": "crusher",
                           "cone_crusher": "crusher", "flotation_bank": "flotation"}


def _polygon(name: str, x: list[float], y: list[float], fill: str = "equipment") -> dict[str, Any]:
    """A closed outline with a fill from ui/theme.py (default the equipment fill)."""
    return {"name": name, "x": x, "y": y, "line": COLORS["feed"], "fill": COLORS[fill]}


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


def segment_angle(fraction: float) -> float:
    """Central angle in radians of the circular segment that fills `fraction` (0 to 1) of
    a circle's area: (angle - sin(angle))/(2*pi) = fraction."""
    if not (math.isfinite(fraction) and 0 <= fraction <= 1):
        raise ValueError(f"The filled fraction must lie between 0 and 1; got {fraction}.")
    if fraction in (0.0, 1.0):
        return 2.0 * math.pi * fraction
    return brentq(lambda a: (a - math.sin(a)) / (2.0 * math.pi) - fraction, 0.0, 2.0 * math.pi,
                  xtol=1e-14)


def mill_section_geometry(Dm: float, Jt: float) -> dict[str, Any]:
    """The plain drawing of a mill in cross section (schematic): the shell, a circle of
    diameter Dm in m, and the charge at rest as the circular segment below a level
    surface whose area is the fraction Jt (0 to 1) of the circle. The centre is at 0."""
    r = Dm / 2.0
    shell = np.linspace(0.0, 2.0 * math.pi, CIRCLE_POINTS)
    half = segment_angle(Jt) / 2.0
    arc = np.linspace(-math.pi / 2.0 - half, -math.pi / 2.0 + half, CIRCLE_POINTS)
    surface = -r * math.cos(half)
    charge = _polygon("Charge", [*(r * np.cos(arc)), r * math.cos(arc[0])],
                      [*(r * np.sin(arc)), r * math.sin(arc[0])], fill="charge")
    margin = 0.25 * Dm
    return {"kind": "drawing", "title": "Mill section (schematic): the charge at rest",
            "x_title": "Width (m)", "y_title": "Height above the mill axis (m)",
            "x_range": [-r - 2.0 * margin, r + 2.0 * margin], "y_range": [-r - margin, r + margin],
            "polygons": [_polygon("Shell", list(r * np.cos(shell)), list(r * np.sin(shell))), charge],
            "lines": [_line([-r, r], [r + 0.5 * margin] * 2)],
            "arrows": [],
            "labels": [_label(0.0, r + 0.5 * margin, f"Dm = {fmt(Dm, 'm')}", "center"),
                       _label(0.0, (surface - r) / 2.0 if Jt > 0 else -r,
                              f"Charge Jt = {fmt_pct(Jt)}", "center"),
                       _label(0.0, r / 2.0, "Schematic, not to the operating shape", "center")]}


def mill_section(Dm: float, Jt: float) -> tuple[go.Figure, dict[str, Any]]:
    """A mill in cross section, labelled schematic: the shell (diameter Dm in m) and the
    charge as a circular segment of area fraction Jt. Returns (fig, data) like ui/charts.py."""
    data = mill_section_geometry(Dm, Jt)
    return drawing_figure(data), data


def _path(x: list[float], y: list[float]) -> str:
    """SVG path through the points, closed."""
    return "M " + " L ".join(f"{a},{b}" for a, b in zip(x, y)) + " Z"


def _label_annotation(label: Mapping[str, Any]) -> dict[str, Any]:
    """The Plotly annotation of a drawing label."""
    return {"x": label["x"], "y": label["y"], "text": label["text"], "showarrow": False,
            "xanchor": label["align"], "yanchor": label.get("valign", "middle")}


def drawing_figure(data: Mapping[str, Any]) -> go.Figure:
    """The Plotly figure of a plain drawing: equal scales on both axes, no legend."""
    fig = go.Figure()
    for shape in data["polygons"]:
        fig.add_shape(type="path", path=_path(shape["x"], shape["y"]), fillcolor=shape["fill"],
                      line={"color": shape["line"], "width": 2})
    for stroke in data.get("strokes", []):
        fig.add_shape(type="path", path=_path(stroke["x"], stroke["y"])[:-2],
                      line={"color": stroke["color"], "width": 1.5})
    for line in data["lines"]:
        fig.add_shape(type="line", x0=line["x"][0], y0=line["y"][0], x1=line["x"][1], y1=line["y"][1],
                      line={"color": line["color"], "dash": line["dash"], "width": 1.5})
    for arrow in data["arrows"]:
        _add_arrow(fig, arrow)
    for label in data["labels"]:
        fig.add_annotation(**_label_annotation(label))
    fig.update_layout(**base_layout(hovermode=False))
    fig.update_layout(title_text=data["title"], showlegend=False,
                      height=data.get("height", DRAWING_HEIGHT))
    axes = data.get("axes", True)
    fig.update_xaxes(title_text=data["x_title"], range=data["x_range"], showgrid=False, visible=axes)
    fig.update_yaxes(title_text=data["y_title"], range=data["y_range"], scaleanchor="x", scaleratio=1,
                     showgrid=False, visible=axes)
    return fig


def _add_arrow(fig: go.Figure, arrow: Mapping[str, Any]) -> None:
    """An arrow along the points (x, y) with its head at the last point; a dashed arrow is a
    dashed line with a solid head."""
    for i in range(len(arrow["x"]) - 2):  # the segments before the last one
        fig.add_shape(type="line", x0=arrow["x"][i], y0=arrow["y"][i], x1=arrow["x"][i + 1], y1=arrow["y"][i + 1],
                      line={"color": arrow["color"], "dash": arrow.get("dash", "solid"), "width": 2.5})
    (x0, x1), (y0, y1) = arrow["x"][-2:], arrow["y"][-2:]
    if arrow.get("dash", "solid") != "solid":
        fig.add_shape(type="line", x0=x0, y0=y0, x1=x1, y1=y1,
                      line={"color": arrow["color"], "dash": arrow["dash"], "width": 2.5})
        x0, y0 = x1 - HEAD * (x1 - x0), y1 - HEAD * (y1 - y0)
    fig.add_annotation(x=x1, y=y1, ax=x0, ay=y0, xref="x", yref="y", axref="x", ayref="y", text="",
                       showarrow=True, arrowhead=2, arrowsize=1.2, arrowwidth=2.5,
                       arrowcolor=arrow["color"])


def cyclone_drawing(Dc: float, Di: float, Do: float, Du: float, h: float) -> tuple[go.Figure, dict[str, Any]]:
    """A hydrocyclone in side section, to scale (sizes in m): cylinder, cone down to the
    spigot, vortex finder and inlet, each labelled with its size; overflow arrow up,
    underflow arrow down. Returns (fig, data) like ui/charts.py."""
    data = cyclone_geometry(Dc, Di, Do, Du, h)
    return drawing_figure(data), data


Point = tuple[float, float]
Routes = Mapping[str, list[Point]]


def stream_label(name: str, stream: Stream, size_unit: str = "um") -> str:
    """A stream's label: its name, then solids in t/h, % solids by mass and P80 in
    `size_unit` ("um" or "mm"); a dash for what an empty stream does not have."""
    p80 = p80_um(stream) / SIZE_UNITS[size_unit]
    solids = stream.percent_solids / 100.0 if stream.solids_tph + stream.water_tph > 0 else None
    return (f"{name}<br>{fmt(stream.solids_tph, 't/h')} · "
            f"{fmt_pct(solids)} solids<br>P80 {fmt(p80, size_unit)}")


def _box_edge(centre: Point, towards: Point) -> Point:
    """Where the line from a unit box's centre towards a point leaves the box."""
    dx, dy = towards[0] - centre[0], towards[1] - centre[1]
    limits = [half / abs(d) for half, d in ((BOX[0] / 2.0, dx), (BOX[1] / 2.0, dy)) if d]
    t = min([1.0, *limits])
    return centre[0] + t * dx, centre[1] + t * dy


def _stream_ends(flowsheet: Flowsheet, positions: Mapping[str, Point]) -> list[tuple[str, str, str]]:
    """Every stream as (name, from, to): positions keys of units, feeds and products."""
    ends = [(name, name, to) for name, (_, to) in flowsheet.feeds.items()]
    return ends + [(l.name, l.from_unit, l.to_unit or l.name) for l in flowsheet.links]


def _arrow_and_label(name: str, start: str, end: str, flowsheet: Flowsheet,
                     positions: Mapping[str, Point], paired: bool) -> tuple[list, list, Point, Point]:
    """Arrow coordinates (x, y) of one stream, clipped at the unit boxes and moved off centre
    when another stream joins the same units, with its label point and the label's side."""
    (x0, y0), (x1, y1) = positions[start], positions[end]
    length = math.hypot(x1 - x0, y1 - y0)
    if length == 0:
        raise ValueError(f"Stream '{name}' starts and ends at the same drawing position.")
    normal = (-(y1 - y0) / length, (x1 - x0) / length)  # to the left of the flow
    shift = PAIR_OFFSET if paired else 0.0
    a = (x0 + shift * normal[0], y0 + shift * normal[1])
    b = (x1 + shift * normal[0], y1 + shift * normal[1])
    a2 = _box_edge(a, b) if start in flowsheet.units else a
    b2 = _box_edge(b, a) if end in flowsheet.units else b
    middle = ((a2[0] + b2[0]) / 2.0 + LABEL_GAP * normal[0], (a2[1] + b2[1]) / 2.0 + LABEL_GAP * normal[1])
    return [a2[0], b2[0]], [a2[1], b2[1]], middle, normal


def _routed_arrow(start: str, end: str, waypoints: list[Point],
                  positions: Mapping[str, Point]) -> tuple[list, list, Point, Point]:
    """Arrow coordinates of a stream routed through `waypoints` (between two unit boxes),
    with its label point under (or over) the middle of the route and the label's side."""
    below = waypoints[0][1] < positions[start][1]
    edge = -BOX[1] / 2.0 if below else BOX[1] / 2.0  # leave and enter the boxes straight down or up
    points = [(waypoints[0][0], positions[start][1] + edge), *waypoints,
              (waypoints[-1][0], positions[end][1] + edge)]
    normal = (0.0, -1.0) if below else (0.0, 1.0)
    middle = ((waypoints[0][0] + waypoints[-1][0]) / 2.0, waypoints[0][1] + LABEL_GAP * normal[1])
    return [p[0] for p in points], [p[1] for p in points], middle, normal


def _stream_colour(name: str, result: FlowsheetResult) -> str:
    """Recycles amber, plant products in the product colours in turn, other streams slate."""
    if name in result.recycles:
        return COLORS["recycle"]
    if name in result.products:
        return COLORS[f"product{result.products.index(name) % 3 + 1}"]
    return COLORS["feed"]


def _side(normal: Point) -> tuple[str, str]:
    """Horizontal and vertical anchor of a label on the `normal` side of its arrow."""
    align = "left" if normal[0] > 0.3 else "right" if normal[0] < -0.3 else "center"
    valign = "bottom" if normal[1] > 0.3 else "top" if normal[1] < -0.3 else "middle"
    return align, valign


def symbol_kind(unit: Unit) -> str:
    """The symbol of a unit: that of its unit-library type (found by its function), else "box"."""
    key = next((k for k, t in LIBRARY.items() if t.function is unit.function), "")
    return SYMBOLS.get(key, "box")


def _closed(points: list[Point]) -> tuple[list[float], list[float]]:
    """x and y of a closed outline through `points`."""
    points = [*points, points[0]]
    return [p[0] for p in points], [p[1] for p in points]


def _rounded(cx: float, cy: float, a: float, b: float) -> list[Point]:
    """Outline points of a rectangle of half sizes a and b with rounded corners."""
    corners = ((a - ROUND, b - ROUND, 0.0), (-a + ROUND, b - ROUND, 90.0), (-a + ROUND, -b + ROUND, 180.0),
               (a - ROUND, -b + ROUND, 270.0))
    return [(cx + x + ROUND * math.cos(math.radians(start + d)), cy + y + ROUND * math.sin(math.radians(start + d)))
            for x, y, start in corners for d in (0.0, 30.0, 60.0, 90.0)]


def _bank(cx: float, cy: float, a: float, b: float) -> tuple[list[Point], list[list[Point]]]:
    """A row of BANK_CELLS small squares: the outline of the row and the walls between the cells."""
    side = min(2.0 * b, 2.0 * a / BANK_CELLS)
    left, right, half = cx - BANK_CELLS * side / 2.0, cx + BANK_CELLS * side / 2.0, side / 2.0
    walls = [[(left + i * side, cy + half), (left + i * side, cy - half)] for i in range(1, BANK_CELLS)]
    return [(left, cy + half), (right, cy + half), (right, cy - half), (left, cy - half)], walls


def unit_symbol_shape(kind: str, cx: float, cy: float) -> tuple[list[Point], list[list[Point]]]:
    """The outline and the inner strokes of a unit symbol centred at (cx, cy): sump trapezoid;
    hydrocyclone inverted triangle under a short rectangle; mill circle with its axis; screen
    slanted parallelogram; crusher inverted trapezoid with a V; flotation bank a row of small
    squares; anything else ("box") a rounded rectangle."""
    a, b, _ = SYMBOL
    if kind == "sump":
        return [(cx - 0.6 * a, cy + b), (cx + 0.6 * a, cy + b), (cx + a, cy - b), (cx - a, cy - b)], []
    if kind == "cyclone":
        r, neck = 0.55 * a, cy + 0.4 * b
        return ([(cx - r, cy + b), (cx + r, cy + b), (cx + r, neck), (cx, cy - b), (cx - r, neck)],
                [[(cx - r, neck), (cx + r, neck)]])
    if kind == "mill":
        circle = [(cx + b * math.cos(t), cy + b * math.sin(t)) for t in np.linspace(0.0, 2.0 * math.pi, 37)[:-1]]
        return circle, [[(cx - 1.6 * b, cy), (cx + 1.6 * b, cy)]]
    if kind == "screen":
        return [(cx - a, cy + b), (cx + a, cy - 0.4 * b), (cx + a, cy - b), (cx - a, cy + 0.4 * b)], []
    if kind == "crusher":
        return ([(cx - 0.7 * a, cy + b), (cx + 0.7 * a, cy + b), (cx + 0.3 * a, cy - b), (cx - 0.3 * a, cy - b)],
                [[(cx - 0.45 * a, cy + b), (cx, cy - 0.5 * b), (cx + 0.45 * a, cy + b)]])
    if kind == "flotation":
        return _bank(cx, cy, a, b)
    return _rounded(cx, cy, a, b), []


def _unit_parts(name: str, unit: Unit, centre: Point) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    """The symbol outline (a polygon), its strokes and the name label of one unit."""
    x, y = centre
    outline, strokes = unit_symbol_shape(symbol_kind(unit), x, y + SYMBOL[2])
    lines = [{"x": [p[0] for p in s], "y": [p[1] for p in s], "color": COLORS["feed"]} for s in strokes]
    return _polygon(name, *_closed(outline)), lines, _label(x, y - NAME_DROP, name, "center")


def flowsheet_geometry(flowsheet: Flowsheet, result: FlowsheetResult, positions: Mapping[str, Point],
                       size_unit: str = "um", title: str = "Flowsheet",
                       routes: Routes | None = None, labels: Mapping[str, str] | None = None) -> dict[str, Any]:
    """The plain drawing of a solved flowsheet: a symbol per unit at its position with its name
    under it, and an arrow per stream labelled with t/h, % solids and P80 (in `size_unit`, "um"
    or "mm"); tear streams dashed, recycle streams amber. `positions` gives (x, y) for every
    unit, feed and product; `routes` gives waypoints for streams drawn round the units (stream
    name -> points between its two ends, models/builder.layout); `labels` replaces the label of
    the streams it names (e.g. with reconciled flows). "points" holds the centre of every unit
    and the middle of every stream ({"kind", "name", "x", "y"}) for selections."""
    routes = routes or {}
    labels_given = labels or {}
    ends = _stream_ends(flowsheet, positions)
    missing = sorted({n for _, a, b in ends for n in (a, b)} - set(positions))
    if missing:
        raise ValueError(f"The flowsheet drawing has no position for {', '.join(missing)}.")
    if size_unit not in SIZE_UNITS:
        raise ValueError(f"Size unit must be one of {', '.join(SIZE_UNITS)}; got '{size_unit}'.")
    pairs = {(a, b) for _, a, b in ends}
    polygons, strokes, labels, arrows, marks = [], [], [], [], []
    for name, unit in flowsheet.units.items():
        polygon, lines, label = _unit_parts(name, unit, positions[name])
        polygons.append(polygon)
        strokes += lines
        labels.append(label)
        marks.append({"kind": "unit", "name": name, "x": positions[name][0], "y": positions[name][1]})
    for name, start, end in ends:
        if name in routes:
            xs, ys, middle, normal = _routed_arrow(start, end, list(routes[name]), positions)
        else:
            xs, ys, middle, normal = _arrow_and_label(name, start, end, flowsheet, positions,
                                                      (end, start) in pairs)
        arrows.append({"name": name, "x": xs, "y": ys, "color": _stream_colour(name, result),
                       "dash": "dash" if name in result.tears else "solid"})
        align, valign = _side(normal)
        text = labels_given.get(name) or stream_label(name, result.streams[name], size_unit)
        labels.append({**_label(*middle, text, align), "valign": valign})
        marks.append({"kind": "stream", "name": name, "x": middle[0] - LABEL_GAP * normal[0],
                      "y": middle[1] - LABEL_GAP * normal[1]})
    points = [*positions.values(), *(p for route in routes.values() for p in route)]
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return {"kind": "drawing", "title": title, "x_title": "", "y_title": "", "axes": False,
            "height": FLOWSHEET_HEIGHT,
            "x_range": [min(xs) - FLOWSHEET_MARGIN[0], max(xs) + FLOWSHEET_MARGIN[0]],
            "y_range": [min(ys) - FLOWSHEET_MARGIN[1], max(ys) + FLOWSHEET_MARGIN[1]],
            "polygons": polygons, "strokes": strokes, "lines": [], "arrows": arrows, "labels": labels,
            "points": marks}


def _hover(mark: Mapping[str, Any], result: FlowsheetResult) -> str:
    """Hover text of a selection point: the stream with its solids, or the unit."""
    if mark["kind"] == "stream":
        return f"{mark['name']}: {fmt(result.streams[mark['name']].solids_tph, 't/h')} (click to inspect)"
    return f"Unit {mark['name']} (click to inspect its feed)"


def flowsheet_diagram(flowsheet: Flowsheet, result: FlowsheetResult, positions: Mapping[str, Point],
                      size_unit: str = "um", title: str = "Flowsheet", routes: Routes | None = None,
                      labels: Mapping[str, str] | None = None) -> tuple[go.Figure, dict[str, Any]]:
    """A solved flowsheet: unit symbols at their positions and stream arrows labelled with t/h,
    % solids and P80; tear streams dashed, recycles in the accent colour (amber); `routes` and
    `labels` as in flowsheet_geometry. Invisible markers at every unit and stream middle carry customdata
    [kind, name] for click selections. Returns (fig, data) like ui/charts.py."""
    data = flowsheet_geometry(flowsheet, result, positions, size_unit, title, routes, labels)
    fig = drawing_figure(data)
    marks = data["points"]
    fig.add_scatter(x=[m["x"] for m in marks], y=[m["y"] for m in marks], mode="markers", showlegend=False,
                    marker={"size": MARKER_SIZE, "opacity": 0, "color": COLORS["feed"]},
                    customdata=[[m["kind"], m["name"]] for m in marks],
                    hovertext=[_hover(m, result) for m in marks], hoverinfo="text", name="Select")
    fig.update_layout(hovermode="closest", clickmode="event+select")
    return fig, data


def replay_label(name: str, flows: Sequence[float]) -> str:
    """A stream label of the convergence replay: its name, then solids in t/h and % solids by mass
    of one pass (`flows` = solids t/h, water t/h, solids by mass %)."""
    solids, _, percent = flows
    fraction = percent / 100.0 if math.isfinite(percent) else None
    return f"{name}<br>{fmt(solids, 't/h')} · {fmt_pct(fraction)} solids"


def _replay_title(title: str, frame: Mapping[str, Any], passes: int) -> str:
    """The title of one replay frame: the pass and the circulating load of each tear stream."""
    loads = ", ".join(f"{name} {fmt_pct(value / 100.0)}" for name, value in frame["circulating_load_pct"].items())
    return f"{title}: pass {frame['pass']} of {passes}" + (f", circulating load {loads}" if loads else "")


def convergence_animation(flowsheet: Flowsheet, result: FlowsheetResult, positions: Mapping[str, Point],
                          frames: Sequence[Mapping[str, Any]], title: str = "Replay convergence",
                          routes: Routes | None = None) -> tuple[go.Figure, dict[str, Any]]:
    """The flowsheet diagram replaying its solution: one frame per pass of models/plant.py
    convergence_frames. Each frame shows that pass's stream labels (solids t/h and % solids) and
    the circulating load of each tear stream in the title. The chart starts at the first pass."""
    drawings = [flowsheet_geometry(flowsheet, result, positions, title=_replay_title(title, f, result.passes),
                                   routes=routes, labels={n: replay_label(n, v) for n, v in f["flows"].items()})
                for f in frames]
    fig = drawing_figure(drawings[0])
    arrows = list(fig.layout.annotations[:len(fig.layout.annotations) - len(drawings[0]["labels"])])
    layouts = [{"name": f"Pass {f['pass']}",
                "layout": {"title": {"text": d["title"]},
                           "annotations": [*arrows, *(_label_annotation(label) for label in d["labels"])]}}
               for f, d in zip(frames, drawings)]
    add_animation(fig, layouts, prefix="", redraw=True, play_label="Replay")
    return fig, {"kind": "replay", "title": title, "passes": [f["pass"] for f in frames]}
