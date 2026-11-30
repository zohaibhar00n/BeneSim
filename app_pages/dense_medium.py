"""Dense-medium separation of coal: clean-coal yield and ash at a cut density from the
washability of King Table 10.6 and the partition curves of King Sec. 7.2."""

import time
from typing import Any, NamedTuple

import numpy as np
import pandas as pd
import streamlit as st

from models.dense_medium import (FORMS, composite_washability, cut_point_constants, density_labels,
                                 ideal_partition, imperfection, load_table_10_6, partition, separate,
                                 short_circuit, size_labels, washability_curves)
from ui import motion
from ui.charts import bar_chart, dense_medium_animation, line_chart, show_chart
from ui.equations import show_equations, values_table
from ui.format import fmt, fmt_fixed, fmt_pct, fmt_table, unit_symbol
from ui.layout import (Kpi, check_panel, example_badge, example_button, kpi_row, page_actions, page_header,
                       result_tabs, section, settings_panel, show_error, status_footer)
from ui.state import page_key

PAGE = "dense_medium"
TITLE = "Dense-medium separation"
PURPOSE = "Clean-coal yield and ash at a cut density"
KING_REF = "King Sec. 2.7 and 7.2, Table 7.1, Table 10.6"
CHECK_IDS = ["T-10.6", "RG-8.1"]
COAL = st.cache_data(load_table_10_6, show_spinner=False)()  # King Table 10.6, read once
WEIGHTS = COAL.sizes["weight_pct"].to_numpy()
SG_REP = COAL.densities["sg_rep"].to_numpy()
ASH = COAL.densities["ash_pct"].to_numpy()
SIZE_NAMES = size_labels(COAL.sizes)
DENSITY_NAMES = density_labels(COAL.densities)
SHARP_MODES = {"ic": "Imperfection Ic", "epm": "EPM"}
SEPARATORS = list(cut_point_constants())
WHAT_IF_CUTS = np.round(np.linspace(1.30, 1.90, 61), 2)  # t/m3
ANIMATION_CUTS = WHAT_IF_CUTS[::5]  # animated chart: 1.30 to 1.90 t/m3 in steps of 0.05
CHART_DENSITIES = np.linspace(1.2, 2.6, 281)  # t/m3, the axis of the partition chart
DATA_RANGE = (float(COAL.densities["sg_float"].min()), float(COAL.densities["sg_sink"].max()))
# King Table 10.6 coal, cut 1.50, Ic 0.02, form 3, no short circuits (Prompt 9). The EPM
# (0.03 t/m3) is the same sharpness as Ic 0.02 at 1.50.
EXAMPLE = {"rho50": 1.50, "sharp_mode": "ic", "ic": 0.02, "epm": 0.03, "form": 3, "n": 2.0,
           "alpha": 0.0, "beta": 0.0, "size_effect": False, "separator": "dense-medium cyclone"}

FORM_TEX = {
    1: r"R_c = G\left(\lambda(1 - x)\right), \qquad \lambda = \frac{0.674}{I_c}",
    2: r"R_c = 1 - G\left(\lambda \ln x\right), \qquad \lambda = \frac{0.674}{\sinh^{-1} I_c}",
    3: r"R_c = \frac{1}{1 + \exp\left(\lambda(x - 1)\right)}, \qquad \lambda = \frac{1.099}{I_c}",
    4: r"R_c = \frac{1}{1 + x^{\lambda}}, \qquad \lambda = \frac{1.099}{\sinh^{-1} I_c}",
    5: r"R_c = \exp\left(-0.693\,x^{\lambda}\right), \qquad 2I_c = 2^{1/\lambda} - 0.415^{1/\lambda}",
    6: r"R_c = 1 - \exp\left(-0.693\,x^{-\lambda}\right), \qquad 2I_c = 2.411^{1/\lambda} - 0.5^{1/\lambda}",
    7: r"R_c = \frac{e^{\lambda} - 1}{e^{\lambda} + e^{\lambda x} - 2}, \qquad"
       r" 2\lambda I_c = \ln\frac{9e^{\lambda} - 6}{e^{\lambda} + 2}",
    8: r"R_c = \frac{1}{2} - \frac{1}{\pi}\arctan\left(\lambda(x - 1)\right), \qquad \lambda = \frac{1.0}{I_c}",
    9: r"R_c = \frac{1}{1 + \exp\left(\lambda(x^n - 1)\right)}, \qquad"
       r" 2I_c = \left(1 + \frac{1.099}{\lambda}\right)^{1/n} - \left(1 - \frac{1.099}{\lambda}\right)^{1/n}",
}
TEX = {
    "composite": r"m_j = \sum_s \frac{w_s}{100}\,m_{js}",
    "floats": r"Y_n = \sum_{j=1}^{n} m_j, \qquad A_n = \frac{\sum_{j=1}^{n} m_j a_j}{Y_n}",
    "ic": r"I_c = \frac{E_{pm}}{\rho_{50}}, \qquad E_{pm} = \frac{\rho_{25} - \rho_{75}}{2}, \qquad"
          r" x = \frac{\rho}{\rho_{50}}",
    "short": r"R = \beta + (1 - \alpha - \beta)\,R_c",
    "size": r"\rho_{50,s} = \rho_{50}\left(a + b\,e^{-c\,d_s/\bar d}\right), \qquad"
            r" \bar d = \frac{\sum_s w_s d_s}{\sum_s w_s}",
    "products": r"Y = \sum_{j,s} \frac{w_s}{100}\,m_{js}\,R_{js}, \qquad A = \frac{\sum_{j,s} \frac{w_s}{100}"
                r"\,m_{js}\,R_{js}\,a_j}{Y}",
    "efficiency": r"\eta_o = 100\,\frac{Y}{Y_{\text{washability}}(A)}",
}
NOTES = """
- **Washability (King Sec. 2.7):** a washability table lists density fractions with their
  mass % and ash %. Cumulative floats up to fraction n: yield = sum of the mass of fractions
  1 to n, ash = sum(mass × ash)/yield. Cumulative sinks: the same from the heavy end. The
  composite of a size-by-size table gives density fraction j the mass % sum over sizes s of
  (size weight × washability of j in s). The washability yield at an ash comes from linear
  interpolation between the cumulative floats points.
- **Partition curves (King Sec. 7.2, Table 7.1):** Rc is the fraction of a density class
  that goes to the **floats** (the clean coal), at x = ρ/ρ50 with ρ the representative
  density of the fraction. The sharpness λ follows from the imperfection Ic = EPM/ρ50
  (Eq. 7.8), EPM = (ρ25 − ρ75)/2. Nine forms are offered; forms 5, 6, 7 and 9 solve their
  relation for λ. Forms 5 and 6 use ln 2 where the table prints 0.693, so that every form
  gives Rc = 0.5 at x = 1.
- **Short circuits (Eq. 7.6):** R = β + (1 − α − β)·Rc; α of every density class goes to
  the sinks regardless and β to the floats (both 0 by default).
- **Cut point by size (Gottfried-Jacobsen, Eq. 7.53-7.54):** ρ50 of size class s = target
  ρ50 × (a + b·exp(−c·ds/d̄)), with d̄ the mass-weighted mean of the representative sizes of
  the feed and a, b, c from King Table 7.5.
- **Organic efficiency:** 100 × actual clean-coal yield / washability yield at the same ash.
  The ideal yield and ash are those of a perfect cut at the same density (an ideal step at
  ρ50).
- **Limits:** the result rests on the density fractions of the table; the separation inside
  a density fraction is judged at its representative density only.
- **Book example:** the raw coal of King Table 10.6 (7 size fractions, 10 density fractions)
  cut at 1.50 with Ic 0.02 and form 3 (logistic), no short circuits.
"""


def key(name: str) -> str:
    """Widget key on this page."""
    return page_key(PAGE, name)


class Inputs(NamedTuple):
    """The settings: cut density (t/m3), sharpness, curve form, short circuits (fractions) and
    the separator of the cut point by size (None when the size effect is off)."""

    rho50: float
    sharp_mode: str
    ic_given: float
    epm: float
    form: int
    n: float
    alpha: float
    beta: float
    separator: str | None

    def ic(self) -> float:
        """The imperfection Ic: as given, or from the EPM (King Eq. 7.8)."""
        return self.ic_given if self.sharp_mode == "ic" else imperfection(self.epm, self.rho50)

    def run(self, rho50: float | None = None) -> dict[str, Any]:
        """The separation of the Table 10.6 coal at these settings (or at another cut density)."""
        cut = rho50 or self.rho50
        ic = self.ic_given if self.sharp_mode == "ic" else imperfection(self.epm, cut)
        return separate(COAL.washability, WEIGHTS, COAL.rep_sizes_mm, SG_REP, ASH, cut, ic, self.form,
                        self.alpha, self.beta, self.separator, self.n)


def read_inputs() -> Inputs:
    """The settings, read from the session (the hidden inputs keep their values)."""
    s = {name: st.session_state[key(name)] for name in EXAMPLE}
    return Inputs(float(s["rho50"]), s["sharp_mode"], float(s["ic"]), float(s["epm"]), int(s["form"]),
                  float(s["n"]), float(s["alpha"]) / 100.0, float(s["beta"]) / 100.0,
                  s["separator"] if s["size_effect"] else None)


def model_settings() -> None:
    """Curve form, sharpness (Ic or EPM) and short circuits."""
    with section("Model", ":material/tune:"):
        form = st.selectbox("Partition curve form (King Table 7.1)", list(FORMS), key=key("form"),
                            format_func=lambda f: f"{f} - {FORMS[f]}",
                            help="Shape of the partition curve Rc(x), x = ρ/ρ50.")
        if form == 9:
            st.number_input("Power n of form 9 (-)", 0.1, 10.0, step=0.1, format="%.2f", key=key("n"),
                            help="The power of x in form 9; 2 by default.")
        mode = st.segmented_control("Sharpness given as", list(SHARP_MODES), format_func=SHARP_MODES.get,
                                    required=True, key=key("sharp_mode"),
                                    help="The imperfection Ic, or the EPM; Ic = EPM/ρ50 (King Eq. 7.8).")
        if mode == "ic":
            st.number_input("Imperfection Ic (-)", 0.0001, 0.5, step=0.001, format="%.4f", key=key("ic"),
                            help="Ic = EPM/ρ50; a smaller Ic is a sharper separation.")
        else:
            st.number_input(unit_symbol("EPM (t/m3)"), 0.0001, 0.5, step=0.001, format="%.4f",
                            key=key("epm"), help="Ecart probable moyen, EPM = (ρ25 − ρ75)/2.")
        st.number_input("Short circuit to sinks α (%)", 0.0, 50.0, step=0.5, format="%.2f", key=key("alpha"),
                        help="Share of every density class sent to the sinks regardless of density "
                             "(King Eq. 7.6).")
        st.number_input("Short circuit to floats β (%)", 0.0, 50.0, step=0.5, format="%.2f", key=key("beta"),
                        help="Share of every density class sent to the floats regardless of density "
                             "(King Eq. 7.6).")


def settings() -> Inputs:
    """The settings panel: book example, feed, equipment, operating conditions and model."""
    for name, value in EXAMPLE.items():
        st.session_state.setdefault(key(name), value)
        st.session_state[key(name)] = st.session_state[key(name)]  # keep hidden inputs
    example_button(key("example"), {key(name): value for name, value in EXAMPLE.items()})
    with section("Feed", ":material/input:"):
        st.caption("Raw coal of King Table 10.6: 7 size fractions and 10 density fractions with "
                   "their ash. The Table tab lists them.")
    with section("Equipment", ":material/layers:"):
        on = st.toggle("Cut density changes with size", key=key("size_effect"),
                       help="Gottfried-Jacobsen cut point by size (King Eq. 7.53-7.54).")
        st.selectbox("Separator (King Table 7.5)", SEPARATORS, key=key("separator"), disabled=not on,
                     help="Sets a, b and c of the cut point by size.")
    with section("Operating conditions", ":material/settings:"):
        st.number_input(unit_symbol("Cut density ρ50 (t/m3)"), 1.20, 2.50, step=0.01, format="%.3f",
                        key=key("rho50"), help="Density with equal chances of floats and sinks; with the "
                                               "size effect on, the target cut density.")
    model_settings()
    return read_inputs()


def partition_curve(inp: Inputs, r: dict[str, Any]) -> dict:
    """Chart 1: the partition curve to floats against density, with the ideal step and the
    share of each density fraction that went to the floats."""
    rc = short_circuit(partition(CHART_DENSITIES / inp.rho50, inp.form, inp.ic(), inp.n), inp.alpha, inp.beta)
    series = {
        "Partition curve": {"y": 100.0 * rc, "role": "product1"},
        "Ideal step": {"y": 100.0 * ideal_partition(CHART_DENSITIES / inp.rho50), "role": "feed", "dash": True},
        "Density fractions": {"x": SG_REP, "y": r["by_density"]["to_floats_pct"], "role": "extra",
                              "markers": True},
    }
    fig, data = line_chart(CHART_DENSITIES, series, "Density (t/m3)", "Partition to floats (%)",
                           title="Partition curve: share of each density that goes to the floats")
    show_chart(fig, data, key=key("chart_partition"))
    if inp.separator:
        st.caption("The curve is drawn at the target cut density; each size class has its own cut "
                   "density (Table tab). The points are the share of each whole density fraction.")
    return data


def washability_chart(curves: pd.DataFrame, r: dict[str, Any]) -> dict:
    """Chart 2: cumulative floats and sinks yield against ash, with this separation and the
    ideal cut marked."""
    series = {
        "Cumulative floats": {"y": curves["floats_yield"], "role": "product1"},
        "Cumulative sinks": {"x": curves["sinks_ash"], "y": curves["sinks_yield"], "role": "product2"},
        "This separation": {"x": [r["floats_ash"]], "y": [r["floats_yield"]], "role": "extra", "markers": True},
        "Ideal cut": {"x": [r["ideal_ash"]], "y": [r["ideal_yield"]], "role": "product3", "markers": True},
    }
    fig, data = line_chart(curves["floats_ash"], series, "Ash (%)", "Cumulative yield (%)",
                           title="Washability: cumulative floats and sinks")
    show_chart(fig, data, key=key("chart_washability"))
    return data


def what_if(inp: Inputs) -> pd.DataFrame:
    """Clean-coal yield and ash and reject ash for cut densities from 1.30 to 1.90."""
    rows = []
    for cut in WHAT_IF_CUTS:
        r = inp.run(float(cut))
        rows.append({"Cut density (t/m3)": cut, "Clean-coal yield (%)": r["floats_yield"],
                     "Clean-coal ash (%)": r["floats_ash"], "Reject ash (%)": r["sinks_ash"]})
    return pd.DataFrame(rows)


def what_if_charts(inp: Inputs, r: dict[str, Any], table: pd.DataFrame) -> list[dict]:
    """Charts 3 and 4: clean-coal yield and ash against the cut density, this cut marked."""
    charts = []
    for name, column, value in (("yield", "Clean-coal yield (%)", r["floats_yield"]),
                                ("ash", "Clean-coal ash (%)", r["floats_ash"])):
        series = {f"Clean-coal {name}": {"y": table[column], "role": "product1"},
                  "This cut": {"x": [inp.rho50], "y": [value], "role": "extra", "markers": True}}
        fig, data = line_chart(table.iloc[:, 0], series, table.columns[0], column,
                               title=f"What if: clean-coal {name} against cut density")
        show_chart(fig, data, key=key(f"chart_{name}"))
        charts.append(data)
    return charts


def cut_animation(curves: pd.DataFrame, table: pd.DataFrame) -> None:
    """Animated chart: the clean coal (ash, yield) of the what-if runs at cut densities 1.30 to 1.90
    t/m3 moving along the cumulative floats curve."""
    rows = table[table["Cut density (t/m3)"].isin(ANIMATION_CUTS)]
    points = list(zip(rows["Cut density (t/m3)"], rows["Clean-coal ash (%)"], rows["Clean-coal yield (%)"]))
    fig, data = dense_medium_animation(curves, points)
    show_chart(fig, data, key=key("chart_animation"))
    st.caption("Press Play: each frame is the separation of this coal at a higher cut density.")


def size_chart(r: dict[str, Any]) -> dict:
    """Chart 5: clean-coal yield of each size fraction."""
    fig, data = bar_chart(SIZE_NAMES, {"Clean-coal yield": {"y": r["by_size"]["floats_yield"],
                                                            "role": "product1"}},
                          title="Clean-coal yield by size fraction", x_title="Size fraction",
                          y_title="Yield (% of the size fraction)")
    show_chart(fig, data, key=key("chart_sizes"))
    return data


def density_table(r: dict[str, Any]) -> pd.DataFrame:
    """One row per density fraction: feed %, % to floats, floats and sinks mass."""
    d = r["by_density"]
    return pd.DataFrame({"Density fraction (t/m3)": DENSITY_NAMES, "Representative density (t/m3)": SG_REP,
                         "Ash (%)": ASH, "Feed (%)": d["feed_pct"], "To floats (%)": d["to_floats_pct"],
                         "Floats (% of feed)": d["floats_pct"], "Sinks (% of feed)": d["sinks_pct"]})


def size_table(r: dict[str, Any]) -> pd.DataFrame:
    """One row per size fraction: feed, cut density, yield and the ash of feed and products."""
    s = r["by_size"]
    return pd.DataFrame({"Size fraction": SIZE_NAMES, "Representative size (mm)": COAL.rep_sizes_mm,
                         "Feed (%)": s["feed_pct"], "Cut density (t/m3)": s["rho50"], "Feed ash (%)": s["feed_ash"],
                         "Clean-coal yield (%)": s["floats_yield"], "Clean-coal ash (%)": s["floats_ash"],
                         "Reject ash (%)": s["sinks_ash"]})


def washability_table(curves: pd.DataFrame) -> pd.DataFrame:
    """The composite washability of the feed with its cumulative floats and sinks."""
    return pd.DataFrame({"Density fraction (t/m3)": DENSITY_NAMES, "Mass (%)": curves["mass_pct"],
                         "Ash (%)": curves["ash_pct"], "Floats yield (%)": curves["floats_yield"],
                         "Floats ash (%)": curves["floats_ash"], "Sinks yield (%)": curves["sinks_yield"],
                         "Sinks ash (%)": curves["sinks_ash"]})


def result_rows(inp: Inputs, r: dict[str, Any]) -> list[tuple]:
    """The separation's results, for the table, the report and Excel."""
    rows = [("Clean-coal yield", r["floats_yield"], "%"), ("Clean-coal ash", r["floats_ash"], "%"),
            ("Reject yield", r["sinks_yield"], "%"), ("Reject ash", r["sinks_ash"], "%"),
            ("Ideal yield", r["ideal_yield"], "%"), ("Ideal ash", r["ideal_ash"], "%"),
            ("Organic efficiency", r["organic_efficiency"], "%"), ("Imperfection Ic", inp.ic(), ""),
            ("Sharpness lambda", r["lam"], "")]
    if inp.separator:
        rows.append(("Mean size d_mean", r["d_mean"], "mm"))
    return rows


def input_rows(inp: Inputs) -> list[tuple]:
    """The settings, for the report and Excel."""
    rows = [("Feed", "King Table 10.6 raw coal", ""), ("Cut density rho50", inp.rho50, "t/m3"),
            ("Partition curve form", f"{inp.form} - {FORMS[inp.form]}", "")]
    if inp.form == 9:
        rows.append(("Power n of form 9", inp.n, ""))
    rows.append(("Imperfection Ic", inp.ic(), "") if inp.sharp_mode == "ic" else ("EPM", inp.epm, "t/m3"))
    rows += [("Short circuit to sinks alpha", 100.0 * inp.alpha, "%"),
             ("Short circuit to floats beta", 100.0 * inp.beta, "%"),
             ("Cut point by size", inp.separator or "off", "")]
    return rows


def equations(inp: Inputs, curves: pd.DataFrame, r: dict[str, Any]) -> list[dict]:
    """Each step of the calculation with its numbers."""
    items = [
        {"label": "Composite washability of the feed (King Sec. 2.7)", "latex": TEX["composite"],
         "values": {"Whole-coal ash": (curves["floats_ash"].iloc[-1], "%")}},
        {"label": "Cumulative floats (King Sec. 2.7)", "latex": TEX["floats"],
         "values": {"Floats yield at the last fraction": (curves["floats_yield"].iloc[-1], "%")}},
        {"label": "Imperfection (King Eq. 7.8)", "latex": TEX["ic"],
         "values": {"ρ50": (inp.rho50, "t/m3"), "Ic": inp.ic(),
                    **({"EPM": (inp.epm, "t/m3")} if inp.sharp_mode == "epm" else {})}},
        {"label": f"Partition to floats, form {inp.form}: {FORMS[inp.form]} (King Table 7.1)",
         "latex": FORM_TEX[inp.form], "values": {"λ": r["lam"], **({"n": inp.n} if inp.form == 9 else {})}},
        {"label": "Short circuits (King Eq. 7.6)", "latex": TEX["short"],
         "values": {"α": inp.alpha, "β": inp.beta}},
    ]
    if inp.separator:
        a, b, c = cut_point_constants()[inp.separator]
        items.append({"label": f"Cut point by size, {inp.separator} (King Eq. 7.53-7.54, Table 7.5)",
                      "latex": TEX["size"], "values": {"a": a, "b": b, "c": c, "d̄": (r["d_mean"], "mm")}})
    items += [
        {"label": "Clean coal", "latex": TEX["products"],
         "values": {"Y": (r["floats_yield"], "%"), "A": (r["floats_ash"], "%")}},
        {"label": "Organic efficiency", "latex": TEX["efficiency"],
         "values": {"ηo": (r["organic_efficiency"], "%")}},
    ]
    return items


def cards(r: dict[str, Any]) -> None:
    """The five result cards."""
    kpi_row([
        Kpi("Clean-coal yield", fmt_pct(r["floats_yield"] / 100.0), help="Floats, % of the feed."),
        Kpi("Clean-coal ash", fmt_pct(r["floats_ash"] / 100.0), help="Ash of the floats."),
        Kpi("Reject ash", fmt_pct(r["sinks_ash"] / 100.0), help="Ash of the sinks."),
        Kpi("Ideal yield / ash", f"{fmt_fixed(r['ideal_yield'], 1)} / {fmt_pct(r['ideal_ash'] / 100.0)}",
            help="A perfect cut at the same density: yield / ash."),
        Kpi("Organic efficiency", fmt_pct(r["organic_efficiency"] / 100.0),
            help="100 × actual yield / washability yield at the same ash."),
    ])
    example_badge(key("example"), ["RG-8.1"])


def show_tables(inp: Inputs, r: dict[str, Any], tables: dict[str, pd.DataFrame]) -> None:
    """Table tab: the results, then each table."""
    st.markdown("**Results**")
    st.dataframe(values_table({name: (value, u) for name, value, u in result_rows(inp, r)}),
                 hide_index=True, width="content")
    for name, table in tables.items():
        shown = table.rename(columns=unit_symbol)
        st.markdown(f"**{name}**")
        st.dataframe(fmt_table(shown, {c: "percent" for c in shown.columns if "(%" in c}),
                     hide_index=True, width="stretch")


def validity_warning(inp: Inputs) -> None:
    """A warning when the cut density lies outside the density limits of Table 10.6."""
    low, high = DATA_RANGE
    if not low <= inp.rho50 <= high:
        st.warning(unit_symbol(f"The cut density lies outside the density limits of the washability data "
                               f"({fmt(low)} to {fmt(high, 't/m3')}), so the result rests on the lightest or "
                               "heaviest fraction alone."), icon=":material/warning:")


def show_results(inp: Inputs) -> None:
    """Cards, the five tabs, the actions and the footer."""
    start = time.perf_counter()
    try:
        r = inp.run()
        cuts = what_if(inp)
    except ValueError as exc:
        show_error(exc)
        return
    curves = washability_curves(composite_washability(WEIGHTS, COAL.washability), ASH)
    validity_warning(inp)
    cards(r)
    tabs = result_tabs()
    with tabs.charts:
        charts = [partition_curve(inp, r), washability_chart(curves, r), *what_if_charts(inp, r, cuts),
                  size_chart(r)]
        if motion.enabled():
            cut_animation(curves, cuts)
    tables = {"Density fractions": density_table(r), "Size fractions": size_table(r),
              "Washability of the feed": washability_table(curves), "What if cut density": cuts}
    steps = equations(inp, curves, r)
    with tabs.table:
        show_tables(inp, r, tables)
    with tabs.equations:
        show_equations(steps)
    with tabs.notes:
        st.markdown(NOTES)
    with tabs.check:
        check_panel(CHECK_IDS)
    seconds = time.perf_counter() - start
    page_actions(PAGE, TITLE, KING_REF, input_rows(inp), result_rows(inp, r), tables=tables, charts=charts,
                 check_ids=CHECK_IDS, equations=steps, sheets=tables, purpose=PURPOSE)
    status_footer(f"{FORMS[inp.form]} partition curve (form {inp.form})", KING_REF, seconds,
                  f"cut point by size: {inp.separator}" if inp.separator else "")


page_header(TITLE, PURPOSE, KING_REF, "Separation", ":material/layers:")
settings_box, results_column = settings_panel()
with settings_box:
    inputs = settings()
with results_column:
    show_results(inputs)
