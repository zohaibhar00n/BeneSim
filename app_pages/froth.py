"""Bubbles and froth (King Sec. 9.2-9.7): the rise velocity of a clean or loaded bubble, the
collision and attachment of particles and the flotation rate constant, and the transmission of
the attached particles through the froth."""

import math
import time
from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd
import streamlit as st

from models.bubbles import (EXAMPLE_9_1, EXAMPLE_9_1_BUBBLES_M, EXAMPLE_9_2, EXAMPLE_9_3, SHAPES, BubbleRise,
                            Capture, bubble_load, drag_coefficient, induction_cdf, rate_constant, rise_velocity,
                            sliding_time)
from models.froth import (REFERENCE, FrothField, Streamlines, carried, lamellar_water, stream_function,
                          transmission, weir_streamlines)
from ui.charts import contour_chart, line_chart, show_chart
from ui.equations import show_equations, values_table
from ui.format import fmt, fmt_table, unit_symbol
from ui.layout import (Kpi, check_panel, example_badge, example_button, kpi_row, page_actions, page_header,
                       result_tabs, section, settings_panel, show_error, status_footer)
from ui.state import page_key, send_froth_gamma

PAGE = "froth"
TITLE = "Bubbles and froth"
PURPOSE = "Bubble rise velocity, particle capture by bubbles and froth transmission"
KING_REF = "King Sec. 9.2-9.7"
REFS = {"rise": "King Sec. 9.4, Eq. 9.50-9.59, Examples 9.1-9.2",
        "capture": "King Sec. 9.2-9.5, Eq. 9.8-9.65, Example 9.3", "froth": "King Sec. 9.7, Eq. 9.66-9.109"}
TOOLS = {"rise": "Bubble rise", "capture": "Collision and attachment", "froth": "Froth"}
CHECKS = {"rise": ["EX-9.1a", "EX-9.1b", "EX-9.2"], "capture": ["EX-9.3"], "froth": ["RG-14.1"]}
BOOK_UB = {0.5e-3: 0.056, 12e-3: 0.24, 2e-3: 0.132}  # rise velocities printed in King Example 9.1 (m/s)
CHART_DIAMETERS_MM = np.geomspace(0.1, 20.0, 121)
CHART_ANGLES = np.linspace(0.0, math.pi / 2.0, 181)
CHART_RATES = (0.0, 0.2, 0.4, 0.6)  # R'B of the transmission chart (the reference case of Prompt 21)
CHART_SIGMAS = np.linspace(0.0, 1.0, 21)
RATE_ROLES = ("product1", "product2", "product3", "extra")
CONTOUR_STEP = 2  # every second grid point of the stream function goes to the chart

# Starting values = Load book example: Example 9.1 (a clean 0.5 mm bubble; type 5 particles for
# Example 9.2), Example 9.3 and the froth reference case of Prompt 21 (assumed values).
EXAMPLE: dict[str, Any] = {
    "rho": EXAMPLE_9_1["rho"], "mu": EXAMPLE_9_1["mu"], "sigma_s": EXAMPLE_9_1["sigma_s"],
    "d_mm": 1e3 * EXAMPLE_9_1_BUBBLES_M[0], "n_particles": 0, "size_um": 1e6 * float(EXAMPLE_9_2["size_m"]),
    "rho_particle": float(EXAMPLE_9_2["rho_particle"]), "shape": str(EXAMPLE_9_2["shape"]),
    "dp_um": 1e6 * EXAMPLE_9_3["dp"], "db_mm": 1e3 * EXAMPLE_9_3["db"], "ub": EXAMPLE_9_3["ub"],
    "vt": EXAMPLE_9_3["vt"], "gv": EXAMPLE_9_3["gv"], "tau_b": EXAMPLE_9_3["tau_b"], "mean": EXAMPLE_9_3["mean"],
    "variance": EXAMPLE_9_3["variance"], "detach": False, "dp_max_um": 200.0,
    "height": REFERENCE["height"], "weir": REFERENCE["weir"], "alpha": REFERENCE["alpha"], "rb": 0.2,
    "sigma": 0.0, "delta": REFERENCE["delta"],
}
DEFAULTS: dict[str, Any] = {"tool": "rise", **EXAMPLE}

TEX = {
    "mo": r"Mo = \frac{g\mu^4}{\rho\sigma_s^3}",
    "phi": r"\Phi = \frac{4}{3}\,\frac{(\rho - L L_{max})\,\rho g D_{be}^3}{\mu^2}",
    "cd": r"C_D = 0.28\left[\frac{(1 + 0.0921\Phi^{0.5})^{0.5} + 1}{(1 + 0.0921\Phi^{0.5})^{0.5} - 1}\right]^2"
          r"\;(\Phi < 1.14\times10^4), \qquad C_D = 0.98 \text{ above}",
    "ratio": r"\frac{D_{be}}{D_{bh}} = \frac{1 + 0.60\,Ta^3}{1 + Ta^3}, \qquad Ta = Re\,Mo^{0.23}, \quad"
             r" Re = \frac{D_{be}U_b\rho}{\mu}",
    "ub": r"U_b = \frac{D_{be}}{D_{bh}}\left[\frac{4(\rho - L L_{max})\,g D_{be}}{3 C_D \rho}\right]^{0.5}",
    "alpha": r"Re_b = \frac{2R_bU_b\rho}{\mu}, \qquad \alpha = \exp\left(-\frac{4Re_b^{0.72}}{45}\,"
             r"\frac{r_p}{1 + r_p}\right)",
    "ub_star": r"U_b^* = U_b\left(1.5(1 - \alpha + \alpha r_p) + (0.5 - 0.75\alpha)\,r_p^2\right)",
    "ec": r"E_C = 3(1 - \alpha)\,r_p + 1.5\,\alpha r_p^2",
    "ts": r"t_s = \frac{R_b + R_p}{2(U_b^* + v_T)}\ln\left[\frac{1 - \cos\theta_L}{1 + \cos\theta_L}\,"
          r"\frac{1 + \cos(\theta_c + \theta_p)}{1 - \cos(\theta_c + \theta_p)}\right], \quad"
          r" \theta_p = \frac{R_p}{R_b + R_p}, \; \theta_L = \frac{\pi}{2} + \theta_p",
    "cdf": r"F(t) = P\left(\beta, \frac{t}{\tau}\right), \qquad \beta = \frac{\bar t^2}{\mathrm{var}}, \quad"
           r" \tau = \frac{\mathrm{var}}{\bar t}",
    "ea": r"E_A = \int_0^{\pi/2}\cos\theta_c\,F(t_s(\theta_c))\,d\theta_c",
    "ed": r"E_D = \left(\frac{d_p}{d_{p,max}}\right)^{1.5}",
    "k": r"K = 1.5(1 + r_p)^2\,(U_b + v_T)\,E_C E_A (1 - E_D)\,\frac{G_v\tau_b}{2R_b}",
    "laplace": r"\frac{\partial^2\Psi}{\partial x'^2} + \frac{\partial^2\Psi}{\partial y'^2} = 0, \qquad"
               r" u'_x = -\frac{\partial\Psi}{\partial y'}, \quad u'_y = \frac{\partial\Psi}{\partial x'}",
    "walls": r"\Psi(x', 0) = x', \; \Psi(0, y') = 0, \; \Psi(x', H') = \alpha x', \; \Psi(1, y') = 1 \;(y' \le W'_h),"
             r" \; 1 - (1 - \alpha)\frac{y' - W'_h}{H' - W'_h} \text{ above}",
    "films": r"S'_F = 1 - R'_B\,\tau', \qquad \Gamma' = S_F'^{\,-\sigma}",
    "gamma": r"\gamma = \int_\alpha^1 S'_F\,\Gamma'\,d\Psi",
    "water": r"\frac{Q_w}{G} = 3\delta'\int_\alpha^1 S'_F\,d\Psi",
}
NOTES = """
- **Units:** the models work in SI units (m, m/s, kg/m3, Pa s, N/m, s) with g = 9.81 m/s².
- **Bubble rise (King Sec. 9.4, Eq. 9.50-9.59):** Mo = gμ⁴/(ρσs³) (Eq. 9.54); Φ = (4/3)(ρ − L Lmax)ρgDbe³/μ²
  (Eq. 9.59); CD of Eq. 9.58 below Φ = 1.14 × 10⁴ and 0.98 above; Ub = (Dbe/Dbh)[4(ρ − L Lmax)gDbe/(3CDρ)]^0.5
  (Eq. 9.55); Dbe/Dbh = (1 + 0.60Ta³)/(1 + Ta³) with Ta = Re Mo^0.23, Re = DbeUbρ/μ (Eq. 9.50-9.51). Ub and
  the ratio depend on each other: BeneSim starts at a ratio of 1 and damps it by half each pass until it
  changes by less than 1e-10. L Lmax is the mass of the attached particles per unit bubble volume.
- **Collision (King Sec. 9.2, Eq. 9.8, 9.14, 9.25-9.26):** Reb = 2RbUbρ/μ; α = exp(−(4Reb^0.72/45)(rp/(1 + rp)));
  Ub* = Ub(1.5(1 − α + αrp) + (0.5 − 0.75α)rp²); EC = 3(1 − α)rp + 1.5αrp², rp = Rp/Rb.
- **Attachment (King Sec. 9.3, Eq. 9.27-9.44):** the sliding time ts of Eq. 9.27-9.28 with θp = Rp/(Rb + Rp)
  and θL = π/2 + θp (a bubble less than half loaded), 0 when the log argument is 1 or less; induction times
  follow a gamma distribution, β = mean²/variance and τ = variance/mean (Eq. 9.36-9.40); EA = ∫ cos θc F(ts(θc))
  dθc from 0 to π/2 (Eq. 9.44). The particles whose induction time is longer than ts_max = ts(0) never attach.
- **Detachment and rate constant (King Eq. 9.65, 9.33-9.34):** ED = (dp/dp,max)^1.5 when dp,max is given,
  else 0; K = 1.5(1 + rp)²(Ub + vT)EC EA(1 − ED)Gvτb/(2Rb), Gv the aeration rate and τb the bubble residence
  time in the pulp.
- **Froth (King Sec. 9.7, Eq. 9.66-9.71):** lengths are divided by the cell depth, x′ from the back wall (0)
  to the weir wall (1). The stream function Ψ of the gas satisfies Laplace's equation with Ψ = x′ on the
  pulp-froth interface, 0 on the back wall, αx′ on the top surface and, on the weir wall, 1 up to the weir
  height and 1 − (1 − α)(y′ − W′h)/(H′ − W′h) above. 1 − α is the froth stability coefficient. BeneSim solves
  it by finite differences (5-point stencil); the series of Eq. 9.72-9.74 is not used.
- **Transmission (King Eq. 9.87-9.90, 9.108-9.109):** each streamline that leaves over the weir (Ψ from α
  to 1) is traced from the interface for its residence time τ′; along it S′F = 1 − R′B τ′ and Γ′ = S′F^(−σ),
  σ the share of the attached particles that stay attached when a film breaks. γ = ∫ S′F Γ′ dΨ (first term
  of Eq. 9.108) and Qw/G = 3δ′ ∫ S′F dΨ (first term of Eq. 9.109). Streamlines with S′F ≤ 0 carry nothing.
- **Not built:** the Plateau-border drainage terms (Eq. 9.91-9.107), so γ and Qw/G hold the first terms only.
- **Book example:** King Examples 9.1 (butanol solution: 0.052 N/m, 999.1 kg/m3, 0.001 Pa s), 9.2 (type 5
  particles: galena cubes of 100 µm at 7500 kg/m3 on a 0.5 mm bubble) and 9.3 (Ub 0.016 m/s, the book's
  value); the froth is the Prompt 21 reference case (assumed values: H′ 0.6, W′h 0.3, α 0.3, δ′ 0.01).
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


def liquid_inputs() -> None:
    """Density, viscosity and surface tension of the liquid."""
    number_input("Liquid density ρ (kg/m3)", 500.0, 2000.0, 1.0, "rho", "Density of the liquid.")
    number_input("Viscosity μ (Pa s)", 1e-4, 1.0, 1e-4, "mu", "Dynamic viscosity of the liquid; water 0.001 Pa s.")


def liquid() -> dict[str, float]:
    """The liquid of the settings."""
    return {"rho": number("rho"), "mu": number("mu")}


# ---- bubble rise --------------------------------------------------------------------------------


def rise_settings() -> None:
    """Bubble, load and liquid of the rise tool."""
    with section("Feed", ":material/input:"):
        st.number_input("Particles on the bubble (-)", 0, 10000, step=1, key=key("n_particles"),
                        help="0 for a clean bubble (Example 9.1); 5 galena cubes for Example 9.2.")
        number_input("Particle size (um)", 1.0, 5000.0, 10.0, "size_um", "Side of a cube or diameter of a sphere.")
        number_input("Particle density (kg/m3)", 100.0, 25000.0, 100.0, "rho_particle", "Density of the particles.")
        st.selectbox("Particle shape", SHAPES, key=key("shape"), help="Cubes of side d or spheres of diameter d.")
    with section("Equipment", ":material/settings_input_component:"):
        number_input("Bubble diameter Dbe (mm)", 0.05, 50.0, 0.1, "d_mm", "Equivalent diameter of the bubble.")
    with section("Operating conditions", ":material/settings:"):
        liquid_inputs()
        number_input("Surface tension σs (N/m)", 0.001, 0.2, 0.001, "sigma_s", "Surface tension of the liquid.")


def load_at(d_m: float) -> float:
    """Bubble load L Lmax (kg/m3) of the chosen particles on a bubble of diameter d_m (m)."""
    return bubble_load(float(value("n_particles")), number("size_um") / 1e6, number("rho_particle"), d_m,
                       value("shape"))


def rise_at(d_m: float, loaded: bool = True) -> BubbleRise:
    """The rise of a bubble of diameter d_m (m), with the chosen particles or clean."""
    return rise_velocity(d_m, **liquid(), sigma_s=number("sigma_s"), load=load_at(d_m) if loaded else 0.0)


def rise_curve(loaded: bool) -> list[float]:
    """Ub (m/s) over the chart diameters; NaN where the bubble cannot rise."""
    out = []
    for d in CHART_DIAMETERS_MM:
        try:
            out.append(rise_at(d / 1e3, loaded).ub)
        except ValueError:
            out.append(math.nan)
    return out


def rise_charts(r: BubbleRise) -> list[dict]:
    """Ub against bubble diameter with the book data, and CD against Phi."""
    series: dict[str, Any] = {"Clean bubble": {"y": rise_curve(False), "role": "product1"}}
    if value("n_particles") > 0:
        series["Loaded bubble"] = {"y": rise_curve(True), "role": "product2"}
    series["King Example 9.1 (book)"] = {"x": [1e3 * d for d in BOOK_UB], "y": list(BOOK_UB.values()),
                                         "role": "feed", "markers": True}
    series["Chosen bubble"] = {"x": [number("d_mm")], "y": [r.ub], "role": "extra", "markers": True}
    fig, first = line_chart(CHART_DIAMETERS_MM, series, "Bubble diameter Dbe (mm)", "Rise velocity Ub (m/s)",
                            log_x=True, title="Bubble rise velocity against bubble diameter")
    show_chart(fig, first, key=key("chart_ub"))
    phis = np.geomspace(1.0, 1e6, 121)
    drag = {"Drag coefficient (Eq. 9.58)": {"y": [drag_coefficient(float(p)) for p in phis], "role": "product3"},
            "Chosen bubble": {"x": [r.phi], "y": [r.cd], "role": "extra", "markers": True}}
    fig, second = line_chart(phis, drag, "Φ (-)", "Drag coefficient CD (-)", log_x=True, log_y=True,
                             title="Drag coefficient of a bubble against Φ")
    show_chart(fig, second, key=key("chart_cd"))
    return [first, second]


def book_table() -> pd.DataFrame:
    """The bubbles of King Examples 9.1 and 9.2 in the chosen liquid."""
    e = EXAMPLE_9_2
    rows = [(f"Example 9.1, {fmt(1e3 * d)} mm, clean", 0.0, d, BOOK_UB[d]) for d in EXAMPLE_9_1_BUBBLES_M]
    load = bubble_load(float(e["n_particles"]), float(e["size_m"]), float(e["rho_particle"]), float(e["d_be"]),
                       str(e["shape"]))
    rows.append(("Example 9.2, 0.5 mm, 5 galena cubes", load, float(e["d_be"]), 0.016))
    found = [rise_velocity(d, **liquid(), sigma_s=number("sigma_s"), load=lo) for _, lo, d, _ in rows]
    return pd.DataFrame({"Bubble": [r[0] for r in rows], "Load (kg/m3)": [r[1] for r in rows],
                         "Φ (-)": [f.phi for f in found], "CD (-)": [f.cd for f in found],
                         "Dbe/Dbh (-)": [f.ratio for f in found], "Ub (m/s)": [f.ub for f in found],
                         "Book Ub (m/s)": [r[3] for r in rows]})


def rise_rows(r: BubbleRise, load: float) -> list[tuple]:
    """Results of the rise tool."""
    return [("Bubble load L Lmax", load, "kg/m3"), ("Morton number Mo", r.mo, ""), ("Phi", r.phi, ""),
            ("Drag coefficient CD", r.cd, ""), ("Diameter ratio Dbe/Dbh", r.ratio, ""),
            ("Reynolds number Re", r.re, ""), ("Ta", r.ta, ""), ("Rise velocity Ub", r.ub, "m/s"),
            ("Passes of the iteration", r.passes, "")]


def rise_inputs() -> list[tuple]:
    """Inputs of the rise tool, for the report and Excel."""
    return [("Bubble diameter Dbe", value("d_mm"), "mm"), ("Particles on the bubble", value("n_particles"), ""),
            ("Particle size", value("size_um"), "um"), ("Particle density", value("rho_particle"), "kg/m3"),
            ("Particle shape", value("shape"), ""), ("Liquid density", value("rho"), "kg/m3"),
            ("Viscosity", value("mu"), "Pa s"), ("Surface tension", value("sigma_s"), "N/m")]


def rise_equations(r: BubbleRise) -> list[dict]:
    """The steps of the rise tool with their numbers."""
    return [{"label": "Morton number (King Eq. 9.54)", "latex": TEX["mo"], "values": {"Mo": r.mo}},
            {"label": "Φ (King Eq. 9.59)", "latex": TEX["phi"], "values": {"Φ": r.phi}},
            {"label": "Drag coefficient (King Eq. 9.58)", "latex": TEX["cd"], "values": {"CD": r.cd}},
            {"label": "Diameter ratio (King Eq. 9.50-9.51)", "latex": TEX["ratio"],
             "values": {"Ta": r.ta, "Re": r.re, "Dbe/Dbh": r.ratio}},
            {"label": "Rise velocity (King Eq. 9.55)", "latex": TEX["ub"], "values": {"Ub": (r.ub, "m/s")}}]


def rise_results() -> None:
    """Cards, tabs, actions and footer of the rise tool."""
    start = time.perf_counter()
    try:
        d_m = number("d_mm") / 1e3
        load, r = load_at(d_m), rise_at(d_m)
        table = book_table()
    except ValueError as exc:
        show_error(exc)
        return
    kpi_row([Kpi("Rise velocity Ub", r.ub, "m/s", help="King Eq. 9.55 with the iterated ratio."),
             Kpi("Drag coefficient CD", r.cd, help="King Eq. 9.58; 0.98 from Φ = 1.14 × 10⁴."),
             Kpi("Dbe/Dbh", r.ratio, help="Ratio of the equivalent to the horizontal diameter (Eq. 9.50)."),
             Kpi("Φ", r.phi, help="King Eq. 9.59."),
             Kpi("Bubble load", load, "kg/m3", help="Mass of the attached particles per unit bubble volume.")])
    example_badge(key("example"), ["EX-9.1a"])
    if not r.converged:
        st.warning("The ratio Dbe/Dbh did not settle to 1e-10; the rise velocity is approximate.")
    show_tool("rise", rise_inputs(), rise_rows(r, load), {"King Examples 9.1 and 9.2": table},
              rise_equations(r), lambda: rise_charts(r), start, "Bubble rise velocity")


# ---- collision and attachment -------------------------------------------------------------------


def capture_settings() -> None:
    """Particle, bubble and pulp of the capture tool."""
    with section("Feed", ":material/input:"):
        number_input("Particle diameter dp (um)", 1.0, 2000.0, 5.0, "dp_um", "Diameter of the particle.")
        number_input("Particle settling velocity vT (m/s)", 0.0, 1.0, 0.001, "vt", "Terminal settling velocity.")
        number_input("Mean induction time (s)", 1e-4, 100.0, 0.01, "mean", "Mean of the gamma distribution.")
        number_input("Variance of the induction times (s2)", 1e-6, 100.0, 0.01, "variance",
                     "Variance of the gamma distribution (King Eq. 9.36-9.40).")
    with section("Equipment", ":material/settings_input_component:"):
        number_input("Bubble diameter Db (mm)", 0.05, 50.0, 0.1, "db_mm", "Diameter of the bubble.")
        number_input("Bubble rise velocity Ub (m/s)", 0.001, 1.0, 0.001, "ub",
                     "Example 9.3 uses the book's 0.016 m/s; the Bubble rise tool computes it.")
    with section("Operating conditions", ":material/settings:"):
        number_input("Aeration rate Gv (1/s)", 1e-4, 1.0, 0.001, "gv", "m³ of air per m³ of pulp per second.")
        number_input("Bubble residence time τb (s)", 0.1, 100.0, 0.5, "tau_b", "Time a bubble spends in the pulp.")
        liquid_inputs()
    with section("Model", ":material/tune:"):
        st.toggle("Detachment of coarse particles", key=key("detach"),
                  help="ED = (dp/dp,max)^1.5 (King Eq. 9.65); off: ED = 0.")
        if value("detach"):
            number_input("Largest floatable size dp,max (um)", 1.0, 5000.0, 10.0, "dp_max_um",
                         "Particles of this size or coarser do not stay attached.")


def capture() -> Capture:
    """The rate constant of the settings."""
    return rate_constant(number("dp_um") / 1e6, number("db_mm") / 1e3, number("ub"), number("vt"), number("gv"),
                         number("tau_b"), number("mean"), number("variance"), **liquid(),
                         dp_max_m=number("dp_max_um") / 1e6 if value("detach") else None)


def capture_charts(c: Capture) -> tuple[list[dict], pd.DataFrame]:
    """Sliding time and attached share against collision angle; the induction-time distribution."""
    rp, rb = number("dp_um") / 2e6, number("db_mm") / 2e3
    ts = sliding_time(CHART_ANGLES, rp, rb, c.collision.ub_star, number("vt"))
    f = induction_cdf(ts, number("mean"), number("variance"))
    degrees = np.degrees(CHART_ANGLES)
    fig, first = line_chart(degrees, {"Sliding time ts": {"y": ts, "role": "product1"}},
                            "Collision angle θc (deg)", "Sliding time ts (s)",
                            title="Sliding time against collision angle")
    show_chart(fig, first, key=key("chart_ts"))
    times = np.linspace(0.0, max(4.0 * number("mean"), 2.0 * c.attachment.ts_max), 201)
    series = {"Induction time distribution F(t)": {"y": induction_cdf(times, number("mean"), number("variance")),
                                                   "role": "product3"},
              "ts_max": {"x": [c.attachment.ts_max] * 2, "y": [0.0, 1.0], "role": "feed", "dash": True}}
    fig, second = line_chart(times, series, "Time (s)", "Share of the particles (-)",
                             title="Particles whose induction time is shorter than t")
    show_chart(fig, second, key=key("chart_cdf"))
    table = pd.DataFrame({"Collision angle (deg)": degrees, "Sliding time ts (s)": ts, "F(ts) (-)": f,
                          "cos θc F(ts) (-)": np.cos(CHART_ANGLES) * f})
    return [first, second], table[::10].reset_index(drop=True)


def capture_rows(c: Capture) -> list[tuple]:
    """Results of the capture tool."""
    col, att = c.collision, c.attachment
    return [("Bubble Reynolds number Re_b", col.re_b, ""), ("rp = Rp/Rb", col.rp, ""), ("alpha", col.alpha, ""),
            ("Ub_star", col.ub_star, "m/s"), ("Collision efficiency EC", col.ec, ""),
            ("theta_p", att.theta_p, "rad"), ("theta_L", att.theta_l, "rad"), ("ts_max", att.ts_max, "s"),
            ("Attachment efficiency EA", att.ea, ""), ("Fraction that can never attach", att.never, ""),
            ("Detachment efficiency ED", c.ed, ""), ("Rate constant K", c.k, "1/s")]


def capture_inputs() -> list[tuple]:
    """Inputs of the capture tool, for the report and Excel."""
    rows = [("Particle diameter dp", value("dp_um"), "um"), ("Settling velocity vT", value("vt"), "m/s"),
            ("Mean induction time", value("mean"), "s"), ("Variance of the induction times", value("variance"), "s2"),
            ("Bubble diameter Db", value("db_mm"), "mm"), ("Bubble rise velocity Ub", value("ub"), "m/s"),
            ("Aeration rate Gv", value("gv"), "1/s"), ("Bubble residence time tau_b", value("tau_b"), "s"),
            ("Liquid density", value("rho"), "kg/m3"), ("Viscosity", value("mu"), "Pa s")]
    return rows + ([("Largest floatable size dp,max", value("dp_max_um"), "um")] if value("detach") else [])


def capture_equations(c: Capture) -> list[dict]:
    """The steps of the capture tool with their numbers."""
    col, att = c.collision, c.attachment
    return [{"label": "Bubble Reynolds number and α (King Eq. 9.8)", "latex": TEX["alpha"],
             "values": {"Reb": col.re_b, "α": col.alpha}},
            {"label": "Sliding velocity (King Eq. 9.25-9.26)", "latex": TEX["ub_star"],
             "values": {"Ub*": (col.ub_star, "m/s")}},
            {"label": "Collision efficiency (King Eq. 9.14)", "latex": TEX["ec"], "values": {"EC": col.ec}},
            {"label": "Sliding time (King Eq. 9.27-9.28)", "latex": TEX["ts"],
             "values": {"θp": (att.theta_p, "rad"), "ts_max": (att.ts_max, "s")}},
            {"label": "Induction times (King Eq. 9.36-9.40)", "latex": TEX["cdf"],
             "values": {"Never attach": att.never}},
            {"label": "Attachment efficiency (King Eq. 9.44)", "latex": TEX["ea"], "values": {"EA": att.ea}},
            {"label": "Detachment efficiency (King Eq. 9.65)", "latex": TEX["ed"], "values": {"ED": c.ed}},
            {"label": "Rate constant (King Eq. 9.33-9.34)", "latex": TEX["k"], "values": {"K": (c.k, "1/s")}}]


def capture_results() -> None:
    """Cards, tabs, actions and footer of the capture tool."""
    start = time.perf_counter()
    try:
        c = capture()
    except ValueError as exc:
        show_error(exc)
        return
    kpi_row([Kpi("Collision efficiency EC", c.collision.ec, help="King Eq. 9.14."),
             Kpi("Attachment efficiency EA", c.attachment.ea, help="King Eq. 9.44, integrated numerically."),
             Kpi("ts_max", c.attachment.ts_max, "s", help="Sliding time of a head-on collision (θc = 0)."),
             Kpi("Never attach", c.attachment.never, help="Share whose induction time is longer than ts_max."),
             Kpi("Rate constant K", c.k, "1/s", help="King Eq. 9.33-9.34.")])
    example_badge(key("example"), ["EX-9.3"])
    tables: dict[str, pd.DataFrame] = {}

    def charts() -> list[dict]:
        """Both capture charts; their table joins the Table tab."""
        drawn, table = capture_charts(c)
        tables["Sliding time by collision angle"] = table
        return drawn

    show_tool("capture", capture_inputs(), capture_rows(c), tables, capture_equations(c), charts, start,
              "Collision and attachment")


# ---- froth --------------------------------------------------------------------------------------


def froth_settings() -> None:
    """Froth geometry, stability and films of the froth tool."""
    with section("Equipment", ":material/settings_input_component:"):
        number_input("Froth height H' (-)", 0.05, 5.0, 0.05, "height", "Froth height divided by the cell depth.")
        number_input("Weir height Wh' (-)", 0.01, 5.0, 0.05, "weir",
                     "Height of the weir lip above the pulp-froth interface, divided by the cell depth.")
    with section("Operating conditions", ":material/settings:"):
        number_input("alpha = 1 - froth stability (-)", 0.0, 0.99, 0.05, "alpha",
                     "Share of the gas that leaves through the top of the froth; 1 − α leaves over the weir.")
        number_input("Film breakage rate R'B (-)", 0.0, 10.0, 0.05, "rb", "Normalised film breakage rate.")
        number_input("Share that stays attached σ (-)", 0.0, 1.0, 0.05, "sigma",
                     "Share of the attached particles that stay attached when a film breaks.")
    with section("Model", ":material/tune:"):
        number_input("Film thickness δ' (-)", 0.0, 1.0, 0.001, "delta", "Film thickness divided by the bubble diameter.")
        st.caption("The Plateau-border drainage terms (King Eq. 9.91-9.107) are not built.")


@st.cache_data(show_spinner=False, max_entries=8)
def froth_solution(height: float, weir: float, alpha: float) -> tuple[FrothField, Streamlines]:
    """The stream function and the weir streamlines of a froth (cached)."""
    field = stream_function(height, weir, alpha)
    return field, weir_streamlines(field)


def transmission_chart(lines: Streamlines, gamma: float) -> tuple[dict, pd.DataFrame]:
    """γ against σ for several R'B (King Fig. 9.18 style) with the chosen point."""
    curves = {rb: [transmission(lines, rb, float(s)) for s in CHART_SIGMAS] for rb in CHART_RATES}
    series: dict[str, Any] = {f"R'B = {fmt(rb)}": {"y": curves[rb], "role": role}
                              for rb, role in zip(CHART_RATES, RATE_ROLES)}
    series["Chosen froth"] = {"x": [number("sigma")], "y": [gamma], "role": "feed", "markers": True}
    fig, data = line_chart(CHART_SIGMAS, series, "Share that stays attached σ (-)", "Froth transmission γ (-)",
                           title="Froth transmission against σ")
    show_chart(fig, data, key=key("chart_gamma"))
    table = pd.DataFrame({"σ (-)": CHART_SIGMAS, **{f"γ, R'B = {fmt(rb)} (-)": curves[rb] for rb in CHART_RATES}})
    return data, table[::2].reset_index(drop=True)


def froth_charts(field: FrothField, lines: Streamlines, gamma: float) -> tuple[list[dict], pd.DataFrame]:
    """Streamlines of the gas (King Fig. 9.15 style), γ against σ and τ′ of the weir streamlines."""
    step = CONTOUR_STEP
    fig, first = contour_chart(field.x[::step], field.y[::step], field.psi[::step, ::step],
                               [1.0, field.weir], "Distance from the back wall x' (-)",
                               "Height above the interface y' (-)", "Stream function Ψ (-)",
                               "Streamlines of the gas in the froth", marker="Weir lip")
    show_chart(fig, first, key=key("chart_psi"))
    second, table = transmission_chart(lines, gamma)
    fig, third = line_chart(lines.psi, {"Residence time τ'": {"y": lines.tau, "role": "product1"}},
                            "Streamline Ψ (-)", "Residence time τ' (-)",
                            title="Residence time of the streamlines that leave over the weir")
    show_chart(fig, third, key=key("chart_tau"))
    return [first, second, third], table


def streamline_table(lines: Streamlines) -> pd.DataFrame:
    """One row per weir streamline: Psi, tau', S'F and the solids it carries."""
    rb, sigma = number("rb"), number("sigma")
    return pd.DataFrame({"Ψ (-)": lines.psi, "τ' (-)": lines.tau, "S'F (-)": 1.0 - rb * lines.tau,
                         "S'F Γ' (-)": carried(lines.tau, rb, sigma)})


def froth_rows(gamma: float, water: float, lines: Streamlines) -> list[tuple]:
    """Results of the froth tool."""
    return [("Froth stability coefficient 1 - alpha", 1.0 - number("alpha"), ""),
            ("Shortest tau' over the weir", float(lines.tau.min()), ""),
            ("Longest tau' over the weir", float(lines.tau.max()), ""),
            ("Froth transmission gamma", gamma, ""), ("Lamellar water Qw/G", water, "")]


def froth_inputs() -> list[tuple]:
    """Inputs of the froth tool, for the report and Excel."""
    return [("Froth height H'", value("height"), ""), ("Weir height Wh'", value("weir"), ""),
            ("alpha", value("alpha"), ""), ("Film breakage rate R'B", value("rb"), ""),
            ("Share that stays attached sigma", value("sigma"), ""), ("Film thickness delta'", value("delta"), "")]


def froth_equations(gamma: float, water: float, lines: Streamlines) -> list[dict]:
    """The steps of the froth tool with their numbers."""
    return [{"label": "Stream function of the gas (King Eq. 9.66)", "latex": TEX["laplace"]},
            {"label": "Boundary values (King Eq. 9.69-9.71)", "latex": TEX["walls"],
             "values": {"1 − α": 1.0 - number("alpha")}},
            {"label": "Surviving films along a streamline (King Eq. 9.87-9.90)", "latex": TEX["films"],
             "values": {"τ′ shortest": float(lines.tau.min()), "τ′ longest": float(lines.tau.max())}},
            {"label": "Froth transmission (King Eq. 9.108, first term)", "latex": TEX["gamma"],
             "values": {"γ": gamma}},
            {"label": "Water carried by the lamellae (King Eq. 9.109, first term)", "latex": TEX["water"],
             "values": {"Qw/G": water}}]


def send_gamma(gamma: float) -> None:
    """Button callback: keep gamma for the Flotation page and new flotation banks, and confirm."""
    send_froth_gamma(gamma, f"H' {fmt(number('height'))}, Wh' {fmt(number('weir'))}, α {fmt(number('alpha'))}, "
                            f"R'B {fmt(number('rb'))}, σ {fmt(number('sigma'))}")
    st.toast(f"Froth transmission γ {fmt(gamma)} sent to the Flotation page and to new flotation banks.",
             icon=":material/bubble_chart:")


def froth_results() -> None:
    """Cards, tabs, actions and footer of the froth tool."""
    start = time.perf_counter()
    try:
        field, lines = froth_solution(number("height"), number("weir"), number("alpha"))
        gamma = transmission(lines, number("rb"), number("sigma"))
        water = lamellar_water(lines, number("rb"), number("delta"))
    except ValueError as exc:
        show_error(exc)
        return
    kpi_row([Kpi("Froth transmission γ", gamma, help="First term of King Eq. 9.108."),
             Kpi("Lamellar water Qw/G", water, help="First term of King Eq. 9.109."),
             Kpi("Froth stability 1 − α", 1.0 - number("alpha"), help="Share of the gas that leaves over the weir."),
             Kpi("τ′ over the weir", f"{fmt(float(lines.tau.min()))} to {fmt(float(lines.tau.max()))}",
                 help="Shortest and longest residence time of the weir streamlines (King Eq. 9.87-9.88).")])
    example_badge(key("example"), ["RG-14.1"])
    if np.any(1.0 - number("rb") * lines.tau <= 0.0):
        st.warning("All the films break on some streamlines before they reach the weir (S′F ≤ 0); "
                   "those streamlines carry nothing.")
    st.button("Use this gamma in Flotation", key=key("send_gamma"), icon=":material/send:", on_click=send_gamma,
              args=(gamma,), help="The Flotation page and new flotation banks of the flowsheet builder take this γ.")
    tables = {"Weir streamlines": streamline_table(lines)}

    def charts() -> list[dict]:
        """The three froth charts; the transmission table joins the Table tab."""
        drawn, table = froth_charts(field, lines, gamma)
        tables["Froth transmission by sigma"] = table
        return drawn

    show_tool("froth", froth_inputs(), froth_rows(gamma, water, lines), tables,
              froth_equations(gamma, water, lines), charts, start, "Froth transmission")


# ---- shared -------------------------------------------------------------------------------------


def show_tables(results: list[tuple], tables: dict[str, pd.DataFrame]) -> None:
    """Table tab: the results, then each table."""
    st.markdown("**Results**")
    st.dataframe(values_table({name: (v, u) for name, v, u in results}), hide_index=True, width="content")
    for name, table in tables.items():
        st.markdown(f"**{name}**")
        st.dataframe(fmt_table(table.rename(columns=unit_symbol)), hide_index=True, width="stretch")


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


SETTINGS = {"rise": rise_settings, "capture": capture_settings, "froth": froth_settings}
RESULTS = {"rise": rise_results, "capture": capture_results, "froth": froth_results}

page_header(TITLE, PURPOSE, KING_REF, "Separation", ":material/bubble_chart:")
start_session()
tool = st.segmented_control("Tool", list(TOOLS), format_func=TOOLS.get, required=True, key=key("tool"),
                            help="The rise of one bubble, the capture of particles by a bubble, or the froth.")
settings_box, results_column = settings_panel()
with settings_box:
    example_button(key("example"), {key(name): v for name, v in EXAMPLE.items()})
    SETTINGS[tool]()
with results_column:
    RESULTS[tool]()
