"""What the sensitivity studio can study: a registry of targets, each a model with its
parameters (name, unit, default, min, max) and its metrics (name, unit).

Three groups:
(a) every unit type of the unit library (models/unit_library.py) with a chosen feed;
(b) every template and any builder flowsheet: each number parameter of each unit and the rate
    of each fresh feed, with circulating load, product solids, P80 and % passing a size,
    specific energy, grade and recovery;
(c) the models of the tool pages, each with its book example.
The models are the existing ones; nothing is copied here. A later module adds its target with
one line in TARGETS.
"""

import copy
import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cache
from typing import Any, NamedTuple

import numpy as np

from models.builder import Spec, build, connection_name, problems, stream_from_dict, stream_to_dict
from models.checks import REFERENCE_MINERALS
from models.crusher import (CONE_REFERENCE_MESHES_MM, CONE_REFERENCE_PASSING, JAW_EXAMPLE_DMAX_MM,
                            JAW_EXAMPLE_MESHES_MM, JAW_EXAMPLE_SLOPE)
from models.cyclone import FIG_10_8
from models.dense_medium import composite_washability, load_table_10_6, separate
from models.dewatering import (DATA_SETS, EXAMPLE_6_2, design_thickener, drum_filter, feed_flux_of, fit_filter_test,
                               load_example_6_2, rate_thickener, thickener_area, thickener_diameter, underflow_solids)
from models.flotation import flotation_bank
from models.flowsheet import Flowsheet, FlowsheetResult, p80_um
from models.magnetic import magnetite_feed
from models.mill import FIG_10_12, bond_duty
from models.plant import assay_names, component_tph, plant_kpis
from models.screen import TABLE_10_1
from models.settling import terminal_velocity
from models.sizes import SizeGrid, gates_gaudin_schuhmann, read_size_csv
from models.stream import ParticleType, Stream
from models.templates import (CRUSHING_DEFAULTS, GRINDING_DEFAULTS, GRINDING_FEED_PASSING, GRINDING_MESHES_UM,
                              TEMPLATES, flotation_feed, percent_passing, template, template_spec)
from models.unit_library import LIBRARY, Param, unit_type
from models.units import FOOT_M, INCH_MM, LB_FT3_KG_M3, SHORT_TON_T
from models.validity import solids_volume_fraction

FEED_RATE = "feed_tph"
FEED_PREFIX = "feed:"  # flowsheet parameter of a fresh feed's rate, e.g. "feed:fresh feed"
GROUPS = ("Tool models", "Units", "Flowsheets")
RATE_RANGE = (0.01, 10.0)  # a feed rate may go from 1 % to 10 times its starting value
NUMBER_KINDS = ("float", "int")


@dataclass(frozen=True)
class TargetParam:
    """A parameter that a study can change: name (key of the params dict), label, plain unit
    ("-" for none), default, allowed min and max, and whether it is a whole number."""

    name: str
    label: str
    unit: str
    default: float
    low: float
    high: float
    integer: bool = False

    @property
    def title(self) -> str:
        """Label with its unit, e.g. "Feed solids (t/h)"."""
        return f"{self.label} ({self.unit})"

    def sweep_range(self, spread: float = 0.5) -> tuple[float, float]:
        """A starting range for a study: the default -/+ `spread` of itself, inside min and max
        (min to max for a default of 0); whole numbers for a whole-number parameter."""
        if self.default == 0:
            low, high = self.low, self.high
        else:
            ends = sorted((self.default * (1 - spread), self.default * (1 + spread)))
            low, high = max(self.low, ends[0]), min(self.high, ends[1])
        return (float(math.ceil(low)), float(math.floor(high))) if self.integer else (low, high)


@dataclass(frozen=True)
class TargetMetric:
    """A result a study looks at: name, label, plain unit and function(results, size_um) ->
    value; uses_size marks a metric that needs a size (the % passing a size)."""

    name: str
    label: str
    unit: str
    function: Callable[[Any, float], float]
    uses_size: bool = False

    @property
    def title(self) -> str:
        """Label with its unit, e.g. "Circulating load (%)"."""
        return f"{self.label} ({self.unit})"


@dataclass(frozen=True)
class Target:
    """A model to study: key, title, group (one of GROUPS), King reference, parameters,
    metrics and model(params) -> results. flowsheet=True marks a whole plant (slow to run);
    passing_size_um is the starting size of the % passing metrics (NaN when none)."""

    key: str
    title: str
    group: str
    king_ref: str
    params: tuple[TargetParam, ...]
    metrics: tuple[TargetMetric, ...]
    model: Callable[[Mapping[str, Any]], Any]
    note: str = ""
    flowsheet: bool = False
    passing_size_um: float = math.nan
    base: dict[str, float] = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "base", {p.name: p.default for p in self.params})

    def param(self, name: str) -> TargetParam:
        """The parameter called `name`; ValueError naming the choices otherwise."""
        for p in self.params:
            if p.name == name:
                return p
        raise ValueError(f"{self.title} has no parameter '{name}'; its parameters are "
                         f"{', '.join(p.name for p in self.params)}.")

    def metric_def(self, name: str) -> TargetMetric:
        """The metric called `name`; ValueError naming the choices otherwise."""
        for m in self.metrics:
            if m.name == name:
                return m
        raise ValueError(f"{self.title} has no metric '{name}'; its metrics are "
                         f"{', '.join(m.name for m in self.metrics)}.")

    def metric(self, name: str, size_um: float | None = None) -> Callable[[Any], float]:
        """metric(results) -> value for models/sensitivity.py; size_um for a % passing metric
        (passing_size_um by default)."""
        m = self.metric_def(name)
        size = self.passing_size_um if size_um is None else float(size_um)
        return lambda results: m.function(results, size)

    def run(self, params: Mapping[str, Any]) -> Any:
        """Run the model with `params` over the base values: whole-number parameters rounded,
        each value checked against its min and max (ValueError naming it otherwise)."""
        values = dict(self.base)
        for name, value in params.items():
            p = self.param(name)
            number = float(value)
            if p.integer:
                number = float(round(number))
            if not (math.isfinite(number) and p.low <= number <= p.high):
                raise ValueError(f"{p.title} must lie between {p.low:g} and {p.high:g}; got {number:.6g}.")
            values[name] = int(number) if p.integer else number
        return self.model(values)


# ---- (a) single units ------------------------------------------------------------------------


class UnitRun(NamedTuple):
    """One unit run: its feed, its products by port and the results its function returned."""

    feed: Stream
    products: dict[str, Stream]
    results: dict[str, Any]


def run_unit(type_key: str, feed: Stream, params: Mapping[str, Any]) -> UnitRun:
    """Run unit type `type_key` of the unit library on `feed` with `params` over its defaults."""
    t = unit_type(type_key)
    out = t.function(feed, **{**t.defaults, **params})
    out = (out,) if isinstance(out, Stream) else tuple(out)
    details = dict(out[-1]) if len(out) == len(t.ports) + 1 and isinstance(out[-1], Mapping) else {}
    return UnitRun(feed, dict(zip(t.ports, out[:len(t.ports)])), details)


def _stream_p80(stream: Stream) -> float:
    """P80 in um; ValueError when it cannot be found (no solids or outside the size data)."""
    value = p80_um(stream)
    if math.isnan(value):
        raise ValueError("the P80 lies outside the size data")
    return value


def _passing(stream: Stream, size_um: float) -> float:
    """% of the solids of `stream` finer than `size_um`."""
    if not stream.solids_tph > 0:
        raise ValueError("the stream carries no solids")
    return percent_passing(stream, size_um)


def _ratio_pct(part: float, whole: float) -> float:
    """100 x part / whole; ValueError when whole is 0."""
    if not whole > 0:
        raise ValueError("there is nothing to divide by")
    return 100.0 * part / whole


def _sized(grid: SizeGrid) -> bool:
    """True when a stream on `grid` has a size distribution (two meshes or more) for P80 and
    % passing metrics."""
    return len(grid.meshes) >= 2


def _port_metrics(port: str, assays: Sequence[str], sized: bool) -> list[TargetMetric]:
    """Solids, water, P80 and % passing (when `sized`), and grade and recovery of each assay, of
    one product port."""
    name = port.capitalize()
    metrics = [
        TargetMetric(f"{port}_solids", f"{name} solids", "t/h", lambda r, s: r.products[port].solids_tph),
        TargetMetric(f"{port}_water", f"{name} water", "t/h", lambda r, s: r.products[port].water_tph)]
    if sized:
        metrics += [
            TargetMetric(f"{port}_p80", f"{name} P80", "um", lambda r, s: _stream_p80(r.products[port])),
            TargetMetric(f"{port}_passing", f"{name} passing the chosen size", "%",
                         lambda r, s: _passing(r.products[port], s), uses_size=True)]
    for a in assays:
        metrics += [
            TargetMetric(f"{port}_grade_{a}", f"{name} {a}", "%", lambda r, s, a=a: r.products[port].assay(a)),
            TargetMetric(f"{port}_recovery_{a}", f"Recovery of {a} to the {port}", "%",
                         lambda r, s, a=a: _ratio_pct(component_tph(r.products[port], a), component_tph(r.feed, a)))]
    return metrics


# Results of a unit function worth studying: (key in its results, name, label, unit, factor).
RESULT_METRICS: dict[str, tuple[tuple[str, str, str, str, float], ...]] = {
    "screen": (("efficiency", "efficiency", "Efficiency", "%", 100.0), ("AUF", "auf", "AUF", "-", 1.0),
               ("d50", "d50_mm", "Cut size d50", "mm", 1.0)),
    "cyclone_plitt": (("d50c", "d50c_um", "Cut size d50c", "um", 1.0), ("lam", "lam", "Sharpness λ", "-", 1.0),
                      ("water_to_underflow", "water_split", "Water to the underflow", "%", 100.0)),
    "cyclone_simple": (("water_to_underflow", "water_split", "Water to the underflow", "%", 100.0),),
    "cyclone_plitt_flow": (("d50c", "d50c_um", "Cut size d50c", "um", 1.0), ("lam", "lam", "Sharpness λ", "-", 1.0),
                           ("water_to_underflow", "water_split", "Water to the underflow", "%", 100.0),
                           ("head_m", "head_m", "Feed head H", "m", 1.0),
                           ("pressure_kpa", "pressure_kpa", "Feed pressure", "kPa", 1.0)),
    "ball_mill": (("specific_energy", "specific_energy", "Specific energy", "kWh/t", 1.0),),
    "flotation_bank": (("mass_pull_pct", "mass_pull", "Mass pull", "%", 1.0),),
    "spiral": (("mass_pull_pct", "mass_pull", "Mass pull", "%", 1.0),),
    "shaking_table": (("mass_pull_pct", "mass_pull", "Mass pull", "%", 1.0),),
}


def _result_metric(key: str, name: str, label: str, unit: str, factor: float) -> TargetMetric:
    """A metric read from the results dict of a unit function."""
    return TargetMetric(name, label, unit, lambda r, s: factor * float(r.results[key]))


def _middle_mesh(grid: SizeGrid) -> float:
    """The mesh in the middle of a size grid (um): the starting size of % passing metrics."""
    return float(grid.meshes[len(grid.meshes) // 2])


def _unit_param(p: Param, defaults: Mapping[str, Any], limits: Mapping[str, tuple[float, float]]) -> TargetParam:
    """A TargetParam from a unit-library parameter, with another default or range when given."""
    low, high = limits.get(p.name, (p.low, p.high))
    default = float(defaults.get(p.name, p.default))
    return TargetParam(p.name, p.label, p.unit, default, min(low, default), max(high, default), p.kind == "int")


def unit_target(type_key: str, feed: Stream, feed_name: str, key: str | None = None, title: str | None = None,
                group: str = "Units", settings: Mapping[str, Any] | None = None,
                limits: Mapping[str, tuple[float, float]] | None = None, king_ref: str | None = None,
                note: str = "") -> Target:
    """A unit type of the unit library fed with `feed` (called `feed_name`): its number
    parameters (other kinds stay at `settings` or their defaults) and the feed rate (t/h);
    metrics for every product port, the solids split and the results of RESULT_METRICS."""
    t = unit_type(type_key)
    if not feed.solids_tph > 0:
        raise ValueError(f"The feed '{feed_name}' carries no solids, so the {t.title} cannot be studied.")
    fixed = dict(settings or {})
    params = [TargetParam(FEED_RATE, "Feed solids", "t/h", feed.solids_tph, RATE_RANGE[0] * feed.solids_tph,
                          RATE_RANGE[1] * feed.solids_tph)]
    params += [_unit_param(p, fixed, limits or {}) for p in t.params if p.kind in NUMBER_KINDS]
    metrics = [m for port in t.ports for m in _port_metrics(port, assay_names(feed), _sized(feed.grid))]
    if len(t.ports) > 1:
        first = t.ports[0]
        metrics.insert(0, TargetMetric("split", f"Solids to the {first}", "%",
                                       lambda r, s: _ratio_pct(r.products[first].solids_tph, r.feed.solids_tph)))
    metrics += [_result_metric(*m) for m in RESULT_METRICS.get(type_key, ())]

    def model(values: Mapping[str, Any]) -> UnitRun:
        """The unit on the feed scaled to the feed rate."""
        unit_values = {k: v for k, v in values.items() if k != FEED_RATE}
        return run_unit(type_key, feed.scaled(values[FEED_RATE] / feed.solids_tph), {**fixed, **unit_values})

    return Target(key or f"unit:{type_key}", title or f"{t.title} ({feed_name})", group, king_ref or t.king_ref,
                  tuple(params), tuple(metrics), model, note or t.note, passing_size_um=_middle_mesh(feed.grid))


# ---- feeds -----------------------------------------------------------------------------------


def grinding_feed() -> Stream:
    """The fresh feed of the grinding circuit template (163.2 t/h at 80 % solids, 3.5 t/m3; its
    size distribution is an assumption of this project, not from the book)."""
    pulp = GRINDING_DEFAULTS["feed"]
    return Stream.from_passing(SizeGrid(GRINDING_MESHES_UM), GRINDING_FEED_PASSING, pulp["solids_tph"],
                               pulp["percent_solids"], pulp["density_t_m3"])


def cone_feed(solids_tph: float) -> Stream:
    """The cone crusher reference feed of Prompt 6, dry at 2.65 t/m3."""
    grid = SizeGrid(tuple(1000.0 * m for m in CONE_REFERENCE_MESHES_MM))
    return Stream.from_passing(grid, CONE_REFERENCE_PASSING, solids_tph, 100.0, 2.65)


def jaw_feed() -> Stream:
    """The jaw example feed of the Crushers page: 100 t/h dry, Gates-Gaudin-Schuhmann with
    Dmax 400 mm and slope 1."""
    meshes = tuple(1000.0 * m for m in JAW_EXAMPLE_MESHES_MM)
    passing = 100.0 * gates_gaudin_schuhmann(meshes, 1000.0 * JAW_EXAMPLE_DMAX_MM, JAW_EXAMPLE_SLOPE)
    return Stream.from_passing(SizeGrid(meshes), passing, 100.0, 100.0, 2.65)


def fig_10_8_feed(solids_tph: float) -> Stream:
    """The cyclone feed of King Fig. 10.8 with 100 % passing 6717 um, at 66.9 % solids and
    3.5 t/m3 (as the checks of Examples 10.2 and 10.3)."""
    meshes, passing = read_size_csv(FIG_10_8)
    return Stream.from_passing(SizeGrid((6717.0, *meshes)), np.r_[100.0, passing], solids_tph, 66.9, 3.5)


def table_10_1_feed() -> Stream:
    """The dry screen feed of King Table 10.1 (99.4 short t/h, Example 10.1)."""
    meshes, passing = read_size_csv(TABLE_10_1, "feed")
    return Stream.from_passing(SizeGrid(tuple(meshes)), passing, 99.4 * SHORT_TON_T, 100.0, 2.65)


# Limits (mm) of the Table 10.6a size fractions, as given in Prompt 9.
COAL_MESHES_MM = (76.2, 38.1, 19.05, 9.525, 0.600, 0.150, 0.075)


def coal_feed() -> Stream:
    """The raw coal of King Table 10.6 as a dry stream of 100 t/h: one particle type per
    density fraction (representative density, props ash_pct) in the composite proportions,
    over the Table 10.6a size fractions."""
    coal = load_table_10_6()
    shares = composite_washability(coal.sizes["weight_pct"], coal.washability) / 100.0
    types = [ParticleType(f"{row.sg_rep:g}", float(row.sg_rep), {"ash_pct": float(row.ash_pct)})
             for row in coal.densities.itertuples()]
    grid = SizeGrid(tuple(1000.0 * m for m in COAL_MESHES_MM))
    sizes = coal.sizes["weight_pct"].to_numpy(float) / 100.0
    return Stream.from_types(grid, types, sizes / sizes.sum(), shares / shares.sum(), 100.0, 100.0)


# The chosen feed of each unit type (a): (title, feed).
UNIT_FEEDS: dict[str, Callable[[], tuple[str, Stream]]] = {
    "splitter": lambda: ("grinding fresh feed", grinding_feed()),
    "sump": lambda: ("grinding fresh feed", grinding_feed()),
    "screen": lambda: ("crushing fresh feed", cone_feed(CRUSHING_DEFAULTS["feed"]["solids_tph"])),
    "cyclone_plitt": lambda: ("King Fig. 10.8", fig_10_8_feed(417.96)),
    "cyclone_simple": lambda: ("King Fig. 10.8", fig_10_8_feed(417.96)),
    "cyclone_plitt_flow": lambda: ("King Fig. 10.8", fig_10_8_feed(417.96)),
    "jaw_crusher": lambda: ("jaw example feed", jaw_feed()),
    "cone_crusher": lambda: ("crushing fresh feed", cone_feed(CRUSHING_DEFAULTS["feed"]["solids_tph"])),
    "ball_mill": lambda: ("grinding fresh feed", grinding_feed()),
    "dense_medium": lambda: ("King Table 10.6 coal", coal_feed()),
    "flotation_bank": lambda: ("Prompt 10 flotation feed", flotation_feed(100.0, 30.0)),
    "magnetic_drum": lambda: ("magnetite grade classes", magnetite_feed(grinding_feed())),
    "jig": lambda: ("King Table 10.6 coal", coal_feed()),
    "spiral": lambda: ("King Table 10.6 coal", coal_feed()),
    "shaking_table": lambda: ("King Table 10.6 coal", coal_feed()),
    "thickener": lambda: ("grinding fresh feed", grinding_feed()),
    "separator_by_type": lambda: ("grinding fresh feed", grinding_feed()),
    "pass_through": lambda: ("grinding fresh feed", grinding_feed()),
}


def library_unit_target(type_key: str) -> Target:
    """Unit type `type_key` with its chosen feed (UNIT_FEEDS)."""
    if type_key not in UNIT_FEEDS:
        raise ValueError(f"No feed is chosen for the unit type '{type_key}'.")
    name, feed = UNIT_FEEDS[type_key]()
    return unit_target(type_key, feed, name)


# ---- (b) flowsheets --------------------------------------------------------------------------


class PlantRun(NamedTuple):
    """One solved plant: the flowsheet and its result."""

    plant: Flowsheet
    result: FlowsheetResult


def _feed_param(feed: Mapping[str, Any]) -> TargetParam:
    """The rate parameter of a fresh feed of a builder spec."""
    rate = stream_from_dict(feed["stream"]).solids_tph
    return TargetParam(FEED_PREFIX + feed["name"], f"{feed['name']} rate", "t/h", rate,
                       RATE_RANGE[0] * rate, RATE_RANGE[1] * rate)


def _spec_unit_params(unit: Mapping[str, Any]) -> list[TargetParam]:
    """The number parameters of a unit of a builder spec, named "<unit>:<parameter>"."""
    params = []
    for p in unit_type(unit["type"]).params:
        if p.kind in NUMBER_KINDS:
            q = _unit_param(p, unit.get("params", {}), {})
            params.append(TargetParam(f"{unit['name']}:{p.name}", f"{unit['name']}: {p.label}", p.unit, q.default,
                                      q.low, q.high, q.integer))
    return params


def spec_with(spec: Spec, values: Mapping[str, Any]) -> Spec:
    """A copy of builder spec `spec` with feed rates ("feed:<feed>") and unit parameters
    ("<unit>:<parameter>") set to `values`; a feed keeps its % solids and size distribution."""
    new = copy.deepcopy(dict(spec))
    for feed in new["feeds"]:
        name = FEED_PREFIX + feed["name"]
        if name in values:
            stream = stream_from_dict(feed["stream"])
            feed["stream"] = stream_to_dict(stream.scaled(float(values[name]) / stream.solids_tph))
    for unit in new["units"]:
        for p in unit_type(unit["type"]).params:
            name = f"{unit['name']}:{p.name}"
            if name in values:
                unit.setdefault("params", {})[p.name] = values[name]
    return new


def _recycle_load(run: PlantRun, recycles: Sequence[str]) -> float:
    """Solids of the recycle streams over the fresh feed solids, in %."""
    fresh = sum(run.result.streams[n].solids_tph for n in run.result.feeds)
    return _ratio_pct(sum(run.result.streams[n].solids_tph for n in recycles), fresh)


def _feed_component(run: PlantRun, assay: str) -> float:
    """t/h of the component of `assay` in all fresh feeds."""
    return sum(component_tph(run.result.streams[n], assay) for n in run.result.feeds)


CYCLONE_TYPES = ("cyclone_plitt", "cyclone_plitt_flow", "cyclone_simple")


def _underflow_metrics(spec: Spec) -> list[TargetMetric]:
    """The solids by volume (%) of every stream that leaves a cyclone by its underflow port (Prompt 26)."""
    types = {u["name"]: u["type"] for u in spec["units"]}
    names = [connection_name(c) for c in spec["connections"]
             if c["port"] == "underflow" and types.get(c["from"]) in CYCLONE_TYPES]
    return [TargetMetric(f"{n}:solids_volume", f"{n} solids by volume", "%",
                         lambda r, s, n=n: 100.0 * solids_volume_fraction(r.result.streams[n])) for n in names]


def _plant_metrics(plant: Flowsheet, spec: Spec, recycles: Sequence[str]) -> list[TargetMetric]:
    """Circulating load, then solids, P80, % passing, grade and recovery of each product, the
    specific energy when a unit draws power, the solids by volume of every cyclone underflow and
    the water added (Prompt 26)."""
    metrics = []
    if recycles:
        metrics.append(TargetMetric("circulating_load", "Circulating load", "%",
                                    lambda r, s: _recycle_load(r, recycles)))
    feed = stream_from_dict(spec["feeds"][0]["stream"])
    for product in plant.products:
        metrics.append(TargetMetric(f"{product}:solids", f"{product} solids", "t/h",
                                    lambda r, s, p=product: r.result.streams[p].solids_tph))
        if _sized(feed.grid):
            metrics += [
                TargetMetric(f"{product}:p80", f"{product} P80", "um",
                             lambda r, s, p=product: _stream_p80(r.result.streams[p])),
                TargetMetric(f"{product}:passing", f"{product} passing the chosen size", "%",
                             lambda r, s, p=product: _passing(r.result.streams[p], s), uses_size=True)]
        for a in assay_names(feed):
            metrics += [
                TargetMetric(f"{product}:grade_{a}", f"{product} grade {a}", "%",
                             lambda r, s, p=product, a=a: r.result.streams[p].assay(a)),
                TargetMetric(f"{product}:recovery_{a}", f"Recovery of {a} to the {product}", "%",
                             lambda r, s, p=product, a=a: _ratio_pct(component_tph(r.result.streams[p], a),
                                                                     _feed_component(r, a)))]
    if any(u["type"] == "ball_mill" for u in spec["units"]):
        metrics.append(TargetMetric("specific_energy", "Specific energy", "kWh/t",
                                    lambda r, s: plant_kpis(r.plant, r.result)["specific_energy_kwh_t"]))
    metrics += _underflow_metrics(spec)
    metrics.append(TargetMetric("water_added", "Water added", "t/h", lambda r, s: r.result.water_added_tph))
    return metrics


def flowsheet_target(spec: Spec, key: str, title: str, recycles: Sequence[str] | None = None,
                     king_ref: str = "King Sec. 10.3", note: str = "") -> Target:
    """A builder flowsheet `spec` as a target: the rate of each fresh feed and every number
    parameter of every unit; `recycles` are the streams of the circulating load (the tear
    streams of the plant when not given). ValueError listing the problems of a broken spec."""
    found = problems(spec)
    if found:
        raise ValueError("The flowsheet cannot be studied: " + " ".join(found))
    plant = build(spec)
    loads = list(recycles) if recycles is not None else plant.structure().tears
    params = [_feed_param(f) for f in spec["feeds"]] + [p for u in spec["units"] for p in _spec_unit_params(u)]

    def model(values: Mapping[str, Any]) -> PlantRun:
        """Build and solve the plant with these values."""
        built = build(spec_with(spec, values))
        return PlantRun(built, built.solve())

    first_feed = stream_from_dict(spec["feeds"][0]["stream"])
    return Target(key, title, "Flowsheets", king_ref, tuple(params), tuple(_plant_metrics(plant, spec, loads)),
                  model, note, flowsheet=True, passing_size_um=_middle_mesh(first_feed.grid))


def template_target(key: str) -> Target:
    """Template `key` of models/templates.py with its recycle streams."""
    t = template(key)
    return flowsheet_target(template_spec(key), f"flowsheet:{key}", t.title, (t.recycle, *t.more_recycles),
                            t.king_ref, t.assumption)


# ---- (c) the models of the tool pages --------------------------------------------------------


def _metric(name: str, label: str, unit: str, key: str, factor: float = 1.0) -> TargetMetric:
    """A metric read from a results dict (or the field of a named tuple) by key."""
    def read(results: Any, size: float) -> float:
        """The metric's value from one run's results."""
        value = results[key] if isinstance(results, Mapping) else getattr(results, key)
        return factor * float(value)
    return TargetMetric(name, label, unit, read)


def bond_target() -> Target:
    """Bond's law, King (2012) Eq. 5.29-5.34 (models/mill.bond_duty), with the Bond example of
    the Grinding mill page: Wi 12 kWh/t, F80 10,000 um, P80 100 um, 100 t/h."""
    params = (TargetParam("Wi", "Bond work index Wi", "kWh/t", 12.0, 0.1, 100.0),
              TargetParam("F80", "Feed size F80", "um", 10000.0, 1.0, 1e6),
              TargetParam("P80", "Product size P80", "um", 100.0, 1.0, 1e6),
              TargetParam("tph", "Tonnage", "t/h", 100.0, 0.1, 20000.0),
              TargetParam("multiplier", "Efficiency multiplier", "-", 1.0, 0.1, 5.0))
    metrics = (_metric("energy", "Specific energy W", "kWh/t", "energy"), _metric("power", "Power", "kW", "power"),
               _metric("reduction_ratio", "Reduction ratio F80/P80", "-", "reduction_ratio"))
    return Target("tool:bond", "Bond energy", "Tool models", "King Eq. 5.29-5.34", params, metrics,
                  lambda v: bond_duty(v["Wi"], v["F80"], v["P80"], v["tph"], v["multiplier"]))


def settling_target() -> Target:
    """Terminal settling velocity of a sphere, King (2012) Sec. 4.5 (Karamanev, Eq. 4.93 and
    4.100), with the example of the Settling velocity page: 100 um, 2,820 and 982 kg/m3,
    1.3 mPa s."""
    params = (TargetParam("size_um", "Particle size", "um", 100.0, 1.0, 10000.0),
              TargetParam("rho_s", "Solid density", "kg/m3", 2820.0, 100.0, 25000.0),
              TargetParam("rho_f", "Fluid density", "kg/m3", 982.0, 0.5, 20000.0),
              TargetParam("mu_mpas", "Viscosity", "mPa s", 1.3, 0.001, 100000.0))
    metrics = (_metric("velocity", "Terminal velocity", "mm/s", "vT", 1000.0), _metric("rep", "Reynolds number Rep", "-", "Rep"))
    return Target("tool:settling", "Settling velocity", "Tool models", "King Sec. 4.5, Eq. 4.93 and 4.100", params,
                  metrics, lambda v: terminal_velocity(v["size_um"] * 1e-6, v["rho_s"], v["rho_f"], v["mu_mpas"] * 1e-3))


def screen_target() -> Target:
    """The Karra screen of King Example 10.1 (Table 10.1 feed; 1.25 in aperture, 0.5 in wire,
    20 deg, 16 ft by 0.8 ft, 110 lb/ft3, dry, top deck), in metric units."""
    example = {"aperture_mm": 1.25 * INCH_MM, "wire_mm": 0.5 * INCH_MM, "angle_deg": 20.0, "length_m": 16 * FOOT_M,
               "width_m": 0.8 * FOOT_M, "bulk_density": 110 * LB_FT3_KG_M3, "deck": 1, "wet": False}
    return unit_target("screen", table_10_1_feed(), "King Table 10.1", "tool:screen",
                       "Vibrating screen (King Example 10.1)", "Tool models", example, {"width_m": (0.05, 10.0)})


def cyclone_plitt_target() -> Target:
    """The three Plitt cyclones of King Example 10.2 on the Fig. 10.8 feed (417.96 t/h)."""
    return unit_target("cyclone_plitt", fig_10_8_feed(417.96), "King Fig. 10.8", "tool:cyclone_plitt",
                       "Hydrocyclone, Plitt model (King Example 10.2)", "Tool models")


def cyclone_simple_target() -> Target:
    """The simple hydrocyclone (given partition curve) of the Hydrocyclone page on the Fig. 10.8
    feed: d50c 243.7 um, SI 0.1274, bypass 0.2532."""
    return unit_target("cyclone_simple", fig_10_8_feed(417.96), "King Fig. 10.8", "tool:cyclone_simple",
                       "Hydrocyclone, simple model (King Fig. 10.8 feed)", "Tool models")


def jaw_target() -> Target:
    """The jaw crusher of the Crushers page (OSS 100 mm, PT 0.90) on the jaw example feed."""
    return unit_target("jaw_crusher", jaw_feed(), "jaw example feed", "tool:jaw", "Jaw crusher (Crushers page)",
                       "Tool models", limits={"oss_mm": (1.0, 1000.0)})


def cone_target() -> Target:
    """The cone crusher reference case of Prompt 6 (100 t/h of the reference feed)."""
    return unit_target("cone_crusher", cone_feed(100.0), "cone reference feed", "tool:cone",
                       "Cone crusher (reference case)", "Tool models")


def ball_mill_target() -> Target:
    """The ball mill of King Fig. 10.12 (616 kW) fed 254.8 t/h of the Fig. 10.8 feed."""
    return unit_target("ball_mill", fig_10_8_feed(254.8), "King Fig. 10.8, 254.8 t/h", "tool:ball_mill",
                       "Ball mill (King Fig. 10.12)", "Tool models", {**FIG_10_12, "mixers": 1})


@cache
def _coal() -> Any:
    """King Table 10.6, read once."""
    return load_table_10_6()


def _separate(v: Mapping[str, float]) -> dict[str, Any]:
    """Dense-medium separation of the Table 10.6 coal (curve form 3, logistic)."""
    coal = _coal()
    return separate(coal.washability, coal.sizes["weight_pct"], coal.rep_sizes_mm, coal.densities["sg_rep"],
                    coal.densities["ash_pct"], v["rho50"], v["Ic"], 3, v["alpha"], v["beta"])


def dense_medium_target() -> Target:
    """Dense-medium separation of the Table 10.6 coal, King Sec. 7.2 (Table 7.1 form 3 with the
    short circuits of Eq. 7.6), with the example of the page: cut 1.50 t/m3, Ic 0.02."""
    params = (TargetParam("rho50", "Cut density ρ50", "t/m3", 1.50, 1.20, 2.50),
              TargetParam("Ic", "Imperfection Ic", "-", 0.02, 0.0001, 0.5),
              TargetParam("alpha", "Short circuit to sinks α", "-", 0.0, 0.0, 0.5),
              TargetParam("beta", "Short circuit to floats β", "-", 0.0, 0.0, 0.5))
    metrics = (_metric("yield", "Clean-coal yield", "%", "floats_yield"), _metric("ash", "Clean-coal ash", "%", "floats_ash"),
               _metric("sinks_ash", "Reject ash", "%", "sinks_ash"),
               _metric("organic_efficiency", "Organic efficiency", "%", "organic_efficiency"))
    return Target("tool:dense_medium", "Dense-medium separation (King Table 10.6 coal)", "Tool models",
                  "King Sec. 7.2, Table 7.1, Eq. 7.6", params, metrics, _separate)


def flotation_target() -> Target:
    """The reference bank of Prompt 10, King Sec. 9.8, Eq. 9.122-9.131: 100 t/h at 30 % solids
    in 6 cells of 20 m3 (illustrative rate constants)."""
    params = (TargetParam("feed_tph", "Feed rate", "t/h", 100.0, 0.1, 10000.0),
              TargetParam("solids", "Feed solids", "%", 30.0, 1.0, 70.0),
              TargetParam("cells", "Number of cells", "-", 6, 1, 50, integer=True),
              TargetParam("volume", "Effective volume per cell", "m3", 20.0, 0.1, 1000.0),
              TargetParam("gamma", "Froth transmission γ", "-", 1.0, 0.01, 1.0),
              TargetParam("conc_solids", "Concentrate solids", "%", 35.0, 1.0, 90.0))
    metrics = (_metric("recovery", "Cu recovery", "%", "metal_recovery_pct"),
               _metric("grade", "Concentrate grade", "%", "conc_grade_pct"),
               _metric("tail_grade", "Tailing grade", "%", "tail_grade_pct"), _metric("mass_pull", "Mass pull", "%", "mass_pull_pct"))
    return Target("tool:flotation", "Flotation bank (Prompt 10 reference case)", "Tool models",
                  "King Sec. 9.8, Eq. 9.122-9.131", params, metrics,
                  lambda v: flotation_bank(v["feed_tph"], v["solids"], REFERENCE_MINERALS, int(v["cells"]), v["volume"],
                                           v["gamma"], v["conc_solids"]))


GOLD_ORE = DATA_SETS["gold_ore"].model


def _thickener_design(v: Mapping[str, float]) -> dict[str, float]:
    """Area, diameter and underflow solids of a thickener designed for a target underflow."""
    point = design_thickener(GOLD_ORE, v["target_cd"])
    area = thickener_area(v["solids_tph"], point.feed_flux)
    return {"area": area, "diameter": thickener_diameter(area),
            "underflow_solids": 100.0 * underflow_solids(point.cd, 1000.0 * v["density"])}


def _thickener_rating(v: Mapping[str, float]) -> dict[str, float]:
    """Underflow of a thickener of given area; ValueError when it is overloaded."""
    point = rate_thickener(GOLD_ORE, feed_flux_of(v["solids_tph"], v["area"]))
    return {"cd": point.cd, "underflow_solids": 100.0 * underflow_solids(point.cd, 1000.0 * v["density"])}


THICKENER_FEED = (TargetParam("solids_tph", "Solids feed", "t/h", 100.0, 0.1, 10000.0),
                  TargetParam("density", "Solid density", "t/m3", 2.65, 1.0, 8.0))


def thickener_design_target() -> Target:
    """Thickener design for a target underflow, King (2012) Eq. 6.27-6.29, the flocculated gold
    ore of King Fig. 6.5: 100 t/h to 700 kg/m3."""
    params = (*THICKENER_FEED, TargetParam("target_cd", "Target underflow", "kg/m3", 700.0, 1.0, 3000.0))
    metrics = (_metric("area", "Thickener area", "m2", "area"), _metric("diameter", "Diameter", "m", "diameter"),
               _metric("underflow_solids", "Underflow solids", "%", "underflow_solids"))
    return Target("tool:thickener_design", "Thickener design (King Fig. 6.5 gold ore)", "Tool models",
                  "King Sec. 6.1, Eq. 6.27-6.29", params, metrics, _thickener_design)


def thickener_rating_target() -> Target:
    """Rating of a thickener of 600 m2 fed 100 t/h of the gold ore, King (2012) Eq. 6.27-6.29;
    an overloaded thickener gives no result."""
    params = (*THICKENER_FEED, TargetParam("area", "Thickener area", "m2", 600.0, 1.0, 100000.0))
    metrics = (_metric("cd", "Underflow concentration", "kg/m3", "cd"),
               _metric("underflow_solids", "Underflow solids", "%", "underflow_solids"))
    return Target("tool:thickener_rating", "Thickener rating (King Fig. 6.5 gold ore)", "Tool models",
                  "King Sec. 6.1, Eq. 6.27-6.29", params, metrics, _thickener_rating)


@cache
def _example_6_2_constants() -> tuple[float, float]:
    """Specific cake resistance (m/kg) and medium resistance (1/m) fitted to King Example 6.2."""
    test = load_example_6_2()
    fit = fit_filter_test(test["time_s"], test["volume_m3"], **EXAMPLE_6_2)
    return fit.alpha, fit.rm


def _drum(v: Mapping[str, float]) -> Any:
    """The rotary drum filter with the Example 6.2 cake."""
    alpha, rm = _example_6_2_constants()
    return drum_filter(v["diameter"], v["length"], math.radians(v["angle"]), v["speed"] / 60.0, 1000.0 * v["dp"],
                       alpha, rm, EXAMPLE_6_2["mu_pa_s"], EXAMPLE_6_2["cs_kg_m3"])


def drum_filter_target() -> Target:
    """The reference drum of Prompt 11 (2 m by 3 m, 120 deg, 1 rev/min, 60 kPa) with the cake of
    King Example 6.2, King (2012) Eq. 6.58."""
    params = (TargetParam("diameter", "Drum diameter", "m", 2.0, 0.1, 10.0),
              TargetParam("length", "Drum length", "m", 3.0, 0.1, 20.0),
              TargetParam("angle", "Submerged angle", "deg", 120.0, 1.0, 359.0),
              TargetParam("speed", "Drum speed", "rev/min", 1.0, 0.01, 20.0),
              TargetParam("dp", "Pressure drop", "kPa", 60.0, 1.0, 100.0))
    metrics = (_metric("filtrate", "Filtrate", "m3/h", "filtrate_m3_h"), _metric("cake", "Dry cake", "kg/h", "cake_kg_h"),
               _metric("submergence", "Submergence time", "s", "submergence_s"))
    return Target("tool:drum_filter", "Drum filter (King Example 6.2 cake)", "Tool models", "King Sec. 6.3, Eq. 6.58",
                  params, metrics, _drum)


# ---- the registry ----------------------------------------------------------------------------

TARGETS: dict[str, Callable[[], Target]] = {
    "tool:bond": bond_target,
    "tool:settling": settling_target,
    "tool:screen": screen_target,
    "tool:cyclone_plitt": cyclone_plitt_target,
    "tool:cyclone_simple": cyclone_simple_target,
    "tool:jaw": jaw_target,
    "tool:cone": cone_target,
    "tool:ball_mill": ball_mill_target,
    "tool:dense_medium": dense_medium_target,
    "tool:flotation": flotation_target,
    "tool:thickener_design": thickener_design_target,
    "tool:thickener_rating": thickener_rating_target,
    "tool:drum_filter": drum_filter_target,
    **{f"unit:{k}": (lambda k=k: library_unit_target(k)) for k in LIBRARY},
    **{f"flowsheet:{k}": (lambda k=k: template_target(k)) for k in TEMPLATES},
}


@cache
def target(key: str) -> Target:
    """The registered target called `key` (built once); ValueError naming the choices otherwise."""
    if key not in TARGETS:
        raise ValueError(f"Unknown target '{key}'; choose one of {', '.join(TARGETS)}.")
    return TARGETS[key]()


def target_titles() -> dict[str, str]:
    """{key: title} of every registered target, without building the flowsheets."""
    titles = {}
    for key in TARGETS:
        kind, name = key.split(":", 1)
        if kind == "flowsheet":
            titles[key] = template(name).title
        elif kind == "unit":
            titles[key] = f"{LIBRARY[name].title} ({UNIT_FEEDS[name]()[0]})"
        else:
            titles[key] = target(key).title
    return titles


def group_of(key: str) -> str:
    """The group of a registered target key: "Tool models", "Units" or "Flowsheets"."""
    return {"tool": GROUPS[0], "unit": GROUPS[1], "flowsheet": GROUPS[2]}[key.split(":", 1)[0]]

