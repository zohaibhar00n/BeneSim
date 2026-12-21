"""Flowsheet studio: whole circuits with recycle streams, solved by the sequential modular
method, King (2012) Sec. 10.3. The Templates tab solves ready-made plants; the Builder tab
(ui/flowsheet_builder.py) lets the user draw a plant from the unit library."""

import time
from typing import Any, NamedTuple

import numpy as np
import pandas as pd
import streamlit as st

from models.builder import layout
from models.flowsheet import FlowsheetResult
from models.stream import Stream
from models.templates import HEAD_MODES, TEMPLATES, Template, solve_template, summary, what_if_feed_rate
from models.unit_library import unit_type
from models.validity import Limits, check_plant
from ui.calibration import factor_choice
from ui.charts import line_chart, show_chart, size_curve_chart
from ui.circuit import (TEX, TOLERANCE, Field, balance_equation, engine_equations, param_field, passes_table,
                        solver_settings, solver_values, streams_table, unit_input, widget_value)
from ui.diagrams import SIZE_UNITS
from ui.flowsheet_builder import show_builder
from ui.format import fmt_table, unit_symbol
from ui.layout import (example_badge, example_button, page_actions, page_header, section, settings_panel, show_error,
                       status_footer)
from ui.plant_results import PlantView, show_plant_results
from ui.state import page_key
from ui.validity import limits_settings, report_lines

PAGE = "flowsheet"
TITLE = "Flowsheet studio"
PURPOSE = "Solve whole circuits with recycle streams"
KING_REF = "King Sec. 10.3"
CHECK_IDS = ["FIG-10.1", "RG-7.1", "RG-7.2", "RG-7.3"]
TEMPLATE_CHECKS = {"grinding": ["RG-7.1"], "crushing": ["RG-7.2"], "fig_10_1": ["FIG-10.1"],
                   "flotation_circuit": ["RG-7.3"]}  # the check of each template's example
CALIBRATED_UNIT = ("grinding", "cyclones")  # the unit that can use the factors calibrated from a survey
HEAD_UNIT = ("grinding", "cyclones")  # the unit with the feed head switch (fixed or from the flow)
HEAD_LABELS = {"fixed": "Fixed (King)", "flow": "From flow (Plitt 1976)"}
HIDDEN_BY_HEAD = {"fixed": "kP", "flow": "head_m"}  # the input each head mode does not use
KP_FIELD = Field("Pressure calibration factor kP (-)", 0.01, 10.0, 0.01, "%.3f",
                 "Multiplies Plitt's (1976) pressure drop; used when the feed head comes from the flow.")


def key(name: str) -> str:
    """Widget key on this page."""
    return page_key(PAGE, name)


FEED_FIELDS: dict[str, Field] = {
    "solids_tph": Field("Fresh feed rate (t/h)", 1.0, 5000.0, 10.0, "%.1f", "Solids in the fresh feed."),
    "percent_solids": Field("Fresh feed solids (% by mass)", 1.0, 100.0, 1.0, "%.1f",
                            "Solids by mass in the fresh feed; 100 % is a dry feed."),
    "density_t_m3": Field("Ore density (t/m3)", 1.0, 20.0, 0.05, "%.2f", "Density of the ore particles."),
}


def library_fields(type_key: str, names: tuple[str, ...] | None = None) -> dict[str, Field]:
    """The inputs of unit type `type_key` (all its number and toggle parameters, or `names`)."""
    params = unit_type(type_key).params
    return {p.name: param_field(p) for p in params
            if (names is None and p.kind in ("float", "int", "bool")) or (names and p.name in names)}


BANK_FIELDS = library_fields("flotation_bank", ("n_cells", "v_cell_m3", "gamma", "conc_solids_pct"))
SUMP_FIELDS = {"target_percent_solids": Field("Target solids (% by mass)", 5.0, 95.0, 0.5, "%.1f",
                                              "The sump adds water to reach this; none when the pulp is already wetter.")}
GRAVITY_FIELDS = ("rho50", "form", "Ic", "conc_solids_pct")
FIELDS: dict[str, dict[str, dict[str, Field]]] = {
    "grinding": {"feed": FEED_FIELDS,
                 "sump": SUMP_FIELDS,
                 "cyclones": {**library_fields("cyclone_plitt"), "kP": KP_FIELD},
                 "ball mill": library_fields("ball_mill")},
    "crushing": {"feed": FEED_FIELDS, "screen": library_fields("screen"),
                 "cone crusher": library_fields("cone_crusher")},
    "fig_10_1": {"feed": FEED_FIELDS, **{unit: library_fields("splitter")
                                        for unit in ("classifier", "rougher", "scavenger", "cleaner")}},
    "flotation_circuit": {"feed": {name: FEED_FIELDS[name] for name in ("solids_tph", "percent_solids")},
                          "rougher": BANK_FIELDS, "cleaner": BANK_FIELDS, "scavenger": BANK_FIELDS},
    "attock_placer": {"feed": {name: FEED_FIELDS[name] for name in ("solids_tph", "percent_solids")},
                      "scalping screen": library_fields("screen"),
                      "desliming cyclone": library_fields("cyclone_simple"), "spiral sump": SUMP_FIELDS,
                      "rougher spiral": library_fields("spiral", GRAVITY_FIELDS),
                      "cleaner spiral": library_fields("spiral", GRAVITY_FIELDS),
                      "LIMS": library_fields("magnetic_drum"),
                      "shaking table": library_fields("shaking_table", GRAVITY_FIELDS)},
}
# Unit results shown in the table: (unit, result name, label, unit of the value).
HEAD_RESULTS = [("cyclones", "head_m", "Cyclone feed head H (Plitt 1976)", "m"),
                ("cyclones", "pressure_kpa", "Cyclone feed pressure (Plitt 1976)", "kPa")]  # head from the flow only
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
    "fig_10_1": [],
    "flotation_circuit": [(unit, "mass_pull_pct", f"{unit.capitalize()} mass pull", "%")
                          for unit in ("rougher", "cleaner", "scavenger")],
    "attock_placer": [("scalping screen", "d50", "Screen cut size d50", "mm"),
                      ("scalping screen", "efficiency", "Screen efficiency", ""),
                      ("desliming cyclone", "d50c", "Cyclone cut size d50c", "um"),
                      ("spiral sump", "water_added_tph", "Water added at the sump", "t/h"),
                      *[(unit, "mass_pull_pct", f"{unit.capitalize()} mass pull", "%")
                        for unit in ("rougher spiral", "cleaner spiral", "shaking table")]],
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
- **King Fig. 10.1 (splitters):** the structure of King Fig. 10.1 with pass-through mills and
  splitters for the classifier (60 % to coarse), rougher (30 % to concentrate), scavenger
  (20 %) and cleaner (70 %); 100 t/h at 60 % solids. It has two tear streams.
- **Rougher-scavenger-cleaner flotation:** fresh feed, cleaner tailing and scavenger
  concentrate go to the rougher bank (4 cells); the rougher concentrate goes to the cleaner
  bank (3 cells) and the rougher tailing to the scavenger bank (4 cells); the products are the
  cleaner concentrate and the scavenger tailing. Feed, minerals and rate classes of the Prompt 10
  reference case (rate constants illustrative), cells of 20 m³, concentrates at 35 % solids and
  the residence time from the tailing flow (King Sec. 9.8). Each rate class is its own particle
  type, so the streams carry the rate classes round the recycles. Without entrainment in the
  model, cleaning cannot reject non-floating gangue, so the cleaner raises recovery but not grade.
- **Attock placer sand (wet gravity plant, the CEP):** fresh feed (1000 t/d of solids with 80 % water, the
  instructor's sieve analysis and XRF, minerals of data/attock) goes to a wet scalping screen (1 mm); the undersize
  goes to a desliming cyclone (d50c 75 µm, overflow = slimes) and a sump (water to 30 % solids), then to the rougher
  spiral (tailing out) and the cleaner spiral, whose tailing returns to the sump. The cleaner concentrate goes to a
  LIMS drum (magnetics = magnetite concentrate, middlings kept apart); its tailing goes to a shaking table (concentrate = gold
  concentrate, tailing = non-magnetic heavy minerals with the monazite, ilmenite and zircon). Spirals and table use
  King's partition method (Sec. 7.2), the drum Sec. 8.3. Gold 0.5 g/t, monazite, garnet and other heavies are
  placeholders, and every mineral has the same share in each size class until the Task 6 sink-float gives them by
  size. All unit settings are design choices or placeholders, to be set from the lab tests or the MODSIM run.
  Gold recovery and grade on the cards use Au (the gold particles taken as pure gold).
- **Feed head of the cyclones (grinding circuit):** "Fixed (King)" uses the head H of King Example 10.2
  (3.81 m) whatever the flow. "From flow (Plitt 1976)" takes the head from the cyclones' own feed with Plitt's
  pressure equation (L.R. Plitt, CIM Bulletin 69(776), 1976, as given on the SysCAD help page "Cyclone"):
  ΔP = kP·1.88·Q^1.78·exp(0.0055·Cv)/(Dc^0.37·Di^0.94·h^0.28·(Du² + Do²)^0.87), ΔP in kPa, Q in L/min per
  cyclone, sizes in cm, Cv the feed solids in % by volume, free discharge of both products; H = ΔP/(ρpulp·g).
  kP is a calibration factor (default 1.0).
- **Validity messages:** a cyclone underflow above 64 % solids by volume (physics: random close packing of equal
  spheres) is shown in red, above 55 % as a warning (engineering judgement - adjustable), a circulating load above
  400 % as a warning (engineering judgement - adjustable), and a fixed head that differs by more than 25 % from the
  head Plitt's pressure equation needs as a note (published equation, Plitt 1976). Change them under **Validity
  limits**.
- **Calibrated cyclones:** after **Use calibrated cyclone** on the Mass balance page, the Cyclones of
  the grinding circuit offer **Calibrated from survey**: kS, kD and kL found from a cyclone survey.
- **Circulating load** = recycle solids (cyclone underflow, screen oversize, classifier coarse, or
  cleaner tailing plus scavenger concentrate) over the fresh feed solids.
- **Plant dashboard:** specific energy = net power of the mills / fresh feed solids; recovery =
  product solids × product assay / (feed solids × feed assay) × 100; the circulating load of each
  tear stream (Plant KPIs table) = its solids / fresh feed solids × 100. The Sankey diagram draws every
  stream as a link in t/h of solids, water or a component (solids × assay / 100); the water balance
  lists the water in (feeds, water added at the sumps) and out (products).
- **Diagram:** dashed arrows are the tear streams; amber arrows are the streams on a
  recycle loop. Click a stream or a unit to open it in the stream inspector. Templates without fixed positions are laid out left to right in calculation
  order, with the recycles routed underneath.
"""


def widget_key(template_key: str, unit: str, param: str) -> str:
    """Widget key of one unit input, e.g. "flowsheet_grinding_ball_mill_mixers"."""
    return key(f"{template_key}_{unit.replace(' ', '_')}_{param}")


def example_values(template_key: str) -> dict[str, Any]:
    """Widget values of the template's settings and the solver's defaults; the stored runs are
    cleared so that the example solves at once."""
    defaults = TEMPLATES[template_key].defaults
    values = {widget_key(template_key, unit, param): widget_value(f, defaults[unit][param])
              for unit, fields in FIELDS[template_key].items() for param, f in fields.items()}
    if template_key == HEAD_UNIT[0]:
        values[widget_key(*HEAD_UNIT, "head_mode")] = defaults[HEAD_UNIT[1]]["head_mode"]
    return {**values, **solver_values(key), key("ran"): {}}


def head_choice(template_key: str, unit: str) -> str | None:
    """The feed head switch of the grinding cyclones ("fixed" or "flow"); None for other units."""
    if (template_key, unit) != HEAD_UNIT:
        return None
    return st.segmented_control("Feed head", list(HEAD_MODES), format_func=HEAD_LABELS.get, required=True,
                                key=widget_key(template_key, unit, "head_mode"),
                                help="Fixed: King's head H whatever the flow. From flow: the head Plitt's (1976) "
                                     "pressure equation needs for the cyclones' own feed.")


def unit_settings(template_key: str) -> dict[str, dict[str, Any]]:
    """The feed in the Feed section and each unit in its own expander; returns the settings. The
    cyclones of the grinding circuit offer the factors calibrated from a survey, when stored."""
    settings: dict[str, dict[str, Any]] = {}
    for unit, fields in FIELDS[template_key].items():
        box = section("Feed", ":material/input:") if unit == "feed" else \
            st.expander(unit[:1].upper() + unit[1:], icon=":material/precision_manufacturing:")
        with box:
            calibrated = (factor_choice(widget_key(template_key, unit, "factor_source"))
                          if (template_key, unit) == CALIBRATED_UNIT else None) or {}
            mode = head_choice(template_key, unit)
            values = {}
            for param, f in fields.items():
                widget = widget_key(template_key, unit, param)
                if param in calibrated:
                    values[param] = calibrated[param]
                elif mode is not None and param == HIDDEN_BY_HEAD[mode]:  # kept, but not used in this mode
                    values[param] = widget_value(f, st.session_state[widget])
                else:
                    values[param] = unit_input(f, widget)
            settings[unit] = values if mode is None else {**values, "head_mode": mode}
    return settings


class Inputs(NamedTuple):
    """The chosen template, its unit settings, the solver settings and the validity limits (these
    only judge the results, so a change needs no new run)."""

    template: Template
    settings: dict[str, dict[str, Any]]
    solver: dict[str, Any]
    limits: Limits = Limits()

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
    limits = limits_settings(PAGE)
    solver = solver_settings(key)
    run = st.button("Run", key=key("run"), type="primary", icon=":material/play_arrow:", width="stretch",
                    help="Solve the circuit with these settings.")
    return Inputs(TEMPLATES[chosen], unit_values, solver, limits), run


@st.cache_data(show_spinner=False, max_entries=32)
def solved(template_key: str, unit_values: dict, damping: float, max_passes: int) -> FlowsheetResult:
    """The solved template (cached)."""
    return solve_template(template_key, unit_values, tol=TOLERANCE, damping=damping, max_passes=max_passes)


@st.cache_data(show_spinner=False, max_entries=32)
def what_if(template_key: str, unit_values: dict, damping: float, max_passes: int) -> pd.DataFrame:
    """Circulating load and product P80 for 60 % to 125 % of the fresh feed rate (cached)."""
    return what_if_feed_rate(template_key, unit_values, tol=TOLERANCE, damping=damping, max_passes=max_passes)


def request_what_if(template_key: str, params: dict[str, Any]) -> None:
    """Button callback: solve the what-if feed rates of this template for the settings `params`."""
    st.session_state.setdefault(key("what_if_for"), {})[template_key] = params


def what_if_wanted(template_key: str, params: dict[str, Any]) -> bool:
    """True when Run what-if was pressed for these settings of the template."""
    return st.session_state.get(key("what_if_for"), {}).get(template_key) == params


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


def plant_view(inp: Inputs, params: dict[str, Any], result: FlowsheetResult) -> PlantView:
    """The solved template as the plant dashboard shows it."""
    t = inp.template
    plant, positions = t.build(params["settings"])
    routes = layout(plant).routes if t.auto_layout else None
    return PlantView(PAGE, TITLE, t.king_ref, plant, result, positions, routes, t.size_unit, f"Flowsheet: {t.title}",
                     t.product, (t.recycle, *t.more_recycles), t.assay, t.assay_label, t.minerals, t.minerals_gpt)


def size_chart(t: Template, result: FlowsheetResult) -> dict | None:
    """Chart 2: size curves of the fresh feed, the recycle and the product (none for a feed
    with a single size class)."""
    if result.streams[t.fresh_feed].grid.n < 2:
        return None
    curves = {}
    for name, role in ((t.fresh_feed, "feed"), (t.recycle, "recycle"), (t.product, "product1")):
        x, y = size_values(result.streams[name], t.size_unit)
        curves[name.capitalize()] = {"x": x, "y": y, "role": role}
    fig, data = size_curve_chart(curves, title="Size distributions of the fresh feed, recycle and product",
                                 x_title=f"Particle size ({t.size_unit})")
    show_chart(fig, data, key=key("chart_sizes"))
    return data


def what_if_series(t: Template, values: dict[str, float], table: pd.DataFrame) -> list[tuple]:
    """(name, what, y values, this circuit's value, unit) of the two what-if charts."""
    if t.assay:
        return [(f"{t.assay_label} recovery", "recovery", table["Recovery (%)"], values["recovery_pct"], "%"),
                (f"Concentrate {t.assay_label} grade", "concentrate grade", table["Product grade (%)"],
                 values["grade_pct"], "%")]
    p80 = table["Product P80 (um)"] / SIZE_UNITS[t.size_unit]
    return [("Circulating load", "circulating load", table["Circulating load (%)"],
             values["circulating_load_pct"], "%"),
            ("Product P80", "product P80", p80, values["product_p80_um"] / SIZE_UNITS[t.size_unit], t.size_unit)]


def what_if_charts(t: Template, values: dict[str, float], table: pd.DataFrame) -> list[dict]:
    """Charts 4 and 5: circulating load and product P80 (or recovery and grade) against the
    fresh feed rate."""
    charts = []
    for name, what, y, here, unit in what_if_series(t, values, table):
        series = {name: {"y": y, "role": "product1"},
                  "This circuit": {"x": [values["fresh_tph"]], "y": [here], "role": "extra", "markers": True}}
        fig, data = line_chart(table["Fresh feed (t/h)"], series, "Fresh feed rate (t/h)", f"{name} ({unit})",
                               title=f"What if: {what} against the fresh feed rate")
        show_chart(fig, data, key=key(f"chart_what_if_{len(charts)}"))
        charts.append(data)
    return charts


def unit_rows(t: Template, result: FlowsheetResult) -> list[tuple[str, str, str, str]]:
    """The unit results of the template, with the cyclones' head and pressure when they come from the flow."""
    extra = [row for row in HEAD_RESULTS if t.key == HEAD_UNIT[0] and row[1] in result.unit_results.get(row[0], {})]
    return UNIT_RESULTS[t.key] + extra


def unit_table(t: Template, result: FlowsheetResult) -> pd.DataFrame:
    """The main results of each unit."""
    return pd.DataFrame([{"Unit": unit, "Quantity": label, "Value": float(result.unit_results[unit][name]),
                          "Unit of value": u} for unit, name, label, u in unit_rows(t, result)],
                        columns=["Unit", "Quantity", "Value", "Unit of value"])


def headline(t: Template, result: FlowsheetResult) -> dict[str, float]:
    """The summary values with the fresh feed rate."""
    return {**summary(t.key, result), "fresh_tph": result.streams[t.fresh_feed].solids_tph}


def result_rows(t: Template, result: FlowsheetResult, values: dict[str, float]) -> list[tuple]:
    """The circuit's results, for the report and Excel."""
    rows = [("Product", values["product_tph"], "t/h"), ("Recycle", values["recycle_tph"], "t/h"),
            ("Circulating load", values["circulating_load_pct"], "%")]
    if t.assay:
        rows += [(f"Product {t.assay_label} grade", values["grade_pct"], "%"),
                 (f"{t.assay_label} recovery", values["recovery_pct"], "%"),
                 (f"Tailing {t.assay_label} grade", values["tailing_grade_pct"], "%")]
    rows += [("Product P80", values["product_p80_um"] / SIZE_UNITS[t.size_unit], t.size_unit),
             ("Passes", values["passes"], ""), ("Balance error", values["balance_error"], ""),
             ("Tear streams", ", ".join(result.tears), ""), ("Calculation order", ", ".join(result.order), "")]
    return rows + [(label, float(result.unit_results[unit][name]), u)
                   for unit, name, label, u in unit_rows(t, result)]


def input_rows(inp: Inputs, params: dict[str, Any]) -> list[tuple]:
    """The settings of the run, for the report and Excel."""
    rows = [("Template", inp.template.title, "")]
    if inp.template.key == HEAD_UNIT[0]:
        rows.append(("Cyclones: Feed head", HEAD_LABELS[params["settings"][HEAD_UNIT[1]]["head_mode"]], ""))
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
    load = {"label": "Circulating load", "latex": TEX["cl"],
            "values": {"Recycle": (values["recycle_tph"], "t/h"), "Fresh feed": (values["fresh_tph"], "t/h"),
                       "Circulating load": (values["circulating_load_pct"], "%")}}
    return [*engine_equations(result, solver["damping"]), load, balance_equation(result)]


def overview_extra(t: Template, result: FlowsheetResult, values: dict[str, float],
                   what_if_table: pd.DataFrame | None, params: dict[str, Any]) -> list[dict | None]:
    """The Overview's own charts: size curves, then the what-if charts and their table, or the
    Run what-if button (the what-if solves the circuit five times, which takes a few seconds)."""
    charts = [size_chart(t, result)]
    if what_if_table is None:
        st.button("Run what-if", key=key("what_if"), icon=":material/play_arrow:", on_click=request_what_if,
                  args=(t.key, params), help="Solve the circuit at 60 % to 125 % of the fresh feed rate and "
                                             "chart the results (a few seconds).")
        return charts
    charts += what_if_charts(t, values, what_if_table)
    with st.expander("What-if table", icon=":material/table:"):
        shown = what_if_table.rename(columns=unit_symbol)
        st.dataframe(fmt_table(shown, {c: "percent" for c in shown.columns if c.endswith("(%)")}), hide_index=True,
                     width="stretch")
    return charts


def messages(t: Template, result: FlowsheetResult) -> None:
    """The template's assumption, and the units' warnings and notes."""
    if t.assumption:
        st.info(t.assumption, icon=":material/info:")
    for unit, details in result.unit_results.items():
        for warning in details.get("warnings", []):
            st.warning(f"{unit.capitalize()}: {unit_symbol(warning)}", icon=":material/warning:")
        for note in details.get("notes", []):
            st.info(f"{unit.capitalize()}: {note}", icon=":material/info:")


def solve(inp: Inputs, params: dict[str, Any]) -> tuple[FlowsheetResult, pd.DataFrame | None]:
    """Solve the circuit inside st.status, and its what-if when Run what-if was pressed."""
    args = (inp.template.key, params["settings"], params["solver"]["damping"], params["solver"]["max_passes"])
    with st.status("Solving the circuit", expanded=False) as status:
        result = solved(*args)
        table = None
        if what_if_wanted(inp.template.key, params):
            status.update(label="Solving the what-if feed rates")
            table = what_if(*args)
        status.update(label=f"Solved in {result.passes} passes", state="complete")
    return result, table


def result_tables(t: Template, result: FlowsheetResult,
                  what_if_table: pd.DataFrame | None) -> dict[str, pd.DataFrame]:
    """The tables of the Table tab, the report and Excel (the what-if only when it was run)."""
    tables = {"Streams": streams_table(result, t.size_unit), "Units": unit_table(t, result)}
    if what_if_table is None:
        return {**tables, "Passes": passes_table(result)}
    shown = what_if_table.assign(**{"Product P80 (um)": what_if_table["Product P80 (um)"]
                                    / SIZE_UNITS[t.size_unit]}).rename(
        columns={"Product P80 (um)": f"Product P80 ({t.size_unit})"})
    return {**tables, "What if feed rate": shown, "Passes": passes_table(result)}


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
    example_badge(key("example"), TEMPLATE_CHECKS.get(t.key, []), ignore=[key("ran")])
    values = headline(t, result)
    messages(t, result)
    equation_items = equations(t, result, values, params["solver"])
    view = plant_view(inp, params, result)
    findings = check_plant(view.plant, result, inp.limits)
    shown = show_plant_results(view, unit_table(t, result),
                               lambda: overview_extra(t, result, values, what_if_table, params), equation_items, NOTES,
                               CHECK_IDS, findings)
    sizes, *what_ifs = shown["extra"]
    charts = [c for c in (shown["diagram"], sizes, shown["history"], *what_ifs) if c is not None]
    tables = result_tables(t, result, what_if_table)
    seconds = time.perf_counter() - start
    page_actions(PAGE, TITLE, t.king_ref, input_rows(inp, params), result_rows(t, result, values),
                 tables=tables, charts=charts, check_ids=CHECK_IDS, equations=equation_items, sheets=tables,
                 purpose=PURPOSE, validity=report_lines(findings, inp.limits))
    status_footer("Sequential modular, direct substitution", t.king_ref, seconds,
                  f"{result.passes} passes - tear streams: {', '.join(result.tears)}")


page_header(TITLE, PURPOSE, KING_REF, "Plant", ":material/account_tree:")
templates_tab, builder_tab = st.tabs([":material/view_module: Templates", ":material/construction: Builder"])
with templates_tab:
    settings_box, results_column = settings_panel()
    with settings_box:
        inputs, run_pressed = settings()
    with results_column:
        show_results(inputs, run_pressed)
with builder_tab:
    show_builder(CHECK_IDS, NOTES)
