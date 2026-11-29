"""Magnetic separation (King Ch. 8): the force on a particle near a saturated wire, a magnetic
circuit, the drum separator of Hopstock and the WHIMS recovery of Dobby and Finch."""

import math
import time
from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd
import streamlit as st

from models.magnetic import (DOBBY_FINCH, DRUM_REFERENCE, EXAMPLE_8_1, EXAMPLE_8_2, PRODUCTS, Circuit, DrumParticle,
                             WireForce, drum_capacity, drum_force_density, drum_particle, example_8_2_parts,
                             magnetic_circuit, magnetic_drum, magnetite_feed, rpm_to_rad_s, volume_susceptibility,
                             whims_limits, whims_recovery, wire_field_squared, wire_force)
from models.stream import Stream
from ui.charts import bar_chart, line_chart, show_chart
from ui.equations import show_equations, values_table
from ui.flowsheet_builder import example_feed
from ui.format import fmt, fmt_pct, fmt_table, unit_symbol
from ui.inputs import stored_streams
from ui.layout import (Kpi, check_panel, example_badge, example_button, kpi_row, page_actions, page_header,
                       result_tabs, section, settings_panel, show_error, status_footer)
from ui.state import page_key

PAGE = "magnetic"
TITLE = "Magnetic separation"
PURPOSE = "Magnetic force on a particle, magnetic circuits, drum separators and WHIMS recovery"
KING_REF = "King Ch. 8, Eq. 8.25-8.53"
REFS = {"force": "King Sec. 8.1, Eq. 8.25-8.29, Example 8.1", "circuit": "King Sec. 8.2, Eq. 8.30-8.34, Example 8.2",
        "drum": "King Sec. 8.3, Eq. 8.37-8.50", "whims": "King Sec. 8.4, Eq. 8.51-8.53"}
TOOLS = {"force": "Force on a particle", "circuit": "Magnetic circuit", "drum": "Drum separator", "whims": "WHIMS"}
CHECKS = {"force": ["EX-8.1"], "circuit": ["EX-8.2"], "drum": ["RG-12.1"], "whims": []}
SOURCES = {"kappa": "Volume susceptibility κ", "chi": "Density and mass susceptibility χ"}
PRODUCT_TITLES = {"magnetics": "Magnetics", "middlings": "Middlings", "tailing": "Tailing"}
PRODUCT_ROLES = {"magnetics": "product1", "middlings": "product2", "tailing": "product3"}
DRUM_FEED = "Magnetite feed (King Table 3.1 grades)"
CURVE_POINTS = 401
SPEED_POINTS = 121
WIRE_SPAN = 5.0  # the force chart runs from the wire surface to 5 wire radii
WHIMS_SPAN = 100.0  # the WHIMS chart runs from M50/100 to 100 M50
WHIMS_REFERENCE = (0.1, 0.5, 1.0, 2.0, 10.0)  # ML/M50 of the Prompt 19 test

# Starting values = Load book example: Examples 8.1 and 8.2, the drum reference case of Prompt 19
# and the WHIMS of Dobby and Finch. chi starts at kappa/density of Example 8.1 with the reference
# magnetite density; the capacity inputs are assumed values (docs/QUESTIONS.md).
EXAMPLE: dict[str, Any] = {
    "d_um": 1e6 * EXAMPLE_8_1["d_m"], "source": "kappa", "kappa": EXAMPLE_8_1["kappa"],
    "density": DRUM_REFERENCE["rho_mineral"], "chi": EXAMPLE_8_1["kappa"] / DRUM_REFERENCE["rho_mineral"],
    "a_mm": 1e3 * EXAMPLE_8_1["a_m"], "hs": EXAMPLE_8_1["Hs"], "h0": EXAMPLE_8_1["H0"],
    "r_mm": 1e3 * EXAMPLE_8_1["r_m"],
    "phi_deg": math.degrees(EXAMPLE_8_1["phi_rad"]), "n": 0.333,
    "b_t": EXAMPLE_8_2["B_T"], "gap_mm": 1e3 * EXAMPLE_8_2["gap_m"], "width_cm": 1e2 * EXAMPLE_8_2["width_m"],
    "depth_cm": 1e2 * EXAMPLE_8_2["depth_m"], "path_cm": 1e2 * EXAMPLE_8_2["path_m"], "mu_r": EXAMPLE_8_2["mu_r"],
    "turns": int(EXAMPLE_8_2["turns"]),
    "R_m": DRUM_REFERENCE["R_m"], "phi0_rad": DRUM_REFERENCE["phi0_rad"], "H0_A_m": DRUM_REFERENCE["H0_A_m"],
    "speed_rpm": DRUM_REFERENCE["speed_rpm"], "phi_T_deg": DRUM_REFERENCE["phi_T_deg"],
    "kappa_mineral": DRUM_REFERENCE["kappa_mineral"], "rho_mineral": DRUM_REFERENCE["rho_mineral"],
    "rho_gangue": DRUM_REFERENCE["rho_gangue"], "content_pct": 2.0, "drum_feed": DRUM_FEED,
    "speed_max": 150.0, "rho_b": 1600.0, "layer_mm": 10.0,
    "slope": DOBBY_FINCH["B"], "m50": DOBBY_FINCH["M50"], "ml": DOBBY_FINCH["M50"],
}
DEFAULTS: dict[str, Any] = {"tool": "force", **EXAMPLE}

TEX = {
    "kappa": r"\kappa = \rho_p\,\chi",
    "vm": r"V_m = \frac{0.5\,v_p\,\kappa}{1 + \kappa N}",
    "composite": r"V_m = \sum_i \frac{0.5\,v_i\,v_p\,\kappa_i}{1 + N\kappa_p}, \qquad \kappa_p = \sum_i v_i\kappa_i",
    "force": r"F = V_m f_m, \qquad f_m = \mu_0\,\nabla(H^2)",
    "wire": r"H^2 = \left(\frac{H_s a^2}{r^2} + H_0\right)^2\cos^2\phi + \left(\frac{H_s a^2}{r^2} - H_0\right)^2"
            r"\sin^2\phi",
    "gradient": r"\frac{\partial H^2}{\partial r} = -\frac{4w}{r}\left(w + H_0\cos 2\phi\right), \quad"
                r" \frac{1}{r}\frac{\partial H^2}{\partial\phi} = -\frac{4wH_0\sin 2\phi}{r}, \quad"
                r" w = \frac{H_s a^2}{r^2}",
    "flux": r"\Phi = B\,A_{gap}",
    "ampere_turns": r"NI = \Phi\sum_i \frac{l_i}{a_i\,\mu_0\,\mu_{r,i}}, \qquad I = \frac{NI}{N}",
    "fm_drum": r"f_m = \frac{2\pi\mu_0 H_0^2}{\phi_0 R}",
    "critical": r"\omega_c = \left(\frac{2\pi V_m\mu_0}{\phi_0\rho_p v_p}\right)^{0.5}\frac{H_0}{R}",
    "detach": r"\sin\phi_d = \frac{V_m f_m}{\rho_p v_p g} - \frac{\omega^2 R}{g}",
    "capacity": r"\text{capacity per metre} = \omega R \rho_b b",
    "whims": r"R_M = 0.5 + B\log_{10}\frac{M_L}{M_{50}}, \quad M_{50}10^{-0.45/B} \le M_L \le M_{50}10^{0.45/B};"
             r" \quad 0.05 \text{ below}, \; 0.95 \text{ above}",
}
NOTES = """
- **Units:** the models work in SI units with μ0 = 4π × 10⁻⁷ H/m and g = 9.81 m/s².
- **Magnetic force (King Sec. 8.1, Eq. 8.25-8.29):** κ = ρp χ (Eq. 8.25); the magnetic volume
  Vm = 0.5 vp κ/(1 + κN) (Eq. 8.26), N = 0.333 for a sphere; F = Vm fm with fm = μ0 ∇(H²)
  (Eq. 8.27-8.28). In a composite particle component i adds 0.5 vi vp κi/(1 + Nκp) (Eq. 8.29).
- **Field near a saturated wire (King Example 8.1):** H² = (Hs a²/r² + H0)² cos²φ + (Hs a²/r² − H0)² sin²φ;
  the gradient is the derivative of this H².
- **Magnetic circuit (King Sec. 8.2, Eq. 8.30-8.34):** Φ = B × gap area; ampere-turns = Φ × the sum of
  l/(a μ0 μr) over the parts of the circuit; current = ampere-turns/turns. The iron path is the whole
  path less the gap.
- **Drum separator (Hopstock, King Sec. 8.3, Eq. 8.37-8.50):** fm = 2πμ0H0²/(φ0R) at the drum surface
  (Eq. 8.42); the critical speed (Eq. 8.46) and the detachment angle sin φd = Vm fm/(ρp vp g) − ω²R/g
  (Eq. 8.47). sin φd ≥ 1: the particle stays on the drum and goes to the magnetics; φd below the tailing
  splitter angle φT: tailing; between φT and 90°: middlings. The split does not depend on particle size.
  Capacity per metre of drum width = ωRρb b (Eq. 8.49).
- **Particle types on the drum:** κ = density × χ from the type's "chi", or, for the grade classes of the
  Liberation page, the composite rule with the grade as the volume fraction of a magnetic mineral of the
  given κ; other types are non-magnetic.
- **WHIMS (Dobby and Finch, King Sec. 8.4, Eq. 8.51-8.53):** RM = 0.5 + B log10(ML/M50) between
  M50 10^(−0.45/B) and M50 10^(0.45/B); 0.05 below and 0.95 above. Their machine: β 1.8, B 0.383,
  M50 2.63 × 10⁻².
- **Book example:** King Examples 8.1 and 8.2; the drum is the Prompt 19 reference case (assumed values):
  R 0.3 m, φ0 0.2 rad, H0 8 × 10⁴ A/m, magnetite (κ 3.0, 5180 kg/m³) in gangue (2650 kg/m³).
"""


def key(name: str) -> str:
    """Widget key on this page."""
    return page_key(PAGE, name)


def value(name: str) -> Any:
    """A setting from the session."""
    return st.session_state[key(name)]


def number(name: str) -> float:
    """A number setting from the session."""
    return float(value(name))


def start_session() -> None:
    """Put the starting values into the session once and keep the hidden inputs."""
    for name, start in DEFAULTS.items():
        st.session_state.setdefault(key(name), start)
        st.session_state[key(name)] = st.session_state[key(name)]


def number_input(label: str, low: float, high: float, step: float, name: str, help_text: str,
                 fmt_string: str = "%.4g") -> None:
    """A number input with its unit symbols, range, step and help text."""
    st.number_input(unit_symbol(label), low, high, step=step, format=fmt_string, key=key(name), help=help_text)


# ---- force on a particle ------------------------------------------------------------------------


def force_settings() -> None:
    """Particle, wire, field and model of the force tool."""
    with section("Feed", ":material/input:"):
        number_input("Particle diameter (um)", 0.1, 1.0e5, 10.0, "d_um", "Diameter of the spherical particle.")
        source = st.segmented_control("Susceptibility given as", list(SOURCES), format_func=SOURCES.get,
                                      required=True, key=key("source"), help="κ directly, or κ = ρp χ (King Eq. 8.25).")
        if source == "kappa":
            number_input("Volume susceptibility κ (-)", 0.0, 100.0, 1e-4, "kappa", "SI volume susceptibility.", "%.4e")
        else:
            number_input("Particle density (kg/m3)", 100.0, 25000.0, 50.0, "density", "Density of the particle.")
            number_input("Mass susceptibility χ (m3/kg)", 0.0, 1.0, 1e-8, "chi", "SI mass susceptibility.", "%.4e")
    with section("Equipment", ":material/settings_input_component:"):
        number_input("Wire radius a (mm)", 0.001, 100.0, 0.1, "a_mm", "Radius of the magnetised matrix wire.")
        number_input("Saturation term Hs (A/m)", 0.0, 1.0e7, 100.0, "hs",
                     "Hs of the saturated wire in the field equation of King Example 8.1.")
    with section("Operating conditions", ":material/settings:"):
        number_input("Applied field H0 (A/m)", 0.0, 1.0e7, 100.0, "h0", "Uniform field applied across the wire.")
        number_input("Distance from the wire axis r (mm)", 0.001, 1000.0, 0.01, "r_mm",
                     "Where the particle centre is; at least the wire radius.")
        number_input("Angle from the applied field φ (deg)", -180.0, 180.0, 5.0, "phi_deg",
                     "0° is in line with the applied field.")
    with section("Model", ":material/tune:"):
        number_input("Demagnetization factor N (-)", 0.0, 1.0, 0.01, "n", "0.333 for a sphere (King Eq. 8.26).")


def kappa() -> float:
    """The particle's volume susceptibility from the chosen inputs (King Eq. 8.25)."""
    return number("kappa") if value("source") == "kappa" else volume_susceptibility(number("density"), number("chi"))


def wire_args() -> dict[str, float]:
    """The wire and field inputs in SI units."""
    return {"a_m": number("a_mm") / 1e3, "hs": number("hs"), "h0": number("h0")}


def force_at(r_m: float) -> WireForce:
    """The force on the particle at distance r_m (m) and the chosen angle."""
    return wire_force(number("d_um") / 1e6, kappa(), **wire_args(), r_m=r_m, phi_rad=math.radians(number("phi_deg")),
                      n=number("n"))


def distance_table() -> pd.DataFrame:
    """The force from the wire surface out to WIRE_SPAN wire radii at the chosen angle."""
    a = number("a_mm")
    distances = np.linspace(a, WIRE_SPAN * a, 81)
    forces = [force_at(r / 1e3) for r in distances]
    return pd.DataFrame({"Distance r (mm)": distances, "r/a (-)": distances / a,
                         "dH2/dr (A2/m3)": [f.dh2_dr for f in forces], "fm (N/m3)": [f.fm for f in forces],
                         "Force F (N)": [f.force for f in forces]})


def force_charts(table: pd.DataFrame, f: WireForce) -> list[dict]:
    """The force against distance (log axis) and H^2 around the wire at the chosen distance."""
    series = {"Force on the particle": {"y": table["Force F (N)"], "role": "product1"},
              "Chosen distance": {"x": [number("r_mm")], "y": [f.force], "role": "product2", "markers": True}}
    fig, first = line_chart(table["Distance r (mm)"], series, "Distance from the wire axis (mm)", "Force F (N)",
                            log_y=True, title="Magnetic force against distance from the wire")
    show_chart(fig, first, key=key("chart_force"))
    angles = np.linspace(0.0, 180.0, 181)
    h2 = [wire_field_squared(number("r_mm") / 1e3, math.radians(p), **wire_args()) for p in angles]
    fig, second = line_chart(angles, {"H² at the chosen distance": {"y": h2, "role": "product3"}},
                             "Angle from the applied field (deg)", "H2 (A2/m2)",
                             title="Field around the wire at the chosen distance")
    show_chart(fig, second, key=key("chart_h2"))
    return [first, second]


def force_rows(f: WireForce) -> list[tuple]:
    """Results of the force tool."""
    return [("Volume susceptibility kappa", kappa(), ""), ("Particle volume vp", f.vp, "m3"),
            ("Magnetic volume Vm", f.vm, "m3"), ("dH2/dr", f.dh2_dr, "A2/m3"),
            ("(1/r) dH2/dphi", f.dh2_dphi_r, "A2/m3"),
            ("Force density fm", f.fm, "N/m3"), ("Force F", f.force, "N")]


def force_inputs() -> list[tuple]:
    """Inputs of the force tool, for the report and Excel."""
    rows = [("Particle diameter", value("d_um"), "um")]
    rows += ([("Volume susceptibility kappa", value("kappa"), "")] if value("source") == "kappa" else
             [("Particle density", value("density"), "kg/m3"), ("Mass susceptibility chi", value("chi"), "m3/kg")])
    return rows + [("Wire radius a", value("a_mm"), "mm"), ("Hs", value("hs"), "A/m"),
                   ("Applied field H0", value("h0"), "A/m"),
                   ("Distance r", value("r_mm"), "mm"), ("Angle phi", value("phi_deg"), "deg"),
                   ("Demagnetization factor N", value("n"), "")]


def force_equations(f: WireForce) -> list[dict]:
    """The steps of the force tool with their numbers."""
    items = [] if value("source") == "kappa" else [
        {"label": "Volume susceptibility (King Eq. 8.25)", "latex": TEX["kappa"], "values": {"κ": kappa()}}]
    return items + [
        {"label": "Field near a saturated wire (King Example 8.1)", "latex": TEX["wire"],
         "values": {"H²": (wire_field_squared(number("r_mm") / 1e3, math.radians(number("phi_deg")), **wire_args()),
                           "A2/m2")}},
        {"label": "Gradient of H² (derivative of the field above)", "latex": TEX["gradient"],
         "values": {"∂H²/∂r": (f.dh2_dr, "A2/m3"), "(1/r) ∂H²/∂φ": (f.dh2_dphi_r, "A2/m3")}},
        {"label": "Magnetic volume (King Eq. 8.26)", "latex": TEX["vm"], "values": {"Vm": (f.vm, "m3")}},
        {"label": "Magnetic force (King Eq. 8.27-8.28)", "latex": TEX["force"],
         "values": {"fm": (f.fm, "N/m3"), "F": (f.force, "N")}}]


def force_results() -> None:
    """Cards, tabs, actions and footer of the force tool."""
    start = time.perf_counter()
    try:
        f = force_at(number("r_mm") / 1e3)
        table = distance_table()
    except ValueError as exc:
        show_error(exc)
        return
    kpi_row([Kpi("dH²/dr", f.dh2_dr, "A2/m3", help="Radial gradient of H² at the particle (King Example 8.1)."),
             Kpi("Magnetic volume Vm", f.vm, "m3", help="0.5 vp κ/(1 + κN) (King Eq. 8.26)."),
             Kpi("Force density fm", f.fm, "N/m3", help="μ0 |∇H²| (King Eq. 8.28)."),
             Kpi("Force F", f.force, "N", help="Vm fm (King Eq. 8.27).")])
    example_badge(key("example"), CHECKS["force"])
    show_tool("force", force_inputs(), force_rows(f), {"Force against distance": table}, force_equations(f),
              lambda: force_charts(table, f), start, "Magnetic force near a saturated wire")


# ---- magnetic circuit ---------------------------------------------------------------------------


def circuit_settings() -> None:
    """Core, coil and gap of the circuit tool."""
    with section("Equipment", ":material/settings_input_component:"):
        number_input("Core width (cm)", 0.1, 500.0, 0.5, "width_cm", "Width of the core cross-section.")
        number_input("Core depth (cm)", 0.1, 500.0, 0.5, "depth_cm", "Depth of the core cross-section.")
        number_input("Whole magnetic path (cm)", 1.0, 5000.0, 1.0, "path_cm",
                     "Mean length of the whole flux path; the iron path is this less the gap.")
        number_input("Relative permeability of the iron μr (-)", 1.0, 1.0e6, 10.0, "mu_r", "μr of the core iron.")
        st.number_input("Turns of the coil (-)", 1, 1_000_000, step=10, key=key("turns"), help="Turns of wire.")
    with section("Operating conditions", ":material/settings:"):
        number_input("Flux density in the gap B (T)", 0.001, 10.0, 0.1, "b_t", "Wanted flux density in the air gap.")
        number_input("Air gap (mm)", 0.01, 1000.0, 0.5, "gap_mm", "Length of the air gap.")


def solve_circuit(b_t: float | None = None) -> Circuit:
    """The circuit of the settings, at flux density b_t (T) or the chosen one."""
    width, depth = number("width_cm") / 1e2, number("depth_cm") / 1e2
    parts = example_8_2_parts(number("gap_mm") / 1e3, width, depth, number("path_cm") / 1e2, number("mu_r"))
    return magnetic_circuit(number("b_t") if b_t is None else b_t, width * depth, parts, float(value("turns")))


def circuit_charts(c: Circuit) -> list[dict]:
    """Ampere-turns of each part and the coil current against the gap flux density."""
    fig, first = bar_chart(list(c.part_ampere_turns), {"Ampere-turns": {"y": list(c.part_ampere_turns.values()),
                                                                       "role": "product1"}},
                           title="Ampere-turns needed by each part", x_title="Part of the circuit",
                           y_title="Ampere-turns (A)")
    show_chart(fig, first, key=key("chart_parts"))
    flux_densities = np.linspace(0.0, 2.0 * number("b_t"), 41)[1:]
    currents = [solve_circuit(float(b)).current for b in flux_densities]
    series = {"Coil current": {"y": currents, "role": "product3"},
              "Chosen flux density": {"x": [number("b_t")], "y": [c.current], "role": "product2", "markers": True}}
    fig, second = line_chart(flux_densities, series, "Flux density in the gap (T)", "Coil current (A)",
                             title="Coil current against flux density in the gap")
    show_chart(fig, second, key=key("chart_current"))
    return [first, second]


def circuit_rows(c: Circuit) -> list[tuple]:
    """Results of the circuit tool."""
    rows = [("Gap area", number("width_cm") * number("depth_cm") / 1e4, "m2"), ("Flux Phi", c.flux, "Wb")]
    rows += [(f"Ampere-turns of the {name}", at, "A") for name, at in c.part_ampere_turns.items()]
    return rows + [("Ampere-turns", c.ampere_turns, "A"), ("Coil current", c.current, "A")]


def circuit_inputs() -> list[tuple]:
    """Inputs of the circuit tool, for the report and Excel."""
    return [("Flux density in the gap B", value("b_t"), "T"), ("Air gap", value("gap_mm"), "mm"),
            ("Core width", value("width_cm"), "cm"), ("Core depth", value("depth_cm"), "cm"),
            ("Whole magnetic path", value("path_cm"), "cm"), ("Relative permeability mu_r", value("mu_r"), ""),
            ("Turns", value("turns"), "")]


def circuit_table(c: Circuit) -> pd.DataFrame:
    """One row per part: length, area, permeability and ampere-turns."""
    width, depth = number("width_cm") / 1e2, number("depth_cm") / 1e2
    parts = example_8_2_parts(number("gap_mm") / 1e3, width, depth, number("path_cm") / 1e2, number("mu_r"))
    return pd.DataFrame({"Part": [p.name for p in parts], "Length l (m)": [p.length_m for p in parts],
                         "Area a (m2)": [p.area_m2 for p in parts], "μr (-)": [p.mu_r for p in parts],
                         "Ampere-turns (A)": [c.part_ampere_turns[p.name] for p in parts]})


def circuit_results() -> None:
    """Cards, tabs, actions and footer of the circuit tool."""
    start = time.perf_counter()
    try:
        c = solve_circuit()
    except ValueError as exc:
        show_error(exc)
        return
    gap_share = c.part_ampere_turns["air gap"] / c.ampere_turns
    kpi_row([Kpi("Flux Φ", c.flux, "Wb", help="B × gap area (King Eq. 8.30)."),
             Kpi("Ampere-turns", c.ampere_turns, "A", help="Φ × Σ l/(a μ0 μr) (King Eq. 8.31-8.33)."),
             Kpi("Coil current", c.current, "A", help="Ampere-turns/turns (King Eq. 8.34)."),
             Kpi("Share of the air gap", fmt_pct(gap_share), help="Ampere-turns the gap needs, of the total.")])
    example_badge(key("example"), CHECKS["circuit"])
    steps = [{"label": "Flux (King Eq. 8.30)", "latex": TEX["flux"], "values": {"Φ": (c.flux, "Wb")}},
             {"label": "Ampere-turns and current (King Eq. 8.31-8.34)", "latex": TEX["ampere_turns"],
              "values": {"NI": (c.ampere_turns, "A"), "I": (c.current, "A")}}]
    show_tool("circuit", circuit_inputs(), circuit_rows(c), {"Parts of the circuit": circuit_table(c)}, steps,
              lambda: circuit_charts(c), start, "Magnetic circuit")


# ---- drum separator -----------------------------------------------------------------------------


def drum_settings() -> None:
    """Particles, drum and operating conditions of the drum tool."""
    with section("Feed", ":material/input:"):
        number_input("Volume susceptibility of the magnetic mineral κ (-)", 0.0, 100.0, 0.1, "kappa_mineral",
                     "κ of the magnetic mineral (magnetite 3.0 in the reference case).")
        number_input("Magnetic mineral density (kg/m3)", 100.0, 25000.0, 10.0, "rho_mineral", "Density of the mineral.")
        number_input("Gangue density (kg/m3)", 100.0, 25000.0, 10.0, "rho_gangue",
                     "Density of the non-magnetic gangue.")
        number_input("Magnetic mineral in the particle (% by volume)", 0.0, 100.0, 0.5, "content_pct",
                     "Content of the particle shown on the cards.")
        options = [DRUM_FEED, *stored_streams()]
        if value("drum_feed") not in options:
            st.session_state[key("drum_feed")] = DRUM_FEED
        st.selectbox("Feed for the product split", options, key=key("drum_feed"),
                     help="Types with 'chi' or grade classes (Liberation page) are magnetic; others are not.")
    with section("Equipment", ":material/settings_input_component:"):
        number_input("Drum radius R (m)", 0.05, 3.0, 0.05, "R_m", "Radius of the drum.")
        number_input("Pole pitch φ0 (rad)", 0.01, 3.0, 0.01, "phi0_rad", "Angle between neighbouring poles.")
        number_input("Field at the drum surface H0 (A/m)", 1.0, 5.0e6, 1000.0, "H0_A_m",
                     "Field strength at the surface.")
    with section("Operating conditions", ":material/settings:"):
        number_input("Drum speed (rev/min)", 0.0, 500.0, 1.0, "speed_rpm", "Rotational speed of the drum.")
        number_input("Tailing splitter angle φT (deg)", -90.0, 90.0, 1.0, "phi_T_deg",
                     "Particles that leave the drum below this angle go to the tailing.")
        number_input("What-if speeds up to (rev/min)", 1.0, 1000.0, 10.0, "speed_max",
                     "Top of the product-split chart.")
        number_input("Bulk density of the layer ρb (kg/m3)", 100.0, 10000.0, 50.0, "rho_b",
                     "Bulk density of the layer on the drum, for the capacity (King Eq. 8.49).")
        number_input("Layer thickness b (mm)", 0.1, 500.0, 1.0, "layer_mm", "Thickness of the layer on the drum.")


def drum_args() -> dict[str, float]:
    """The drum and its operating conditions."""
    return {name: number(name) for name in ("R_m", "phi0_rad", "H0_A_m", "speed_rpm", "phi_T_deg")}


def particle(content_pct: float, speed_rpm: float | None = None) -> DrumParticle:
    """A particle with `content_pct` (% by volume) of the magnetic mineral, at the chosen speed or speed_rpm."""
    args = {**drum_args(), **({} if speed_rpm is None else {"speed_rpm": speed_rpm})}
    return drum_particle(content_pct / 100.0, number("kappa_mineral"), number("rho_mineral"), number("rho_gangue"),
                         **args)


def drum_feed() -> Stream:
    """The feed of the product split: magnetite grade classes or a stored feed."""
    chosen = value("drum_feed")
    if chosen == DRUM_FEED:
        return magnetite_feed(example_feed(), number("rho_mineral"), number("rho_gangue"))
    return stored_streams()[chosen]


def split_at(feed: Stream, speed_rpm: float) -> dict[str, Any]:
    """The results of the drum unit on `feed` at speed_rpm (rev/min)."""
    return magnetic_drum(feed, **{**drum_args(), "speed_rpm": speed_rpm},
                         kappa_mineral=number("kappa_mineral"))[3]


def chart_contents() -> np.ndarray:
    """Contents (% by volume) for the detachment chart: 0 to twice the content that stays on the
    drum (at least 10 %, at most 100 %)."""
    grid = np.linspace(0.0, 100.0, 1001)
    held = next((c for c in grid if particle(float(c)).product == "magnetics"), 100.0)
    return np.linspace(0.0, min(100.0, max(10.0, 2.0 * held)), CURVE_POINTS)


def zones(contents: np.ndarray, products: list[str]) -> list[dict]:
    """Shaded zones of the chart: each run of contents that goes to the same product."""
    bands, first = [], 0
    for i in range(1, len(products) + 1):
        if i == len(products) or products[i] != products[first]:
            low = contents[first] if first == 0 else 0.5 * (contents[first - 1] + contents[first])
            high = contents[-1] if i == len(products) else 0.5 * (contents[i - 1] + contents[i])
            bands.append({"name": PRODUCT_TITLES[products[first]], "x0": low, "x1": high,
                          "role": PRODUCT_ROLES[products[first]]})
            first = i
    return bands


def detachment_chart(chosen: DrumParticle) -> tuple[dict, pd.DataFrame]:
    """Detachment angle against magnetic mineral content, with φT and 90 degrees and the three zones."""
    contents = chart_contents()
    found = [particle(float(c)) for c in contents]
    ends = [contents[0], contents[-1]]
    series = {"Detachment angle": {"y": [p.angle_deg for p in found], "role": "extra"},
              "Tailing splitter φT": {"x": ends, "y": [number("phi_T_deg")] * 2, "role": "feed", "dash": True},
              "Stays on the drum (90°)": {"x": ends, "y": [90.0, 90.0], "role": "product1", "dash": True},
              "Chosen particle": {"x": [number("content_pct")], "y": [chosen.angle_deg], "role": "product2",
                                  "markers": True}}
    fig, data = line_chart(contents, series, "Magnetic mineral in the particle (% by volume)",
                           "Detachment angle (deg)", title="Detachment angle against magnetic mineral content",
                           bands=zones(contents, [p.product for p in found]))
    show_chart(fig, data, key=key("chart_detach"))
    table = pd.DataFrame({"Content (% by volume)": contents, "Vm/vp (-)": [p.vm_ratio for p in found],
                          "Particle density (kg/m3)": [p.rho_p for p in found],
                          "Critical speed (rev/min)": [p.critical_rpm for p in found],
                          "Detachment angle (deg)": [p.angle_deg for p in found],
                          "Product": [PRODUCT_TITLES[p.product] for p in found]})
    return data, table[::10].reset_index(drop=True)


def split_chart(feed: Stream) -> tuple[dict, pd.DataFrame]:
    """The product split of the feed (% of the solids) against drum speed."""
    speeds = np.linspace(0.0, number("speed_max"), SPEED_POINTS)
    splits = [split_at(feed, float(s))["yield_pct"] for s in speeds]
    series: dict[str, Any] = {PRODUCT_TITLES[p]: {"y": [s[p] for s in splits], "role": PRODUCT_ROLES[p]}
                              for p in PRODUCTS}
    series["Chosen speed"] = {"x": [number("speed_rpm")] * 2, "y": [0.0, 100.0], "role": "feed", "dash": True}
    fig, data = line_chart(speeds, series, "Drum speed (rev/min)", "Share of the feed solids (%)",
                           title="What-if: product split against drum speed")
    show_chart(fig, data, key=key("chart_split"))
    table = pd.DataFrame({"Drum speed (rev/min)": speeds,
                          **{f"{PRODUCT_TITLES[p]} (%)": [s[p] for s in splits] for p in PRODUCTS}})
    return data, table[::10].reset_index(drop=True)


def type_table(feed: Stream, results: dict[str, Any]) -> pd.DataFrame:
    """One row per particle type of the feed: mass %, detachment angle and product."""
    return pd.DataFrame({"Particle type": list(feed.type_names), "Mass (%)": 100.0 * feed.type_tph / feed.solids_tph,
                         "Detachment angle (deg)": [results["angle_by_type_deg"][n] for n in feed.type_names],
                         "Product": [PRODUCT_TITLES[results["product_by_type"][n]] for n in feed.type_names]})


def drum_rows(p: DrumParticle, results: dict[str, Any]) -> list[tuple]:
    """Results of the drum tool."""
    omega = float(rpm_to_rad_s(number("speed_rpm")))
    capacity = drum_capacity(omega, number("R_m"), number("rho_b"), number("layer_mm") / 1e3)
    return [("Force density fm", results["fm_N_m3"], "N/m3"), ("Vm/vp of the particle", p.vm_ratio, ""),
            ("Particle density", p.rho_p, "kg/m3"), ("Critical speed", p.critical_rpm, "rev/min"),
            ("sin(phi_d)", p.sine, ""), ("Detachment angle", p.angle_deg, "deg"),
            ("Product of the particle", PRODUCT_TITLES[p.product], ""),
            *[(f"{PRODUCT_TITLES[k]} of the feed", v, "%") for k, v in results["yield_pct"].items()],
            ("Capacity per metre of drum width", capacity, "kg/s per m"),
            ("Capacity per metre of drum width (t/h)", 3.6 * capacity, "t/h per m")]


def drum_inputs() -> list[tuple]:
    """Inputs of the drum tool, for the report and Excel."""
    return [("Drum radius R", value("R_m"), "m"), ("Pole pitch phi0", value("phi0_rad"), "rad"),
            ("Field at the drum surface H0", value("H0_A_m"), "A/m"), ("Drum speed", value("speed_rpm"), "rev/min"),
            ("Tailing splitter angle phi_T", value("phi_T_deg"), "deg"),
            ("kappa of the magnetic mineral", value("kappa_mineral"), ""),
            ("Mineral density", value("rho_mineral"), "kg/m3"), ("Gangue density", value("rho_gangue"), "kg/m3"),
            ("Mineral in the particle", value("content_pct"), "% by volume"), ("Feed", value("drum_feed"), ""),
            ("Bulk density of the layer", value("rho_b"), "kg/m3"), ("Layer thickness b", value("layer_mm"), "mm")]


def drum_equations(p: DrumParticle, results: dict[str, Any]) -> list[dict]:
    """The steps of the drum tool with their numbers."""
    return [{"label": "Composite particle (King Eq. 8.29)", "latex": TEX["composite"], "values": {"Vm/vp": p.vm_ratio}},
            {"label": "Force density at the drum surface (King Eq. 8.42)", "latex": TEX["fm_drum"],
             "values": {"fm": (results["fm_N_m3"], "N/m3")}},
            {"label": "Critical speed (King Eq. 8.46)", "latex": TEX["critical"],
             "values": {"ωc": (p.critical_rpm, "rev/min")}},
            {"label": "Detachment angle (King Eq. 8.47)", "latex": TEX["detach"],
             "values": {"sin φd": p.sine, "φd": (p.angle_deg, "deg")}},
            {"label": "Capacity (King Eq. 8.49)", "latex": TEX["capacity"]}]


def drum_results() -> None:
    """Cards, tabs, actions and footer of the drum tool."""
    start = time.perf_counter()
    try:
        p = particle(number("content_pct"))
        feed = drum_feed()
        results = split_at(feed, number("speed_rpm"))
    except ValueError as exc:
        show_error(exc)
        return
    kpi_row([Kpi("Force density fm", drum_force_density(number("H0_A_m"), number("phi0_rad"), number("R_m")), "N/m3",
                 help="2πμ0H0²/(φ0R) at the drum surface (King Eq. 8.42)."),
             Kpi("Critical speed", p.critical_rpm, "rev/min", help="Speed at which the particle leaves at φd = 0."),
             Kpi("Detachment angle", p.angle_deg, "deg", help="90° means the particle stays on the drum."),
             Kpi("Product of the particle", PRODUCT_TITLES[p.product], help="Magnetics, middlings or tailing."),
             Kpi("Magnetics of the feed", fmt_pct(results["yield_pct"]["magnetics"] / 100.0),
                 help="Share of the feed solids that goes to the magnetics.")])
    example_badge(key("example"), CHECKS["drum"])

    def charts() -> list[dict]:
        """Both drum charts; their tables join the Table tab."""
        detach, curve = detachment_chart(p)
        split, speeds = split_chart(feed)
        tables.update({"Detachment by content": curve, "Product split by speed": speeds})
        return [detach, split]

    tables = {"Feed particle types": type_table(feed, results)}
    show_tool("drum", drum_inputs(), drum_rows(p, results), tables, drum_equations(p, results), charts, start,
              "Drum separator (Hopstock)")


# ---- WHIMS --------------------------------------------------------------------------------------


def whims_settings() -> None:
    """The machine and the particle of the WHIMS tool."""
    with section("Feed", ":material/input:"):
        number_input("Magnetic parameter ML (unit of M50)", 1e-9, 1e6, 0.001, "ml",
                     "ML of the particle, in the same unit as M50.", "%.4e")
    with section("Model", ":material/tune:"):
        number_input("Slope B (-)", 0.01, 10.0, 0.01, "slope", "0.383 for the machine of Dobby and Finch.")
        number_input("M50 (unit of ML)", 1e-9, 1e6, 0.001, "m50", "ML at 50 % recovery; 2.63e-2 for their machine.",
                     "%.4e")


def whims_charts(rm: float) -> tuple[list[dict], pd.DataFrame]:
    """RM against ML on a log axis with the chosen particle; the table of the reference ratios."""
    m50, slope = number("m50"), number("slope")
    ml = np.geomspace(m50 / WHIMS_SPAN, m50 * WHIMS_SPAN, 201)
    series = {"Recovery to the magnetics": {"y": 100.0 * whims_recovery(ml, m50, slope), "role": "product1"},
              "Chosen particle": {"x": [number("ml")], "y": [100.0 * rm], "role": "product2", "markers": True}}
    fig, data = line_chart(ml, series, "Magnetic parameter ML (unit of M50)", "Recovery to the magnetics RM (%)",
                           log_x=True, title="WHIMS recovery against the magnetic parameter")
    show_chart(fig, data, key=key("chart_whims"))
    ratios = np.array(WHIMS_REFERENCE)
    table = pd.DataFrame({"ML/M50 (-)": ratios, "ML": ratios * m50,
                          "RM (%)": 100.0 * whims_recovery(ratios * m50, m50, slope)})
    return [data], table


def whims_results() -> None:
    """Cards, tabs, actions and footer of the WHIMS tool."""
    start = time.perf_counter()
    try:
        rm = whims_recovery(number("ml"), number("m50"), number("slope"))
        low, high = whims_limits(number("m50"), number("slope"))
    except ValueError as exc:
        show_error(exc)
        return
    kpi_row([Kpi("Recovery to the magnetics", fmt_pct(rm), help="RM of King Eq. 8.51-8.53."),
             Kpi("ML/M50", number("ml") / number("m50"), help="1 gives 50 % recovery."),
             Kpi("Straight part from", low, help="M50 10^(−0.45/B); 5 % recovery below."),
             Kpi("Straight part to", high, help="M50 10^(0.45/B); 95 % recovery above.")])
    tables: dict[str, pd.DataFrame] = {}

    def charts() -> list[dict]:
        """The recovery chart; its table joins the Table tab."""
        drawn, table = whims_charts(rm)
        tables["Reference ratios"] = table
        return drawn

    rows = [("ML/M50", number("ml") / number("m50"), ""), ("Recovery to the magnetics RM", 100.0 * rm, "%"),
            ("Straight part from ML", low, ""), ("Straight part to ML", high, "")]
    inputs = [("Magnetic parameter ML", value("ml"), ""), ("Slope B", value("slope"), ""), ("M50", value("m50"), "")]
    steps = [{"label": "WHIMS recovery, Dobby and Finch (King Eq. 8.51-8.53)", "latex": TEX["whims"],
              "values": {"RM": rm}}]
    show_tool("whims", inputs, rows, tables, steps, charts, start, "WHIMS recovery (Dobby and Finch)")


# ---- shared -------------------------------------------------------------------------------------


def show_tables(results: list[tuple], tables: dict[str, pd.DataFrame]) -> None:
    """Table tab: the results, then each table."""
    st.markdown("**Results**")
    st.dataframe(values_table({name: (v, u) for name, v, u in results}), hide_index=True, width="content")
    for name, table in tables.items():
        st.markdown(f"**{name}**")
        shown = table.rename(columns=unit_symbol)
        st.dataframe(fmt_table(shown, {c: "percent" for c in shown.columns if "(%" in c}), hide_index=True,
                     width="stretch")


def show_tool(tool: str, inputs: list[tuple], results: list[tuple], tables: dict[str, pd.DataFrame],
              steps: list[dict], draw_charts: Callable[[], list[dict]], start: float, model: str) -> None:
    """The five result tabs, the page actions and the footer of one tool."""
    tabs = result_tabs()
    with tabs.charts:
        charts = draw_charts()
    with tabs.table:
        show_tables(results, tables)
    with tabs.equations:
        show_equations(steps)
    with tabs.notes:
        st.markdown(unit_symbol(NOTES))
    with tabs.check:
        check_panel(CHECKS[tool])
    page_actions(PAGE, TITLE, REFS[tool], inputs, results, tables=tables, charts=charts, check_ids=CHECKS[tool],
                 equations=steps, sheets=tables, purpose=PURPOSE)
    status_footer(model, REFS[tool], time.perf_counter() - start)


SETTINGS = {"force": force_settings, "circuit": circuit_settings, "drum": drum_settings, "whims": whims_settings}
RESULTS = {"force": force_results, "circuit": circuit_results, "drum": drum_results, "whims": whims_results}

page_header(TITLE, PURPOSE, KING_REF, "Separation", ":material/join:")
start_session()
tool = st.segmented_control("Tool", list(TOOLS), format_func=TOOLS.get, required=True, key=key("tool"),
                            help="The force on one particle, a magnetic circuit, a drum separator or a WHIMS.")
settings_box, results_column = settings_panel()
with settings_box:
    example_button(key("example"), {key(name): v for name, v in EXAMPLE.items()})
    SETTINGS[tool]()
with results_column:
    RESULTS[tool]()
