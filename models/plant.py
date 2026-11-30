"""Plant dashboard numbers of a solved flowsheet (King (2012) Sec. 10.3): the summary of a
stream, the power of the units, the plant's key figures, the water balance and the flows of
a Sankey diagram. Flows in t/h, sizes in um, densities in t/m3, power in kW.
"""

import math
from numbers import Real
from typing import Any

import pandas as pd

from models.flowsheet import Flowsheet, FlowsheetResult
from models.sizes import size_at
from models.stream import WATER_DENSITY_T_M3, Stream

BASES = ("solids", "water")
ASSAY_BASIS = "assay:"
WATER_NODE = "Water added"
WATER_COLUMN = "Water (t/h)"


def assay_names(stream: Stream) -> list[str]:
    """The number properties (assays) of the particle types of `stream`, in order of first use."""
    return list(dict.fromkeys(k for t in stream.types for k, v in t.props.items()
                              if isinstance(v, Real) and not isinstance(v, bool)))


def component_tph(stream: Stream, prop: str) -> float:
    """t/h of the component that assay `prop` (in %) measures: sum of the solids of each
    type x its assay / 100; types without the assay count as 0."""
    values = []
    for t in stream.types:
        value = t.props.get(prop, 0.0)
        if not isinstance(value, Real) or isinstance(value, bool):
            raise ValueError(f"Property '{prop}' of type '{t.name}' is not a number, so it is not an assay.")
        values.append(float(value))
    return float(sum(m * v for m, v in zip(stream.type_tph, values))) / 100.0


def _size_um(stream: Stream, fraction: float) -> float:
    """Size in um that `fraction` of the solids pass; NaN without solids, with one size class
    or outside the size data."""
    if not stream.solids_tph > 0 or stream.grid.n < 2:
        return math.nan
    try:
        return size_at(stream.grid.meshes, stream.passing, fraction)
    except ValueError:
        return math.nan


def stream_summary(stream: Stream) -> dict[str, Any]:
    """The summary of a stream: solids_tph, water_tph and pulp_tph (t/h), percent_solids (% by
    mass), pulp_density_t_m3 (t/m3; water's for a stream of water only), volume_m3_h (pulp
    volume flow in m3/h), d50_um and d80_um (um; NaN where they cannot be found) and assays
    {prop: stream.assay(prop)} (%; NaN without solids). Missing values are NaN."""
    solids, water = stream.solids_tph, stream.water_tph
    pulp = solids + water
    if solids > 0:
        density = stream.pulp_density_t_m3
    else:
        density = WATER_DENSITY_T_M3 if water > 0 else math.nan
    return {"solids_tph": solids, "water_tph": water, "pulp_tph": pulp,
            "percent_solids": 100.0 * solids / pulp if pulp > 0 else math.nan,
            "pulp_density_t_m3": density, "volume_m3_h": stream.volume_flow_m3_h,
            "d50_um": _size_um(stream, 0.5), "d80_um": _size_um(stream, 0.8),
            "assays": {p: stream.assay(p) if solids > 0 else math.nan for p in assay_names(stream)}}


def unit_power(result: FlowsheetResult) -> dict[str, float]:
    """{unit name: net power in kW} for the units that report "net_power_kw" in their results
    (the ball mill)."""
    return {unit: float(details["net_power_kw"]) for unit, details in result.unit_results.items()
            if "net_power_kw" in details}


def water_added(result: FlowsheetResult) -> dict[str, float]:
    """{unit name: water added in t/h} for the units that report "water_added_tph" (sumps)."""
    return {unit: float(details["water_added_tph"]) for unit, details in result.unit_results.items()
            if "water_added_tph" in details}


def _solids(result: FlowsheetResult, names: list[str]) -> float:
    """Solids in t/h of the streams `names` together."""
    return float(sum(result.streams[n].solids_tph for n in names))


def plant_kpis(flowsheet: Flowsheet, result: FlowsheetResult, assay: str | None = None,
               product: str | None = None) -> dict[str, Any]:
    """The key figures of a solved plant.

    fresh_feed_tph: solids of all fresh feeds (t/h); products_tph: {product: solids t/h};
    circulating_load_pct: {tear stream: its solids / fresh feed solids x 100}; water_added_tph
    (sumps, t/h); power_kw: total net power of the units (kW); specific_energy_kwh_t: power /
    fresh feed (kWh/t; NaN when no unit reports power); balance_error from the engine. With
    an `assay` (e.g. "Cu_pct") and a `product` (a plant product's name) also grade_pct = the
    product's assay and recovery_pct = product solids x product assay / (feed solids x feed
    assay) x 100.
    """
    if product is not None and product not in flowsheet.products:
        raise ValueError(f"'{product}' is not a plant product; the products are {', '.join(flowsheet.products)}.")
    fresh = _solids(result, result.feeds)
    power = unit_power(result)
    total_power = float(sum(power.values()))
    kpis: dict[str, Any] = {
        "fresh_feed_tph": fresh,
        "products_tph": {name: result.streams[name].solids_tph for name in result.products},
        "circulating_load_pct": {name: 100.0 * result.streams[name].solids_tph / fresh if fresh > 0 else math.nan
                                 for name in result.tears},
        "water_added_tph": result.water_added_tph, "power_kw": total_power,
        "specific_energy_kwh_t": total_power / fresh if power and fresh > 0 else math.nan,
        "balance_error": result.balance_error}
    if assay and product:
        stream = result.streams[product]
        feed = sum(component_tph(result.streams[n], assay) for n in result.feeds)
        kpis["grade_pct"] = stream.assay(assay) if stream.solids_tph > 0 else math.nan
        kpis["recovery_pct"] = 100.0 * component_tph(stream, assay) / feed if feed > 0 else math.nan
    return kpis


def convergence_frames(result: FlowsheetResult, max_frames: int = 40) -> list[dict[str, Any]]:
    """The passes of a solved plant for the convergence replay: up to `max_frames` evenly spaced
    passes (the first and the last always). Each frame holds "pass" (1-based), "flows" {stream:
    (solids t/h, water t/h, solids by mass %)} and "circulating_load_pct" {tear stream: its solids
    / fresh feed solids x 100, as in plant_kpis}. Empty when the result holds no passes."""
    if max_frames < 2:
        raise ValueError(f"The replay needs at least 2 frames; got {max_frames}.")
    total = len(result.pass_flows)
    picks = sorted({round(k * (total - 1) / (max_frames - 1)) for k in range(max_frames)}) if total else []
    fresh = _solids(result, result.feeds)
    frames = []
    for index in picks:
        flows = result.pass_flows[index]
        frames.append({
            "pass": index + 1,
            "flows": {name: (s, w, 100.0 * s / (s + w) if s + w > 0 else math.nan) for name, (s, w) in flows.items()},
            "circulating_load_pct": {name: 100.0 * flows[name][0] / fresh if fresh > 0 else math.nan
                                     for name in result.tears if name in flows}})
    return frames


def water_balance(result: FlowsheetResult) -> pd.DataFrame:
    """The water balance (t/h): one row per water in (each feed, each sump addition) and water
    out (each product), then the totals and the difference (in - out). Columns "Side" (In,
    Out, Total), "Item" and "Water (t/h)"."""
    rows = [("In", f"Feed: {n}", result.streams[n].water_tph) for n in result.feeds]
    rows += [("In", f"Water added: {unit}", tph) for unit, tph in water_added(result).items()]
    rows += [("Out", f"Product: {n}", result.streams[n].water_tph) for n in result.products]
    water_in = sum(r[2] for r in rows if r[0] == "In")
    water_out = sum(r[2] for r in rows if r[0] == "Out")
    rows += [("Total", "Water in", water_in), ("Total", "Water out", water_out),
             ("Total", "Difference (in - out)", water_in - water_out)]
    return pd.DataFrame(rows, columns=["Side", "Item", WATER_COLUMN])


def basis_value(stream: Stream, basis: str) -> float:
    """The flow of `stream` in t/h on a Sankey basis: "solids", "water" or "assay:<prop>"
    (solids x assay / 100 = t/h of that component)."""
    if basis == "solids":
        return stream.solids_tph
    if basis == "water":
        return stream.water_tph
    if basis.startswith(ASSAY_BASIS) and basis[len(ASSAY_BASIS):]:
        return component_tph(stream, basis[len(ASSAY_BASIS):])
    raise ValueError(f"The Sankey basis must be 'solids', 'water' or 'assay:<property>'; got '{basis}'.")


def _link_kind(flowsheet: Flowsheet, result: FlowsheetResult, name: str, to_unit: str | None) -> str:
    """feed, product, recycle (a tear stream, or a unit's stream into a torn mixed feed) or internal."""
    if name in flowsheet.feeds:
        return "feed"
    if to_unit is None:
        return "product"
    torn_mix = len(flowsheet.inlets(to_unit)) > 1 and flowsheet.feed_name(to_unit) in result.tears
    return "recycle" if name in result.tears or torn_mix else "internal"


def sankey_data(flowsheet: Flowsheet, result: FlowsheetResult, basis: str = "solids") -> dict[str, Any]:
    """The flows of a Sankey diagram on `basis` ("solids", "water" or "assay:<prop>").

    nodes: [{"name", "kind"}] for the feeds (kind "feed"), units ("unit"), products ("product")
    and, for the water basis, one node "Water added" ("water"); links: [{"source", "target"
    (node indices), "value" (t/h), "kind" (feed, internal, recycle = tear stream, product, or
    water for water added), "stream" (its name)}].
    """
    basis_value(result.streams[result.feeds[0]], basis)  # ValueError for a bad basis
    nodes = [{"name": n, "kind": "feed"} for n in flowsheet.feeds]
    nodes += [{"name": u, "kind": "unit"} for u in flowsheet.units]
    nodes += [{"name": n, "kind": "product"} for n in flowsheet.products]
    feed_index = {n: i for i, n in enumerate(flowsheet.feeds)}
    unit_index = {u: len(feed_index) + i for i, u in enumerate(flowsheet.units)}
    product_index = {n: len(feed_index) + len(unit_index) + i for i, n in enumerate(flowsheet.products)}
    links = [{"source": feed_index[n], "target": unit_index[to], "stream": n,
              "value": basis_value(result.streams[n], basis), "kind": "feed"}
             for n, (_, to) in flowsheet.feeds.items()]
    for link in flowsheet.links:
        target = product_index[link.name] if link.to_unit is None else unit_index[link.to_unit]
        links.append({"source": unit_index[link.from_unit], "target": target, "stream": link.name,
                      "value": basis_value(result.streams[link.name], basis),
                      "kind": _link_kind(flowsheet, result, link.name, link.to_unit)})
    if basis == "water":
        added = {u: v for u, v in water_added(result).items() if v > 0}
        if added:
            nodes.append({"name": WATER_NODE, "kind": "water"})
            links += [{"source": len(nodes) - 1, "target": unit_index[u], "stream": f"Water added: {u}",
                       "value": v, "kind": "water"} for u, v in added.items()]
    return {"basis": basis, "nodes": nodes, "links": links}


def sankey_bases(result: FlowsheetResult) -> list[str]:
    """The Sankey bases of a solved plant: "solids", "water" and "assay:<prop>" for each assay."""
    return [*BASES, *(ASSAY_BASIS + p for p in assay_names(result.streams[result.feeds[0]]))]
