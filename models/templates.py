"""Ready-made plants for the Flowsheet studio, solved by the engine of models/flowsheet.py
(King (2012) Sec. 10.3). Each template is a function of its settings that returns a
Flowsheet plus drawing positions for its units, feeds and products, and every template
has a builder spec (models/builder.py) so that it can be copied into the builder.

The unit models are the existing ones: cyclone_plitt, ball_mill, screen_karra,
crusher_cone and those of models/unit_library.py; nothing is copied here.
"""

import copy
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from models.builder import PRODUCT, Spec, build, empty_spec, layout, plain, stream_to_dict
from models.crusher import CONE_REFERENCE_MESHES_MM, CONE_REFERENCE_PASSING, CONE_REFERENCE_SETTINGS, crusher_cone
from models.cyclone import cyclone_plitt, cyclone_plitt_flow
from models.flowsheet import Flowsheet, FlowsheetResult, p80_um, sump
from models.mill import FIG_10_12, ball_mill
from models.mineral_feed import DESIGN_PERCENT_SOLIDS, DESIGN_SOLIDS_TPH, attock_feed
from models.screen import screen_karra
from models.sizes import SizeGrid, passing_at
from models.stream import ParticleType, Stream
from models.unit_library import unit_type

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
# Prompt 26: the cyclones' feed head is "fixed" (King: head_m) or comes from the "flow" (Plitt's
# 1976 pressure equation with the calibration factor kP; head_m is then not used).
HEAD_MODES: tuple[str, ...] = ("fixed", "flow")
GRINDING_HEAD_DEFAULTS: dict[str, Any] = {"head_mode": "fixed", "kP": 1.0}
GRINDING_TEMPLATE_DEFAULTS: Settings = {**GRINDING_DEFAULTS,
                                        "cyclones": {**GRINDING_DEFAULTS["cyclones"], **GRINDING_HEAD_DEFAULTS}}
CRUSHING_DEFAULTS: Settings = {
    "feed": {"solids_tph": 150.0, "percent_solids": 100.0, "density_t_m3": 2.65},
    "screen": {"aperture_mm": 16.0, "wire_mm": 4.0, "angle_deg": 15.0, "length_m": 6.0,
               "width_m": 2.4, "bulk_density": 1600.0, "deck": 1, "wet": False},
    "cone crusher": dict(CONE_REFERENCE_SETTINGS),
}
# The feed of the Prompt 8 test of King Fig. 10.1 (an assumption, not from the book).
FIG_10_1_MESHES_UM = (1000.0, 500.0, 250.0, 125.0)
FIG_10_1_PASSING = (100.0, 70.0, 40.0, 15.0)
FIG_10_1_DEFAULTS: Settings = {
    "feed": {"solids_tph": 100.0, "percent_solids": 60.0, "density_t_m3": 2.7},
    "classifier": {"fraction": 0.6}, "rougher": {"fraction": 0.3}, "scavenger": {"fraction": 0.2},
    "cleaner": {"fraction": 0.7},
}
# The Prompt 10 reference case: (mineral, % of the feed solids, density t/m3, % Cu, rate
# classes (fraction, k in 1/min)); the rate constants are illustrative, not from the book.
# Each rate class is its own particle type, so the streams carry the rate classes round
# the recycles. One size class (all finer than 150 um): the flotation model uses no sizes.
FLOTATION_MINERALS: tuple[tuple[str, float, float, float, tuple[tuple[float, float], ...]], ...] = (
    ("chalcopyrite", 3.0, 4.2, 34.63, ((0.70, 1.5), (0.20, 0.3), (0.10, 0.0))),
    ("gangue", 97.0, 2.65, 0.0, ((0.06, 0.15), (0.94, 0.0))),
)
FLOTATION_MESH_UM = 150.0
FLOTATION_BANK: dict[str, Any] = {"v_cell_m3": 20.0, "gamma": 1.0, "conc_solids_pct": 35.0, "residence": "tailing"}
FLOTATION_DEFAULTS: Settings = {
    "feed": {"solids_tph": 100.0, "percent_solids": 30.0},
    "rougher": {"n_cells": 4, **FLOTATION_BANK}, "cleaner": {"n_cells": 3, **FLOTATION_BANK},
    "scavenger": {"n_cells": 4, **FLOTATION_BANK},
}
WHAT_IF_FACTORS = tuple(np.linspace(0.60, 1.25, 5))  # fresh feed rates as fractions of the base
# Prompt 30: the wet gravity plant for the Attock placer sand of the CEP (feed of models/mineral_feed.py). Every unit
# setting is a design choice or a placeholder (docs/QUESTIONS.md items 327-331), to be set from the lab tests or the
# MODSIM run; none is from the book.
ATTOCK_UNITS: dict[str, str] = {"scalping screen": "screen", "desliming cyclone": "cyclone_simple",
                                "spiral sump": "sump", "rougher spiral": "spiral", "cleaner spiral": "spiral",
                                "LIMS": "magnetic_drum", "shaking table": "shaking_table"}
ATTOCK_DEFAULTS: Settings = {
    "feed": {"solids_tph": DESIGN_SOLIDS_TPH, "percent_solids": DESIGN_PERCENT_SOLIDS},
    "scalping screen": {"aperture_mm": 1.0, "wire_mm": 0.5, "angle_deg": 15.0, "length_m": 3.0, "width_m": 1.5,
                        "bulk_density": 1600.0, "deck": 1, "wet": True},
    "desliming cyclone": {"d50c_um": 75.0, "si": 0.5, "bypass": 0.15, "model": "rosin_rammler"},
    "spiral sump": {"target_percent_solids": 30.0},
    "rougher spiral": {**unit_type("spiral").defaults, "rho50": 3.0, "Ic": 0.10, "conc_solids_pct": 40.0},
    "cleaner spiral": {**unit_type("spiral").defaults, "rho50": 3.5, "Ic": 0.08, "conc_solids_pct": 40.0},
    "LIMS": dict(unit_type("magnetic_drum").defaults),
    "shaking table": {**unit_type("shaking_table").defaults, "rho50": 10.0, "Ic": 0.05, "conc_solids_pct": 50.0},
}
ATTOCK_POSITIONS: Positions = {
    "fresh feed": (-2.0, 0.0), "scalping screen": (0.0, 0.0), "desliming cyclone": (3.4, 0.0), "spiral sump": (6.4, 0.0),
    "rougher spiral": (9.4, 0.0), "screen oversize": (0.0, 2.0), "slimes": (3.4, 2.0), "spiral tailing": (11.4, 0.0),
    "cleaner spiral": (9.4, -4.2), "LIMS": (6.4, -4.2), "shaking table": (3.4, -4.2),
    "magnetite concentrate": (5.8, -6.2), "LIMS middlings": (7.3, -6.2), "gold concentrate": (1.4, -4.2),
    "non-magnetic heavy minerals": (3.4, -6.2)}
ATTOCK_REF = "King Sec. 10.3 (plant), 4.2 (screen), 7.2 (spirals, table), 8.3 (drum)"
ATTOCK_ASSUMPTION = (
    "The Attock placer sand of the CEP: 1000 t/d of solids with 80 % water, the instructor's sieve analysis and XRF, "
    "and the minerals of data/attock (gold 0.5 g/t, monazite 0.10 %, garnet and other heavies are placeholders; "
    "magnetite is an upper bound). Each mineral has the same share in every size class until the Task 6 sink-float "
    "gives them by size. The screen, cyclone, spiral and table settings are design choices and placeholders, to be "
    "set from the lab tests or the MODSIM run; none is from the book.")


def merged(defaults: Settings, settings: Mapping[str, Mapping[str, Any]] | None) -> Settings:
    """`defaults` with the values of `settings` (unit -> parameter -> value) put over them."""
    result = copy.deepcopy(defaults)
    for unit, values in (settings or {}).items():
        if unit not in result:
            raise ValueError(f"The template has no unit '{unit}'; its units are {', '.join(result)}.")
        result[unit].update(values)
    return result


def cyclone_unit(params: Mapping[str, Any]) -> tuple[str, Callable[..., Any], dict[str, Any]]:
    """The grinding cyclones as (unit-library type, function, parameters) from their settings:
    head_mode "fixed" (default) gives cyclone_plitt with head_m; "flow" gives cyclone_plitt_flow
    with kP (head_m unused)."""
    c = {**GRINDING_HEAD_DEFAULTS, **params}
    mode, kP = c.pop("head_mode"), c.pop("kP")
    if mode not in HEAD_MODES:
        raise ValueError(f"The cyclones' head mode must be one of {', '.join(HEAD_MODES)}; got '{mode}'.")
    if mode == "fixed":
        return "cyclone_plitt", cyclone_plitt, c
    c.pop("head_m", None)
    return "cyclone_plitt_flow", cyclone_plitt_flow, {**c, "kP": kP}


def grinding_circuit(settings: Mapping[str, Mapping[str, Any]] | None = None) -> tuple[Flowsheet, Positions]:
    """The Geco grinding circuit of King Examples 10.2-10.4: fresh feed and mill discharge
    -> sump (water to the target % solids) -> Plitt cyclones; underflow -> ball mill ->
    sump; overflow = product.

    settings: unit -> parameters over GRINDING_DEFAULTS: "feed" (solids_tph in t/h,
    percent_solids, density_t_m3), "sump" (target_percent_solids), "cyclones"
    (cyclone_plitt, plus head_mode "fixed" or "flow" and kP, see cyclone_unit), "ball mill"
    (ball_mill). The fresh feed's size distribution (GRINDING_FEED_PASSING) is an assumption,
    not from the book.
    """
    s = merged(GRINDING_DEFAULTS, settings)
    fresh = Stream.from_passing(SizeGrid(GRINDING_MESHES_UM), GRINDING_FEED_PASSING, s["feed"]["solids_tph"],
                                s["feed"]["percent_solids"], s["feed"]["density_t_m3"])
    _, cyclones, cyclone_params = cyclone_unit(s["cyclones"])
    plant = Flowsheet()
    plant.add_unit("sump", sump, s["sump"])
    plant.add_unit("cyclones", cyclones, cyclone_params, ("underflow", "overflow"))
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


def _unit(name: str, type_key: str, params: Mapping[str, Any]) -> dict[str, Any]:
    """A unit of a builder spec."""
    return {"name": name, "type": type_key, "params": dict(params)}


def _link(source: str, port: str, to: str, name: str = "") -> dict[str, str]:
    """A connection of a builder spec; `to` is a unit or PRODUCT + name."""
    return {"from": source, "port": port, "to": to, "name": name}


def _spec(title: str, feed: Stream, to: str, units: list[dict[str, Any]], links: list[dict[str, str]]) -> Spec:
    """A builder spec with one fresh feed called "fresh feed"."""
    spec = empty_spec(title)
    spec.update(feeds=[{"name": "fresh feed", "to": to, "stream": stream_to_dict(feed)}], units=units,
                connections=links)
    return plain(spec)


def grinding_spec(settings: Mapping[str, Mapping[str, Any]] | None = None) -> Spec:
    """The grinding circuit (grinding_circuit) as a builder spec: the same units, feed and
    streams in the same order, so it solves to the same result."""
    s = merged(GRINDING_DEFAULTS, settings)
    fresh = Stream.from_passing(SizeGrid(GRINDING_MESHES_UM), GRINDING_FEED_PASSING, s["feed"]["solids_tph"],
                                s["feed"]["percent_solids"], s["feed"]["density_t_m3"])
    cyclone_type, _, cyclone_params = cyclone_unit(s["cyclones"])
    return _spec("Grinding circuit (Geco)", fresh, "sump",
                 [_unit("sump", "sump", s["sump"]), _unit("cyclones", cyclone_type, cyclone_params),
                  _unit("ball mill", "ball_mill", s["ball mill"])],
                 [_link("cyclones", "underflow", "ball mill", "cyclone underflow"),
                  _link("ball mill", "discharge", "sump", "mill discharge"),
                  _link("sump", "product", "cyclones", "cyclone feed"),
                  _link("cyclones", "overflow", PRODUCT + "cyclone overflow")])


def crushing_spec(settings: Mapping[str, Mapping[str, Any]] | None = None) -> Spec:
    """The crushing circuit (crushing_circuit) as a builder spec, in the same order."""
    s = merged(CRUSHING_DEFAULTS, settings)
    grid = SizeGrid(tuple(1000.0 * m for m in CONE_REFERENCE_MESHES_MM))
    fresh = Stream.from_passing(grid, CONE_REFERENCE_PASSING, s["feed"]["solids_tph"],
                                s["feed"]["percent_solids"], s["feed"]["density_t_m3"])
    return _spec("Crushing circuit (screen and cone crusher)", fresh, "screen",
                 [_unit("screen", "screen", s["screen"]), _unit("cone crusher", "cone_crusher", s["cone crusher"])],
                 [_link("screen", "oversize", "cone crusher", "screen oversize"),
                  _link("cone crusher", "product", "screen", "crusher product"),
                  _link("screen", "undersize", PRODUCT + "screen undersize")])


def fig_10_1_spec(settings: Mapping[str, Mapping[str, Any]] | None = None) -> Spec:
    """The structure of King Fig. 10.1 with splitters, as in the Prompt 8 test: pass-through
    mill and regrind mill; classifier (first product = coarse), rougher, scavenger and
    cleaner (first product = concentrate). settings: "feed" (solids_tph, percent_solids,
    density_t_m3) and the splitter fractions over FIG_10_1_DEFAULTS."""
    s = merged(FIG_10_1_DEFAULTS, settings)
    fresh = Stream.from_passing(SizeGrid(FIG_10_1_MESHES_UM), FIG_10_1_PASSING, s["feed"]["solids_tph"],
                                s["feed"]["percent_solids"], s["feed"]["density_t_m3"])
    units = [_unit("mill", "pass_through", {})]
    units += [_unit(name, "splitter", s[name]) for name in ("classifier", "rougher", "scavenger", "cleaner")]
    return _spec("King Fig. 10.1 (splitters)", fresh, "mill", units + [_unit("regrind", "pass_through", {})], [
        _link("mill", "product", "classifier", "mill product"),
        _link("classifier", "first", "mill", "classifier coarse"),
        _link("classifier", "second", "rougher", "classifier fine"),
        _link("rougher", "second", "scavenger", "rougher tailing"),
        _link("rougher", "first", "cleaner", "rougher concentrate"),
        _link("scavenger", "first", "rougher", "scavenger concentrate"),
        _link("cleaner", "second", "regrind", "cleaner tailing"),
        _link("regrind", "product", "rougher", "regrind product"),
        _link("scavenger", "second", PRODUCT + "final tailing"),
        _link("cleaner", "first", PRODUCT + "final concentrate")])


def flotation_feed(solids_tph: float, percent_solids: float) -> Stream:
    """The Prompt 10 feed with one particle type per rate class: props rate_classes [(1, k)]
    and Cu_pct."""
    types, shares = [], []
    for mineral, percent, density, cu, classes in FLOTATION_MINERALS:
        for fraction, k in classes:
            types.append(ParticleType(f"{mineral} (k {k:g})", density, {"rate_classes": [[1.0, k]], "Cu_pct": cu}))
            shares.append(percent / 100.0 * fraction)
    return Stream.from_types(SizeGrid((FLOTATION_MESH_UM,)), types, [1.0], shares, solids_tph, percent_solids)


def flotation_spec(settings: Mapping[str, Mapping[str, Any]] | None = None) -> Spec:
    """Rougher-scavenger-cleaner flotation: fresh feed + cleaner tailing + scavenger
    concentrate -> rougher bank (4 cells); rougher concentrate -> cleaner bank (3 cells);
    rougher tailing -> scavenger bank (4 cells); products the cleaner concentrate and the
    scavenger tailing. Cells of 20 m3, concentrates at 35 % solids, residence time from the
    tailing flow; feed of flotation_feed. settings over FLOTATION_DEFAULTS."""
    s = merged(FLOTATION_DEFAULTS, settings)
    fresh = flotation_feed(s["feed"]["solids_tph"], s["feed"]["percent_solids"])
    return _spec("Rougher-scavenger-cleaner flotation", fresh, "rougher",
                 [_unit(name, "flotation_bank", s[name]) for name in ("rougher", "cleaner", "scavenger")],
                 [_link("rougher", "concentrate", "cleaner", "rougher concentrate"),
                  _link("rougher", "tailing", "scavenger", "rougher tailing"),
                  _link("cleaner", "tailing", "rougher", "cleaner tailing"),
                  _link("scavenger", "concentrate", "rougher", "scavenger concentrate"),
                  _link("cleaner", "concentrate", PRODUCT + "final concentrate"),
                  _link("scavenger", "tailing", PRODUCT + "final tailing")])


def attock_spec(settings: Mapping[str, Mapping[str, Any]] | None = None) -> Spec:
    """The wet gravity plant for the Attock placer sand: fresh feed -> wet scalping screen (oversize out) ->
    desliming cyclone (overflow = slimes) -> sump (water to the spirals' % solids) -> rougher spiral (tailing out);
    rougher concentrate -> cleaner spiral, whose tailing goes back to the sump; cleaner concentrate (heavy mineral
    concentrate) -> LIMS drum (magnetics = magnetite concentrate, middlings kept apart); its tailing -> shaking table
    (concentrate = gold concentrate, tailing = non-magnetic heavy minerals). settings over ATTOCK_DEFAULTS: "feed"
    (solids_tph in t/h, percent_solids) and one dict per unit of ATTOCK_UNITS."""
    s = merged(ATTOCK_DEFAULTS, settings)
    fresh = attock_feed(s["feed"]["solids_tph"], s["feed"]["percent_solids"])
    return _spec("Attock placer sand (wet gravity plant)", fresh, "scalping screen",
                 [_unit(name, type_key, s[name]) for name, type_key in ATTOCK_UNITS.items()],
                 [_link("scalping screen", "oversize", PRODUCT + "screen oversize"),
                  _link("scalping screen", "undersize", "desliming cyclone", "screen undersize"),
                  _link("desliming cyclone", "overflow", PRODUCT + "slimes"),
                  _link("desliming cyclone", "underflow", "spiral sump", "cyclone underflow"),
                  _link("spiral sump", "product", "rougher spiral", "spiral feed"),
                  _link("rougher spiral", "tailing", PRODUCT + "spiral tailing"),
                  _link("rougher spiral", "concentrate", "cleaner spiral", "rougher concentrate"),
                  _link("cleaner spiral", "tailing", "spiral sump", "cleaner tailing"),
                  _link("cleaner spiral", "concentrate", "LIMS", "heavy mineral concentrate"),
                  _link("LIMS", "magnetics", PRODUCT + "magnetite concentrate"),
                  _link("LIMS", "middlings", PRODUCT + "LIMS middlings"),
                  _link("LIMS", "tailing", "shaking table", "LIMS non-magnetics"),
                  _link("shaking table", "concentrate", PRODUCT + "gold concentrate"),
                  _link("shaking table", "tailing", PRODUCT + "non-magnetic heavy minerals")])


def attock_circuit(settings: Mapping[str, Mapping[str, Any]] | None = None) -> tuple[Flowsheet, Positions]:
    """The Attock wet gravity plant (attock_spec), drawn in a U: the wet front end on the top row, the concentrate
    cleaning on the row below."""
    return build(attock_spec(settings)), dict(ATTOCK_POSITIONS)


def fig_10_1_circuit(settings: Mapping[str, Mapping[str, Any]] | None = None) -> tuple[Flowsheet, Positions]:
    """King Fig. 10.1 with splitters (fig_10_1_spec), with the automatic layout."""
    plant = build(fig_10_1_spec(settings))
    return plant, layout(plant).positions


def flotation_circuit(settings: Mapping[str, Mapping[str, Any]] | None = None) -> tuple[Flowsheet, Positions]:
    """The rougher-scavenger-cleaner circuit (flotation_spec), with the automatic layout."""
    plant = build(flotation_spec(settings))
    return plant, layout(plant).positions


@dataclass(frozen=True)
class Template:
    """A template plant: its builder and defaults, and the streams its summary is based on.

    recycle (plus more_recycles): the streams whose solids over the fresh feed's give the
    circulating load; size_unit: "um" or "mm", the unit the page shows its sizes in; spec:
    the builder spec of the template; auto_layout: positions from models/builder.layout;
    assay (e.g. "Cu_pct"), assay_label and tailing: the summary adds grade and recovery; minerals and
    minerals_gpt: the particle types the Streams tab tracks to start with, and those shown in g/t.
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
    spec: Callable[..., Spec] | None = None
    auto_layout: bool = False
    more_recycles: tuple[str, ...] = ()
    assay: str = ""
    assay_label: str = ""
    tailing: str = ""
    minerals: tuple[str, ...] = ()
    minerals_gpt: tuple[str, ...] = ()


TEMPLATES: dict[str, Template] = {
    "grinding": Template(
        "grinding", "Grinding circuit (Geco)", grinding_circuit, GRINDING_TEMPLATE_DEFAULTS, "fresh feed",
        "cyclone underflow", "cyclone overflow", "King Sec. 10.3, Examples 10.2-10.4", "um",
        "The fresh feed (163.2 t/h at 80 % solids and its size distribution) is an assumption "
        "for this project, not from the book.", grinding_spec),
    "crushing": Template(
        "crushing", "Crushing circuit (screen and cone crusher)", crushing_circuit, CRUSHING_DEFAULTS,
        "fresh feed", "screen oversize", "screen undersize", "King Sec. 10.3, 4.2 and Eq. 5.46-5.53",
        "mm",
        "The fresh feed is the cone crusher test feed of this project, not from the book.", crushing_spec),
    "fig_10_1": Template(
        "fig_10_1", "King Fig. 10.1 (splitters)", fig_10_1_circuit, FIG_10_1_DEFAULTS, "fresh feed",
        "classifier coarse", "final concentrate", "King Sec. 10.3, Fig. 10.1", "um",
        "The structure of King Fig. 10.1 with splitters and pass-through mills; the feed and the split "
        "fractions are those of the Prompt 8 test, not from the book.", fig_10_1_spec, True),
    "flotation_circuit": Template(
        "flotation_circuit", "Rougher-scavenger-cleaner flotation", flotation_circuit, FLOTATION_DEFAULTS,
        "fresh feed", "scavenger concentrate", "final concentrate", "King Sec. 9.8 and 10.3", "um",
        "Feed, minerals and rate classes of the Prompt 10 reference case; the rate constants are illustrative, "
        "not from the book. Without entrainment in the model, cleaning cannot reject non-floating gangue, so "
        "the cleaner raises recovery but not grade.", flotation_spec, True, ("cleaner tailing",), "Cu_pct",
        "Cu", "final tailing"),
    "attock_placer": Template(
        "attock_placer", "Attock placer sand (wet gravity plant)", attock_circuit, ATTOCK_DEFAULTS, "fresh feed",
        "cleaner tailing", "gold concentrate", ATTOCK_REF, "mm", ATTOCK_ASSUMPTION, attock_spec, False, (), "Au_pct",
        "Au", "spiral tailing", ("magnetite", "monazite", "gold"), ("gold",)),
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


def template_spec(key: str, settings: Mapping[str, Mapping[str, Any]] | None = None) -> Spec:
    """The builder spec of template `key` with `settings` (to copy it into the builder)."""
    return template(key).spec(settings)


def summary(key: str, result: FlowsheetResult) -> dict[str, float]:
    """The headline values of a solved template: product_tph, recycle_tph (recycle streams),
    circulating_load_pct (recycle solids / fresh feed solids x 100), product_p80_um, passes
    and balance_error; for a template with an assay also grade_pct and tailing_grade_pct (%
    of the assay) and recovery_pct (% of the assay in the feed that reaches the product)."""
    t = template(key)
    product, fresh = result.streams[t.product], result.streams[t.fresh_feed]
    recycle = sum(result.streams[name].solids_tph for name in (t.recycle, *t.more_recycles))
    values = {"product_tph": product.solids_tph, "recycle_tph": recycle,
              "circulating_load_pct": 100.0 * recycle / fresh.solids_tph,
              "product_p80_um": p80_um(product), "passes": result.passes,
              "balance_error": result.balance_error}
    if t.assay:
        grade = product.assay(t.assay)
        values |= {"grade_pct": grade, "tailing_grade_pct": result.streams[t.tailing].assay(t.assay),
                   "recovery_pct": 100.0 * product.solids_tph * grade / (fresh.solids_tph * fresh.assay(t.assay))}
    return values


def percent_passing(stream: Stream, size_um: float) -> float:
    """% of the solids of `stream` finer than `size_um`."""
    return passing_at(stream.grid.meshes, stream.passing, size_um)


def what_if_feed_rate(key: str, settings: Mapping[str, Mapping[str, Any]] | None = None,
                      factors: tuple[float, ...] = WHAT_IF_FACTORS, **solve_options: Any) -> pd.DataFrame:
    """Circulating load (%) and product P80 (um) for fresh feed rates of `factors` times the
    template's rate (60 % to 125 % in five steps by default); for a template with an assay
    also the recovery (%) and the product grade (%)."""
    base = merged(template(key).defaults, settings)
    rows = []
    for factor in factors:
        rate = factor * base["feed"]["solids_tph"]
        values = summary(key, solve_template(key, {**base, "feed": {**base["feed"], "solids_tph": rate}},
                                             **solve_options))
        row = {"Fresh feed (t/h)": rate, "Circulating load (%)": values["circulating_load_pct"],
               "Product P80 (um)": values["product_p80_um"]}
        if "recovery_pct" in values:
            row |= {"Recovery (%)": values["recovery_pct"], "Product grade (%)": values["grade_pct"]}
        rows.append(row)
    return pd.DataFrame(rows)
