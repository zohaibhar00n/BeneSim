"""Physical validity checks of cyclone and circuit results (Prompt 26).

The models of BeneSim are empirical fits: they give an answer even where a real plant could
not run. Plitt's water split (King (2012) Eq. 4.161-4.167) has no spigot-capacity limit, so
the model can send more solids to the spigot than can flow out of it; a real cyclone ropes
long before that. These checks flag such results. Every limit carries its basis: physics, a
published equation, or engineering judgement (adjustable).

The solids volume fraction of a stream is solids_volume_m3_h / volume_flow_m3_h (water
1 t/m3); the circulating load is the solids of a tear stream over the fresh feed solids x 100.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from models.cyclone import cyclone_plitt, cyclone_plitt_flow, cyclone_simple, plitt_head_m
from models.flowsheet import Flowsheet, FlowsheetResult
from models.stream import Stream

INFO, WARNING, ERROR = "info", "warning", "error"
LEVELS: tuple[str, ...] = (INFO, WARNING, ERROR)

UF_WARN = 0.55  # solids volume fraction of a cyclone underflow
UF_LIMIT = 0.64
CL_WARN = 400.0  # circulating load in %
HEAD_TOL = 0.25  # relative difference between the head Plitt needs and the fixed head

UF_QUANTITY = "Underflow solids by volume"
CL_QUANTITY = "Circulating load"
HEAD_QUANTITY = "Feed head"
UF_WARN_MESSAGE = "Dense underflow: roping is likely"
UF_WARN_BASIS = ("engineering judgement - adjustable (set it from a roping criterion you can cite or from "
                 "plant data)")
UF_LIMIT_MESSAGE = ("Underflow denser than a random packing of equal spheres: outside the range where the "
                    "cyclone model can be trusted; a real cyclone would rope")
UF_LIMIT_BASIS = ("physics: random close packing of equal spheres is about 0.64 by volume (a wide size "
                  "distribution packs somewhat denser, so this is a plausibility limit, not an impossibility)")
CL_MESSAGE = "Very high circulating load: check mill and pump capacity"
CL_BASIS = "engineering judgement - adjustable"
HEAD_BASIS = "published equation (Plitt 1976)"
PLITT_DIMENSIONS = ("Dc", "Di", "Do", "Du", "h")


@dataclass(frozen=True)
class Limits:
    """The validity limits: uf_warn and uf_limit (solids volume fraction of a cyclone
    underflow, 0 to 1), cl_warn (circulating load in %) and head_tol (relative difference
    between the head Plitt's pressure equation needs and a fixed head)."""

    uf_warn: float = UF_WARN
    uf_limit: float = UF_LIMIT
    cl_warn: float = CL_WARN
    head_tol: float = HEAD_TOL

    def __post_init__(self) -> None:
        if not 0 < self.uf_warn < self.uf_limit <= 1:
            raise ValueError(f"The underflow warning ({self.uf_warn:g}) must lie above 0 and below the underflow "
                             f"limit ({self.uf_limit:g}), which must be at most 1 (solids volume fractions).")
        if not self.cl_warn > 0:
            raise ValueError(f"The circulating load warning must be above 0 %; got {self.cl_warn:g}.")
        if not self.head_tol > 0:
            raise ValueError(f"The head tolerance must be above 0; got {self.head_tol:g}.")


@dataclass(frozen=True)
class Finding:
    """One validity finding: level (info, warning or error), where (a stream or unit name),
    quantity, value and limit (unit: "fraction", "%" or "m"), message and basis."""

    level: str
    where: str
    quantity: str
    value: float
    limit: float
    message: str
    basis: str
    unit: str = ""


def solids_volume_fraction(stream: Stream) -> float:
    """Solids volume over pulp volume of `stream` (0 to 1; 0 for a stream without flow)."""
    volume = stream.volume_flow_m3_h
    return stream.solids_volume_m3_h / volume if volume > 0 else 0.0


def underflow_finding(underflow: Stream, where: str, limits: Limits = Limits()) -> Finding | None:
    """An error above uf_limit, else a warning above uf_warn, else None, for a cyclone underflow."""
    phi = solids_volume_fraction(underflow)
    if phi > limits.uf_limit:
        return Finding(ERROR, where, UF_QUANTITY, phi, limits.uf_limit, UF_LIMIT_MESSAGE, UF_LIMIT_BASIS, "fraction")
    if phi > limits.uf_warn:
        return Finding(WARNING, where, UF_QUANTITY, phi, limits.uf_warn, UF_WARN_MESSAGE, UF_WARN_BASIS, "fraction")
    return None


def load_finding(load_pct: float, where: str, limits: Limits = Limits()) -> Finding | None:
    """A warning when the circulating load `load_pct` (%) is above cl_warn, else None."""
    if load_pct > limits.cl_warn:
        return Finding(WARNING, where, CL_QUANTITY, load_pct, limits.cl_warn, CL_MESSAGE, CL_BASIS, "%")
    return None


def head_finding(feed: Stream, params: Mapping[str, Any], where: str, limits: Limits = Limits()) -> Finding | None:
    """For a fixed-head Plitt battery (params with Dc, Di, Do, Du, h in m, head_m in m and
    n_cyclones): an info when the head that Plitt's pressure equation needs for `feed` (kP = 1,
    models/cyclone.plitt_head_m) differs from head_m by more than head_tol, else None."""
    if not feed.solids_tph > 0:
        return None
    needed = plitt_head_m(feed, *(params[name] for name in PLITT_DIMENSIONS), params.get("n_cyclones", 1), 1.0)
    used = float(params["head_m"])
    if abs(needed / used - 1.0) <= limits.head_tol:
        return None
    message = (f"At this flow the Plitt pressure equation needs about {needed:.3g} m of head; the model uses "
               f"{used:.3g} m. Switch on head from flow to compare.")
    return Finding(INFO, where, HEAD_QUANTITY, needed, used, message, HEAD_BASIS, "m")


def check_unit(feed: Stream, underflow: Stream, params: Mapping[str, Any] | None = None,
               limits: Limits = Limits(), unit: str = "Cyclones", stream: str = "Underflow") -> list[Finding]:
    """The findings of one cyclone result: the solids by volume of its underflow (named
    `stream`) and, when `params` of a fixed-head Plitt battery are given (Dc, Di, Do, Du, h,
    head_m, n_cyclones), the head check of the unit (named `unit`)."""
    found = [underflow_finding(underflow, stream, limits)]
    if params is not None:
        found.append(head_finding(feed, params, unit, limits))
    return [f for f in found if f is not None]


def _underflow_name(plant: Flowsheet, unit: str) -> str | None:
    """The stream that leaves `unit` by its underflow port, or None."""
    return next((l.name for l in plant.links if l.from_unit == unit and l.port == "underflow"), None)


def cyclone_functions() -> tuple[Any, ...]:
    """The unit functions that are cyclones (Plitt with a fixed head or the head from the flow, or simple)."""
    return (cyclone_plitt, cyclone_plitt_flow, cyclone_simple)


def check_plant(plant: Flowsheet, result: FlowsheetResult, limits: Limits = Limits()) -> list[Finding]:
    """The findings of a solved flowsheet: the underflow of every cyclone unit (Plitt, Plitt with
    the head from the flow, or simple), the head check of every fixed-head Plitt unit, and the
    circulating load of every
    tear stream (its solids / fresh feed solids x 100, as models/plant.plant_kpis)."""
    found: list[Finding] = []
    for name, unit in plant.units.items():
        underflow = _underflow_name(plant, name)
        if unit.function not in cyclone_functions() or underflow is None:
            continue
        params = unit.params if unit.function is cyclone_plitt else None
        found += check_unit(result.unit_feeds[name], result.streams[underflow], params, limits, name, underflow)
    fresh = sum(result.streams[n].solids_tph for n in result.feeds)
    if fresh > 0:
        loads = (load_finding(100.0 * result.streams[t].solids_tph / fresh, t, limits) for t in result.tears)
        found += [f for f in loads if f is not None]
    return found
