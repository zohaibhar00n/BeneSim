"""The unit library of the flowsheet builder: every unit type a plant can use.

Each entry gives the type name, its product ports, its parameters (name, unit, default,
min, max and help text) and the function f(feed, **params) -> products (plus a dict of
results) that models/flowsheet.py runs. The library only wraps models that already
exist; Prompts 19 to 21 add their units here (Prompt 19: the magnetic drum; Prompt 20:
the jig; Prompt 27: the spiral and the shaking table of models/gravity.py).

(models/units.py holds the metric and imperial unit conversions of Prompt 4, which
models/sizes.py imports, so the library lives in this file.)
"""

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from models.crusher import CONE_REFERENCE_SETTINGS, JAW_MODELS, crusher_cone, crusher_jaw
from models.cyclone import CURVES, cyclone_plitt, cyclone_plitt_flow, cyclone_simple
from models.dense_medium import FORMS, partition, short_circuit
from models.flotation import RESIDENCE_MODES, Mineral, flotation_cell
from models.flowsheet import identity, splitter, sump
from models.gravity import NO_SIZE_EFFECT, SIZE_EFFECTS, gravity_concentrator
from models.jig import FIG_7_7, jig
from models.magnetic import DRUM_REFERENCE, magnetic_drum
from models.mill import FIG_10_12, ball_mill
from models.screen import screen_karra
from models.stream import Stream

KINDS: tuple[str, ...] = ("float", "int", "bool", "choice", "by_type")


@dataclass(frozen=True)
class Param:
    """One parameter of a unit type: name (keyword of the function), label and unit (plain
    name, "-" for none), default, min and max (numbers; for "by_type" the range of each
    value), help text, kind (one of KINDS) and the options of a "choice"."""

    name: str
    label: str
    unit: str
    default: Any
    low: float
    high: float
    help: str
    kind: str = "float"
    options: tuple[str, ...] = ()

    @property
    def title(self) -> str:
        """Label with its unit, e.g. "Cut density rho50 (t/m3)"; no unit for toggles and choices."""
        return self.label if self.kind in ("bool", "choice") else f"{self.label} ({self.unit})"


@dataclass(frozen=True)
class UnitType:
    """A unit type: key, title, product ports, parameters, function and King reference."""

    key: str
    title: str
    ports: tuple[str, ...]
    params: tuple[Param, ...]
    function: Callable[..., Any]
    king_ref: str
    note: str = ""
    defaults: Mapping[str, Any] = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "defaults", {p.name: p.default for p in self.params})

    def param(self, name: str) -> Param:
        """The parameter called `name`; ValueError naming the choices otherwise."""
        for p in self.params:
            if p.name == name:
                return p
        raise ValueError(f"A {self.title} has no parameter '{name}'; its parameters are "
                         f"{', '.join(p.name for p in self.params) or 'none'}.")


# ---- wrappers of existing models -----------------------------------------------------------


def dense_medium_separator(feed: Stream, rho50: float, form: int, Ic: float, n: float = 2.0,
                           alpha: float = 0.0, beta: float = 0.0) -> tuple[Stream, Stream, dict[str, Any]]:
    """Floats and sinks of a dense-medium separator: the partition of King (2012) Table 7.1
    (curve `form` 1-9, imperfection Ic, Eq. 7.8) with short circuits (Eq. 7.6), applied to
    each particle type's density.

    rho50: cut density (t/m3); Ic: imperfection (-); n: power of form 9; alpha, beta:
    fractions sent to sinks and to floats regardless (0-1). Every size class of a type
    splits alike. The water splits like the solids (both products keep the feed % solids;
    without solids it goes to the sinks). Returns (floats, sinks, results).
    """
    if not rho50 > 0:
        raise ValueError(f"Cut density rho50 (t/m3) must be above 0; got {rho50}.")
    x = np.array([t.density_t_m3 for t in feed.types]) / rho50
    rc = partition(x, int(form), Ic, n)
    r = short_circuit(rc, alpha, beta)
    c = np.tile(r, (feed.grid.n, 1))
    to_floats = float((feed.solids * c).sum() / feed.solids_tph) if feed.solids_tph > 0 else 0.0
    floats, sinks = feed.split(c, to_floats)
    return floats, sinks, {"Rc": rc, "R": r, "floats_yield_pct": 100.0 * to_floats}


def _rate_minerals(feed: Stream) -> tuple[list[Mineral], list[np.ndarray]]:
    """A flotation Mineral and the feed by rate class (t/h) for each particle type of `feed`,
    from its props "rate_classes" [(fraction, k in 1/min), ...]."""
    minerals, arrays = [], []
    for j, t in enumerate(feed.types):
        classes = t.props.get("rate_classes")
        if not classes:
            raise ValueError(f"Particle type '{t.name}' has no rate classes; the flotation bank needs "
                             "props 'rate_classes' [(fraction, k in 1/min), ...] on every type.")
        pairs = tuple((float(f), float(k)) for f, k in classes)
        minerals.append(Mineral(t.name, 0.0, t.density_t_m3, 0.0, pairs))
        arrays.append(feed.type_tph[j] * minerals[-1].fractions)
    return minerals, arrays


def flotation_bank_unit(feed: Stream, n_cells: int, v_cell_m3: float, gamma: float = 1.0,
                        conc_solids_pct: float = 35.0,
                        residence: str = "tailing") -> tuple[Stream, Stream, dict[str, Any]]:
    """A bank of perfectly mixed flotation cells in series, King (2012) Sec. 9.8,
    Eq. 9.122-9.131 (models/flotation.py flotation_cell).

    Each particle type floats in the rate classes of its props "rate_classes" [(fraction,
    k in 1/min), ...]; its assays (props such as "Cu_pct") ride along. n_cells: cells in
    series; v_cell_m3: effective pulp volume per cell (m3); gamma: froth transmission
    (0-1); conc_solids_pct: concentrate % solids by mass; residence: "tailing" (tau =
    V/Q_T) or "feed". Every size class of a type splits alike. A type keeps no record of
    which of its rate classes floated, so in a circuit with recycles give each rate class
    its own particle type. Returns (concentrate, tailing, results).
    """
    if int(n_cells) != n_cells or n_cells < 1:
        raise ValueError(f"Number of cells must be a whole number of 1 or more; got {n_cells}.")
    if not v_cell_m3 > 0:
        raise ValueError(f"Effective volume per cell (m3) must be above 0; got {v_cell_m3}.")
    if not 0 < gamma <= 1:
        raise ValueError(f"Froth transmission gamma must lie above 0 and up to 1; got {gamma}.")
    if not 0 < conc_solids_pct < 100:
        raise ValueError(f"Concentrate solids must lie between 0 and 100 %; got {conc_solids_pct}.")
    if residence not in RESIDENCE_MODES:
        raise ValueError(f"The residence time comes from the 'tailing' or the 'feed' flow; got '{residence}'.")
    minerals, stream = _rate_minerals(feed)
    water, conc_water, taus = feed.water_tph, 0.0, []
    conc = [np.zeros_like(s) for s in stream]
    for _ in range(int(n_cells)):
        cell = flotation_cell(stream, water, minerals, v_cell_m3, gamma, conc_solids_pct, residence)
        conc = [a + c for a, c in zip(conc, cell["conc"])]
        conc_water += cell["conc_water"]
        taus.append(cell["tau"])
        stream, water = cell["tail"], cell["tail_water"]
    recovered = np.array([c.sum() / t if t > 0 else 0.0 for c, t in zip(conc, feed.type_tph)])
    concentrate = feed.solids * np.minimum(recovered, 1.0)[None, :]
    tail_water = max(feed.water_tph - conc_water, 0.0)
    products = (Stream(feed.grid, feed.types, concentrate, feed.water_tph - tail_water),
                Stream(feed.grid, feed.types, feed.solids - concentrate, tail_water))
    return (*products, {"tau_min": taus, "recovery_by_type_pct": dict(zip(feed.type_names, 100.0 * recovered)),
                        "mass_pull_pct": 100.0 * products[0].solids_tph / feed.solids_tph})


def thickener(feed: Stream, underflow_solids_pct: float) -> tuple[Stream, Stream, dict[str, Any]]:
    """A thickener as a split: all the solids go to the underflow at `underflow_solids_pct`
    (% by mass, above 0 and below 100), the remaining water to the overflow. When the feed
    is already thicker, all its water goes to the underflow and a warning says so.
    Returns (underflow, overflow, results)."""
    if not 0 < underflow_solids_pct < 100:
        raise ValueError(f"Underflow solids must lie between 0 and 100 %; got {underflow_solids_pct}.")
    needed = feed.solids_tph * (100.0 - underflow_solids_pct) / underflow_solids_pct
    warnings = []
    if needed > feed.water_tph:
        warnings.append(f"The feed ({feed.percent_solids:.4g} % solids) is already thicker than the underflow "
                        f"target ({underflow_solids_pct:.4g} %), so all its water goes to the underflow.")
    to_underflow = min(needed / feed.water_tph, 1.0) if feed.water_tph > 0 else 1.0
    underflow, overflow = feed.split(1.0, to_underflow)
    return underflow, overflow, {"overflow_water_tph": overflow.water_tph, "warnings": warnings}


def separator_by_type(feed: Stream, recoveries: Mapping[str, float] | None = None, other_recovery: float = 0.5,
                      water_to_first: float = 0.5) -> tuple[Stream, Stream, dict[str, Any]]:
    """A separator for anything not modelled yet: a recovery (0-1) to the first product for
    each particle type by name (`recoveries`; types not named get `other_recovery`), the
    same in every size class, and the fraction `water_to_first` (0-1) of the water.
    Returns (first, second, results)."""
    named = dict(recoveries or {})
    unknown = sorted(set(named) - set(feed.type_names))
    if unknown:
        raise ValueError(f"The separator's recoveries name {', '.join(unknown)}, which the feed does not carry; "
                         f"its particle types are {', '.join(feed.type_names)}.")
    r = np.array([float(named.get(name, other_recovery)) for name in feed.type_names])
    if np.any((r < 0) | (r > 1)) or not np.all(np.isfinite(r)):
        raise ValueError("Every recovery of the separator must lie between 0 and 1.")
    first, second = feed.split(np.tile(r, (feed.grid.n, 1)), water_to_first)
    return first, second, {"recovery_by_type": dict(zip(feed.type_names, r))}


# ---- the library ---------------------------------------------------------------------------


def _p(name: str, label: str, unit: str, default: Any, low: float, high: float, help_text: str,
       kind: str = "float", options: Sequence[str] = ()) -> Param:
    """A Param (short form for the table below)."""
    return Param(name, label, unit, default, low, high, help_text, kind, tuple(options))


SCREEN_DEFAULTS: dict[str, Any] = {"aperture_mm": 16.0, "wire_mm": 4.0, "angle_deg": 15.0, "length_m": 6.0,
                                   "width_m": 2.4, "bulk_density": 1600.0, "deck": 1, "wet": False}
CYCLONE_DEFAULTS: dict[str, float] = {"Dc": 0.38, "Di": 0.100, "Do": 0.152, "Du": 0.076, "h": 1.281,
                                      "head_m": 3.81, "n_cyclones": 3, "kS": 2.0, "kD": 1.0, "kL": 0.362}
# The simple curve starts on the one Plitt gives for Example 10.2 (the Hydrocyclone page).
SIMPLE_CYCLONE_DEFAULTS: dict[str, Any] = {"d50c_um": 243.7, "si": 0.1274, "bypass": 0.2532,
                                           "model": "rosin_rammler"}


def _gravity_params(size_effect: str) -> tuple[Param, ...]:
    """Parameters of a spiral or shaking table: the dense-medium separator's partition (same
    defaults), the cut point by size (default `size_effect`) and the concentrate solids."""
    return (
        _p("rho50", "Cut density ρ50", "t/m3", 1.50, 1.0, 25.0,
           "Density at which half of a particle type goes to the concentrate."),
        _p("form", "Curve form (King Table 7.1)", "-", 3, 1, 9,
           "; ".join(f"{k} = {v}" for k, v in FORMS.items()) + ".", "int"),
        _p("Ic", "Imperfection Ic", "-", 0.02, 0.001, 0.5, "Ic = EPM/ρ50 (King Eq. 7.8)."),
        _p("size_effect", "Cut point by size (King Table 7.5)", "-", size_effect, 0, 0,
           "'none' keeps ρ50 in every size class; a separator of King Table 7.5 raises the cut for fine "
           "particles (Eq. 7.53-7.54).", "choice", SIZE_EFFECTS),
        _p("conc_solids_pct", "Concentrate solids", "%", 35.0, 1.0, 99.0,
           "Solids by mass in the concentrate; the rest of the water goes to the tailing."),
        _p("n", "Power n of form 9", "-", 2.0, 0.1, 10.0, "Used by curve form 9 only."),
        _p("alpha", "Short circuit to concentrate α", "-", 0.0, 0.0, 1.0,
           "Fraction sent to the concentrate regardless (Eq. 7.6)."),
        _p("beta", "Short circuit to tailing β", "-", 0.0, 0.0, 1.0,
           "Fraction sent to the tailing regardless (Eq. 7.6)."))


GRAVITY_REF = "King Sec. 7.2, Table 7.1, Eq. 7.6, 7.8, 7.53-7.54"

_UNITS: tuple[UnitType, ...] = (
    UnitType("splitter", "Splitter", ("first", "second"), (
        _p("fraction", "Fraction to the first product", "-", 0.5, 0.0, 1.0,
           "Share of every solids flow and of the water that goes to the first product."),),
        splitter, "King Sec. 10.3", "Splits every flow in the same ratio."),
    UnitType("sump", "Sump", ("product",), (
        _p("target_percent_solids", "Target solids", "%", 60.0, 1.0, 100.0,
           "The sump adds water to reach this; none when the pulp is already wetter."),),
        sump, "King Sec. 10.3", "Adds water only."),
    UnitType("screen", "Vibrating screen (Karra)", ("oversize", "undersize"), (
        _p("aperture_mm", "Aperture h", "mm", 16.0, 1.0, 250.0, "Opening of the screen cloth."),
        _p("wire_mm", "Wire diameter", "mm", 4.0, 0.1, 50.0, "Diameter of the wire of the cloth."),
        _p("angle_deg", "Deck angle", "deg", 15.0, 0.0, 45.0, "Slope of the deck from the horizontal."),
        _p("length_m", "Screen length", "m", 6.0, 0.5, 20.0, "Length of the deck."),
        _p("width_m", "Screen width", "m", 2.4, 0.3, 10.0, "Width of the deck."),
        _p("bulk_density", "Bulk density", "kg/m3", 1600.0, 300.0, 4000.0, "Bulk density of the feed."),
        _p("deck", "Deck (1 = top)", "-", 1, 1, 10, "Position of the deck from the top.", "int"),
        _p("wet", "Wet screening", "-", False, 0, 1, "Wet screening with sprays (factor E).", "bool")),
        screen_karra, "King Sec. 4.2, Eq. 4.30-4.48"),
    UnitType("cyclone_plitt", "Hydrocyclone (Plitt)", ("underflow", "overflow"), (
        _p("Dc", "Cyclone diameter Dc", "m", 0.38, 0.01, 3.0, "Inside diameter of the cylinder."),
        _p("Di", "Inlet diameter Di", "m", 0.100, 0.005, 1.5, "Diameter of the feed inlet."),
        _p("Do", "Vortex-finder diameter Do", "m", 0.152, 0.005, 1.5, "Diameter of the overflow pipe."),
        _p("Du", "Spigot diameter Du", "m", 0.076, 0.005, 1.0, "Diameter of the underflow outlet."),
        _p("h", "Height h", "m", 1.281, 0.05, 10.0, "Distance from the bottom of the vortex finder to the spigot."),
        _p("head_m", "Feed head H", "m", 3.81, 0.5, 100.0, "Feed head in m of slurry."),
        _p("n_cyclones", "Number of cyclones", "-", 3, 1, 100, "Cyclones in the battery; the feed divides equally.",
           "int"),
        _p("kS", "Calibration factor kS", "-", 2.0, 0.01, 10.0, "Multiplies the volume split S."),
        _p("kD", "Calibration factor kD", "-", 1.0, 0.01, 10.0, "Multiplies the cut size d50c."),
        _p("kL", "Calibration factor kL", "-", 0.362, 0.01, 10.0, "Multiplies the sharpness λ.")),
        cyclone_plitt, "King Sec. 4.4, Eq. 4.161-4.176", "Defaults: the three cyclones of King Example 10.2."),
    UnitType("cyclone_plitt_flow", "Hydrocyclone, Plitt, head from flow", ("underflow", "overflow"), (
        _p("Dc", "Cyclone diameter Dc", "m", 0.38, 0.01, 3.0, "Inside diameter of the cylinder."),
        _p("Di", "Inlet diameter Di", "m", 0.100, 0.005, 1.5, "Diameter of the feed inlet."),
        _p("Do", "Vortex-finder diameter Do", "m", 0.152, 0.005, 1.5, "Diameter of the overflow pipe."),
        _p("Du", "Spigot diameter Du", "m", 0.076, 0.005, 1.0, "Diameter of the underflow outlet."),
        _p("h", "Height h", "m", 1.281, 0.05, 10.0, "Distance from the bottom of the vortex finder to the spigot."),
        _p("n_cyclones", "Number of cyclones", "-", 3, 1, 100, "Cyclones in the battery; the feed divides equally.",
           "int"),
        _p("kS", "Calibration factor kS", "-", 2.0, 0.01, 10.0, "Multiplies the volume split S."),
        _p("kD", "Calibration factor kD", "-", 1.0, 0.01, 10.0, "Multiplies the cut size d50c."),
        _p("kL", "Calibration factor kL", "-", 0.362, 0.01, 10.0, "Multiplies the sharpness λ."),
        _p("kP", "Pressure calibration factor kP", "-", 1.0, 0.01, 10.0, "Multiplies Plitt's pressure drop.")),
        cyclone_plitt_flow, "King Sec. 4.4, Eq. 4.161-4.176; Plitt (1976) pressure equation",
        "The feed head comes from the cyclones' own feed with Plitt's (1976) pressure equation (CIM Bulletin "
        "69(776), as given on the SysCAD help page 'Cyclone'); kP calibrates it. Defaults: the cyclones of King "
        "Example 10.2."),
    UnitType("cyclone_simple", "Hydrocyclone (simple)", ("underflow", "overflow"), (
        _p("d50c_um", "Cut size d50c", "um", 243.7, 1.0, 10000.0, "Corrected cut size."),
        _p("si", "Sharpness index SI", "-", 0.1274, 0.01, 0.99, "d25/d75 of the corrected curve."),
        _p("bypass", "Bypass α", "-", 0.2532, 0.0, 0.99, "Fraction of the feed (and water) sent to the underflow."),
        _p("model", "Curve", "-", "rosin_rammler", 0, 0, "Shape of the corrected partition curve.", "choice",
           tuple(CURVES))),
        cyclone_simple, "King Eq. 4.146-4.160"),
    UnitType("jaw_crusher", "Jaw crusher", ("product",), (
        _p("oss_mm", "Open-side setting OSS", "mm", 100.0, 1.0, 500.0, "Widest gap at the bottom of the jaws."),
        _p("pt", "Product type PT", "-", 0.90, 0.05, 1.0, "King Table 5.3; 0.90 is an average ore."),
        _p("model", "Product model", "-", "king", 0, 0, "King's model (Eq. 5.35-5.39) or the simple one (Eq. 5.40).",
           "choice", tuple(JAW_MODELS))),
        crusher_jaw, "King Eq. 5.35-5.40"),
    UnitType("cone_crusher", "Cone crusher", ("product",), (
        _p("css_mm", "Closed-side setting CSS", "mm", 12.0, 1.0, 500.0,
           "Narrowest gap between the mantle and the bowl liner."),
        _p("alpha1", "α1", "-", 0.6, 0.1, 1.5, "d1 = α1 × CSS: smaller particles are not broken again."),
        _p("alpha2", "α2", "-", 2.0, 0.5, 6.0, "d2 = α2 × CSS + d*: larger particles are always broken again."),
        _p("n", "Exponent n", "-", 2.0, 0.5, 5.0, "Shape of the classification function."),
        _p("K", "K", "-", 0.3, 0.0, 1.0, "Weight of the first term of the breakage function."),
        _p("n1", "n1", "-", 0.5, 0.05, 5.0, "First exponent of the breakage function."),
        _p("n2", "n2", "-", 2.5, 0.1, 10.0, "Second exponent of the breakage function."),
        _p("d_star", "d*", "mm", 0.0, 0.0, 100.0, "Added to d2; typical 0 mm.")),
        crusher_cone, "King Eq. 5.46-5.53", "Defaults: the cone crusher reference case of Prompt 6."),
    UnitType("ball_mill", "Ball mill (Herbst-Fuerstenau)", ("discharge",), (
        _p("net_power_kw", "Net power P", "kW", 616.0, 0.0, 50000.0, "Net power drawn by the mill."),
        _p("S1E", "S1E", "t/kWh", 0.6, 0.0, 10.0, "Specific selection function at d1 = 1 mm."),
        _p("zeta1", "ζ1", "-", 0.8, -5.0, 5.0, "First shape constant of the selection function."),
        _p("zeta2", "ζ2", "-", -0.312, -5.0, 5.0, "Second shape constant of the selection function."),
        _p("K", "K", "-", 0.72, 0.0, 1.0, "Weight of the first term of the breakage function."),
        _p("n1", "n1", "-", 0.748, 0.05, 5.0, "First exponent of the breakage function."),
        _p("n2", "n2", "-", 3.7, 0.1, 10.0, "Second exponent of the breakage function."),
        _p("mixers", "Mixers in series", "-", 1, 1, 10, "Equal perfectly mixed mills in series.", "int")),
        ball_mill, "King Example 10.3 (UNCONFIRMED - not in our PDF)", "Defaults: the mill of King Fig. 10.12."),
    UnitType("dense_medium", "Dense-medium separator", ("floats", "sinks"), (
        _p("rho50", "Cut density ρ50", "t/m3", 1.50, 1.0, 5.0, "Density at which half of a particle type floats."),
        _p("form", "Curve form (King Table 7.1)", "-", 3, 1, 9,
           "; ".join(f"{k} = {v}" for k, v in FORMS.items()) + ".", "int"),
        _p("Ic", "Imperfection Ic", "-", 0.02, 0.001, 0.5, "Ic = EPM/ρ50 (King Eq. 7.8)."),
        _p("n", "Power n of form 9", "-", 2.0, 0.1, 10.0, "Used by curve form 9 only."),
        _p("alpha", "Short circuit to sinks α", "-", 0.0, 0.0, 1.0, "Fraction sent to sinks regardless (Eq. 7.6)."),
        _p("beta", "Short circuit to floats β", "-", 0.0, 0.0, 1.0, "Fraction sent to floats regardless (Eq. 7.6).")),
        dense_medium_separator, "King Sec. 7.2, Table 7.1, Eq. 7.6-7.8",
        "The partition acts on each particle type's density; the water splits like the solids."),
    UnitType("flotation_bank", "Flotation bank", ("concentrate", "tailing"), (
        _p("n_cells", "Number of cells", "-", 4, 1, 50, "Perfectly mixed cells in series.", "int"),
        _p("v_cell_m3", "Effective volume per cell", "m3", 20.0, 0.1, 1000.0, "Pulp volume of one cell."),
        _p("gamma", "Froth transmission γ", "-", 1.0, 0.01, 1.0, "Share of the floated particles the froth delivers."),
        _p("conc_solids_pct", "Concentrate solids", "%", 35.0, 1.0, 99.0, "Solids by mass in the concentrate."),
        _p("residence", "Residence time from", "-", "tailing", 0, 0,
           "The tailing flow (King Eq. 9.122-9.124) or the feed flow.", "choice", RESIDENCE_MODES)),
        flotation_bank_unit, "King Sec. 9.8, Eq. 9.122-9.131",
        "Each particle type needs props 'rate_classes'; give each rate class its own type in circuits."),
    UnitType("magnetic_drum", "Magnetic drum separator", ("magnetics", "middlings", "tailing"), (
        _p("R_m", "Drum radius R", "m", DRUM_REFERENCE["R_m"], 0.05, 3.0, "Radius of the drum."),
        _p("phi0_rad", "Pole pitch φ0", "rad", DRUM_REFERENCE["phi0_rad"], 0.01, 3.0,
           "Angle between neighbouring magnet poles."),
        _p("H0_A_m", "Field at the drum surface H0", "A/m", DRUM_REFERENCE["H0_A_m"], 1.0, 5.0e6,
           "Magnetic field strength at the surface of the drum."),
        _p("speed_rpm", "Drum speed", "rev/min", DRUM_REFERENCE["speed_rpm"], 0.0, 500.0, "Rotational speed."),
        _p("phi_T_deg", "Tailing splitter angle φT", "deg", DRUM_REFERENCE["phi_T_deg"], -90.0, 90.0,
           "Particles that leave the drum below this angle go to the tailing."),
        _p("kappa_mineral", "Volume susceptibility of the magnetic mineral κ", "-",
           DRUM_REFERENCE["kappa_mineral"], 0.0, 100.0,
           "Used for grade-class particle types (the grade is the mineral's volume fraction).")),
        magnetic_drum, "King Sec. 8.3, Eq. 8.42-8.47",
        "Types with props 'chi' use κ = density × chi; grade-class types use the mineral κ; others are "
        "non-magnetic. Defaults: the drum reference case of Prompt 19."),
    UnitType("jig", "Jig", ("light", "heavy"), (
        _p("alpha", "Stratification constant α", "m3/kg", FIG_7_7["alpha"], 0.0001, 1.0,
           "About 0.001 for a poor and 0.5 for a very sharp stratification."),
        _p("cut_height", "Cut height hs", "-", FIG_7_7["cut_height"], 0.0, 1.0,
           "Relative height of the splitter (0 = bottom, 1 = top); the bed above goes to the light product."),
        _p("delta", "Half-width of the mixed zone δ", "-", FIG_7_7["delta"], 0.0, 0.5,
           "Half of the mixed zone around the cut goes to each product."),
        _p("continuous", "Continuous jig (velocity profile)", "-", False, 0, 1,
           "Weight the bed by the flow velocity v(h) = κh + (1 − κ)h².", "bool"),
        _p("kappa", "Velocity profile constant κ", "-", 0.5, 0.0, 1.0,
           "Shape of the velocity profile of a continuous jig (1 = linear).")),
        jig, "King Sec. 7.3, Eq. 7.24-7.27, 7.41-7.51",
        "Each particle type is a density component, Cf from its volume in the whole feed. The model is for "
        "one particle size: size effects are not modelled. Defaults: King Fig. 7.7."),
    UnitType("spiral", "Spiral concentrator", ("concentrate", "tailing"), _gravity_params(NO_SIZE_EFFECT),
             gravity_concentrator, GRAVITY_REF,
             "A density partition on each particle type; heavy types go to the concentrate. King Table 7.5 gives "
             "no constants for spirals, so the cut density is the same in every size class unless you choose a "
             "separator of Table 7.5. Defaults: the dense-medium separator's; set ρ50 and Ic from test data."),
    UnitType("shaking_table", "Shaking table", ("concentrate", "tailing"), _gravity_params("shaking table"),
             gravity_concentrator, GRAVITY_REF,
             "A density partition on each particle type; heavy types go to the concentrate. The cut density "
             "rises for fine particles with the shaking-table constants of King Table 7.5 (Eq. 7.53-7.54). "
             "Defaults: the dense-medium separator's; set ρ50 and Ic from test data."),
    UnitType("thickener", "Thickener", ("underflow", "overflow"), (
        _p("underflow_solids_pct", "Underflow solids", "%", 50.0, 1.0, 99.0,
           "All the solids leave in the underflow at this solids content."),),
        thickener, "King Sec. 6.1", "All solids to the underflow; the remaining water to the overflow."),
    UnitType("separator_by_type", "Separator by type", ("first", "second"), (
        _p("recoveries", "Recovery to the first product by type", "-", {}, 0.0, 1.0,
           "Particle type name and its recovery (0 to 1) to the first product.", "by_type"),
        _p("other_recovery", "Recovery of other types", "-", 0.5, 0.0, 1.0, "Recovery of the types not named."),
        _p("water_to_first", "Water to the first product", "-", 0.5, 0.0, 1.0, "Share of the water.")),
        separator_by_type, "BeneSim", "For anything not modelled yet."),
    UnitType("pass_through", "Pass-through (stand-in)", ("product",), (), identity, "BeneSim",
             "Returns its feed unchanged, e.g. a stand-in for a mill in a structure study."),
)
LIBRARY: dict[str, UnitType] = {u.key: u for u in _UNITS}


def unit_type(key: str) -> UnitType:
    """The unit type called `key`; ValueError naming the choices otherwise."""
    if key not in LIBRARY:
        raise ValueError(f"Unknown unit type '{key}'; choose one of {', '.join(LIBRARY)}.")
    return LIBRARY[key]


def _checked(p: Param, value: Any) -> Any:
    """`value` as the type of `p`, inside its range; ValueError naming the parameter otherwise."""
    if p.kind == "bool":
        if not isinstance(value, (bool, int, float, np.bool_)):
            raise ValueError(f"{p.label} must be on or off; got {value!r}.")
        return bool(value)
    if p.kind == "choice":
        if value not in p.options:
            raise ValueError(f"{p.label} must be one of {', '.join(p.options)}; got {value!r}.")
        return value
    if p.kind == "by_type":
        if not isinstance(value, Mapping):
            raise ValueError(f"{p.label} must be a table of particle type names and values.")
        return {str(k): _checked(Param(p.name, f"{p.label} of '{k}'", p.unit, 0.0, p.low, p.high, p.help), v)
                for k, v in value.items()}
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{p.label} ({p.unit}) must be a number; got {value!r}.") from None
    if not (math.isfinite(number) and p.low <= number <= p.high):
        raise ValueError(f"{p.label} ({p.unit}) must lie between {p.low:g} and {p.high:g}; got {value!r}.")
    if p.kind == "int":
        if number != int(number):
            raise ValueError(f"{p.label} must be a whole number; got {value!r}.")
        return int(number)
    return number


def checked_params(key: str, params: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The parameters of unit type `key`: its defaults with `params` put over them, each
    checked against its range and kind. ValueError for an unknown name or a bad value."""
    t = unit_type(key)
    values = dict(t.defaults)
    for name, value in (params or {}).items():
        values[name] = value
        t.param(name)
    return {p.name: _checked(p, values[p.name]) for p in t.params}
