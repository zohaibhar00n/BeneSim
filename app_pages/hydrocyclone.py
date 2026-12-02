"""Hydrocyclone: cut size, sharpness and water split with the Plitt model or a given
partition curve, King (2012) Sec. 4.6."""

import time
from typing import Any, NamedTuple

import numpy as np
import pandas as pd
import streamlit as st

from models.cyclone import (CURVES, WATER_KG_M3, actual_partition, calibrate_kP, cyclone_plitt, cyclone_plitt_flow,
                            cyclone_simple, head_from_pressure, plitt_head_m)
from models.stream import Stream
from models.validity import Finding, Limits, check_unit
from ui.calibration import factor_choice
from ui import motion
from ui.charts import cyclone_animation, line_chart, partition_chart, show_chart, size_curve_chart
from ui.diagrams import cyclone_drawing
from ui.equations import show_equations, values_table
from ui.format import fmt, fmt_pct, fmt_table, unit_symbol
from ui.inputs import book_feeds, feed_editor, feed_example_values
from ui.layout import (Kpi, check_panel, empty_state, example_badge, example_button, kpi_row, page_actions,
                       page_header, result_tabs, section, settings_panel, show_error, status_footer,
                       validity_messages)
from ui.state import page_key
from ui.validity import UNIT_FIELDS, limits_settings

PAGE = "hydrocyclone"
TITLE = "Hydrocyclone"
PURPOSE = "Cut size, sharpness and water split of a hydrocyclone battery"
KING_REF = "King Sec. 4.6, Eq. 4.145-4.176"
FEED = page_key(PAGE, "feed")
BOOK_FEED = "King Fig. 10.8"
CHECK_IDS = ["EX-4.5", "EX-10.2"]
MODES = {"plitt": "Plitt model", "simple": "Simple (given curve)"}
HEAD_MODES = {"head": "Head (m)", "pressure": "Pressure (kPa)"}
HEAD_SOURCES = {"fixed": "Fixed", "flow": "From flow (Plitt 1976)"}
WHAT_IF_SPIGOTS = np.linspace(0.1, 0.98, 45)  # multiples of the vortex-finder diameter Do
ANIMATION_FRAMES = 8  # animated chart: spigot diameters
TYPE_ROLES = ("product1", "product3", "feed", "product2")
STREAMS = {"Feed": "feed", "Underflow": "product1", "Overflow": "product2"}


def key(name: str) -> str:
    """Widget key on this page."""
    return page_key(PAGE, name)


class Field(NamedTuple):
    """A number input: label with unit, min, max, step, format and help text."""

    label: str
    low: float
    high: float
    step: float
    format: str
    help: str


FIELDS: dict[str, Field] = {
    "Dc": Field("Cyclone diameter Dc (m)", 0.01, 3.0, 0.01, "%.3f",
                "Inside diameter of the cylindrical section."),
    "Di": Field("Inlet diameter Di (m)", 0.005, 1.5, 0.005, "%.3f", "Diameter of the feed inlet."),
    "Do": Field("Vortex-finder diameter Do (m)", 0.005, 1.5, 0.005, "%.3f",
                "Diameter of the vortex finder, the overflow pipe."),
    "Du": Field("Spigot diameter Du (m)", 0.005, 1.0, 0.005, "%.3f",
                "Diameter of the spigot, the underflow opening; it must be smaller than Do."),
    "h": Field("Height h (m)", 0.05, 10.0, 0.01, "%.3f",
               "Distance from the bottom of the vortex finder to the spigot."),
    "head": Field("Feed head H (m)", 0.5, 100.0, 0.1, "%.2f", "Feed head in m of slurry."),
    "pressure": Field("Feed pressure (kPa)", 5.0, 1000.0, 5.0, "%.1f",
                      "Feed pressure; head H = pressure/(pulp density × g), with the feed's pulp density."),
    "kS": Field("Calibration factor kS (-)", 0.01, 10.0, 0.01, "%.3f", "Multiplies the volume split S."),
    "kD": Field("Calibration factor kD (-)", 0.01, 10.0, 0.01, "%.3f", "Multiplies the cut size d50c."),
    "kL": Field("Calibration factor kL (-)", 0.01, 10.0, 0.01, "%.3f", "Multiplies the sharpness λ."),
    "kP": Field("Pressure calibration factor kP (-)", 0.01, 10.0, 0.01, "%.4f",
                "Multiplies Plitt's (1976) pressure drop; 1.0 is Plitt's equation."),
    "measured_head": Field("Measured feed head (m)", 0.1, 100.0, 0.1, "%.2f",
                           "The feed head measured on the plant, in m of slurry."),
    "d50c": Field("Cut size d50c (um)", 1.0, 10000.0, 1.0, "%.2f",
                  "Corrected cut size: the size with an equal chance of going to underflow and overflow "
                  "after the bypass is removed."),
    "si": Field("Sharpness index SI (-)", 0.05, 0.99, 0.01, "%.4f",
                "SI = d25/d75, between 0 and 1 (1 = a perfect cut). The exponential sum needs SI "
                "above 1/9."),
    "bypass": Field("Bypass to underflow (%)", 0.0, 95.0, 0.5, "%.2f",
                    "Share of the feed that goes to the underflow unclassified, with the same share "
                    "of the water."),
}
# King Example 10.2 (Plitt, Fig. 10.9). The simple mode starts on the curve that the Plitt
# model gives for it (d50c, SI and Rf to four figures), so both modes give the same products.
EXAMPLE = {"mode": "plitt", "Dc": 0.38, "Di": 0.100, "Do": 0.152, "Du": 0.076, "h": 1.281,
           "n_cyclones": 3, "head_mode": "head", "head": 3.81, "pressure": 70.0, "kS": 2.0, "kD": 1.0,
           "kL": 0.362, "curve": "rosin_rammler", "d50c": 243.7, "si": 0.1274, "bypass": 25.32,
           "head_source": "fixed", "kP": 1.0, "measured_head": 3.81}
DIMENSIONS = ("Dc", "Di", "Do", "Du", "h")
FACTORS = ("kS", "kD", "kL")

TEX = {
    "feed": r"\phi = \frac{\text{solids volume}}{\text{slurry volume}}, \qquad"
            r" Q = \frac{\text{slurry volume flow}}{\text{number of cyclones}}",
    "s": r"S = k_S\,\frac{3.79\,(D_u/D_o)^{3.31}\,(D_u^2 + D_o^2)^{0.36}\,h^{0.54}\,e^{0.54\phi}}"
         r"{D_c^{1.11}\,H^{0.24}}, \qquad R_v = \frac{S}{S + 1}",
    "d50c": r"d_{50c} = k_D\,\frac{2.69\times10^{3}\,D_c^{0.46}\,D_i^{0.6}\,D_o^{1.21}\,e^{6.3\phi}}"
            r"{D_u^{0.71}\,h^{0.38}\,Q^{0.45}\,(\rho_s - \rho_f)^{0.5}}",
    "lam": r"\lambda = k_L\,2.96\left(\frac{D_c^2\,h}{Q}\right)^{0.15} e^{-1.58 R_v}",
    "e_i": r"e_{ij} = 1 - \exp\left[-0.693\left(\frac{d_{p,i}}{d_{50c,j}}\right)^{\lambda}\right]",
    "rf": r"R_f = \frac{R_v - \phi \sum_{i,j} e_{ij}\,p_{ij}\,\rho_{mean}/\rho_j}"
          r"{1 - \phi \sum_{i,j} e_{ij}\,p_{ij}\,\rho_{mean}/\rho_j}",
    "c_plitt": r"c_{ij} = R_f + (1 - R_f)\,e_{ij}",
    "pressure": r"\Delta P = k_P\,\frac{1.88\,Q^{1.78}\,e^{0.0055\,C_v}}"
                r"{D_c^{0.37}\,D_i^{0.94}\,h^{0.28}\,(D_u^2 + D_o^2)^{0.87}},"
                r" \qquad H = \frac{\Delta P}{\rho_{pulp}\,g}",
    "c_simple": r"c = \alpha + (1 - \alpha)\,e(x), \qquad x = \frac{d_p}{d_{50c}}, \qquad"
                r" \text{water to underflow} = \alpha",
    "rosin_rammler": r"e = 1 - \exp\left(-0.693\,x^{\lambda}\right), \qquad \lambda = \frac{-1.572}{\ln SI}",
    "logistic": r"e = \frac{1}{1 + x^{-\lambda}}, \qquad \lambda = \frac{-2.1972}{\ln SI}",
    "expsum": r"e = \frac{e^{\lambda x} - 1}{e^{\lambda x} + e^{\lambda} - 2}, \qquad"
              r" SI = \frac{\ln\left((e^{\lambda} + 2)/3\right)}{\ln\left(3e^{\lambda} - 2\right)}",
}
NOTES = """
- **Model (King Sec. 4.6, Eq. 4.145-4.176):** c(dp) is the fraction of the feed of size dp
  that goes to the **underflow** (the coarse product). The actual curve is
  c = α + (1 − α)·e(x), with x = dp/d50c, the corrected curve e(x) and α the bypass to the
  underflow.
- **Partition functions (Eq. 4.146-4.160):** Rosin-Rammler e = 1 − exp(−0.693·x^λ) with
  λ = −1.572/ln SI; logistic e = 1/(1 + x^−λ) with λ = −2.1972/ln SI; exponential sum
  e = (exp(λx) − 1)/(exp(λx) + exp(λ) − 2) with SI = ln((exp λ + 2)/3)/ln(3·exp λ − 2), solved
  for λ. The sharpness index SI = d25/d75 lies between 0 and 1 (1 = a perfect cut).
  The book shortens 0.693 (ln 2), 1.572 (ln(ln 4/ln(4/3)) = 1.5725) and 2.1972 (2·ln 3);
  BeneSim uses the full values, so e = 0.5 at x = 1 and d25/d75 = SI exactly.
- **Particle density (Eq. 4.145):** d50c is proportional to (ρs − ρf)^−m, with m = 0.5 in
  the Stokes regime and up to 1.0 in turbulent flow.
- **Plitt model (Eq. 4.161-4.172):** in SI units (lengths in m, Q in m³/s, densities in
  kg/m³, the head H in m of slurry; d50c in µm). The steps are S, Rv, λ, d50c, e, Rf, c and
  the products; nothing is iterated. Q is the feed to one cyclone; φ is the volume fraction
  of solids in the feed; kS, kD and kL are calibration factors (default 1.0). Eq. 4.170 of
  the book is not used: it disagrees with Eq. 4.155 and 4.169.
- **Feed head from the flow (Plitt 1976):** King's model takes the head H as an input (3.81 m in Example
  10.2). With **Feed head: From flow**, H comes from Plitt's pressure equation (L.R. Plitt, "A mathematical
  model of the hydrocyclone classifier", CIM Bulletin 69(776), 1976, as given on the SysCAD help page
  "Cyclone"): ΔP = kP·1.88·Q^1.78·exp(0.0055·Cv)/(Dc^0.37·Di^0.94·h^0.28·(Du² + Do²)^0.87), with ΔP in kPa, Q
  in L/min per cyclone, Dc, Di, Do, Du and h in cm and Cv the feed solids in % by volume, for free discharge
  of both products; H = ΔP/(ρpulp·g) in m of slurry. kP is a calibration factor (default 1.0); **Calibrate kP
  from a measured head** gives kP = measured head / head with kP = 1.
- **Validity messages:** an underflow above 64 % solids by volume is shown in red (physics: random close
  packing of equal spheres is about 0.64 by volume), above 55 % as a warning (engineering judgement -
  adjustable), and a fixed head that differs by more than 25 % from the head Plitt's pressure equation needs
  for this feed as a note (published equation, Plitt 1976).
- **Several particle types (Eq. 4.175-4.176):** φ uses the total solids volume; each type
  gets its own d50c from its density, and the sum in Rf weights each type by ρmean/ρj.
- **Simple mode:** the given curve applies to every particle type alike, and the water
  splits like the bypass (fraction α to the underflow).
- **Calibration from a survey:** after **Use calibrated cyclone** on the Mass balance page, the
  Model section offers **Calibrated from survey**: kS, kD and kL found there (King Sec. 10.2:
  models show trends until they are calibrated against plant data).
- **Limits:** Du must be smaller than Do, and Di, Do and Du smaller than Dc. Rf must lie
  between 0 and 1; otherwise the underflow volume cannot carry the solids classified to it.
- **Book example:** King Example 10.2, three cyclones fed 417.96 t/h of solids at 66.9 %
  solids with the feed of Fig. 10.8 (Dc 0.38, Di 0.100, Do 0.152, Du 0.076, h 1.281 m, head
  3.81 m; kS 2.0, kD 1.0, kL 0.362, Fig. 10.9). The book does not give the ore density;
  BeneSim assumes 3,500 kg/m³. The book (Fig. 10.7) gives an underflow of 254.8 t/h at
  82.9 % solids and an overflow of 163.2 t/h at 51.4 %.
"""


class Inputs(NamedTuple):
    """The settings: feed, mode, Plitt dimensions (m), head, factors and the simple curve."""

    feed: Stream | None
    plitt: bool
    dims: dict[str, float]
    n_cyclones: int
    head_mode: str
    head_m: float
    pressure_kpa: float
    factors: dict[str, float]
    curve: str
    d50c_um: float
    si: float
    bypass: float
    head_source: str = "fixed"
    kP: float = 1.0
    limits: Limits = Limits()

    @property
    def from_flow(self) -> bool:
        """True when the Plitt model takes its feed head from the flow (Plitt 1976 pressure equation)."""
        return self.plitt and self.head_source == "flow"

    def head(self) -> float:
        """Feed head in m of slurry: as given, from the pressure and the feed's pulp density, or from
        the flow with Plitt's pressure equation."""
        if self.from_flow:
            return plitt_head_m(self.feed, *self.dims.values(), self.n_cyclones, self.kP)
        if self.head_mode == "head":
            return self.head_m
        return head_from_pressure(self.pressure_kpa, self.feed.pulp_density_t_m3)

    def run(self, du_m: float | None = None) -> tuple[Stream, Stream, dict[str, Any]]:
        """The cyclone of these settings (Plitt: or with another spigot diameter Du in m)."""
        if not self.plitt:
            return cyclone_simple(self.feed, self.d50c_um, self.si, self.bypass, self.curve)
        dims = {**self.dims, "Du": du_m or self.dims["Du"]}
        if self.from_flow:
            return cyclone_plitt_flow(self.feed, dims["Dc"], dims["Di"], dims["Do"], dims["Du"], dims["h"],
                                      self.n_cyclones, **self.factors, kP=self.kP)
        return cyclone_plitt(self.feed, dims["Dc"], dims["Di"], dims["Do"], dims["Du"], dims["h"],
                             self.head(), self.n_cyclones, **self.factors)


def example_values() -> dict[str, Any]:
    """Widget values of King Example 10.2; the simple mode gets the curve Plitt gives for it."""
    return {**{key(name): value for name, value in EXAMPLE.items()},
            **feed_example_values(FEED, book_feeds()[BOOK_FEED])}


def number(name: str) -> None:
    """Draw the number input `name` of FIELDS."""
    f = FIELDS[name]
    st.number_input(unit_symbol(f.label), f.low, f.high, step=f.step, format=f.format, key=key(name),
                    help=f.help)


def set_kP(value: float) -> None:
    """Button callback: use the kP calibrated from a measured head."""
    st.session_state[key("kP")] = min(max(value, FIELDS["kP"].low), FIELDS["kP"].high)
    st.toast(f"kP set to {fmt(value)}", icon=":material/tune:")


def kp_helper(feed: Stream | None) -> None:
    """"Calibrate kP from a measured head": kP = measured head / head with kP = 1, and a button to use it."""
    with st.expander("Calibrate kP from a measured head", icon=":material/tune:"):
        number("measured_head")
        if feed is None:
            return
        dims = [float(st.session_state[key(name)]) for name in DIMENSIONS]
        try:
            value = calibrate_kP(float(st.session_state[key("measured_head")]), feed, *dims,
                                 int(st.session_state[key("n_cyclones")]))
        except ValueError as exc:
            show_error(exc)
            return
        st.caption(f"kP for this measured head and feed: {fmt(value)}")
        st.button("Use this kP", key=key("use_kP"), icon=":material/check:", on_click=set_kP, args=(value,),
                  help="Put this kP into the input above.")


def plitt_settings(feed: Stream | None = None) -> dict[str, float] | None:
    """Equipment, operating conditions and calibration factors of the Plitt model; returns the
    factors calibrated from a survey when they are chosen, else None."""
    with section("Equipment", ":material/cyclone:"):
        for name in DIMENSIONS:
            number(name)
        st.number_input("Number of cyclones (-)", 1, 200, step=1, key=key("n_cyclones"),
                        help="Cyclones in the battery; the feed divides equally between them.")
    with section("Operating conditions", ":material/settings:"):
        source = st.segmented_control("Feed head", list(HEAD_SOURCES), format_func=HEAD_SOURCES.get, required=True,
                                      key=key("head_source"),
                                      help="Fixed: the head or pressure you give (King). From flow: the head Plitt's "
                                           "(1976) pressure equation needs for this feed.")
        if source == "flow":
            number("kP")
            kp_helper(feed)
        else:
            head_mode = st.segmented_control("Feed head given as", list(HEAD_MODES), format_func=HEAD_MODES.get,
                                             required=True, key=key("head_mode"),
                                             help="The head in m of slurry, or the feed pressure in kPa.")
            number(head_mode)
    with section("Model", ":material/tune:"):
        calibrated = factor_choice(key("factor_source"))
        if calibrated is None:
            for name in FACTORS:
                number(name)
    return calibrated


def simple_settings() -> None:
    """Curve shape, cut size, sharpness and bypass of the simple mode."""
    with section("Model", ":material/tune:"):
        st.selectbox("Curve shape", list(CURVES), format_func=lambda c: CURVES[c].name, key=key("curve"),
                     help="Form of the corrected partition curve e(x).")
        for name in ("d50c", "si", "bypass"):
            number(name)


def read_inputs(feed: Stream | None) -> Inputs:
    """The settings of both modes, read from the session (the hidden mode's are kept)."""
    s = {name: st.session_state[key(name)] for name in EXAMPLE}
    return Inputs(feed, s["mode"] == "plitt", {n: float(s[n]) for n in DIMENSIONS}, int(s["n_cyclones"]),
                  s["head_mode"], float(s["head"]), float(s["pressure"]), {n: float(s[n]) for n in FACTORS},
                  s["curve"], float(s["d50c"]), float(s["si"]), float(s["bypass"]) / 100.0, s["head_source"],
                  float(s["kP"]))


def settings() -> Inputs:
    """The settings panel: book example, mode, feed, then the inputs of the chosen mode."""
    example = example_values()
    for name, value in example.items():
        if not name.startswith(FEED):  # the feed editor starts itself (stored feed first)
            st.session_state.setdefault(name, value)
    for name in EXAMPLE:  # keep the values of inputs that the other mode hides
        st.session_state[key(name)] = st.session_state[key(name)]
    example_button(key("example"), example)
    mode = st.segmented_control("Model", list(MODES), format_func=MODES.get, required=True, key=key("mode"),
                                help="Plitt: from the cyclone's size and feed head (Eq. 4.161-4.172). "
                                     "Simple: from a given cut size, sharpness and bypass.")
    feed = feed_editor(FEED, book_feeds()[BOOK_FEED], prefer_stored=True)
    calibrated = None
    if mode == "plitt":
        calibrated = plitt_settings(feed)
    else:
        simple_settings()
    inp = read_inputs(feed)._replace(limits=limits_settings(PAGE, UNIT_FIELDS))
    return inp._replace(factors=calibrated) if calibrated else inp


def suffix(feed: Stream, j: int) -> str:
    """", <type name>" when the feed carries several particle types, else ""."""
    return f", {feed.type_names[j]}" if len(feed.types) > 1 else ""


def stream_passing(stream: Stream) -> np.ndarray:
    """% passing at each mesh; empty (NaN) for a stream without solids."""
    return stream.passing if stream.solids_tph > 0 else np.full(stream.grid.n, np.nan)


def partition_curves(feed: Stream, r: dict[str, Any]) -> dict:
    """Chart 1: actual (c) and corrected (e) partition to underflow against size, d50c marked."""
    d50c = r["d50c_types"]
    sizes = np.geomspace(min(feed.grid.rep.min(), d50c.min() / 10.0),
                         max(feed.grid.meshes[0], d50c.max() * 10.0), 161)
    curves, points = {}, {}
    for j, cut in enumerate(d50c):
        e = CURVES[r["model"]].efficiency(sizes / cut, r["lam"])
        role = TYPE_ROLES[j % len(TYPE_ROLES)]
        curves[f"Actual c{suffix(feed, j)}"] = {"y": 100.0 * actual_partition(e, r["bypass"]), "role": role}
        curves[f"Corrected e{suffix(feed, j)}"] = {"y": 100.0 * e, "role": role, "dash": True}
        points[f"Cut size d50c{suffix(feed, j)}"] = {"x": [cut], "y": [50.0], "role": "extra"}
    fig, data = partition_chart(sizes, curves, points,
                                title="Partition curves: share of each size that goes to the underflow")
    show_chart(fig, data, key=key("chart_partition"))
    return data


def size_curves(streams: dict[str, Stream]) -> dict:
    """Chart 2: feed, underflow and overflow % passing against size."""
    curves = {name: {"x": s.grid.meshes, "y": stream_passing(s), "role": STREAMS[name]}
              for name, s in streams.items()}
    fig, data = size_curve_chart(curves, title="Size distributions of the feed and products")
    show_chart(fig, data, key=key("chart_sizes"))
    return data


def what_if(inp: Inputs) -> pd.DataFrame:
    """d50c and water to underflow for spigot diameters from 0.1 to 0.98 times Do; a spigot
    for which the model has no answer (Rf outside 0 to 1) is left empty."""
    rows = []
    for du in WHAT_IF_SPIGOTS * inp.dims["Do"]:
        try:
            _, _, r = inp.run(du)
            values = (r["d50c"], 100.0 * r["Rf"])
        except ValueError:
            values = (np.nan, np.nan)
        rows.append({"Spigot diameter Du (m)": du, "d50c (um)": values[0],
                     "Water to underflow (%)": values[1]})
    return pd.DataFrame(rows)


def what_if_charts(inp: Inputs, r: dict[str, Any], table: pd.DataFrame) -> list[dict]:
    """Chart 3: d50c and water to underflow against the spigot diameter, this cyclone marked."""
    charts = []
    for name, column, value in (("d50c", "d50c (um)", r["d50c"]),
                                ("water to underflow", "Water to underflow (%)", 100.0 * r["Rf"])):
        series = {"Plitt model": {"y": table[column], "role": "product1"},
                  "This cyclone": {"x": [inp.dims["Du"]], "y": [value], "role": "extra", "markers": True}}
        fig, data = line_chart(table.iloc[:, 0], series, table.columns[0], column,
                               title=f"What if: {name} against spigot diameter")
        show_chart(fig, data, key=key(f"chart_{name.split()[0]}"))
        charts.append(data)
    return charts


def spigot_animation(inp: Inputs, spigots: pd.DataFrame) -> None:
    """Animated chart: the partition and product size curves for 8 spigot diameters evenly spread over
    the what-if spigots that have an answer, each frame one Plitt run (a spigot without an answer, Rf
    outside 0 to 1, is left out)."""
    valid = spigots.loc[spigots["d50c (um)"].notna(), "Spigot diameter Du (m)"]
    if len(valid) < 2:
        return
    runs = []
    for du in np.linspace(valid.min(), valid.max(), ANIMATION_FRAMES):
        try:
            runs.append((float(du), *inp.run(float(du))))
        except ValueError:
            continue
    if len(runs) < 2:
        return
    fig, data = cyclone_animation(inp.feed, runs, STREAMS)
    show_chart(fig, data, key=key("chart_animation"))
    st.caption("Press Play: each frame is the Plitt model with another spigot diameter; the partition "
               "curve is that of the first particle type at the size classes.")


def drawing(inp: Inputs) -> dict:
    """Chart 4: the cyclone in side section, to scale."""
    fig, data = cyclone_drawing(**inp.dims)
    show_chart(fig, data, key=key("chart_drawing"))
    st.caption("To scale for Dc, Di, Do, Du and h. The cylinder length and the vortex-finder length "
               "are not model inputs: the cylinder is drawn one Dc long (at most half the height) and "
               "the vortex finder reaching Di below the roof.")
    return data


def class_table(streams: dict[str, Stream], r: dict[str, Any]) -> pd.DataFrame:
    """One row per size class: sizes, e and c of each type, flows and % passing."""
    feed = streams["Feed"]
    table = pd.DataFrame({"Mesh (um)": feed.grid.meshes, "Representative size (um)": feed.grid.rep})
    for j in range(len(feed.types)):
        table[f"Corrected e{suffix(feed, j)} (%)"] = 100.0 * r["e"][:, j]
        table[f"To underflow c{suffix(feed, j)} (%)"] = 100.0 * r["c"][:, j]
    for name, stream in streams.items():
        table[f"{name} (t/h)"] = stream.class_tph
    for name, stream in streams.items():
        table[f"{name} passing (%)"] = stream_passing(stream)
    return table


def stream_table(streams: dict[str, Stream]) -> pd.DataFrame:
    """Solids, water, % solids, pulp volume and pulp density of the feed and both products."""
    has_solids = [s.solids_tph > 0 for s in streams.values()]
    return pd.DataFrame({
        "Stream": list(streams),
        "Solids (t/h)": [s.solids_tph for s in streams.values()],
        "Water (t/h)": [s.water_tph for s in streams.values()],
        "Solids by mass (%)": [s.percent_solids if s.solids_tph + s.water_tph > 0 else np.nan
                               for s in streams.values()],
        "Pulp volume (m3/h)": [s.volume_flow_m3_h for s in streams.values()],
        "Pulp density (t/m3)": [s.pulp_density_t_m3 if solid else np.nan
                                for s, solid in zip(streams.values(), has_solids)]})


def type_table(feed: Stream, r: dict[str, Any]) -> pd.DataFrame:
    """Density and cut size of each particle type."""
    return pd.DataFrame({"Type": feed.type_names, "Density (t/m3)": [t.density_t_m3 for t in feed.types],
                         "d50c (um)": r["d50c_types"]})


def result_rows(inp: Inputs, streams: dict[str, Stream], r: dict[str, Any]) -> list[tuple]:
    """The cyclone's results, for the table, the report and Excel."""
    feed = streams["Feed"]
    rows = [(f"Cut size d50c{suffix(feed, j)}", cut, "um") for j, cut in enumerate(r["d50c_types"])]
    rows += [("Sharpness lambda", r["lam"], ""), ("Sharpness index SI", r["SI"], ""),
             ("Water to underflow", 100.0 * r["water_to_underflow"], "%")]
    if "pressure_kpa" in r:
        rows.append(("Feed pressure (Plitt 1976)", r["pressure_kpa"], "kPa"))
    if inp.plitt:
        rows += [("Feed head H", inp.head(), "m"), ("Solids volume fraction phi", r["phi"], ""),
                 ("Feed to one cyclone Q", 3600.0 * r["Q"], "m3/h"), ("Volume split S", r["S"], ""),
                 ("Slurry volume to underflow Rv", r["Rv"], ""), ("Water to underflow Rf", r["Rf"], "")]
    for name in ("Underflow", "Overflow"):
        stream = streams[name]
        rows += [(f"{name} solids", stream.solids_tph, "t/h"), (f"{name} water", stream.water_tph, "t/h"),
                 (f"{name} solids by mass", stream.percent_solids, "%")]
    return rows


def input_rows(inp: Inputs) -> list[tuple]:
    """The settings, for the report and Excel."""
    rows = [("Feed source", st.session_state.get(page_key(FEED, "source"), ""), ""),
            ("Feed solids", inp.feed.solids_tph, "t/h"),
            ("Feed solids by mass", inp.feed.percent_solids, "%"),
            ("Model", MODES["plitt" if inp.plitt else "simple"], "")]
    if not inp.plitt:
        return rows + [("Curve shape", CURVES[inp.curve].name, ""), ("Cut size d50c", inp.d50c_um, "um"),
                       ("Sharpness index SI", inp.si, ""), ("Bypass to underflow", 100.0 * inp.bypass, "%")]
    rows += [(FIELDS[name].label.rsplit(" (", 1)[0], value, "m") for name, value in inp.dims.items()]
    rows.append(("Number of cyclones", inp.n_cyclones, ""))
    if inp.from_flow:
        rows += [("Feed head", HEAD_SOURCES["flow"], ""), ("Pressure calibration factor kP", inp.kP, "")]
    elif inp.head_mode == "pressure":
        rows.append(("Feed pressure", inp.pressure_kpa, "kPa"))
    if not inp.from_flow:
        rows.append(("Feed head H", inp.head(), "m"))
    return rows + [(f"Calibration factor {name}", value, "") for name, value in inp.factors.items()]


def plitt_equations(inp: Inputs, streams: dict[str, Stream], r: dict[str, Any]) -> list[dict]:
    """Each step of the Plitt model with its numbers, in SI units."""
    feed = streams["Feed"]
    density = {f"ρs{suffix(feed, j)}": (1000.0 * t.density_t_m3, "kg/m3") for j, t in enumerate(feed.types)}
    cuts = {f"d50c{suffix(feed, j)}": (cut, "um") for j, cut in enumerate(r["d50c_types"])}
    pressure = [{"label": "Feed head from the flow (Plitt 1976 pressure equation, SysCAD help page 'Cyclone')",
                 "latex": TEX["pressure"],
                 "values": {"Q": (3600.0 * r["Q"], "m3/h"), "Cv": (100.0 * r["phi"], "%"), "kP": inp.kP,
                            "ΔP": (r["pressure_kpa"], "kPa"), "ρpulp": (feed.pulp_density_t_m3, "t/m3"),
                            "H": (r["head_m"], "m")}}] if "pressure_kpa" in r else []
    return [*pressure,
        {"label": "Feed to one cyclone", "latex": TEX["feed"],
         "values": {"φ": r["phi"], "Q": (r["Q"], "m3/s"), "Number of cyclones": inp.n_cyclones}},
        {"label": "Volume split (King Eq. 4.161-4.162)", "latex": TEX["s"],
         "values": {**{name: (value, "m") for name, value in inp.dims.items()}, "H": (inp.head(), "m"),
                    "kS": inp.factors["kS"], "S": r["S"], "Rv": r["Rv"]}},
        {"label": "Corrected cut size (King Eq. 4.168)", "latex": TEX["d50c"],
         "values": {**density, "ρf": (WATER_KG_M3, "kg/m3"), "kD": inp.factors["kD"], **cuts}},
        {"label": "Sharpness (King Eq. 4.169)", "latex": TEX["lam"],
         "values": {"kL": inp.factors["kL"], "λ": r["lam"], "SI = d25/d75": r["SI"]}},
        {"label": "Corrected partition of each size class and type", "latex": TEX["e_i"],
         "values": {"Σ e·p·ρmean/ρj": r["E"]}},
        {"label": "Water to underflow (King Eq. 4.167, Eq. 4.175-4.176)", "latex": TEX["rf"],
         "values": {"Rf": r["Rf"]}},
        {"label": "Actual partition to underflow", "latex": TEX["c_plitt"],
         "values": {"Underflow": (streams["Underflow"].solids_tph, "t/h"),
                    "Overflow": (streams["Overflow"].solids_tph, "t/h")}},
    ]


def simple_equations(inp: Inputs, streams: dict[str, Stream], r: dict[str, Any]) -> list[dict]:
    """The given curve and the actual partition, with their numbers."""
    return [
        {"label": f"Corrected partition, {CURVES[inp.curve].name} (King Eq. 4.146-4.160)",
         "latex": TEX[inp.curve], "values": {"SI": inp.si, "λ": r["lam"], "d50c": (inp.d50c_um, "um")}},
        {"label": "Actual partition to underflow (King Eq. 4.146-4.160)", "latex": TEX["c_simple"],
         "values": {"α": r["bypass"], "Underflow": (streams["Underflow"].solids_tph, "t/h"),
                    "Overflow": (streams["Overflow"].solids_tph, "t/h")}},
    ]


SPARK_NOTE = " The small line: the what-if against spigot diameter (Charts tab)."


def flow_cards(streams: dict[str, Stream], r: dict[str, Any], several: str) -> None:
    """The five result cards with the feed head from the flow: cut size, water split, underflow solids,
    and the head and pressure of Plitt's (1976) pressure equation."""
    kpi_row([
        Kpi(f"Cut size d50c{suffix(streams['Feed'], 0)}", r["d50c"], "um",
            "Corrected cut size: equal chances of underflow and overflow once the bypass is removed." + several),
        Kpi("Water to underflow", fmt_pct(r["water_to_underflow"]),
            help="Share of the feed water that goes to the underflow (Rf, equal to the bypass α)."),
        Kpi("Underflow solids", fmt_pct(streams["Underflow"].percent_solids / 100.0),
            help="Solids by mass in the underflow."),
        Kpi("Feed head H", r["head_m"], "m", "Head Plitt's (1976) pressure equation needs for this feed, "
                                             "in m of slurry: H = ΔP/(ρpulp·g)."),
        Kpi("Feed pressure", r["pressure_kpa"], "kPa", "Pressure drop of one cyclone, Plitt's (1976) pressure "
                                                      "equation with kP."),
    ])
    example_badge(key("example"), ["EX-10.2"])


def spark(spigots: pd.DataFrame | None, column: str) -> list[float] | None:
    """A what-if column as the sparkline of a result card (the spigots with an answer), or None."""
    return None if spigots is None else [float(v) for v in spigots[column].dropna()]


def cards(streams: dict[str, Stream], r: dict[str, Any], spigots: pd.DataFrame | None = None) -> None:
    """The five result cards; with the Plitt model, cut size and water split carry a sparkline of
    the what-if against spigot diameter."""
    feed = streams["Feed"]
    several = " The other particle types are in the Table tab." if len(feed.types) > 1 else ""
    note = SPARK_NOTE if spigots is not None else ""
    if "pressure_kpa" in r:
        flow_cards(streams, r, several)
        return
    kpi_row([
        Kpi(f"Cut size d50c{suffix(feed, 0)}", r["d50c"], "um",
            "Corrected cut size: equal chances of underflow and overflow once the bypass is removed."
            + several + note, sparkline=spark(spigots, "d50c (um)")),
        Kpi("Sharpness λ", r["lam"], help=f"Sharpness index SI = d25/d75 = {fmt(r['SI'])}."),
        Kpi("Water to underflow", fmt_pct(r["water_to_underflow"]),
            help="Share of the feed water that goes to the underflow (Rf, equal to the bypass α)." + note,
            sparkline=spark(spigots, "Water to underflow (%)")),
        Kpi("Underflow solids", fmt_pct(streams["Underflow"].percent_solids / 100.0),
            help="Solids by mass in the underflow."),
        Kpi("Overflow solids", fmt_pct(streams["Overflow"].percent_solids / 100.0),
            help="Solids by mass in the overflow."),
    ])
    example_badge(key("example"), ["EX-10.2"])


def findings(inp: Inputs, underflow: Stream) -> list[Finding]:
    """The validity findings of this cyclone: its underflow and, with the Plitt model at a given
    head, the head that Plitt's pressure equation needs for this feed."""
    fixed = inp.plitt and not inp.from_flow
    params = {**inp.dims, "n_cyclones": inp.n_cyclones, "head_m": inp.head()} if fixed else None
    return check_unit(inp.feed, underflow, params, inp.limits, "Cyclones", "Underflow")


def show_tables(inp: Inputs, streams: dict[str, Stream], r: dict[str, Any],
                tables: dict[str, pd.DataFrame]) -> None:
    """Table tab: the results, then each table."""
    st.markdown("**Results**")
    st.dataframe(values_table({name: (value, u) for name, value, u in result_rows(inp, streams, r)}),
                 hide_index=True, width="content")
    for name, table in tables.items():
        shown = table.rename(columns=unit_symbol)
        st.markdown(f"**{name}**")
        st.dataframe(fmt_table(shown, {c: "percent" for c in shown.columns if c.endswith("(%)")}),
                     hide_index=True, width="stretch")


def show_charts(inp: Inputs, streams: dict[str, Stream], r: dict[str, Any],
                spigots: pd.DataFrame | None) -> list[dict]:
    """Charts tab: partition and size curves; in Plitt mode also the what-if and the drawing."""
    charts = [partition_curves(streams["Feed"], r), size_curves(streams)]
    if spigots is None:
        st.info("The what-if against the spigot diameter and the drawing need the cyclone's "
                "dimensions: choose the Plitt model.", icon=":material/info:")
        return charts
    charts += [*what_if_charts(inp, r, spigots), drawing(inp)]
    if motion.enabled():
        spigot_animation(inp, spigots)
    return charts


def show_results(inp: Inputs) -> None:
    """Cards, the five tabs, the actions and the footer."""
    if inp.feed is None:
        empty_state(":material/cyclone:", "No valid feed",
                    "Correct the feed data on the left, or press Load book example.")
        return
    start = time.perf_counter()
    try:
        underflow, overflow, r = inp.run()
        spigots = what_if(inp) if inp.plitt else None
    except ValueError as exc:
        show_error(exc)
        return
    streams = {"Feed": inp.feed, "Underflow": underflow, "Overflow": overflow}
    cards(streams, r, spigots)
    validity_messages(findings(inp, underflow))
    tabs = result_tabs()
    with tabs.charts:
        charts = show_charts(inp, streams, r, spigots)
    tables = {"Size classes": class_table(streams, r), "Streams": stream_table(streams)}
    if len(inp.feed.types) > 1:
        tables["Particle types"] = type_table(inp.feed, r)
    if spigots is not None:
        tables["What if spigot diameter"] = spigots
    equations = (plitt_equations if inp.plitt else simple_equations)(inp, streams, r)
    with tabs.table:
        show_tables(inp, streams, r, tables)
    with tabs.equations:
        show_equations(equations)
    with tabs.notes:
        st.markdown(NOTES)
    with tabs.check:
        check_panel(CHECK_IDS)
    seconds = time.perf_counter() - start
    page_actions(PAGE, TITLE, KING_REF, input_rows(inp), result_rows(inp, streams, r), tables=tables,
                 charts=charts, check_ids=CHECK_IDS, equations=equations, sheets=tables, purpose=PURPOSE)
    model = "Plitt hydrocyclone" if inp.plitt else f"{CURVES[inp.curve].name} partition curve"
    status_footer(model, KING_REF, seconds, f"{inp.n_cyclones} cyclones" if inp.plitt else "")


page_header(TITLE, PURPOSE, KING_REF,
            "Classification", ":material/cyclone:")
settings_box, results_column = settings_panel()
with settings_box:
    inputs = settings()
with results_column:
    show_results(inputs)
