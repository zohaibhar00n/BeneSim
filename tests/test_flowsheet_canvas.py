"""The Canvas view of the flowsheet builder: a flowsheet goes to the canvas and back
unchanged, and canvas edits (move, delete, draw) change the spec."""

from streamlit_flow.elements import StreamlitFlowEdge, StreamlitFlowNode
from streamlit_flow.state import StreamlitFlowState

from models.builder import build, from_json, problems, to_json
from models.templates import fig_10_1_spec, grinding_spec
from ui.flowsheet_canvas import (add_connection, apply_canvas, canvas_elements, flow_state, plain_elements,
                                 positions_free, signature)


def round_trip(state: StreamlitFlowState) -> StreamlitFlowState:
    """The state as the component sends it back (through its dicts)."""
    return StreamlitFlowState([StreamlitFlowNode.from_dict(n.asdict()) for n in state.nodes],
                              [StreamlitFlowEdge.from_dict(e.asdict()) for e in state.edges])


def test_flowsheet_round_trips_unchanged() -> None:
    spec = fig_10_1_spec()
    nodes, edges = canvas_elements(spec)
    assert len(nodes) == 1 + 6 + 2 and len(edges) == 1 + len(spec["connections"])
    back, pending = apply_canvas(spec, *plain_elements(round_trip(flow_state(nodes, edges))))
    assert not pending and positions_free(back) == spec
    assert set(back["positions"]) == {n["id"] for n in nodes}
    again = from_json(to_json(back))  # positions are saved with the JSON file
    assert again["positions"] == back["positions"] and canvas_elements(again)[0] == canvas_elements(back)[0]


def test_nodes_start_at_the_layout_and_keep_moved_positions() -> None:
    spec = grinding_spec()
    nodes, edges = canvas_elements(spec)
    units = sorted((n for n in nodes if n["id"].startswith("unit:")), key=lambda n: n["x"])
    assert [n["id"][5:] for n in units] == build(spec).structure().order  # calculation order, left to right
    moved = [{**n, "x": 999.0} if n["id"] == "unit:sump" else n for n in nodes]
    back, _ = apply_canvas(spec, moved, edges)
    assert back["positions"]["unit:sump"][0] == 999.0
    assert next(n for n in canvas_elements(back)[0] if n["id"] == "unit:sump")["x"] == 999.0


def test_deleting_an_edge_removes_the_connection() -> None:
    spec = grinding_spec()
    nodes, edges = canvas_elements(spec)
    back, _ = apply_canvas(spec, nodes, [e for e in edges if e["id"] != "c:mill discharge"])
    assert [c["name"] for c in back["connections"]] == ["cyclone underflow", "cyclone feed", ""]
    assert any("Port 'discharge' of unit 'ball mill' is not connected" in p for p in problems(back))
    assert signature(back) != signature(spec)


def test_drawing_an_edge_adds_a_connection_or_asks_for_the_port() -> None:
    spec = grinding_spec()
    nodes, edges = canvas_elements(spec)
    cut = [e for e in edges if e["id"] != "c:mill discharge"]
    back, pending = apply_canvas(spec, nodes, [*cut, {"id": "new", "source": "unit:ball mill", "target": "unit:sump"}])
    assert not pending and back["connections"][-1] == {"from": "ball mill", "port": "discharge", "to": "sump",
                                                       "name": ""}
    assert not problems(back) and build(back).solve().passes > 1
    _, pending = apply_canvas(spec, nodes, [*edges, {"id": "new", "source": "unit:cyclones", "target": "unit:sump"}])
    assert pending == [("cyclones", "sump")]
    added = add_connection(spec, "cyclones", "overflow", "sump")
    assert added["connections"][-1]["port"] == "overflow"
