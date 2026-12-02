"""Report figures: redraw a stored chart (the `data` of ui/charts.py or ui/diagrams.py) with
matplotlib as a PNG, 6 in wide at 200 dpi, in the app's stream colours."""

import io
import re
from collections.abc import Mapping
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.axes import Axes  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.patches import Polygon  # noqa: E402

from ui.theme import COLORS  # noqa: E402

WIDTH_IN = 6.0
DPI = 200
XY_HEIGHT_IN = 3.8  # height of line and bar charts
DONUT_HEIGHT_IN = 4.0
MAX_DRAWING_HEIGHT_IN = 7.0
REPORT_FONT = "Times New Roman"
FONT_SIZE = 10
TITLE_SIZE = 11
TITLE_PAD = 8  # points between the title and the plot (the legend sits under the plot, P25)
LABEL_BOX = {"boxstyle": "round,pad=0.3", "facecolor": "white", "edgecolor": COLORS["border"], "linewidth": 0.6}
LINE_WIDTH = 1.8
MARKER_SIZE = 5
DONUT_HOLE = 0.6
CONTOUR_LEVELS = 12
DASHES = {"solid": "-", "dash": "--", "dot": ":", "dashdot": "-."}
ALIGN = {"left": "left", "center": "center", "right": "right"}
VALIGN = {"top": "top", "middle": "center", "bottom": "bottom"}


def report_font() -> str:
    """Times New Roman when it is installed (it is on Windows), otherwise the serif family."""
    names = {f.name for f in font_manager.fontManager.ttflist}
    return REPORT_FONT if REPORT_FONT in names else "serif"


def mpl_color(color: str) -> str | tuple[float, float, float, float]:
    """A matplotlib colour from a stored colour: "#RRGGBB" as it is, "rgba(r, g, b, a)" as a tuple."""
    match = re.fullmatch(r"rgba\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*\)", color)
    if not match:
        return color
    r, g, b, a = (float(v) for v in match.groups())
    return r / 255.0, g / 255.0, b / 255.0, a


def plain_text(text: str) -> str:
    """Chart text without the HTML line breaks and tags of Plotly labels."""
    return re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", "\n", text))


def _legend_below(ax: Axes, count: int, handles: list | None = None, labels: list | None = None,
                  columns: int = 3) -> None:
    """A legend under the plot area (under the x-axis title), so the chart title above the plot
    never covers it (P25: titles were printed over the legends); none for a single series unless
    `handles` are given."""
    if count > 1 or handles:
        args = (handles, labels) if handles else ()
        ax.figure.legend(*args, loc="outside lower center", ncol=min(count, columns), frameon=False,
                         fontsize=FONT_SIZE - 1)


def _axes_titles(ax: Axes, data: Mapping[str, Any]) -> None:
    """Axis titles (with units), log axes and the light grid of the app."""
    ax.set_xlabel(plain_text(data.get("x_title", "")))
    ax.set_ylabel(plain_text(data.get("y_title", "")))
    if data.get("log_x"):
        ax.set_xscale("log")
    if data.get("log_y"):
        ax.set_yscale("log")
    ax.grid(True, which="major", alpha=0.3)


def _numbers(values: list[Any]) -> list[float]:
    """Stored numbers with None (a missing value) as NaN, so matplotlib leaves a gap."""
    return [float("nan") if v is None else float(v) for v in values]


def draw_line(ax: Axes, data: Mapping[str, Any]) -> None:
    """Lines or markers of each series, in their stored colours and dashes, over the shaded
    zones ("bands") of the chart."""
    for band in data.get("bands", []):
        if band["axis"] == "x":
            ax.axvspan(band["x0"], band["x1"], color=mpl_color(band["color"]), linewidth=0, zorder=0)
            ax.annotate(band["name"], (band["x0"], 0.99), xycoords=("data", "axes fraction"), va="top",
                        fontsize=FONT_SIZE - 2)
        else:
            ax.axhspan(band["y0"], band["y1"], color=mpl_color(band["color"]), linewidth=0, zorder=0)
            ax.annotate(band["name"], (0.01, band["y1"]), xycoords=("axes fraction", "data"), va="top",
                        fontsize=FONT_SIZE - 2)
    for s in data["series"]:
        if s.get("mode") == "markers":
            face = "none" if s.get("symbol") == "circle-open" else mpl_color(s["color"])
            ax.plot(_numbers(s["x"]), _numbers(s["y"]), "o", color=mpl_color(s["color"]),
                    markerfacecolor=face, markersize=MARKER_SIZE, label=s["name"])
        else:
            ax.plot(_numbers(s["x"]), _numbers(s["y"]), DASHES.get(s.get("dash", "solid"), "-"),
                    color=mpl_color(s["color"]), linewidth=LINE_WIDTH, label=s["name"])
    _axes_titles(ax, data)
    _legend_below(ax, len(data["series"]))


def draw_bar(ax: Axes, data: Mapping[str, Any]) -> None:
    """Grouped bars: one bar per series side by side at each label."""
    series = data["series"]
    labels = [str(x) for x in series[0]["x"]] if series else []
    width = 0.8 / max(len(series), 1)
    for k, s in enumerate(series):
        positions = [i + (k - (len(series) - 1) / 2.0) * width for i in range(len(s["x"]))]
        ax.bar(positions, _numbers(s["y"]), width=width, color=mpl_color(s["color"]), label=s["name"])
    ax.set_xticks(range(len(labels)), labels, rotation=30 if len(labels) > 4 else 0,
                  ha="right" if len(labels) > 4 else "center")
    _axes_titles(ax, {**data, "log_x": False})
    ax.grid(False, axis="x")
    _legend_below(ax, len(series))


def draw_donut(ax: Axes, data: Mapping[str, Any]) -> None:
    """A donut of shares with the value on each slice and a legend under it."""
    colors = [mpl_color(c) for c in data["colors"]]
    values = _numbers(data["values"])
    total = sum(values)
    wedges, _, _ = ax.pie(values, colors=colors, startangle=90, counterclock=False,
                          wedgeprops={"width": 1.0 - DONUT_HOLE}, pctdistance=1.0 - (1.0 - DONUT_HOLE) / 2.0,
                          autopct=lambda share: f"{share * total / 100.0:.0f}",
                          textprops={"color": "white"})
    _legend_below(ax, len(wedges), wedges, list(data["labels"]), columns=4)
    ax.set_aspect("equal")


def _arrow(ax: Axes, arrow: Mapping[str, Any]) -> None:
    """An arrow along the points (x, y) with its head at the last point; dashed arrows keep a
    solid head."""
    color = mpl_color(arrow["color"])
    style = DASHES.get(arrow.get("dash", "solid"), "-")
    if len(arrow["x"]) > 2:
        ax.plot(arrow["x"][:-1], arrow["y"][:-1], style, color=color, linewidth=LINE_WIDTH)
    (x0, x1), (y0, y1) = arrow["x"][-2:], arrow["y"][-2:]
    ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                arrowprops={"arrowstyle": "-|>", "color": color, "lw": LINE_WIDTH,
                            "linestyle": DASHES.get(arrow.get("dash", "solid"), "-"),
                            "shrinkA": 0, "shrinkB": 0})


def draw_drawing(ax: Axes, data: Mapping[str, Any]) -> None:
    """Polygons, strokes (open outlines), dimension lines, arrows and labels to scale (equal axes)."""
    for shape in data["polygons"]:
        ax.add_patch(Polygon(list(zip(shape["x"], shape["y"])), closed=True, linewidth=1.5,
                             facecolor=mpl_color(shape["fill"]), edgecolor=mpl_color(shape["line"])))
    for stroke in data.get("strokes", []):
        ax.plot(stroke["x"], stroke["y"], "-", color=mpl_color(stroke["color"]), linewidth=1.5)
    for line in data["lines"]:
        ax.plot(line["x"], line["y"], DASHES.get(line.get("dash", "solid"), "-"),
                color=mpl_color(line["color"]), linewidth=1.0)
    for arrow in data["arrows"]:
        _arrow(ax, arrow)
    for label in data["labels"]:
        if label.get("leader"):  # a stream label moved away from its arrow (ui/diagrams.py)
            x, y, colour = label["leader"]
            ax.plot([label["x"], x], [label["y"], y], "-", color=mpl_color(colour), linewidth=0.8)
        ax.text(label["x"], label["y"], plain_text(label["text"]), fontsize=FONT_SIZE - 2,
                ha=ALIGN.get(label.get("align", "left"), "left"),
                va=VALIGN.get(label.get("valign", "middle"), "center"),
                bbox=LABEL_BOX if label.get("box") else None)
    ax.set_xlim(*data["x_range"])
    ax.set_ylim(*data["y_range"])
    ax.set_aspect("equal")
    if data.get("axes", True):
        _axes_titles(ax, data)
        ax.grid(False)
    else:
        ax.axis("off")


def draw_contour(ax: Axes, data: Mapping[str, Any]) -> None:
    """A filled contour map of z (None = no result, left blank) in the stored colour scale, with the
    marked point (the base case unless the data names it)."""
    z = [_numbers(row) for row in data["z"]]
    colours = LinearSegmentedColormap.from_list("benesim", [(float(p), c) for p, c in data["scale"]])
    filled = ax.contourf(_numbers(data["x"]), _numbers(data["y"]), z, levels=CONTOUR_LEVELS, cmap=colours)
    ax.figure.colorbar(filled, ax=ax, label=plain_text(data.get("z_title", "")))
    ax.plot([data["base"][0]], [data["base"][1]], "x", color=mpl_color(data["base_color"]), markersize=8,
            label=data.get("marker", "Base case"))
    _axes_titles(ax, data)
    handles, labels = ax.get_legend_handles_labels()
    _legend_below(ax, len(handles), handles, labels)


def draw_hbar(ax: Axes, data: Mapping[str, Any]) -> None:
    """Horizontal bars (a tornado chart): the series overlap, the first label at the top."""
    series = data["series"]
    labels = [str(x) for x in series[0]["x"]] if series else []
    for s in series:
        ax.barh(range(len(labels)), _numbers(s["y"]), color=mpl_color(s["color"]), label=s["name"])
    ax.set_yticks(range(len(labels)), labels)
    ax.invert_yaxis()
    ax.axvline(0.0, color=mpl_color(data["zero_color"]), linewidth=1.0)
    _axes_titles(ax, data)
    ax.grid(False, axis="y")
    _legend_below(ax, len(series))


def draw_scatter(ax: Axes, data: Mapping[str, Any]) -> None:
    """Markers of each group (a filled circle, or a cross for the symbol "x"), coloured by their
    colour values on the stored scale, with one colour bar."""
    colours = LinearSegmentedColormap.from_list("benesim", [(float(p), c) for p, c in data["scale"]])
    values = [v for s in data["series"] for v in _numbers(s["c"])]
    low, high = (min(values), max(values)) if values else (0.0, 1.0)
    points = None
    for s in data["series"]:
        cross = s.get("symbol", "").startswith("x")
        points = ax.scatter(_numbers(s["x"]), _numbers(s["y"]), c=_numbers(s["c"]), cmap=colours, vmin=low,
                            vmax=high, marker="x" if cross else "o", s=36,
                            edgecolors=None if cross else mpl_color(data["edge"]), label=s["name"])
    if points is not None:
        ax.figure.colorbar(points, ax=ax, label=plain_text(data.get("c_title", "")))
    _axes_titles(ax, data)
    _legend_below(ax, len(data["series"]))


DRAW = {"line": draw_line, "bar": draw_bar, "donut": draw_donut, "drawing": draw_drawing,
        "contour": draw_contour, "hbar": draw_hbar, "scatter": draw_scatter}


def figure_height(data: Mapping[str, Any]) -> float:
    """Figure height in inches: fixed for charts, from the drawing's x and y ranges for drawings."""
    if data["kind"] == "donut":
        return DONUT_HEIGHT_IN
    if data["kind"] != "drawing":
        return XY_HEIGHT_IN
    (x0, x1), (y0, y1) = data["x_range"], data["y_range"]
    return min(MAX_DRAWING_HEIGHT_IN, max(XY_HEIGHT_IN, WIDTH_IN * (y1 - y0) / (x1 - x0)))


def chart_figure(data: Mapping[str, Any]) -> Figure:
    """The matplotlib figure of a stored chart (kinds: line, bar, donut, drawing, contour, hbar, scatter)."""
    kind = data.get("kind")
    if kind not in DRAW:
        raise ValueError(f"Chart kind must be one of {', '.join(DRAW)}; got '{kind}'.")
    with plt.rc_context({"font.family": report_font(), "font.size": FONT_SIZE}):
        fig, ax = plt.subplots(figsize=(WIDTH_IN, figure_height(data)), dpi=DPI, layout="constrained")
        DRAW[kind](ax, data)
        ax.set_title(plain_text(data.get("title", "")), fontsize=TITLE_SIZE, loc="left", pad=TITLE_PAD)
    return fig


def chart_png(data: Mapping[str, Any]) -> bytes:
    """PNG bytes of a stored chart, 6 in wide at 200 dpi."""
    fig = chart_figure(data)
    buffer = io.BytesIO()
    try:
        fig.savefig(buffer, format="png", dpi=DPI)
    finally:
        plt.close(fig)
    return buffer.getvalue()
