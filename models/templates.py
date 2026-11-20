"""Ready-made plants for the Flowsheet studio, solved by the engine of models/flowsheet.py
(King (2012) Sec. 10.3). Each template is a function of its settings that returns a
Flowsheet plus drawing positions for its units, feeds and products.

The unit models are the existing ones: cyclone_plitt, ball_mill, screen_karra and
crusher_cone; nothing is copied here.
"""

import copy
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from models.crusher import CONE_REFERENCE_MESHES_MM, CONE_REFERENCE_PASSING, CONE_REFERENCE_SETTINGS, crusher_cone
from models.cyclone import cyclone_plitt
from models.flowsheet import Flowsheet, FlowsheetResult, p80_um, sump
from models.mill import FIG_10_12, ball_mill
from models.screen import screen_karra
from models.sizes import SizeGrid, passing_at
from models.stream import Stream

Positions = dict[str, tuple[float, float]]
Settings = dict[str, dict[str, Any]]

# The 15-mesh grid of Prompt 7 (um) and the ASSUMED fresh feed of the grinding circuit
# (% passing): not from the book.
GRINDING_MESHES_UM = (6717.0, 4750.0, 3350.0, 2360.0, 1700.0, 1180.0, 850.0, 600.0, 425.0, 300.0,
                      212.0, 150.0, 106.0, 75.0, 53.0)
GRINDING_FEED_PASSING = (100.0, 99.0, 96.0, 91.0, 84.0, 75.0, 65.0, 55.0, 45.0, 36.0, 28.5, 22.0,
                         17.0, 13.0, 10.0)
# King Example 10.2: three Plitt cyclones (sizes in m, head in m of slurry) with the
# calibration factors of Fig. 10.9.
EXAMPLE_10_2_CYCLONES: dict[str, float] = {"Dc": 0.38, "Di": 0.100, "Do": 0.152, "Du": 0.076, "h": 1.281,
                                           "head_m": 3.81, "n_cyclones": 3, "kS": 2.0, "kD": 1.0,
                                           "kL": 0.362}

GRINDING_DEFAULTS: Settings = {
    "feed": {"solids_tph": 163.2, "percent_solids": 80.0, "density_t_m3": 3.5},
    "sump": {"target_percent_solids": 66.9},
    "cyclones": dict(EXAMPLE_10_2_CYCLONES),
    "ball mill": {**FIG_10_12, "mixers": 1},
}
CRUSHING_DEFAULTS: Settings = {
    "feed": {"solids_tph": 150.0, "percent_solids": 100.0, "density_t_m3": 2.65},
    "screen": {"aperture_mm": 16.0, "wire_mm": 4.0, "angle_deg": 15.0, "length_m": 6.0,
               "width_m": 2.4, "bulk_density": 1600.0, "deck": 1, "wet": False},
    "cone crusher": dict(CONE_REFERENCE_SETTINGS),
}
WHAT_IF_FACTORS = tuple(np.linspace(0.60, 1.25, 5))  # fresh feed rates as fractions of the base


def merged(defaults: Settings, settings: Mapping[str, Mapping[str, Any]] | None) -> Settings:
    """`defaults` with the values of `settings` (unit -> parameter -> value) put over them."""
    result = copy.deepcopy(defaults)
    for unit, values in (settings or {}).items():
        if unit not in result:
            raise ValueError(f"The template has no unit '{unit}'; its units are {', '.join(result)}.")
        result[unit].update(values)
    return result


def grinding_circuit(settings: Mapping[str, Mapping[str, Any]] | None = None) -> tuple[Flowsheet, Positions]:
    """The Geco grinding circuit of King Examples 10.2-10.4: fresh feed and mill discharge
    -> sump (water to the target % solids) -> Plitt cyclones; underflow -> ball mill ->
    sump; overflow = product.

    settings: unit -> parameters over GRINDING_DEFAULTS: "feed" (solids_tph in t/h,
    percent_solids, density_t_m3), "sump" (target_percent_solids), "cyclones"
    (cyclone_plitt), "ball mill" (ball_mill). The fresh feed's size distribution
    (GRINDING_FEED_PASSING) is an assumption, not from the book.
    """
    s = merged(GRINDING_DEFAULTS, settings)
    fresh = Stream.from_passing(SizeGrid(GRINDING_MESHES_UM), GRINDING_FEED_PASSING, s["feed"]["solids_tph"],
                                s["feed"]["percent_solids"], s["feed"]["density_t_m3"])
    plant = Flowsheet()
    plant.add_unit("sump", sump, s["sump"])
    plant.add_unit("cyclones", cyclone_plitt, s["cyclones"], ("underflow", "overflow"))
    plant.add_unit("ball mill", ball_mill, s["ball mill"], ("discharge",))
    plant.add_feed("fresh feed", fresh, "sump")
    plant.connect("cyclones", "underflow", "ball mill", "cyclone underflow")
    plant.connect("ball mill", "discharge", "sump", "mill discharge")
    plant.connect("sump", "product", "cyclones", "cyclone feed")
    plant.add_product("cyclone overflow", "cyclones", "overflow")
    positions = {"fresh feed": (0.0, 0.0), "sump": (2.0, 0.0), "cyclones": (3.6, 1.6),
                 "ball mill": (5.2, 0.0), "cyclone overflow": (7.0, 1.6)}
    return plant, positions


def crushing_circuit(settings: Mapping[str, Mapping[str, Any]] | None = None) -> tuple[Flowsheet, Positions]:
    """A closed crushing circuit: fresh feed and crusher product -> Karra screen; oversize
    -> cone crusher -> screen; undersize = product.

    settings: unit -> parameters over CRUSHING_DEFAULTS: "feed" (solids_tph in t/h,
    percent_solids, density_t_m3; the cone test feed of Prompt 6), "screen"
    (screen_karra) and "cone crusher" (crusher_cone).
    """
    s = merged(CRUSHING_DEFAULTS, settings)
    grid = SizeGrid(tuple(1000.0 * m for m in CONE_REFERENCE_MESHES_MM))
    fresh = Stream.from_passing(grid, CONE_REFERENCE_PASSING, s["feed"]["solids_tph"],
                                s["feed"]["percent_solids"], s["feed"]["density_t_m3"])
    plant = Flowsheet()
    plant.add_unit("screen", screen_karra, s["screen"], ("oversize", "undersize"))
    plant.add_unit("cone crusher", crusher_cone, s["cone crusher"])
    plant.add_feed("fresh feed", fresh, "screen")
    plant.connect("screen", "oversize", "cone crusher", "screen oversize")
    plant.connect("cone crusher", "product", "screen", "crusher product")
    plant.add_product("screen undersize", "screen", "undersize")
    positions = {"fresh feed": (0.0, 1.4), "screen": (2.0, 1.4), "cone crusher": (4.4, 1.4),
                 "screen undersize": (2.0, 0.0)}
    return plant, positions


@dataclass(frozen=True)
class Template:
    """A template plant: its builder and defaults, and the streams its summary is based on.

    recycle: the stream whose solids over the fresh feed's give the circulating load;
    size_unit: "um" or "mm", the unit the page shows its sizes in.
    """

    key: str
    title: str
    build: Callable[..., tuple[Flowsheet, Positions]]
    defaults: Settings
    fresh_feed: str
    recycle: str
    product: str
    king_ref: str
    size_unit: str
    assumption: str = ""


TEMPLATES: dict[str, Template] = {
    "grinding": Template(
        "grinding", "Grinding circuit (Geco)", grinding_circuit, GRINDING_DEFAULTS, "fresh feed",
        "cyclone underflow", "cyclone overflow", "King Sec. 10.3, Examples 10.2-10.4", "um",
        "The fresh feed (163.2 t/h at 80 % solids and its size distribution) is an assumption "
        "for this project, not from the book."),
    "crushing": Template(
        "crushing", "Crushing circuit (screen and cone crusher)", crushing_circuit, CRUSHING_DEFAULTS,
        "fresh feed", "screen oversize", "screen undersize", "King Sec. 10.3, 4.2 and Eq. 5.46-5.53",
        "mm",
        "The fresh feed is the cone crusher test feed of this project, not from the book."),
}


def template(key: str) -> Template:
    """The template called `key`; ValueError naming the choices otherwise."""
    if key not in TEMPLATES:
        raise ValueError(f"Unknown template '{key}'; choose one of {', '.join(TEMPLATES)}.")
    return TEMPLATES[key]


def solve_template(key: str, settings: Mapping[str, Mapping[str, Any]] | None = None,
                   **solve_options: Any) -> FlowsheetResult:
    """Build template `key` with `settings` and solve it (solve_options go to Flowsheet.solve)."""
    plant, _ = template(key).build(settings)
    return plant.solve(**solve_options)


def summary(key: str, result: FlowsheetResult) -> dict[str, float]:
    """The headline values of a solved template: product_tph, circulating_load_pct
    (recycle solids / fresh feed solids x 100), product_p80_um, passes and balance_error."""
    t = template(key)
    product = result.streams[t.product]
    return {"product_tph": product.solids_tph,
            "circulating_load_pct": 100.0 * result.streams[t.recycle].solids_tph
            / result.streams[t.fresh_feed].solids_tph,
            "product_p80_um": p80_um(product), "passes": result.passes,
            "balance_error": result.balance_error}


def percent_passing(stream: Stream, size_um: float) -> float:
    """% of the solids of `stream` finer than `size_um`."""
    return passing_at(stream.grid.meshes, stream.passing, size_um)


def what_if_feed_rate(key: str, settings: Mapping[str, Mapping[str, Any]] | None = None,
                      factors: tuple[float, ...] = WHAT_IF_FACTORS, **solve_options: Any) -> pd.DataFrame:
    """Circulating load (%) and product P80 (um) for fresh feed rates of `factors` times the
    template's rate (60 % to 125 % in five steps by default)."""
    base = merged(template(key).defaults, settings)
    rows = []
    for factor in factors:
        rate = factor * base["feed"]["solids_tph"]
        values = summary(key, solve_template(key, {**base, "feed": {**base["feed"], "solids_tph": rate}},
                                             **solve_options))
        rows.append({"Fresh feed (t/h)": rate, "Circulating load (%)": values["circulating_load_pct"],
                     "Product P80 (um)": values["product_p80_um"]})
    return pd.DataFrame(rows)
