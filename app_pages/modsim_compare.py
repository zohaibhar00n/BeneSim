"""Compare with MODSIM (Prompt 31): a template plant of the Flowsheet studio solved by BeneSim, beside MODSIM's
stream table for the same plant, stream by stream, with the differences (models/modsim_compare.py)."""

import time
from typing import Any

import pandas as pd
import streamlit as st

from models.flowsheet import FlowsheetResult
from models.modsim_compare import (BENESIM, DIFFERENCE_PCT, MODSIM, MODSIM_STREAM, QUANTITY, STREAM,
                                   agreement, benesim_table, compare, match_streams, modsim_form, read_modsim,
                                   rounded)
from models.templates import TEMPLATES, solve_template
from ui.charts import bar_chart, line_chart, show_chart
from ui.circuit import TOLERANCE
from ui.equations import show_equations
from ui.format import fmt_table, unit_symbol
from ui.layout import (Kpi, ResultTabs, empty_state, example_button, kpi_row, page_actions, page_header, result_tabs,
                       section, settings_panel, show_error, status_footer)
from ui.state import page_key

PAGE = "modsim_compare"
TITLE = "Compare with MODSIM"
PURPOSE = "Set BeneSim's stream results beside MODSIM's for the same plant"
KING_REF = "King Sec. 10.3"
UPLOAD, EXAMPLE = "Upload CSV", "Example"
RAN_KEY = "flowsheet_ran"  # the Flowsheet studio's last run settings of each template
MAX_PASSES = 2000
SOLIDS = "Solids (t/h)"

NOTES = """
- **What the page does:** it solves a template of the Flowsheet studio with the settings of its last run there (or its
  defaults), takes MODSIM's stream table for the same plant, matches the streams by name (editable) and lists every
  value MODSIM gives beside BeneSim's, with the difference. It adds no model: BeneSim's values come from the
  Flowsheet studio's engine (King Sec. 10.3) and its unit models.
- **MODSIM table:** a CSV with a column "Stream" and the column names of BeneSim's stream table, e.g.
  "Solids (t/h)", "Water (t/h)", "gold grade (g/t)" or "magnetite recovery (%)". **Download blank form** gives the
  layout with BeneSim's stream names; fill in the values from MODSIM's stream report and leave a cell empty where
  MODSIM gives no value. Lines starting with # are comments.
- **Example:** BeneSim's own results rounded to 4 significant figures, as a stand-in for a printed MODSIM report; it
  shows the method, and every difference is only rounding. It is not MODSIM data.
- **Differences:** BeneSim − MODSIM in the unit of the quantity (percentage points for a value in %), and in % of
  MODSIM's value. The agreement limit is engineering judgement - adjustable.
- **Why the programs can differ:** the same plant only gives the same numbers when both programs use the same feed
  (sizes, minerals, densities), the same unit models and settings, and the same convergence tolerance. Check
  docs/QUESTIONS.md, items 327-331, for the settings BeneSim's Attock template uses.
"""


def key(name: str) -> str:
    """Widget key on this page."""
    return page_key(PAGE, name)


@st.cache_data(show_spinner=False, max_entries=16)
def solved(template_key: str, settings: dict) -> FlowsheetResult:
    """The template solved with `settings` (cached)."""
    return solve_template(template_key, settings, tol=TOLERANCE, max_passes=MAX_PASSES)


def run_settings(template_key: str) -> dict:
    """The settings of the template's last run in the Flowsheet studio, or {} (its defaults)."""
    return st.session_state.get(RAN_KEY, {}).get(template_key, {}).get("settings", {})


def benesim_side() -> tuple[str, pd.DataFrame]:
    """The plant and the minerals to compare; returns the template key and BeneSim's stream table."""
    with section("BeneSim run", ":material/account_tree:"):
        chosen = st.selectbox("Plant", list(TEMPLATES), format_func=lambda k: TEMPLATES[k].title, key=key("plant"),
                              help="A template of the Flowsheet studio, with the settings of its last run there.")
        t = TEMPLATES[chosen]
        plant, _ = t.build(run_settings(chosen))
        result = solved(chosen, run_settings(chosen))
        names = list(result.streams[result.feeds[0]].type_names)
        minerals = [] if len(names) < 2 else st.multiselect(
            "Minerals", names, default=[m for m in t.minerals if m in names], key=key(f"minerals_{chosen}"),
            help="Their t/h, grade and recovery in every stream are compared too.")
        gpt = st.multiselect("Grades in g/t", minerals, default=[m for m in t.minerals_gpt if m in minerals],
                             key=key(f"gpt_{chosen}"), help="Minerals whose grade is in grams per tonne, e.g. gold.")
        if run_settings(chosen):
            st.caption("Settings of the last run in the Flowsheet studio.")
    return chosen, benesim_table(plant, result, minerals, gpt)


def modsim_side(ours: pd.DataFrame) -> pd.DataFrame | None:
    """MODSIM's stream table from an upload or the example, the blank form and the agreement limit."""
    with section("MODSIM results", ":material/upload_file:"):
        source = st.segmented_control("MODSIM table", [UPLOAD, EXAMPLE], key=key("source"), required=True,
                                      help="Your CSV of MODSIM's stream values, or the example (BeneSim's own "
                                           "results rounded to 4 significant figures).")
        st.download_button("Download blank form", modsim_form(ours), "modsim_streams.csv", "text/csv",
                           key=key("form"), icon=":material/download:",
                           help="BeneSim's stream names and columns with empty values to fill in from MODSIM.")
        st.number_input("Agreement limit (%)", 0.1, 100.0, step=0.5, key=key("limit"), format="%.1f",
                        help="Values within this % of MODSIM's count as agreeing (engineering judgement - "
                             "adjustable).")
        if source == EXAMPLE:
            return rounded(ours)
        upload = st.file_uploader("MODSIM stream table (CSV)", type="csv", key=key("upload"),
                                  help='A column "Stream" and BeneSim\'s column names; see Download blank form.')
        return read_modsim(upload) if upload is not None else None


def mapping_editor(ours: pd.DataFrame, theirs: pd.DataFrame) -> dict[str, str]:
    """BeneSim stream -> MODSIM stream, matched by name and editable."""
    matched = match_streams(ours[STREAM], theirs[STREAM])
    start = pd.DataFrame({"BeneSim stream": ours[STREAM], MODSIM_STREAM: [matched.get(n) for n in ours[STREAM]]})
    table = st.data_editor(start, hide_index=True, width="stretch", key=key("mapping"), column_config={
        "BeneSim stream": st.column_config.TextColumn("BeneSim stream", disabled=True),
        MODSIM_STREAM: st.column_config.SelectboxColumn(MODSIM_STREAM, options=list(theirs[STREAM]),
                                                        help="The MODSIM stream with the same flow; empty to skip.")})
    return {b: m for b, m in zip(table["BeneSim stream"], table[MODSIM_STREAM]) if isinstance(m, str) and m}


def charts(table: pd.DataFrame) -> list[dict[str, Any]]:
    """Parity chart of the solids (log axes) and the solids difference (%) of each stream."""
    solids = table[(table[QUANTITY] == SOLIDS) & (table[MODSIM] > 0) & (table[BENESIM] > 0)]
    if solids.empty:
        empty_state(":material/scatter_plot:", "No solids to chart", f'Give MODSIM\'s "{SOLIDS}" to chart them.')
        return []
    low, high = float(solids[[MODSIM, BENESIM]].min().min()), float(solids[[MODSIM, BENESIM]].max().max())
    fig, parity = line_chart(solids[MODSIM], {
        "Equal values": {"x": [low, high], "y": [low, high], "role": "feed"},
        "Streams": {"y": solids[BENESIM], "role": "product1", "markers": True}},
        f"MODSIM {SOLIDS.lower()}", f"BeneSim {SOLIDS.lower()}", log_x=True, log_y=True,
        title="BeneSim against MODSIM: solids of each stream")
    show_chart(fig, parity, key=key("chart_parity"))
    fig, bars = bar_chart(list(solids[STREAM]), list(solids[DIFFERENCE_PCT]), "Solids difference of each stream",
                          "Stream", "Difference from MODSIM (%)")
    show_chart(fig, bars, key=key("chart_bars"))
    return [parity, bars]


def equations(summary: dict[str, Any], limit: float) -> list[dict]:
    """The difference definitions with this comparison's numbers."""
    return [{"label": "Difference of one value", "latex": r"\Delta = x_{BeneSim} - x_{MODSIM}", "values": {}},
            {"label": "Difference in % of MODSIM's value",
             "latex": r"\Delta_{\%} = 100\,\frac{x_{BeneSim} - x_{MODSIM}}{x_{MODSIM}}",
             "values": {"Values compared": summary["values"], "Mean |Δ%|": (summary["mean_abs_pct"], "%"),
                        "Largest |Δ%|": (summary["max_abs_pct"], "%"), "Agreement limit": (limit, "%"),
                        "Within the limit": (summary["within_pct"], "%")}}]


def show_results(template_key: str, ours: pd.DataFrame, theirs: pd.DataFrame | None, seconds: float) -> None:
    """Cards, tabs, actions and footer of the comparison."""
    if theirs is None:
        empty_state(":material/compare_arrows:", "No MODSIM table yet",
                    "Download the blank form, fill in MODSIM's stream values and upload it, or choose Example.")
        return
    limit = float(st.session_state[key("limit")])
    cards = st.container()  # the cards sit above the tabs; the matching is edited in the Table tab
    tabs = result_tabs()
    with tabs.table:
        st.markdown("**Matched streams**")
        mapping = mapping_editor(ours, theirs)
    table = compare(ours, theirs, mapping)
    summary = agreement(table, limit)
    with cards:
        summary_cards(summary, limit, len(ours))
    with tabs.charts:
        drawn = charts(table)
    with tabs.table:
        st.markdown("**Every value compared**")
        shown = table.assign(**{QUANTITY: table[QUANTITY].map(unit_symbol)})
        st.dataframe(fmt_table(shown, {DIFFERENCE_PCT: "percent"}), hide_index=True, width="stretch")
        unmatched = [n for n in ours[STREAM] if n not in mapping]
        if unmatched:
            st.caption("Not compared: " + ", ".join(unmatched) + ".")
    tab_texts(tabs, summary, limit)
    actions(template_key, ours, theirs, table, summary, limit, drawn, seconds)


def summary_cards(summary: dict[str, Any], limit: float, streams: int) -> None:
    """The five result cards."""
    kpi_row([Kpi("Streams compared", f"{summary['streams']} of {streams}", help="BeneSim streams matched to a "
                 "MODSIM stream with at least one value."),
             Kpi("Values compared", summary["values"], help="Values MODSIM gives for the matched streams."),
             Kpi("Mean difference", summary["mean_abs_pct"], "%", help="Mean of |BeneSim - MODSIM| in % of MODSIM."),
             Kpi("Largest difference", summary["max_abs_pct"], "%", help=summary["worst"] or "No value compared."),
             Kpi("Within the limit", summary["within_pct"], "%",
                 help=f"Values within {limit:g} % of MODSIM's (both 0 counts as within).")], key=PAGE)


def tab_texts(tabs: ResultTabs, summary: dict[str, Any], limit: float) -> None:
    """The Equations, Model notes and Book check tabs."""
    with tabs.equations:
        show_equations(equations(summary, limit))
    with tabs.notes:
        st.markdown(NOTES)
    with tabs.check:
        empty_state(":material/fact_check:", "No book check",
                    "This page compares two programs, not a model with King's printed results.")


def actions(template_key: str, ours: pd.DataFrame, theirs: pd.DataFrame, table: pd.DataFrame,
            summary: dict[str, Any], limit: float, drawn: list[dict[str, Any]], seconds: float) -> None:
    """Add to report, Save case, Download Excel and the status footer."""
    source = st.session_state[key("source")]
    inputs = [("Plant", TEMPLATES[template_key].title, ""), ("MODSIM table", source, ""),
              ("Agreement limit", limit, "%")]
    results = [("Streams compared", summary["streams"], ""), ("Values compared", summary["values"], ""),
               ("Mean difference", summary["mean_abs_pct"], "%"), ("Largest difference", summary["max_abs_pct"], "%"),
               ("Largest difference at", summary["worst"], ""), ("Within the limit", summary["within_pct"], "%")]
    sheets = {"Comparison": table, "BeneSim streams": ours, "MODSIM streams": theirs}
    page_actions(PAGE, TITLE, KING_REF, inputs, results, tables=sheets, charts=drawn, check_ids=[],
                 equations=equations(summary, limit), sheets=sheets, purpose=PURPOSE)
    status_footer("Stream-by-stream comparison", KING_REF, seconds, f"{summary['values']} values compared")


page_header(TITLE, PURPOSE, KING_REF, "Evidence", ":material/compare_arrows:")
st.session_state.setdefault(key("source"), UPLOAD)
st.session_state.setdefault(key("limit"), 5.0)
settings_box, results_column = settings_panel()
with settings_box:
    example_button(key("example"), {key("plant"): "attock_placer", key("source"): EXAMPLE, key("limit"): 5.0},
                   label="Load example")
    start = time.perf_counter()
    try:
        plant_key, benesim = benesim_side()
        modsim = modsim_side(benesim)
    except ValueError as exc:
        plant_key, benesim, modsim = None, None, None
        with results_column:
            show_error(exc)
with results_column:
    if benesim is not None:
        try:
            show_results(plant_key, benesim, modsim, time.perf_counter() - start)
        except ValueError as exc:
            show_error(exc)
