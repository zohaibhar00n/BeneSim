"""Tests for ui/charts.py: one style, fixed colours, plain data for the report."""

import json

import pytest

from ui.charts import (bar_chart, chart_config, donut_chart, line_chart, partition_chart, sankey_chart,
                       size_curve_chart)
from ui.theme import COLORS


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
