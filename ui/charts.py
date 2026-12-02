"""Every BeneSim chart: one Plotly style, fixed stream colours, units on the axes.

Each chart function returns (fig, data). `data` is the plain data that was drawn
(kind, titles, log flags and series as lists), so the report generator can redraw it.
Series specs are either a list of y values or a dict with "y" and optional "x",
"role" (a stream colour name from ui/theme.py, e.g. "feed", "product1", "recycle"),
"markers" (True for book or measured data), "hollow" (True for open markers, e.g. flagged
points) and "dash". Line charts may carry "bands": shaded zones, each a dict with "name",
"role" and either "y0" and "y1" (a horizontal zone) or "x0" and "x1" (a vertical zone).
"""

import math
import re
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from models.stream import Stream
from ui.format import fmt, unit_symbol
from ui.theme import COLORS, CONTOUR_SCALE, FONT_SIZES, SERIES_ORDER, rgba

SIZE_TITLE = "Particle size (um)"
HOLLOW = "circle-open"  # marker symbol of flagged points
BASE_MARKER = "Base case"  # name of the marked point of a contour map

PLOT_CONFIG: dict[str, Any] = {
    "displaylogo": False,
    "modeBarButtonsToRemove": [
        "select2d",
        "lasso2d",
        "autoScale2d",
        "toggleSpikelines",
        "hoverClosestCartesian",
        "hoverCompareCartesian",
    ],
    "toImageButtonOptions": {"format": "png", "scale": 3, "filename": "benesim_chart"},
}

SeriesSpec = Sequence[float] | Mapping[str, Any]
CHART_FONT = "Inter, sans-serif"  # served by the app (static/fonts)


def base_layout(hovermode: str | bool = "x unified") -> dict[str, Any]:
    """Return the shared Plotly layout: Inter labels, a left title with the legend under it (both
    in the top margin, so a long legend never covers the title), light grid, thin axis lines,
    outside ticks, white hover labels and powers of ten for very large or small numbers.

    No "hoverformat" on the axes: in this Plotly version it also formats the tick labels
    (giving "10.00" and "0.000001000")."""
    axis = {
        "showgrid": True,
        "gridcolor": COLORS["grid"],
        "zeroline": False,
        "showline": True,
        "linecolor": COLORS["grid"],
        "ticks": "outside",
        "tickcolor": COLORS["grid"],
        "ticklen": 4,
        "automargin": True,
        "title": {"font": {"size": FONT_SIZES["chart_label"]}, "standoff": 8},
    }
    return {
        "font": {"family": CHART_FONT, "size": FONT_SIZES["chart_label"]},
        "title": {"font": {"family": CHART_FONT, "size": FONT_SIZES["chart_title"], "weight": 600},
                  "x": 0, "xanchor": "left", "xref": "paper", "y": 0.985, "yanchor": "top", "yref": "container"},
        "legend": {"orientation": "h", "yanchor": "top", "y": 0.91, "yref": "container", "xanchor": "left",
                   "x": 0, "font": {"size": FONT_SIZES["chart_label"] - 1}},
        "hovermode": hovermode,
        "hoverlabel": {"bgcolor": "white", "bordercolor": COLORS["border"], "font": {"family": CHART_FONT,
                       "size": FONT_SIZES["chart_label"], "color": COLORS["text"]}},
        "margin": {"l": 10, "r": 10, "t": 96, "b": 10},
        "barcornerradius": 4,
        "xaxis": dict(axis),
        "yaxis": dict(axis),
    }


def page_colour(alpha: float = 1.0) -> str:
    """The page background of the theme the viewer uses (light, or dark) as rgba with opacity
    `alpha`, e.g. for label boxes that must hide the lines behind them in both themes."""
    dark = st.context.theme.type == "dark"
    return rgba(COLORS["page_dark" if dark else "page_light"], alpha)


def number_format(values: Sequence[Any]) -> dict[str, Any]:
    """Powers of ten on an axis whose numbers are tiny or huge (e.g. forces of 1e-11 N), otherwise
    Plotly's plain numbers."""
    numbers = [abs(float(v)) for v in values if isinstance(v, (int, float)) and math.isfinite(v) and v != 0]
    if numbers and (max(numbers) < 1e-3 or max(numbers) >= 1e6):
        return {"exponentformat": "power", "showexponent": "all"}
    return {}


def axis_type(values: Sequence[Any], log: bool) -> str:
    """Plotly axis type: "log", "category" for text labels, otherwise "-" (Plotly decides).
    Forcing "linear" on text labels draws nothing (the blank bar charts found in the review)."""
    if log:
        return "log"
    return "category" if any(isinstance(v, str) for v in values) else "-"


def chart_config(title: str) -> dict[str, Any]:
    """Return PLOT_CONFIG with the PNG download named after the chart title."""
    name = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_") or "benesim_chart"
    image = {**PLOT_CONFIG["toImageButtonOptions"], "filename": name}
    return {**PLOT_CONFIG, "toImageButtonOptions": image}


CHART_HEIGHT, WHAT_IF_HEIGHT = 420, 320  # px: main charts, and what-if charts (titles "What if...")


def chart_height(fig: go.Figure, title: str) -> None:
    """Give a chart without a height of its own the design height: 320 px for a what-if chart (its
    title starts with "What if"), 420 px for every other chart."""
    if fig.layout.height is None:
        fig.update_layout(height=WHAT_IF_HEIGHT if title.lower().startswith("what if") else CHART_HEIGHT)


def show_chart(fig: go.Figure, data: Mapping[str, Any], key: str | None = None) -> None:
    """Draw a chart made by this module, at its design height (chart_height), so it follows the
    light and dark theme."""
    chart_height(fig, data["title"])
    st.plotly_chart(fig, theme="streamlit", config=chart_config(data["title"]), key=key)


def select_chart(fig: go.Figure, data: Mapping[str, Any], key: str) -> list[dict[str, Any]]:
    """Draw a chart like show_chart whose points can be clicked; returns the selected points
    (each with its "customdata"), an empty list when nothing is selected."""
    event = st.plotly_chart(fig, theme="streamlit", config=chart_config(data["title"]), key=key,
                            on_select="rerun", selection_mode="points")
    return list(event.selection.points) if event and event.selection else []


# Sankey colours by node and link kind (models/plant.sankey_data).
SANKEY_NODE_ROLES: dict[str, str] = {"feed": "feed", "unit": "product1", "product": "product3", "water": "water"}
SANKEY_LINK_ROLES: dict[str, str] = {"feed": "feed", "internal": "product1", "recycle": "recycle",
                                     "product": "product3", "water": "water"}
LINK_ALPHA = 0.45
BAND_ALPHA = 0.12  # opacity of the shaded zones of a line chart


def _rgba(colour: str, alpha: float) -> str:
    """A "#RRGGBB" colour of ui/theme.py as rgba with opacity `alpha`."""
    red, green, blue = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
    return f"rgba({red}, {green}, {blue}, {alpha})"


SANKEY_MIDDLE, SANKEY_ZIGZAG = 0.4, 0.1  # units sit in turn this far above and below 0.4 of the height
SANKEY_HEIGHT, SANKEY_LOOPS = 500, 80  # px: the chart, and the margin under it for the recycle loops
SANKEY_PRODUCTS = (0.55, 0.95)  # height band of the products, under the units, so the product labels
# (drawn left of their nodes) do not run into the label of the last unit


def _spread(column: Sequence[int], flows: Sequence[float], band: tuple[float, float]) -> dict[int, float]:
    """Heights (0-1) of the nodes `column` in `band`, each in a slot as tall as its share of the
    column's flow (evenly when there is none), so big nodes do not cover small ones."""
    weights = [flows[i] for i in column] if sum(flows[i] for i in column) > 0 else [1.0] * len(column)
    total, done, heights = sum(weights), 0.0, {}
    for i, w in zip(column, weights):
        heights[i] = band[0] + (band[1] - band[0]) * (done + w / 2.0) / total
        done += w
    return heights


def sankey_positions(nodes: Sequence[Mapping[str, Any]], links: Sequence[Mapping[str, Any]],
                     order: Sequence[str] | None = None) -> tuple[list[float], list[float]]:
    """Fixed x and y (0-1) of the Sankey nodes of models/plant.sankey_data: feeds and water added
    near the left edge (0.02), units from 0.2 to 0.8 in calculation order `order` (default: their
    order in `nodes`), products near the right edge (0.98); the feeds spread over the height and the
    products over the lower band SANKEY_PRODUCTS, by their flows in `links`; the units in turn above
    and below 0.4 of the height, so the recycle loops (drawn under the nodes) have room."""
    units = [n["name"] for n in nodes if n["kind"] == "unit"]
    rank = {name: i for i, name in enumerate([u for u in (order or []) if u in units] or units)}
    left = [i for i, n in enumerate(nodes) if n["kind"] in ("feed", "water")]
    right = [i for i, n in enumerate(nodes) if n["kind"] == "product"]
    flows = [max(sum(l["value"] for l in links if l["target"] == i), sum(l["value"] for l in links if l["source"] == i))
             for i in range(len(nodes))]
    x, y = [0.5] * len(nodes), [0.5] * len(nodes)
    for column, edge, band in ((left, 0.02, (0.05, 0.95)), (right, 0.98, SANKEY_PRODUCTS)):
        for i, height in _spread(column, flows, band).items():
            x[i], y[i] = edge, height
    for i, n in enumerate(nodes):
        if n["kind"] == "unit":
            r = rank[n["name"]]
            x[i] = 0.2 + 0.6 * r / max(1, len(units) - 1) if len(units) > 1 else 0.5
            y[i] = SANKEY_MIDDLE + (SANKEY_ZIGZAG if r % 2 else -SANKEY_ZIGZAG)
    return x, y


def sankey_chart(sankey: Mapping[str, Any], title: str, unit: str = "t/h",
                 order: Sequence[str] | None = None) -> tuple[go.Figure, dict[str, Any]]:
    """A Sankey diagram of models/plant.sankey_data: nodes coloured by kind (feeds slate,
    units teal, products blue, water added light blue), links by kind (recycles amber), and
    hover with the stream name and its flow in `unit`. The nodes have fixed places
    (sankey_positions, units in calculation order `order`), so recycle loops stay inside the chart."""
    nodes, links = sankey["nodes"], [l for l in sankey["links"] if l["value"] > 0]
    data = {"kind": "sankey", "title": title, "nodes": [dict(n) for n in nodes], "links": [dict(l) for l in links]}
    x, y = sankey_positions(nodes, links, order)
    fig = go.Figure(go.Sankey(
        arrangement="fixed",
        node={"label": [n["name"] for n in nodes], "pad": 24, "thickness": 18, "x": x, "y": y,
              "color": [COLORS[SANKEY_NODE_ROLES[n["kind"]]] for n in nodes],
              "customdata": [n["kind"] for n in nodes], "hovertemplate": "%{label} (%{customdata})<extra></extra>"},
        link={"source": [l["source"] for l in links], "target": [l["target"] for l in links],
              "value": [l["value"] for l in links],
              "color": [_rgba(COLORS[SANKEY_LINK_ROLES[l["kind"]]], LINK_ALPHA) for l in links],
              "customdata": [f"{l['stream']} ({l['kind']}): {fmt(l['value'], unit)}" for l in links],
              "hovertemplate": "%{customdata}<extra></extra>"},
        textfont={"size": 13}))
    fig.update_layout(**base_layout(hovermode="closest"))
    fig.update_layout(title_text=title, height=SANKEY_HEIGHT, margin={"r": 40, "b": SANKEY_LOOPS})
    return fig, data


def _plain(values: Sequence[Any]) -> list[Any]:
    """Turn an array of numbers or labels into a plain list."""
    return [v if isinstance(v, str) else float(v) for v in values]


def _series(name: str, spec: SeriesSpec, index: int, x: Sequence[float] | None) -> dict[str, Any]:
    """Normalise one series spec into the plain series dict stored in `data`."""
    options: Mapping[str, Any] = spec if isinstance(spec, Mapping) else {"y": spec}
    xs = options.get("x", x)
    if xs is None or len(xs) != len(options["y"]):
        raise ValueError(f"Chart series '{name}' needs x and y values of the same length.")
    role = options.get("role") or SERIES_ORDER[index % len(SERIES_ORDER)]
    if role not in COLORS:
        raise ValueError(f"Chart series '{name}' has unknown colour role '{role}'.")
    dashed = options.get("dash", role == "recycle")
    series = {
        "name": name,
        "x": _plain(xs),
        "y": _plain(options["y"]),
        "color": COLORS[role],
        "dash": "dash" if dashed else "solid",
        "mode": "markers" if options.get("markers", False) else "lines",
    }
    return {**series, "symbol": HOLLOW} if options.get("hollow", False) else series


def _xy_data(kind: str, title: str, x_title: str, y_title: str, series: list[dict[str, Any]],
             log_x: bool = False, log_y: bool = False) -> dict[str, Any]:
    """Collect the plain description of an x-y chart."""
    return {"kind": kind, "title": title, "x_title": unit_symbol(x_title),
            "y_title": unit_symbol(y_title), "log_x": log_x, "log_y": log_y, "series": series}


def _scatter(s: Mapping[str, Any]) -> go.Scatter:
    """The Plotly line or marker trace of one plain series."""
    return go.Scatter(name=s["name"], x=s["x"], y=s["y"], mode=s["mode"],
                      line={"color": s["color"], "dash": s["dash"], "width": 2.5},
                      marker={"color": s["color"], "size": s.get("size", 8), "symbol": s.get("symbol", "circle")})


def figure_from_data(data: Mapping[str, Any]) -> go.Figure:
    """Build the Plotly figure for a line or bar chart description."""
    fig = go.Figure()
    for s in data["series"]:
        if data["kind"] == "bar":
            fig.add_bar(name=s["name"], x=s["x"], y=s["y"], marker_color=s["color"])
        else:
            fig.add_trace(_scatter(s))
    for band in data.get("bands", []):
        shade = fig.add_vrect if band["axis"] == "x" else fig.add_hrect
        low, high = (band["x0"], band["x1"]) if band["axis"] == "x" else (band["y0"], band["y1"])
        shade(low, high, fillcolor=band["color"], line_width=0, layer="below", annotation_text=band["name"],
              annotation_position="top left")
    fig.update_layout(**base_layout("x unified" if data["kind"] == "line" else "closest"))
    fig.update_layout(title_text=data["title"], showlegend=len(data["series"]) > 1)
    xs = [v for s in data["series"] for v in s["x"]]
    ys = [v for s in data["series"] for v in s["y"]]
    fig.update_xaxes(title_text=data["x_title"], type=axis_type(xs, data["log_x"]), **number_format(xs))
    fig.update_yaxes(title_text=data["y_title"], type=axis_type(ys, data["log_y"]), **number_format(ys))
    return fig


def size_curve_chart(curves: Mapping[str, SeriesSpec], log_x: bool = True,
                     title: str = "Particle size distribution",
                     x_title: str = SIZE_TITLE) -> tuple[go.Figure, dict[str, Any]]:
    """Cumulative % passing against particle size; each spec gives "x" in the unit of
    x_title (um by default) and "y" in %."""
    series = [_series(name, spec, i, None) for i, (name, spec) in enumerate(curves.items())]
    data = _xy_data("line", title, x_title, "Cumulative passing (%)", series, log_x=log_x)
    return figure_from_data(data), data


def _band(spec: Mapping[str, Any]) -> dict[str, Any]:
    """A shaded zone of a line chart: name, axis ("x" for x0-x1, "y" for y0-y1), limits and
    its role's colour, mostly transparent."""
    if spec["role"] not in COLORS:
        raise ValueError(f"Chart band '{spec['name']}' has unknown colour role '{spec['role']}'.")
    axis = "x" if "x0" in spec else "y"
    return {"name": spec["name"], "axis": axis, f"{axis}0": float(spec[f"{axis}0"]),
            f"{axis}1": float(spec[f"{axis}1"]), "color": _rgba(COLORS[spec["role"]], BAND_ALPHA)}


def line_chart(x: Sequence[float], series: Mapping[str, SeriesSpec], x_title: str, y_title: str,
               log_x: bool = False, title: str | None = None, log_y: bool = False,
               bands: Sequence[Mapping[str, Any]] = ()) -> tuple[go.Figure, dict[str, Any]]:
    """Lines (or markers) of several series against a shared x; titles carry units. `bands`
    shades zones (each with "name", a colour "role" and "y0", "y1" or "x0", "x1")."""
    items = [_series(name, spec, i, x) for i, (name, spec) in enumerate(series.items())]
    chart_title = title or f"{y_title.split(' (')[0]} against {x_title.split(' (')[0].lower()}"
    data = _xy_data("line", chart_title, x_title, y_title, items, log_x=log_x, log_y=log_y)
    if bands:
        data["bands"] = [_band(b) for b in bands]
    return figure_from_data(data), data


def bar_chart(labels: Sequence[str], values: Sequence[float] | Mapping[str, SeriesSpec], title: str,
              x_title: str = "", y_title: str = "") -> tuple[go.Figure, dict[str, Any]]:
    """Bars for each label; pass a dict of series for grouped bars."""
    groups = values if isinstance(values, Mapping) else {title: values}
    series = [_series(name, spec, i, labels) for i, (name, spec) in enumerate(groups.items())]
    data = _xy_data("bar", title, x_title, y_title, series)
    return figure_from_data(data), data


def partition_chart(sizes: Sequence[float], curves: Mapping[str, SeriesSpec],
                    points: Mapping[str, SeriesSpec] | None = None,
                    title: str = "Partition curve",
                    y_title: str = "Partition to underflow (%)",
                    x_title: str = SIZE_TITLE) -> tuple[go.Figure, dict[str, Any]]:
    """Partition curve against size (log axis, um unless x_title says otherwise): model
    curves as lines, book points as markers."""
    lines = [_series(name, spec, i, sizes) for i, (name, spec) in enumerate(curves.items())]
    marks = []
    for j, (name, spec) in enumerate((points or {}).items()):
        options = dict(spec) if isinstance(spec, Mapping) else {"y": spec}
        marks.append(_series(name, {**options, "markers": True}, len(lines) + j, sizes))
    data = _xy_data("line", title, x_title, y_title, lines + marks, log_x=True)
    return figure_from_data(data), data


def donut_chart(labels: Sequence[str], values: Sequence[float], roles: Sequence[str],
                title: str) -> tuple[go.Figure, dict[str, Any]]:
    """A donut of shares, e.g. book check statuses; `roles` are colour names from ui/theme.py."""
    colors = [COLORS[r] for r in roles]
    data = {"kind": "donut", "title": title, "labels": list(labels), "values": _plain(values),
            "colors": colors}
    fig = go.Figure(go.Pie(labels=data["labels"], values=data["values"], hole=0.6, sort=False,
                           marker={"colors": colors}, textinfo="value"))
    fig.update_layout(**base_layout(hovermode="closest"))
    fig.update_layout(title_text=title)
    return fig, data


def _cells(rows: Sequence[Sequence[float]]) -> list[list[float | None]]:
    """A 2-D array as plain lists, NaN (no result) as None so the map leaves a gap."""
    return [[None if v is None or v != v else float(v) for v in row] for row in rows]


def contour_figure(data: Mapping[str, Any]) -> go.Figure:
    """The Plotly contour map of a stored "contour" description (see contour_chart)."""
    fig = go.Figure(go.Contour(
        x=data["x"], y=data["y"], z=data["z"], colorscale=data["scale"],
        connectgaps=False, contours={"showlabels": True, "labelfont": {"size": FONT_SIZES["chart_label"] - 1}},
        colorbar={"title": {"text": data["z_title"], "side": "right"}}, name=data["z_title"],
        hovertemplate=f"{data['x_title']}: %{{x:,.4r}}<br>{data['y_title']}: %{{y:,.4r}}<br>"
                      f"{data['z_title']}: %{{z:,.4r}}<extra></extra>"))
    fig.add_scatter(x=[data["base"][0]], y=[data["base"][1]], mode="markers", name=data.get("marker", BASE_MARKER),
                    marker={"color": data["base_color"], "size": 11, "symbol": "x",
                            "line": {"color": COLORS["surface"], "width": 1}})
    fig.update_layout(**base_layout(hovermode="closest"))
    fig.update_layout(title_text=data["title"], showlegend=True)
    fig.update_xaxes(title_text=data["x_title"], type=axis_type(data["x"], data["log_x"]))
    fig.update_yaxes(title_text=data["y_title"], type=axis_type(data["y"], data["log_y"]))
    return fig


def contour_chart(x: Sequence[float], y: Sequence[float], z: Sequence[Sequence[float]], base: Sequence[float],
                  x_title: str, y_title: str, z_title: str, title: str, log_x: bool = False,
                  log_y: bool = False, marker: str = BASE_MARKER) -> tuple[go.Figure, dict[str, Any]]:
    """A contour map of z[j][i] at x[i] and y[j] (NaN leaves a gap) with the point `base` (x, y)
    marked and named `marker` (the base case by default); one-hue scale of ui/theme.py, titles
    with units."""
    data = {"kind": "contour", "title": title, "x_title": unit_symbol(x_title), "y_title": unit_symbol(y_title),
            "z_title": unit_symbol(z_title), "x": _plain(x), "y": _plain(y), "z": _cells(z),
            "base": _plain(base), "log_x": log_x, "log_y": log_y, "scale": [list(step) for step in CONTOUR_SCALE],
            "base_color": COLORS["extra"], "marker": marker}
    return contour_figure(data), data


def scatter_figure(data: Mapping[str, Any]) -> go.Figure:
    """Markers of each group, coloured by their colour values on the one-hue scale (one colour bar
    for all groups), with the hover text of each point."""
    values = [v for s in data["series"] for v in s["c"]]
    low, high = (min(values), max(values)) if values else (0.0, 1.0)
    fig = go.Figure()
    for k, s in enumerate(data["series"]):
        marker = {"color": s["c"], "colorscale": data["scale"], "cmin": low, "cmax": high,
                  "size": 10 if s["symbol"].startswith("x") else 14,
                  "symbol": s["symbol"], "line": {"width": 1, "color": data["edge"]}, "showscale": k == 0,
                  "colorbar": {"title": {"text": data["c_title"], "side": "right"}, "thickness": 12}}
        fig.add_trace(go.Scatter(name=s["name"], x=s["x"], y=s["y"], mode="markers", marker=marker,
                                 hovertext=s["hover"], hoverinfo="text"))
    fig.update_layout(**base_layout("closest"))
    fig.update_layout(title_text=data["title"], showlegend=len(data["series"]) > 1)
    xs = [v for s in data["series"] for v in s["x"]]
    ys = [v for s in data["series"] for v in s["y"]]
    fig.update_xaxes(title_text=data["x_title"], type=axis_type(xs, data["log_x"]), **number_format(xs))
    fig.update_yaxes(title_text=data["y_title"], type=axis_type(ys, data["log_y"]), **number_format(ys))
    return fig


def scatter_chart(groups: Mapping[str, Mapping[str, Any]], x_title: str, y_title: str, c_title: str,
                  title: str) -> tuple[go.Figure, dict[str, Any]]:
    """Points in groups (e.g. meets / fails), each group {"x", "y", "c" (colour values), "hover"
    (one text per point), "symbol" (a Plotly marker symbol)}; the colour is the one-hue scale of
    ui/theme.py with the colour bar titled `c_title`; titles carry units."""
    series = [{"name": name, "x": _plain(g["x"]), "y": _plain(g["y"]), "c": _plain(g["c"]),
               "hover": [str(h) for h in g["hover"]], "symbol": g.get("symbol", "circle")}
              for name, g in groups.items()]
    data = {"kind": "scatter", "title": title, "x_title": unit_symbol(x_title), "y_title": unit_symbol(y_title),
            "c_title": unit_symbol(c_title), "log_x": False, "log_y": False, "series": series,
            "scale": [list(step) for step in CONTOUR_SCALE], "edge": COLORS["feed"]}
    return scatter_figure(data), data


def hbar_figure(data: Mapping[str, Any]) -> go.Figure:
    """The Plotly horizontal bars of a stored "hbar" description (see tornado_chart)."""
    fig = go.Figure()
    for s in data["series"]:
        fig.add_bar(name=s["name"], y=s["x"], x=s["y"], orientation="h", marker_color=s["color"],
                    hovertemplate="%{y}: %{x:+,.4r}<extra>" + s["name"] + "</extra>")
    fig.update_layout(**base_layout(hovermode="closest"))
    fig.update_layout(title_text=data["title"], barmode="overlay", showlegend=True)
    fig.update_xaxes(title_text=data["x_title"], zeroline=True, zerolinecolor=data["zero_color"])
    fig.update_yaxes(title_text=data["y_title"], autorange="reversed")
    return fig


def tornado_chart(labels: Sequence[str], low: Sequence[float], high: Sequence[float], low_name: str,
                  high_name: str, x_title: str, title: str) -> tuple[go.Figure, dict[str, Any]]:
    """A tornado chart: for each label (largest swing first, at the top) a bar of the change in
    the metric at the low value (teal) and at the high value (amber) of the parameter."""
    series = [_series(low_name, {"y": low, "role": "product1"}, 0, labels),
              _series(high_name, {"y": high, "role": "product2"}, 1, labels)]
    data = {**_xy_data("hbar", title, x_title, "Parameter", series), "zero_color": COLORS["feed"]}
    return hbar_figure(data), data


# ---- Animated charts: Plotly frames with a Play button and a slider; they start paused -------------

FRAME_MS = 600  # time each frame is shown while playing
TRANSITION_MS = 300  # smooth move between frames of an x-y chart
ANIMATION_MARGIN_B = 120  # room under the plot for the buttons and the slider
COLUMN_M = 1.0  # depth of the settling column drawn by settling_animation (a drawing choice)
PARTICLE_SIZE = 14  # marker size of the falling particles


def animation_controls(names: Sequence[str], prefix: str, redraw: bool = False,
                       play_label: str = "Play") -> dict[str, Any]:
    """Layout of an animation's Play and Pause buttons and its frame slider (labelled `names`,
    the current one shown after `prefix`). `redraw` is needed when frames change the layout
    (titles, annotations); then frames jump instead of gliding."""
    play = {"frame": {"duration": FRAME_MS, "redraw": redraw}, "fromcurrent": True, "mode": "immediate",
            "transition": {"duration": 0 if redraw else TRANSITION_MS, "easing": "cubic-in-out"}}
    jump = {"frame": {"duration": 0, "redraw": redraw}, "transition": {"duration": 0}, "mode": "immediate"}
    return {
        "updatemenus": [{"type": "buttons", "direction": "left", "showactive": False, "x": 0, "xanchor": "left",
                         "y": 0, "yanchor": "top", "pad": {"t": 62, "r": 10},
                         "buttons": [{"label": play_label, "method": "animate", "args": [None, play]},
                                     {"label": "Pause", "method": "animate", "args": [[None], jump]}]}],
        "sliders": [{"active": 0, "x": 0.22, "len": 0.78, "y": 0, "yanchor": "top", "pad": {"t": 46},
                     "currentvalue": {"prefix": prefix, "font": {"size": FONT_SIZES["chart_label"]}},
                     "steps": [{"label": n, "method": "animate", "args": [[n], jump]} for n in names]}],
    }


def add_animation(fig: go.Figure, frames: Sequence[Mapping[str, Any]], prefix: str, redraw: bool = False,
                  play_label: str = "Play") -> go.Figure:
    """Give `fig` its frames ({"name", and "data" (traces) and/or "layout"}) with the Play and Pause
    buttons and the slider; the figure shows its own state until Play is pressed."""
    if len(frames) < 2:
        raise ValueError(f"An animated chart needs at least 2 frames; got {len(frames)}.")
    fig.frames = [go.Frame(name=f["name"], data=f.get("data"), layout=f.get("layout")) for f in frames]
    fig.update_layout(**animation_controls([f["name"] for f in frames], prefix, redraw, play_label))
    fig.update_layout(margin={"b": ANIMATION_MARGIN_B})
    return fig


def _axis_range(values: Sequence[Any], log: bool) -> list[float] | None:
    """A fixed axis range round all finite numbers of all frames (log10 units on a log axis), 5 %
    padding; None for category labels."""
    numbers = [float(v) for v in values if isinstance(v, (int, float)) and math.isfinite(v) and (v > 0 or not log)]
    if not numbers:
        return None
    low, high = min(numbers), max(numbers)
    if log:
        low, high = math.log10(low), math.log10(high)
    pad = 0.05 * (high - low) or 0.5
    return [low - pad, high + pad]


def animation_figure(data: Mapping[str, Any]) -> go.Figure:
    """The Plotly figure of a stored "animation" description (see animated_chart)."""
    first = data["frames"][0]["series"]
    fig = figure_from_data({**data, "kind": "line", "series": first})
    fig.update_layout(hovermode="closest", showlegend=True)
    for axis, update in (("x", fig.update_xaxes), ("y", fig.update_yaxes)):
        if data[f"{axis}_range"] is not None:
            update(range=data[f"{axis}_range"], autorange=False)
    frames = [{"name": f["name"], "data": [_scatter(s) for s in f["series"]]} for f in data["frames"]]
    return add_animation(fig, frames, data["prefix"])


def animated_chart(frames: Sequence[Mapping[str, Any]], x_title: str, y_title: str, title: str, prefix: str,
                   log_x: bool = False, log_y: bool = False, x_range: Sequence[float] | None = None,
                   y_range: Sequence[float] | None = None) -> tuple[go.Figure, dict[str, Any]]:
    """An x-y chart that steps through `frames`, each {"name": slider label, "series": {name: spec},
    optional "x": shared x}; every frame holds the same series in the same order. The axes stay
    fixed (`x_range`, `y_range` in axis units, log10 on a log axis; by default round all frames).
    Series specs may carry "size", the marker size."""
    plain = []
    for f in frames:
        series = []
        for i, (name, spec) in enumerate(f["series"].items()):
            item = _series(name, spec, i, f.get("x"))
            series.append({**item, "size": spec["size"]} if isinstance(spec, Mapping) and "size" in spec else item)
        plain.append({"name": str(f["name"]), "series": series})
    if len(plain) < 2:
        raise ValueError(f"An animated chart needs at least 2 frames; got {len(plain)}.")
    xs = [v for f in plain for s in f["series"] for v in s["x"]]
    ys = [v for f in plain for s in f["series"] for v in s["y"] if v is not None]
    data = {**_xy_data("animation", title, x_title, y_title, plain[0]["series"], log_x, log_y),
            "frames": plain, "prefix": prefix,
            "x_range": list(x_range) if x_range is not None else _axis_range(xs, log_x),
            "y_range": list(y_range) if y_range is not None else _axis_range(ys, log_y)}
    return animation_figure(data), data


def _passing(stream: Stream) -> np.ndarray:
    """% passing at each mesh; empty (NaN) for a stream without solids."""
    return stream.passing if stream.solids_tph > 0 else np.full(stream.grid.n, np.nan)


def settling_animation(particles: Mapping[str, float], height_m: float = COLUMN_M,
                       n_frames: int = 16) -> tuple[go.Figure, dict[str, Any]]:
    """Particles (label -> terminal velocity in m/s, from models/settling.py) falling from the top of
    a still column `height_m` deep at constant velocity; the frames run until the slowest particle
    reaches the bottom, so the slider shows who arrives first."""
    if not particles or any(not (math.isfinite(v) and v > 0) for v in particles.values()):
        raise ValueError("Every particle needs a terminal velocity above 0 m/s.")
    labels = list(particles)
    frames = []
    for t in np.linspace(0.0, height_m / min(particles.values()), n_frames):
        series = {label: {"x": [label], "y": [min(v * t, height_m)], "role": SERIES_ORDER[i % len(SERIES_ORDER)],
                          "markers": True, "size": PARTICLE_SIZE} for i, (label, v) in enumerate(particles.items())}
        series["Bottom of the column"] = {"x": labels, "y": [height_m] * len(labels), "role": "feed", "dash": True}
        frames.append({"name": fmt(float(t), "s"), "series": series})
    return animated_chart(frames, "Particle (-)", "Depth below the surface (m)", prefix="Time: ",
                          title=f"Settling race in a {fmt(height_m, 'm')} column",
                          y_range=[1.08 * height_m, -0.08 * height_m])


def cyclone_animation(feed: Stream, runs: Sequence[tuple[float, Stream, Stream, Mapping[str, Any]]],
                      roles: Mapping[str, str]) -> tuple[go.Figure, dict[str, Any]]:
    """The partition curve (first particle type) and the size curves of the feed and both products, one
    frame per spigot diameter: `runs` holds (Du in m, underflow, overflow, results) of
    models/cyclone.py cyclone_plitt; `roles` gives the colour of "Feed", "Underflow" and "Overflow"."""
    frames = []
    for du, underflow, overflow, r in runs:
        series = {"Partition to underflow": {"x": feed.grid.rep, "y": 100.0 * np.asarray(r["c"])[:, 0],
                                             "role": "extra"},
                  **{f"{name} passing": {"x": s.grid.meshes, "y": _passing(s), "role": roles[name]}
                     for name, s in (("Feed", feed), ("Underflow", underflow), ("Overflow", overflow))}}
        frames.append({"name": fmt(du, "m"), "series": series})
    return animated_chart(frames, SIZE_TITLE, "Partition or cumulative passing (%)", log_x=True,
                          prefix="Spigot diameter Du: ", y_range=[-5.0, 105.0],
                          title="Partition curve and product sizes as the spigot diameter grows")


def mill_animation(feed: Stream, runs: Sequence[tuple[float, Stream]]) -> tuple[go.Figure, dict[str, Any]]:
    """The mill product size curve, one frame per net power: `runs` holds (net power in kW, product)
    of the ball-mill model; the feed curve stays for comparison."""
    frames = [{"name": fmt(power, "kW"),
               "series": {"Feed": {"x": feed.grid.meshes, "y": _passing(feed), "role": "feed"},
                          "Product": {"x": product.grid.meshes, "y": _passing(product), "role": "product1"}}}
              for power, product in runs]
    return animated_chart(frames, SIZE_TITLE, "Cumulative passing (%)", log_x=True, prefix="Net power: ",
                          y_range=[-5.0, 105.0], title="Mill product getting finer as the net power rises")


def flotation_animation(cells: pd.DataFrame) -> tuple[go.Figure, dict[str, Any]]:
    """Cumulative metal recovery and concentrate grade cell by cell along a flotation bank: frame k
    shows cells 1 to k of the bank results ("cell", "cum_recovery_pct", "cum_grade_pct")."""
    frames = []
    for k in range(1, len(cells) + 1):
        part = cells.iloc[:k]
        frames.append({"name": f"Cell {k}", "x": part["cell"],
                       "series": {"Cumulative metal recovery": {"y": part["cum_recovery_pct"], "role": "product1"},
                                  "Cumulative concentrate grade": {"y": part["cum_grade_pct"], "role": "product2"}}})
    return animated_chart(frames, "Cell (-)", "Recovery and grade (%)", prefix="Up to ",
                          x_range=[0.5, len(cells) + 0.5],
                          y_range=_axis_range([*cells["cum_recovery_pct"], *cells["cum_grade_pct"], 0.0], False),
                          title="Cumulative recovery and grade, cell by cell")


def jig_animation(names: Sequence[str], heights: Sequence[float],
                  profiles: Sequence[tuple[float, np.ndarray]]) -> tuple[go.Figure, dict[str, Any]]:
    """The volume fraction of each component against relative height in a jig bed, one frame per
    stratification constant: `profiles` holds (alpha in m3/kg, C[component, height]) of
    models/jig.py stratify at the `heights`."""
    frames = [{"name": fmt(alpha, "m3/kg"), "x": heights,
               "series": {name: {"y": c[i]} for i, name in enumerate(names)}} for alpha, c in profiles]
    return animated_chart(frames, "Relative height in the bed h (-)", "Volume fraction C (-)",
                          prefix="Stratification constant α: ", x_range=[0.0, 1.0], y_range=[-0.05, 1.05],
                          title="Stratified bed as α rises from poor to sharp stratification")


def dense_medium_animation(curves: pd.DataFrame,
                           points: Sequence[tuple[float, float, float]]) -> tuple[go.Figure, dict[str, Any]]:
    """The clean coal on the washability curve, one frame per cut density: `curves` holds the
    cumulative floats ("floats_ash", "floats_yield" in %) and `points` (cut density in t/m3,
    clean-coal ash %, clean-coal yield %) of models/dense_medium.py."""
    frames = [{"name": fmt(cut, "t/m3"),
               "series": {"Cumulative floats": {"x": curves["floats_ash"], "y": curves["floats_yield"],
                                                "role": "product1"},
                          "This separation": {"x": [ash], "y": [yield_pct], "role": "extra", "markers": True}}}
              for cut, ash, yield_pct in points]
    return animated_chart(frames, "Ash (%)", "Cumulative yield (%)", prefix="Cut density: ",
                          title="Clean coal moving along the washability curve as the cut density rises")


def share_bar_chart(labels: Sequence[str], values: Sequence[float], roles: Sequence[str],
                    title: str) -> tuple[go.Figure, dict[str, Any]]:
    """One horizontal bar split into coloured shares (e.g. book-check statuses), each share
    labelled with its count and name; `roles` are colour names from ui/theme.py."""
    data = {"kind": "share", "title": title, "labels": list(labels), "values": _plain(values),
            "colors": [COLORS[r] for r in roles]}
    fig = go.Figure()
    for label, value, colour in zip(data["labels"], data["values"], data["colors"]):
        if value <= 0:
            continue
        fig.add_bar(y=[""], x=[value], orientation="h", name=label, marker_color=colour,
                    text=[f"{value:g} {label}"], textposition="inside", insidetextanchor="middle",
                    textfont={"color": "white", "size": FONT_SIZES["chart_label"]},
                    hovertemplate=f"{label}: %{{x:g}}<extra></extra>")
    fig.update_layout(**base_layout(hovermode="closest"))
    fig.update_layout(barmode="stack", showlegend=False, height=64, margin={"l": 0, "r": 0, "t": 8, "b": 0},
                      barcornerradius=8)
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return fig, data
