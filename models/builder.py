"""The flowsheet builder: a plant described as plain data, turned into a Flowsheet.

A spec is a JSON-safe dict:
    {"version": 1, "title": "...",
     "feeds": [{"name": ..., "to": unit, "stream": stream_to_dict(...)}],
     "units": [{"name": ..., "type": key of models/unit_library.LIBRARY, "params": {...}}],
     "connections": [{"from": unit, "port": port, "to": unit or "product: <name>",
                      "name": stream name ("" = "<from> <port>")}]}
problems() lists what stops a spec from being solved, in plain words; build() turns a
good spec into a Flowsheet (models/flowsheet.py, King (2012) Sec. 10.3); layout() places
the units left to right in calculation order with the recycles routed underneath.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from models.flowsheet import Flowsheet, FlowsheetResult
from models.sizes import SizeGrid
from models.stream import ParticleType, Stream
from models.unit_library import checked_params, unit_type

SPEC_VERSION = 1
PRODUCT = "product: "
Point = tuple[float, float]
Spec = dict[str, Any]

# Layout in drawing units (a unit box is 1.0 by 0.5, ui/diagrams.py).
STEP_X = 2.4  # distance between units in calculation order
LANE = 0.55  # distance between routed streams
FIRST_LANE = 0.75  # first lane below (recycles) or above (skips) the units
END_SHIFT = 0.2  # routed streams leave and enter a box this far off its centre


def plain(data: Any) -> Any:
    """`data` as plain JSON values (tuples become lists, numbers stay exact)."""
    return json.loads(json.dumps(data))


def stream_to_dict(stream: Stream) -> dict[str, Any]:
    """A Stream as plain data: meshes (um), particle types (name, density in t/m3, props),
    solids [size][type] and water, in t/h."""
    return plain({"meshes_um": list(stream.grid.meshes),
                  "types": [{"name": t.name, "density_t_m3": t.density_t_m3, "props": dict(t.props)}
                            for t in stream.types],
                  "solids_tph": stream.solids.tolist(), "water_tph": stream.water_tph})


def stream_from_dict(data: Mapping[str, Any]) -> Stream:
    """The Stream of stream_to_dict; ValueError when an entry is missing or wrong."""
    try:
        types = [ParticleType(str(t["name"]), float(t["density_t_m3"]), dict(t.get("props", {})))
                 for t in data["types"]]
        return Stream(SizeGrid(tuple(data["meshes_um"])), types, data["solids_tph"], float(data["water_tph"]))
    except (KeyError, TypeError) as exc:
        raise ValueError(f"The stream data are incomplete (missing or wrong entry {exc}).") from None


def empty_spec(title: str = "New flowsheet") -> Spec:
    """A spec with no feeds, units or connections."""
    return {"version": SPEC_VERSION, "title": title, "feeds": [], "units": [], "connections": []}


def connection_name(c: Mapping[str, Any]) -> str:
    """The stream name of a connection: the product name, the name given, or "<from> <port>"."""
    to = str(c.get("to", "")).strip()
    if to.startswith(PRODUCT):
        return to[len(PRODUCT):].strip()
    return str(c.get("name") or "").strip() or f"{str(c.get('from', '')).strip()} {str(c.get('port', '')).strip()}"


def _unit_problems(spec: Spec) -> tuple[list[str], dict[str, tuple[str, ...]]]:
    """Problems of the units, and the ports of each unit with a known type."""
    problems, ports, seen = [], {}, set()
    for u in spec.get("units", []):
        name = str(u.get("name", "")).strip()
        if not name:
            problems.append("A unit has no name: give every unit a name.")
            continue
        if name in seen:
            problems.append(f"The unit name '{name}' is used twice; unit names must be unique.")
            continue
        seen.add(name)
        ports[name] = ()
        try:
            ports[name] = unit_type(u.get("type", "")).ports
            checked_params(u["type"], u.get("params"))
        except ValueError as exc:
            problems.append(f"Unit '{name}': {exc}")
    return problems, ports


def _feed_problems(spec: Spec, ports: Mapping[str, Any]) -> list[str]:
    """Problems of the feeds: names, receiving units, stream data and matching streams."""
    problems, streams = [], []
    for f in spec.get("feeds", []):
        name = str(f.get("name", "")).strip() or "(no name)"
        if f.get("to") not in ports:
            problems.append(f"Feed '{name}' goes to unit '{f.get('to', '')}', which does not exist.")
        if not f.get("stream"):
            problems.append(f"Feed '{name}' has no stream: choose the example feed, the stored feed or the "
                            "feed editor.")
            continue
        try:
            streams.append((name, stream_from_dict(f.get("stream") or {})))
        except ValueError as exc:
            problems.append(f"Feed '{name}': {exc}")
    for name, stream in streams[1:]:
        if stream.grid != streams[0][1].grid or stream.type_names != streams[0][1].type_names:
            problems.append(f"Feed '{name}' must use the same size classes and particle types as feed "
                            f"'{streams[0][0]}'.")
    return problems


def _connection_problems(spec: Spec, ports: Mapping[str, tuple[str, ...]]) -> list[str]:
    """Problems of the connections: unknown units and ports, and every port used once."""
    problems, uses = [], {}
    for c in spec.get("connections", []):
        source, port, to = (str(c.get(k, "")).strip() for k in ("from", "port", "to"))
        if source not in ports:
            problems.append(f"A connection comes from unit '{source}', which does not exist.")
            continue
        if port not in ports[source]:
            problems.append(f"Unit '{source}' has no port '{port}'; its ports are "
                            f"{', '.join(ports[source]) or 'unknown'}.")
            continue
        uses[(source, port)] = uses.get((source, port), 0) + 1
        if to.startswith(PRODUCT) and not connection_name(c):
            problems.append(f"The product from port '{port}' of unit '{source}' needs a name: "
                            f"write '{PRODUCT}<name>'.")
        elif not to.startswith(PRODUCT) and to not in ports:
            problems.append(f"Port '{port}' of unit '{source}' goes to '{to}', which is not a unit; write a "
                            f"unit name or '{PRODUCT}<name>'.")
    for unit, unit_ports in ports.items():
        for port in unit_ports:
            n = uses.get((unit, port), 0)
            if n == 0:
                problems.append(f"Port '{port}' of unit '{unit}' is not connected: connect it to a unit or "
                                "make it a product.")
            elif n > 1:
                problems.append(f"Port '{port}' of unit '{unit}' is used {n} times; each port carries one stream.")
    return problems


def _flow_problems(spec: Spec, ports: Mapping[str, Any]) -> list[str]:
    """Units without a feed, and stream names used twice."""
    fed = {f.get("to") for f in spec.get("feeds", [])} | {str(c.get("to", "")).strip()
                                                         for c in spec.get("connections", [])}
    problems = [f"Unit '{u}' has no feed: connect a stream or a feed to it." for u in ports if u not in fed]
    names = [str(f.get("name", "")).strip() for f in spec.get("feeds", [])]
    names += [connection_name(c) for c in spec.get("connections", [])]
    if any(not n for n in names):
        problems.append("A feed has no name: give every feed a name.")
    for name in sorted({n for n in names if n and names.count(n) > 1}):
        problems.append(f"The stream name '{name}' is used twice; stream names must be unique.")
    return problems


def problems(spec: Spec) -> list[str]:
    """Everything that stops `spec` from being solved, in plain words (empty when it is ready)."""
    found = [] if spec.get("feeds") else ["The flowsheet needs at least one feed."]
    if not spec.get("units"):
        found.append("The flowsheet needs at least one unit.")
    unit_found, ports = _unit_problems(spec)
    found += unit_found + _feed_problems(spec, ports) + _connection_problems(spec, ports)
    found += _flow_problems(spec, ports)
    if not found:
        try:
            _make(spec).validate()
        except ValueError as exc:
            found.append(str(exc))
    return found


def _make(spec: Spec) -> Flowsheet:
    """The Flowsheet of a spec without problems."""
    plant = Flowsheet()
    for u in spec["units"]:
        t = unit_type(u["type"])
        plant.add_unit(str(u["name"]).strip(), t.function, checked_params(t.key, u.get("params")), t.ports)
    for f in spec["feeds"]:
        plant.add_feed(str(f["name"]).strip(), stream_from_dict(f["stream"]), f["to"])
    for c in spec["connections"]:
        to = str(c["to"]).strip()
        if to.startswith(PRODUCT):
            plant.add_product(connection_name(c), str(c["from"]).strip(), str(c["port"]).strip())
        else:
            plant.connect(str(c["from"]).strip(), str(c["port"]).strip(), to, connection_name(c))
    return plant


def build(spec: Spec) -> Flowsheet:
    """The Flowsheet of `spec`; ValueError with the first problem (and how many more) otherwise."""
    found = problems(spec)
    if found:
        more = f" ({len(found) - 1} more: press Check to see them all.)" if len(found) > 1 else ""
        raise ValueError(f"The flowsheet cannot be solved yet. {found[0]}{more}")
    return _make(spec)


def solve_spec(spec: Spec, **solve_options: Any) -> FlowsheetResult:
    """Build `spec` and solve it (solve_options go to Flowsheet.solve)."""
    return build(spec).solve(**solve_options)


def to_json(spec: Spec) -> str:
    """The spec as JSON text, to save as a file."""
    return json.dumps(plain(spec), indent=1)


def from_json(text: str | bytes) -> Spec:
    """A spec read from JSON text; ValueError when it is not a BeneSim flowsheet."""
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ValueError("The file is not valid JSON, so it cannot be a BeneSim flowsheet.") from None
    if not isinstance(data, dict) or not all(isinstance(data.get(k), list) for k in ("feeds", "units", "connections")):
        raise ValueError("The file is not a BeneSim flowsheet: it needs lists of feeds, units and connections.")
    if data.get("version", SPEC_VERSION) != SPEC_VERSION:
        raise ValueError(f"The flowsheet file has version {data.get('version')}; this BeneSim reads version "
                         f"{SPEC_VERSION}.")
    return {**empty_spec(str(data.get("title", "Flowsheet"))), **data}


# ---- automatic layout --------------------------------------------------------------------


@dataclass
class Layout:
    """Drawing positions of the units, feeds and products, and the waypoints of the streams
    routed around the units (stream name -> points between its two ends)."""

    positions: dict[str, Point]
    routes: dict[str, list[Point]]


def _routes(plant: Flowsheet, x: Mapping[str, float]) -> tuple[dict[str, list[Point]], int, int]:
    """Waypoints of the streams that go backwards (recycles, underneath) or skip units
    (above), and the number of lanes used below and above."""
    routes, below, above = {}, 0, 0
    for link in plant.links:
        if link.to_unit is None:
            continue
        x0, x1 = x[link.from_unit], x[link.to_unit]
        if x1 <= x0:
            y = -(FIRST_LANE + LANE * below)
            below += 1
        elif x1 - x0 > STEP_X * 1.5:
            y = FIRST_LANE + LANE * above
            above += 1
        else:
            continue
        routes[link.name] = [(x0 + END_SHIFT, y), (x1 - END_SHIFT, y)]
    return routes, below, above


def layout(plant: Flowsheet) -> Layout:
    """Units left to right in calculation order (King Sec. 10.3); recycle streams routed
    underneath, streams that skip units routed above; feeds to the left of (or above) their
    unit, products above their unit (the last unit's first product to its right)."""
    order = plant.structure().order
    x = {name: STEP_X * i for i, name in enumerate(order)}
    positions: dict[str, Point] = {name: (x[name], 0.0) for name in order}
    routes, _, above = _routes(plant, x)
    top = FIRST_LANE + LANE * above + 0.6
    left_taken = False
    for i, (name, (_, to)) in enumerate(plant.feeds.items()):
        if to == order[0] and not left_taken:
            positions[name], left_taken = (x[to] - 0.75 * STEP_X, 0.0), True
        else:
            positions[name] = (x[to] - 0.5, top + 0.5 * (i % 2))
    products = [l for l in plant.links if l.to_unit is None]
    for link in products:
        siblings = [l.name for l in products if l.from_unit == link.from_unit]
        k = siblings.index(link.name)
        if link.from_unit == order[-1] and k == 0:
            positions[link.name] = (x[link.from_unit] + 0.75 * STEP_X, 0.0)
        else:
            positions[link.name] = (x[link.from_unit] + 0.4 * (k - (len(siblings) - 1) / 2.0), top + 0.9)
    return Layout(positions, routes)
