"""Design study: the cyclone battery of the grinding circuit against my design limits
(models/design_study.py, Prompt 26)."""

import time
from typing import Any, NamedTuple

import pandas as pd
import streamlit as st

from models import design_study as ds
from models.templates import GRINDING_DEFAULTS, HEAD_MODES
from models.validity import CL_BASIS, UF_WARN_BASIS
from ui.charts import scatter_chart, show_chart
from ui.equations import show_equations
from ui.format import fmt, fmt_table, highlight_rows, unit_symbol
from ui.layout import (Kpi, check_panel, empty_state, example_button, kpi_row, page_actions, page_header,
                       result_tabs, section, settings_panel, show_error, status_footer)
from ui.state import page_key
from ui.theme import COLORS, rgba

PAGE = "design_study"
TITLE = "Design study"
PURPOSE = "Choose a cyclone battery for the grinding circuit against conflicting requirements"
KING_REF = "King Sec. 10.3, Examples 10.2-10.4"
HEAD_LABELS = {"fixed": "Fixed (King)", "flow": "From flow (Plitt 1976)"}
HEAD_WORDS = {"fixed": "fixed head (King)", "flow": "head from the flow (Plitt 1976)"}  # in titles and the footer
MY_LIMIT = "my design limit"
EXAMPLE: dict[str, Any] = {
    "fresh_tph": 163.2, "head_mode": "fixed", "kP": 1.0, "n_values": "3, 4, 5, 6",
    "du_values": "76, 85, 90, 95, 100", "sump_values": "60, 62, 64, 66.9",
    "p80_max": ds.DEFAULT_P80_UM, "uf_max": round(100.0 * ds.UF_WARN, 6), "cl_max": ds.CL_WARN,
}
TEX = {
    "pressure": r"\Delta P = k_P\,\frac{1.88\,Q^{1.78}\,e^{0.0055\,C_v}}"
                r"{D_c^{0.37}\,D_i^{0.94}\,h^{0.28}\,(D_u^2 + D_o^2)^{0.87}},"
                r" \qquad H = \frac{\Delta P}{\rho_{pulp}\,g}",
    "cl": r"CL = 100\,\frac{\text{underflow solids}}{\text{fresh feed solids}}",
    "phi": r"\phi_{UF} = \frac{\text{solids volume}}{\text{solids volume} + \text{water volume}}",
}
NOTES = """
- **Design question:** which cyclone battery (number of cyclones, spigot diameter Du) and which solids content of
  the cyclone feed (set by the water added at the sump) give the grinding circuit of King Examples 10.2-10.4 a
  fine enough product without an underflow that ropes or a circulating load the mill and pump cannot take.
- **Conflicting requirements:** diluting the cyclone feed makes the product finer but raises the circulating
  load, the water use and the flow; a bigger spigot thins the underflow (less roping) but makes the product
  coarser; more cyclones handle the flow but cost money. Fixed head and head from flow give different answers.
- **Method:** every combination is the Flowsheet studio's grinding template (sump, Plitt cyclones of King Example
  10.2 with kS 2.0, kD 1.0, kL 0.362, ball mill of King Fig. 10.12) solved to convergence. The fresh feed and its
  size distribution are an assumption for this project, not from the book.
- **Head modes:** "Fixed (King)" uses King's 3.81 m whatever the flow; "From flow (Plitt 1976)" finds the head from
  the cyclone's own feed with Plitt's pressure equation (L.R. Plitt, CIM Bulletin 69(776), 1976, as given on the
  SysCAD help page "Cyclone"): dP in kPa with Q in L/min per cyclone, sizes in cm and Cv in % by volume; free
  discharge of both products; kP is a calibration factor.
- **My design limits:** product P80 at most 400 µm (my design limit); underflow at most 55 % solids by volume
  (engineering judgement - adjustable); circulating load at most 400 % (engineering judgement - adjustable). An
  underflow above 64 % by volume is also named as the error level (physics: random close packing of equal
  spheres).
- **Limits of the study:** Plitt's equations are empirical fits with no spigot-capacity limit, so the model does not
  predict roping; the mill model is unconfirmed (King pp. 202-252 missing from our PDF); the study is steady state.
"""
CEP_QUESTIONS = """
1. **Which design do I choose and why?** Which points meet all my limits, and what separates them?
2. **What does it cost?** How many cyclones, how much water (t/h) and how much pump head (m) does my choice need?
3. **What am I not sure of?** Which model limits (empirical fits, no roping in Plitt's model, unconfirmed mill)
   could change the answer? Do the fixed head and the head from flow agree for my choice?
4. **What would I measure in the plant to check it?** Underflow density and discharge shape, feed pressure,
   circulating load, product P80.
"""


def key(name: str) -> str:
    """Widget key on this page."""
    return page_key(PAGE, name)


class Inputs(NamedTuple):
    """The study: fresh feed (t/h), head mode, kP, the value lists and my design limits."""

    fresh_tph: float
    head_mode: str
    kP: float
    n_values: tuple[int, ...]
    du_values_m: tuple[float, ...]
    sump_values_pct: tuple[float, ...]
    limits: ds.DesignLimits


def example_values() -> dict[str, Any]:
    """Widget values of the default study (King's cyclones, the review's grid)."""
    return {key(name): value for name, value in EXAMPLE.items()}


def number(name: str, label: str, low: float, high: float, step: float, help_text: str, fmt_text: str = "%.1f") -> None:
    """A number input of this page."""
    st.number_input(unit_symbol(label), low, high, step=step, format=fmt_text, key=key(name), help=help_text)


def settings() -> tuple[Inputs | None, bool]:
    """The settings panel; returns the inputs (None after an error message) and whether Run was pressed."""
    for name, value in example_values().items():
        st.session_state.setdefault(name, value)
    example_button(key("example"), example_values())
    with section("Feed", ":material/input:"):
        number("fresh_tph", "Fresh feed rate (t/h)", 1.0, 5000.0, 10.0, "Solids in the fresh feed of the circuit.")
    with section("Equipment", ":material/cyclone:"):
        st.text_input("Numbers of cyclones (-)", key=key("n_values"),
                      help="Whole numbers separated by commas, e.g. 3, 4, 5, 6.")
        st.text_input("Spigot diameters Du (mm)", key=key("du_values"),
                      help="Spigot diameters in mm separated by commas; each must be below the vortex finder "
                           f"Do ({1000.0 * GRINDING_DEFAULTS['cyclones']['Do']:g} mm).")
    with section("Operating conditions", ":material/settings:"):
        st.text_input("Cyclone feed solids (% by mass)", key=key("sump_values"),
                      help="Solids contents the sump sets for the cyclone feed, separated by commas.")
        st.segmented_control("Feed head", list(HEAD_MODES), format_func=HEAD_LABELS.get, required=True,
                             key=key("head_mode"), help="King's fixed 3.81 m, or the head Plitt's pressure "
                                                        "equation needs for the cyclones' own feed.")
        if st.session_state[key("head_mode")] == "flow":
            number("kP", "Pressure calibration factor kP (-)", 0.01, 10.0, 0.01,
                   "Multiplies Plitt's pressure drop; 1.0 is Plitt's equation.", "%.3f")
    with section("My design limits", ":material/rule:"):
        number("p80_max", "Product P80 at most (um)", 10.0, 5000.0, 10.0, f"Basis: {MY_LIMIT}.")
        number("uf_max", "Underflow at most (% solids by volume)", 1.0, 100.0, 1.0, f"Basis: {UF_WARN_BASIS}.")
        number("cl_max", "Circulating load at most (%)", 10.0, 5000.0, 25.0, f"Basis: {CL_BASIS}.")
        st.caption(f"P80: {MY_LIMIT}. Underflow: {UF_WARN_BASIS}. Circulating load: {CL_BASIS}.")
    run = st.button("Run", key=key("run"), type="primary", icon=":material/play_arrow:", width="stretch",
                    help="Solve the circuit at every combination (about a third of a second each).")
    return read_inputs(), run


def read_inputs() -> Inputs | None:
    """The inputs from the session; None after a plain error message for bad lists or limits."""
    s = {name: st.session_state[key(name)] for name in EXAMPLE}
    try:
        n_values = tuple(int(v) for v in ds.parse_values(s["n_values"], "Numbers of cyclones (-)", 1, 100, whole=True))
        du_mm = ds.parse_values(s["du_values"], "Spigot diameters Du (mm)", 5.0, 1000.0)
        sump = ds.parse_values(s["sump_values"], "Cyclone feed solids (% by mass)", 5.0, 95.0)
        limits = ds.DesignLimits(float(s["p80_max"]), float(s["uf_max"]) / 100.0, float(s["cl_max"]))
    except ValueError as exc:
        show_error(exc)
        return None
    kP = float(s["kP"]) if s["head_mode"] == "flow" else 1.0
    return Inputs(float(s["fresh_tph"]), s["head_mode"], kP, n_values, tuple(d / 1000.0 for d in du_mm), sump, limits)


@st.cache_data(show_spinner=False, max_entries=2000)
def solved_point(fresh_tph: float, n: int, du_m: float, sump_pct: float, head_mode: str, kP: float) -> dict:
    """One design point with the default limits (cached, so a grid that was run once shows at once)."""
    return ds.run_point(fresh_tph, n, du_m, sump_pct, head_mode, kP)


def grid_key(inp: Inputs) -> tuple:
    """Everything the solved grid depends on (not the limits, which only judge it)."""
    return inp.fresh_tph, inp.n_values, inp.du_values_m, inp.sump_values_pct, inp.head_mode, inp.kP


def run_grid(inp: Inputs) -> pd.DataFrame:
    """Solve the grid point by point inside st.status with a progress bar."""
    points = ds.grid_points(inp.n_values, inp.du_values_m, inp.sump_values_pct)
    rows = []
    with st.status(f"Solving {len(points)} design points", expanded=True) as status:
        bar = st.progress(0.0, text=f"Point 0 of {len(points)}")
        for done, (n, du, sump_pct) in enumerate(points, start=1):
            rows.append(solved_point(inp.fresh_tph, n, du, sump_pct, inp.head_mode, inp.kP))
            bar.progress(done / len(points), text=f"Point {done} of {len(points)}")
        status.update(label=f"Solved {len(points)} design points", state="complete", expanded=False)
    return ds.grid_frame(rows)


def cards(grid: pd.DataFrame) -> None:
    """Points, points meeting my limits, points without a result, and the finest product and lowest
    water of the points that meet them."""
    good = grid[grid[ds.MEETS] == ds.YES]
    kpi_row([
        Kpi("Design points", len(grid), help="Combinations of cyclones, spigot and feed solids that were solved."),
        Kpi("Meet my limits", len(good), color="success" if len(good) else "error",
            help="Points with P80, underflow and circulating load inside my design limits."),
        Kpi("No result", int((grid[ds.MEETS] == ds.NO_RESULT).sum()),
            help="Points where the model has no answer or the recycle did not settle (see Reasons)."),
        Kpi("Finest product that meets", good[ds.P80].min() if len(good) else None, "um",
            "Smallest product P80 of the points that meet my limits."),
        Kpi("Least water that meets", good[ds.WATER].min() if len(good) else None, "t/h",
            "Smallest water added at the sump of the points that meet my limits."),
    ])


def hover(row: pd.Series) -> str:
    """The hover text of a point: all its inputs and main results."""
    return (f"{row[ds.N]:g} cyclones, Du {fmt(row[ds.DU], 'mm')}, feed {fmt(row[ds.SUMP], '%')} solids<br>"
            f"CL {fmt(row[ds.CL], '%')}, P80 {fmt(row[ds.P80], 'um')}<br>"
            f"underflow {fmt(row[ds.UF_VOL], '%')} by volume, water {fmt(row[ds.WATER], 't/h')}<br>"
            f"head {fmt(row[ds.HEAD], 'm')} (Plitt needs {fmt(row[ds.PLITT_HEAD], 'm')})")


def scatter(grid: pd.DataFrame, inp: Inputs) -> dict | None:
    """P80 against circulating load, coloured by the underflow solids by volume, circles for the points
    that meet my limits and crosses for those that fail."""
    solved = grid[grid[ds.MEETS] != ds.NO_RESULT]
    if solved.empty:
        empty_state(":material/scatter_plot:", "Nothing to draw", "No design point has a result.")
        return None
    groups = {}
    for name, meets, symbol in (("Meets my limits", ds.YES, "circle"), ("Fails", ds.NO, "x")):
        part = solved[solved[ds.MEETS] == meets]
        if len(part):
            groups[name] = {"x": part[ds.CL], "y": part[ds.P80], "c": part[ds.UF_VOL],
                            "hover": [hover(r) for _, r in part.iterrows()], "symbol": symbol}
    fig, data = scatter_chart(groups, ds.CL, ds.P80, "Underflow (% by volume)",
                              f"Product P80 against circulating load, {HEAD_WORDS[inp.head_mode]}")
    show_chart(fig, data, key=key("chart_scatter"))
    st.caption(f"My limits: P80 at most {fmt(inp.limits.p80_max_um, 'um')}, circulating load at most "
               f"{fmt(inp.limits.cl_max_pct, '%')}, underflow at most {fmt(100.0 * inp.limits.uf_max, '%')} by "
               "volume. Hover over a point to see its inputs.")
    return data


def table(grid: pd.DataFrame) -> None:
    """The grid with the points that meet my limits highlighted."""
    shown = grid.rename(columns=unit_symbol)
    styler = fmt_table(shown, {c: "percent" for c in shown.columns if "(%" in c})
    st.dataframe(highlight_rows(styler, grid[ds.MEETS] == ds.YES, rgba(COLORS["pass"], 0.16)), hide_index=True,
                 width="stretch")
    st.caption("Highlighted rows meet my design limits. Reasons say why a point fails.")
    st.download_button("Download CSV", grid.to_csv(index=False).encode("utf-8"), "BeneSim_design_study.csv",
                       "text/csv", key=key("csv"), icon=":material/download:")


def equations(grid: pd.DataFrame, inp: Inputs) -> list[dict]:
    """The equations of the study with the values of its first point that has a result."""
    first = grid[grid[ds.MEETS] != ds.NO_RESULT]
    row = first.iloc[0] if len(first) else None
    values = (lambda name, unit="": (row[name], unit)) if row is not None else (lambda name, unit="": ("-", unit))
    return [
        {"label": "Plitt (1976) pressure equation, original units (SysCAD help page 'Cyclone')",
         "latex": TEX["pressure"], "values": {"kP": inp.kP, "Flow per cyclone": values(ds.Q, "m3/h"),
                                              "Head Plitt needs (kP 1)": values(ds.PLITT_HEAD, "m")}},
        {"label": "Circulating load (King Sec. 10.3)", "latex": TEX["cl"],
         "values": {"Circulating load": values(ds.CL, "%")}},
        {"label": "Solids by volume of the underflow (water 1 t/m3)", "latex": TEX["phi"],
         "values": {"Underflow": values(ds.UF_VOL, "%")}},
    ]


def input_rows(inp: Inputs) -> list[tuple]:
    """The settings, for the report and Excel."""
    return [("Fresh feed", inp.fresh_tph, "t/h"), ("Feed head", HEAD_LABELS[inp.head_mode], ""),
            ("kP", inp.kP, ""), ("Numbers of cyclones", ", ".join(map(str, inp.n_values)), ""),
            ("Spigot diameters Du", ", ".join(f"{1000.0 * d:g}" for d in inp.du_values_m), "mm"),
            ("Cyclone feed solids", ", ".join(f"{v:g}" for v in inp.sump_values_pct), "%"),
            ("My limit: product P80 at most", inp.limits.p80_max_um, "um"),
            ("My limit: underflow at most", 100.0 * inp.limits.uf_max, "% by volume"),
            ("My limit: circulating load at most", inp.limits.cl_max_pct, "%")]


def result_rows(grid: pd.DataFrame) -> list[tuple]:
    """The counts and the points that meet my limits, for the report and Excel."""
    good = grid[grid[ds.MEETS] == ds.YES]
    rows = [("Design points", len(grid), ""), ("Meet my limits", len(good), ""),
            ("No result", int((grid[ds.MEETS] == ds.NO_RESULT).sum()), "")]
    return rows + [(f"Meets: {r[ds.N]:g} cyclones, Du {r[ds.DU]:g} mm, feed {r[ds.SUMP]:g} %",
                    f"CL {fmt(r[ds.CL], '%')}, P80 {fmt(r[ds.P80], 'um')}, water {fmt(r[ds.WATER], 't/h')}", "")
                   for _, r in good.iterrows()]


def show_results(inp: Inputs | None, run: bool) -> None:
    """Run on the button (or show the last run of these inputs), then cards, tabs, actions and footer."""
    if inp is None:
        return
    done = st.session_state.setdefault(key("ran"), [])
    if run and grid_key(inp) not in done:
        done.append(grid_key(inp))
    if grid_key(inp) not in done:
        empty_state(":material/science:", "Not run yet",
                    "Choose the values to study on the left and press Run (about 30 s for 80 points).")
        return
    start = time.perf_counter()
    grid = ds.apply_limits(run_grid(inp), inp.limits)
    cards(grid)
    with st.expander("How to use this in your CEP", icon=":material/school:"):
        st.markdown(CEP_QUESTIONS)
    tabs = result_tabs()
    with tabs.charts:
        chart = scatter(grid, inp)
    with tabs.table:
        table(grid)
    steps = equations(grid, inp)
    with tabs.equations:
        show_equations(steps)
    with tabs.notes:
        st.markdown(NOTES)
    with tabs.check:
        check_panel([])
    page_actions(PAGE, TITLE, KING_REF, input_rows(inp), result_rows(grid), tables={"Design grid": grid},
                 charts=[chart] if chart else [], check_ids=[], equations=steps, sheets={"Design grid": grid},
                 purpose=PURPOSE)
    status_footer("Grinding template at every design point", KING_REF, time.perf_counter() - start,
                  f"{len(grid)} points, {HEAD_WORDS[inp.head_mode]}")


page_header(TITLE, PURPOSE, KING_REF, "Plant", ":material/science:")
settings_box, results_column = settings_panel()
with settings_box:
    inputs, run_pressed = settings()
with results_column:
    show_results(inputs, run_pressed)
