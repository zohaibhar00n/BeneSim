"""Mineral tracking through a solved plant (King (2012) Sec. 10.3): for chosen particle types
(liberated minerals), their flow (t/h), grade and recovery in every stream, the mass pull of
every stream, and the balance of each mineral around every unit.

Grade is the mineral's share of the stream's solids, in % or in g/t (1 t of mineral per t
of solids is 1e6 g/t). Recovery is the mineral's flow over its flow in the fresh feeds, in %.
Mass pull is the stream's solids over the fresh feed solids, in %. Flows in t/h.
"""

import math
from collections.abc import Sequence

import numpy as np
import pandas as pd

from models.flowsheet import Flowsheet, FlowsheetResult
from models.stream import Stream

GPT_PER_FRACTION = 1e6  # g/t in a mass fraction of 1
KINDS = ("Feed", "Product", "Recycle", "Mixed feed", "Internal")


def _type_index(stream: Stream, names: Sequence[str]) -> list[int]:
    """Column of each particle type in `names`; ValueError naming the types the plant carries."""
    unknown = [n for n in names if n not in stream.type_names]
    if unknown:
        raise ValueError(f"The plant carries no particle type {', '.join(unknown)}; its types are "
                         f"{', '.join(stream.type_names)}.")
    return [stream.type_names.index(n) for n in names]


def stream_kind(plant: Flowsheet, result: FlowsheetResult, name: str) -> str:
    """"Feed", "Product", "Recycle" (on a loop), "Mixed feed" (the mix in front of a unit with
    several inlets) or "Internal"."""
    if name in result.feeds:
        return "Feed"
    if name in result.products:
        return "Product"
    if name in result.recycles:
        return "Recycle"
    if all(link.name != name for link in plant.links):
        return "Mixed feed"
    return "Internal"


def fresh_feed_tph(result: FlowsheetResult) -> np.ndarray:
    """t/h of each particle type in all the fresh feeds together."""
    return np.sum([result.streams[n].type_tph for n in result.feeds], axis=0)


def mineral_table(plant: Flowsheet, result: FlowsheetResult, minerals: Sequence[str],
                  gpt: Sequence[str] = ()) -> pd.DataFrame:
    """One row per stream: Stream, Kind (stream_kind), Solids (t/h), Water (t/h), Solids (%) by
    mass, Mass pull (%) = solids / fresh feed solids x 100, and for each mineral (a particle type
    name) "<mineral> (t/h)", "<mineral> grade (%)" (or "(g/t)" for the minerals in `gpt`) and
    "<mineral> recovery (%)" = its t/h / its t/h in the fresh feeds x 100. Values that cannot be
    found (no solids, none of the mineral in the feed) are NaN."""
    first = result.streams[result.feeds[0]]
    columns = _type_index(first, minerals)
    _type_index(first, gpt)
    feed_by_type = fresh_feed_tph(result)
    fresh = float(feed_by_type.sum())
    rows = []
    for name, stream in result.streams.items():
        solids, water = stream.solids_tph, stream.water_tph
        row = {"Stream": name, "Kind": stream_kind(plant, result, name), "Solids (t/h)": solids,
               "Water (t/h)": water,
               "Solids (%)": 100.0 * solids / (solids + water) if solids + water > 0 else math.nan,
               "Mass pull (%)": 100.0 * solids / fresh if fresh > 0 else math.nan}
        for mineral, j in zip(minerals, columns):
            tph = float(stream.type_tph[j])
            share = tph / solids if solids > 0 else math.nan
            row[f"{mineral} (t/h)"] = tph
            if mineral in gpt:
                row[f"{mineral} grade (g/t)"] = GPT_PER_FRACTION * share
            else:
                row[f"{mineral} grade (%)"] = 100.0 * share
            row[f"{mineral} recovery (%)"] = 100.0 * tph / feed_by_type[j] if feed_by_type[j] > 0 else math.nan
        rows.append(row)
    return pd.DataFrame(rows)


def mineral_balance(plant: Flowsheet, result: FlowsheetResult, minerals: Sequence[str]) -> pd.DataFrame:
    """The balance of each mineral around each unit: one row per unit and mineral with In (t/h) =
    the unit's (mixed) feed, Out (t/h) = the sum of its product streams, Difference (t/h) = In -
    Out and Error (%) = |Difference| / In x 100 (0 when nothing comes in)."""
    columns = _type_index(result.streams[result.feeds[0]], minerals)
    rows = []
    for unit in result.order:
        fed = result.unit_feeds[unit].type_tph
        out = np.sum([result.streams[link.name].type_tph for link in plant.links if link.from_unit == unit], axis=0)
        for mineral, j in zip(minerals, columns):
            diff = float(fed[j] - out[j])
            rows.append({"Unit": unit, "Mineral": mineral, "In (t/h)": float(fed[j]), "Out (t/h)": float(out[j]),
                         "Difference (t/h)": diff, "Error (%)": 100.0 * abs(diff) / fed[j] if fed[j] > 0 else 0.0})
    return pd.DataFrame(rows)


def product_table(plant: Flowsheet, result: FlowsheetResult, minerals: Sequence[str],
                  gpt: Sequence[str] = ()) -> pd.DataFrame:
    """The rows of mineral_table for the plant products only (mass pull, grade and recovery of
    each mineral in each product)."""
    table = mineral_table(plant, result, minerals, gpt)
    return table[table["Kind"] == "Product"].drop(columns="Kind").reset_index(drop=True)
