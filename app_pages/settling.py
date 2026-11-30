"""Settling velocity: how fast a particle settles in a fluid, King (2012) Sec. 4.5."""

import time
from typing import NamedTuple

import numpy as np
import pandas as pd
import streamlit as st

from models.settling import (DRAG_MODELS, G, SIZE_METHODS, Result, drag_coefficient, flow_regime,
                             size_for_velocity, terminal_velocity, terminal_velocity_nonspherical)
from ui import motion
from ui.charts import SIZE_TITLE, bar_chart, line_chart, settling_animation, show_chart
from ui.equations import show_equations, values_table
from ui.format import fmt, fmt_table, unit_symbol
from ui.layout import (Kpi, check_panel, example_badge, example_button, kpi_row, page_actions, page_header,
                       result_tabs, section, settings_panel, show_error, status_footer)
from ui.state import page_key

PAGE = "settling"
TITLE = "Settling velocity"
PURPOSE = "How fast a particle settles in a fluid"
KING_REF = "King Sec. 4.5, Eq. 4.89-4.134"
CHECK_IDS = ["EX-4.1", "EX-4.1b", "EX-4.2", "EX-4.3", "EX-4.4"]
MODES = {"velocity": "Velocity from size", "size": "Size from velocity"}
SPHERE_METHODS = {"karamanev": "Karamanev", "karamanev_printed": "Karamanev as printed",
                  "concha_almendra": "Concha-Almendra", "stokes": "Stokes"}
FORWARD = {"eq494": "karamanev", "concha_almendra": "concha_almendra"}  # route 1 for chart 2
SIZE_ROUTES = {"eq494": "eq494", "concha_almendra": "concha_almendra_size"}
SOLIDS = {"Quartz": 2650.0, "Galena": 7500.0}
CURVE_SIZES_UM = np.geomspace(1.0, 10_000.0, 121)
ARCHIMEDES_LINE = ("Karamanev as printed uses Φ1 in place of the Archimedes number Ar = 0.75 Φ1 "
                   "(King Eq. 4.93), so it does not reduce to Stokes' law and gives velocities up "
                   "to 15 % too high.")
REGIME_HELP = ("Stokes below Rep = 1 (King Eq. 4.113); Newton above Rep = 1,000, a common "
               "textbook boundary that is not from King; intermediate in between.")
RACE_SIZES = (0.5, 1.0, 2.0)  # animated chart: half, the same and twice this particle's size


def key(name: str) -> str:
    """Widget key on this page."""
    return page_key(PAGE, name)


EXAMPLE = {key("mode"): "velocity", key("size_um"): 100.0, key("velocity_mm_s"): 7.4,
           key("rho_s"): 2820.0, key("rho_f"): 982.0, key("mu_mpas"): 1.3, key("psi"): 1.0,
           key("sphere_method"): "karamanev", key("size_method"): "eq494"}

TEX = {
    "dp_star": r"d_p^* = \left[\frac{4}{3}\,\frac{(\rho_s-\rho_f)\,\rho_f\,g}{\mu^2}\right]^{1/3}"
               r" d_p, \qquad \Phi_1 = d_p^{*3}",
    "vt_star": r"V_T^* = \left[\frac{3}{4}\,\frac{\rho_f^2}{(\rho_s-\rho_f)\,\mu\,g}\right]^{1/3}"
               r" v_T, \qquad \Phi_2 = V_T^{*3}",
    "karamanev": r"C_D = \frac{432}{Ar}\left(1 + 0.0470\,Ar^{2/3}\right)"
                 r" + \frac{0.517}{1 + 154\,Ar^{-1/3}}, \qquad Ar = 0.75\,\Phi_1",
    "karamanev_printed": r"C_D = \frac{432}{\Phi_1}\left(1 + 0.0470\,\Phi_1^{2/3}\right)"
                         r" + \frac{0.517}{1 + 154\,\Phi_1^{-1/3}} \quad \text{(as printed)}",
    "route1": r"Re_p = \sqrt{\Phi_1/C_D}, \qquad v_T = \frac{Re_p\,\mu}{d_p\,\rho_f}",
    "ca_velocity": r"V_T^* = \frac{20.52}{d_p^*}\left[\left(1 + 0.0921\,d_p^{*1.5}\right)^{1/2}"
                   r" - 1\right]^2",
    "from_vt_star": r"v_T = V_T^* \Big/ \left[\frac{3}{4}\,\frac{\rho_f^2}{(\rho_s-\rho_f)\,\mu\,g}"
                    r"\right]^{1/3}, \qquad Re_p = d_p^* V_T^*, \qquad C_D = d_p^*/V_T^{*2}",
    "stokes": r"v_T = \frac{(\rho_s-\rho_f)\,g\,d_p^2}{18\,\mu}",
    "groups": r"Re_p = \frac{d_p\,v_T\,\rho_f}{\mu}, \qquad C_D = \frac{d_p^*}{V_T^{*2}}",
    "eq494": r"C_D = \frac{4.90}{\Phi_2^{1/2}}\left(1 + 0.243\,\Phi_2^{1/3}\right)"
             r" + \frac{0.416}{1 + 3.91\times10^4/\Phi_2}",
    "route2": r"Re_p = C_D\,\Phi_2, \qquad d_p = \frac{Re_p\,\mu}{v_T\,\rho_f}",
    "ca_size": r"d_p^* = 0.070\left[\left(1 + \frac{68.49}{V_T^{*1.5}}\right)^{1/2} + 1\right]^2"
               r" V_T^{*2}",
    "from_dp_star": r"d_p = d_p^* \Big/ \left[\frac{4}{3}\,\frac{(\rho_s-\rho_f)\,\rho_f\,g}{\mu^2}"
                    r"\right]^{1/3}, \qquad Re_p = d_p^* V_T^*, \qquad C_D = d_p^*/V_T^{*2}",
    "shape": r"d_e = \left(\frac{6\,v_p}{\pi}\right)^{1/3}, \qquad \psi = \frac{\pi d_e^2}{a_p},"
             r" \qquad \lambda = \frac{\rho_s}{\rho_f}",
    "factors": r"f_A = \frac{5.42 - 4.75\,\psi}{0.67}, \quad f_B = \left[0.843\,f_A\,\log_{10}"
               r"\frac{\psi}{0.065}\right]^{-1/2}, \quad f_C = \lambda^{-0.0145}, \quad"
               r" f_D = \lambda^{0.00725}",
    "greek": r"\alpha = f_B^2, \quad \beta = \frac{1}{f_A^{1/2} f_B^2}, \quad \gamma = f_D^2,"
             r" \quad \eta = \frac{1}{f_C^{1/2} f_D^2}",
    "modified": r"d_{eM}^* = d_e^*\,\beta^{2/3}\eta^{2/3}, \qquad V_M^* = \frac{20.52}{d_{eM}^*}"
                r"\left[\left(1 + 0.0921\,d_{eM}^{*1.5}\right)^{1/2} - 1\right]^2",
    "cb_velocity": r"V_T^* = V_M^*\,\alpha\,\gamma\,\beta^{2/3}\eta^{2/3}, \qquad v_T = V_T^*"
                   r" \Big/ \left[\frac{3}{4}\,\frac{\rho_f^2}{(\rho_s-\rho_f)\,\mu\,g}\right]^{1/3}",
}
DP_STAR = ("Dimensionless size (King Eq. 4.100)", "dp_star",
           ("dp", "rho_s", "rho_f", "mu", "g", "dp*", "Phi1"))
VT_STAR = ("Dimensionless velocity (King Eq. 4.101)", "vt_star",
           ("vT", "rho_s", "rho_f", "mu", "g", "VT*", "Phi2"))
# Route key -> steps of (label, TEX key, quantities shown with their numbers).
ROUTES: dict[str, list[tuple[str, str, tuple[str, ...]]]] = {
    "karamanev": [DP_STAR,
                  ("Karamanev drag coefficient (King Eq. 4.93)", "karamanev", ("Ar", "CD")),
                  ("Route 1: Reynolds number and velocity", "route1", ("Rep", "vT"))],
    "karamanev_printed": [DP_STAR, ("Karamanev drag coefficient as printed (King Eq. 4.93)",
                                    "karamanev_printed", ("Phi1", "CD")),
                          ("Route 1: Reynolds number and velocity", "route1", ("Rep", "vT"))],
    "concha_almendra": [DP_STAR, ("Concha-Almendra (King Eq. 4.108)", "ca_velocity", ("VT*",)),
                        ("Velocity from VT* (King Eq. 4.101)", "from_vt_star",
                         ("vT", "Rep", "CD"))],
    "stokes": [("Stokes' law (King Eq. 4.113)", "stokes",
                ("dp", "rho_s", "rho_f", "mu", "g", "vT")),
               ("Reynolds number and drag coefficient", "groups", ("Rep", "dp*", "VT*", "CD"))],
    "eq494": [VT_STAR, ("Drag coefficient from Φ2 (King Eq. 4.94)", "eq494", ("CD",)),
              ("Route 2: Reynolds number and size", "route2", ("Rep", "dp"))],
    "concha_almendra_size": [VT_STAR, ("Concha-Almendra (King Eq. 4.109)", "ca_size", ("dp*",)),
                             ("Size from dp* (King Eq. 4.100)", "from_dp_star",
                              ("dp", "Rep", "CD"))],
    "concha_barrientos": [
        ("Shape and density ratio (King Eq. 4.114-4.134)", "shape", ("de", "psi", "lam")),
        ("Concha-Barrientos factors", "factors", ("fA", "fB", "fC", "fD")),
        ("Shape constants", "greek", ("alpha", "beta", "gamma", "eta")),
        (DP_STAR[0], "dp_star", ("de", "rho_s", "rho_f", "mu", "g", "dp*")),
        ("Modified size and velocity", "modified", ("deM*", "VM*")),
        ("Terminal velocity", "cb_velocity", ("VT*", "vT", "Rep", "CD"))],
}
QUANTITIES: dict[str, tuple[str, str]] = {
    "dp": ("dp, particle size", "m"), "de": ("de, equivalent volume diameter", "m"),
    "vT": ("vT, terminal velocity", "m/s"), "rho_s": ("ρs, solid density", "kg/m3"),
    "rho_f": ("ρf, fluid density", "kg/m3"), "mu": ("μ, viscosity", "Pa s"),
    "g": ("g, gravity", "m/s2"), "dp*": ("dp*", ""), "VT*": ("VT*", ""), "Phi1": ("Φ1", ""),
    "Phi2": ("Φ2", ""), "Ar": ("Ar, Archimedes number", ""), "CD": ("CD, drag coefficient", ""),
    "Rep": ("Rep, Reynolds number", ""), "psi": ("ψ, sphericity", ""),
    "lam": ("λ = ρs/ρf", ""), "fA": ("fA", ""), "fB": ("fB", ""), "fC": ("fC", ""),
    "fD": ("fD", ""), "alpha": ("α", ""), "beta": ("β", ""), "gamma": ("γ", ""), "eta": ("η", ""),
    "deM*": ("deM*", ""), "VM*": ("VM*", ""),
}
NOTES = """
- **Model (King Sec. 4.5):** a particle settling at its terminal velocity in a fluid.
  Dimensionless groups: Rep = dp·vT·ρf/μ, Φ1 = CD·Rep², Φ2 = Rep/CD; dimensionless size
  dp* (Eq. 4.100) and velocity VT* (Eq. 4.101) with g = 9.81 m/s². At terminal velocity
  Φ1 = dp*³, Φ2 = VT*³, Rep = dp*·VT* and CD = dp*/VT*².
- **Velocity from size (route 1):** Φ1 = dp*³, CD from Karamanev (Eq. 4.93),
  Rep = √(Φ1/CD), vT = Rep·μ/(dp·ρf). Concha-Almendra (Eq. 4.108) gives VT* from dp*.
- **Size from velocity (route 2):** Φ2 = VT*³, CD from Eq. 4.94, Rep = CD·Φ2,
  dp = Rep·μ/(vT·ρf). Concha-Almendra (Eq. 4.109) gives dp* from VT*.
- **Karamanev and the Archimedes number:** Eq. 4.93 uses Ar = 0.75·Φ1. The book prints it
  with Φ1 in place of Ar; as printed it does not reduce to Stokes' law (CD·Rep tends to
  20.8, not 24) and gives velocities up to 15 % too high. BeneSim uses Ar; "Karamanev as
  printed" is there only to reproduce King Example 4.1.
- **Stokes' law (Eq. 4.113)** holds for Rep < 1; the page warns above that.
- **Drag curves:** Abraham (Eq. 4.89) for Rep < 3,000 and Turton-Levenspiel (Eq. 4.90) for
  Rep < 2 × 10⁵.
- **Non-spherical particles:** Concha-Barrientos (Eq. 4.114-4.134), with the equivalent
  volume diameter de = (6·vp/π)^(1/3), the sphericity ψ = π·de²/ap and λ = ρs/ρf. Size from
  velocity treats the particle as a sphere.
- **Units:** the models work in SI (m, kg/m³, s, Pa s); the page shows µm, mm/s and mPa s.
"""


class Inputs(NamedTuple):
    """The settings in page units: given = size in um or velocity in mm/s (by mode)."""

    mode: str
    given: float
    rho_s: float
    rho_f: float
    mu_mpas: float
    psi: float
    method: str

    @property
    def mu(self) -> float:
        """Viscosity in Pa s."""
        return self.mu_mpas / 1000.0

    @property
    def nonspherical(self) -> bool:
        """True when the velocity of a non-spherical particle is asked (Concha-Barrientos)."""
        return self.mode == "velocity" and self.psi < 1.0

    @property
    def route(self) -> str:
        """Key of the calculation route in ROUTES."""
        if self.nonspherical:
            return "concha_barrientos"
        return self.method if self.mode == "velocity" else SIZE_ROUTES[self.method]


def settings() -> Inputs:
    """The settings panel: book example, particle, fluid and model inputs."""
    for name, value in EXAMPLE.items():
        st.session_state.setdefault(name, value)
    example_button(key("example"), EXAMPLE)
    with section("Particle", ":material/grain:"):
        mode = st.segmented_control("Calculate", list(MODES), format_func=MODES.get, required=True,
                                    key=key("mode"), help="Velocity from a known size (route 1), "
                                    "or the size that settles at a known velocity (route 2).")
        if mode == "velocity":
            given = st.number_input(unit_symbol("Particle size (um)"), 1.0, 10_000.0, step=10.0,
                                    format="%.1f", key=key("size_um"),
                                    help="Diameter of the sphere; for a non-spherical particle, the "
                                         "diameter of the sphere of the same volume (de).")
        else:
            given = st.number_input("Terminal velocity (mm/s)", 0.001, 10_000.0, step=0.1,
                                    format="%.3f", key=key("velocity_mm_s"),
                                    help="The settling velocity of the particle in still fluid.")
        rho_s = st.number_input(unit_symbol("Solid density (kg/m3)"), 100.0, 25_000.0, step=10.0,
                                format="%.0f", key=key("rho_s"),
                                help="Density of the particle; quartz is 2,650 and galena 7,500.")
        psi = st.number_input("Sphericity (1 = sphere)", 0.1, 1.0, step=0.01, format="%.3f",
                              key=key("psi"), disabled=mode == "size",
                              help="Surface of the sphere of the same volume divided by the particle "
                                   "surface; a cube has 0.806. Below 1 the Concha-Barrientos method "
                                   "is used. Size from velocity treats the particle as a sphere.")
    with section("Fluid", ":material/water_drop:"):
        rho_f = st.number_input(unit_symbol("Fluid density (kg/m3)"), 0.5, 20_000.0, step=1.0,
                                format="%.1f", key=key("rho_f"),
                                help="Density of the fluid; the book examples use 982.")
        mu = st.number_input("Viscosity (mPa s)", 0.001, 100_000.0, step=0.1, format="%.3f",
                             key=key("mu_mpas"),
                             help="Dynamic viscosity of the fluid; the book examples use 1.3 mPa s.")
    with section("Model", ":material/function:"):
        method = method_input(mode, psi)
    return Inputs(mode, given, rho_s, rho_f, mu, psi, method)


def method_input(mode: str, psi: float) -> str:
    """The method selectbox: route-1 sphere methods, or the route-2 methods."""
    if mode == "size":
        return st.selectbox("Method", list(SIZE_METHODS), format_func=SIZE_METHODS.get,
                            key=key("size_method"),
                            help="King Eq. 4.94 (route 2) or Concha-Almendra (Eq. 4.109).")
    return st.selectbox("Method", list(SPHERE_METHODS), format_func=SPHERE_METHODS.get,
                        key=key("sphere_method"), disabled=psi < 1.0,
                        help="Karamanev (Eq. 4.93 with Ar), Karamanev as printed in the book, "
                             "Concha-Almendra (Eq. 4.108) or Stokes (Eq. 4.113, Rep < 1). A "
                             "sphericity below 1 uses Concha-Barrientos instead.")


def sphere(dp: float, rho_s: float, inp: Inputs, method: str) -> Result:
    """Route-1 result for a sphere of size dp (m) by `method`, a key of SPHERE_METHODS."""
    printed = method == "karamanev_printed"
    return terminal_velocity(dp, rho_s, inp.rho_f, inp.mu, "karamanev" if printed else method,
                             printed)


def route_1(dp: float, rho_s: float, inp: Inputs) -> Result:
    """Velocity of a particle of size dp (m) with the page's shape, fluid and method.

    In size-from-velocity mode the matching route-1 method of FORWARD is used.
    """
    if inp.nonspherical:
        return terminal_velocity_nonspherical(dp, inp.psi, rho_s, inp.rho_f, inp.mu)
    return sphere(dp, rho_s, inp, inp.method if inp.mode == "velocity" else FORWARD[inp.method])


def calculate(inp: Inputs) -> Result:
    """The page's particle: its velocity (route 1) or its size (route 2), SI values."""
    if inp.mode == "size":
        return size_for_velocity(inp.given / 1e3, inp.rho_s, inp.rho_f, inp.mu, inp.method)
    return route_1(inp.given / 1e6, inp.rho_s, inp)


def every_method(dp: float, inp: Inputs) -> pd.DataFrame:
    """Velocity of a particle of size dp (m) by every route-1 method (page units)."""
    results = [sphere(dp, inp.rho_s, inp, m) for m in SPHERE_METHODS]
    if inp.nonspherical:
        results.append(route_1(dp, inp.rho_s, inp))
    return pd.DataFrame({"Method": [r["method"] for r in results],
                         "Terminal velocity (mm/s)": [r["vT"] * 1e3 for r in results],
                         "Reynolds number": [r["Rep"] for r in results],
                         "Drag coefficient": [r["CD"] for r in results],
                         "Flow regime": [flow_regime(r["Rep"]) for r in results]})


def drag_chart(r: Result) -> dict:
    """Chart 1: drag coefficient against Reynolds number, log-log, with the particle marked."""
    low = min(1e-2, r["Rep"] / 5.0)
    series = {}
    for (model, (name, largest)), role in zip(DRAG_MODELS.items(), ("product1", "product2")):
        reps = np.geomspace(low, largest, 160, endpoint=False)
        series[name] = {"x": reps, "y": [drag_coefficient(x, model) for x in reps], "role": role}
    series["This particle"] = {"x": [r["Rep"]], "y": [r["CD"]], "role": "extra", "markers": True}
    fig, data = line_chart([], series, "Particle Reynolds number Rep (-)", "Drag coefficient CD (-)",
                           log_x=True, log_y=True, title="Drag coefficient against Reynolds number")
    show_chart(fig, data, key=key("chart_drag"))
    return data


def velocity_chart(inp: Inputs, r: Result) -> dict:
    """Chart 2: velocity against size, 1 um to 10 mm, for this solid, quartz and galena."""
    solids = {f"This solid ({fmt(inp.rho_s, 'kg/m3')})": inp.rho_s}
    solids.update({f"{name} ({fmt(rho, 'kg/m3')})": rho for name, rho in SOLIDS.items()
                   if rho > inp.rho_f})
    series = {}
    for (name, rho), role in zip(solids.items(), ("product1", "product2", "product3")):
        velocities = [route_1(d / 1e6, rho, inp)["vT"] * 1e3 for d in CURVE_SIZES_UM]
        series[name] = {"y": velocities, "role": role}
    series["This particle"] = {"x": [r["dp"] * 1e6], "y": [r["vT"] * 1e3], "role": "extra",
                               "markers": True}
    method = route_1(r["dp"], inp.rho_s, inp)["method"]
    fig, data = line_chart(CURVE_SIZES_UM, series, SIZE_TITLE, "Terminal velocity (mm/s)", log_x=True,
                           log_y=True, title=f"Terminal velocity against size ({method})")
    show_chart(fig, data, key=key("chart_velocity"))
    return data


def methods_chart(methods: pd.DataFrame) -> dict:
    """Chart 3: the particle's velocity by every method as bars, with the note on Karamanev."""
    fig, data = bar_chart(list(methods["Method"]), list(methods["Terminal velocity (mm/s)"]),
                          "Terminal velocity of this particle by every method", x_title="Method",
                          y_title="Terminal velocity (mm/s)")
    show_chart(fig, data, key=key("chart_methods"))
    st.caption(ARCHIMEDES_LINE)
    return data


def settling_race(inp: Inputs, r: Result) -> None:
    """Animated chart: this particle and particles half and twice its size (RACE_SIZES) falling at
    the terminal velocities of the page's method."""
    particles = {fmt(r["dp"] * factor * 1e6, "um"): route_1(r["dp"] * factor, inp.rho_s, inp)["vT"]
                 for factor in RACE_SIZES}
    fig, data = settling_animation(particles)
    show_chart(fig, data, key=key("chart_race"))
    st.caption("Press Play: each particle falls at its terminal velocity from the top of a still column; "
               "the slider shows the time. The column depth is a drawing choice, not a model input.")


def equations(inp: Inputs, r: Result) -> list[dict]:
    """The steps of the route taken, each with its numbers (SI units)."""
    numbers = {**r, "de": r["dp"], "rho_s": inp.rho_s, "rho_f": inp.rho_f, "mu": inp.mu, "g": G}
    items = []
    for label, tex, names in ROUTES[inp.route]:
        values = {QUANTITIES[n][0]: (numbers[n], QUANTITIES[n][1]) for n in names}
        items.append({"label": label, "latex": TEX[tex], "values": values})
    return items


def result_rows(r: Result) -> list[tuple]:
    """The particle's results in page units, for the table, the report and Excel."""
    return [("Terminal velocity", r["vT"] * 1e3, "mm/s"), ("Particle size", r["dp"] * 1e6, "um"),
            ("Reynolds number", r["Rep"], ""), ("Drag coefficient", r["CD"], ""),
            ("Flow regime", flow_regime(r["Rep"]), ""), ("Dimensionless size dp*", r["dp*"], ""),
            ("Dimensionless velocity VT*", r["VT*"], ""), ("Method", r["method"], "")]


def input_rows(inp: Inputs) -> list[tuple]:
    """The settings in page units, for the report and Excel."""
    given = ("Particle size", inp.given, "um") if inp.mode == "velocity" else (
        "Terminal velocity", inp.given, "mm/s")
    return [("Calculate", MODES[inp.mode], ""), given, ("Solid density", inp.rho_s, "kg/m3"),
            ("Fluid density", inp.rho_f, "kg/m3"), ("Viscosity", inp.mu_mpas, "mPa s"),
            ("Sphericity", inp.psi, "")]


def cards(inp: Inputs, r: Result) -> None:
    """The four result cards: the answer, Rep, CD and the flow regime."""
    if inp.mode == "velocity":
        answer = Kpi("Terminal velocity", r["vT"] * 1e3, "mm/s", f"By {r['method']}.")
    else:
        answer = Kpi("Particle size", r["dp"] * 1e6, "um",
                     f"The sphere that settles at this velocity, by {r['method']}.")
    kpi_row([answer,
             Kpi("Reynolds number", r["Rep"], help="Particle Reynolds number Rep = dp·vT·ρf/μ."),
             Kpi("Drag coefficient", r["CD"], help="CD = dp*/VT*² at terminal velocity."),
             Kpi("Flow regime", flow_regime(r["Rep"]), help=REGIME_HELP)])
    example_badge(key("example"), ["EX-4.1b"])


def messages(inp: Inputs, r: Result) -> None:
    """Validity warnings and notes about the method used."""
    if "warning" in r:
        st.warning(str(r["warning"]), icon=":material/warning:")
    if inp.nonspherical:
        st.info("Sphericity below 1: the Concha-Barrientos method (King Eq. 4.114-4.134) is used, "
                "and the size is the equivalent volume diameter de.", icon=":material/info:")
    elif inp.mode == "size" and inp.psi < 1.0:
        st.info("Size from velocity treats the particle as a sphere; the sphericity is used only "
                "for velocity from size.", icon=":material/info:")


def show_results(inp: Inputs) -> None:
    """Cards, the five tabs, the actions and the footer."""
    start = time.perf_counter()
    try:
        r = calculate(inp)
        methods = every_method(r["dp"], inp)
    except ValueError as exc:
        show_error(exc)
        return
    messages(inp, r)
    cards(inp, r)
    tabs = result_tabs()
    with tabs.charts:
        charts = [drag_chart(r), velocity_chart(inp, r), methods_chart(methods)]
        if motion.enabled():
            settling_race(inp, r)
    with tabs.table:
        st.markdown("**This particle**")
        st.dataframe(values_table({name: (value, unit) for name, value, unit in result_rows(r)}),
                     hide_index=True, width="content")
        st.markdown("**Every method for this particle**")
        st.dataframe(fmt_table(methods.rename(columns=unit_symbol)), hide_index=True,
                     width="stretch")
    with tabs.equations:
        show_equations(equations(inp, r))
    with tabs.notes:
        st.markdown(NOTES)
    with tabs.check:
        check_panel(CHECK_IDS)
    seconds = time.perf_counter() - start
    page_actions(PAGE, TITLE, KING_REF, input_rows(inp), result_rows(r),
                 tables={"Methods": methods}, charts=charts, check_ids=CHECK_IDS,
                 equations=equations(inp, r), sheets={"Methods": methods}, purpose=PURPOSE)
    status_footer(str(r["method"]), KING_REF, seconds)


page_header(TITLE, PURPOSE, KING_REF, "Particles",
            ":material/south:")
settings_box, results_column = settings_panel()
with settings_box:
    inputs = settings()
with results_column:
    show_results(inputs)
