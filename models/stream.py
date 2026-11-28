"""Process streams: solids in t/h by size class and particle type, plus water in t/h.

A unit that acts on size only applies the same split to every particle type
(CLAUDE.md, MODEL RULES 6). Water has a density of 1.0 t/m3 in every formula here.
"""

import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from numbers import Real
from typing import Any

import numpy as np
import pandas as pd

from models.sizes import ArrayLike, SizeGrid, fractions_from_passing, passing_from_fractions, size_at

WATER_DENSITY_T_M3 = 1.0


@dataclass(frozen=True)
class ParticleType:
    """One kind of particle: a name, its density in t/m3 and its properties.

    props holds assays and properties, for example {"Cu_pct": 34.63}, {"ash_pct": 12.1},
    {"grade": 0.45}, {"chi": 1e-6} or {"rate_classes": [(0.7, 1.5), (0.3, 0.0)]}.
    """

    name: str
    density_t_m3: float
    props: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not str(self.name).strip():
            raise ValueError("Each particle type needs a name.")
        if not (math.isfinite(self.density_t_m3) and self.density_t_m3 > 0):
            raise ValueError(f"Density of particle type '{self.name}' must be above 0 t/m3; "
                             f"got {self.density_t_m3}.")


def _water_for(solids_tph: float, percent_solids: float) -> float:
    """Water in t/h that gives `percent_solids` (% by mass, above 0 up to 100) with `solids_tph`."""
    if not (math.isfinite(solids_tph) and solids_tph >= 0):
        raise ValueError(f"Solids flow must be 0 t/h or more; got {solids_tph}.")
    if not 0 < percent_solids <= 100:
        raise ValueError(f"Solids by mass must lie above 0 and up to 100 %; got {percent_solids}.")
    return solids_tph * (100.0 - percent_solids) / percent_solids


def _check_fractions(values: np.ndarray, name: str) -> None:
    """ValueError unless `values` are numbers of 0 or more that add up to 1."""
    if not np.all(np.isfinite(values)) or np.any(values < 0):
        raise ValueError(f"{name} must all be numbers of 0 or more.")
    if abs(values.sum() - 1.0) > 1e-6:
        raise ValueError(f"{name} must add up to 1; they add up to {values.sum():.6g}.")


class Stream:
    """A process stream on a SizeGrid.

    solids: array [n_size, n_type] in t/h (rows = size classes coarse to fine, columns
    = particle types); water_tph: water in t/h. Streams do not change once made.
    """

    def __init__(self, grid: SizeGrid, types: Sequence[ParticleType],
                 solids: ArrayLike | Sequence[Sequence[float]], water_tph: float) -> None:
        self.grid = grid
        self.types = tuple(types)
        if not self.types:
            raise ValueError("A stream needs at least one particle type.")
        if len(set(self.type_names)) != len(self.types):
            raise ValueError("Particle type names in a stream must all be different.")
        table = np.array(solids, dtype=float)
        if table.shape != (grid.n, len(self.types)):
            raise ValueError(f"Solids must be a table of {grid.n} size classes x {len(self.types)} "
                             f"particle types (t/h); got shape {table.shape}.")
        if not np.all(np.isfinite(table)) or np.any(table < 0):
            raise ValueError("Solids flows must all be numbers of 0 t/h or more.")
        if not (math.isfinite(water_tph) and water_tph >= 0):
            raise ValueError(f"Water flow must be 0 t/h or more; got {water_tph}.")
        table.flags.writeable = False
        self.solids = table
        self.water_tph = float(water_tph)

    def __repr__(self) -> str:
        return (f"Stream({self.grid.n} classes, types {list(self.type_names)}, "
                f"{self.solids_tph:.4g} t/h solids, {self.water_tph:.4g} t/h water)")

    @classmethod
    def from_passing(cls, grid: SizeGrid, passing_pct: ArrayLike, solids_tph: float,
                     percent_solids: float, density_t_m3: float, name: str = "ore") -> "Stream":
        """One particle type with its size distribution as % passing at each mesh of `grid`.

        solids_tph in t/h; percent_solids: solids % by mass; density_t_m3: solid density.
        """
        passing = np.asarray(passing_pct, dtype=float)
        if passing.shape != (grid.n,):
            raise ValueError(f"Give one % passing value for each of the {grid.n} meshes; "
                             f"got {passing.size}.")
        return cls.from_types(grid, [ParticleType(name, density_t_m3)],
                              fractions_from_passing(passing), [1.0], solids_tph, percent_solids)

    @classmethod
    def from_types(cls, grid: SizeGrid, types: Sequence[ParticleType], size_fractions: ArrayLike,
                   type_fractions: ArrayLike | Sequence[Sequence[float]], solids_tph: float,
                   percent_solids: float) -> "Stream":
        """Several particle types: solids[i, j] = solids_tph x size_fractions[i] x type_fractions[i, j].

        size_fractions: mass fraction of the solids in each size class (sum 1);
        type_fractions: the fraction of each type, the same in every class (vector, sum
        1), or a matrix [n_size, n_type] whose rows each sum to 1. solids_tph in t/h;
        percent_solids: solids % by mass.
        """
        sizes = np.asarray(size_fractions, dtype=float)
        if sizes.shape != (grid.n,):
            raise ValueError(f"Give one size fraction for each of the {grid.n} size classes.")
        _check_fractions(sizes, "Size fractions")
        mix_table = np.asarray(type_fractions, dtype=float)
        if mix_table.ndim == 1:
            mix_table = np.tile(mix_table, (grid.n, 1))
        if mix_table.shape != (grid.n, len(types)):
            raise ValueError(f"Type fractions must be {len(types)} values or a table of "
                             f"{grid.n} size classes x {len(types)} types.")
        for row in mix_table:
            _check_fractions(row, "Particle type fractions in each size class")
        water = _water_for(solids_tph, percent_solids)
        return cls(grid, types, solids_tph * sizes[:, None] * mix_table, water)

    @property
    def type_names(self) -> tuple[str, ...]:
        """Names of the particle types, in column order."""
        return tuple(t.name for t in self.types)

    @property
    def solids_tph(self) -> float:
        """Total solids in t/h."""
        return float(self.solids.sum())

    @property
    def class_tph(self) -> np.ndarray:
        """Solids in each size class in t/h (summed over particle types)."""
        return self.solids.sum(axis=1)

    @property
    def type_tph(self) -> np.ndarray:
        """Solids of each particle type in t/h (summed over size classes)."""
        return self.solids.sum(axis=0)

    def _require_solids(self) -> float:
        """Total solids in t/h; ValueError if the stream carries none."""
        total = self.solids_tph
        if not total > 0:
            raise ValueError("This stream carries no solids, so it has no size distribution, "
                             "density or assay.")
        return total

    @property
    def fractions(self) -> np.ndarray:
        """Mass fraction of all solids in each size class (sums to 1)."""
        return self.class_tph / self._require_solids()

    @property
    def passing(self) -> np.ndarray:
        """Cumulative % passing at each mesh."""
        return passing_from_fractions(self.fractions)

    @property
    def d50(self) -> float:
        """Size in um at which 50 % of the solids pass (size_at)."""
        return size_at(self.grid.meshes, self.passing, 0.5)

    @property
    def d80(self) -> float:
        """Size in um at which 80 % of the solids pass (size_at)."""
        return size_at(self.grid.meshes, self.passing, 0.8)

    @property
    def percent_solids(self) -> float:
        """Solids in % by mass of the pulp."""
        pulp = self.solids_tph + self.water_tph
        if not pulp > 0:
            raise ValueError("This stream carries neither solids nor water.")
        return 100.0 * self.solids_tph / pulp

    @property
    def solids_volume_m3_h(self) -> float:
        """Volume flow of the solids in m3/h (each type's t/h over its density)."""
        densities = np.array([t.density_t_m3 for t in self.types])
        return float(np.sum(self.type_tph / densities))

    @property
    def mean_density_t_m3(self) -> float:
        """Mean solid density in t/m3: total solids mass / total solids volume."""
        return self._require_solids() / self.solids_volume_m3_h

    @property
    def pulp_density_t_m3(self) -> float:
        """Pulp density in t/m3: 1 / (x/rho_s + (1 - x)/1.0), x = mass fraction of solids."""
        x = self.percent_solids / 100.0
        return 1.0 / (x / self.mean_density_t_m3 + (1.0 - x) / WATER_DENSITY_T_M3)

    @property
    def volume_flow_m3_h(self) -> float:
        """Pulp volume flow in m3/h: solids volume + water / 1.0."""
        return self.solids_volume_m3_h + self.water_tph / WATER_DENSITY_T_M3

    def assay(self, prop: str) -> float:
        """Mass-weighted mean of a property over the solids; types without it count as 0."""
        values = []
        for t in self.types:
            value = t.props.get(prop, 0.0)
            if not isinstance(value, Real):
                raise ValueError(f"Property '{prop}' of type '{t.name}' is not a number.")
            values.append(float(value))
        return float(np.dot(self.type_tph, values)) / self._require_solids()

    def split(self, c: float | ArrayLike | Sequence[Sequence[float]],
              water_to_first: float) -> tuple["Stream", "Stream"]:
        """Split into (first, second) product.

        c: fraction of the solids going to the first product - one number, a vector over
        size classes (the same for every type) or a matrix [n_size, n_type]; each 0 to 1.
        water_to_first: fraction of the water going to the first product (0 to 1).
        """
        split = np.asarray(c, dtype=float)
        if split.ndim == 1:
            split = split[:, None]
        if split.shape not in ((), (self.grid.n, 1), self.solids.shape):
            raise ValueError(f"The split must be one number, {self.grid.n} values (one per size "
                             f"class) or a table of {self.grid.n} x {len(self.types)}.")
        if not np.all(np.isfinite(split)) or np.any((split < 0) | (split > 1)):
            raise ValueError("Split fractions must all lie between 0 and 1.")
        if not 0 <= water_to_first <= 1:
            raise ValueError(f"Water to the first product must lie between 0 and 1; got {water_to_first}.")
        first = self.solids * split
        water = self.water_tph * water_to_first
        return (Stream(self.grid, self.types, first, water),
                Stream(self.grid, self.types, self.solids - first, self.water_tph - water))

    def scaled(self, factor: float) -> "Stream":
        """The same stream with solids and water multiplied by `factor` (0 or more)."""
        if not (math.isfinite(factor) and factor >= 0):
            raise ValueError(f"Scale factor must be 0 or more; got {factor}.")
        return Stream(self.grid, self.types, self.solids * factor, self.water_tph * factor)

    def with_percent_solids(self, target: float) -> "Stream":
        """The same solids with water added to reach `target` % solids by mass.

        Only water is added, so the target lies above 0 and up to the present % solids.
        """
        present = self.percent_solids
        if not 0 < target <= present + 1e-9:
            raise ValueError(f"Water can only be added, so the target must lie above 0 and up to "
                             f"the present {present:.4g} % solids; got {target}.")
        water = max(self.water_tph, _water_for(self.solids_tph, min(target, present)))
        return Stream(self.grid, self.types, self.solids, water)

    def to_table(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Return (by size, by type) tables with plain unit names.

        By size, one row per class: "Mesh (um)" = upper size of the class, "Solids (t/h)",
        "Retained (%)" = share of the solids in the class (retained on the next finer
        mesh, or in the pan for the last class) and "Passing (%)" at the mesh. By type:
        "Type", "Density (t/m3)", "Solids (t/h)", "Share (%)" and one column per number
        property (empty where a type has none).
        """
        total = self.solids_tph
        retained = 100.0 * self.fractions if total > 0 else np.full(self.grid.n, np.nan)
        passing = self.passing if total > 0 else np.full(self.grid.n, np.nan)
        by_size = pd.DataFrame({"Mesh (um)": self.grid.meshes, "Solids (t/h)": self.class_tph,
                                "Retained (%)": retained, "Passing (%)": passing})
        share = 100.0 * self.type_tph / total if total > 0 else np.full(len(self.types), np.nan)
        by_type = pd.DataFrame({"Type": self.type_names,
                                "Density (t/m3)": [t.density_t_m3 for t in self.types],
                                "Solids (t/h)": self.type_tph, "Share (%)": share})
        names = dict.fromkeys(k for t in self.types for k, v in t.props.items()
                              if isinstance(v, Real) and not isinstance(v, bool))
        for prop in names:
            by_type[prop] = [float(t.props[prop]) if prop in t.props else np.nan for t in self.types]
        return by_size, by_type

    def to_dict(self) -> dict[str, Any]:
        """The stream as plain JSON values: "meshes_um" (the grid's meshes in um), "types"
        (name, density_t_m3 in t/m3 and props of each particle type), "solids_tph" [size][type]
        and "water_tph", in t/h. Stream.from_dict reads it back."""
        return json.loads(json.dumps({
            "meshes_um": [float(m) for m in self.grid.meshes],
            "types": [{"name": t.name, "density_t_m3": t.density_t_m3, "props": dict(t.props)} for t in self.types],
            "solids_tph": self.solids.tolist(), "water_tph": self.water_tph}))

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Stream":
        """The Stream of to_dict; ValueError when an entry is missing or wrong."""
        try:
            types = [ParticleType(str(t["name"]), float(t["density_t_m3"]), dict(t.get("props", {})))
                     for t in data["types"]]
            return cls(SizeGrid(tuple(data["meshes_um"])), types, data["solids_tph"], float(data["water_tph"]))
        except (KeyError, TypeError) as exc:
            raise ValueError(f"The stream data are incomplete (missing or wrong entry {exc}).") from None


def mix(streams: Sequence[Stream]) -> Stream:
    """Combine streams: solids add class by class and type by type, and water adds.

    Every stream needs the same size grid and the same particle type names.
    """
    if not streams:
        raise ValueError("Mixing needs at least one stream.")
    first = streams[0]
    for other in streams[1:]:
        if other.grid != first.grid:
            raise ValueError("Streams can only be mixed when they use the same size classes (meshes).")
        if other.type_names != first.type_names:
            raise ValueError(f"Streams can only be mixed when they carry the same particle types; "
                             f"got {list(first.type_names)} and {list(other.type_names)}.")
    solids = np.sum([s.solids for s in streams], axis=0)
    return Stream(first.grid, first.types, solids, sum(s.water_tph for s in streams))
