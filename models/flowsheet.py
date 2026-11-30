"""Flowsheet engine: whole plants with recycle streams, King (2012) Sec. 10.3, Eq. 10.1-10.20.

A plant is a set of units joined by streams. Every unit model has ONE feed and one to
three products; where several streams enter a unit, the engine mixes them first (the
unit's mixed feed is a stream of its own, named "<unit> feed"). Recycles are solved by the
sequential modular method: a few tear streams are guessed, the units are calculated in
order, and the passes repeat until the guessed and calculated tear streams agree, by
direct substitution (King Eq. 10.19).
"""

import itertools
import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import networkx as nx
import numpy as np
import pandas as pd

from models.sizes import size_at
from models.stream import Stream, mix

MIN_FLOW_TPH = 1e-12  # flows below this are left out of the change of a pass
MAX_PORTS = 3
UnitFunction = Callable[..., Any]


class FlowsheetError(ValueError):
    """The recycle calculation did not converge; passes, change and stream say how far it got."""

    def __init__(self, message: str, passes: int, change: float, stream: str) -> None:
        super().__init__(message)
        self.passes = passes
        self.change = change
        self.stream = stream


@dataclass(frozen=True)
class Unit:
    """A unit: function(feed, **params) returns its product Streams in the order of ports."""

    name: str
    function: UnitFunction
    params: Mapping[str, Any]
    ports: tuple[str, ...]


@dataclass(frozen=True)
class Link:
    """A product port of a unit: its stream name, and the unit it feeds (None for a plant product)."""

    name: str
    from_unit: str
    port: str
    to_unit: str | None


@dataclass
class Structure:
    """The plant as a graph: loops (unit names), tear streams, the calculation order and the
    recycle streams (every stream that lies on a loop)."""

    graph: nx.MultiDiGraph
    loops: list[list[str]]
    tears: list[str]
    order: list[str]
    recycles: list[str]


@dataclass
class FlowsheetResult:
    """A solved plant.

    streams: every stream by name (feeds, port streams and mixed feeds), in t/h;
    unit_feeds: the feed each unit received; unit_results: what each unit function
    returned besides its products; tears, order, loops: the structure; passes and changes:
    the change of each pass; converged; balance_solids [size, type]: feeds plus the size
    change of the units (mills and crushers move solids between size classes) minus products,
    and balance_water: feeds plus water added minus products, in t/h; balance_error: the
    largest of these and of the solids balance of each particle type, over the total flow in
    (feeds plus water added); water_added_tph: water added by the units; recycles: the
    streams that lie on loops; pass_flows: after each pass, (solids, water) in t/h of every
    stream calculated in that pass, the tear streams included (recorded only, for the
    convergence replay).
    """

    streams: dict[str, Stream]
    unit_feeds: dict[str, Stream]
    unit_results: dict[str, dict[str, Any]]
    tears: list[str]
    order: list[str]
    loops: list[list[str]]
    passes: int
    changes: list[float]
    converged: bool
    balance_solids: np.ndarray
    balance_water: float
    balance_error: float
    water_added_tph: float
    products: list[str]
    feeds: list[str]
    recycles: list[str] = field(default_factory=list)
    pass_flows: list[dict[str, tuple[float, float]]] = field(default_factory=list)


def _mixer(unit: str) -> tuple[str, str]:
    """Graph node of the mixing point in front of `unit`."""
    return ("mix", unit)


class Flowsheet:
    """A plant of units joined by streams, solved by the sequential modular method."""

    def __init__(self) -> None:
        self.feeds: dict[str, tuple[Stream, str]] = {}
        self.units: dict[str, Unit] = {}
        self.links: list[Link] = []

    # ---- building ----------------------------------------------------------------------

    def _new_stream_name(self, name: str) -> str:
        """`name`, stripped; ValueError if it is empty or already names a stream."""
        name = str(name).strip()
        if not name:
            raise ValueError("Every stream needs a name.")
        if name in self.feeds or any(link.name == name for link in self.links):
            raise ValueError(f"The stream name '{name}' is used twice; stream names must be unique.")
        return name

    def add_feed(self, name: str, stream: Stream, to_unit: str) -> None:
        """A fresh feed `stream` (t/h) called `name` that enters unit `to_unit`."""
        if not isinstance(stream, Stream):
            raise ValueError(f"Feed '{name}' must be a Stream.")
        self.feeds[self._new_stream_name(name)] = (stream, to_unit)

    def add_unit(self, name: str, function: UnitFunction, params: Mapping[str, Any] | None = None,
                 ports: Sequence[str] = ("product",)) -> None:
        """A unit `name`: function(feed, **params) returns one Stream per port, in the order of
        `ports` (1 to 3 names), optionally followed by a dict of results."""
        name = str(name).strip()
        if not name:
            raise ValueError("Every unit needs a name.")
        if name in self.units:
            raise ValueError(f"The unit name '{name}' is used twice; unit names must be unique.")
        if not callable(function):
            raise ValueError(f"Unit '{name}' needs a function that calculates its products.")
        ports = tuple(str(p) for p in ports)
        if not 1 <= len(ports) <= MAX_PORTS or len(set(ports)) != len(ports):
            raise ValueError(f"Unit '{name}' needs 1 to {MAX_PORTS} products with different port "
                             f"names; got {list(ports)}.")
        self.units[name] = Unit(name, function, dict(params or {}), ports)

    def connect(self, from_unit: str, port: str, to_unit: str, name: str | None = None) -> str:
        """Send product `port` of `from_unit` to `to_unit`; the stream is called `name`
        (default "<from_unit> <port>"). Returns the stream name."""
        stream = self._new_stream_name(name or f"{from_unit} {port}")
        self.links.append(Link(stream, from_unit, port, to_unit))
        return stream

    def add_product(self, name: str, from_unit: str, port: str) -> None:
        """Declare product `port` of `from_unit` a plant product called `name`."""
        self.links.append(Link(self._new_stream_name(name), from_unit, port, None))

    # ---- structure ---------------------------------------------------------------------

    def inlets(self, unit: str) -> list[str]:
        """Names of the streams that enter `unit`: fresh feeds first, then port streams."""
        return ([name for name, (_, to) in self.feeds.items() if to == unit]
                + [link.name for link in self.links if link.to_unit == unit])

    def feed_name(self, unit: str) -> str:
        """Name of the feed of `unit`: its only inlet, or "<unit> feed" when streams mix."""
        inlets = self.inlets(unit)
        return inlets[0] if len(inlets) == 1 else f"{unit} feed"

    @property
    def products(self) -> list[str]:
        """Names of the plant products."""
        return [link.name for link in self.links if link.to_unit is None]

    def validate(self) -> None:
        """ValueError naming the problem unless the plant can be solved: at least one feed;
        every stream starts and ends at a known unit and port; every port is connected or a
        product, once; every unit has a feed; names are unique; the feeds share one size
        grid and the same particle types."""
        if not self.feeds:
            raise ValueError("The flowsheet needs at least one feed.")
        for name, (_, to_unit) in self.feeds.items():
            if to_unit not in self.units:
                raise ValueError(f"Feed '{name}' goes to unit '{to_unit}', which does not exist.")
        for link in self.links:
            if link.from_unit not in self.units:
                raise ValueError(f"Stream '{link.name}' comes from unit '{link.from_unit}', which does not exist.")
            if link.port not in self.units[link.from_unit].ports:
                raise ValueError(f"Unit '{link.from_unit}' has no port '{link.port}'; its ports are "
                                 f"{', '.join(self.units[link.from_unit].ports)}.")
            if link.to_unit is not None and link.to_unit not in self.units:
                raise ValueError(f"Stream '{link.name}' goes to unit '{link.to_unit}', which does not exist.")
        for unit in self.units.values():
            self._validate_unit(unit)
        first = next(iter(self.feeds.values()))[0]
        for name, (stream, _) in self.feeds.items():
            if stream.grid != first.grid or stream.type_names != first.type_names:
                raise ValueError(f"Feed '{name}' must use the same size classes and particle types as "
                                 "the other feeds.")

    def _validate_unit(self, unit: Unit) -> None:
        """ValueError unless `unit` has a feed, a unique mixed-feed name and each port used once."""
        if not self.inlets(unit.name):
            raise ValueError(f"Unit '{unit.name}' has no feed: connect a stream or a feed to it.")
        mixed = self.feed_name(unit.name)
        if len(self.inlets(unit.name)) > 1 and (mixed in self.feeds or any(l.name == mixed for l in self.links)):
            raise ValueError(f"The stream name '{mixed}' is kept for the mixed feed of unit "
                             f"'{unit.name}'; give the other stream another name.")
        for port in unit.ports:
            uses = sum(1 for l in self.links if l.from_unit == unit.name and l.port == port)
            if uses == 0:
                raise ValueError(f"Port '{port}' of unit '{unit.name}' is not connected: connect it to "
                                 "a unit or declare it a product.")
            if uses > 1:
                raise ValueError(f"Port '{port}' of unit '{unit.name}' is used {uses} times; each "
                                 "port carries one stream.")

    def graph(self) -> nx.MultiDiGraph:
        """Directed graph of the units: one edge per stream between units (key = stream name),
        and a mixer node in front of each unit with several inlets."""
        graph = nx.MultiDiGraph()
        graph.add_nodes_from(self.units)
        for name in self.units:
            if len(self.inlets(name)) > 1:
                graph.add_edge(_mixer(name), name, key=self.feed_name(name))
        for link in self.links:
            if link.to_unit is not None:
                target = link.to_unit if len(self.inlets(link.to_unit)) == 1 else _mixer(link.to_unit)
                graph.add_edge(link.from_unit, target, key=link.name)
        return graph

    def structure(self) -> Structure:
        """Loops (simple cycles), the smallest set of tear streams that cuts every loop
        (sets of 1, 2, 3 ... streams on loops are tried in turn; port streams in connection
        order come before mixed feeds) and the calculation order (topological sort once the
        tears are cut; ties go in the order the units were added)."""
        self.validate()
        graph = self.graph()
        loops = [[n for n in cycle if n in self.units] for cycle in nx.simple_cycles(nx.DiGraph(graph))]
        component = {n: i for i, group in enumerate(nx.strongly_connected_components(graph)) for n in group}
        by_name = {k: (u, v, k) for u, v, k in graph.edges(keys=True)}
        names = [l.name for l in self.links] + [self.feed_name(u) for u in self.units
                                                 if len(self.inlets(u)) > 1]
        on_loops = [by_name[n] for n in names if n in by_name and component[by_name[n][0]] == component[by_name[n][1]]]
        tears = _smallest_tear_set(graph, on_loops)
        cut = graph.copy()
        cut.remove_edges_from(tears)
        rank = {name: 2 * i for i, name in enumerate(self.units)}
        rank.update({_mixer(name): 2 * i - 1 for i, name in enumerate(self.units)})
        order = [n for n in nx.lexicographical_topological_sort(cut, key=rank.get) if n in self.units]
        return Structure(graph, loops, [k for _, _, k in tears], order, [k for _, _, k in on_loops])

    # ---- solving -----------------------------------------------------------------------

    def _run_unit(self, unit: Unit, feed: Stream) -> tuple[dict[str, Stream], dict[str, Any]]:
        """Products of `unit` by port, and its results; an empty feed gives empty products."""
        if feed.solids_tph == 0 and feed.water_tph == 0:
            return dict.fromkeys(unit.ports, feed), {}
        try:
            out = unit.function(feed, **unit.params)
        except FlowsheetError:
            raise
        except ValueError as exc:
            raise ValueError(f"Unit '{unit.name}': {exc}") from exc
        out = (out,) if isinstance(out, Stream) else tuple(out)
        details = dict(out[-1]) if len(out) == len(unit.ports) + 1 and isinstance(out[-1], Mapping) else {}
        products = out[:len(unit.ports)] if details else out
        if len(products) != len(unit.ports) or not all(isinstance(s, Stream) for s in products):
            raise ValueError(f"Unit '{unit.name}' must return {len(unit.ports)} streams "
                             f"({', '.join(unit.ports)}).")
        return dict(zip(unit.ports, products)), details

    def _pass(self, structure: Structure, guesses: Mapping[str, Stream]) -> tuple[
            dict[str, Stream], dict[str, Stream], dict[str, dict[str, Any]]]:
        """One pass through the units in calculation order, with the tear streams at `guesses`.
        Returns (streams, unit feeds, unit results)."""
        streams = {name: stream for name, (stream, _) in self.feeds.items()}
        port_names = {(l.from_unit, l.port): l.name for l in self.links}
        feeds, results = {}, {}
        for name in structure.order:
            inlets = [guesses.get(n, streams.get(n)) for n in self.inlets(name)]
            feed = guesses.get(self.feed_name(name)) or (inlets[0] if len(inlets) == 1 else mix(inlets))
            if len(inlets) > 1:
                streams[self.feed_name(name)] = feed
            products, results[name] = self._run_unit(self.units[name], feed)
            feeds[name] = feed
            streams.update({port_names[(name, port)]: s for port, s in products.items()})
        for name in self.units:  # a torn mixed feed: the mix of this pass's inlets
            if self.feed_name(name) in guesses and len(self.inlets(name)) > 1:
                streams[self.feed_name(name)] = mix([streams[n] for n in self.inlets(name)])
        return streams, feeds, results

    def solve(self, tol: float = 1e-10, max_passes: int = 500, damping: float = 1.0,
              start: Mapping[str, Stream] | None = None) -> FlowsheetResult:
        """Solve the plant by direct substitution on the tear streams, King (2012) Eq. 10.19.

        tol: largest relative change of a pass that counts as converged (above 0);
        max_passes: 1 or more; damping: 0 to 1 (1 = plain direct substitution), the new
        guess = damping*calculated + (1 - damping)*old; start: starting tear streams by
        name (the others start empty). Raises FlowsheetError when it does not converge.
        """
        if not (math.isfinite(tol) and tol > 0):
            raise ValueError(f"Tolerance must be above 0; got {tol}.")
        if int(max_passes) != max_passes or max_passes < 1:
            raise ValueError(f"Number of passes must be a whole number of 1 or more; got {max_passes}.")
        if not 0 < damping <= 1:
            raise ValueError(f"Damping must lie above 0 and up to 1; got {damping}.")
        structure = self.structure()
        start = dict(start or {})
        unknown = set(start) - set(structure.tears)
        if unknown:
            raise ValueError(f"A start can only be given for the tear streams ({', '.join(structure.tears)}); "
                             f"got {', '.join(sorted(unknown))}.")
        empty = next(iter(self.feeds.values()))[0].scaled(0.0)
        guesses = {name: start.get(name, empty) for name in structure.tears}
        changes: list[float] = []
        flows: list[dict[str, tuple[float, float]]] = []
        for passes in range(1, int(max_passes) + 1):
            streams, feeds, results = self._pass(structure, guesses)
            change, worst = _largest_change(guesses, streams)
            changes.append(change)
            flows.append({name: (s.solids_tph, s.water_tph) for name, s in streams.items()})
            if change < tol:
                result = self._result(structure, streams, feeds, results, passes, changes)
                result.pass_flows = flows
                return result
            guesses = {name: _damped(streams[name], guesses[name], damping) for name in guesses}
        raise FlowsheetError(
            f"The recycle did not settle after {passes} passes: the last change was {change:.3g} "
            f"(it must fall below {tol:g}), and tear stream '{worst}' is still changing. Lower the "
            "feed rate, or set damping to 0.5.", passes, change, worst)

    def _size_change(self, streams: dict[str, Stream], feeds: dict[str, Stream]) -> np.ndarray:
        """Solids [size, type] in t/h that the units move between size classes: the sum over
        the units of their products minus their feed (zero for units that only split)."""
        port_names = {(l.from_unit, l.port): l.name for l in self.links}
        change = np.zeros_like(next(iter(self.feeds.values()))[0].solids)
        for name, unit in self.units.items():
            change += sum(streams[port_names[(name, port)]].solids for port in unit.ports) - feeds[name].solids
        return change

    def _result(self, structure: Structure, streams: dict[str, Stream], feeds: dict[str, Stream],
                results: dict[str, dict[str, Any]], passes: int, changes: list[float]) -> FlowsheetResult:
        """The converged result with the plant balance: feeds + water added - products, by
        size and type (counting the size change of mills and crushers), by type and of water."""
        fresh = [s for s, _ in self.feeds.values()]
        products = [streams[name] for name in self.products]
        added = float(sum(r.get("water_added_tph", 0.0) for r in results.values()))
        solids = sum(s.solids for s in fresh) - sum((s.solids for s in products), np.zeros_like(fresh[0].solids))
        by_size = solids + self._size_change(streams, feeds)
        water = sum(s.water_tph for s in fresh) + added - sum(s.water_tph for s in products)
        total_in = sum(s.solids_tph + s.water_tph for s in fresh) + added
        largest = max(float(np.max(np.abs(by_size))), float(np.max(np.abs(solids.sum(axis=0)))), abs(water))
        error = largest / total_in if total_in > 0 else 0.0
        return FlowsheetResult(streams, feeds, results, structure.tears, structure.order, structure.loops,
                               passes, changes, True, by_size, float(water), error, added, self.products,
                               list(self.feeds), structure.recycles)


def _smallest_tear_set(graph: nx.MultiDiGraph, on_loops: list[tuple]) -> tuple[tuple, ...]:
    """The first set of 0, 1, 2 ... edges of `on_loops` (in their order) whose removal leaves
    `graph` without loops; removing all of them always does."""
    for size in range(len(on_loops)):
        for tears in itertools.combinations(on_loops, size):
            cut = graph.copy()
            cut.remove_edges_from(tears)
            if nx.is_directed_acyclic_graph(cut):
                return tears
    return tuple(on_loops)


def _flows(stream: Stream) -> np.ndarray:
    """Every class-and-type solids flow and the water flow of `stream`, in t/h."""
    return np.append(stream.solids.ravel(), stream.water_tph)


def _largest_change(guesses: Mapping[str, Stream], streams: Mapping[str, Stream]) -> tuple[float, str]:
    """Largest relative change between the guessed and calculated tear streams, and the
    stream it occurs in; flows below MIN_FLOW_TPH in both are left out."""
    largest, worst = 0.0, ""
    for name, old in guesses.items():
        a, b = _flows(old), _flows(streams[name])
        big = np.maximum(np.abs(a), np.abs(b))
        keep = big >= MIN_FLOW_TPH
        change = float(np.max(np.abs(b - a)[keep] / big[keep])) if keep.any() else 0.0
        if change > largest or not worst:
            largest, worst = change, name
    return largest, worst


def _damped(calculated: Stream, old: Stream, damping: float) -> Stream:
    """The next guess: damping*calculated + (1 - damping)*old."""
    return Stream(calculated.grid, calculated.types,
                  damping * calculated.solids + (1.0 - damping) * old.solids,
                  damping * calculated.water_tph + (1.0 - damping) * old.water_tph)


# ---- simple units ----------------------------------------------------------------------


def splitter(feed: Stream, fraction: float) -> tuple[Stream, Stream]:
    """Split a feed in two: `fraction` (0 to 1) of every solids flow and of the water goes to
    the first product, the rest to the second."""
    if not (math.isfinite(fraction) and 0 <= fraction <= 1):
        raise ValueError(f"Splitter fraction to the first product must lie between 0 and 1; got {fraction}.")
    return feed.split(fraction, fraction)


def sump(feed: Stream, target_percent_solids: float) -> tuple[Stream, dict[str, float]]:
    """Add water to reach `target_percent_solids` (% by mass, above 0 up to 100); none is
    added when the pulp is already at or below the target. Returns (product,
    {"water_added_tph": water added in t/h})."""
    if not (math.isfinite(target_percent_solids) and 0 < target_percent_solids <= 100):
        raise ValueError(f"Sump target solids must lie above 0 and up to 100 %; got {target_percent_solids}.")
    if feed.solids_tph == 0 or feed.percent_solids <= target_percent_solids:
        return feed, {"water_added_tph": 0.0}
    product = feed.with_percent_solids(target_percent_solids)
    return product, {"water_added_tph": product.water_tph - feed.water_tph}


# ---- tables ----------------------------------------------------------------------------


def p80_um(stream: Stream) -> float:
    """Size in um that 80 % of the solids pass; NaN without solids or outside the size data."""
    if not stream.solids_tph > 0:
        return math.nan
    try:
        return size_at(stream.grid.meshes, stream.passing, 0.8)
    except ValueError:
        return math.nan


def stream_table(result: FlowsheetResult) -> pd.DataFrame:
    """One row per stream: solids and water in t/h, solids by mass in % and P80 in um."""
    rows = []
    for name, s in result.streams.items():
        pulp = s.solids_tph + s.water_tph
        rows.append({"Stream": name, "Solids (t/h)": s.solids_tph, "Water (t/h)": s.water_tph,
                     "Solids by mass (%)": 100.0 * s.solids_tph / pulp if pulp > 0 else math.nan,
                     "P80 (um)": p80_um(s)})
    return pd.DataFrame(rows)


# ---- King Fig. 10.1 --------------------------------------------------------------------


def identity(feed: Stream) -> Stream:
    """A unit that returns its feed unchanged (a stand-in for a mill in structure tests)."""
    return feed


def fig_10_1(feed: Stream) -> Flowsheet:
    """The structure of King Fig. 10.1 with simple units: identity mill and regrind mill,
    and splitters for the classifier (60 % to coarse), rougher (30 % to concentrate),
    scavenger (20 %) and cleaner (70 %). `feed` is the fresh feed to the mill (t/h)."""
    plant = Flowsheet()
    plant.add_unit("mill", identity)
    plant.add_unit("classifier", splitter, {"fraction": 0.6}, ("coarse", "fine"))
    plant.add_unit("rougher", splitter, {"fraction": 0.3}, ("concentrate", "tailing"))
    plant.add_unit("scavenger", splitter, {"fraction": 0.2}, ("concentrate", "tailing"))
    plant.add_unit("cleaner", splitter, {"fraction": 0.7}, ("concentrate", "tailing"))
    plant.add_unit("regrind", identity)
    plant.add_feed("fresh feed", feed, "mill")
    plant.connect("mill", "product", "classifier")
    plant.connect("classifier", "coarse", "mill")
    plant.connect("classifier", "fine", "rougher")
    plant.connect("rougher", "tailing", "scavenger")
    plant.connect("rougher", "concentrate", "cleaner")
    plant.connect("scavenger", "concentrate", "rougher")
    plant.connect("cleaner", "tailing", "regrind")
    plant.connect("regrind", "product", "rougher")
    plant.add_product("final tailing", "scavenger", "tailing")
    plant.add_product("final concentrate", "cleaner", "concentrate")
    return plant
