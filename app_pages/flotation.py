"""Flotation: the rate constant of a batch test, and the recovery and grade of a bank of
perfectly mixed cells (King Sec. 9.8)."""

import time
from typing import Any, NamedTuple

import numpy as np
import pandas as pd
import streamlit as st

from models.flotation import BatchFit, Mineral, batch_recovery, fit_batch, flotation_bank, size_factor
from ui import motion
from ui.charts import flotation_animation, line_chart, show_chart
from ui.equations import show_equations, values_table
from ui.format import fmt, fmt_pct, fmt_table, unit_symbol
from ui.layout import (Kpi, check_panel, example_badge, example_button, kpi_row, page_actions, page_header,
                       result_tabs, section, settings_panel, show_error, status_footer)
from ui.state import page_key, sent_froth_gamma

PAGE = "flotation"
TITLE = "Flotation"
PURPOSE = "Recovery and grade from batch tests and banks of cells"
KING_REF = "King Sec. 9.8, Eq. 9.113-9.131"
TOOLS = {"batch": "Batch test", "bank": "Bank of cells"}
CHECK_IDS = {"batch": [], "bank": ["RG-9.1"]}
RESIDENCE = {"tailing": "Tailing flow", "feed": "Feed flow"}
GAMMA_LOW = 0.01  # smallest froth transmission of the input
WHAT_IF_CELLS = np.arange(1, 13)
CHART_SIZES = np.geomspace(1.0, 200.0, 241)  # um, the axis of the size-factor chart
TABLES = ("batch", "minerals")  # the two data editors

# Columns of the two editable tables (plain unit names; the editor shows symbols).
TIME, RECOVERY = "Time (min)", "Recovery (%)"
NAME, FEED, DENSITY, ASSAY = "Mineral", "Feed (%)", "Density (t/m3)", "Assay (% metal)"
FAST, FAST_K, SLOW, SLOW_K = "Fast fraction (-)", "Fast k (1/min)", "Slow fraction (-)", "Slow k (1/min)"
NUMBERS = [FEED, DENSITY, ASSAY, FAST, FAST_K, SLOW, SLOW_K]

# Batch example: data made with Rinf 0.9 and K 0.8 1/min (Prompt 10).
EXAMPLE_BATCH = pd.DataFrame({TIME: [0.5, 1.0, 2.0, 4.0, 8.0, 16.0],
                              RECOVERY: [29.671, 49.560, 71.829, 86.331, 89.850, 90.000]})
# Bank example: the reference case of Prompt 10; its rate constants are illustrative.
EXAMPLE_MINERALS = pd.DataFrame({NAME: ["chalcopyrite", "gangue"], FEED: [3.0, 97.0], DENSITY: [4.2, 2.65],
                                 ASSAY: [34.63, 0.0], FAST: [0.70, 0.06], FAST_K: [1.5, 0.15],
                                 SLOW: [0.20, 0.0], SLOW_K: [0.3, 0.0]})
EXAMPLE = {"tool": "bank", "feed_tph": 100.0, "solids": 30.0, "cells": 6, "volume": 20.0, "gamma": 1.0,
           "conc_solids": 35.0, "residence": "tailing", "dpm": 14.97, "dpmax": 92.0}

TEX = {
    "batch": r"R(t) = R_\infty\left(1 - e^{-Kt}\right)",
    "cell": r"T_{ij} = \frac{F_{ij}}{1 + \gamma k_{ij}\tau}, \qquad C_{ij} = F_{ij} - T_{ij}",
    "tau": r"\tau = \frac{V}{Q_T}, \qquad Q_T = \frac{1}{60}\left(\sum_{i,j}\frac{T_{ij}}{\rho_i} + W_T\right)",
    "water": r"W_C = C\,\frac{100 - s}{s}, \qquad W_T = W_F - W_C",
    "grade": r"g = \frac{\sum_i M_i\,a_i}{\sum_i M_i}, \qquad"
             r" \text{recovery} = 100\,\frac{\sum_i C_i a_i}{\sum_i F_i a_i}",
    "size": r"\Phi(d_p) = 2.33\left(\frac{\varepsilon}{d_p^2}\right)^{0.5}\exp\left(-\frac{\varepsilon}{d_p^2}\right)"
            r"\left(1 - \left(\frac{d_p}{d_{p,\max}}\right)^{1.5}\right), \qquad \varepsilon = 0.5\,d_{pm}^2",
}
NOTES = """
- **Batch test (King Sec. 9.8, Eq. 9.113-9.114):** R(t) = R∞(1 − exp(−Kt)). R∞ and K are
  fitted to the measured recoveries by least squares, with 0 < R∞ ≤ 1 and K > 0.
- **Minerals and rate classes:** each mineral has its mass % of the feed solids, its density
  and its metal assay, and floats in rate classes (fraction of the mineral, k). Here a fast
  and a slow class; the rest of the mineral (1 − fast − slow) has k = 0 and does not float.
  The fractions of one mineral add to 1.
- **Perfectly mixed cell (Eq. 9.125 with K = k):** for each mineral and rate class,
  tailing = feed/(1 + γkτ) and concentrate = feed − tailing. γ is the froth transmission
  (1 by default). The Bubbles and froth page computes γ from King's froth model (Sec. 9.7) and
  can send it here.
- **Residence time (Eq. 9.122-9.124):** τ = V/Q_T, V the effective pulp volume of the cell
  and Q_T the tailing pulp flow (m³/min). Q_T depends on τ, so BeneSim iterates from the
  feed flow until Q_T changes by less than 1e-12. The residence time can also be taken from
  the feed flow.
- **Water (Eq. 9.129-9.131):** the concentrate % solids s is set; concentrate water =
  concentrate solids × (100 − s)/s; tailing water = feed water − concentrate water. A
  concentrate set too wet (more water than the feed brings) is an error.
- **Bank:** n cells in series; the tailing of one cell feeds the next and the concentrates
  combine. Grade = Σ(mineral mass × assay)/total mass; mass pull = concentrate solids/feed
  solids.
- **Particle size (Eq. 9.126, 9.128), chart only:** Φ(dp) = 2.33(ε/dp²)^0.5 exp(−ε/dp²)
  (1 − (dp/dp,max)^1.5), ε = 0.5 dpm², with dpm the size of fastest flotation; Φ = 0 above
  dp,max. The example is galena (dpm 14.97 µm, dp,max 92 µm). Φ does not enter the bank.
- **Example:** the reference bank of this project (100 t/h at 30 % solids, 3 % chalcopyrite,
  6 cells of 20 m³). Its rate constants are illustrative, not from the book. The batch
  example is data made with R∞ 0.9 and K 0.8 1/min.
"""


def key(name: str) -> str:
    """Widget key on this page."""
    return page_key(PAGE, name)


def example_values() -> dict[str, Any]:
    """Session values of the example: the settings, both tables and new editor versions."""
    version = st.session_state.get(key("version"), 0) + 1
    return {**{key(name): value for name, value in EXAMPLE.items()}, key("version"): version,
            key("batch_saved"): EXAMPLE_BATCH, key("minerals_saved"): EXAMPLE_MINERALS,
            key("batch_current"): EXAMPLE_BATCH, key("minerals_current"): EXAMPLE_MINERALS}


def start_session() -> None:
    """First run: the example; every run: keep the inputs of the hidden tool."""
    for name, value in EXAMPLE.items():
        st.session_state.setdefault(key(name), value)
        st.session_state[key(name)] = st.session_state[key(name)]
    st.session_state.setdefault(key("version"), 0)
    st.session_state.setdefault(key("batch_saved"), EXAMPLE_BATCH)
    st.session_state.setdefault(key("minerals_saved"), EXAMPLE_MINERALS)
    take_froth_gamma()


def take_froth_gamma() -> None:
    """Put a froth transmission newly sent by the Bubbles and froth page into the γ input."""
    sent = sent_froth_gamma()
    if sent and sent["version"] != st.session_state.get(key("froth_version")):
        st.session_state[key("gamma")] = min(max(sent["gamma"], GAMMA_LOW), 1.0)
        st.session_state[key("froth_version")] = sent["version"]
        st.toast(f"Froth transmission γ {fmt(sent['gamma'])} from the Bubbles and froth page.",
                 icon=":material/bubble_chart:")


def keep_tables() -> None:
    """Tool switch callback: keep the edited tables, as the hidden editor loses its state."""
    for name in TABLES:
        if key(f"{name}_current") in st.session_state:
            st.session_state[key(f"{name}_saved")] = st.session_state[key(f"{name}_current")]
    st.session_state[key("version")] += 1


def table_editor(name: str, columns: dict[str, Any]) -> pd.DataFrame:
    """An editable table that starts from the saved table of this name; returns the edits."""
    table = st.data_editor(st.session_state[key(f"{name}_saved")], num_rows="dynamic", hide_index=True,
                           column_config=columns, width="stretch",
                           key=key(f"{name}_{st.session_state[key('version')]}"))
    st.session_state[key(f"{name}_current")] = table
    return table


def number_column(label: str, help_text: str, low: float = 0.0, high: float | None = None) -> Any:
    """A number column of an editable table, with its unit symbol and limits."""
    return st.column_config.NumberColumn(unit_symbol(label), help=help_text, min_value=low, max_value=high,
                                         format="localized")


# ---- Batch test ------------------------------------------------------------------------


def batch_settings() -> pd.DataFrame:
    """The batch-test settings: the table of time and recovery."""
    with section("Feed", ":material/input:"):
        st.caption("Batch test of the feed: the cumulative recovery of the mineral at each flotation time. "
                   "The example is data made with R∞ 0.9 and K 0.8 1/min.")
        return table_editor("batch", {
            TIME: number_column(TIME, "Flotation time of the batch test (min), above 0."),
            RECOVERY: number_column(RECOVERY, "Cumulative recovery at that time, 0 to 100 %.", high=100.0)})


def batch_points(table: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Times (min) and recoveries (fractions) of the complete rows of the table."""
    rows = table[[TIME, RECOVERY]].apply(pd.to_numeric, errors="coerce").dropna()
    rows = rows.sort_values(TIME)
    return rows[TIME].to_numpy(float), rows[RECOVERY].to_numpy(float) / 100.0


def batch_chart(t: np.ndarray, r: np.ndarray, fit: BatchFit) -> dict:
    """The measured recoveries and the fitted curve against time."""
    times = np.linspace(0.0, 1.05 * t.max(), 201)
    series = {"Fitted curve": {"y": 100.0 * batch_recovery(times, fit.r_inf, fit.k), "role": "product1"},
              "Batch test": {"x": t, "y": 100.0 * r, "role": "feed", "markers": True},
              "Ultimate recovery R∞": {"y": np.full(times.size, 100.0 * fit.r_inf), "role": "product2",
                                       "dash": True}}
    fig, data = line_chart(times, series, "Time (min)", "Recovery (%)",
                           title="Batch test: recovery against flotation time")
    show_chart(fig, data, key=key("chart_batch"))
    return data


def batch_table(t: np.ndarray, r: np.ndarray, fit: BatchFit) -> pd.DataFrame:
    """The data with the fitted recovery and the difference at each time."""
    fitted = batch_recovery(t, fit.r_inf, fit.k)
    return pd.DataFrame({"Time (min)": t, "Measured recovery (%)": 100.0 * r,
                         "Fitted recovery (%)": 100.0 * fitted, "Difference (%)": 100.0 * (r - fitted)})


def batch_rows(fit: BatchFit) -> list[tuple]:
    """The fitted constants, for the table, the report and Excel."""
    return [("Ultimate recovery Rinf", 100.0 * fit.r_inf, "%"), ("Rate constant K", fit.k, "1/min"),
            ("Fit error (RMS)", 100.0 * fit.rmse, "%"), ("R2", fit.r2, "")]


def batch_results(table: pd.DataFrame) -> None:
    """Cards, tabs, actions and footer of the batch test."""
    start = time.perf_counter()
    try:
        t, r = batch_points(table)
        fit = fit_batch(t, r)
    except ValueError as exc:
        show_error(exc)
        return
    kpi_row([Kpi("Ultimate recovery R∞", fmt_pct(fit.r_inf), help="Recovery after a very long time."),
             Kpi("Rate constant K", fit.k, "1/min", help="Flotation rate constant of the batch test."),
             Kpi("Fit error", fmt(100.0 * fit.rmse, "%"),
                 help=f"Root-mean-square difference of the recovery; R² = {fmt(fit.r2)}.")])
    tabs = result_tabs()
    with tabs.charts:
        charts = [batch_chart(t, r, fit)]
    tables = {"Batch test": batch_table(t, r, fit)}
    steps = [{"label": "Batch flotation (King Eq. 9.113-9.114)", "latex": TEX["batch"],
              "values": {"R∞": fit.r_inf, "K": (fit.k, "1/min"), "Points": len(t)}}]
    with tabs.table:
        show_tables(batch_rows(fit), tables)
    with tabs.equations:
        show_equations(steps)
    with tabs.notes:
        st.markdown(NOTES)
    with tabs.check:
        check_panel(CHECK_IDS["batch"])
    inputs = [(f"t = {fmt(ti)} min", 100.0 * ri, "%") for ti, ri in zip(t, r)]
    page_actions(PAGE, f"{TITLE}: batch test", KING_REF, inputs, batch_rows(fit), tables=tables, charts=charts,
                 check_ids=CHECK_IDS["batch"], equations=steps, sheets=tables, purpose=PURPOSE)
    status_footer("First-order batch flotation, least-squares fit", KING_REF, time.perf_counter() - start)


# ---- Bank of cells ---------------------------------------------------------------------


class BankInputs(NamedTuple):
    """The bank settings: minerals, feed (t/h, % solids), cells, volume per cell (m3), froth
    transmission, concentrate % solids, residence basis and the size-chart sizes (um)."""

    minerals: list[Mineral]
    feed_tph: float
    solids: float
    cells: int
    volume: float
    gamma: float
    conc_solids: float
    residence: str
    dpm: float
    dpmax: float

    def run(self, cells: int | None = None, volume: float | None = None) -> dict[str, Any]:
        """The bank at these settings (or with another number of cells and volume per cell)."""
        return flotation_bank(self.feed_tph, self.solids, self.minerals, cells or self.cells,
                              volume or self.volume, self.gamma, self.conc_solids, self.residence)


def read_minerals(table: pd.DataFrame) -> list[Mineral]:
    """The minerals of the table; the rest of each mineral (1 - fast - slow) does not float."""
    minerals = []
    for n, row in enumerate(table.itertuples(index=False), start=1):
        values = dict(zip(table.columns, row))
        if all(pd.isna(values.get(c)) for c in NUMBERS):
            continue
        if any(pd.isna(values.get(c)) for c in NUMBERS):
            raise ValueError(f"Fill in every number in row {n} of the minerals table.")
        name = str(values[NAME]).strip() if not pd.isna(values[NAME]) else f"Mineral {n}"
        fast, slow = float(values[FAST]), float(values[SLOW])
        rest = 1.0 - fast - slow
        if rest < -1e-9:
            raise ValueError(f"The fast and slow fractions of {name} add to more than 1.")
        classes = ((fast, float(values[FAST_K])), (slow, float(values[SLOW_K])), (max(rest, 0.0), 0.0))
        minerals.append(Mineral(name, float(values[FEED]) / 100.0, float(values[DENSITY]),
                                float(values[ASSAY]), classes))
    if not minerals:
        raise ValueError("Give at least one mineral in the minerals table.")
    return minerals


def mineral_columns() -> dict[str, Any]:
    """Column labels, help texts and limits of the minerals table."""
    return {
        NAME: st.column_config.TextColumn(NAME, help="Name of the mineral."),
        FEED: number_column(FEED, "Mass % of the feed solids; the minerals add to 100 %.", high=100.0),
        DENSITY: number_column(DENSITY, "Density of the mineral (t/m³), above 0.", low=0.1, high=25.0),
        ASSAY: number_column(ASSAY, "Metal in the mineral (%), 0 to 100.", high=100.0),
        FAST: number_column(FAST, "Fraction of the mineral in the fast rate class, 0 to 1.", high=1.0),
        FAST_K: number_column(FAST_K, "Rate constant of the fast class (1/min).", high=100.0),
        SLOW: number_column(SLOW, "Fraction of the mineral in the slow rate class, 0 to 1.", high=1.0),
        SLOW_K: number_column(SLOW_K, "Rate constant of the slow class (1/min).", high=100.0),
    }


def bank_feed() -> pd.DataFrame:
    """The Feed section of the bank: minerals, feed rate and % solids."""
    with section("Feed", ":material/input:"):
        st.caption("The rest of each mineral (1 − fast − slow) does not float. Load book example gives "
                   "the reference case of this project: its rate constants are illustrative, not from "
                   "the book.")
        table = table_editor("minerals", mineral_columns())
        st.number_input("Feed rate (t/h)", 0.1, 10000.0, step=10.0, format="%.2f", key=key("feed_tph"),
                        help="Solids fed to the first cell.")
        st.number_input("Feed solids (%)", 1.0, 70.0, step=1.0, format="%.1f", key=key("solids"),
                        help="Solids in the feed pulp, % by mass.")
    return table


def bank_settings() -> tuple[pd.DataFrame, dict[str, Any]]:
    """The bank settings: feed, equipment, operating conditions and model."""
    table = bank_feed()
    with section("Equipment", ":material/view_week:"):
        st.number_input("Number of cells (-)", 1, 50, step=1, key=key("cells"),
                        help="Cells in series; the tailing of one feeds the next.")
        st.number_input(unit_symbol("Effective volume per cell (m3)"), 0.1, 1000.0, step=1.0, format="%.2f",
                        key=key("volume"), help="Pulp volume of each cell, without the froth and the air.")
    with section("Operating conditions", ":material/settings:"):
        st.number_input("Concentrate solids (%)", 1.0, 90.0, step=1.0, format="%.1f", key=key("conc_solids"),
                        help="Solids in the concentrate, % by mass (King Eq. 9.129-9.131).")
        st.number_input("Froth transmission γ (-)", GAMMA_LOW, 1.0, step=0.05, format="%.4g", key=key("gamma"),
                        help="Share of the floated particles that the froth carries to the concentrate; "
                             "1 by default, or sent by the Bubbles and froth page.")
        froth_caption()
    with section("Model", ":material/tune:"):
        st.selectbox("Residence time from the", list(RESIDENCE), format_func=RESIDENCE.get, key=key("residence"),
                     help="τ = V/Q from the tailing pulp flow (King Eq. 9.122-9.124) or from the feed flow.")
        st.number_input(unit_symbol("Size of fastest flotation dpm (um)"), 0.1, 1000.0, step=1.0, format="%.2f",
                        key=key("dpm"), help="For the size-factor chart only (King Eq. 9.126).")
        st.number_input(unit_symbol("Largest floatable size dp,max (um)"), 1.0, 5000.0, step=1.0, format="%.1f",
                        key=key("dpmax"), help="Φ = 0 above this size; for the chart only (King Eq. 9.128).")
    return table, {name: st.session_state[key(name)] for name in EXAMPLE}


def froth_caption() -> None:
    """Say which froth transmission the Bubbles and froth page sent last."""
    sent = sent_froth_gamma()
    if sent:
        st.caption(f"Last γ from the Bubbles and froth page: {fmt(sent['gamma'])} ({sent['source']}).")


def read_bank(table: pd.DataFrame, s: dict[str, Any]) -> BankInputs:
    """The bank settings as model inputs."""
    return BankInputs(read_minerals(table), float(s["feed_tph"]), float(s["solids"]), int(s["cells"]),
                      float(s["volume"]), float(s["gamma"]), float(s["conc_solids"]), s["residence"],
                      float(s["dpm"]), float(s["dpmax"]))


def cumulative_chart(cells: pd.DataFrame) -> dict:
    """Cumulative metal recovery and concentrate grade cell by cell."""
    series = {"Cumulative metal recovery": {"y": cells["cum_recovery_pct"], "role": "product1"},
              "Cumulative concentrate grade": {"y": cells["cum_grade_pct"], "role": "product2"}}
    fig, data = line_chart(cells["cell"], series, "Cell (-)", "Recovery and grade (%)",
                           title="Cumulative recovery and grade along the bank")
    show_chart(fig, data, key=key("chart_cumulative"))
    return data


def bank_animation(cells: pd.DataFrame) -> None:
    """Animated chart: cumulative recovery and grade, one more cell in each frame (2 cells or more)."""
    if len(cells) < 2:
        return
    fig, data = flotation_animation(cells)
    show_chart(fig, data, key=key("chart_animation"))
    st.caption("Press Play: the bank's results cell by cell, from the first cell to the last.")


def grade_recovery_chart(cells: pd.DataFrame) -> dict:
    """Cumulative concentrate grade against cumulative recovery, one point per cell."""
    series = {"Bank, cell by cell": {"y": cells["cum_grade_pct"], "role": "product1"},
              "Cells": {"y": cells["cum_grade_pct"], "role": "extra", "markers": True}}
    fig, data = line_chart(cells["cum_recovery_pct"], series, "Metal recovery (%)", "Concentrate grade (% metal)",
                           title="Grade-recovery curve of the bank")
    show_chart(fig, data, key=key("chart_grade_recovery"))
    return data


def what_if(inp: BankInputs) -> pd.DataFrame:
    """Recovery and grade for 1 to 12 cells with the same total volume."""
    total = inp.cells * inp.volume
    rows = []
    for n in WHAT_IF_CELLS:
        r = inp.run(int(n), total / n)
        rows.append({"Cells (-)": int(n), "Volume per cell (m3)": total / n,
                     "Metal recovery (%)": r["metal_recovery_pct"],
                     "Concentrate grade (% metal)": r["conc_grade_pct"]})
    return pd.DataFrame(rows)


def what_if_charts(inp: BankInputs, r: dict[str, Any], table: pd.DataFrame) -> list[dict]:
    """Recovery and grade against the number of cells at the same total volume."""
    charts = []
    total = fmt(inp.cells * inp.volume, "m3")
    for name, column, value in (("recovery", "Metal recovery (%)", r["metal_recovery_pct"]),
                                ("grade", "Concentrate grade (% metal)", r["conc_grade_pct"])):
        series = {column.split(" (")[0]: {"y": table[column], "role": "product1"},
                  "This bank": {"x": [inp.cells], "y": [value], "role": "extra", "markers": True}}
        fig, data = line_chart(table["Cells (-)"], series, "Number of cells (-)", column,
                               title=f"What if: {name} against number of cells ({total} in total)")
        show_chart(fig, data, key=key(f"chart_what_if_{name}"))
        charts.append(data)
    return charts


def size_chart(inp: BankInputs) -> dict:
    """The size factor Phi against particle size (log axis)."""
    series = {"Size factor Φ": {"y": size_factor(CHART_SIZES, inp.dpm, inp.dpmax), "role": "product1"},
              "Fastest flotation dpm": {"x": [inp.dpm], "y": size_factor([inp.dpm], inp.dpm, inp.dpmax),
                                        "role": "extra", "markers": True}}
    fig, data = line_chart(CHART_SIZES, series, "Particle size (um)", "Size factor Φ (-)", log_x=True,
                           title="Effect of particle size on flotation")
    show_chart(fig, data, key=key("chart_size"))
    return data


CELL_COLUMNS = {"cell": "Cell (-)", "tau_min": "Residence time (min)", "feed_solids_tph": "Feed solids (t/h)",
                "conc_solids_tph": "Concentrate solids (t/h)", "conc_water_tph": "Concentrate water (t/h)",
                "conc_grade_pct": "Concentrate grade (% metal)", "tail_solids_tph": "Tailing solids (t/h)",
                "tail_water_tph": "Tailing water (t/h)", "tail_grade_pct": "Tailing grade (% metal)",
                "cum_recovery_pct": "Cumulative recovery (%)", "cum_grade_pct": "Cumulative grade (% metal)"}


def cell_table(r: dict[str, Any]) -> pd.DataFrame:
    """Flows per cell, with each mineral's concentrate after the concentrate solids."""
    cells = r["cells"]
    per_mineral = {c: f"Concentrate {c[5:-4]} (t/h)" for c in cells.columns if c.startswith("conc_")
                   and c not in CELL_COLUMNS}
    order = [*list(CELL_COLUMNS)[:3], *per_mineral, *list(CELL_COLUMNS)[3:]]
    return cells[order].rename(columns={**CELL_COLUMNS, **per_mineral})


def mineral_table(r: dict[str, Any]) -> pd.DataFrame:
    """Feed, concentrate, tailing and recovery of each mineral."""
    return r["minerals"].rename(columns={"mineral": "Mineral", "feed_tph": "Feed (t/h)",
                                         "conc_tph": "Concentrate (t/h)", "tail_tph": "Tailing (t/h)",
                                         "recovery_pct": "Recovery (%)"})


def bank_rows(r: dict[str, Any]) -> list[tuple]:
    """The bank's results, for the table, the report and Excel."""
    return [("Metal recovery", r["metal_recovery_pct"], "%"), ("Feed grade", r["feed_grade_pct"], "% metal"),
            ("Concentrate grade", r["conc_grade_pct"], "% metal"), ("Tailing grade", r["tail_grade_pct"], "% metal"),
            ("Mass pull", r["mass_pull_pct"], "%"), ("Concentrate solids", r["conc_solids_tph"], "t/h"),
            ("Concentrate water", r["conc_water_tph"], "t/h"), ("Tailing solids", r["tail_solids_tph"], "t/h"),
            ("Tailing water", r["tail_water_tph"], "t/h"), ("Mean residence time", float(r["tau_min"].mean()), "min"),
            ("Total residence time", float(r["tau_min"].sum()), "min"),
            ("Solids balance error", r["solids_balance_error"], "t/h"),
            ("Water balance error", r["water_balance_error"], "t/h")]


def bank_input_rows(inp: BankInputs) -> list[tuple]:
    """The settings, for the report and Excel."""
    rows = [(f"{m.name}: feed, density, assay", f"{fmt(100.0 * m.feed_fraction)} %, {fmt(m.density)} t/m3, "
             f"{fmt(m.assay_pct)} %", "") for m in inp.minerals]
    rows += [(f"{m.name}: rate classes (fraction, k 1/min)",
              ", ".join(f"({fmt(f)}, {fmt(k)})" for f, k in m.classes), "") for m in inp.minerals]
    return rows + [("Feed rate", inp.feed_tph, "t/h"), ("Feed solids", inp.solids, "%"),
                   ("Number of cells", inp.cells, ""), ("Effective volume per cell", inp.volume, "m3"),
                   ("Froth transmission gamma", inp.gamma, ""), ("Concentrate solids", inp.conc_solids, "%"),
                   ("Residence time from the", RESIDENCE[inp.residence].lower(), "")]


def bank_equations(inp: BankInputs, r: dict[str, Any]) -> list[dict]:
    """Each step of the bank calculation with its numbers."""
    return [
        {"label": "Perfectly mixed cell (King Eq. 9.125 with K = k)", "latex": TEX["cell"],
         "values": {"γ": inp.gamma, "Cells": inp.cells}},
        {"label": "Residence time (King Eq. 9.122-9.124)", "latex": TEX["tau"],
         "values": {"V": (inp.volume, "m3"), "τ of cell 1": (float(r["tau_min"][0]), "min"),
                    "τ of the last cell": (float(r["tau_min"][-1]), "min")}},
        {"label": "Water (King Eq. 9.129-9.131)", "latex": TEX["water"],
         "values": {"s": (inp.conc_solids, "%"), "Concentrate water": (r["conc_water_tph"], "t/h")}},
        {"label": "Grade and recovery", "latex": TEX["grade"],
         "values": {"Concentrate grade": (r["conc_grade_pct"], "% metal"),
                    "Metal recovery": (r["metal_recovery_pct"], "%")}},
        {"label": "Effect of particle size (King Eq. 9.126, 9.128)", "latex": TEX["size"],
         "values": {"dpm": (inp.dpm, "um"), "dp,max": (inp.dpmax, "um")}},
    ]


def bank_cards(r: dict[str, Any]) -> None:
    """The five result cards of the bank."""
    kpi_row([
        Kpi("Metal recovery", fmt_pct(r["metal_recovery_pct"] / 100.0), help="Metal in the concentrate, % of the feed."),
        Kpi("Concentrate grade", r["conc_grade_pct"], "% metal", help="Metal assay of the combined concentrate."),
        Kpi("Tailing grade", r["tail_grade_pct"], "% metal", help="Metal assay of the tailing of the last cell."),
        Kpi("Mass pull", fmt_pct(r["mass_pull_pct"] / 100.0), help="Concentrate solids, % of the feed solids."),
        Kpi("Mean residence time", float(r["tau_min"].mean()), "min",
            help=f"Mean of the cells; {fmt(float(r['tau_min'].sum()), 'min')} for the whole bank."),
    ])
    example_badge(key("example"), CHECK_IDS["bank"])


def show_tables(rows: list[tuple], tables: dict[str, pd.DataFrame]) -> None:
    """Table tab: the results, then each table."""
    st.markdown("**Results**")
    st.dataframe(values_table({name: (value, u) for name, value, u in rows}), hide_index=True, width="content")
    for name, table in tables.items():
        shown = table.rename(columns=unit_symbol)
        st.markdown(f"**{name}**")
        percent = {c: "percent" for c in shown.columns if c.endswith("(%)")}
        st.dataframe(fmt_table(shown, {**percent, "Cell (-)": "int", "Cells (-)": "int"}),
                     hide_index=True, width="stretch")


def bank_results(table: pd.DataFrame, settings: dict[str, Any]) -> None:
    """Cards, tabs, actions and footer of the bank of cells."""
    start = time.perf_counter()
    try:
        inp = read_bank(table, settings)
        r = inp.run()
        cells_what_if = what_if(inp)
    except ValueError as exc:
        show_error(exc)
        return
    bank_cards(r)
    tabs = result_tabs()
    with tabs.charts:
        charts = [cumulative_chart(r["cells"]), grade_recovery_chart(r["cells"]),
                  *what_if_charts(inp, r, cells_what_if), size_chart(inp)]
        if motion.enabled():
            bank_animation(r["cells"])
    tables = {"Flows per cell": cell_table(r), "Minerals": mineral_table(r),
              "What if number of cells": cells_what_if}
    steps = bank_equations(inp, r)
    with tabs.table:
        show_tables(bank_rows(r), tables)
    with tabs.equations:
        show_equations(steps)
    with tabs.notes:
        st.markdown(NOTES)
    with tabs.check:
        check_panel(CHECK_IDS["bank"])
    page_actions(PAGE, f"{TITLE}: bank of cells", KING_REF, bank_input_rows(inp), bank_rows(r), tables=tables,
                 charts=charts, check_ids=CHECK_IDS["bank"], equations=steps, sheets=tables, purpose=PURPOSE)
    status_footer("Perfectly mixed cells in series", KING_REF, time.perf_counter() - start,
                  f"residence time from the {RESIDENCE[inp.residence].lower()}")


page_header(TITLE, PURPOSE, KING_REF, "Separation",
            ":material/bubble_chart:")
start_session()
tool = st.segmented_control("Calculation", list(TOOLS), format_func=TOOLS.get, required=True, key=key("tool"),
                            on_change=keep_tables,
                            help="Fit a batch test (King Eq. 9.113-9.114) or simulate a bank of cells.")
settings_box, results_column = settings_panel()
with settings_box:
    example_button(key("example"), example_values())
    if tool == "batch":
        batch_data = batch_settings()
    else:
        bank_data, bank_values = bank_settings()
with results_column:
    if tool == "batch":
        batch_results(batch_data)
    else:
        bank_results(bank_data, bank_values)
