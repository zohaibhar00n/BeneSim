"""Mass balance: reconcile plant survey data so that mass is conserved, and calibrate the
hydrocyclone model on a survey (King (2012) Sec. 10.2; the standard least-squares methods of
mineral processing, for example Wills and Finch 2016, Ch. 3)."""

import time
from typing import Any, NamedTuple

import numpy as np
import pandas as pd
import streamlit as st

from models.builder import build, from_json, layout, problems, solve_spec, to_json
from models.calibrate import (EXAMPLE_10_2_DIMENSIONS, SURVEY_DEMO_CONDITIONS, SURVEY_STREAMS, Calibration,
                              calibrate_plitt, cumulative_passing, parse_survey_text, read_survey,
                              rosin_rammler_partition, survey_from_table)
from models.cyclone import efficiency_rr
from models.flowsheet import Flowsheet, FlowsheetResult
from models.massbal import (FlowReconciliation, NodeBalance, TwoProduct, incidence_from_flowsheet, node_balance,
                            reconcile_flows, solids_flows, two_product)
from models.templates import TEMPLATES, solve_template, template
from ui.calibration import factors_text, store_calibration
from ui.charts import bar_chart, partition_chart, show_chart, size_curve_chart
from ui.circuit import TOLERANCE
from ui.diagrams import flowsheet_diagram
from ui.equations import show_equations, values_table
from ui.format import fmt, fmt_pct, fmt_table, unit_symbol
from ui.layout import (Kpi, ResultTabs, check_panel, example_badge, example_button, kpi_row, page_actions, page_header,
                       result_tabs, section, settings_panel, show_error, status_footer)
from ui.state import page_key

PAGE = "mass_balance"
read_demo_survey = st.cache_data(read_survey, show_spinner=False)  # data/survey_demo_cyclone.csv, read once
TITLE = "Mass balance"
PURPOSE = "Reconcile plant survey data and calibrate the hydrocyclone model"
KING_REF = "King Sec. 10.2"
MODES = {"flows": "Flow reconciliation", "node": "Node with assays", "cyclone": "Cyclone survey and calibration"}
CHECK_IDS = {"flows": ["MB-1"], "node": ["MB-2"], "cyclone": ["CAL-1", "EX-10.2"]}
BUILDER_SPEC = "flowsheet_builder_spec"  # the Builder tab's spec (ui/flowsheet_builder.py)
SINGLE, BUILDER, TEMPLATE = "single", "builder", "template:"
SIGMA_SHARE = 0.02  # default standard deviation: 2 % of each measured flow
MIN_SIGMA_TPH = 0.01  # default standard deviation of a stream measured at 0 t/h (sigma must be above 0)

# Single-node example of Prompt 15: one feed and two products, with their standard deviations.
SINGLE_NODE = {"names": ["Feed", "First product", "Second product"], "A": [[1.0, -1.0, -1.0]],
               "x": [100.0, 61.0, 41.0], "sigma": [2.0, 1.0, 1.0]}
# The grinding-circuit survey of Prompt 15 (t/h), by stream of the grinding template.
GRINDING_SURVEY = {"fresh feed": 160.0, "mill discharge": 395.0, "cyclone feed": 560.0,
                   "cyclone underflow": 380.0, "cyclone overflow": 166.0}

STREAM, MEASURED, SIGMA = "Stream", "Measured flow (t/h)", "Sigma (t/h)"
COMPONENT, FEED, FIRST, SECOND = "Component", "Feed", "First product", "Second product"
EXAMPLE_COMPONENTS = pd.DataFrame({COMPONENT: ["Component 1", "Component 2", "Component 3"],
                                   FEED: [6.7, 14.6, 47.9], FIRST: [19.6, 30.5, 10.2], SECOND: [2.1, 9.8, 59.5]})
SURVEY_COLUMNS = {"mesh_um": ("Mesh (um)", "Sieve size; the top mesh has 100 % passing in every stream."),
                  "feed": ("Feed passing (%)", "Cumulative % passing of the cyclone feed."),
                  "underflow": ("Underflow passing (%)", "Cumulative % passing of the underflow."),
                  "overflow": ("Overflow passing (%)", "Cumulative % passing of the overflow.")}
STREAM_TITLES = {"feed": "Feed", "underflow": "Underflow", "overflow": "Overflow"}
STREAM_ROLES = {"feed": "feed", "underflow": "product1", "overflow": "product2"}
TABLES = ("components", "survey")  # the data editors that keep their edits when the mode changes


Z95 = 1.96  # half-width of a 95 % interval in standard deviations (normal distribution)
PRECISION_NOTE = ("Reconciliation uses the node balances as extra information, so every reconciled flow is known "
                  "more precisely than it was measured.")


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
    "f": Field("Feed assay f (%)", 0.0, 100.0, 0.01, "%.4f", "Assay of the feed, e.g. % Cu."),
    "c": Field("First product assay c (%)", 0.0, 100.0, 0.01, "%.4f", "Assay of the first product (concentrate)."),
    "t": Field("Second product assay t (%)", 0.0, 100.0, 0.01, "%.4f", "Assay of the second product (tailing)."),
    "sF": Field("Feed standard deviation sF (-)", 0.01, 100.0, 0.1, "%.3f",
                "Relative weight of the feed values in the adjustment; 1 for equal weights."),
    "sC": Field("First product standard deviation sC (-)", 0.01, 100.0, 0.1, "%.3f",
                "Relative weight of the first product values in the adjustment."),
    "sT": Field("Second product standard deviation sT (-)", 0.01, 100.0, 0.1, "%.3f",
                "Relative weight of the second product values in the adjustment."),
    "feed_tph": Field("Feed solids (t/h)", 0.1, 10000.0, 1.0, "%.2f", "Solids in the cyclone feed."),
    "density": Field("Ore density (t/m3)", 1.05, 20.0, 0.05, "%.2f", "Density of the ore particles."),
    "pct_feed": Field("Feed solids (% by mass)", 1.0, 99.0, 0.1, "%.1f", "Solids by mass in the feed sample."),
    "pct_underflow": Field("Underflow solids (% by mass)", 1.0, 99.0, 0.1, "%.1f",
                           "Solids by mass in the underflow sample."),
    "pct_overflow": Field("Overflow solids (% by mass)", 1.0, 99.0, 0.1, "%.1f",
                          "Solids by mass in the overflow sample."),
    "Dc": Field("Cyclone diameter Dc (m)", 0.01, 3.0, 0.01, "%.3f", "Inside diameter of the cylindrical section."),
    "Di": Field("Inlet diameter Di (m)", 0.005, 1.5, 0.005, "%.3f", "Diameter of the feed inlet."),
    "Do": Field("Vortex-finder diameter Do (m)", 0.005, 1.5, 0.005, "%.3f", "Diameter of the overflow pipe."),
    "Du": Field("Spigot diameter Du (m)", 0.005, 1.0, 0.005, "%.3f", "Diameter of the underflow opening."),
    "h": Field("Height h (m)", 0.05, 10.0, 0.01, "%.3f", "Distance from the bottom of the vortex finder to the spigot."),
    "head_m": Field("Feed head H (m)", 0.5, 100.0, 0.1, "%.2f", "Feed head in m of slurry."),
    "sU": Field("Underflow standard deviation sU (-)", 0.01, 100.0, 0.1, "%.3f",
                "Relative weight of the underflow size fractions in the size balance."),
    "sO": Field("Overflow standard deviation sO (-)", 0.01, 100.0, 0.1, "%.3f",
                "Relative weight of the overflow size fractions in the size balance."),
}
CYCLONE_DEMO = {"feed_tph": SURVEY_DEMO_CONDITIONS["feed_tph"], "density": SURVEY_DEMO_CONDITIONS["density_t_m3"],
                "pct_feed": SURVEY_DEMO_CONDITIONS["feed_pct_solids"],
                "pct_underflow": SURVEY_DEMO_CONDITIONS["underflow_pct_solids"],
                "pct_overflow": SURVEY_DEMO_CONDITIONS["overflow_pct_solids"],
                **{name: value for name, value in EXAMPLE_10_2_DIMENSIONS.items()}, "sF_survey": 1.0, "sU": 1.0,
                "sO": 1.0}
EXAMPLE = {"mode": "flows", "source": f"{TEMPLATE}grinding", "f": 1.039, "c": 11.28, "t": 0.1144, "sF": 1.0,
           "sC": 1.0, "sT": 1.0, **CYCLONE_DEMO}
DIMENSIONS = ("Dc", "Di", "Do", "Du", "h")

TEX = {
    "r": r"r = A\,x, \qquad V = \mathrm{diag}\left(\sigma^2\right)",
    "x": r"\lambda = \left(A V A^{T}\right)^{-1} r, \qquad \hat{x} = x - V A^{T} \lambda",
    "j": r"J = r^{T}\left(A V A^{T}\right)^{-1} r \;\le\; \chi^2_{0.95}(\text{nodes})",
    "cov": r"\hat{V} = V - V A^{T}\left(A V A^{T}\right)^{-1} A V, \qquad \hat{\sigma}_i = \sqrt{\hat{V}_{ii}},"
           r" \qquad 95\,\%: \; \hat{x}_i \pm 1.96\,\hat{\sigma}_i",
    "two": r"\frac{C}{F} = \frac{f - t}{c - t}, \qquad R = \frac{c\,(f - t)}{f\,(c - t)}, \qquad"
           r" \text{enrichment} = \frac{c}{f}",
    "s": r"s = \frac{\sum_j (f_j - t_j)(c_j - t_j)}{\sum_j (c_j - t_j)^2}, \qquad"
         r" r_j = f_j - s\,c_j - (1 - s)\,t_j",
    "adjust": r"\lambda_j = \frac{r_j}{s_F^2 + s^2 s_C^2 + (1 - s)^2 s_T^2}, \quad f'_j = f_j - s_F^2 \lambda_j, \quad"
              r" c'_j = c_j + s\,s_C^2 \lambda_j, \quad t'_j = t_j + (1 - s)\,s_T^2 \lambda_j",
    "recovery": r"R_j = \frac{s\,c'_j}{f'_j}",
    "c": r"c_i = \frac{s\,u'_i}{f'_i}",
    "fit": r"c = \alpha + (1 - \alpha)\left(1 - \exp\left[-0.693\left(\frac{d}{d_{50c}}\right)^{\lambda}\right]\right),"
           r" \qquad SI = \exp\left(-\frac{1.572}{\lambda}\right)",
    "water": r"w = \frac{100 - x}{x}, \qquad w_F = s\,w_U + (1 - s)\,w_O, \qquad R_f = \frac{s\,w'_U}{w'_F}",
    "S": r"S = \frac{s\,(1/\rho_s + w'_U)}{(1 - s)\,(1/\rho_s + w'_O)}",
    "k": r"k_S = \frac{S}{S(k_S = 1)}, \qquad k_D = \frac{d_{50c,\,fit}}{d_{50c}(k_D = 1)}, \qquad"
         r" k_L = \frac{\lambda_{fit}}{\lambda(k_L = 1)}",
    "rms": r"\mathrm{RMS} = \sqrt{\frac{1}{28}\sum \left(P_{pred} - P_{rec}\right)^2}",
}
NOTES = {
    "flows": """
- **Why (King Sec. 10.2):** models only show trends until they are calibrated against plant data. A
  plant is sampled, and the measured flows are reconciled so that mass is conserved at every node.
- **Method:** the standard least-squares mass balance of mineral processing (for example Wills and
  Finch, Mineral Processing Technology, 8th ed., 2016, Ch. 3). Measured flows x (t/h) with standard
  deviations σ (above 0); node balances A x = 0, with one row per node (+1 for a stream entering,
  −1 for a stream leaving). With V = diag(σ²): r = A x, λ = (A V Aᵀ)⁻¹ r and x̂ = x − V Aᵀ λ.
- **Global test:** J = rᵀ (A V Aᵀ)⁻¹ r is compared with the 95 % value of χ² with one degree of
  freedom per node. J above that value means a gross error; the streams with the largest
  standardised adjustment |x̂ − x|/σ are listed.
- **Uncertainty of the reconciled flows:** V̂ = V − V Aᵀ (A V Aᵀ)⁻¹ A V, the standard covariance of
  least-squares reconciled values (for example Narasimhan and Jordache, Data Reconciliation and Gross
  Error Detection, 2000). The square root of its diagonal is the standard deviation of each reconciled
  flow (the "+- 1 sd" column); the 95 % interval is the reconciled flow ± 1.96 sd. Reconciliation uses
  the node balances as extra information, so every reconciled flow is known more precisely than it was
  measured (sd after / sd before below 1).
- **Flowsheets:** any template or the Builder flowsheet is reconciled on its solids flows: one node per
  unit (the mixing point in front of a unit belongs to the unit). The grinding circuit starts from the
  survey of Prompt 15 (160.0, 395.0, 560.0, 380.0 and 166.0 t/h); the other flowsheets start from their
  simulated solids flows, which balance already. σ starts at 2 % of each value.
- **Limits:** the node balances must be independent (A of full row rank).
""",
    "node": """
- **Two-product formula (one assay):** with f, c and t the assays of the feed, the first and the second
  product, C/F = (f − t)/(c − t), recovery = c (f − t)/(f (c − t)) and enrichment ratio = c/f. c = t has
  no answer.
- **Several components:** the split s = (first product)/(feed) by least squares on the closure residuals,
  s = Σ (f − t)(c − t)/Σ (c − t)², r = f − s c − (1 − s) t. The adjusted values, with one standard
  deviation per stream (sF, sC, sT; default 1), close every balance exactly, and size fractions that
  summed to 1 still sum to 1. Recovery of each component to the first product = s c′/f′.
- **Method:** the standard least-squares methods of mineral processing (for example Wills and Finch,
  2016, Ch. 3); King Sec. 10.2 on calibration against plant data.
- **Example:** f 1.039, c 11.28 and t 0.1144 % Cu are the feed, concentrate and tailing of the Prompt 10
  bank: C/F 0.08281 (8.280 t/h of concentrate from 100 t/h) and 89.90 % recovery. The three components
  are synthetic.
""",
    "cyclone": """
- **Why (King Sec. 10.2):** models only show trends until they are calibrated against plant data. This
  tool reconciles a cyclone survey, fits the partition curve and calibrates the Plitt model.
- **Steps:** (1) class fractions of feed, underflow and overflow; (2) the split s = U/F and adjusted
  fractions with the node balance (components = size classes); (3) the actual partition to underflow
  c = s u′/f′; (4) a fit of c = α + (1 − α)(1 − exp(−0.693 (d/d50c)^λ)) at the representative sizes of the
  classes with f′ ≥ 0.005 only (least squares, unweighted; α from 0 to 0.99, λ from 0.1 to 10);
  SI = exp(−1.572/λ); (5) water w = (100 − x)/x per tonne of solids, closed with the same adjustment
  (equal weights), and the water split Rf = s w′U/w′F; (6) the measured volume split
  S = s (1/ρs + w′U)/((1 − s)(1/ρs + w′O)), water 1 t/m³; (7) kS = S/S(kS = 1), then with that kS
  kD = d50c(fit)/d50c(kD = 1) and kL = λ(fit)/λ(kL = 1), on the reconciled feed. This is exact because S,
  d50c and λ are proportional to kS, kD and kL in King Eq. 4.161, 4.168 and 4.169; (8) the calibrated
  model's products against the reconciled data: the RMS of the % passing differences of underflow and
  overflow at every mesh but the top one.
- **Flagged points:** partition values outside 0 to 1 are drawn hollow.
- **Demo survey:** synthetic, for demonstration: the feed is King Fig. 10.8; underflow and overflow were
  made with the Example 10.2 model (ore 3,500 kg/m³ assumed) plus small invented sampling errors. Not
  plant data. 417.96 t/h of solids at 66.9 % solids; 3 cyclones as in King Example 10.2.
- **Use calibrated cyclone** stores kS, kD and kL; the Hydrocyclone page and the grinding-circuit
  template of the Flowsheet studio then offer **Calibrated from survey**.
""",
}


# ---- session -------------------------------------------------------------------------------


def demo_table() -> pd.DataFrame:
    """The demo survey (data/survey_demo_cyclone.csv) as an editor table."""
    survey = read_demo_survey()
    return pd.DataFrame({"mesh_um": survey.meshes_um, **{n: getattr(survey, n) for n in SURVEY_STREAMS}})


def table_values(name: str, table: pd.DataFrame) -> dict[str, Any]:
    """Session values that put `table` into the editor `name` (with a new editor version)."""
    return {key(f"{name}_saved"): table, key(f"{name}_current"): table,
            key("version"): st.session_state.get(key("version"), 0) + 1}


def example_values(mode: str) -> dict[str, Any]:
    """Session values of the example of `mode`: the grinding-circuit survey, the Prompt 10 assays
    with the three synthetic components, or the demo cyclone survey."""
    if mode == "flows":
        return {key("source"): EXAMPLE["source"], key("flows_saved"): None,
                key("version"): st.session_state.get(key("version"), 0) + 1}
    if mode == "node":
        names = ("f", "c", "t", "sF", "sC", "sT")
        return {**{key(n): EXAMPLE[n] for n in names}, **table_values("components", EXAMPLE_COMPONENTS)}
    return {**{key(n): value for n, value in CYCLONE_DEMO.items()}, **table_values("survey", demo_table())}


def start_session() -> None:
    """First run: every mode's example; every run: keep the inputs of the hidden modes."""
    for name, value in EXAMPLE.items():
        st.session_state.setdefault(key(name), value)
        st.session_state[key(name)] = st.session_state[key(name)]
    st.session_state.setdefault(key("version"), 0)
    st.session_state.setdefault(key("components_saved"), EXAMPLE_COMPONENTS)
    if key("survey_saved") not in st.session_state:
        st.session_state[key("survey_saved")] = demo_table()


def keep_tables() -> None:
    """Mode switch callback: keep the edited tables, as a hidden editor loses its state."""
    for name in (*TABLES, "flows"):
        if key(f"{name}_current") in st.session_state:
            st.session_state[key(f"{name}_saved")] = st.session_state[key(f"{name}_current")]
    st.session_state[key("version")] += 1


def number(name: str, widget: str | None = None) -> float:
    """Draw the number input `name` of FIELDS (widget key `widget`, default the name); returns its value."""
    f = FIELDS[name]
    return float(st.number_input(unit_symbol(f.label), f.low, f.high, step=f.step, format=f.format,
                                 key=key(widget or name), help=f.help))


def number_column(label: str, help_text: str, low: float | None = 0.0) -> Any:
    """A number column of an editable table, with its unit symbol."""
    return st.column_config.NumberColumn(unit_symbol(label), help=help_text, min_value=low, format="localized")


def editor(name: str, columns: dict[str, Any], rows: str = "dynamic", disabled: tuple[str, ...] = ()) -> pd.DataFrame:
    """An editable table that starts from the saved table `name`; returns the edits."""
    table = st.data_editor(st.session_state[key(f"{name}_saved")], num_rows=rows, hide_index=True,
                           column_config=columns, disabled=list(disabled), width="stretch",
                           key=key(f"{name}_{st.session_state[key('version')]}"))
    st.session_state[key(f"{name}_current")] = table
    return table


def table_rows(rows: list[tuple]) -> pd.DataFrame:
    """Quantity / Value / Unit table of (name, value, unit) rows."""
    return values_table({name: (value, unit) for name, value, unit in rows})


def show_tables(rows: list[tuple], tables: dict[str, pd.DataFrame], captions: dict[str, str] | None = None) -> None:
    """Table tab: the results, then each table (with its caption from `captions`, if any)."""
    st.markdown("**Results**")
    st.dataframe(table_rows(rows), hide_index=True, width="content")
    for name, table in tables.items():
        shown = table.rename(columns=unit_symbol)
        st.markdown(f"**{name}**")
        st.dataframe(fmt_table(shown, {c: "percent" for c in shown.columns if c.endswith("(%)")}), hide_index=True,
                     width="stretch")
        if captions and name in captions:
            st.caption(captions[name])


def finish(mode: str, tabs: ResultTabs, charts_drawn: list[dict], rows: list[tuple], inputs: list[tuple],
           tables: dict[str, pd.DataFrame], steps: list[dict], captions: dict[str, str] | None = None) -> None:
    """The Table, Equations, Model notes and Book check tabs (Charts is drawn by the mode), then
    the actions; `captions` go under the tables of those names."""
    with tabs.table:
        show_tables(rows, tables, captions)
    with tabs.equations:
        show_equations(steps)
    with tabs.notes:
        st.markdown(NOTES[mode])
    with tabs.check:
        check_panel(CHECK_IDS[mode])
    page_actions(PAGE, f"{TITLE}: {MODES[mode].lower()}", KING_REF, inputs, rows, tables=tables, charts=charts_drawn,
                 check_ids=CHECK_IDS[mode], equations=steps, sheets=tables, purpose=PURPOSE)


# ---- flow reconciliation -------------------------------------------------------------------


class Network(NamedTuple):
    """A network to reconcile: stream names, incidence matrix, default measurements and sigma,
    node names and, for a flowsheet, the plant, its solved result and its drawing."""

    names: list[str]
    A: np.ndarray
    x: list[float]
    sigma: list[float]
    nodes: list[str]
    plant: Flowsheet | None = None
    result: FlowsheetResult | None = None
    positions: dict | None = None
    routes: dict | None = None


@st.cache_data(show_spinner=False, max_entries=8)
def solved_template(template_key: str) -> FlowsheetResult:
    """The template with its default settings, solved (cached)."""
    return solve_template(template_key, tol=TOLERANCE)


@st.cache_data(show_spinner=False, max_entries=8)
def solved_builder(text: str) -> FlowsheetResult:
    """The Builder spec (JSON text), solved (cached)."""
    return solve_spec(from_json(text), tol=TOLERANCE)


def builder_spec() -> dict | None:
    """The Builder tab's flowsheet when it can be solved, else None."""
    spec = st.session_state.get(BUILDER_SPEC)
    return spec if spec and not problems(spec) else None


def flow_sources() -> dict[str, str]:
    """The networks to choose from: the single node, every template and the Builder flowsheet."""
    sources = {SINGLE: "Single node (example)",
               **{f"{TEMPLATE}{k}": f"Template: {t.title}" for k, t in TEMPLATES.items()}}
    return sources | ({BUILDER: "Builder flowsheet"} if builder_spec() else {})


def flowsheet_network(plant: Flowsheet, result: FlowsheetResult, positions: dict, routes: dict | None,
                      survey: dict[str, float] | None = None) -> Network:
    """A flowsheet as a network: its incidence matrix and, as measurements, `survey` (t/h by
    stream) or the solved solids flows; sigma 2 % of each value (0.01 t/h for a flow of 0)."""
    A, names = incidence_from_flowsheet(plant)
    x = [survey[n] for n in names] if survey else [float(v) for v in solids_flows(result, names)]
    sigma = [SIGMA_SHARE * v if v > 0 else MIN_SIGMA_TPH for v in x]
    return Network(names, A, x, sigma, list(plant.units), plant, result, positions, routes)


def network(source: str) -> Network:
    """The network of `source` (a key of flow_sources)."""
    if source == SINGLE:
        return Network(SINGLE_NODE["names"], np.array(SINGLE_NODE["A"]), SINGLE_NODE["x"], SINGLE_NODE["sigma"],
                       ["Node"])
    if source == BUILDER:
        spec = builder_spec()
        plant = build(spec)
        drawing = layout(plant)
        return flowsheet_network(plant, solved_builder(to_json(spec)), drawing.positions, drawing.routes)
    t = template(source.removeprefix(TEMPLATE))
    plant, positions = t.build()
    routes = layout(plant).routes if t.auto_layout else None
    survey = GRINDING_SURVEY if t.key == "grinding" else None
    return flowsheet_network(plant, solved_template(t.key), positions, routes, survey)


def default_flows(net: Network) -> pd.DataFrame:
    """The flow table of a network: stream, measured flow and sigma."""
    return pd.DataFrame({STREAM: net.names, MEASURED: net.x, SIGMA: net.sigma})


def flow_settings() -> tuple[str, Network, pd.DataFrame]:
    """The flow settings: the network and the editable table of measured flows and sigma."""
    sources = flow_sources()
    if st.session_state[key("source")] not in sources:
        st.session_state[key("source")] = SINGLE
    with section("Network", ":material/account_tree:"):
        source = st.selectbox("Network", list(sources), format_func=sources.get, key=key("source"),
                              help="A single node, a template of the Flowsheet studio, or the Builder flowsheet "
                                   "(when it can be solved). Flowsheets are reconciled on their solids flows.")
    net = network(source)
    saved = st.session_state.get(key("flows_saved"))
    if not (isinstance(saved, pd.DataFrame) and list(saved[STREAM]) == net.names):
        st.session_state[key("flows_saved")] = default_flows(net)
    with section("Measurements", ":material/edit_note:"):
        table = editor("flows", {STREAM: st.column_config.TextColumn(STREAM, help="Stream name."),
                                 MEASURED: number_column(MEASURED, "Measured solids flow."),
                                 SIGMA: number_column(SIGMA, "Standard deviation of the measurement; it starts at "
                                                             "2 % of each flow and must be above 0.")},
                       rows="fixed", disabled=(STREAM,))
    return source, net, table


def flow_cards(r: FlowReconciliation) -> None:
    """J against the 95 % value (green pass, red gross error), and the largest adjustments."""
    big, worst = int(np.argmax(np.abs(r.adjustments))), int(np.argmax(r.standardised))
    state = "success" if r.passed else "error"
    kpi_row([
        Kpi("Global test J", r.j_value, color=state,
            help=f"J = rᵀ(AVAᵀ)⁻¹r; {'below' if r.passed else 'above'} the 95 % value {fmt(r.j_limit)}."),
        Kpi("95 % value of χ²", r.j_limit, help=f"χ² at 95 % with {len(r.residuals)} degrees of freedom (one per node)."),
        Kpi("Test result", "Pass" if r.passed else "Gross error", color=state,
            help="Pass when J is at or below the 95 % value."),
        Kpi("Largest adjustment", float(abs(r.adjustments[big])), "t/h", f"Stream {r.names[big]}."),
        Kpi("Largest standardised adjustment", float(r.standardised[worst]), help=f"|x̂ − x|/σ of {r.names[worst]}."),
    ])
    example_badge(key("example"), CHECK_IDS["flows"])


def interval(low: float, high: float) -> str:
    """A 95 % interval as text, e.g. "158.8 to 167.7"."""
    return f"{fmt(low)} to {fmt(high)}"


def flow_table(r: FlowReconciliation) -> pd.DataFrame:
    """Measured, reconciled with its standard deviation and 95 % interval, the sd ratio, the
    adjustment and the standardised adjustment of every stream."""
    half = Z95 * r.reconciled_sigma
    return pd.DataFrame({STREAM: r.names, MEASURED: r.measured, SIGMA: r.sigma, "Reconciled (t/h)": r.reconciled,
                         "+- 1 sd (t/h)": r.reconciled_sigma,
                         "95 % interval (t/h)": [interval(x - h, x + h) for x, h in zip(r.reconciled, half)],
                         "sd after / sd before": r.reconciled_sigma / r.sigma,
                         "Adjustment (t/h)": r.adjustments, "Standardised adjustment (-)": r.standardised})


def node_table(net: Network, r: FlowReconciliation) -> pd.DataFrame:
    """The imbalance of every node before and after the reconciliation."""
    return pd.DataFrame({"Node": net.nodes, "Measured imbalance r (t/h)": r.residuals,
                         "Reconciled imbalance (t/h)": net.A @ r.reconciled})


def flow_charts(net: Network, r: FlowReconciliation) -> list[dict]:
    """For a flowsheet, its diagram with the reconciled flows first (the main visual), then the bar
    chart of the standardised adjustments."""
    charts = []
    if net.plant is None:
        st.info("The single node has no flowsheet to draw: choose a template or the Builder flowsheet.",
                icon=":material/info:")
    else:
        labels = {n: f"{n}<br>{fmt(v, 't/h')} reconciled<br>{fmt(m, 't/h')} measured"
                  for n, v, m in zip(r.names, r.reconciled, r.measured)}
        fig, drawing = flowsheet_diagram(net.plant, net.result, net.positions,
                                         title="Flowsheet with the reconciled flows", routes=net.routes, labels=labels)
        show_chart(fig, drawing, key=key("chart_flowsheet"))
        charts.append(drawing)
    fig, data = bar_chart(list(r.names), r.standardised, "Standardised adjustment of each stream", "Stream",
                          "Standardised adjustment |x̂ − x|/σ (-)")
    show_chart(fig, data, key=key("chart_adjustments"))
    return [*charts, data]


def flow_equations(r: FlowReconciliation) -> list[dict]:
    """The reconciliation steps with their numbers."""
    return [{"label": "Node imbalances (Prompt 15 A)", "latex": TEX["r"],
             "values": {f"r{i + 1}": (v, "t/h") for i, v in enumerate(r.residuals)}},
            {"label": "Reconciled flows (least squares)", "latex": TEX["x"],
             "values": {n: (v, "t/h") for n, v in zip(r.names, r.reconciled)}},
            {"label": "Global chi-square test", "latex": TEX["j"],
             "values": {"J": r.j_value, "95 % value": r.j_limit, "Nodes": len(r.residuals)}},
            {"label": "Covariance of least-squares reconciled values (Narasimhan and Jordache, 2000)",
             "latex": TEX["cov"], "values": {f"sd of {n}": (v, "t/h") for n, v in zip(r.names, r.reconciled_sigma)}}]


def flow_results(source: str, net: Network, table: pd.DataFrame) -> None:
    """Reconcile the table and show the cards, tabs and actions."""
    start = time.perf_counter()
    try:
        r = reconcile_flows(table[MEASURED], table[SIGMA], net.A, net.names)
    except ValueError as exc:
        show_error(exc)
        return
    flow_cards(r)
    if not r.passed:
        st.warning(f"Gross error: J = {fmt(r.j_value)} is above the 95 % value {fmt(r.j_limit)}. Check the streams "
                   f"with the largest standardised adjustment: {', '.join(r.suspects)}.", icon=":material/warning:")
    tabs = result_tabs()
    with tabs.charts:
        charts = flow_charts(net, r)
    rows = [("Global test J", r.j_value, ""), ("95 % value", r.j_limit, ""),
            ("Test result", "Pass" if r.passed else "Gross error", ""),
            ("Largest standardised adjustments", ", ".join(r.suspects), "")]
    rows += [(f"Reconciled {n}", v, "t/h") for n, v in zip(r.names, r.reconciled)]
    rows += [(f"Reconciled {n} +- 1 sd", v, "t/h") for n, v in zip(r.names, r.reconciled_sigma)]
    inputs = [("Network", flow_sources()[source], "")]
    inputs += [(f"Measured {n}", m, "t/h") for n, m in zip(r.names, r.measured)]
    inputs += [(f"Sigma {n}", s, "t/h") for n, s in zip(r.names, r.sigma)]
    tables = {"Streams": flow_table(r), "Nodes": node_table(net, r)}
    finish("flows", tabs, charts, rows, inputs, tables, flow_equations(r), {"Streams": PRECISION_NOTE})
    with tabs.table:
        st.download_button("Download streams (CSV)", tables["Streams"].to_csv(index=False).encode("utf-8"),
                           "BeneSim_reconciled_flows.csv", "text/csv", key=key("flows_csv"),
                           icon=":material/download:", help="The Streams table with the uncertainty columns.")
    status_footer("Least-squares flow reconciliation", KING_REF, time.perf_counter() - start,
                  f"{len(net.nodes)} nodes, {len(net.names)} streams")


# ---- node with assays ----------------------------------------------------------------------


def node_settings() -> pd.DataFrame:
    """The node settings: the two-product assays, the table of components and the sigmas."""
    with section("Two-product formula", ":material/science:"):
        for name in ("f", "c", "t"):
            number(name)
    with section("Several components", ":material/table:"):
        table = editor("components", {COMPONENT: st.column_config.TextColumn(COMPONENT, help="Name of the component."),
                                      FEED: number_column(FEED, "Value in the feed (an assay or a size fraction)."),
                                      FIRST: number_column(FIRST, "Value in the first product."),
                                      SECOND: number_column(SECOND, "Value in the second product.")})
    with section("Model", ":material/tune:"):
        for name in ("sF", "sC", "sT"):
            number(name)
    return table


def node_cards(tp: TwoProduct, nb: NodeBalance) -> None:
    """Split and recovery of the two-product formula, enrichment ratio and the least-squares split."""
    kpi_row([Kpi("Split C/F", tp.split, help="Mass of the first product over the feed, from one assay."),
             Kpi("Recovery", fmt_pct(tp.recovery), help="Share of the assayed component that reaches the first product."),
             Kpi("Enrichment ratio", tp.enrichment, help="c/f."),
             Kpi("Split s (components)", nb.split, help="Least-squares split from every component of the table.")])
    example_badge(key("example"), CHECK_IDS["node"])


def components_table(names: list[str], values: tuple[np.ndarray, ...], nb: NodeBalance) -> pd.DataFrame:
    """Measured, adjusted, residual and recovery of each component; values = (feed, first, second)."""
    f, c, t = values
    return pd.DataFrame({COMPONENT: names, "Feed measured": f, "First measured": c, "Second measured": t,
                         "Residual r": nb.residuals, "Feed adjusted": nb.feed, "First adjusted": nb.first,
                         "Second adjusted": nb.second, "Recovery to the first product (%)": 100.0 * nb.recoveries})


def node_equations(assays: tuple[float, float, float], tp: TwoProduct, nb: NodeBalance) -> list[dict]:
    """The two-product formula and the several-component balance with their numbers."""
    f, c, t = assays
    sigmas = {name: st.session_state[key(name)] for name in ("sF", "sC", "sT")}
    return [{"label": "Two-product formula (Prompt 15 B)", "latex": TEX["two"],
             "values": {"f": f, "c": c, "t": t, "C/F": tp.split, "Recovery": (100.0 * tp.recovery, "%"),
                        "Enrichment ratio": tp.enrichment}},
            {"label": "Least-squares split", "latex": TEX["s"], "values": {"s": nb.split}},
            {"label": "Adjusted values", "latex": TEX["adjust"], "values": sigmas},
            {"label": "Recovery of each component", "latex": TEX["recovery"], "values": {}}]


def read_components(table: pd.DataFrame) -> tuple[list[str], tuple[np.ndarray, ...]]:
    """Names and the (feed, first, second) values of the components table."""
    rows = table.dropna(how="all")
    if rows[[FEED, FIRST, SECOND]].isna().to_numpy().any():
        raise ValueError("Every component needs a value in the feed, the first and the second product.")
    names = [n.strip() if isinstance(n, str) and n.strip() else f"Component {i + 1}"
             for i, n in enumerate(rows[COMPONENT])]
    return names, tuple(rows[col].to_numpy(dtype=float) for col in (FEED, FIRST, SECOND))


def node_results(table: pd.DataFrame) -> None:
    """The two-product formula and the node balance: cards, tabs and actions."""
    start = time.perf_counter()
    assays = tuple(float(st.session_state[key(n)]) for n in ("f", "c", "t"))
    try:
        tp = two_product(*assays)
        names, values = read_components(table)
        nb = node_balance(*values, [st.session_state[key(n)] for n in ("sF", "sC", "sT")])
    except ValueError as exc:
        show_error(exc)
        return
    node_cards(tp, nb)
    tabs = result_tabs()
    with tabs.charts:
        fig, data = bar_chart(names, 100.0 * nb.recoveries, "Recovery of each component to the first product",
                              COMPONENT, "Recovery (%)")
        show_chart(fig, data, key=key("chart_recovery"))
    rows = [("Split C/F", tp.split, ""), ("Recovery", 100.0 * tp.recovery, "%"), ("Enrichment ratio", tp.enrichment, ""),
            ("Split s (components)", nb.split, "")]
    rows += [(f"Recovery of {n}", 100.0 * v, "%") for n, v in zip(names, nb.recoveries)]
    inputs = [(label, value, "%") for label, value in zip(("Feed assay f", "First product assay c",
                                                           "Second product assay t"), assays)]
    inputs += [(FIELDS[n].label.rsplit(" (", 1)[0], st.session_state[key(n)], "") for n in ("sF", "sC", "sT")]
    tables = {"Components": components_table(names, values, nb)}
    finish("node", tabs, [data], rows, inputs, tables, node_equations(assays, tp, nb))
    status_footer("Two-product formula and least-squares node balance", KING_REF, time.perf_counter() - start,
                  f"{len(names)} components")


# ---- cyclone survey and calibration --------------------------------------------------------


def use_pasted() -> None:
    """Button callback: put the pasted survey into the editor, or keep the error to show."""
    try:
        table = parse_survey_text(st.session_state.get(key("paste"), ""))
    except ValueError as exc:
        st.session_state[key("paste_error")] = str(exc)
        return
    st.session_state.pop(key("paste_error"), None)
    st.session_state.update(table_values("survey", table))
    st.toast(f"Survey of {len(table)} meshes pasted", icon=":material/content_paste:")


def survey_section() -> pd.DataFrame:
    """The survey table (edit it, or paste a survey into it)."""
    with section("Survey", ":material/table:"):
        table = editor("survey", {name: number_column(label, text) for name, (label, text) in SURVEY_COLUMNS.items()})
        with st.expander("Paste data", icon=":material/content_paste:"):
            st.text_area("Survey text (um and %)", key=key("paste"), height=120,
                         help="One mesh per line: mesh in µm, then feed, underflow and overflow % passing, "
                              "separated by commas, tabs or spaces. Header lines are skipped.")
            st.button("Use pasted data", key=key("use_paste"), icon=":material/content_paste:", on_click=use_pasted)
            if key("paste_error") in st.session_state:
                show_error(ValueError(st.session_state[key("paste_error")]))
    return table


def cyclone_settings() -> pd.DataFrame:
    """The survey, the stream conditions, the cyclones and the weights."""
    table = survey_section()
    with section("Feed", ":material/input:"):
        for name in ("feed_tph", "density", "pct_feed", "pct_underflow", "pct_overflow"):
            number(name)
    with section("Equipment", ":material/cyclone:"):
        for name in DIMENSIONS:
            number(name)
        st.number_input("Number of cyclones (-)", 1, 200, step=1, key=key("n_cyclones"),
                        help="Cyclones in the battery; the feed divides equally between them.")
    with section("Operating conditions", ":material/settings:"):
        number("head_m")
    with section("Model", ":material/tune:"):
        number("sF", "sF_survey")
        number("sU")
        number("sO")
    return table


def calibrate(table: pd.DataFrame) -> Calibration:
    """calibrate_plitt on the survey table and the settings."""
    s = st.session_state
    dims = {**{n: float(s[key(n)]) for n in (*DIMENSIONS, "head_m")}, "n_cyclones": int(s[key("n_cyclones")])}
    return calibrate_plitt(survey_from_table(table.dropna(how="all")),
                           [float(s[key(n)]) for n in ("pct_feed", "pct_underflow", "pct_overflow")],
                           float(s[key("feed_tph")]), float(s[key("density")]), dims,
                           [float(s[key(n)]) for n in ("sF_survey", "sU", "sO")])


def cyclone_cards(cal: Calibration) -> None:
    """Two rows of cards: U/F, d50c, lam with SI, bypass and Rf; then kS, kD, kL and the RMS."""
    fit = cal.fit
    kpi_row([Kpi("Underflow split U/F", cal.split, help=f"Solids to the underflow: {fmt(cal.underflow_tph, 't/h')}."),
             Kpi("Cut size d50c", fit.d50c_um, "um", "Corrected cut size of the fitted partition curve."),
             Kpi("Sharpness λ", f"{fmt(fit.lam)} (SI {fmt(fit.si)})", help="SI = exp(−1.572/λ) = d25/d75."),
             Kpi("Bypass α", fit.alpha, help="Fitted fraction of the feed that bypasses to the underflow."),
             Kpi("Water split Rf", cal.water.rf, help="Share of the feed water that goes to the underflow.")])
    kpi_row([Kpi("kS", cal.kS, help="Calibration factor of the volume split S (King Eq. 4.161)."),
             Kpi("kD", cal.kD, help="Calibration factor of the cut size d50c (King Eq. 4.168)."),
             Kpi("kL", cal.kL, help="Calibration factor of the sharpness λ (King Eq. 4.169)."),
             Kpi("RMS of % passing", cal.rms_pct, "%",
                 help="Calibrated model against the reconciled underflow and overflow, every mesh but the top one, "
                      "in % points.")])


def survey_chart(cal: Calibration) -> dict:
    """Chart 1: measured (markers) and reconciled (lines) size curves of the three streams."""
    measured = cumulative_passing(cal.sizes.measured)
    curves = {}
    for name in SURVEY_STREAMS:
        x, role = cal.grid.meshes, STREAM_ROLES[name]
        curves[f"{STREAM_TITLES[name]} measured"] = {"x": x, "y": measured[name], "role": role, "markers": True}
        curves[f"{STREAM_TITLES[name]} reconciled"] = {"x": x, "y": cal.sizes.passing[name], "role": role}
    fig, data = size_curve_chart(curves, title="Survey: measured and reconciled size distributions")
    show_chart(fig, data, key=key("chart_survey"))
    return data


def partition_points(cal: Calibration) -> dict[str, dict]:
    """Measured partition points: in the fit, left out (feed below 0.5 %), and flagged (hollow)."""
    rep, c, sizes = cal.grid.rep, 100.0 * cal.sizes.c, cal.sizes
    finite = np.isfinite(c)
    groups = {"Measured c (in the fit)": (finite & sizes.used & ~sizes.flagged, "product1", False),
              "Measured c (not in the fit)": (finite & ~sizes.used & ~sizes.flagged, "extra", False),
              "Outside 0 to 1 (flagged)": (finite & sizes.flagged, "product2", True)}
    return {name: {"x": rep[mask], "y": c[mask], "role": role, "hollow": hollow}
            for name, (mask, role, hollow) in groups.items() if mask.any()}


def partition_points_chart(cal: Calibration) -> dict:
    """Chart 2: the actual partition points, the fitted actual curve and the corrected curve."""
    fit = cal.fit
    sizes = np.geomspace(cal.grid.rep.min(), cal.grid.meshes[0], 161)
    curves = {"Fitted actual curve c": {"y": 100.0 * rosin_rammler_partition(sizes, fit.alpha, fit.d50c_um, fit.lam),
                                        "role": "product1"},
              "Corrected curve e": {"y": 100.0 * efficiency_rr(sizes / fit.d50c_um, fit.lam), "role": "product1",
                                    "dash": True}}
    points = {**partition_points(cal), "Cut size d50c": {"x": [fit.d50c_um], "y": [50.0], "role": "feed"}}
    fig, data = partition_chart(sizes, curves, points, title="Actual partition curve from the survey")
    show_chart(fig, data, key=key("chart_partition"))
    return data


def prediction_chart(cal: Calibration) -> dict:
    """Chart 3: the calibrated model's products against the reconciled size curves."""
    curves = {}
    for name, stream in (("underflow", cal.predicted_underflow), ("overflow", cal.predicted_overflow)):
        role, x = STREAM_ROLES[name], cal.grid.meshes
        curves[f"{STREAM_TITLES[name]} reconciled"] = {"x": x, "y": cal.sizes.passing[name], "role": role,
                                                       "markers": True}
        curves[f"{STREAM_TITLES[name]} calibrated model"] = {"x": x, "y": stream.passing, "role": role}
    fig, data = size_curve_chart(curves, title="Calibrated model against the reconciled survey")
    show_chart(fig, data, key=key("chart_prediction"))
    return data


def class_table(cal: Calibration) -> pd.DataFrame:
    """One row per size class: sizes, measured and adjusted fractions, residual, c and the fit flags."""
    s = cal.sizes
    table = pd.DataFrame({"Mesh (um)": cal.grid.meshes, "Representative size (um)": cal.grid.rep})
    for kind, values in (("measured", s.measured), ("adjusted", s.adjusted)):
        for name in SURVEY_STREAMS:
            table[f"{STREAM_TITLES[name]} {kind} (%)"] = 100.0 * values[name]
    return table.assign(**{"Residual (% points)": 100.0 * s.residuals, "Partition to underflow c (%)": 100.0 * s.c,
                           "In the fit": np.where(s.used, "Yes", "No"),
                           "Outside 0 to 1": np.where(s.flagged, "Yes", "No")})


def curve_table(cal: Calibration) -> pd.DataFrame:
    """% passing at each mesh: reconciled streams and the calibrated model's products."""
    table = pd.DataFrame({"Mesh (um)": cal.grid.meshes})
    for name in SURVEY_STREAMS:
        table[f"{STREAM_TITLES[name]} reconciled (%)"] = cal.sizes.passing[name]
    table["Underflow model (%)"] = cal.predicted_underflow.passing
    table["Overflow model (%)"] = cal.predicted_overflow.passing
    return table


def water_table(cal: Calibration) -> pd.DataFrame:
    """Measured and adjusted water per tonne of solids of each stream."""
    w = cal.water
    return pd.DataFrame({"Stream": [STREAM_TITLES[n] for n in SURVEY_STREAMS],
                         "Measured water (t/t solids)": [w.measured[n] for n in SURVEY_STREAMS],
                         "Adjusted water (t/t solids)": [w.adjusted[n] for n in SURVEY_STREAMS],
                         "Adjusted solids (%)": [100.0 / (1.0 + w.adjusted[n]) for n in SURVEY_STREAMS]})


def cyclone_rows(cal: Calibration) -> list[tuple]:
    """The calibration's results, for the table, the report and Excel."""
    fit = cal.fit
    return [("Underflow split U/F", cal.split, ""), ("Underflow solids", cal.underflow_tph, "t/h"),
            ("Largest adjustment of a class fraction", cal.sizes.largest_adjustment_pct, "% points"),
            ("Classes in the fit", int(cal.sizes.used.sum()), ""), ("Bypass alpha", fit.alpha, ""),
            ("Cut size d50c", fit.d50c_um, "um"), ("Sharpness lambda", fit.lam, ""), ("Sharpness index SI", fit.si, ""),
            ("Water split Rf", cal.water.rf, ""), ("Measured volume split S", cal.water.s_volume, ""),
            ("Model S with kS = 1", cal.s_model1, ""), ("Model d50c with kD = 1", cal.model_d50c_um, "um"),
            ("Model lambda with kL = 1", cal.model_lam, ""), ("kS", cal.kS, ""), ("kD", cal.kD, ""), ("kL", cal.kL, ""),
            ("RMS of % passing", cal.rms_pct, "% points")]


def cyclone_inputs() -> list[tuple]:
    """The settings, for the report and Excel."""
    s = st.session_state
    rows = []
    for name in ("feed_tph", "density", "pct_feed", "pct_underflow", "pct_overflow", *DIMENSIONS, "head_m"):
        label, _, unit = FIELDS[name].label.rpartition(" (")
        rows.append((label, s[key(name)], unit.rstrip(")")))
    return rows + [("Number of cyclones", s[key("n_cyclones")], ""),
                   ("Standard deviations sF, sU, sO", ", ".join(fmt(s[key(n)]) for n in ("sF_survey", "sU", "sO")), "")]


def cyclone_equations(cal: Calibration) -> list[dict]:
    """The calibration steps with their numbers."""
    fit = cal.fit
    return [{"label": "Size balance and actual partition (Prompt 15 C, steps 1-3)", "latex": TEX["c"],
             "values": {"s = U/F": cal.split, "Underflow": (cal.underflow_tph, "t/h")}},
            {"label": "Partition curve fit (King Eq. 4.146-4.160)", "latex": TEX["fit"],
             "values": {"α": fit.alpha, "d50c": (fit.d50c_um, "um"), "λ": fit.lam, "SI": fit.si,
                        "Classes in the fit": int(cal.sizes.used.sum())}},
            {"label": "Water balance (step 5)", "latex": TEX["water"], "values": {"Rf": cal.water.rf}},
            {"label": "Measured volume split (step 6)", "latex": TEX["S"], "values": {"S": cal.water.s_volume}},
            {"label": "Calibration factors (King Eq. 4.161, 4.168, 4.169)", "latex": TEX["k"],
             "values": {"S(kS = 1)": cal.s_model1, "d50c(kD = 1)": (cal.model_d50c_um, "um"),
                        "λ(kL = 1)": cal.model_lam, "kS": cal.kS, "kD": cal.kD, "kL": cal.kL}},
            {"label": "Calibrated model against the survey (step 8)", "latex": TEX["rms"],
             "values": {"RMS": (cal.rms_pct, "% points")}}]


def flagged_warning(cal: Calibration) -> None:
    """A warning naming the size classes whose partition lies outside 0 to 1."""
    flagged = [i for i in np.flatnonzero(cal.sizes.flagged) if np.isfinite(cal.sizes.c[i])]
    if not flagged:
        return
    classes = ", ".join(f"{fmt(cal.grid.upper[i], 'um')} to {fmt(cal.grid.lower[i], 'um')}" for i in flagged)
    plural = "es" if len(flagged) > 1 else ""
    st.warning(f"The actual partition lies outside 0 to 1 in {len(flagged)} size class{plural} ({classes}); "
               "these points are drawn hollow.", icon=":material/warning:")


def cyclone_results(table: pd.DataFrame) -> None:
    """Calibrate on the survey: cards, the "Use calibrated cyclone" button, tabs and actions."""
    start = time.perf_counter()
    try:
        cal = calibrate(table)
    except ValueError as exc:
        show_error(exc)
        return
    cyclone_cards(cal)
    source = f"{cal.grid.n} meshes, {fmt(cal.feed_tph, 't/h')} of feed"
    st.button("Use calibrated cyclone", key=key("use_calibration"), icon=":material/cyclone:", type="primary",
              on_click=store_calibration, args=(cal.factors, source),
              help=f"Store {factors_text(cal.factors)} for the Hydrocyclone page and the grinding circuit.")
    flagged_warning(cal)
    tabs = result_tabs()
    with tabs.charts:
        charts = [survey_chart(cal), partition_points_chart(cal), prediction_chart(cal)]
    tables = {"Size classes": class_table(cal), "Size curves": curve_table(cal), "Water": water_table(cal)}
    finish("cyclone", tabs, charts, cyclone_rows(cal), cyclone_inputs(), tables, cyclone_equations(cal))
    status_footer("Node balance, Rosin-Rammler fit and Plitt calibration", KING_REF, time.perf_counter() - start,
                  f"{int(cal.sizes.used.sum())} classes in the fit")


# ---- page ----------------------------------------------------------------------------------


page_header(TITLE, PURPOSE, KING_REF, "Plant", ":material/balance:")
start_session()
mode = st.segmented_control("Calculation", list(MODES), format_func=MODES.get, required=True, key=key("mode"),
                            on_change=keep_tables,
                            help="Reconcile measured flows, balance one node with assays, or calibrate the "
                                 "hydrocyclone model on a survey.")
settings_box, results_column = settings_panel()
with settings_box:
    if mode == "cyclone":
        example_button(key("demo"), example_values(mode), label="Load demo survey")
        survey_table = cyclone_settings()
    else:
        example_button(key("example"), example_values(mode))
        if mode == "flows":
            flow_source, flow_network, flows = flow_settings()
        else:
            components = node_settings()
with results_column:
    if mode == "flows":
        flow_results(flow_source, flow_network, flows)
    elif mode == "node":
        node_results(components)
    else:
        cyclone_results(survey_table)
