"""Every BeneSim chart: one Plotly style, fixed stream colours, units on the axes.

Each chart function returns (fig, data). `data` is the plain data that was drawn
(kind, titles, log flags and series as lists), so the report generator can redraw it.
Series specs are either a list of y values or a dict with "y" and optional "x",
"role" (a stream colour name from ui/theme.py, e.g. "feed", "product1", "recycle"),
"markers" (True for book or measured data), "hollow" (True for open markers, e.g. flagged
points) and "dash". Line charts may carry "bands": shaded zones, each a dict with "name",
"role" and either "y0" and "y1" (a horizontal zone) or "x0" and "x1" (a vertical zone).
"""

import re
from collections.abc import Mapping, Sequence
from typing import Any

import plotly.graph_objects as go
import streamlit as st

from ui.format import fmt, unit_symbol
from ui.theme import COLORS, CONTOUR_SCALE, FONT_SIZES, SERIES_ORDER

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


def base_layout(hovermode: str | bool = "x unified") -> dict[str, Any]:
    """Return the shared Plotly layout: 13 px labels, 15 px titles, legend on top, light grid."""
    axis = {
        "showgrid": True,
        "gridcolor": COLORS["grid"],
        "zeroline": False,
        "hoverformat": ",.4r",
        "title": {"font": {"size": FONT_SIZES["chart_label"]}},
    }
    return {
        "font": {"size": FONT_SIZES["chart_label"]},
        "title": {"font": {"size": FONT_SIZES["chart_title"]}, "x": 0, "xanchor": "left"},
        "legend": {"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "left", "x": 0},
        "hovermode": hovermode,
        "margin": {"l": 10, "r": 10, "t": 80, "b": 10},
        "xaxis": dict(axis),
        "yaxis": dict(axis),
    }


def chart_config(title: str) -> dict[str, Any]:
    """Return PLOT_CONFIG with the PNG download named after the chart title."""
    name = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_") or "benesim_chart"
    image = {**PLOT_CONFIG["toImageButtonOptions"], "filename": name}
    return {**PLOT_CONFIG, "toImageButtonOptions": image}


def show_chart(fig: go.Figure, data: Mapping[str, Any], key: str | None = None) -> None:
    """Draw a chart made by this module so it follows the light and dark theme."""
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


def sankey_chart(sankey: Mapping[str, Any], title: str, unit: str = "t/h") -> tuple[go.Figure, dict[str, Any]]:
    """A Sankey diagram of models/plant.sankey_data: nodes coloured by kind (feeds slate,
    units teal, products blue, water added light blue), links by kind (recycles amber), and
    hover with the stream name and its flow in `unit`."""
    nodes, links = sankey["nodes"], [l for l in sankey["links"] if l["value"] > 0]
    data = {"kind": "sankey", "title": title, "nodes": [dict(n) for n in nodes], "links": [dict(l) for l in links]}
    fig = go.Figure(go.Sankey(
        arrangement="snap",
        node={"label": [n["name"] for n in nodes], "pad": 18, "thickness": 16,
              "color": [COLORS[SANKEY_NODE_ROLES[n["kind"]]] for n in nodes],
              "customdata": [n["kind"] for n in nodes], "hovertemplate": "%{label} (%{customdata})<extra></extra>"},
        link={"source": [l["source"] for l in links], "target": [l["target"] for l in links],
              "value": [l["value"] for l in links],
              "color": [_rgba(COLORS[SANKEY_LINK_ROLES[l["kind"]]], LINK_ALPHA) for l in links],
              "customdata": [f"{l['stream']} ({l['kind']}): {fmt(l['value'], unit)}" for l in links],
              "hovertemplate": "%{customdata}<extra></extra>"}))
    fig.update_layout(**base_layout(hovermode="closest"))
    fig.update_layout(title_text=title)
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


def figure_from_data(data: Mapping[str, Any]) -> go.Figure:
    """Build the Plotly figure for a line or bar chart description."""
    fig = go.Figure()
    for s in data["series"]:
        if data["kind"] == "bar":
            fig.add_bar(name=s["name"], x=s["x"], y=s["y"], marker_color=s["color"])
        else:
            fig.add_scatter(name=s["name"], x=s["x"], y=s["y"], mode=s["mode"],
                            line={"color": s["color"], "dash": s["dash"], "width": 2.5},
                            marker={"color": s["color"], "size": 8, "symbol": s.get("symbol", "circle")})
    for band in data.get("bands", []):
        shade = fig.add_vrect if band["axis"] == "x" else fig.add_hrect
        low, high = (band["x0"], band["x1"]) if band["axis"] == "x" else (band["y0"], band["y1"])
        shade(low, high, fillcolor=band["color"], line_width=0, layer="below", annotation_text=band["name"],
              annotation_position="top left")
    fig.update_layout(**base_layout("x unified" if data["kind"] == "line" else "closest"))
    fig.update_layout(title_text=data["title"], showlegend=len(data["series"]) > 1)
    fig.update_xaxes(title_text=data["x_title"], type="log" if data["log_x"] else "linear")
    fig.update_yaxes(title_text=data["y_title"], type="log" if data["log_y"] else "linear")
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
    fig.update_xaxes(title_text=data["x_title"], type="log" if data["log_x"] else "linear")
    fig.update_yaxes(title_text=data["y_title"], type="log" if data["log_y"] else "linear")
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
