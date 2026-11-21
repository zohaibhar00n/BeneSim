"""Flowsheet studio: whole circuits with recycle streams, solved by the sequential modular
method, King (2012) Sec. 10.3."""

import time
from typing import Any, NamedTuple

import numpy as np
import pandas as pd
import streamlit as st

from models.flowsheet import FlowsheetResult, stream_table
from models.stream import Stream
from models.templates import TEMPLATES, Template, solve_template, summary, what_if_feed_rate
from ui.charts import line_chart, show_chart, size_curve_chart
from ui.diagrams import SIZE_UNITS, flowsheet_diagram
from ui.equations import show_equations, values_table
from ui.format import fmt, fmt_pct, fmt_table, unit_symbol
from ui.layout import (Kpi, check_panel, example_button, kpi_row, page_actions, page_header,
                       result_tabs, section, settings_panel, show_error, status_footer)
from ui.state import page_key

PAGE = "flowsheet"
TITLE = "Flowsheet studio"
PURPOSE = "Solve whole circuits with recycle streams"
KING_REF = "King Sec. 10.3"
CHECK_IDS = ["FIG-10.1", "RG-7.1", "RG-7.2"]
TOLERANCE = 1e-10
SOLVER = {"damping": 1.0, "max_passes": 500}


def key(name: str) -> str:
    """Widget key on this page."""
    return page_key(PAGE, name)


class Field(NamedTuple):
    """A unit input: label with unit, min, max, step, format ("" for a whole number, "toggle"
    for on/off) and help text."""

    label: str
    low: float
    high: float
    step: float
    format: str
    help: str


FEED_FIELDS: dict[str, Field] = {
    "solids_tph": Field("Fresh feed rate (t/h)", 1.0, 5000.0, 10.0, "%.1f", "Solids in the fresh feed."),
    "percent_solids": Field("Fresh feed solids (% by mass)", 1.0, 100.0, 1.0, "%.1f",
                            "Solids by mass in the fresh feed; 100 % is a dry feed."),
    "density_t_m3": Field("Ore density (t/m3)", 1.0, 20.0, 0.05, "%.2f", "Density of the ore particles."),
}
CYCLONE_FIELDS: dict[str, Field] = {
    "Dc": Field("Cyclone diameter Dc (m)", 0.01, 3.0, 0.01, "%.3f", "Inside diameter of the cylinder."),
    "Di": Field("Inlet diameter Di (m)", 0.005, 1.5, 0.005, "%.3f", "Diameter of the feed inlet."),
    "Do": Field("Vortex-finder diameter Do (m)", 0.005, 1.5, 0.005, "%.3f", "Diameter of the overflow pipe."),
    "Du": Field("Spigot diameter Du (m)", 0.005, 1.0, 0.005, "%.3f", "Diameter of the underflow outlet."),
    "h": Field("Height h (m)", 0.05, 10.0, 0.01, "%.3f",
               "Distance from the bottom of the vortex finder to the spigot."),
    "head_m": Field("Feed head H (m)", 0.5, 100.0, 0.1, "%.2f", "Feed head in m of slurry."),
    "n_cyclones": Field("Number of cyclones (-)", 1, 100, 1, "", "Cyclones in the battery; the feed divides equally."),
    "kS": Field("Calibration factor kS (-)", 0.01, 10.0, 0.01, "%.3f", "Multiplies the volume split S."),
    "kD": Field("Calibration factor kD (-)", 0.01, 10.0, 0.01, "%.3f", "Multiplies the cut size d50c."),
    "kL": Field("Calibration factor kL (-)", 0.01, 10.0, 0.01, "%.3f", "Multiplies the sharpness λ."),
}
MILL_FIELDS: dict[str, Field] = {
    "net_power_kw": Field("Net power P (kW)", 0.0, 50000.0, 10.0, "%.1f", "Net power drawn by the mill."),
    "S1E": Field("S1E (t/kWh)", 0.0, 10.0, 0.05, "%.3f", "Specific selection function at d1 = 1 mm."),
    "zeta1": Field("ζ1 (-)", -5.0, 5.0, 0.01, "%.3f", "First shape constant of the selection function."),
    "zeta2": Field("ζ2 (-)", -5.0, 5.0, 0.01, "%.3f", "Second shape constant of the selection function."),
    "K": Field("K (-)", 0.0, 1.0, 0.01, "%.3f", "Weight of the first term of the breakage function."),
    "n1": Field("n1 (-)", 0.05, 5.0, 0.01, "%.3f", "First exponent of the breakage function."),
    "n2": Field("n2 (-)", 0.1, 10.0, 0.1, "%.2f", "Second exponent of the breakage function."),
    "mixers": Field("Mixers in series (-)", 1, 10, 1, "", "Equal perfectly mixed mills in series."),
}
SCREEN_FIELDS: dict[str, Field] = {
    "aperture_mm": Field("Aperture h (mm)", 1.0, 250.0, 1.0, "%.2f", "Opening of the screen cloth."),
    "wire_mm": Field("Wire diameter (mm)", 0.1, 50.0, 0.5, "%.2f", "Diameter of the wire of the cloth."),
    "angle_deg": Field("Deck angle (deg)", 0.0, 45.0, 1.0, "%.1f", "Slope of the deck from the horizontal."),
    "length_m": Field("Screen length (m)", 0.5, 20.0, 0.1, "%.2f", "Length of the deck."),
    "width_m": Field("Screen width (m)", 0.3, 10.0, 0.1, "%.2f", "Width of the deck."),
    "bulk_density": Field("Bulk density (kg/m3)", 300.0, 4000.0, 50.0, "%.0f", "Bulk density of the feed."),
    "deck": Field("Deck (1 = top) (-)", 1, 10, 1, "", "Position of the deck from the top."),
    "wet": Field("Wet screening", 0, 1, 1, "toggle", "Wet screening with sprays (factor E)."),
}
CONE_FIELDS: dict[str, Field] = {
    "css_mm": Field("Closed-side setting CSS (mm)", 1.0, 500.0, 1.0, "%.1f",
                    "Narrowest gap between the mantle and the bowl liner."),
    "alpha1": Field("α1 (-)", 0.1, 1.5, 0.05, "%.2f", "d1 = α1 × CSS: smaller particles are not broken again."),
    "alpha2": Field("α2 (-)", 0.5, 6.0, 0.1, "%.2f", "d2 = α2 × CSS + d*: larger particles are always broken again."),
    "n": Field("Exponent n (-)", 0.5, 5.0, 0.1, "%.2f", "Shape of the classification function."),
    "d_star": Field("d* (mm)", 0.0, 100.0, 1.0, "%.1f", "Added to d2; typical 0 mm."),
    "K": Field("K (-)", 0.0, 1.0, 0.05, "%.2f", "Weight of the first term of the breakage function."),
    "n1": Field("n1 (-)", 0.05, 5.0, 0.05, "%.2f", "First exponent of the breakage function."),
    "n2": Field("n2 (-)", 0.1, 10.0, 0.1, "%.2f", "Second exponent of the breakage function."),
}
FIELDS: dict[str, dict[str, dict[str, Field]]] = {
    "grinding": {"feed": FEED_FIELDS,
                 "sump": {"target_percent_solids": Field(
                     "Target solids (% by mass)", 5.0, 95.0, 0.5, "%.1f",
                     "The sump adds water to reach this; none when the pulp is already wetter.")},
                 "cyclones": CYCLONE_FIELDS, "ball mill": MILL_FIELDS},
    "crushing": {"feed": FEED_FIELDS, "screen": SCREEN_FIELDS, "cone crusher": CONE_FIELDS},
}
SOLVER_FIELDS: dict[str, Field] = {
    "damping": Field("Damping (-)", 0.05, 1.0, 0.05, "%.2f",
                     "New guess = damping × calculated + (1 − damping) × old; 1 is plain direct substitution."),
    "max_passes": Field("Largest number of passes (-)", 10, 5000, 10, "", "The solver stops after this many passes."),
}
# Unit results shown in the table: (unit, result name, label, unit of the value).
UNIT_RESULTS: dict[str, list[tuple[str, str, str, str]]] = {
    "grinding": [("sump", "water_added_tph", "Water added at the sump", "t/h"),
                 ("cyclones", "d50c", "Cyclone cut size d50c", "um"),
                 ("cyclones", "lam", "Sharpness λ", ""),
                 ("cyclones", "Rf", "Water to the underflow Rf", ""),
                 ("ball mill", "specific_energy", "Mill specific energy", "kWh/t"),
                 ("ball mill", "F80", "Mill feed F80", "um"),
                 ("ball mill", "P80", "Mill product P80", "um")],
    "crushing": [("screen", "d50", "Screen cut size d50", "mm"),
                 ("screen", "efficiency", "Screen efficiency", ""),
                 ("screen", "AUF", "Screen loading AUF", ""),
                 ("cone crusher", "F80", "Crusher feed F80", "mm"),
                 ("cone crusher", "P80", "Crusher product P80", "mm"),
                 ("cone crusher", "reduction_ratio", "Crusher reduction ratio", "")],
}

TEX = {
    "mix": r"m_{ij}^{\,feed} = \sum_{k} m_{ij}^{(k)}, \qquad W^{feed} = \sum_k W^{(k)}",
    "ds": r"x^{(n+1)} = d\,F\!\left(x^{(n)}\right) + (1 - d)\,x^{(n)}",
    "change": r"\Delta^{(n)} = \max \frac{\left|F\!\left(x^{(n)}\right) - x^{(n)}\right|}"
              r"{\max\left(\left|F\!\left(x^{(n)}\right)\right|, \left|x^{(n)}\right|\right)} < \varepsilon",
    "cl": r"CL = \frac{\text{recycle solids}}{\text{fresh feed solids}} \times 100\ \%",
    "balance": r"\text{error} = \frac{\max\left|\text{feeds} + \text{water added} + \text{size change}"
               r" - \text{products}\right|}{\text{feeds} + \text{water added}}",
}
NOTES = """
- **Method (King Sec. 10.3, Eq. 10.1-10.20):** a plant is a set of units joined by streams.
  Every unit model has one feed and one to three products; where several streams enter a
  unit, the engine mixes them first.
- **Sequential modular method:** recycles are solved by tearing a few streams, guessing
  them, calculating the units in order and repeating until the guessed and calculated
  values agree, by direct substitution (Eq. 10.19). The tear streams are the smallest set
  of streams that cuts every loop; the calculation order is a topological sort once those
  streams are cut. The tears start empty.
- **Convergence:** after each pass the new guess is damping × calculated + (1 − damping) ×
  old; the change of a pass is the largest relative change of any size-class-and-type flow
  or water flow in any tear stream (flows below 10⁻¹² t/h are left out). The solver stops
  when it falls below 10⁻¹⁰. If it does not, lower the feed rate or set the damping to 0.5.
- **Plant balance:** feeds plus water added minus products, by size, particle type and
  water; mills and crushers move solids between size classes, and that size change is
  counted.
- **Grinding circuit (King Examples 10.2-10.4):** fresh feed and mill discharge go to a
  sump (water to 66.9 % solids), then to three Plitt cyclones (Example 10.2 values, ore
  3,500 kg/m³); the underflow goes to the ball mill (Fig. 10.12 values, 616 kW, one mixer)
  and back to the sump; the overflow is the product. The fresh feed (163.2 t/h at 80 %
  solids and its size distribution) is an assumption, not from the book.
- **Crushing circuit:** fresh feed and crusher product go to a Karra screen (woven wire,
  16 mm aperture, 4 mm wire, 15°, 2.4 m × 6.0 m, bulk density 1,600 kg/m³, top deck, dry);
  the oversize goes to the cone crusher (the cone settings of the Crushers page) and back to
  the screen; the undersize is the product. The fresh feed is 150 t/h dry with the cone
  crusher test feed.
- **Circulating load** = recycle solids (cyclone underflow, or screen oversize) over the
  fresh feed solids.
- **Diagram:** dashed arrows are the tear streams; amber arrows are the streams on a
  recycle loop.
"""


def widget_key(template_key: str, unit: str, param: str) -> str:
    """Widget key of one unit input, e.g. "flowsheet_grinding_ball_mill_mixers"."""
    return key(f"{template_key}_{unit.replace(' ', '_')}_{param}")


def widget_value(field: Field, value: Any) -> Any:
    """`value` as the type of its input: bool for a toggle, int for a whole number, else float."""
    return bool(value) if field.format == "toggle" else int(value) if not field.format else float(value)


def example_values(template_key: str) -> dict[str, Any]:
    """Widget values of the template's settings and the solver's defaults; the stored runs are
    cleared so that the example solves at once."""
    defaults = TEMPLATES[template_key].defaults
    values = {widget_key(template_key, unit, param): widget_value(f, defaults[unit][param])
              for unit, fields in FIELDS[template_key].items() for param, f in fields.items()}
    solver = {key(name): widget_value(SOLVER_FIELDS[name], value) for name, value in SOLVER.items()}
    return {**values, **solver, key("ran"): {}}


def unit_input(field: Field, widget: str) -> Any:
    """Draw one input; returns its value as float, int or bool."""
    label = unit_symbol(field.label)
    if field.format == "toggle":
        return bool(st.toggle(label, key=widget, help=field.help))
    if not field.format:
        return int(st.number_input(label, int(field.low), int(field.high), step=int(field.step), key=widget,
                                   help=field.help))
    return float(st.number_input(label, float(field.low), float(field.high), step=float(field.step),
                                 format=field.format, key=widget, help=field.help))


def unit_settings(template_key: str) -> dict[str, dict[str, Any]]:
    """The feed in the Feed section and each unit in its own expander; returns the settings."""
    settings: dict[str, dict[str, Any]] = {}
    for unit, fields in FIELDS[template_key].items():
        box = section("Feed", ":material/input:") if unit == "feed" else \
            st.expander(unit.capitalize(), icon=":material/precision_manufacturing:")
        with box:
            settings[unit] = {param: unit_input(f, widget_key(template_key, unit, param))
                              for param, f in fields.items()}
    return settings


def solver_settings() -> dict[str, Any]:
    """The Model section: damping and the largest number of passes."""
    with section("Model", ":material/tune:"):
        return {name: unit_input(f, key(name)) for name, f in SOLVER_FIELDS.items()}


class Inputs(NamedTuple):
    """The chosen template, its unit settings and the solver settings."""

    template: Template
    settings: dict[str, dict[str, Any]]
    solver: dict[str, Any]

    def params(self) -> dict[str, Any]:
        """Everything a run depends on, to compare runs."""
        return {"settings": self.settings, "solver": self.solver}


def settings() -> tuple[Inputs, bool]:
    """The settings panel; returns the inputs and whether Run was pressed."""
    for template_key in TEMPLATES:
        for name, value in example_values(template_key).items():
            st.session_state.setdefault(name, value)
    example_button(key("example"), example_values(st.session_state.get(key("template"), "grinding")))
    chosen = st.selectbox("Template", list(TEMPLATES), format_func=lambda k: TEMPLATES[k].title,
                          key=key("template"), help="A ready-made plant; edit each unit below.")
    for template_key in TEMPLATES:  # keep the inputs of the template that is not shown
        for name in example_values(template_key):
            st.session_state[name] = st.session_state[name]
    unit_values = unit_settings(chosen)
    solver = solver_settings()
    run = st.button("Run", key=key("run"), type="primary", icon=":material/play_arrow:", width="stretch",
                    help="Solve the circuit with these settings.")
    return Inputs(TEMPLATES[chosen], unit_values, solver), run


@st.cache_data(show_spinner=False, max_entries=32)
def solved(template_key: str, unit_values: dict, damping: float, max_passes: int) -> FlowsheetResult:
    """The solved template (cached)."""
    return solve_template(template_key, unit_values, tol=TOLERANCE, damping=damping, max_passes=max_passes)


@st.cache_data(show_spinner=False, max_entries=32)
def what_if(template_key: str, unit_values: dict, damping: float, max_passes: int) -> pd.DataFrame:
    """Circulating load and product P80 for 60 % to 125 % of the fresh feed rate (cached)."""
    return what_if_feed_rate(template_key, unit_values, tol=TOLERANCE, damping=damping, max_passes=max_passes)


def run_inputs(inp: Inputs, run: bool) -> tuple[dict[str, Any], bool]:
    """The settings of the last run of this template (a first visit runs at once), and
    whether the settings on the left differ from them."""
    ran = st.session_state.setdefault(key("ran"), {})
    if run or inp.template.key not in ran:
        ran[inp.template.key] = inp.params()
    return ran[inp.template.key], ran[inp.template.key] != inp.params()


def size_values(stream: Stream, size_unit: str) -> tuple[np.ndarray, np.ndarray]:
    """Mesh sizes in `size_unit` and % passing (NaN without solids)."""
    passing = stream.passing if stream.solids_tph > 0 else np.full(stream.grid.n, np.nan)
    return stream.grid.meshes / SIZE_UNITS[size_unit], passing


def diagram_chart(inp: Inputs, params: dict[str, Any], result: FlowsheetResult) -> dict:
    """Chart 1: the flowsheet with every stream labelled."""
    plant, positions = inp.template.build(params["settings"])
    fig, data = flowsheet_diagram(plant, result, positions, inp.template.size_unit,
                                  title=f"Flowsheet: {inp.template.title}")
    show_chart(fig, data, key=key("chart_diagram"))
    return data


def size_chart(t: Template, result: FlowsheetResult) -> dict:
    """Chart 2: size curves of the fresh feed, the recycle and the product."""
    curves = {}
    for name, role in ((t.fresh_feed, "feed"), (t.recycle, "recycle"), (t.product, "product1")):
        x, y = size_values(result.streams[name], t.size_unit)
        curves[name.capitalize()] = {"x": x, "y": y, "role": role}
    fig, data = size_curve_chart(curves, title="Size distributions of the fresh feed, recycle and product",
                                 x_title=f"Particle size ({t.size_unit})")
    show_chart(fig, data, key=key("chart_sizes"))
    return data


def history_chart(result: FlowsheetResult) -> dict:
    """Chart 3: the change of each pass, log axis, with the tolerance."""
    passes = np.arange(1, result.passes + 1)
    series = {"Largest relative change": {"y": result.changes, "role": "product1"},
              "Tolerance": {"y": np.full(result.passes, TOLERANCE), "role": "extra", "dash": True}}
    fig, data = line_chart(passes, series, "Pass (-)", "Largest relative change (-)", log_y=True,
                           title="Convergence: change of the tear streams at each pass")
    show_chart(fig, data, key=key("chart_history"))
    return data


def what_if_charts(t: Template, values: dict[str, float], table: pd.DataFrame) -> list[dict]:
    """Charts 4 and 5: circulating load and product P80 against the fresh feed rate."""
    rate = table["Fresh feed (t/h)"]
    p80 = table["Product P80 (um)"] / SIZE_UNITS[t.size_unit]
    charts = []
    for name, what, y, here, unit in (
            ("Circulating load", "circulating load", table["Circulating load (%)"],
             values["circulating_load_pct"], "%"),
            ("Product P80", "product P80", p80, values["product_p80_um"] / SIZE_UNITS[t.size_unit], t.size_unit)):
        series = {name: {"y": y, "role": "product1"},
                  "This circuit": {"x": [values["fresh_tph"]], "y": [here], "role": "extra", "markers": True}}
        fig, data = line_chart(rate, series, "Fresh feed rate (t/h)", f"{name} ({unit})",
                               title=f"What if: {what} against the fresh feed rate")
        show_chart(fig, data, key=key(f"chart_what_if_{len(charts)}"))
        charts.append(data)
    return charts


def unit_table(t: Template, result: FlowsheetResult) -> pd.DataFrame:
    """The main results of each unit."""
    return pd.DataFrame([{"Unit": unit, "Quantity": label, "Value": float(result.unit_results[unit][name]),
                          "Unit of value": u} for unit, name, label, u in UNIT_RESULTS[t.key]])


def headline(t: Template, result: FlowsheetResult) -> dict[str, float]:
    """The summary values with the fresh feed rate."""
    return {**summary(t.key, result), "fresh_tph": result.streams[t.fresh_feed].solids_tph}


def result_rows(t: Template, result: FlowsheetResult, values: dict[str, float]) -> list[tuple]:
    """The circuit's results, for the report and Excel."""
    rows = [("Product", values["product_tph"], "t/h"),
            ("Circulating load", values["circulating_load_pct"], "%"),
            ("Product P80", values["product_p80_um"] / SIZE_UNITS[t.size_unit], t.size_unit),
            ("Passes", values["passes"], ""), ("Balance error", values["balance_error"], ""),
            ("Tear streams", ", ".join(result.tears), ""), ("Calculation order", ", ".join(result.order), "")]
    return rows + [(label, float(result.unit_results[unit][name]), u)
                   for unit, name, label, u in UNIT_RESULTS[t.key]]


def input_rows(inp: Inputs, params: dict[str, Any]) -> list[tuple]:
    """The settings of the run, for the report and Excel."""
    rows = [("Template", inp.template.title, "")]
    for unit, fields in FIELDS[inp.template.key].items():
        for param, f in fields.items():
            name, _, unit_text = f.label.rpartition(" (")
            rows.append((f"{unit.capitalize()}: {name or f.label}", params["settings"][unit][param],
                         unit_text.rstrip(")") if name and unit_text != "-)" else ""))
    return rows + [("Damping", params["solver"]["damping"], ""),
                   ("Largest number of passes", params["solver"]["max_passes"], "")]


def equations(t: Template, result: FlowsheetResult, values: dict[str, float],
              solver: dict[str, Any]) -> list[dict]:
    """The engine's steps with their numbers."""
    return [
        {"label": "Mixing where several streams enter a unit (King Sec. 10.3)", "latex": TEX["mix"],
         "values": {"Tear streams": ", ".join(result.tears), "Calculation order": " → ".join(result.order)}},
        {"label": "Direct substitution on the tear streams (King Eq. 10.19), with damping d",
         "latex": TEX["ds"], "values": {"Damping d": solver["damping"], "Passes": result.passes}},
        {"label": "Change of a pass and the stopping rule", "latex": TEX["change"],
         "values": {"Last change": result.changes[-1], "Tolerance ε": TOLERANCE}},
        {"label": "Circulating load", "latex": TEX["cl"],
         "values": {"Recycle": (result.streams[t.recycle].solids_tph, "t/h"),
                    "Fresh feed": (values["fresh_tph"], "t/h"),
                    "Circulating load": (values["circulating_load_pct"], "%")}},
        {"label": "Plant balance", "latex": TEX["balance"],
         "values": {"Water added": (result.water_added_tph, "t/h"), "Balance error": values["balance_error"]}},
    ]


def cards(t: Template, values: dict[str, float]) -> None:
    """The five result cards."""
    kpi_row([
        Kpi("Product", values["product_tph"], "t/h", f"Solids in the {t.product}."),
        Kpi("Circulating load", fmt_pct(values["circulating_load_pct"] / 100.0),
            help=f"{t.recycle.capitalize()} solids over the fresh feed solids."),
        Kpi("Product P80", values["product_p80_um"] / SIZE_UNITS[t.size_unit], t.size_unit,
            "Size that 80 % of the product passes."),
        Kpi("Passes", values["passes"], help="Passes of direct substitution until the tear streams settled."),
        Kpi("Balance error", fmt(values["balance_error"]),
            help="Largest imbalance of feeds, water added, size change and products, over the flow in."),
    ])


def messages(t: Template, result: FlowsheetResult) -> None:
    """The template's assumption, and the units' warnings and notes."""
    if t.assumption:
        st.info(t.assumption, icon=":material/info:")
    for unit, details in result.unit_results.items():
        for warning in details.get("warnings", []):
            st.warning(f"{unit.capitalize()}: {unit_symbol(warning)}", icon=":material/warning:")
        for note in details.get("notes", []):
            st.info(f"{unit.capitalize()}: {note}", icon=":material/info:")


def solve(inp: Inputs, params: dict[str, Any]) -> tuple[FlowsheetResult, pd.DataFrame]:
    """Solve the circuit and its what-if inside st.status."""
    args = (inp.template.key, params["settings"], params["solver"]["damping"], params["solver"]["max_passes"])
    with st.status("Solving the circuit", expanded=False) as status:
        result = solved(*args)
        status.update(label="Solving the what-if feed rates")
        table = what_if(*args)
        status.update(label=f"Solved in {result.passes} passes", state="complete")
    return result, table


def show_tables(t: Template, result: FlowsheetResult, values: dict[str, float],
                tables: dict[str, pd.DataFrame]) -> None:
    """Table tab: the results, then each table."""
    st.markdown("**Results**")
    st.dataframe(values_table({n: (v, u) for n, v, u in result_rows(t, result, values)}), hide_index=True,
                 width="content")
    for name, table in tables.items():
        shown = table.rename(columns=unit_symbol)
        st.markdown(f"**{name}**")
        st.dataframe(fmt_table(shown, {c: "percent" for c in shown.columns if c.endswith("(%)")}),
                     hide_index=True, width="stretch")


def show_results(inp: Inputs, run: bool) -> None:
    """Solve (on Run or on a first visit), then the cards, tabs, actions and footer."""
    params, changed = run_inputs(inp, run)
    start = time.perf_counter()
    try:
        result, what_if_table = solve(inp, params)
    except ValueError as exc:
        show_error(exc)
        return
    if changed:
        st.info("The settings have changed: press Run to solve the circuit with them. The results "
                "below are for the last run.", icon=":material/info:")
    t = inp.template
    values = headline(t, result)
    messages(t, result)
    cards(t, values)
    tabs = result_tabs()
    with tabs.charts:
        charts = [diagram_chart(inp, params, result), size_chart(t, result), history_chart(result),
                  *what_if_charts(t, values, what_if_table)]
    streams = stream_table(result)
    streams["P80 (um)"] = streams["P80 (um)"] / SIZE_UNITS[t.size_unit]
    streams = streams.rename(columns={"P80 (um)": f"P80 ({t.size_unit})"})
    what_if_table = what_if_table.assign(**{"Product P80 (um)": what_if_table["Product P80 (um)"]
                                            / SIZE_UNITS[t.size_unit]}).rename(
        columns={"Product P80 (um)": f"Product P80 ({t.size_unit})"})
    tables = {"Streams": streams, "Units": unit_table(t, result), "What if feed rate": what_if_table,
              "Passes": pd.DataFrame({"Pass": np.arange(1, result.passes + 1), "Change": result.changes})}
    equation_items = equations(t, result, values, params["solver"])
    with tabs.table:
        show_tables(t, result, values, tables)
    with tabs.equations:
        show_equations(equation_items)
    with tabs.notes:
        st.markdown(NOTES)
    with tabs.check:
        check_panel(CHECK_IDS)
    seconds = time.perf_counter() - start
    page_actions(PAGE, TITLE, t.king_ref, input_rows(inp, params), result_rows(t, result, values),
                 tables=tables, charts=charts, check_ids=CHECK_IDS, equations=equation_items, sheets=tables,
                 purpose=PURPOSE)
    status_footer("Sequential modular, direct substitution", t.king_ref, seconds,
                  f"tear streams: {', '.join(result.tears)}")


page_header(TITLE, PURPOSE, KING_REF, "Plant", ":material/account_tree:")
(templates_tab,) = st.tabs([":material/view_module: Templates"])
with templates_tab:
    settings_box, results_column = settings_panel()
    with settings_box:
        inputs, run_pressed = settings()
    with results_column:
        show_results(inputs, run_pressed)
