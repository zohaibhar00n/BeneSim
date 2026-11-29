"""Liberation: the beta liberation spectrum of a feed (King Sec. 3.1) and the Andrews-Mika
diagram of the progeny of one parent particle (King Sec. 3.4)."""

import time
from typing import Any, NamedTuple

import numpy as np
import pandas as pd
import streamlit as st

from models.liberation import (CLASS_GRADES, EXAMPLE_3_1_TRUE_MEAN, EXAMPLE_3_2, GRADE_EDGES, Progeny,
                               am_boundaries, beta_classes, beta_cumulative, beta_parameters, class_labels,
                               cumulative_from_classes, fractional_liberation, liberated_feed, load_table_3_1,
                               mean_from_classes, mean_grade, mean_simpson, progeny)
from models.stream import Stream
from ui.charts import bar_chart, line_chart, show_chart
from ui.equations import show_equations, values_table
from ui.flowsheet_builder import example_feed
from ui.format import fmt, fmt_pct, fmt_table, unit_symbol
from ui.inputs import LIBERATED_FEED, store_feed, stored_streams
from ui.layout import (Kpi, check_panel, example_badge, example_button, kpi_row, page_actions, page_header, result_tabs,
                       section, settings_panel, show_error, status_footer)
from ui.state import page_key

PAGE = "liberation"
TITLE = "Liberation"
PURPOSE = "Liberation spectrum of a feed and the grades of the progeny of a parent particle"
KING_REF = "King Ch. 3, Eq. 3.1-3.41"
SPECTRUM_REF, AM_REF = "King Sec. 3.1, Eq. 3.1-3.13", "King Sec. 3.4, Eq. 3.32-3.41"
TOOLS = {"spectrum": "Liberation spectrum", "andrews_mika": "Andrews-Mika diagram"}
SOURCES = {"beta": "Beta distribution", "table": "King Table 3.1"}
MEANS = {"midpoints": "Class midpoints (Eq. 3.12)", "simpson": "Simpson's rule (Eq. 3.13)",
         "typed": "Typed value"}
TABLE = st.cache_data(load_table_3_1, show_spinner=False)()["fraction"].to_numpy()
LABELS = class_labels()
EXAMPLE_SIZES = "Example feed (King Table 2.1)"
CURVE_POINTS = 201
REGION_POINTS = 200
# Starting values; the beta inputs are those of the Prompt 18 test (gM 0.25, sd 0.1) with
# the liberated fractions of Table 3.1. Mineral and gangue: galena (King Ex. 9.2) and
# gangue 2.65 t/m3, as in data/minerals.csv.
DEFAULTS: dict[str, Any] = {
    "tool": "spectrum", "source": "beta", "l0": 0.2, "l1": 0.1, "g_mean": 0.25, "sd": 0.1,
    "mean_method": "midpoints", "mean_typed": EXAMPLE_3_1_TRUE_MEAN, "mineral": "galena", "rho_m": 7.5,
    "rho_g": 2.65, "sizes": EXAMPLE_SIZES, "dp1": EXAMPLE_3_2["dp1_um"], "g1": EXAMPLE_3_2["g1"],
    "d_lib": EXAMPLE_3_2["d_lib_um"], "delta0": EXAMPLE_3_2["delta0"], "x": EXAMPLE_3_2["x"],
    "s": EXAMPLE_3_2["s"], "lam": EXAMPLE_3_2["lam"], "dp": 53.0, "as_in_example": False,
}
# Load book example: Table 3.1 with its true mean 0.275 (Example 3.1) and Example 3.2 at 53 um.
EXAMPLE = {"source": "table", "mean_method": "typed", "mean_typed": EXAMPLE_3_1_TRUE_MEAN,
           "dp1": EXAMPLE_3_2["dp1_um"], "g1": EXAMPLE_3_2["g1"], "d_lib": EXAMPLE_3_2["d_lib_um"],
           "delta0": EXAMPLE_3_2["delta0"], "x": EXAMPLE_3_2["x"], "s": EXAMPLE_3_2["s"],
           "lam": EXAMPLE_3_2["lam"], "dp": 53.0, "as_in_example": True}

SPECTRUM_TEX = {
    "beta": r"p(g) = (1 - L_0 - L_1)\,\frac{g^{a-1}(1 - g)^{b-1}}{B(a, b)}, \quad 0 < g < 1",
    "params": r"\gamma = \frac{g_M - g_M^2 - \sigma^2}{\sigma^2}, \quad a = g_M\gamma, \quad b = (1 - g_M)\gamma",
    "cumulative": r"P(g) = L_0 + (1 - L_0 - L_1)\,I_g(a, b)",
    "mean": r"\bar g = L_1 + (1 - L_0 - L_1)\,g_M",
    "liberation": r"\text{mineral: } \frac{L_1}{\bar g}, \qquad \text{gangue: } \frac{L_0}{1 - \bar g}",
    "midpoints": r"\bar g = \sum_{k=1}^{12} p_k\,g_k",
    "simpson": r"\bar g = \int_0^1 (1 - P(g))\,dg \approx \frac{h}{3}\left[(1 - P_0) + 4(1 - P_{0.1})"
               r" + 2(1 - P_{0.2}) + \dots + (1 - P_{1})\right]",
}
AM_TEX = {
    "delta": r"\delta = \min\left(\delta_0\left(\frac{D_{lib}}{d_{p1}}\right)^{x}, 3\right)",
    "asymmetry": r"\delta_u = \delta\sqrt{s}, \qquad \delta_l = \delta/\sqrt{s}",
    "parent_fine": r"g_u = g_1\left(\frac{d_{p1}}{d_p}\right)^{\delta_u}, \quad"
                   r" 1 - g_l = (1 - g_1)\left(\frac{d_{p1}}{d_p}\right)^{\delta_l}",
    "progeny_coarse": r"g_u = g_1\left(\frac{d_{p1}}{d_p}\right)^{0.2}, \quad"
                      r" 1 - g_l = (1 - g_1)\left(\frac{d_{p1}}{d_p}\right)^{0.2}",
    "progeny_fine": r"g_u = \max\left[g_1\left(\frac{d_{p1}}{d_p}\right)^{0.2},"
                    r" g_1\left(\frac{D_{lib}}{d_p}\right)^{\delta_u}\right], \quad 1 - g_l = \max\left[(1 - g_1)"
                    r"\left(\frac{d_{p1}}{d_p}\right)^{0.2}, (1 - g_1)\left(\frac{D_{lib}}{d_p}\right)^{\delta_l}\right]",
    "chi": r"\chi = \frac{g - g_l}{g_u - g_l} \sim \text{beta}(a, b)",
    "gamma": r"f(d_p) = \frac{1}{1 + (d_p/D_{lib})^{\lambda}}, \qquad \gamma = (d_p/D_{lib})^{\lambda}",
    "ab_default": r"a = \chi_1\gamma, \quad b = (1 - \chi_1)\gamma, \quad \chi_1 = \frac{g_1 - g_l}{g_u - g_l}",
    "ab_example": r"a = g_1\gamma, \quad b = (1 - g_1)\gamma",
    "liberated": r"L_0 = I(\chi(0); a, b), \quad L_1 = 1 - I(\chi(1); a, b), \quad"
                 r" g_M = \frac{g_1 - L_1}{1 - L_0 - L_1}, \quad a_M = g_M\gamma, \quad b_M = (1 - g_M)\gamma",
}
NOTES = """
- **Grade:** the volume fraction of the valuable mineral in a particle; g = 0 is liberated
  gangue and g = 1 is liberated mineral. A distribution is kept in 12 grade classes: g = 0,
  0-0.1, ..., 0.9-1.0 and g = 1.
- **Beta liberation distribution (King Sec. 3.1, Eq. 3.1-3.13):** the locked particles
  (0 < g < 1) follow a beta distribution with parameters a and b, from their mean gM and
  variance (which must be below gM(1 − gM)); L0 is the liberated gangue and L1 the liberated
  mineral. The cumulative distribution uses the regularised incomplete beta function.
  Fractional liberation of the mineral = L1/ḡ, of the gangue = L0/(1 − ḡ).
- **Mean grade of a 12-class table:** from the class midpoints (Eq. 3.12) or by Simpson's
  rule on the cumulative distribution at g = 0, 0.1, ..., 1.0 (Eq. 3.13). For King Table 3.1
  these give 0.285 and 0.281; the true mean is 0.275.
- **Andrews-Mika diagram (King Sec. 3.4, Eq. 3.32-3.41):** the upper and lower grades gu and
  gl that progeny of size dp can have from a parent of size dp1 and grade g1 (the attainable
  region). Inside it, χ = (g − gl)/(gu − gl) has a beta distribution with γ = (dp/Dlib)^λ.
  BeneSim's default a = χ1γ, b = (1 − χ1)γ keeps the mean progeny grade equal to the parent
  grade, as the book's text requires; "a and b as in Example 3.2" uses a = g1γ, b = (1 − g1)γ
  (the two agree when g1 = 0.5). When gu > 1 or gl < 0, liberated progeny L0 and L1 appear and
  the locked progeny are a beta distribution on g with aM = gMγ, bM = (1 − gM)γ.
- **Limits:** the progeny size must be below the parent size; settings that give a mean
  grade gM of the locked progeny outside 0 to 1 have no valid distribution.
- **Use as feed:** the 12 grade classes become particle types (grades 0, 0.05, ..., 0.95, 1)
  with density gρM + (1 − g)ρG, and every size class of the feed gets the same grade
  distribution, taken as mass fractions.
- **Book example:** King Table 3.1 (Example 3.1) and the parent of Example 3.2 (3394 µm,
  grade 0.504, Dlib 200 µm) at a progeny size of 53 µm. The book prints δ = 0.243 although
  Eq. 3.32 gives 0.485; gu and gl are the same with either value.
"""


def key(name: str) -> str:
    """Widget key on this page."""
    return page_key(PAGE, name)


def value(name: str) -> Any:
    """A setting from the session."""
    return st.session_state[key(name)]


class Spectrum(NamedTuple):
    """A liberation spectrum: 12 class fractions, the mean grade used for the liberation, the
    liberated fractions and, for a beta distribution, (a, b)."""

    fractions: np.ndarray
    mean: float
    l0: float
    l1: float
    ab: tuple[float, float] | None


# ---- settings ----------------------------------------------------------------------------------


def start_session() -> None:
    """Put the starting values into the session once and keep the hidden inputs."""
    for name, start in DEFAULTS.items():
        st.session_state.setdefault(key(name), start)
        st.session_state[key(name)] = st.session_state[key(name)]


def spectrum_settings() -> None:
    """Feed (beta distribution or Table 3.1), mean grade and the particles for Use as feed."""
    with section("Feed", ":material/input:"):
        source = st.segmented_control("Distribution", list(SOURCES), format_func=SOURCES.get, required=True,
                                      key=key("source"), help="A beta distribution with liberated ends "
                                                              "(King Eq. 3.1), or the 12 classes of King Table 3.1.")
        if source == "beta":
            st.number_input("Liberated gangue L0 (-)", 0.0, 0.99, step=0.01, format="%.4f", key=key("l0"),
                            help="Mass fraction of the particles with grade 0.")
            st.number_input("Liberated mineral L1 (-)", 0.0, 0.99, step=0.01, format="%.4f", key=key("l1"),
                            help="Mass fraction of the particles with grade 1.")
            st.number_input("Interior mean grade gM (-)", 0.01, 0.99, step=0.01, format="%.4f", key=key("g_mean"),
                            help="Mean grade of the locked particles, gM = a/(a + b).")
            st.number_input("Interior standard deviation (-)", 0.001, 0.499, step=0.01, format="%.4f",
                            key=key("sd"), help="Spread of the locked grades; its square must be below gM(1 − gM).")
        else:
            st.caption("The 12 grade classes of King Table 3.1 (Example 3.1); the Table tab lists them.")
    if source == "table":
        with section("Model", ":material/tune:"):
            method = st.selectbox("Mean grade for the liberation", list(MEANS), format_func=MEANS.get,
                                  key=key("mean_method"), help="Mean of the 12 classes, or a value you know, "
                                                               "e.g. the true mean 0.275 of Example 3.1.")
            if method == "typed":
                st.number_input("Mean grade (-)", 0.001, 0.999, step=0.001, format="%.4f", key=key("mean_typed"),
                                help="Mean grade of the feed, used for the fractional liberation.")
    feed_settings()


def feed_settings() -> None:
    """Mineral, densities and size distribution of the grade-class feed."""
    with section("Particles for Use as feed", ":material/grain:"):
        st.text_input("Valuable mineral", key=key("mineral"), help="Its name labels the assay, e.g. galena_pct.")
        st.number_input(unit_symbol("Mineral density ρM (t/m3)"), 1.0, 25.0, step=0.05, format="%.3f",
                        key=key("rho_m"), help="Density of the valuable mineral (galena 7.5 t/m³).")
        st.number_input(unit_symbol("Gangue density ρG (t/m3)"), 1.0, 25.0, step=0.05, format="%.3f",
                        key=key("rho_g"), help="Density of the gangue (2.65 t/m³ for quartz-like gangue).")
        options = [EXAMPLE_SIZES, *stored_streams()]
        if value("sizes") not in options:
            st.session_state[key("sizes")] = EXAMPLE_SIZES
        st.selectbox("Size distribution and flow from", options, key=key("sizes"),
                     help="Every size class of this feed gets the same grade distribution; its solids and "
                          "% solids are kept.")


def am_settings() -> None:
    """Parent particle, ore texture, progeny size and the a, b form."""
    with section("Feed", ":material/input:"):
        st.number_input(unit_symbol("Parent size dp1 (um)"), 1.0, 1.0e6, step=100.0, format="%.1f", key=key("dp1"),
                        help="Size of the parent particle that breaks.")
        st.number_input("Parent grade g1 (-)", 0.001, 0.999, step=0.01, format="%.4f", key=key("g1"),
                        help="Volume fraction of mineral in the parent particle.")
    with section("Ore texture", ":material/texture:"):
        st.number_input(unit_symbol("Liberation size Dlib (um)"), 0.1, 1.0e5, step=10.0, format="%.1f",
                        key=key("d_lib"), help="Size of the mineral grains in the ore texture.")
        st.number_input("Constant δ0 (-)", 0.01, 10.0, step=0.1, format="%.3f", key=key("delta0"),
                        help="δ = min(δ0 (Dlib/dp1)^x, 3) (King Eq. 3.32); 2 by default.")
        st.number_input("Power x (-)", 0.0, 3.0, step=0.1, format="%.3f", key=key("x"),
                        help="Power of Dlib/dp1 in King Eq. 3.32; 0.5 by default.")
        st.number_input("Asymmetry s (-)", 0.05, 20.0, step=0.1, format="%.3f", key=key("s"),
                        help="δu = δ√s and δl = δ/√s (King Eq. 3.33); 1 is symmetric.")
        st.number_input("Power λ (-)", 0.05, 10.0, step=0.1, format="%.3f", key=key("lam"),
                        help="γ = (dp/Dlib)^λ (King Eq. 3.38-3.40); 1 by default.")
    with section("Operating conditions", ":material/settings:"):
        st.number_input(unit_symbol("Progeny size dp (um)"), 0.1, 1.0e6, step=10.0, format="%.1f", key=key("dp"),
                        help="Size of the progeny whose grades are shown; below the parent size.")
    with section("Model", ":material/tune:"):
        st.toggle("a and b as in Example 3.2", key=key("as_in_example"),
                  help="a = g1γ, b = (1 − g1)γ as the book's example; off: a = χ1γ, b = (1 − χ1)γ, so the "
                       "mean progeny grade equals the parent grade.")


# ---- liberation spectrum ------------------------------------------------------------------------


def spectrum() -> Spectrum:
    """The spectrum of the settings: a beta distribution or Table 3.1 with the chosen mean."""
    if value("source") == "beta":
        l0, l1, g_mean = float(value("l0")), float(value("l1")), float(value("g_mean"))
        a, b = beta_parameters(g_mean, float(value("sd")) ** 2)
        return Spectrum(beta_classes(l0, l1, a, b), mean_grade(l0, l1, g_mean), l0, l1, (a, b))
    means = {"midpoints": mean_from_classes(TABLE), "simpson": mean_simpson(TABLE),
             "typed": float(value("mean_typed"))}
    return Spectrum(TABLE, means[value("mean_method")], float(TABLE[0]), float(TABLE[-1]), None)


def histogram_chart(fractions: np.ndarray, title: str, name: str) -> dict:
    """The 12-class grade distribution as bars (mass %)."""
    fig, data = bar_chart(LABELS, {"Mass in the grade class": {"y": 100.0 * fractions, "role": "product1"}},
                          title=title, x_title="Grade class (-)", y_title="Mass (%)")
    show_chart(fig, data, key=key(f"chart_{name}"))
    return data


def cumulative_chart(spec: Spectrum) -> dict:
    """The cumulative distribution P(g) at the class boundaries, with the beta curve (Eq. 3.9)."""
    series: dict[str, Any] = {"12 grade classes": {"x": GRADE_EDGES, "y": 100.0 * cumulative_from_classes(spec.fractions),
                                                    "role": "feed", "markers": True}}
    if spec.ab:
        grades = np.linspace(0.0, 1.0, CURVE_POINTS)
        series["Beta distribution (Eq. 3.9)"] = {"x": grades, "role": "product1",
                                                 "y": 100.0 * beta_cumulative(grades, spec.l0, spec.l1, *spec.ab)}
    fig, data = line_chart(GRADE_EDGES, series, "Grade (-)", "Cumulative mass below the grade (%)",
                           title="Cumulative liberation distribution")
    show_chart(fig, data, key=key("chart_cumulative"))
    st.caption("P(1) = 1 − L1: the liberated mineral is the step up to 100 % at g = 1.")
    return data


def class_table(fractions: np.ndarray) -> pd.DataFrame:
    """One row per grade class: limits, representative grade, mass % and cumulative %."""
    low = np.array([0.0, *GRADE_EDGES[:-1], 1.0])
    high = np.array([0.0, *GRADE_EDGES[1:], 1.0])
    return pd.DataFrame({"Grade class": LABELS, "Grade from (-)": low, "Grade to (-)": high,
                         "Representative grade (-)": CLASS_GRADES, "Mass (%)": 100.0 * fractions,
                         "Cumulative (%)": 100.0 * np.cumsum(fractions)})


def spectrum_results_rows(spec: Spectrum) -> list[tuple]:
    """Mean grades, liberation and liberated fractions."""
    mineral, gangue = fractional_liberation(spec.l0, spec.l1, spec.mean)
    rows = [("Mean grade used", spec.mean, ""), ("Mean grade, class midpoints (Eq. 3.12)",
                                                  mean_from_classes(spec.fractions), ""),
            ("Mean grade, Simpson's rule (Eq. 3.13)", mean_simpson(spec.fractions), ""),
            ("Fractional liberation of the mineral", mineral, ""), ("Fractional liberation of the gangue", gangue, ""),
            ("Liberated gangue L0", spec.l0, ""), ("Liberated mineral L1", spec.l1, "")]
    if spec.ab:
        rows += [("Beta parameter a", spec.ab[0], ""), ("Beta parameter b", spec.ab[1], "")]
    return rows


def spectrum_inputs() -> list[tuple]:
    """The spectrum settings, for the report and Excel."""
    if value("source") == "beta":
        rows = [("Distribution", SOURCES["beta"], ""), ("Liberated gangue L0", value("l0"), ""),
                ("Liberated mineral L1", value("l1"), ""), ("Interior mean grade gM", value("g_mean"), ""),
                ("Interior standard deviation", value("sd"), "")]
    else:
        rows = [("Distribution", SOURCES["table"], ""), ("Mean grade from", MEANS[value("mean_method")], "")]
    return rows + [("Valuable mineral", value("mineral"), ""), ("Mineral density", value("rho_m"), "t/m3"),
                   ("Gangue density", value("rho_g"), "t/m3")]


def spectrum_equations(spec: Spectrum) -> list[dict]:
    """The equations of the spectrum with their numbers."""
    mineral, gangue = fractional_liberation(spec.l0, spec.l1, spec.mean)
    items = []
    if spec.ab:
        items += [{"label": "Beta liberation distribution (King Eq. 3.1)", "latex": SPECTRUM_TEX["beta"],
                   "values": {"L0": spec.l0, "L1": spec.l1}},
                  {"label": "Beta parameters from mean and variance (King Eq. 3.3, 3.5-3.8)",
                   "latex": SPECTRUM_TEX["params"], "values": {"a": spec.ab[0], "b": spec.ab[1]}},
                  {"label": "Cumulative distribution (King Eq. 3.9)", "latex": SPECTRUM_TEX["cumulative"]},
                  {"label": "Mean grade (King Eq. 3.11)", "latex": SPECTRUM_TEX["mean"], "values": {"ḡ": spec.mean}}]
    items += [{"label": "Fractional liberation (King Eq. 3.11)", "latex": SPECTRUM_TEX["liberation"],
               "values": {"Mineral": mineral, "Gangue": gangue}},
              {"label": "Mean grade from the class midpoints (King Eq. 3.12)", "latex": SPECTRUM_TEX["midpoints"],
               "values": {"ḡ": mean_from_classes(spec.fractions)}},
              {"label": "Mean grade by Simpson's rule, h = 0.1 (King Eq. 3.13)", "latex": SPECTRUM_TEX["simpson"],
               "values": {"ḡ": mean_simpson(spec.fractions)}}]
    return items


def grade_feed() -> Stream:
    """The grade-class Stream of the settings, on the chosen size distribution and flow."""
    chosen = value("sizes")
    base = example_feed() if chosen == EXAMPLE_SIZES else stored_streams()[chosen]
    return liberated_feed(base.grid, base.fractions, spectrum().fractions, float(value("rho_m")),
                          float(value("rho_g")), value("mineral"), base.solids_tph, base.percent_solids)


def use_as_feed() -> None:
    """Button callback: store the grade-class feed for the other tools and the flowsheet builder."""
    try:
        store_feed(grade_feed(), LIBERATED_FEED)
    except ValueError as exc:
        st.toast(unit_symbol(str(exc)), icon=":material/error:")


def spectrum_results() -> None:
    """Cards, tabs, Use as feed, actions and footer of the liberation spectrum."""
    start = time.perf_counter()
    try:
        spec = spectrum()
        mineral, gangue = fractional_liberation(spec.l0, spec.l1, spec.mean)
    except ValueError as exc:
        show_error(exc)
        return
    kpi_row([
        Kpi("Mean grade", spec.mean, help="Volume fraction of mineral in the feed, as used for the liberation."),
        Kpi("Liberation of mineral", fmt_pct(mineral), help="L1/ḡ: share of the mineral in liberated particles."),
        Kpi("Liberation of gangue", fmt_pct(gangue), help="L0/(1 − ḡ): share of the gangue in liberated particles."),
        Kpi("Locked particles", fmt_pct(1.0 - spec.l0 - spec.l1), help="1 − L0 − L1: particles with 0 < g < 1."),
    ])
    example_badge(key("example"), ["EX-3.1"])
    tabs = result_tabs()
    with tabs.charts:
        charts = [histogram_chart(spec.fractions, "Liberation spectrum: mass in each grade class", "spectrum"),
                  cumulative_chart(spec)]
    tables = {"Grade classes": class_table(spec.fractions)}
    steps = spectrum_equations(spec)
    results = spectrum_results_rows(spec)
    with tabs.table:
        show_tables(results, tables)
    with tabs.equations:
        show_equations(steps)
    with tabs.notes:
        st.markdown(unit_symbol(NOTES))
    with tabs.check:
        check_panel(["EX-3.1"])
    st.button("Use as feed", key=key("use_feed"), icon=":material/output:", on_click=use_as_feed,
              help="Keep a feed of the 12 grade classes so other tools and the flowsheet builder (Liberated "
                   "feed) can use it.")
    page_actions(PAGE, TITLE, SPECTRUM_REF, spectrum_inputs(), results, tables=tables, charts=charts,
                 check_ids=["EX-3.1"], equations=steps, sheets=tables, purpose=PURPOSE)
    status_footer("Beta liberation distribution", SPECTRUM_REF, time.perf_counter() - start)


# ---- Andrews-Mika diagram ------------------------------------------------------------------------


def am_args() -> dict[str, float]:
    """The parent and texture settings as arguments of models/liberation.py."""
    return {"dp1_um": float(value("dp1")), "g1": float(value("g1")), "d_lib_um": float(value("d_lib")),
            "delta0": float(value("delta0")), "x": float(value("x")), "s": float(value("s"))}


def region_sizes(args: dict[str, float], dp: float) -> np.ndarray:
    """Progeny sizes (um) from a tenth of the smaller of dp and Dlib up to the parent size."""
    return np.geomspace(min(dp, args["d_lib_um"], args["dp1_um"]) / 10.0, args["dp1_um"], REGION_POINTS)


def boundaries(args: dict[str, float], sizes: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """gu and gl at each size, held between 0 and 1 for the chart."""
    pairs = np.array([am_boundaries(float(d), **args) for d in sizes])
    return np.minimum(pairs[:, 0], 1.0), np.maximum(pairs[:, 1], 0.0)


def region_chart(args: dict[str, float], p: Progeny) -> dict:
    """The attainable region: gu and gl against progeny size on a log axis, with the parent,
    the liberation size and the chosen progeny size."""
    sizes = region_sizes(args, p.dp_um)
    upper, lower = boundaries(args, sizes)
    series = {
        "Upper grade gu": {"y": upper, "role": "product1"},
        "Lower grade gl": {"y": lower, "role": "product2"},
        "Parent particle": {"x": [args["dp1_um"]], "y": [args["g1"]], "role": "feed", "markers": True},
        "Liberation size": {"x": [args["d_lib_um"]] * 2, "y": [0.0, 1.0], "role": "extra", "dash": True},
        "Progeny size": {"x": [p.dp_um] * 2, "y": [min(p.gu, 1.0), max(p.gl, 0.0)], "role": "product3",
                         "markers": True},
    }
    fig, data = line_chart(sizes, series, "Progeny size (um)", "Grade (-)", log_x=True,
                           title="Andrews-Mika diagram: grades the progeny can have")
    show_chart(fig, data, key=key("chart_region"))
    st.caption("The boundaries are drawn between 0 and 1; where gu > 1 or gl < 0, liberated progeny appear.")
    return data


def boundary_table(args: dict[str, float], dp: float) -> pd.DataFrame:
    """gu and gl (not held to 0 to 1) at sizes a root-2 step apart from the parent size down."""
    smallest = region_sizes(args, dp)[0]
    count = int(np.floor(2.0 * np.log2(args["dp1_um"] / smallest))) + 1
    sizes = args["dp1_um"] / np.sqrt(2.0) ** np.arange(count)
    pairs = np.array([am_boundaries(float(d), **args) for d in sizes])
    return pd.DataFrame({"Progeny size (um)": sizes, "Upper grade gu (-)": pairs[:, 0],
                         "Lower grade gl (-)": pairs[:, 1]})


def am_results_rows(p: Progeny) -> list[tuple]:
    """The progeny parameters, for the table, the report and Excel."""
    s = float(value("s"))
    rows = [("Progeny size", p.dp_um, "um"), ("Upper grade gu", p.gu, ""), ("Lower grade gl", p.gl, ""),
            ("delta", p.delta, ""), ("delta_u", p.delta * np.sqrt(s), ""), ("delta_l", p.delta / np.sqrt(s), ""),
            ("f(dp)", p.f, ""), ("gamma", p.gam, ""), ("Beta parameter a", p.a, ""), ("Beta parameter b", p.b, ""),
            ("Liberated gangue L0", p.l0, ""), ("Liberated mineral L1", p.l1, ""),
            ("Mean grade of the locked progeny gM", p.g_mean, ""), ("Mean progeny grade", p.mean_grade, "")]
    if p.a_m is not None and p.b_m is not None:
        rows += [("Beta parameter aM", p.a_m, ""), ("Beta parameter bM", p.b_m, "")]
    return rows


def am_inputs() -> list[tuple]:
    """The Andrews-Mika settings, for the report and Excel."""
    return [("Parent size dp1", value("dp1"), "um"), ("Parent grade g1", value("g1"), ""),
            ("Liberation size Dlib", value("d_lib"), "um"), ("delta0", value("delta0"), ""), ("x", value("x"), ""),
            ("Asymmetry s", value("s"), ""), ("lambda", value("lam"), ""), ("Progeny size dp", value("dp"), "um"),
            ("a and b", "as in Example 3.2" if value("as_in_example") else "mean grade kept (default)", "")]


def boundary_case(args: dict[str, float], dp: float) -> tuple[str, str]:
    """The case of King Eq. 3.34-3.36 that applies: (label, LaTeX key)."""
    if args["dp1_um"] <= args["d_lib_um"]:
        return "Boundaries, parent finer than the liberation size (King Eq. 3.34)", "parent_fine"
    if dp > args["d_lib_um"]:
        return "Boundaries, progeny coarser than the liberation size (King Eq. 3.34)", "progeny_coarse"
    return "Boundaries, progeny finer than the liberation size (King Eq. 3.35-3.36)", "progeny_fine"


def am_equations(args: dict[str, float], p: Progeny) -> list[dict]:
    """The Andrews-Mika steps with their numbers."""
    label, case = boundary_case(args, p.dp_um)
    ab = "ab_example" if value("as_in_example") else "ab_default"
    items = [{"label": "Power of the boundaries (King Eq. 3.32)", "latex": AM_TEX["delta"], "values": {"δ": p.delta}},
             {"label": "Asymmetry (King Eq. 3.33)", "latex": AM_TEX["asymmetry"], "values": {"s": args["s"]}},
             {"label": label, "latex": AM_TEX[case], "values": {"gu": p.gu, "gl": p.gl}},
             {"label": "Internal structure (King Eq. 3.37)", "latex": AM_TEX["chi"]},
             {"label": "Size dependence (King Eq. 3.38-3.40)", "latex": AM_TEX["gamma"],
              "values": {"f": p.f, "γ": p.gam}},
             {"label": "Beta parameters" + (" as in Example 3.2" if value("as_in_example") else ""),
              "latex": AM_TEX[ab], "values": {"a": p.a, "b": p.b}}]
    if p.liberated:
        items.append({"label": "Liberated progeny (King Eq. 3.41)", "latex": AM_TEX["liberated"],
                      "values": {"L0": p.l0, "L1": p.l1, "gM": p.g_mean, "aM": p.a_m, "bM": p.b_m}})
    return items


def am_cards(p: Progeny) -> None:
    """The five result cards of the Andrews-Mika diagram."""
    kpi_row([
        Kpi("Upper grade gu", p.gu, help="Highest grade of the progeny; above 1 means liberated mineral."),
        Kpi("Lower grade gl", p.gl, help="Lowest grade of the progeny; below 0 means liberated gangue."),
        Kpi("Liberated mineral L1", fmt_pct(p.l1), help="Share of the progeny with grade 1."),
        Kpi("Liberated gangue L0", fmt_pct(p.l0), help="Share of the progeny with grade 0."),
        Kpi("Mean progeny grade", p.mean_grade, help="L1 + (1 − L0 − L1) gM; equal to g1 in the default form."),
    ])
    example_badge(key("example"), ["EX-3.2"])


def am_results() -> None:
    """Cards, tabs, actions and footer of the Andrews-Mika diagram."""
    start = time.perf_counter()
    args = am_args()
    try:
        p = progeny(float(value("dp")), **args, lam=float(value("lam")), as_in_example=bool(value("as_in_example")))
        table = boundary_table(args, p.dp_um)
    except ValueError as exc:
        show_error(exc)
        return
    if abs(p.mean_grade - args["g1"]) > 5e-4:
        st.info(f"With a and b as in Example 3.2 the mean progeny grade ({fmt(p.mean_grade)}) differs from the "
                f"parent grade ({fmt(args['g1'])}); the two agree only when g1 = 0.5.", icon=":material/info:")
    am_cards(p)
    tabs = result_tabs()
    with tabs.charts:
        charts = [region_chart(args, p),
                  histogram_chart(p.classes(), f"Grade distribution of the progeny at {fmt(p.dp_um, 'um')}",
                                  "progeny")]
    tables = {"Progeny grade classes": class_table(p.classes()), "Boundaries by size": table}
    steps = am_equations(args, p)
    results = am_results_rows(p)
    with tabs.table:
        show_tables(results, tables)
    with tabs.equations:
        show_equations(steps)
    with tabs.notes:
        st.markdown(unit_symbol(NOTES))
    with tabs.check:
        check_panel(["EX-3.2"])
    page_actions(PAGE, TITLE, AM_REF, am_inputs(), results, tables=tables, charts=charts, check_ids=["EX-3.2"],
                 equations=steps, sheets=tables, purpose=PURPOSE)
    status_footer("Andrews-Mika diagram with a beta distribution inside", AM_REF, time.perf_counter() - start)


def show_tables(results: list[tuple], tables: dict[str, pd.DataFrame]) -> None:
    """Table tab: the results, then each table."""
    st.markdown("**Results**")
    st.dataframe(values_table({name: (number, u) for name, number, u in results}), hide_index=True,
                 width="content")
    for name, table in tables.items():
        st.markdown(f"**{name}**")
        shown = table.rename(columns=unit_symbol)
        st.dataframe(fmt_table(shown, {c: "percent" for c in shown.columns if "(%" in c}), hide_index=True,
                     width="stretch")


page_header(TITLE, PURPOSE, KING_REF, "Particles", ":material/grain:")
start_session()
tool = st.segmented_control("Tool", list(TOOLS), format_func=TOOLS.get, required=True, key=key("tool"),
                            help="The liberation spectrum of a feed, or the grades of the progeny of one "
                                 "parent particle.")
settings_box, results_column = settings_panel()
with settings_box:
    example_button(key("example"), {key(name): v for name, v in EXAMPLE.items()})
    if tool == "spectrum":
        spectrum_settings()
    else:
        am_settings()
with results_column:
    if tool == "spectrum":
        spectrum_results()
    else:
        am_results()
