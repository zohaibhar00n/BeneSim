"""Thickening and filtration: thickener area and underflow from batch settling, filter
constants from a constant-pressure test and the output of a rotary drum filter (King Sec.
6.1-6.3)."""

import math
import time
from typing import Any, NamedTuple

import numpy as np
import pandas as pd
import streamlit as st

from models.dewatering import (DATA_SETS, EXAMPLE_6_2, T_M2_DAY, FilterFit, Operating, RichardsonZaki,
                               WilhelmNaide, batch_flux, design_thickener, drum_filter, feed_flux_of,
                               fit_filter_test, flux_maximum, load_example_6_2, lowest_underflow,
                               rate_thickener, richardson_zaki_limits, thickener_area, thickener_diameter,
                               underflow_solids)
from ui.charts import line_chart, show_chart
from ui.equations import show_equations, values_table
from ui.format import fmt, fmt_pct, fmt_sci, fmt_table, unit_symbol
from ui.layout import (Kpi, check_panel, example_badge, example_button, kpi_row, page_actions, page_header,
                       result_tabs, section, settings_panel, show_error, status_footer)
from ui.state import page_key

PAGE = "dewatering"
TITLE = "Thickening and filtration"
PURPOSE = "Thickener area and underflow; filter constants and drum filter output"
KING_REF = "King Sec. 6.1-6.3"
TOOLS = {"thickener": "Thickener", "filter": "Filter"}
CHECK_IDS = {"thickener": ["RG-10.1"], "filter": ["EX-6.2a", "EX-6.2b"]}
MODES = {"design": "Design (target underflow)", "rating": "Rating (given area)"}
MODEL_TYPES = {"rz": "Richardson-Zaki", "wn": "Wilhelm-Naide"}
OWN = "own"
DATA_SET_LABELS = {**{name: d.label for name, d in DATA_SETS.items()}, OWN: "Own parameters"}
FLUX_UNIT = "t/(m2 d)"  # fluxes are shown in t/(m2 day) = 86.4 x kg/(m2 s)
CURVE_POINTS = 301
WHAT_IF_POINTS = 30
SPEEDS_RPM = np.linspace(0.1, 5.0, 50)  # rev/min, the axis of the drum what-if
SCI_ABOVE = 1e9  # results this large show in scientific notation

TIME, VOLUME = "Time (s)", "Filtrate volume (m3)"


def model_values(name: str) -> dict[str, Any]:
    """Widget values of the settling constants of a data set (velocities in mm/s, rF in m3/t)."""
    model = DATA_SETS[name].model
    if isinstance(model, RichardsonZaki):
        return {"model_type": "rz", "rz_vtf": model.vtf_m_s * 1000.0, "rz_rf": model.rf_m3_kg * 1000.0,
                "rz_n": model.n}
    terms = list(model.terms) + [(0.0, 1.0)] * (3 - len(model.terms))
    values: dict[str, Any] = {"model_type": "wn", "wn_vt": model.vt_m_s * 1000.0, "wn_c0": model.c0_kg_m3}
    for i, (a, b) in enumerate(terms, start=1):
        values |= {f"wn_a{i}": a, f"wn_b{i}": b}
    return values


# Load book example: the gold ore of King Fig. 6.5 and the filter test of Example 6.2 with the
# reference drum of Prompt 11. The Wilhelm-Naide constants start at coal refuse 1.
EXAMPLE: dict[str, Any] = {
    "tool": "thickener", "data_set": "gold_ore", **model_values("coal_refuse_1"), **model_values("gold_ore"),
    "solids_tph": 100.0, "density": 2.65, "mode": "design", "target_cd": 700.0, "area": 600.0,
    "filter_area": EXAMPLE_6_2["area_m2"], "cs": EXAMPLE_6_2["cs_kg_m3"], "mu": EXAMPLE_6_2["mu_pa_s"] * 1000.0,
    "dp": EXAMPLE_6_2["dp_pa"] / 1000.0, "drum_d": 2.0, "drum_l": 3.0, "angle": 120.0, "speed": 1.0,
    "drum_dp": 60.0,
}
EXAMPLE_TEST = st.cache_data(load_example_6_2, show_spinner=False)().rename(
    columns={"time_s": TIME, "volume_m3": VOLUME})

TEX = {
    "rz": r"V = v_{TF}\,(1 - r_F C)^n",
    "wn": r"\frac{v_T}{V} = 1 + a_1\left(\frac{C}{c_0}\right)^{b_1} + a_2\left(\frac{C}{c_0}\right)^{b_2}"
          r" + a_3\left(\frac{C}{c_0}\right)^{b_3}",
    "flux": r"\psi(C) = C\,V(C)",
    "fmax": r"f_{\max} = \psi(C_I) - C_I\,\psi'(C_I), \qquad \psi''(C_I) = 0",
    "rz_closed": r"C_I = \frac{2}{r_F(n+1)}, \qquad f_{\max} = \frac{4v_{TF}}{r_F}\,"
                 r"\frac{n(n-1)^{n-1}}{(n+1)^{n+1}}",
    "rating": r"f_F = \psi(C_M) - C_M\,\psi'(C_M), \qquad q = -\psi'(C_M), \qquad C_D = \frac{f_F\,C_M}{f_F - \psi(C_M)}",
    "design": r"C_D = C_M - \frac{\psi(C_M)}{\psi'(C_M)}, \qquad A = \frac{\text{solids feed}}{f_F}, \qquad"
              r" D = \sqrt{4A/\pi}",
    "solids": r"x = \frac{C_D}{C_D + (1 - C_D/\rho_s)\,1000}",
    "test": r"\frac{t}{V_f} = \frac{k_1}{2A_c^2}\,V_f + \frac{k_2}{A_c}, \qquad"
            r" \alpha = \frac{k_1\,\Delta P}{\mu\,C_s}, \qquad R_m = \frac{k_2\,\Delta P}{\mu}",
    "drum": r"k_1 q_f^2 + 2k_2 q_f = \frac{\omega}{\pi N}, \qquad k_1 = \frac{\alpha\mu C_s}{\Delta P},"
            r" \qquad k_2 = \frac{\mu R_m}{\Delta P}, \qquad t_s = \frac{\omega}{2\pi N}",
}
NOTES = """
- **Units:** concentrations C in kg/m³, velocities in m/s and solids fluxes in kg/(m² s);
  the page shows fluxes in t/(m² day) (× 86.4).
- **Settling (King Sec. 6.1):** Richardson-Zaki, V = vTF(1 − rF C)^n (Eq. 6.16, n = 4.65 by
  default), or the extended Wilhelm-Naide model, vT/V = 1 + Σ ai (C/c0)^bi (Eq. 6.19). The batch
  flux is ψ(C) = C V(C) (Eq. 6.1). The data sets come from King Fig. 6.5: flocculated quartzite
  (gold ore, Stolz and Scott 1972) and two coal refuses (Wilhelm and Naide 1981).
- **Maximum feed flux (Eq. 6.21):** the tangent to ψ at its inflexion point CI above the flux
  maximum gives fmax = ψ(CI) − CI ψ′(CI). BeneSim finds CI with a bracketing root finder and the
  derivatives by central differences; for Richardson-Zaki the closed forms of Eq. 6.22-6.25 give
  the same values.
- **Rating (Eq. 6.27-6.29):** for a feed flux fF = solids feed/area below fmax, CM > CI solves
  fF = ψ(CM) − CM ψ′(CM); then q = −ψ′(CM) and CD = fF CM/(fF − ψ(CM)). The book prints Eq. 6.28
  upside down; this is the form that follows from its own construction. A feed flux above fmax
  means the thickener is overloaded.
- **Design:** CM solves CD = CM − ψ(CM)/ψ′(CM) for the target CD; the area is solids feed/fF and
  the diameter √(4A/π). The underflow % solids is x = CD/(CD + (1 − CD/ρs) 1000).
- **Filter test (King Sec. 6.3, Eq. 6.55-6.57):** at constant pressure t/Vf is a straight line in
  Vf; k1 = 2 Ac² × slope and k2 = Ac × intercept give the specific cake resistance α = k1 ΔP/(μ Cs)
  and the medium resistance Rm = k2 ΔP/μ.
- **Rotary drum (Eq. 6.58):** the submergence time is ω/(2πN); the filtrate per m² per turn qf
  solves k1 qf² + 2 k2 qf = ω/(πN) with k1 = α μ Cs/ΔP and k2 = μ Rm/ΔP at the drum's pressure
  drop. Filtrate = qf × drum area × N; dry cake = filtrate × Cs.
- **Example 6.2:** the book reads slope 2.54e4 and intercept 17160 from its graph, but then
  multiplies by the area instead of the area squared (k1 = 8.13e3, α = 1.02e11 m/kg). The book
  prints the 11th volume as 0.28, a misprint for 0.22.
"""


def key(name: str) -> str:
    """Widget key on this page."""
    return page_key(PAGE, name)


def example_values() -> dict[str, Any]:
    """Session values of the example: the settings, the test table and a new editor version."""
    version = st.session_state.get(key("version"), 0) + 1
    return {**{key(name): value for name, value in EXAMPLE.items()}, key("version"): version,
            key("test_saved"): EXAMPLE_TEST, key("test_current"): EXAMPLE_TEST}


def start_session() -> None:
    """First run: the example; every run: keep the inputs of hidden widgets."""
    for name, value in EXAMPLE.items():
        st.session_state.setdefault(key(name), value)
        st.session_state[key(name)] = st.session_state[key(name)]
    st.session_state.setdefault(key("version"), 0)
    st.session_state.setdefault(key("test_saved"), EXAMPLE_TEST)


def keep_table() -> None:
    """Tool switch callback: keep the edited test table, as the hidden editor loses its state."""
    if key("test_current") in st.session_state:
        st.session_state[key("test_saved")] = st.session_state[key("test_current")]
    st.session_state[key("version")] += 1


def fill_data_set() -> None:
    """Data set callback: write the chosen data set's constants into the model inputs."""
    name = st.session_state[key("data_set")]
    if name != OWN:
        for field, value in model_values(name).items():
            st.session_state[key(field)] = value


def number(label: str, low: float, high: float, step: float, name: str, help_text: str, fmt_code: str = "%.2f",
           disabled: bool = False) -> None:
    """A number input of this page; the label's unit is shown with symbols."""
    st.number_input(unit_symbol(label), low, high, step=step, format=fmt_code, key=key(name), help=help_text,
                    disabled=disabled)


# ---- Thickener -------------------------------------------------------------------------


class ThickenerInputs(NamedTuple):
    """The thickener settings: settling model, solids feed (t/h), solid density (kg/m3),
    mode, target underflow (kg/m3) and area (m2)."""

    model: RichardsonZaki | WilhelmNaide
    solids_tph: float
    rho_s: float
    mode: str
    target_cd: float
    area: float


def model_settings() -> None:
    """The Model section: data set, model type and its constants."""
    with section("Model", ":material/tune:"):
        st.selectbox("Settling data set", list(DATA_SET_LABELS), format_func=DATA_SET_LABELS.get,
                     key=key("data_set"), on_change=fill_data_set,
                     help="Batch settling data of King Fig. 6.5, or your own constants.")
        fixed = st.session_state[key("data_set")] != OWN
        if fixed:
            st.caption("Choose Own parameters to edit the constants.")
        st.selectbox("Settling model", list(MODEL_TYPES), format_func=MODEL_TYPES.get, key=key("model_type"),
                     disabled=fixed, help="Richardson-Zaki (King Eq. 6.16) or extended Wilhelm-Naide (Eq. 6.19).")
        if st.session_state[key("model_type")] == "rz":
            number("Floc settling velocity vTF (mm/s)", 0.001, 1000.0, 0.01, "rz_vtf",
                   "Settling velocity of a single floc (King Eq. 6.16).", "%.4f", fixed)
            number("Constant rF (m3/t)", 0.001, 100.0, 0.01, "rz_rf",
                   "Floc volume per tonne of solids; 0.973 m³/t = 0.973e-3 m³/kg.", "%.4f", fixed)
            number("Exponent n (-)", 1.01, 20.0, 0.05, "rz_n", "Richardson-Zaki exponent, 4.65 by default.",
                   "%.2f", fixed)
        else:
            wilhelm_naide_settings(fixed)


def wilhelm_naide_settings(fixed: bool) -> None:
    """The constants of the extended Wilhelm-Naide model."""
    number("Settling velocity vT (mm/s)", 0.001, 1000.0, 0.1, "wn_vt", "Settling velocity at infinite dilution.",
           "%.4f", fixed)
    number("Reference concentration c0 (kg/m3)", 1.0, 10000.0, 10.0, "wn_c0",
           "Concentration that scales C in King Eq. 6.19.", "%.1f", fixed)
    for i in (1, 2, 3):
        left, right = st.columns(2)
        with left:
            number(f"a{i} (-)", 0.0, 1e9, 1.0, f"wn_a{i}", f"Coefficient of term {i}; 0 leaves the term out.",
                   "%g", fixed)
        with right:
            number(f"b{i} (-)", 0.01, 50.0, 0.1, f"wn_b{i}", f"Exponent of term {i}.", "%g", fixed)


def thickener_settings() -> dict[str, Any]:
    """The thickener settings: feed, operating conditions and model."""
    with section("Feed", ":material/input:"):
        number("Solids feed (t/h)", 0.1, 100000.0, 10.0, "solids_tph", "Dry solids fed to the thickener.", "%.2f")
        number("Solid density (t/m3)", 1.0, 20.0, 0.05, "density", "Density of the solids, for the underflow "
               "% solids.", "%.3f")
    with section("Operating conditions", ":material/settings:"):
        st.radio("Calculation mode", list(MODES), format_func=MODES.get, key=key("mode"), horizontal=True,
                 help="Design: the area for a target underflow. Rating: the underflow of a given area.")
        if st.session_state[key("mode")] == "design":
            number("Target underflow concentration (kg/m3)", 1.0, 20000.0, 10.0, "target_cd",
                   "Solids concentration wanted in the underflow.", "%.1f")
        else:
            number("Thickener area (m2)", 0.1, 1e6, 10.0, "area", "Settling area of the thickener.", "%.1f")
    model_settings()
    return {name: st.session_state[key(name)] for name in EXAMPLE}


def read_model(s: dict[str, Any]) -> RichardsonZaki | WilhelmNaide:
    """The settling model of the settings (velocities from mm/s to m/s, rF from m3/t to m3/kg)."""
    if s["model_type"] == "rz":
        return RichardsonZaki(s["rz_vtf"] / 1000.0, s["rz_rf"] / 1000.0, float(s["rz_n"]))
    terms = tuple((float(s[f"wn_a{i}"]), float(s[f"wn_b{i}"])) for i in (1, 2, 3) if s[f"wn_a{i}"] > 0)
    return WilhelmNaide(s["wn_vt"] / 1000.0, float(s["wn_c0"]), terms)


def read_thickener(s: dict[str, Any]) -> ThickenerInputs:
    """The thickener settings as model inputs (solid density from t/m3 to kg/m3)."""
    return ThickenerInputs(read_model(s), float(s["solids_tph"]), 1000.0 * float(s["density"]), s["mode"],
                           float(s["target_cd"]), float(s["area"]))


class Thickener(NamedTuple):
    """A solved thickener: operating point, area (m2), diameter (m), underflow solids
    (fraction), minimum area (m2) and the flux maximum (kg/m3, kg/(m2 s))."""

    point: Operating
    area: float
    diameter: float
    solids: float
    min_area: float
    peak: tuple[float, float]


def solve_thickener(inp: ThickenerInputs) -> Thickener:
    """Design or rate the thickener."""
    if inp.mode == "design":
        point = design_thickener(inp.model, inp.target_cd)
        area = thickener_area(inp.solids_tph, point.feed_flux)
    else:
        area = inp.area
        point = rate_thickener(inp.model, feed_flux_of(inp.solids_tph, area))
    return Thickener(point, area, thickener_diameter(area), underflow_solids(point.cd, inp.rho_s),
                     thickener_area(inp.solids_tph, point.fmax), flux_maximum(inp.model))


def curve_end(inp: ThickenerInputs, point: Operating) -> float:
    """Upper end of the curves (kg/m3): a quarter beyond CD, inside the model's range."""
    return min(0.98 * inp.model.c_max, 1.25 * point.cd)


def flux_chart(inp: ThickenerInputs, r: Thickener) -> dict:
    """King Fig. 6.4 style: the flux curve, the tangent operating line and CI, CM and CD."""
    p = r.point
    c = np.linspace(0.0, curve_end(inp, p), CURVE_POINTS)
    series = {
        "Batch flux ψ": {"y": T_M2_DAY * batch_flux(inp.model, c), "role": "product1"},
        "Operating line": {"x": [0.0, p.cd], "y": [T_M2_DAY * p.feed_flux, 0.0], "role": "product2", "dash": True},
        "Inflexion CI": {"x": [p.ci], "y": [T_M2_DAY * float(batch_flux(inp.model, p.ci))], "role": "extra",
                         "markers": True},
        "Tangent point CM": {"x": [p.cm], "y": [T_M2_DAY * float(batch_flux(inp.model, p.cm))],
                             "role": "product3", "markers": True},
        "Underflow CD": {"x": [p.cd], "y": [0.0], "role": "feed", "markers": True},
    }
    fig, data = line_chart(c, series, "Solids concentration (kg/m3)", f"Solids flux ({FLUX_UNIT})",
                           title="Batch flux curve and operating line")
    show_chart(fig, data, key=key("chart_flux"))
    return data


def velocity_chart(inp: ThickenerInputs, r: Thickener) -> dict:
    """Settling velocity against concentration, log axes."""
    c = np.geomspace(1.0, curve_end(inp, r.point), CURVE_POINTS)
    series = {"Settling velocity": {"y": 1000.0 * inp.model.velocity(c), "role": "product1"}}
    fig, data = line_chart(c, series, "Solids concentration (kg/m3)", "Settling velocity (mm/s)", log_x=True,
                           log_y=True, title="Hindered settling velocity against concentration")
    show_chart(fig, data, key=key("chart_velocity"))
    return data


def what_if(inp: ThickenerInputs, r: Thickener) -> pd.DataFrame:
    """Area (and diameter) against the target underflow, from the lowest underflow up."""
    low = lowest_underflow(inp.model)
    high = min(0.98 * inp.model.c_max, max(1.3 * low, 1.1 * r.point.cd))
    rows = []
    for cd in np.linspace(1.002 * low, high, WHAT_IF_POINTS):
        area = thickener_area(inp.solids_tph, design_thickener(inp.model, float(cd)).feed_flux)
        rows.append({"Target underflow (kg/m3)": cd, "Area (m2)": area, "Diameter (m)": thickener_diameter(area)})
    return pd.DataFrame(rows)


def what_if_chart(r: Thickener, table: pd.DataFrame) -> dict:
    """Area against the target underflow, with this thickener marked."""
    series = {"Area": {"y": table["Area (m2)"], "role": "product1"},
              "This thickener": {"x": [r.point.cd], "y": [r.area], "role": "extra", "markers": True}}
    fig, data = line_chart(table["Target underflow (kg/m3)"], series, "Target underflow concentration (kg/m3)",
                           "Thickener area (m2)", title="What if: area against target underflow")
    show_chart(fig, data, key=key("chart_what_if"))
    return data


def flux_table(inp: ThickenerInputs, r: Thickener) -> pd.DataFrame:
    """Settling velocity and batch flux at 31 concentrations."""
    c = np.linspace(0.0, curve_end(inp, r.point), 31)
    return pd.DataFrame({"Concentration (kg/m3)": c, "Settling velocity (mm/s)": 1000.0 * inp.model.velocity(c),
                         f"Batch flux ({FLUX_UNIT})": T_M2_DAY * batch_flux(inp.model, c)})


def thickener_rows(inp: ThickenerInputs, r: Thickener) -> list[tuple]:
    """The thickener's results, for the table, the report and Excel."""
    p = r.point
    return [("Maximum feed flux fmax", T_M2_DAY * p.fmax, FLUX_UNIT), ("Feed flux fF", T_M2_DAY * p.feed_flux, FLUX_UNIT),
            ("Thickener area", r.area, "m2"), ("Diameter", r.diameter, "m"), ("Minimum area", r.min_area, "m2"),
            ("Inflexion CI", p.ci, "kg/m3"), ("Critical concentration CM", p.cm, "kg/m3"),
            ("Underflow concentration CD", p.cd, "kg/m3"), ("Underflow solids", 100.0 * r.solids, "%"),
            ("Underflow flux q", p.q, "m/s"), ("Underflow", inp.solids_tph / p.cd * 1000.0, "m3/h"),
            ("Flux maximum at", r.peak[0], "kg/m3"), ("Largest batch flux", T_M2_DAY * r.peak[1], FLUX_UNIT)]


def thickener_input_rows(inp: ThickenerInputs, s: dict[str, Any]) -> list[tuple]:
    """The thickener settings, for the report and Excel."""
    rows = [("Settling data set", DATA_SET_LABELS[s["data_set"]], ""),
            ("Settling model", MODEL_TYPES[s["model_type"]], "")]
    if s["model_type"] == "rz":
        rows += [("vTF", s["rz_vtf"], "mm/s"), ("rF", s["rz_rf"], "m3/t"), ("n", s["rz_n"], "")]
    else:
        rows += [("vT", s["wn_vt"], "mm/s"), ("c0", s["wn_c0"], "kg/m3")]
        rows += [(f"a{i}, b{i}", f"{fmt(s[f'wn_a{i}'])}, {fmt(s[f'wn_b{i}'])}", "") for i in (1, 2, 3)]
    rows += [("Solids feed", inp.solids_tph, "t/h"), ("Solid density", inp.rho_s, "kg/m3"),
             ("Calculation mode", MODES[inp.mode], "")]
    return rows + ([("Target underflow", inp.target_cd, "kg/m3")] if inp.mode == "design"
                   else [("Thickener area", inp.area, "m2")])


def thickener_equations(inp: ThickenerInputs, r: Thickener) -> list[dict]:
    """Each step of the thickener calculation with its numbers."""
    p, rz = r.point, isinstance(inp.model, RichardsonZaki)
    steps = [{"label": "Richardson-Zaki settling (King Eq. 6.16)" if rz else
              "Extended Wilhelm-Naide settling (King Eq. 6.19)", "latex": TEX["rz" if rz else "wn"], "values": {}},
             {"label": "Batch flux (King Eq. 6.1)", "latex": TEX["flux"],
              "values": {"Flux maximum at": (r.peak[0], "kg/m3"), "ψ max": (T_M2_DAY * r.peak[1], FLUX_UNIT)}},
             {"label": "Maximum feed flux (King Eq. 6.21)", "latex": TEX["fmax"],
              "values": {"CI": (p.ci, "kg/m3"), "fmax": (T_M2_DAY * p.fmax, FLUX_UNIT)}}]
    if rz:
        ci, fmax = richardson_zaki_limits(inp.model.vtf_m_s, inp.model.rf_m3_kg, inp.model.n)
        steps.append({"label": "Richardson-Zaki closed forms (King Eq. 6.22-6.25)", "latex": TEX["rz_closed"],
                      "values": {"CI": (ci, "kg/m3"), "fmax": (T_M2_DAY * fmax, FLUX_UNIT)}})
    steps += [{"label": "Operating point (King Eq. 6.27-6.29)", "latex": TEX["rating"],
               "values": {"fF": (T_M2_DAY * p.feed_flux, FLUX_UNIT), "CM": (p.cm, "kg/m3"), "q": (p.q, "m/s"),
                          "CD": (p.cd, "kg/m3")}},
              {"label": "Area and diameter", "latex": TEX["design"],
               "values": {"A": (r.area, "m2"), "D": (r.diameter, "m")}},
              {"label": "Underflow % solids", "latex": TEX["solids"],
               "values": {"ρs": (inp.rho_s, "kg/m3"), "x": fmt_pct(r.solids)}}]
    return steps


def thickener_cards(inp: ThickenerInputs, r: Thickener) -> None:
    """The five thickener cards; the middle two depend on the mode."""
    p = r.point
    if inp.mode == "design":
        middle = [Kpi("Thickener area", r.area, "m2", help=f"Minimum area {fmt(r.min_area, 'm2')} at fmax."),
                  Kpi("Diameter", r.diameter, "m", help="Diameter of a round thickener of this area.")]
    else:
        middle = [Kpi("Underflow concentration", p.cd, "kg/m3", help="Solids concentration of the underflow CD."),
                  Kpi("Underflow solids", fmt_pct(r.solids), help="Solids in the underflow, % by mass.")]
    kpi_row([Kpi("Maximum feed flux", T_M2_DAY * p.fmax, FLUX_UNIT,
                 help=f"fmax = {fmt(p.fmax, 'kg/(m2 s)')}; minimum area {fmt(r.min_area, 'm2')}."),
             *middle,
             Kpi("Critical concentration CM", p.cm, "kg/m3", help="Where the operating line touches the flux curve."),
             Kpi("Underflow flux q", fmt_sci(p.q, "m/s"), help="Volume flux of the underflow, −ψ′(CM).")])
    example_badge(key("example"), CHECK_IDS["thickener"])


def thickener_results(s: dict[str, Any]) -> None:
    """Cards, tabs, actions and footer of the thickener."""
    start = time.perf_counter()
    try:
        inp = read_thickener(s)
        r = solve_thickener(inp)
        targets = what_if(inp, r)
    except ValueError as exc:
        show_error(exc)
        return
    thickener_cards(inp, r)
    tabs = result_tabs()
    with tabs.charts:
        charts = [flux_chart(inp, r), velocity_chart(inp, r), what_if_chart(r, targets)]
    tables = {"Flux curve": flux_table(inp, r), "What if target underflow": targets}
    steps = thickener_equations(inp, r)
    rows = thickener_rows(inp, r)
    with tabs.table:
        show_tables(rows, tables)
    with tabs.equations:
        show_equations(steps)
    with tabs.notes:
        st.markdown(NOTES)
    with tabs.check:
        check_panel(CHECK_IDS["thickener"])
    page_actions(PAGE, f"{TITLE}: thickener", KING_REF, thickener_input_rows(inp, s), rows, tables=tables,
                 charts=charts, check_ids=CHECK_IDS["thickener"], equations=steps, sheets=tables,
                 purpose=PURPOSE)
    status_footer(f"Batch flux theory, {MODEL_TYPES[s['model_type']]} settling", KING_REF,
                  time.perf_counter() - start, MODES[inp.mode].split(" (")[0].lower())


# ---- Filter ----------------------------------------------------------------------------


class FilterInputs(NamedTuple):
    """The filter settings in SI: test times (s) and volumes (m3), filter area (m2), Cs
    (kg/m3), viscosity (Pa s), test pressure drop (Pa), drum diameter and length (m),
    submerged angle (deg), speed (rev/min) and drum pressure drop (Pa)."""

    t: np.ndarray
    v: np.ndarray
    area: float
    cs: float
    mu: float
    dp: float
    drum_d: float
    drum_l: float
    angle: float
    speed: float
    drum_dp: float

    def drum(self, fit: FilterFit, speed_rpm: float | None = None) -> Any:
        """The drum at this speed (rev/min) or another one, with the fitted alpha and Rm."""
        rpm = speed_rpm or self.speed
        return drum_filter(self.drum_d, self.drum_l, math.radians(self.angle), rpm / 60.0, self.drum_dp,
                           fit.alpha, fit.rm, self.mu, self.cs)


def filter_settings() -> pd.DataFrame:
    """The filter settings: test data and constants, then the drum."""
    with section("Feed", ":material/input:"):
        st.caption("Constant-pressure filter test: filtrate volume collected by each time. The example is "
                   "King Example 6.2 (the 11th volume read as 0.22, a misprint of 0.28 in the book).")
        table = st.data_editor(st.session_state[key("test_saved")], num_rows="dynamic", hide_index=True,
                               width="stretch", key=key(f"test_{st.session_state[key('version')]}"),
                               column_config={
                                   TIME: st.column_config.NumberColumn(TIME, help="Time from the start of "
                                                                       "filtration (s).", min_value=0.0),
                                   VOLUME: st.column_config.NumberColumn(unit_symbol(VOLUME), help="Filtrate "
                                                                         "collected by then (m³).", min_value=0.0,
                                                                         format="%.4f")})
        st.session_state[key("test_current")] = table
        number("Cake per filtrate Cs (kg/m3)", 0.01, 5000.0, 1.0, "cs", "Dry cake per m³ of filtrate.", "%.2f")
        number("Filtrate viscosity (mPa s)", 0.01, 1000.0, 0.1, "mu", "Viscosity of the filtrate; water at "
               "20 °C is about 1 mPa s.", "%.3f")
    with section("Equipment", ":material/view_week:"):
        number("Test filter area (m2)", 0.0001, 100.0, 0.01, "filter_area", "Filter area Ac of the test.", "%.4f")
        number("Drum diameter (m)", 0.1, 10.0, 0.1, "drum_d", "Diameter of the rotary drum filter.", "%.2f")
        number("Drum length (m)", 0.1, 20.0, 0.1, "drum_l", "Face length of the drum.", "%.2f")
    with section("Operating conditions", ":material/settings:"):
        number("Test pressure drop (kPa)", 1.0, 2000.0, 10.0, "dp", "Pressure drop of the filter test.", "%.1f")
        number("Submerged angle (deg)", 1.0, 359.0, 5.0, "angle", "Angle of the drum below the slurry level.",
               "%.1f")
        number("Drum speed (rev/min)", 0.01, 20.0, 0.1, "speed", "Rotation speed of the drum.", "%.2f")
        number("Drum pressure drop (kPa)", 1.0, 100.0, 5.0, "drum_dp", "Vacuum across the drum's cake and cloth.",
               "%.1f")
    return table


def read_filter(table: pd.DataFrame) -> FilterInputs:
    """The filter settings in SI (viscosity mPa s to Pa s, pressures kPa to Pa)."""
    rows = table[[TIME, VOLUME]].apply(pd.to_numeric, errors="coerce").dropna().sort_values(TIME)
    s = {name: float(st.session_state[key(name)]) for name in
         ("filter_area", "cs", "mu", "dp", "drum_d", "drum_l", "angle", "speed", "drum_dp")}
    return FilterInputs(rows[TIME].to_numpy(float), rows[VOLUME].to_numpy(float), s["filter_area"], s["cs"],
                        s["mu"] / 1000.0, s["dp"] * 1000.0, s["drum_d"], s["drum_l"], s["angle"], s["speed"],
                        s["drum_dp"] * 1000.0)


def test_chart(inp: FilterInputs, fit: FilterFit) -> dict:
    """t/V against V: the test points and the fitted straight line."""
    v = np.linspace(0.0, 1.05 * inp.v.max(), 101)
    series = {"Fitted line": {"y": fit.slope * v + fit.intercept, "role": "product1"},
              "Filter test": {"x": inp.v, "y": inp.t / inp.v, "role": "feed", "markers": True}}
    fig, data = line_chart(v, series, "Filtrate volume V (m3)", "t/V (s/m3)",
                           title="Filter test: t/V against filtrate volume")
    show_chart(fig, data, key=key("chart_test"))
    return data


def speed_table(inp: FilterInputs, fit: FilterFit) -> pd.DataFrame:
    """Drum output from 0.1 to 5 rev/min."""
    results = [inp.drum(fit, float(n)) for n in SPEEDS_RPM]
    return pd.DataFrame({"Drum speed (rev/min)": SPEEDS_RPM, "Submergence time (s)": [d.submergence_s for d in results],
                         "Filtrate (m3/h)": [d.filtrate_m3_h for d in results],
                         "Dry cake (kg/h)": [d.cake_kg_h for d in results]})


def speed_chart(inp: FilterInputs, table: pd.DataFrame, filtrate: float) -> dict:
    """Drum filtrate against speed, with this drum marked."""
    series = {"Filtrate": {"y": table["Filtrate (m3/h)"], "role": "product1"},
              "This drum": {"x": [inp.speed], "y": [filtrate], "role": "extra", "markers": True}}
    fig, data = line_chart(table["Drum speed (rev/min)"], series, "Drum speed (rev/min)", "Filtrate (m3/h)",
                           title="Drum output against speed")
    show_chart(fig, data, key=key("chart_speed"))
    return data


def test_table(inp: FilterInputs, fit: FilterFit) -> pd.DataFrame:
    """The test data with t/V and the fitted line."""
    return pd.DataFrame({TIME: inp.t, VOLUME: inp.v, "t/V (s/m3)": inp.t / inp.v,
                         "Fitted t/V (s/m3)": fit.slope * inp.v + fit.intercept})


def filter_rows(fit: FilterFit, drum: Any) -> list[tuple]:
    """The filter's results, for the table, the report and Excel."""
    return [("Slope", fit.slope, "s/m6"), ("Intercept", fit.intercept, "s/m3"), ("k1", fit.k1, "s/m2"),
            ("k2", fit.k2, "s/m"), ("Specific cake resistance alpha", fit.alpha, "m/kg"),
            ("Medium resistance Rm", fit.rm, "1/m"), ("R2 of the line", fit.r2, ""),
            ("Submergence time", drum.submergence_s, "s"), ("Filtrate per m2 per turn qf", drum.qf_m3_m2, "m3/m2"),
            ("Drum area", drum.area_m2, "m2"), ("Drum filtrate", drum.filtrate_m3_h, "m3/h"),
            ("Drum dry cake", drum.cake_kg_h, "kg/h")]


def filter_input_rows(inp: FilterInputs) -> list[tuple]:
    """The filter settings, for the report and Excel."""
    return [("Test points", len(inp.t), ""), ("Test filter area", inp.area, "m2"), ("Cake per filtrate Cs", inp.cs,
            "kg/m3"), ("Filtrate viscosity", inp.mu, "Pa s"), ("Test pressure drop", inp.dp, "Pa"),
            ("Drum diameter", inp.drum_d, "m"), ("Drum length", inp.drum_l, "m"),
            ("Submerged angle", inp.angle, "deg"), ("Drum speed", inp.speed, "rev/min"),
            ("Drum pressure drop", inp.drum_dp, "Pa")]


def filter_equations(inp: FilterInputs, fit: FilterFit, drum: Any) -> list[dict]:
    """Each step of the filter calculation with its numbers."""
    return [{"label": "Constant-pressure filter test (King Eq. 6.55-6.57)", "latex": TEX["test"],
             "values": {"Slope": (fit.slope, "s/m6"), "Intercept": (fit.intercept, "s/m3"), "k1": (fit.k1, "s/m2"),
                        "k2": (fit.k2, "s/m"), "α": (fmt_sci(fit.alpha), "m/kg"), "Rm": (fmt_sci(fit.rm), "1/m")}},
            {"label": "Rotary drum filter (King Eq. 6.58)", "latex": TEX["drum"],
             "values": {"ω": (math.radians(inp.angle), "rad"), "N": (inp.speed / 60.0, "rev/s"),
                        "ts": (drum.submergence_s, "s"), "qf": (drum.qf_m3_m2, "m3/m2")}}]


def filter_results(table: pd.DataFrame) -> None:
    """Cards, tabs, actions and footer of the filter."""
    start = time.perf_counter()
    try:
        inp = read_filter(table)
        fit = fit_filter_test(inp.t, inp.v, inp.area, inp.cs, inp.mu, inp.dp)
        drum = inp.drum(fit)
        speeds = speed_table(inp, fit)
    except ValueError as exc:
        show_error(exc)
        return
    kpi_row([Kpi("Slope", fit.slope, "s/m6", help="Slope of t/V against V, k1/(2 Ac²)."),
             Kpi("Intercept", fit.intercept, "s/m3", help="Intercept of t/V against V, k2/Ac."),
             Kpi("Cake resistance α", fmt_sci(fit.alpha, "m/kg"), help="Specific cake resistance."),
             Kpi("Medium resistance Rm", fmt_sci(fit.rm, "1/m"), help="Resistance of the filter cloth."),
             Kpi("Drum filtrate", drum.filtrate_m3_h, "m3/h",
                 help=f"Dry cake {fmt(drum.cake_kg_h, 'kg/h')} from the rotary drum.")])
    example_badge(key("example"), CHECK_IDS["filter"], ignore=[key("tool")])
    tabs = result_tabs()
    with tabs.charts:
        charts = [test_chart(inp, fit), speed_chart(inp, speeds, drum.filtrate_m3_h)]
    tables = {"Filter test": test_table(inp, fit), "What if drum speed": speeds}
    steps = filter_equations(inp, fit, drum)
    rows = filter_rows(fit, drum)
    with tabs.table:
        show_tables(rows, tables)
    with tabs.equations:
        show_equations(steps)
    with tabs.notes:
        st.markdown(NOTES)
    with tabs.check:
        check_panel(CHECK_IDS["filter"])
    page_actions(PAGE, f"{TITLE}: filter", KING_REF, filter_input_rows(inp), rows, tables=tables, charts=charts,
                 check_ids=CHECK_IDS["filter"], equations=steps, sheets=tables, purpose=PURPOSE)
    status_footer("Constant-pressure filtration and rotary drum", KING_REF, time.perf_counter() - start)


def show_tables(rows: list[tuple], tables: dict[str, pd.DataFrame]) -> None:
    """Table tab: the results, then each table."""
    st.markdown("**Results**")
    shown = {name: (fmt_sci(value) if isinstance(value, float) and abs(value) >= SCI_ABOVE else value, u)
             for name, value, u in rows}
    st.dataframe(values_table(shown), hide_index=True, width="content")
    for name, table in tables.items():
        st.markdown(f"**{name}**")
        st.dataframe(fmt_table(table.rename(columns=unit_symbol)), hide_index=True, width="stretch")


page_header(TITLE, PURPOSE, KING_REF,
            "Separation", ":material/filter_alt:")
start_session()
tool = st.segmented_control("Calculation", list(TOOLS), format_func=TOOLS.get, required=True, key=key("tool"),
                            on_change=keep_table, help="Size or rate a thickener, or fit a filter test and "
                            "simulate a rotary drum filter.")
settings_box, results_column = settings_panel()
with settings_box:
    example_button(key("example"), example_values())
    if tool == "thickener":
        thickener_values = thickener_settings()
    else:
        test_data = filter_settings()
with results_column:
    if tool == "thickener":
        thickener_results(thickener_values)
    else:
        filter_results(test_data)
