"""Grinding mill: mill power, ball-mill product and Bond energy, King (2012) Sec. 5.7 and
Example 10.3."""

import time
from dataclasses import replace
from typing import Any, NamedTuple

import numpy as np
import pandas as pd
import streamlit as st

from models.mill import (ENERGY_LAWS, FIG_10_12, MILL_TYPES, MORRELL_K, UNCONFIRMED, ball_mill, bond_duty,
                         loading_factor, morrell_power, selection_function, simple_power, work_index_metric)
from models.stream import Stream
from ui import motion
from ui.charts import line_chart, mill_animation, show_chart, size_curve_chart
from ui.diagrams import mill_section
from ui.equations import show_equations, values_table
from ui.format import fmt, fmt_fixed, fmt_pct, fmt_table, unit_symbol
from ui.inputs import book_feeds, feed_editor, feed_example_values
from ui.layout import (Kpi, ResultTabs, check_panel, empty_state, example_badge, example_button, kpi_row, page_actions,
                       page_header, result_tabs, section, settings_panel, show_error, status_footer)
from ui.state import page_key

PAGE = "grinding"
TITLE = "Grinding mill"
PURPOSE = "Mill power, ball-mill product and Bond energy"
KING_REF = "King Sec. 5.7 and Example 10.3"
FEED = page_key(PAGE, "feed")
TOOLS = {"power": "Mill power", "product": "Ball-mill product", "bond": "Bond energy"}
REFS = {"power": "King Sec. 5.7, Eq. 5.61-5.75", "product": "King Example 10.3 (unconfirmed)",
        "bond": "King Eq. 5.29-5.34"}
CHECKS = {"power": ["T-10.3"], "product": ["RG-6.1"], "bond": ["RG-6.2"]}
DISCHARGE = {"dry grate": "grate", "wet grate": "grate", "wet overflow": "overflow"}
WI_BASIS = {"tonne": "kWh/t", "short": "kWh/short ton"}
SPEEDS_PCT = np.linspace(50.0, 95.0, 46)  # what-if: % of the critical speed
FILLINGS_PCT = np.linspace(15.0, 50.0, 36)  # what-if: charge filling Jt in %
WHAT_IF_POWER = np.linspace(0.25, 2.0, 36)  # what-if: multiples of the net power
ANIMATION_POWER = np.linspace(WHAT_IF_POWER[0], WHAT_IF_POWER[-1], 8)  # animated chart: multiples of it
FEED_WIDGETS = ("source", "retained", "solids", "pct_solids", "density")

# The ball-mill feed of the reference case: King Fig. 10.8 with 100 % passing 6717 um at
# 254.8 t/h; % solids and density as the Fig. 10.8 book feed (water passes through).
_FIG_10_8 = book_feeds()["King Fig. 10.8"]
BALL_FEED = replace(_FIG_10_8, name="Ball-mill feed (King Fig. 10.8, 254.8 t/h)",
                    meshes_um=(6717.0, *_FIG_10_8.meshes_um), passing_pct=(100.0, *_FIG_10_8.passing_pct),
                    solids_tph=254.8)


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
    "Dm": Field("Mill diameter Dm (m)", 0.3, 15.0, 0.01, "%.2f",
                "Inside diameter of the mill, inside the liners."),
    "L": Field("Belly length L (m)", 0.3, 30.0, 0.01, "%.2f",
               "Length of the cylindrical part of the mill, inside the liners."),
    "Lc": Field("Centre-line length Lc (m)", 0.3, 40.0, 0.01, "%.2f",
                "Length along the mill axis from the end of one cone to the end of the other; at least L."),
    "Dt": Field("Trunnion diameter Dt (m)", 0.0, 5.0, 0.01, "%.2f",
                "Diameter of the openings at the ends of the cones; smaller than Dm."),
    "speed": Field("Mill speed (% of critical)", 40.0, 100.0, 1.0, "%.1f",
                   "Speed as a share of the critical speed Nc, 40 to 100 %."),
    "Jt": Field("Charge filling Jt (% of mill volume)", 5.0, 50.0, 1.0, "%.1f",
                "Share of the mill volume filled by the whole charge (balls, rock and their voids), "
                "5 to 50 %. The simple model reads Kl at this loading."),
    "Jb": Field("Ball filling Jb (% of mill volume)", 0.0, 50.0, 1.0, "%.1f",
                "Share of the mill volume filled by balls (with their voids); at most Jt. Jb = Jt is a "
                "ball mill."),
    "E": Field("Charge voidage E (-)", 0.05, 0.95, 0.01, "%.2f",
               "Fraction of the charge volume between the balls and rocks; default 0.4."),
    "U": Field("Voids filled with slurry U (-)", 0.0, 1.0, 0.05, "%.2f",
               "Fraction of the voids in the charge filled with slurry; 1 = all (default)."),
    "phi_v": Field("Solids in the slurry φv (-)", 0.0, 1.0, 0.01, "%.2f",
                   "Volume fraction of solids in the slurry, 0 to 1."),
    "rho_S": Field("Ore density ρS (kg/m3)", 1000.0, 20000.0, 50.0, "%.0f", "Density of the ore particles."),
    "rho_b": Field("Ball density ρb (kg/m3)", 1000.0, 20000.0, 50.0, "%.0f", "Density of the grinding balls."),
    "rho_m": Field("Rock media density ρm (kg/m3)", 1000.0, 20000.0, 50.0, "%.0f",
                   "Density of the rock lumps that grind with the balls (Jt above Jb); not used when Jb = Jt."),
    "power_kw": Field("Net power P (kW)", 0.0, 50000.0, 10.0, "%.1f",
                      "Net power drawn by the charge; 0 returns the feed unchanged."),
    "S1E": Field("S1E (t/kWh)", 0.0, 10.0, 0.05, "%.3f", "Specific selection function at d1 = 1 mm."),
    "zeta1": Field("ζ1 (-)", -5.0, 5.0, 0.01, "%.3f", "First shape constant of the selection function."),
    "zeta2": Field("ζ2 (-)", -5.0, 5.0, 0.01, "%.3f",
                   "Second shape constant; a negative value makes SE fall again at coarse sizes."),
    "K": Field("K (-)", 0.0, 1.0, 0.01, "%.3f", "Weight of the first term of the breakage function."),
    "n1": Field("n1 (-)", 0.05, 5.0, 0.01, "%.3f", "First exponent of the breakage function."),
    "n2": Field("n2 (-)", 0.1, 10.0, 0.1, "%.2f", "Second exponent of the breakage function."),
    "F80": Field("Feed size F80 (um)", 1.0, 1000000.0, 100.0, "%.1f", "Size that 80 % of the feed passes."),
    "P80": Field("Product size P80 (um)", 1.0, 1000000.0, 10.0, "%.1f",
                 "Size that 80 % of the product passes; smaller than F80."),
    "Wi": Field("Bond work index Wi ({unit})", 0.1, 100.0, 0.5, "%.2f",
                "Energy to grind from a very large size to 80 % passing 100 µm, per tonne of the basis "
                "chosen above."),
    "tph": Field("Tonnage (t/h)", 0.1, 20000.0, 10.0, "%.1f", "Solids rate through the mill."),
    "multiplier": Field("Efficiency multiplier (-)", 0.1, 5.0, 0.05, "%.2f",
                        "One optional factor on the Bond energy; 1.0 = none. Bond's separate factors are on "
                        "pages missing from our PDF, so BeneSim adds none."),
}
# Load book example: the mill of King Table 10.3 (speed and slurry assumed), the ball mill of
# Fig. 10.12 and the Bond case of Prompt 7 (the book's mill has no work index).
EXAMPLE: dict[str, Any] = {
    "Dm": 3.51, "L": 4.11, "conical": False, "Lc": 5.11, "Dt": 1.0, "mill_type": "wet overflow",
    "speed": 70.0, "Jt": 35.0, "Jb": 35.0, "E": 0.4, "U": 1.0, "phi_v": 0.45, "rho_S": 3500.0,
    "rho_b": 7800.0, "rho_m": 3500.0,
    "power_kw": FIG_10_12["net_power_kw"], "mixers": 1,
    **{name: FIG_10_12[name] for name in ("S1E", "zeta1", "zeta2", "K", "n1", "n2")},
    "F80": 10000.0, "P80": 100.0, "Wi": 12.0, "basis": "tonne", "tph": 100.0, "multiplier": 1.0,
}

TEX = {
    "Nc": r"N_c = \frac{42.3}{\sqrt{D_m}}",
    "simple": r"P = 2.00\,\phi_c\,D_m^{2.5}\,L\,K_l",
    "Vm": r"V_m = \frac{\pi}{4} D_m^2 L \left[1 + \frac{L_c - L}{3L}\,"
          r"\frac{1 - (D_t/D_m)^3}{1 - D_t/D_m}\right]",
    "volumes": r"V_B = J_b(1 - E)V_m, \qquad V_S = J_t U E V_m, \qquad V_{Med} = (J_t - J_b)(1 - E)V_m",
    "rho_c": r"\rho_c = \frac{V_B\rho_b + V_{Med}\rho_m + V_S(1 - \phi_v)\,1000 + V_S\phi_v\rho_S}{J_t V_m}",
    "Le": r"L_e = L\left[1 + 2.28\,J_t(1 - J_t)\frac{L_d}{L}\right], \qquad L_d = \frac{L_c - L}{2}",
    "alpha": r"\alpha = \frac{J_t(\omega - J_t)}{\omega^2}, \qquad"
             r" \omega = 2(2.986\,\phi_c - 2.213\,\phi_c^2 - 0.4927)",
    "delta": r"\delta = \phi_c\left[1 - (1 - \phi_{max})\,e^{-19.42(\phi_{max} - \phi_c)}\right], \qquad"
             r" \phi_{max} = 0.954 - 0.135\,J_t",
    "net": r"P_{net} = K\,D_m^{2.5}\,L_e\,\rho_c\,\alpha\,\delta \quad (\text{W})",
    "no_load": r"P_{no\text{-}load} = 1.68\,D_m^{2.05}\left[\phi_c(0.667\,L_d + L)\right]^{0.82}"
               r" \quad (\text{kW})",
    "gross": r"P_{gross} = P_{no\text{-}load} + P_{net}",
    "SE": r"S^E_i = S^E_1 \exp\left[\zeta_1 \ln\frac{d_i}{d_1}"
          r" + \zeta_2\left(\ln\frac{d_i}{d_1}\right)^2\right], \qquad d_1 = 1\ \text{mm}",
    "kt": r"k_i\tau = S^E_i\,\frac{P}{W}",
    "mixer": r"p_{P,i} = \frac{p_{F,i} + \sum_{j<i} b_{ij}\,k_j\tau\,p_{P,j}}{1 + k_i\tau\,(1 - b_{ii})}",
    "B": r"B(x; y) = K\left(\frac{x}{y}\right)^{n_1} + (1 - K)\left(\frac{x}{y}\right)^{n_2}"
         r"\quad (x < y), \qquad B = 1 \quad (x \ge y)",
    "b": r"b_{ij} = B(D_i; d_j) - B(D_{i+1}; d_j)\quad (i > j), \qquad b_{jj} = 1 - B(D_{j+1}; d_j)",
    "rr": r"\text{reduction ratio} = \frac{F_{80}}{P_{80}}",
    "bond": r"W = f \cdot 10\,W_i\left(\frac{1}{\sqrt{P_{80}}} - \frac{1}{\sqrt{F_{80}}}\right), \qquad"
            r" \text{power} = W \times \text{tonnage}",
    "wi_short": r"W_i\ [\text{kWh/t}] = 1.102 \times W_i\ [\text{kWh/short ton}]",
    "Kick": r"E = K\ln\frac{d_{in}}{d_{out}}",
    "Bond": r"E = 2K\left(\frac{1}{\sqrt{d_{out}}} - \frac{1}{\sqrt{d_{in}}}\right)",
    "Rittinger": r"E = K\left(\frac{1}{d_{out}} - \frac{1}{d_{in}}\right)",
}
NOTES = {
    "power": """
- **Critical speed (King Eq. 5.61):** Nc = 42.3/√Dm rev/min, with Dm in m. φc is the mill
  speed as a fraction of Nc.
- **Simple model (Eq. 5.65):** P = 2.00·φc·Dm^2.5·L·Kl kW. Kl comes from King Fig. 5.24 by
  linear interpolation, at the loading Jt; the points were read off the figure by eye
  (±0.05). Outside the figure's loading range there is no estimate.
- **Morrell model (Eq. 5.66-5.75):** gross power = no-load power + net power. The net power
  K·Dm^2.5·Le·ρc·α·δ is in W, with K = 7.98 for an overflow mill and 9.10 for grate
  discharge (both grate mill types of Fig. 5.24 use 9.10).
- **Mill volume (Eq. 5.69):** a cylinder with two conical ends (cone frusta). The book's
  Eq. 5.69 prints a factor 2 where the geometry gives 1/3; BeneSim uses 1/3. With flat ends
  Lc = L and Dt is not used.
- **Charge (Eq. 5.70-5.72):** VB = Jb(1 − E)Vm, VS = Jt·U·E·Vm, VMed = (Jt − Jb)(1 − E)Vm;
  ρc from the balls, rock media and slurry (water 1,000 kg/m³); Le = L(1 + 2.28·Jt(1 − Jt)·Ld/L).
- **Speed terms (Eq. 5.74-5.75):** δ and φmax, with α and ω as given. Eq. 5.73 is not used:
  one of its exponents is unreadable in our PDF.
- **Limits:** Jt 5 to 50 %, Jb at most Jt, speed 40 to 100 % of critical. Near the critical
  speed the net power falls, and the model gives no power when the charge centrifuges.
- **Book example:** the mill of King Table 10.3 (Dm 3.51 m, L 4.11 m, flat ends, Jt = Jb =
  35 %). The book gives 560 kW (Table 10.3) and 616 kW net (Fig. 10.12) but not the speed
  or slurry, so 70 % of critical, E 0.4, U 1, φv 0.45, ore 3,500 and balls 7,800 kg/m³ are
  assumed (check T-10.3).
- **Charts:** what-if against the speed (50 to 95 % of critical) and the filling (15 to 50 %,
  with the ball share Jb/Jt kept). The mill section is a schematic: the charge at rest.
""",
    "product": f"""
- **{UNCONFIRMED}.** King's pages 202-252 are missing from our PDF. This model is a mass
  balance plus a published rate model (the model of King's Example 10.3).
- **Perfectly mixed mill at steady state:** per size class, solved once from the coarsest:
  pP_i = (pF_i + Σ_(j<i) b_ij·kτ_j·pP_j)/(1 + kτ_i·(1 − b_ii)). The last class does not
  break (k = 0). With n mixers in series the step runs n times, each with kτ/n.
- **Herbst-Fuerstenau rates:** kτ_i = SE_i·P/W, with P the net power (kW) and W the solids
  feed (t/h); SE_i = S1E·exp(ζ1·ln(d_i/d1) + ζ2·(ln(d_i/d1))²) t/kWh, d1 = 1 mm, at the
  representative size of each class.
- **Breakage function (King Eq. 5.11) and matrix (Eq. 5.52-5.53):** as on the Crushers page.
- **Every particle type breaks alike, and the water passes through.**
- **Book example:** King Fig. 10.12 for the Geco mill: S1E 0.6 t/kWh, ζ1 0.8, ζ2 −0.312, net
  power 616 kW; K 0.72, n1 0.748, n2 3.7; one mixer. The feed is Fig. 10.8 at 254.8 t/h, with
  100 % passing 6,717 µm.
""",
    "bond": """
- **Energy laws (King Eq. 5.29-5.34):** Kick E = K·ln(d_in/d_out); Bond
  E = 2K(1/√d_out − 1/√d_in); Rittinger E = K(1/d_out − 1/d_in). The chart scales each
  law's K so that all three meet at the current F80, P80 and energy.
- **Bond's law:** W = 10·Wi·(1/√P80 − 1/√F80) kWh/t, with the sizes in µm; power = W ×
  tonnage. P80 must be smaller than F80.
- **Tonne basis:** Wi must be on the same tonne basis as the tonnage. A work index per short
  ton is multiplied by 1.102 for metric tonnes.
- **Efficiency multiplier:** one optional factor (default 1.0). Bond's separate correction
  factors are on the pages missing from our PDF, so BeneSim adds none.
- **Example:** Wi 12 kWh/t, F80 10,000 µm, P80 100 µm and 100 t/h give 10.8 kWh/t and
  1,080 kW (check RG-6.2). It is not a King example.
""",
}


def number(name: str, disabled: bool = False) -> None:
    """Draw the number input `name` of FIELDS."""
    f = FIELDS[name]
    st.number_input(unit_symbol(f.label), f.low, f.high, step=f.step, format=f.format, key=key(name),
                    help=f.help, disabled=disabled)


def example_values() -> dict[str, Any]:
    """Widget values of the three book examples and the ball-mill feed."""
    return {**{key(name): value for name, value in EXAMPLE.items()}, **feed_example_values(FEED, BALL_FEED)}


def start_session() -> None:
    """First run: the example values; every run: keep the inputs of the hidden tools."""
    for name, value in EXAMPLE.items():
        st.session_state.setdefault(key(name), value)
    for name in [*(key(n) for n in EXAMPLE), *(page_key(FEED, n) for n in FEED_WIDGETS)]:
        if name in st.session_state:
            st.session_state[name] = st.session_state[name]


# ---- Mill power ----------------------------------------------------------------------


class MillInputs(NamedTuple):
    """The mill power settings: sizes in m, fractions (not %), densities in kg/m3."""

    Dm: float
    L: float
    Lc: float | None
    Dt: float
    mill_type: str
    phi_c: float
    Jt: float
    Jb: float
    E: float
    U: float
    phi_v: float
    rho_S: float
    rho_b: float
    rho_m: float

    def morrell(self, phi_c: float | None = None, Jt: float | None = None) -> dict[str, float]:
        """The Morrell model at these settings, or at another speed or filling (the ball
        share Jb/Jt kept, at most 1, so rounding never puts Jb above the new Jt)."""
        Jb = self.Jb if Jt is None else min(self.Jb / self.Jt, 1.0) * Jt
        Jt = Jt or self.Jt
        return morrell_power(self.Dm, self.L, Jt, Jb, phi_c or self.phi_c,
                             phi_v=self.phi_v, rho_S=self.rho_S, rho_b=self.rho_b, rho_m=self.rho_m,
                             Lc=self.Lc, Dt=self.Dt, E=self.E, U=self.U,
                             discharge=DISCHARGE[self.mill_type])

    def simple(self, phi_c: float | None = None, Jt: float | None = None) -> float:
        """The simple model (Eq. 5.65) at these settings, or at another speed or filling."""
        return simple_power(self.Dm, self.L, phi_c or self.phi_c, 100.0 * (Jt or self.Jt), self.mill_type)


def read_mill() -> MillInputs:
    """The mill power settings from the session (also when the tool is hidden)."""
    s = {name: st.session_state[key(name)] for name in EXAMPLE}
    conical = bool(s["conical"])
    return MillInputs(float(s["Dm"]), float(s["L"]), float(s["Lc"]) if conical else None,
                      float(s["Dt"]) if conical else 0.0, s["mill_type"], s["speed"] / 100.0,
                      s["Jt"] / 100.0, s["Jb"] / 100.0,
                      *(float(s[name]) for name in ("E", "U", "phi_v", "rho_S", "rho_b", "rho_m")))


def mill_type_label(mill_type: str) -> str:
    """Mill type with its Morrell constant, e.g. "Wet overflow (K 7.98)"."""
    return f"{mill_type.capitalize()} (K {fmt_fixed(MORRELL_K[DISCHARGE[mill_type]], 2)})"


def power_settings() -> MillInputs:
    """Equipment, operating conditions and charge of the mill."""
    with section("Equipment", ":material/settings:"):
        number("Dm")
        number("L")
        conical = st.toggle("Conical ends", key=key("conical"),
                            help="Off: flat ends (Lc = L). On: two cone frusta between the belly and "
                                 "the trunnions.")
        if conical:
            number("Lc")
            number("Dt")
        st.selectbox("Mill type (King Fig. 5.24)", MILL_TYPES, format_func=mill_type_label,
                     key=key("mill_type"),
                     help="Sets Kl of the simple model and the Morrell constant K: 7.98 for an overflow "
                          "mill, 9.10 for grate discharge.")
    with section("Operating conditions", ":material/speed:"):
        for name in ("speed", "Jt", "Jb"):
            number(name)
    with section("Charge", ":material/blur_on:"):
        for name in ("E", "U", "phi_v", "rho_S", "rho_b", "rho_m"):
            number(name)
    return read_mill()


def _try(function: Any, *args: Any, **kwargs: Any) -> float:
    """The result of `function`, or NaN when the model has no answer (ValueError)."""
    try:
        return function(*args, **kwargs)
    except ValueError:
        return np.nan


def morrell_net_gross(inp: MillInputs, change: dict[str, float]) -> tuple[float, float]:
    """Morrell net and gross power (kW) with one setting changed; NaN without an answer."""
    try:
        r = inp.morrell(**change)
    except ValueError:
        return np.nan, np.nan
    return r["net_kw"], r["gross_kw"]


def power_table(inp: MillInputs, name: str, values_pct: np.ndarray, speed: bool) -> pd.DataFrame:
    """What-if table: Morrell net and gross power and the simple model against the speed
    or the filling (in %); points without an answer are left empty."""
    rows = []
    for pct in values_pct:
        change = {"phi_c": pct / 100.0} if speed else {"Jt": pct / 100.0}
        net, gross = morrell_net_gross(inp, change)
        rows.append({name: pct, "Net power, Morrell (kW)": net, "Gross power, Morrell (kW)": gross,
                     "Simple model, Eq. 5.65 (kW)": _try(inp.simple, **change)})
    return pd.DataFrame(rows)


def power_chart(table: pd.DataFrame, here: tuple[float, float], name: str) -> dict:
    """What-if chart of power against the first column of `table`, this mill marked."""
    x_title = table.columns[0]
    series = {"Net power, Morrell": {"y": table["Net power, Morrell (kW)"], "role": "product1"},
              "Gross power, Morrell": {"y": table["Gross power, Morrell (kW)"], "role": "product3"},
              "Simple model, Eq. 5.65": {"y": table["Simple model, Eq. 5.65 (kW)"], "role": "product2"},
              "This mill (net)": {"x": [here[0]], "y": [here[1]], "role": "extra", "markers": True}}
    fig, data = line_chart(table[x_title], series, x_title, "Mill power (kW)",
                           title=f"What if: mill power against the {name}")
    show_chart(fig, data, key=key(f"chart_{name}"))
    return data


def section_drawing(inp: MillInputs) -> dict:
    """The schematic mill section with the charge filling Jt."""
    fig, data = mill_section(inp.Dm, inp.Jt)
    show_chart(fig, data, key=key("chart_section"))
    return data


def power_rows(r: dict[str, float], kl: float, simple: float) -> list[tuple]:
    """The mill power results, for the table, the report and Excel."""
    return [("Critical speed Nc", r["Nc"], "rev/min"), ("Mill speed N", r["N"], "rev/min"),
            ("Mill volume Vm", r["Vm"], "m3"), ("Ball volume VB", r["VB"], "m3"),
            ("Slurry volume VS", r["VS"], "m3"), ("Rock media volume VMed", r["VMed"], "m3"),
            ("Charge density ρc", r["rho_c"], "kg/m3"), ("Cone length Ld", r["Ld"], "m"),
            ("Effective length Le", r["Le"], "m"), ("ω", r["omega"], ""), ("α", r["alpha"], ""),
            ("φmax", r["phi_max"], ""), ("δ", r["delta"], ""), ("Morrell constant K", r["K"], ""),
            ("Net power", r["net_kw"], "kW"), ("No-load power", r["no_load_kw"], "kW"),
            ("Gross power", r["gross_kw"], "kW"), ("Loading factor Kl", kl, ""),
            ("Simple estimate, Eq. 5.65", simple, "kW")]


def power_inputs(inp: MillInputs) -> list[tuple]:
    """The mill power settings, for the report and Excel."""
    rows = [("Mill diameter Dm", inp.Dm, "m"), ("Belly length L", inp.L, "m")]
    if inp.Lc is not None:
        rows += [("Centre-line length Lc", inp.Lc, "m"), ("Trunnion diameter Dt", inp.Dt, "m")]
    return rows + [("Ends", "flat" if inp.Lc is None else "conical", ""),
                   ("Mill type", mill_type_label(inp.mill_type), ""),
                   ("Mill speed", 100.0 * inp.phi_c, "% of critical"),
                   ("Charge filling Jt", 100.0 * inp.Jt, "%"),
                   ("Ball filling Jb", 100.0 * inp.Jb, "%"), ("Charge voidage E", inp.E, ""),
                   ("Voids filled with slurry U", inp.U, ""), ("Solids in the slurry φv", inp.phi_v, ""),
                   ("Ore density ρS", inp.rho_S, "kg/m3"), ("Ball density ρb", inp.rho_b, "kg/m3"),
                   ("Rock media density ρm", inp.rho_m, "kg/m3")]


def power_equations(inp: MillInputs, r: dict[str, float], kl: float, simple: float) -> list[dict]:
    """The steps of both power models with their numbers."""
    return [
        {"label": "Critical speed (King Eq. 5.61)", "latex": TEX["Nc"],
         "values": {"Dm": (inp.Dm, "m"), "Nc": (r["Nc"], "rev/min"), "N = φc Nc": (r["N"], "rev/min")}},
        {"label": "Simple model (King Eq. 5.65, Kl from Fig. 5.24)", "latex": TEX["simple"],
         "values": {"φc": inp.phi_c, "Kl": kl, "P": (simple, "kW")}},
        {"label": "Mill volume (King Eq. 5.69, with 1/3 where the book prints 2)", "latex": TEX["Vm"],
         "values": {"L": (inp.L, "m"), "Lc": (inp.Lc or inp.L, "m"), "Dt": (inp.Dt, "m"),
                    "Vm": (r["Vm"], "m3")}},
        {"label": "Charge volumes (King Eq. 5.70)", "latex": TEX["volumes"],
         "values": {"VB": (r["VB"], "m3"), "VS": (r["VS"], "m3"), "VMed": (r["VMed"], "m3")}},
        {"label": "Charge density (King Eq. 5.71)", "latex": TEX["rho_c"],
         "values": {"ρc": (r["rho_c"], "kg/m3")}},
        {"label": "Effective length (King Eq. 5.72)", "latex": TEX["Le"],
         "values": {"Ld": (r["Ld"], "m"), "Le": (r["Le"], "m")}},
        {"label": "Charge position (Morrell model, King Eq. 5.66-5.75)", "latex": TEX["alpha"],
         "values": {"ω": r["omega"], "α": r["alpha"]}},
        {"label": "Speed term (King Eq. 5.74-5.75)", "latex": TEX["delta"],
         "values": {"φmax": r["phi_max"], "δ": r["delta"]}},
        {"label": "Net power (Morrell model)", "latex": TEX["net"],
         "values": {"K": r["K"], "Net power": (r["net_kw"], "kW")}},
        {"label": "No-load power (Morrell model)", "latex": TEX["no_load"],
         "values": {"No-load power": (r["no_load_kw"], "kW")}},
        {"label": "Gross power (Morrell model)", "latex": TEX["gross"],
         "values": {"Gross power": (r["gross_kw"], "kW")}},
    ]


def power_cards(r: dict[str, float], simple: float) -> None:
    """The five mill power cards."""
    kpi_row([
        Kpi("Critical speed", r["Nc"], "rev/min",
            f"Nc = 42.3/√Dm; the mill turns at {fmt(r['N'], 'rev/min')}."),
        Kpi("Net power", r["net_kw"], "kW", "Morrell model: the power that turns the charge."),
        Kpi("No-load power", r["no_load_kw"], "kW", "Morrell model: the power of the empty mill."),
        Kpi("Gross power", r["gross_kw"], "kW", "Morrell model: net plus no-load power."),
        Kpi("Simple estimate", simple, "kW", "King Eq. 5.65 with Kl from Fig. 5.24."),
    ])
    example_badge(key("example"), CHECKS["power"])


def show_power(inp: MillInputs) -> None:
    """Mill power: cards, the five tabs, the actions and the footer."""
    start = time.perf_counter()
    try:
        r = inp.morrell()
    except ValueError as exc:
        show_error(exc)
        return
    kl, simple = _try(loading_factor, 100.0 * inp.Jt, inp.mill_type), _try(inp.simple)
    if np.isnan(simple):
        st.warning(f"King Fig. 5.24 has no Kl for a {inp.mill_type} mill at {fmt_pct(inp.Jt)} loading, "
                   "so there is no simple estimate.", icon=":material/warning:")
    power_cards(r, simple)
    tables = {"What if speed": power_table(inp, "Mill speed (% of critical)", SPEEDS_PCT, True),
              "What if filling": power_table(inp, "Charge filling Jt (%)", FILLINGS_PCT, False)}
    tabs = result_tabs()
    with tabs.charts:
        charts = [power_chart(tables["What if speed"], (100.0 * inp.phi_c, r["net_kw"]), "speed"),
                  power_chart(tables["What if filling"], (100.0 * inp.Jt, r["net_kw"]), "filling"),
                  section_drawing(inp)]
    rows, equations = power_rows(r, kl, simple), power_equations(inp, r, kl, simple)
    other_tabs(tabs, "power", rows, tables, equations)
    finish("power", power_inputs(inp), rows, tables, charts, equations, start,
           "Morrell model and the simple model (Eq. 5.65)",
           f"{fmt(100.0 * inp.phi_c, '%')} of critical, Jt {fmt_pct(inp.Jt)}")


# ---- Ball-mill product ---------------------------------------------------------------


class ProductInputs(NamedTuple):
    """The ball-mill settings: feed, net power (kW), mixers, rates and breakage function."""

    feed: Stream | None
    power_kw: float
    mixers: int
    rates: dict[str, float]
    breakage: dict[str, float]

    def run(self, power_kw: float | None = None) -> tuple[Stream, dict[str, Any]]:
        """The ball mill of these settings, or with another net power in kW."""
        power = self.power_kw if power_kw is None else power_kw
        return ball_mill(self.feed, power, **self.rates, **self.breakage, mixers=self.mixers)


def mill_net_power() -> float | None:
    """Net power in kW of the Mill power tool's settings; None when they have no answer."""
    try:
        return read_mill().morrell()["net_kw"]
    except ValueError:
        return None


def take_mill_power(net: float) -> None:
    """Button callback: put the Mill power tool's net power into the net power input."""
    st.session_state[key("power_kw")] = net
    st.toast(f"Net power taken from Mill power: {fmt(net, 'kW')}", icon=":material/check_circle:")


def product_settings() -> ProductInputs:
    """Feed, net power and the model of the ball mill."""
    feed = feed_editor(FEED, BALL_FEED, prefer_stored=True)
    with section("Operating conditions", ":material/bolt:"):
        number("power_kw")
        net = mill_net_power()
        st.button(f"Take it from Mill power ({fmt(net, 'kW')})", key=key("power_from_mill"),
                  icon=":material/input:", disabled=net is None or net > FIELDS["power_kw"].high,
                  on_click=take_mill_power, args=(net,), width="stretch",
                  help="Use the Morrell net power of the Mill power tool's settings (up to "
                       f"{fmt(FIELDS['power_kw'].high, 'kW')}).")
    with section("Model", ":material/tune:"):
        st.number_input("Mixers in series (-)", 1, 20, step=1, key=key("mixers"),
                        help="Equal perfectly mixed mills in series; 1 = one perfectly mixed mill.")
        st.caption("Selection function (Herbst-Fuerstenau)")
        for name in ("S1E", "zeta1", "zeta2"):
            number(name)
        st.caption("Breakage function (King Eq. 5.11)")
        for name in ("K", "n1", "n2"):
            number(name)
    s = st.session_state
    return ProductInputs(feed, float(s[key("power_kw")]), int(s[key("mixers")]),
                         {name: float(s[key(name)]) for name in ("S1E", "zeta1", "zeta2")},
                         {name: float(s[key(name)]) for name in ("K", "n1", "n2")})


def stream_passing(stream: Stream) -> np.ndarray:
    """% passing at each mesh; empty (NaN) for a stream without solids."""
    return stream.passing if stream.solids_tph > 0 else np.full(stream.grid.n, np.nan)


def size_curves(streams: dict[str, Stream]) -> dict:
    """Feed and product % passing against size in um."""
    roles = {"Feed": "feed", "Product": "product1"}
    curves = {name: {"x": s.grid.meshes, "y": stream_passing(s), "role": roles[name]}
              for name, s in streams.items()}
    fig, data = size_curve_chart(curves, title="Size distributions of the mill feed and product")
    show_chart(fig, data, key=key("chart_sizes"))
    return data


def selection_chart(inp: ProductInputs, r: dict[str, Any]) -> dict:
    """The specific selection function SE against size, the size classes marked."""
    grid = inp.feed.grid
    sizes = np.geomspace(grid.rep[-1], grid.meshes[0], 121)
    series = {"Selection function SE": {"y": selection_function(sizes, **inp.rates), "role": "product1"},
              "Size classes (last class k = 0)": {"x": grid.rep, "y": r["SE"], "role": "product3",
                                                  "markers": True}}
    fig, data = line_chart(sizes, series, "Particle size (um)", "Specific selection function SE (t/kWh)",
                           log_x=True, title="Specific selection function against size")
    show_chart(fig, data, key=key("chart_selection"))
    return data


def power_what_if(inp: ProductInputs) -> pd.DataFrame:
    """P80 and the reduction ratio for net powers from 0.25 to 2 times the current one."""
    rows = []
    for power in WHAT_IF_POWER * inp.power_kw:
        _, r = inp.run(power)
        rows.append({"Net power (kW)": power, "Specific energy (kWh/t)": r["specific_energy"],
                     "P80 (um)": r["P80"], "Reduction ratio (-)": r["reduction_ratio"]})
    return pd.DataFrame(rows)


def what_if_chart(inp: ProductInputs, r: dict[str, Any], table: pd.DataFrame) -> dict:
    """P80 against the net power, this mill marked."""
    series = {"Ball mill": {"y": table["P80 (um)"], "role": "product1"},
              "This mill": {"x": [inp.power_kw], "y": [r["P80"]], "role": "extra", "markers": True}}
    fig, data = line_chart(table["Net power (kW)"], series, "Net power (kW)", "P80 (um)",
                           title="What if: P80 against the net power")
    show_chart(fig, data, key=key("chart_what_if"))
    return data


def power_animation(inp: ProductInputs) -> None:
    """Animated chart: the ball-mill product size curve for 8 net powers from 0.25 to 2 times the
    current one, each frame one run of the model."""
    runs = [(float(power), inp.run(float(power))[0]) for power in ANIMATION_POWER * inp.power_kw]
    fig, data = mill_animation(inp.feed, runs)
    show_chart(fig, data, key=key("chart_animation"))
    st.caption("Press Play: each frame is the ball-mill model at a higher net power, with the same feed.")


def class_label(meshes: np.ndarray, i: int) -> str:
    """Size range of class i in um, e.g. "6,717 to 4,750"; the last class "below 53.00"."""
    if i == len(meshes) - 1:
        return f"below {fmt(meshes[i])}"
    return f"{fmt(meshes[i])} to {fmt(meshes[i + 1])}"


def product_tables(streams: dict[str, Stream], r: dict[str, Any]) -> dict[str, pd.DataFrame]:
    """Size classes, breakage matrix and streams."""
    feed = streams["Feed"]
    sizes = pd.DataFrame({"Mesh (um)": feed.grid.meshes, "Representative size (um)": feed.grid.rep,
                          "SE (t/kWh)": r["SE"], "kτ (-)": r["kt"]})
    for name, stream in streams.items():
        sizes[f"{name} (t/h)"] = stream.class_tph
    for name, stream in streams.items():
        sizes[f"{name} passing (%)"] = stream_passing(stream)
    labels = [class_label(feed.grid.meshes, i) for i in range(feed.grid.n)]
    matrix = pd.DataFrame(r["b"], columns=[f"Parent {label} um" for label in labels])
    matrix.insert(0, "Progeny class (um)", labels)
    flows = pd.DataFrame({"Stream": list(streams), "Solids (t/h)": [s.solids_tph for s in streams.values()],
                          "Water (t/h)": [s.water_tph for s in streams.values()],
                          "Solids by mass (%)": [s.percent_solids for s in streams.values()]})
    return {"Size classes": sizes, "Breakage matrix": matrix, "Streams": flows}


def product_rows(streams: dict[str, Stream], r: dict[str, Any]) -> list[tuple]:
    """The ball-mill results, for the table, the report and Excel."""
    return [("Specific energy P/W", r["specific_energy"], "kWh/t"), ("Net power", r["net_power_kw"], "kW"),
            ("Feed solids W", streams["Feed"].solids_tph, "t/h"), ("Mixers in series", r["mixers"], ""),
            ("F80", r["F80"], "um"), ("P80", r["P80"], "um"), ("Reduction ratio", r["reduction_ratio"], ""),
            ("Product solids", streams["Product"].solids_tph, "t/h"),
            ("Product water", streams["Product"].water_tph, "t/h")]


def product_inputs(inp: ProductInputs) -> list[tuple]:
    """The ball-mill settings, for the report and Excel."""
    return [("Feed source", st.session_state.get(page_key(FEED, "source"), ""), ""),
            ("Feed solids", inp.feed.solids_tph, "t/h"), ("Net power P", inp.power_kw, "kW"),
            ("Mixers in series", inp.mixers, ""), ("S1E", inp.rates["S1E"], "t/kWh"),
            ("ζ1", inp.rates["zeta1"], ""), ("ζ2", inp.rates["zeta2"], ""), ("d1", 1.0, "mm"),
            *((name, value, "") for name, value in inp.breakage.items())]


def product_equations(inp: ProductInputs, r: dict[str, Any]) -> list[dict]:
    """The ball-mill steps with their numbers (all unconfirmed but Eq. 5.11 and 5.52-5.53)."""
    return [
        {"label": "Selection function, Herbst-Fuerstenau (King Example 10.3, unconfirmed)", "latex": TEX["SE"],
         "values": {"S1E": (inp.rates["S1E"], "t/kWh"), "ζ1": inp.rates["zeta1"], "ζ2": inp.rates["zeta2"],
                    "SE, coarsest class": (float(r["SE"][0]), "t/kWh")}},
        {"label": "Breakage rate times residence time (unconfirmed)", "latex": TEX["kt"],
         "values": {"P": (inp.power_kw, "kW"), "W": (inp.feed.solids_tph, "t/h"),
                    "P/W": (r["specific_energy"], "kWh/t")}},
        {"label": "Breakage function (King Eq. 5.11)", "latex": TEX["B"], "values": dict(inp.breakage)},
        {"label": "Breakage matrix (King Eq. 5.52-5.53)", "latex": TEX["b"],
         "values": {"Size classes": inp.feed.grid.n, "b11, coarsest class": float(r["b"][0, 0])}},
        {"label": "Perfectly mixed mill, solved from the coarsest class (unconfirmed)", "latex": TEX["mixer"],
         "values": {"Mixers in series (each with kτ/mixers)": inp.mixers}},
        {"label": "Reduction ratio", "latex": TEX["rr"],
         "values": {"F80": (r["F80"], "um"), "P80": (r["P80"], "um"), "Reduction ratio": r["reduction_ratio"]}},
    ]


def product_cards(r: dict[str, Any]) -> None:
    """The four ball-mill cards."""
    kpi_row([
        Kpi("Specific energy", r["specific_energy"], "kWh/t", "Net power per tonne of solids feed, P/W."),
        Kpi("F80", r["F80"], "um", "Size that 80 % of the feed passes."),
        Kpi("P80", r["P80"], "um", "Size that 80 % of the product passes."),
        Kpi("Reduction ratio", r["reduction_ratio"], help="F80/P80."),
    ])
    example_badge(key("example"), CHECKS["product"])


def product_charts(inp: ProductInputs, streams: dict[str, Stream], r: dict[str, Any],
                   what_if: pd.DataFrame | None) -> list[dict]:
    """Size curves, the selection function and (with a net power above 0) the what-if."""
    charts = [size_curves(streams), selection_chart(inp, r)]
    if what_if is None:
        st.info("The what-if against the net power needs a net power above 0 kW.", icon=":material/info:")
        return charts
    charts.append(what_if_chart(inp, r, what_if))
    if motion.enabled():
        power_animation(inp)
    return charts


def show_product(inp: ProductInputs) -> None:
    """Ball-mill product: the unconfirmed note, cards, tabs, actions and footer."""
    if inp.feed is None:
        empty_state(":material/settings:", "No valid feed",
                    "Correct the feed data on the left, or press Load book example.")
        return
    start = time.perf_counter()
    try:
        product, r = inp.run()
        what_if = power_what_if(inp) if inp.power_kw > 0 else None
    except ValueError as exc:
        show_error(exc)
        return
    st.info(f"{UNCONFIRMED}: King's pages 202-252 are missing from our PDF. This model is a mass "
            "balance plus the published Herbst-Fuerstenau rate model of King's Example 10.3.",
            icon=":material/info:")
    for warning in r["warnings"]:
        st.warning(unit_symbol(warning), icon=":material/warning:")
    streams = {"Feed": inp.feed, "Product": product}
    product_cards(r)
    tabs = result_tabs()
    with tabs.charts:
        charts = product_charts(inp, streams, r, what_if)
    tables = product_tables(streams, r)
    if what_if is not None:
        tables["What if power"] = what_if
    rows, equations = product_rows(streams, r), product_equations(inp, r)
    other_tabs(tabs, "product", rows, tables, equations)
    finish("product", product_inputs(inp), rows, tables, charts, equations, start,
           "Perfectly mixed ball mill, Herbst-Fuerstenau rates (unconfirmed)",
           f"net power {fmt(inp.power_kw, 'kW')}, {inp.mixers} mixer(s)")


# ---- Bond energy ---------------------------------------------------------------------


class BondInputs(NamedTuple):
    """Bond's law settings: sizes in um, Wi as given (per tonne or per short ton), t/h."""

    f80: float
    p80: float
    wi_given: float
    per_short_ton: bool
    tph: float
    multiplier: float

    @property
    def wi(self) -> float:
        """The work index in kWh per metric tonne."""
        return work_index_metric(self.wi_given) if self.per_short_ton else self.wi_given


def bond_settings() -> BondInputs:
    """Feed, product and the work index."""
    with section("Feed", ":material/input:"):
        number("F80")
        number("tph")
    with section("Product", ":material/output:"):
        number("P80")
    with section("Model", ":material/tune:"):
        basis = st.segmented_control("Work index given in", list(WI_BASIS), format_func=WI_BASIS.get,
                                     required=True, key=key("basis"),
                                     help="Wi must be on the same tonne basis as the tonnage (t/h): a work "
                                          "index per short ton is multiplied by 1.102.")
        f = FIELDS["Wi"]
        st.number_input(unit_symbol(f.label.format(unit=WI_BASIS[basis])), f.low, f.high, step=f.step,
                        format=f.format, key=key("Wi"), help=f.help)
        number("multiplier")
    s = st.session_state
    return BondInputs(*(float(s[key(name)]) for name in ("F80", "P80", "Wi")), basis == "short",
                      float(s[key("tph")]), float(s[key("multiplier")]))


def laws_chart(inp: BondInputs, duty: dict[str, Any]) -> tuple[dict, pd.DataFrame]:
    """The three energy laws against the product size, scaled to meet at this duty."""
    sizes = np.geomspace(inp.p80 / 10.0, inp.f80, 121)[:-1]
    roles = {"Kick": "product2", "Bond": "product1", "Rittinger": "product3"}
    curves = {name: law(duty["constants"][name], inp.f80, sizes) for name, law in ENERGY_LAWS.items()}
    series = {**{name: {"y": y, "role": roles[name]} for name, y in curves.items()},
              "This duty": {"x": [inp.p80], "y": [duty["energy"]], "role": "extra", "markers": True}}
    fig, data = line_chart(sizes, series, "Product size (um)", "Specific energy (kWh/t)", log_x=True,
                           log_y=True, title="Energy laws scaled to meet at this duty")
    show_chart(fig, data, key=key("chart_laws"))
    table = pd.DataFrame({"Product size (um)": sizes, **{f"{n} (kWh/t)": y for n, y in curves.items()}})
    return data, table


def bond_rows(inp: BondInputs, duty: dict[str, Any]) -> list[tuple]:
    """Bond's results, for the table, the report and Excel."""
    return [("Specific energy W", duty["energy"], "kWh/t"), ("Power", duty["power"], "kW"),
            ("Reduction ratio F80/P80", duty["reduction_ratio"], ""), ("Work index used", inp.wi, "kWh/t")]


def bond_inputs(inp: BondInputs) -> list[tuple]:
    """Bond's settings, for the report and Excel."""
    return [("F80", inp.f80, "um"), ("P80", inp.p80, "um"),
            ("Work index Wi", inp.wi_given, WI_BASIS["short" if inp.per_short_ton else "tonne"]),
            ("Tonnage", inp.tph, "t/h"), ("Efficiency multiplier", inp.multiplier, "")]


def bond_equations(inp: BondInputs, duty: dict[str, Any]) -> list[dict]:
    """Bond's law and the three energy laws with their numbers."""
    items = [{"label": "Bond's law (King Eq. 5.29-5.34)", "latex": TEX["bond"],
              "values": {"Wi": (inp.wi, "kWh/t"), "f": inp.multiplier, "F80": (inp.f80, "um"),
                         "P80": (inp.p80, "um"), "W": (duty["energy"], "kWh/t"), "Tonnage": (inp.tph, "t/h"),
                         "Power": (duty["power"], "kW")}}]
    if inp.per_short_ton:
        items.append({"label": "Work index on the metric tonne basis", "latex": TEX["wi_short"],
                      "values": {"Wi given": (inp.wi_given, "kWh/short ton"), "Wi used": (inp.wi, "kWh/t")}})
    units = {"Kick": "kWh/t", "Bond": "kWh/t × um^0.5", "Rittinger": "kWh/t × um"}
    return items + [{"label": f"{name}'s law (King Eq. 5.29-5.34), scaled to this duty", "latex": TEX[name],
                     "values": {"K": (duty["constants"][name], units[name])}} for name in ENERGY_LAWS]


def show_bond(inp: BondInputs) -> None:
    """Bond energy: cards, tabs, actions and footer."""
    start = time.perf_counter()
    try:
        duty = bond_duty(inp.wi, inp.f80, inp.p80, inp.tph, inp.multiplier)
    except ValueError as exc:
        show_error(exc)
        return
    kpi_row([Kpi("Specific energy", duty["energy"], "kWh/t", "Bond's law, W."),
             Kpi("Power", duty["power"], "kW", "W × tonnage."),
             Kpi("Reduction ratio", duty["reduction_ratio"], help="F80/P80."),
             Kpi("Work index used", inp.wi, "kWh/t", "On the metric tonne basis.")])
    example_badge(key("example"), CHECKS["bond"])
    tabs = result_tabs()
    with tabs.charts:
        chart, curves = laws_chart(inp, duty)
    tables = {"Energy laws": curves}
    rows, equations = bond_rows(inp, duty), bond_equations(inp, duty)
    other_tabs(tabs, "bond", rows, tables, equations)
    finish("bond", bond_inputs(inp), rows, tables, [chart], equations, start, "Bond's law and the energy laws",
           f"Wi {fmt(inp.wi, 'kWh/t')}")


# ---- Shared parts --------------------------------------------------------------------


def other_tabs(tabs: ResultTabs, tool: str, rows: list[tuple], tables: dict[str, pd.DataFrame],
               equations: list[dict]) -> None:
    """The Table, Equations, Model notes and Book check tabs of a tool."""
    with tabs.table:
        st.markdown("**Results**")
        st.dataframe(values_table({name: (value, u) for name, value, u in rows}), hide_index=True,
                     width="content")
        for name, table in tables.items():
            shown = table.rename(columns=unit_symbol)
            st.markdown(f"**{name}**")
            st.dataframe(fmt_table(shown, {c: "percent" for c in shown.columns if c.endswith("(%)")}),
                         hide_index=True, width="stretch")
    with tabs.equations:
        show_equations(equations)
    with tabs.notes:
        st.markdown(NOTES[tool])
    with tabs.check:
        check_panel(CHECKS[tool])


def finish(tool: str, inputs: list[tuple], rows: list[tuple], tables: dict[str, pd.DataFrame],
           charts: list[dict], equations: list[dict], start: float, model: str, extra: str) -> None:
    """The actions and the footer of a tool."""
    seconds = time.perf_counter() - start
    page_actions(PAGE, f"{TITLE}: {TOOLS[tool].lower()}", REFS[tool], inputs, rows, tables=tables,
                 charts=charts, check_ids=CHECKS[tool], equations=equations, sheets=tables, purpose=PURPOSE)
    status_footer(model, REFS[tool], seconds, extra)


SETTINGS = {"power": power_settings, "product": product_settings, "bond": bond_settings}
RESULTS = {"power": show_power, "product": show_product, "bond": show_bond}

page_header(TITLE, PURPOSE, KING_REF, "Comminution",
            ":material/settings:")
start_session()
st.session_state.setdefault(key("tool"), "power")
tool = st.segmented_control("Calculation", list(TOOLS), format_func=TOOLS.get, required=True, key=key("tool"),
                            help="Mill power (King Sec. 5.7), the ball-mill product (King Example 10.3) or "
                                 "Bond's energy law.")
settings_box, results_column = settings_panel()
with settings_box:
    example_button(key("example"), example_values())
    inputs = SETTINGS[tool]()
with results_column:
    RESULTS[tool](inputs)
