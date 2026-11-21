"""The Canvas view of the flowsheet builder (streamlit-flow-component): units, feeds and
products as nodes, connections as edges. The builder tables stay the single source of truth:
the canvas only edits the spec (models/builder.py) that the tables are drawn from. Moving a
node stores its position; drawing an edge between two units adds a connection (the port is
asked for in a dialog when the unit has more than one product); deleting an edge removes it.
"""

import json
from collections.abc import Mapping, Sequence
from typing import Any

import streamlit as st
from streamlit_flow import streamlit_flow
from streamlit_flow.elements import StreamlitFlowEdge, StreamlitFlowNode
from streamlit_flow.state import StreamlitFlowState

from models.builder import PRODUCT, Spec, build, connection_name, layout, problems
from models.unit_library import LIBRARY
from ui.state import page_key

PAGE = "flowsheet_builder"
SCALE = 90.0  # px per drawing unit of models/builder.layout
GRID = (220.0, 140.0)  # px between nodes when the flowsheet cannot be laid out yet
CANVAS_HEIGHT = 460  # px
Node = dict[str, Any]  # {"id", "x", "y", "label", "kind"}
Edge = dict[str, Any]  # {"id", "source", "target", "label"}


def key(name: str) -> str:
    """Widget key of the builder's canvas."""
    return page_key(PAGE, name)


def unit_id(name: str) -> str:
    """Node id of a unit."""
    return f"unit:{name}"


def _default_positions(spec: Spec) -> dict[str, list[float]]:
    """Node positions in px: the builder's automatic layout, or a grid when it cannot be built."""
    if not problems(spec):
        plant = build(spec)
        placed = layout(plant).positions
        ids = {**{n: unit_id(n) for n in plant.units}, **{n: f"feed:{n}" for n in plant.feeds},
               **{n: f"product:{n}" for n in plant.products}}
        return {ids[n]: [SCALE * x, -SCALE * y] for n, (x, y) in placed.items() if n in ids}
    return {}


def canvas_elements(spec: Spec) -> tuple[list[Node], list[Edge]]:
    """The nodes (feeds, units, products at their stored positions) and edges (feeds and
    connections) of `spec`."""
    stored = {**_default_positions(spec), **spec.get("positions", {})}
    nodes: list[Node] = []
    edges: list[Edge] = []
    for f in spec["feeds"]:
        nodes.append({"id": f"feed:{f['name']}", "label": f"Feed: {f['name']}", "kind": "input"})
        edges.append({"id": f"f:{f['name']}", "source": f"feed:{f['name']}", "target": unit_id(f["to"]),
                      "label": f["name"]})
    for u in spec["units"]:
        title = LIBRARY[u["type"]].title if u["type"] in LIBRARY else u["type"]
        nodes.append({"id": unit_id(u["name"]), "label": f"{u['name']} ({title})", "kind": "default"})
    for c in spec["connections"]:
        to = str(c["to"]).strip()
        name = connection_name(c)
        target = f"product:{name}" if to.startswith(PRODUCT) else unit_id(to)
        if to.startswith(PRODUCT):
            nodes.append({"id": target, "label": f"Product: {name}", "kind": "output"})
        edges.append({"id": f"c:{name}", "source": unit_id(c["from"]), "target": target, "label": name})
    for i, node in enumerate(nodes):
        node["x"], node["y"] = stored.get(node["id"], [GRID[0] * (i % 5), GRID[1] * (i // 5)])
    return nodes, edges


def ports_of(spec: Spec, unit: str) -> tuple[str, ...]:
    """The product ports of unit `unit` of `spec` (none for an unknown unit or type)."""
    kind = next((u["type"] for u in spec["units"] if u["name"] == unit), "")
    return LIBRARY[kind].ports if kind in LIBRARY else ()


def apply_canvas(spec: Spec, nodes: Sequence[Node], edges: Sequence[Edge]) -> tuple[Spec, list[tuple[str, str]]]:
    """The spec after the canvas: positions from `nodes`; connections whose edge was deleted
    removed; an edge drawn from one unit to another added as a connection when the first unit
    has one port. Returns (new spec, [(from unit, to unit)] of new edges that need a port)."""
    known = {f"c:{connection_name(c)}" for c in spec["connections"]} | {f"f:{f['name']}" for f in spec["feeds"]}
    present = {e["id"] for e in edges}
    connections = [c for c in spec["connections"] if f"c:{connection_name(c)}" in present]
    pending = []
    for e in edges:
        if e["id"] in known or not (e["source"].startswith("unit:") and e["target"].startswith("unit:")):
            continue
        source, target = e["source"][len("unit:"):], e["target"][len("unit:"):]
        ports = ports_of(spec, source)
        if len(ports) == 1:
            connections.append({"from": source, "port": ports[0], "to": target, "name": ""})
        elif ports:
            pending.append((source, target))
    positions = {n["id"]: [float(n["x"]), float(n["y"])] for n in nodes}
    return {**spec, "connections": connections, "positions": positions}, pending


def add_connection(spec: Spec, source: str, port: str, target: str) -> Spec:
    """`spec` with the connection from port `port` of `source` to unit `target` added."""
    return {**spec, "connections": [*spec["connections"], {"from": source, "port": port, "to": target, "name": ""}]}


# ---- the component ---------------------------------------------------------------------------


def flow_state(nodes: Sequence[Node], edges: Sequence[Edge]) -> StreamlitFlowState:
    """The component state of the canvas elements."""
    flow_nodes = [StreamlitFlowNode(n["id"], (n["x"], n["y"]), {"content": n["label"]}, n["kind"], "right", "left",
                                    connectable=n["kind"] == "default", style={}) for n in nodes]
    flow_edges = [StreamlitFlowEdge(e["id"], e["source"], e["target"], "smoothstep", marker_end={"type": "arrowclosed"},
                                    deletable=e["id"].startswith("c:"), label=e["label"]) for e in edges]
    return StreamlitFlowState(flow_nodes, flow_edges)


def plain_elements(state: StreamlitFlowState) -> tuple[list[Node], list[Edge]]:
    """The canvas elements of a component state."""
    nodes = [{"id": n.id, "x": n.position["x"], "y": n.position["y"]} for n in state.nodes]
    edges = [{"id": e.id, "source": e.source, "target": e.target} for e in state.edges]
    return nodes, edges


def signature(spec: Spec) -> str:
    """What the canvas draws (feeds, unit names and types, connections), to know when to redraw it."""
    drawn = {"feeds": [(f["name"], f["to"]) for f in spec["feeds"]],
             "units": [(u["name"], u["type"]) for u in spec["units"]], "connections": spec["connections"]}
    return json.dumps(drawn, sort_keys=True, default=str)


def store_spec(spec: Spec) -> None:
    """Put `spec` into the builder and redraw its tables (the unit parameters are kept)."""
    st.session_state[key("spec")] = spec
    st.session_state[key("version")] = st.session_state.get(key("version"), 0) + 1
    st.session_state[key("canvas_sig")] = None


@st.dialog("Choose the product port")
def port_dialog(spec: Spec, source: str, target: str) -> None:
    """Ask which product of `source` goes to `target`, then add the connection."""
    port = st.selectbox(f"Product of {source} that goes to {target}", ports_of(spec, source), key=key("canvas_port"),
                        help="The unit has more than one product: choose the one this stream carries.")
    if st.button("Add connection", key=key("canvas_add"), type="primary", icon=":material/add_link:"):
        store_spec(add_connection(spec, source, port, target))
        st.rerun()


def show_canvas(current: Spec) -> None:
    """The canvas of the builder's current spec; edits go back into the spec and the tables."""
    if st.session_state.get(key("canvas_sig")) != signature(current):
        st.session_state[key("canvas_state")] = flow_state(*canvas_elements(current))
        st.session_state[key("canvas_sig")] = signature(current)
    state = streamlit_flow(key("canvas"), st.session_state[key("canvas_state")], height=CANVAS_HEIGHT, fit_view=True,
                           allow_new_edges=True, enable_edge_menu=True, hide_watermark=True)
    st.session_state[key("canvas_state")] = state
    st.caption("Drag a unit to move it; drag from a unit's right handle to another unit to connect them; "
               "right-click a connection to delete it. The tables on the left change with the canvas.")
    updated, pending = apply_canvas(current, *plain_elements(state))
    if updated["connections"] != current["connections"]:
        store_spec(updated)
        st.rerun()
    st.session_state[key("spec")] = {**st.session_state[key("spec")], "positions": updated["positions"]}
    if pending:
        st.session_state[key("canvas_sig")] = None  # the unconfirmed edge is dropped from the canvas
        port_dialog(current, *pending[0])


def positions_free(spec: Mapping[str, Any]) -> dict[str, Any]:
    """`spec` without the canvas positions, to compare flowsheets."""
    return {k: v for k, v in spec.items() if k != "positions"}
