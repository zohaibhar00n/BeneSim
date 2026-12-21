"""Feeds of several minerals (Prompt 29).

A mineral feed is a list of minerals, each with its density, assays and share of the solids. The share is the same
in every size class, or is given class by class (for example from the Task 6 sink-float test). The first mineral is
the gangue and takes the rest of the solids. Shares marked "xrf" are worked out from an XRF analysis with the ideal
formulas: a mineral holding TiO2, ZrO2 or P2O5 takes all of that oxide, and a mineral holding only Fe takes the Fe
left after the other minerals. The Attock placer sand data of the CEP are in data/attock.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd

from models.sizes import SizeGrid, add_top_mesh
from models.stream import ParticleType, Stream

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "attock"
SIEVE_FILE = DATA_DIR / "sieve.csv"
XRF_FILE = DATA_DIR / "xrf.csv"
MINERALS_FILE = DATA_DIR / "minerals.csv"
TASK6_FILE = DATA_DIR / "task6_sinkfloat_template.csv"

UNITS = ("%", "g/t", "xrf")
PCT_PER_GPT = 1e-4  # 1 g/t = 10^-6 of the mass = 10^-4 %
ASSAYS = ("Fe_pct", "TiO2_pct", "ZrO2_pct", "P2O5_pct", "REO_pct", "Au_pct")
OXIDE_OF = {"TiO2_pct": "TiO2", "ZrO2_pct": "ZrO2", "P2O5_pct": "P2O5"}  # minerals that take a whole oxide
# Fe in Fe2O3 from standard atomic weights (Fe 55.845, O 15.999): 111.690 / 159.687.
FE_IN_FE2O3 = 2 * 55.845 / (2 * 55.845 + 3 * 15.999)
DESIGN_SOLIDS_TPH = 1000.0 / 24.0  # CEP brief: 1000 t/d of dry solids
DESIGN_PERCENT_SOLIDS = 20.0  # CEP brief: 80 % water
HEAVY_REST = "other heavies"  # the sinks not given by name take this mineral
MAGNETIC = "magnetite"  # the sinks a hand magnet picks up


@dataclass(frozen=True)
class Mineral:
    """One mineral of a feed: density in t/m3, its share (feed_value in % or g/t of the solids, or "xrf"),
    its properties (assays in %, chi in m3/kg, conductor yes/no), status (data, upper bound or placeholder)
    and the basis of its values."""

    name: str
    density_t_m3: float
    feed_value: float
    feed_unit: str
    props: Mapping[str, Any] = field(default_factory=dict)
    status: str = "data"
    basis: str = ""


def _number(value: Any) -> float | None:
    """A cell as a float, or None when it is empty."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    number = float(value)
    return None if np.isnan(number) else number


def read_minerals(path: str | Path = MINERALS_FILE) -> list[Mineral]:
    """The minerals of a CSV file in the format of data/attock/minerals.csv (the first row is the gangue)."""
    table = pd.read_csv(path, comment="#", dtype=str, keep_default_na=False)
    minerals = []
    for row in table.to_dict("records"):
        props: dict[str, Any] = {a: _number(row.get(a)) for a in ASSAYS if _number(row.get(a)) is not None}
        if _number(row.get("chi_m3_kg")) is not None:
            props["chi"] = _number(row["chi_m3_kg"])
        props["conductor"] = str(row.get("conductor", "")).strip().lower() == "yes"
        minerals.append(Mineral(row["name"].strip(), float(row["density_t_m3"]), _number(row["feed_value"]) or 0.0,
                                row["feed_unit"].strip(), props, row.get("status", "data").strip(),
                                row.get("basis", "").strip()))
    return minerals


def read_xrf(path: str | Path = XRF_FILE) -> dict[str, float]:
    """An XRF analysis as {oxide: wt %}."""
    table = pd.read_csv(path, comment="#")
    return dict(zip(table["oxide"].astype(str), table["wt_pct"].astype(float)))


def read_sieve(path: str | Path = SIEVE_FILE) -> tuple[SizeGrid, np.ndarray]:
    """The size grid (um, with a top mesh one root-2 step above the coarsest sieve) and the mass fraction in each
    class of a sieve analysis with columns mesh_mm and retained_pct (last row: the pan, mesh 0)."""
    table = pd.read_csv(path, comment="#")
    meshes_um = table["mesh_mm"].to_numpy(float)[:-1] * 1000.0
    retained = table["retained_pct"].to_numpy(float)
    if np.any(retained < 0) or retained.sum() <= 0:
        raise ValueError("Weight % retained must be 0 or more and add up to more than 0.")
    fractions = retained / retained.sum()
    passing = 100.0 * (1.0 - np.cumsum(fractions)[:-1])
    meshes, _ = add_top_mesh(meshes_um, np.clip(passing, 0.0, 100.0))
    return SizeGrid(tuple(meshes)), fractions


def _check(minerals: Sequence[Mineral]) -> None:
    """ValueError for a feed without a gangue and a second mineral, a repeated name or an unknown unit."""
    if len(minerals) < 2:
        raise ValueError("A mineral feed needs the gangue (first row) and at least one more mineral.")
    names = [m.name for m in minerals]
    if len(set(names)) != len(names):
        raise ValueError("Each mineral needs its own name; a name appears twice.")
    for m in minerals[1:]:
        if m.feed_unit not in UNITS:
            raise ValueError(f"Share unit of {m.name} must be one of {', '.join(UNITS)}; got '{m.feed_unit}'.")
        if m.feed_unit != "xrf" and not (np.isfinite(m.feed_value) and m.feed_value >= 0):
            raise ValueError(f"Share of {m.name} must be 0 or more; got {m.feed_value}.")


def _oxide_key(m: Mineral) -> str | None:
    """The oxide a mineral takes from the XRF (TiO2, ZrO2 or P2O5), or None for Fe only."""
    keys = [k for k in OXIDE_OF if m.props.get(k)]
    if not keys and not m.props.get("Fe_pct"):
        raise ValueError(f"{m.name} has no TiO2, ZrO2, P2O5 or Fe assay, so its share cannot come from the XRF.")
    return keys[0] if keys else None


def shares_pct(minerals: Sequence[Mineral], xrf: Mapping[str, float] | None = None) -> dict[str, float]:
    """The share of each mineral in % of the solids (the gangue takes the rest). ValueError when the shares add
    up to more than 100 %, when an "xrf" share has no XRF analysis or when the other minerals hold more Fe than
    the XRF gives."""
    _check(minerals)
    shares: dict[str, float] = {}
    fe_minerals = []
    for m in minerals[1:]:
        if m.feed_unit == "%":
            shares[m.name] = m.feed_value
        elif m.feed_unit == "g/t":
            shares[m.name] = m.feed_value * PCT_PER_GPT
        else:
            if xrf is None:
                raise ValueError(f"The share of {m.name} comes from the XRF, but no XRF analysis was given.")
            oxide = _oxide_key(m)
            if oxide is None:
                fe_minerals.append(m)
            else:
                shares[m.name] = 100.0 * xrf.get(OXIDE_OF[oxide], 0.0) / m.props[oxide]
    if len(fe_minerals) > 1:
        raise ValueError("Only one mineral can take the Fe left over from the XRF.")
    for m in fe_minerals:
        fe_total = xrf.get("Fe2O3", 0.0) * FE_IN_FE2O3
        fe_others = sum(shares[o.name] * o.props.get("Fe_pct", 0.0) / 100.0 for o in minerals[1:] if o.name in shares)
        if fe_others > fe_total:
            raise ValueError(f"The other minerals hold {fe_others:.4g} % Fe, more than the {fe_total:.4g} % of the "
                             f"XRF, so nothing is left for {m.name}.")
        shares[m.name] = 100.0 * (fe_total - fe_others) / m.props["Fe_pct"]
    total = sum(shares.values())
    if total > 100.0:
        raise ValueError(f"The minerals other than {minerals[0].name} add up to {total:.4g} %, above 100 %.")
    return {minerals[0].name: 100.0 - total, **{m.name: shares[m.name] for m in minerals[1:]}}


def particle_types(minerals: Sequence[Mineral]) -> list[ParticleType]:
    """The minerals as particle types (density in t/m3, their assays and properties)."""
    return [ParticleType(m.name, m.density_t_m3, dict(m.props)) for m in minerals]


def class_shares(minerals: Sequence[Mineral], n_classes: int, xrf: Mapping[str, float] | None = None,
                 by_size: pd.DataFrame | None = None) -> np.ndarray:
    """The fraction of each mineral in each size class [n_classes, n_minerals], rows adding up to 1. by_size has
    one row per class and a column (in % of the class) for each mineral given class by class; the others keep
    their share of shares_pct in every class, and the gangue takes the rest."""
    overall = shares_pct(minerals, xrf)
    table = np.tile([overall[m.name] for m in minerals], (n_classes, 1))
    if by_size is not None:
        if len(by_size) != n_classes:
            raise ValueError(f"The table by size needs one row for each of the {n_classes} size classes; "
                             f"got {len(by_size)}.")
        names = [m.name for m in minerals]
        for column in by_size.columns:
            if column not in names[1:]:
                raise ValueError(f"The table by size has a column '{column}', which is not one of the minerals "
                                 f"{', '.join(names[1:])}.")
            values = by_size[column].to_numpy(float)
            if np.any(~np.isfinite(values)) or np.any(values < 0):
                raise ValueError(f"Shares of {column} by size must be numbers of 0 or more.")
            table[:, names.index(column)] = values
    rest = 100.0 - table[:, 1:].sum(axis=1)
    if np.any(rest < -1e-9):
        worst = int(np.argmin(rest))
        raise ValueError(f"In size class {worst + 1} the minerals other than {minerals[0].name} add up to "
                         f"{100.0 - rest[worst]:.4g} %, above 100 %.")
    table[:, 0] = np.clip(rest, 0.0, None)
    return table / 100.0


def mineral_feed(grid: SizeGrid, size_fractions: Sequence[float] | np.ndarray, minerals: Sequence[Mineral],
                 solids_tph: float, percent_solids: float, xrf: Mapping[str, float] | None = None,
                 by_size: pd.DataFrame | None = None) -> Stream:
    """A feed of several minerals: solids_tph in t/h at percent_solids (% by mass), the size fractions of the
    solids (adding up to 1) and the minerals' shares (class_shares)."""
    shares = class_shares(minerals, grid.n, xrf, by_size)
    return Stream.from_types(grid, particle_types(minerals), size_fractions, shares, solids_tph, percent_solids)


def read_sinkfloat(path: str | Path = TASK6_FILE) -> pd.DataFrame:
    """A sink-float table in the format of data/attock/task6_sinkfloat_template.csv."""
    return pd.read_csv(path, comment="#")


def sinkfloat_shares(table: pd.DataFrame, minerals: Sequence[Mineral], xrf: Mapping[str, float] | None = None,
                     heavy_rest: str = HEAVY_REST, magnetic: str = MAGNETIC) -> pd.DataFrame:
    """The shares by size class (in % of each class, for class_shares) from a sink-float test: the sinks a hand
    magnet picks up are `magnetic` (when measured), and `heavy_rest` takes the sinks left after every other mineral
    but the gangue at its overall share. All minerals but the gangue are taken as sinks (denser than the liquid).
    ValueError for missing masses, floats plus sinks not equal to the class mass, or too little sinks."""
    for column in ("mass_g", "floats_g", "sinks_g"):
        values = pd.to_numeric(table.get(column), errors="coerce")
        if values is None or values.isna().any() or (values < 0).any():
            raise ValueError(f"Fill the column {column} of the sink-float table with masses of 0 g or more.")
    mass = table["mass_g"].to_numpy(float)
    floats, sinks = table["floats_g"].to_numpy(float), table["sinks_g"].to_numpy(float)
    if np.any(mass <= 0):
        raise ValueError("Every size class of the sink-float table needs a mass above 0 g.")
    if np.any(np.abs(floats + sinks - mass) > 0.01 * mass):
        raise ValueError("In each size class floats plus sinks must equal the class mass (within 1 %).")
    names = [m.name for m in minerals]
    if heavy_rest not in names:
        raise ValueError(f"The sinks need a mineral called '{heavy_rest}' to take the heavies not given by name.")
    sinks_pct = 100.0 * sinks / mass
    overall = shares_pct(minerals, xrf)
    result = pd.DataFrame(index=range(len(table)))
    known = np.zeros(len(table))
    magnets = pd.to_numeric(table.get("magnetic_sinks_g"), errors="coerce") if "magnetic_sinks_g" in table else None
    if magnetic in names and magnets is not None and magnets.notna().all():
        result[magnetic] = 100.0 * magnets.to_numpy(float) / mass
        known += result[magnetic].to_numpy()
    for name in names[1:]:
        if name not in (heavy_rest, *result.columns):
            known += overall[name]
    rest = sinks_pct - known
    if np.any(rest < -1e-9):
        worst = int(np.argmin(rest))
        raise ValueError(f"In size class {worst + 1} the sinks ({sinks_pct[worst]:.4g} %) are fewer than the "
                         f"minerals already given ({known[worst]:.4g} %).")
    result[heavy_rest] = np.clip(rest, 0.0, None)
    return result


def attock_feed(solids_tph: float = DESIGN_SOLIDS_TPH, percent_solids: float = DESIGN_PERCENT_SOLIDS,
                by_size: pd.DataFrame | None = None) -> Stream:
    """The Attock placer sand of the CEP: the instructor's sieve analysis, the minerals of data/attock/minerals.csv
    with their XRF shares, 1000 t/d (41.67 t/h) of solids at 20 % solids by default."""
    grid, fractions = read_sieve()
    return mineral_feed(grid, fractions, read_minerals(), solids_tph, percent_solids, read_xrf(), by_size)


def shares_table(minerals: Sequence[Mineral], xrf: Mapping[str, float] | None = None) -> pd.DataFrame:
    """The minerals with their density (t/m3), share of the solids (%), status and basis."""
    shares = shares_pct(minerals, xrf)
    return pd.DataFrame([{"Mineral": m.name, "Density (t/m3)": m.density_t_m3, "Share (%)": shares[m.name],
                          "Share (g/t)": shares[m.name] / PCT_PER_GPT, "Status": m.status if i else "rest",
                          "Basis": m.basis} for i, m in enumerate(minerals)])
