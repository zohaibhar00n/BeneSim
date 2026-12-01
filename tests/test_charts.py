"""Tests for ui/charts.py: one style, fixed colours, plain data for the report."""

import json

import pytest

from models.plant import sankey_data
from models.templates import grinding_circuit
from reports.figures import chart_png
from ui.charts import (bar_chart, chart_config, contour_chart, donut_chart, line_chart, partition_chart,
                       sankey_chart, size_curve_chart, tornado_chart)
from ui.state import to_plain
from ui.theme import COLORS, CONTOUR_SCALE

PNG_SIGNATURE = bytes([0x89]) + b"PNG"


def test_size_curve_uses_log_axis_markers_and_stream_colours() -> None:
    fig, data = size_curve_chart({
        "King data": {"x": [1000, 500], "y": [90, 50], "role": "feed", "markers": True},
        "Model": {"x": [1000, 500], "y": [88, 52]},
    })
    assert fig.layout.xaxis.type == "log"
    assert data["x_title"] == "Particle size (µm)"
    assert [s["mode"] for s in data["series"]] == ["markers", "lines"]
    assert data["series"][0]["color"] == COLORS["feed"]
    assert fig.layout.legend.orientation == "h"
    assert json.loads(json.dumps(data)) == data


def test_recycle_is_amber_and_dashed() -> None:
    _, data = line_chart([1, 2], {"Recycle": {"y": [3, 4], "role": "recycle"}}, "x (s)", "y (t/h)")
    assert data["series"][0]["color"] == COLORS["recycle"]
    assert data["series"][0]["dash"] == "dash"


def test_partition_and_bar_and_donut() -> None:
    fig, data = partition_chart([100, 50], {"Model": [90, 40]}, {"King": [88, 42]})
    assert fig.layout.xaxis.type == "log" and data["series"][1]["mode"] == "markers"
    _, bars = bar_chart(["a", "b"], {"RR": [1, 2], "LN": [2, 1]}, "Residuals", "Model", "Error (%)")
    assert bars["kind"] == "bar" and len(bars["series"]) == 2
    _, donut = donut_chart(["Pass"], [3], ["pass"], "Checks")
    assert donut["colors"] == [COLORS["pass"]]


def test_mismatched_series_is_refused() -> None:
    with pytest.raises(ValueError):
        line_chart([1, 2, 3], {"a": [1, 2]}, "x", "y")


def test_png_download_named_after_chart() -> None:
    config = chart_config("Partition curve")
    assert config["toImageButtonOptions"] == {"format": "png", "scale": 3,
                                              "filename": "partition_curve"}
    assert config["displaylogo"] is False


def test_size_axes_can_carry_another_unit() -> None:
    _, sizes = size_curve_chart({"Feed": {"x": [3.0, 2.0], "y": [100, 95]}}, x_title="Particle size (in)")
    _, part = partition_chart([2.0, 1.0], {"Model": [90, 40]}, x_title="Particle size (mm)",
                              y_title="Partition to oversize (%)")
    assert sizes["x_title"] == "Particle size (in)" and part["x_title"] == "Particle size (mm)"
    assert part["y_title"] == "Partition to oversize (%)" and part["log_x"]


def test_sankey_chart_colours_by_kind() -> None:
    sankey = {"nodes": [{"name": "feed", "kind": "feed"}, {"name": "sump", "kind": "unit"},
                        {"name": "out", "kind": "product"}, {"name": "Water added", "kind": "water"}],
              "links": [{"source": 0, "target": 1, "value": 10.0, "kind": "feed", "stream": "feed"},
                        {"source": 3, "target": 1, "value": 5.0, "kind": "water", "stream": "Water added: sump"},
                        {"source": 1, "target": 2, "value": 15.0, "kind": "product", "stream": "out"},
                        {"source": 1, "target": 2, "value": 0.0, "kind": "recycle", "stream": "empty"}]}
    fig, data = sankey_chart(sankey, "Sankey diagram: water flows (t/h)")
    trace = fig.data[0]
    assert list(trace.node.color) == [COLORS["feed"], COLORS["product1"], COLORS["product3"], COLORS["water"]]
    assert len(trace.link.value) == 3 and data["kind"] == "sankey"  # the empty link is left out
    assert trace.link.customdata[1] == "Water added: sump (water): 5.000 t/h"


def test_sankey_nodes_have_fixed_places_in_calculation_order() -> None:
    # P25: the recycle loop left the plot; nodes now sit by calculation order, products under the units
    plant, _ = grinding_circuit()
    result = plant.solve()
    fig, _ = sankey_chart(sankey_data(plant, result, "solids"), "Sankey", order=result.order)
    trace = fig.data[0]
    x = dict(zip(trace.node.label, trace.node.x))
    assert trace.arrangement == "fixed" and trace.node.pad == 24 and trace.node.thickness == 18
    assert x["fresh feed"] == 0.02 and x["cyclone overflow"] == 0.98
    assert [x[u] for u in result.order] == pytest.approx([0.2, 0.5, 0.8])
    assert all(0.0 < v < 1.0 for v in trace.node.y) and trace.textfont.size == 13
    assert fig.layout.margin.r == 40 and fig.layout.margin.b > 0  # room for the labels and the loops


def test_contour_map_leaves_gaps_marks_the_base_and_redraws() -> None:
    fig, data = contour_chart([1.0, 2.0, 3.0], [10.0, 20.0], [[1.0, 2.0, 3.0], [2.0, float("nan"), 4.0]], [2.0, 10.0],
                              "Aperture (mm)", "Feed (t/h)", "Undersize (t/h)", "Map", log_x=True)
    assert data["kind"] == "contour" and data["z"][1][1] is None
    assert data["scale"] == [list(step) for step in CONTOUR_SCALE] and fig.data[0].connectgaps is False
    assert fig.data[1].name == "Base case" and list(fig.data[1].x) == [2.0] and fig.layout.xaxis.type == "log"
    assert json.loads(json.dumps(data)) == data
    assert chart_png(data).startswith(PNG_SIGNATURE)


def test_tornado_bars_are_horizontal_in_stream_colours_and_redraw() -> None:
    fig, data = tornado_chart(["a", "b"], [-2.28, -1.2], [2.52, 1.2], "At -10 %", "At +10 %", "Change (t/h)", "T")
    assert data["kind"] == "hbar" and [s["color"] for s in data["series"]] == [COLORS["product1"], COLORS["product2"]]
    assert fig.data[0].orientation == "h" and fig.layout.yaxis.autorange == "reversed"
    assert chart_png(to_plain(data)).startswith(PNG_SIGNATURE)


def test_line_chart_bands_shade_zones_in_the_app_and_the_report() -> None:
    fig, data = line_chart([0, 1, 2], {"Angle": [-10, 20, 90]}, "Content (%)", "Angle (deg)", bands=[
        {"name": "Tailing", "x0": 0, "x1": 1, "role": "product3"},
        {"name": "Above", "y0": 20, "y1": 90, "role": "product1"}])
    assert [b["axis"] for b in data["bands"]] == ["x", "y"]
    assert data["bands"][0]["color"].startswith("rgba(") and len(fig.layout.shapes) == 2
    assert json.loads(json.dumps(to_plain(data))) == to_plain(data)
    assert chart_png(data)[:4] == PNG_SIGNATURE
    with pytest.raises(ValueError, match="unknown colour role"):
        line_chart([0, 1], {"a": [0, 1]}, "x", "y", bands=[{"name": "b", "x0": 0, "x1": 1, "role": "pink"}])
