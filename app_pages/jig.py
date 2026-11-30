"""Jig stratification (King Sec. 7.3): the bed of several density components, the velocity
profile of a continuous jig and the light and heavy products at a cut height."""

import time
from typing import Any, NamedTuple

import numpy as np
import pandas as pd
import streamlit as st

from models.jig import (FIG_7_7, H, JigSplit, Stratification, binary_constant, mass_fractions, split, stratify,
                        volume_fractions)
from ui import motion
from ui.charts import bar_chart, jig_animation, line_chart, show_chart
from ui.equations import show_equations, values_table
from ui.format import fmt, fmt_pct, fmt_table, unit_symbol
from ui.layout import (Kpi, check_panel, example_badge, example_button, kpi_row, page_actions, page_header,
                       result_tabs, section, settings_panel, show_error, status_footer)
from ui.state import page_key

PAGE = "jig"
TITLE = "Jig stratification"
PURPOSE = "Stratification of a jig bed by density and its light and heavy products at a cut height"
KING_REF = "King Sec. 7.3, Eq. 7.24-7.51"
CHECK_IDS = ["RG-13.1"]
NAME, DENSITY, FRACTION = "Component", "Density (kg/m3)", "Feed fraction (-)"
BASES = {"volume": "Volume", "mass": "Mass"}
CHART_STEP = 10  # every 10th of the 2001 heights in the charts
# Animated chart: alpha from a poor (0.001) to a very sharp (0.5 m3/kg) stratification, as in the
# help text of the alpha input, in 8 steps.
ANIMATION_ALPHAS = np.geomspace(0.001, 0.5, 8)
TABLE_HEIGHTS = np.linspace(0.0, 1.0, 21)
WHAT_IF_CUTS = np.round(np.linspace(0.0, 1.0, 101), 2)
# Load book example = King Fig. 7.7 values (Prompt 20): batch jig, no velocity profile.
EXAMPLE_TABLE = pd.DataFrame({NAME: ["Heavy", "Light"], DENSITY: list(FIG_7_7["densities"]),
                              FRACTION: list(FIG_7_7["cf"])})
EXAMPLE: dict[str, Any] = {"basis": "volume", "alpha": FIG_7_7["alpha"], "continuous": False, "kappa": 0.5,
                           "cut": FIG_7_7["cut_height"], "delta": FIG_7_7["delta"]}

TEX = {
    "binary": r"C_1(h) = \frac{R\,e^{-ah}}{1 + R\,e^{-ah}}, \qquad R = \frac{e^{a}\left(1 - e^{-aC_{f1}}\right)}"
              r"{e^{aC_{f2}} - 1}, \qquad a = \alpha(\rho_1 - \rho_2)",
    "many": r"\bar\rho(h) = \sum_i C_i\rho_i, \qquad C_i(h) \propto C_{fi}\exp\left(-\alpha\rho_i h"
            r" + \alpha\int_0^h \bar\rho\,du\right)",
    "velocity": r"v(h) = \kappa h + (1 - \kappa)h^2, \qquad \frac{\int_0^1 C_i v\,dh}{\int_0^1 v\,dh} = C_{fi}",
    "yield": r"Y = \frac{0.5\int_{h_s-\delta}^{h_s+\delta}\bar\rho v\,dh + \int_{h_s+\delta}^{1}\bar\rho v\,dh}"
             r"{\int_0^1 \bar\rho v\,dh}",
    "recovery": r"R_i = \frac{0.5\int_{h_s-\delta}^{h_s+\delta}C_i v\,dh + \int_{h_s+\delta}^{1}C_i v\,dh}"
                r"{\int_0^1 C_i v\,dh}",
}
NOTES = """
- **Model (King Sec. 7.3):** the stratification of a jig bed. h is the relative height in the bed
  (0 = bottom, 1 = top), C_i the volume fraction of density component i and α the stratification
  constant (m³/kg; about 0.001 for a poor and 0.5 for a very sharp stratification).
- **Two components (Eq. 7.32-7.34):** C1(h) = R e^(−ah)/(1 + R e^(−ah)) with
  R = e^a (1 − e^(−a Cf1))/(e^(a Cf2) − 1) and a = α(ρ1 − ρ2), ρ1 the heavy component.
- **Many components (Eq. 7.24-7.27, 7.41-7.42), by iteration:** ρ̄(h) = Σ C_i ρ_i; C_i(h) is
  proportional to Cf_i exp(−α ρ_i h + α ∫₀ʰ ρ̄ du), each component scaled so that its integral over h
  equals Cf_i, then the C_i normalised to sum to 1 at every h. The iteration starts from the
  perfectly stratified bed (heaviest at the bottom), damps ρ̄ by half each pass and stops when ρ̄
  changes by less than 1e-10 kg/m³.
- **Continuous jig (Eq. 7.43-7.48):** the integrals are weighted by the velocity profile
  v(h) = κh + (1 − κ)h², so that the flow-weighted mean of C_i equals Cf_i.
- **Split (Eq. 7.49-7.51):** a splitter at height hs with a mixed zone of half-width δ: the bed above
  hs + δ and half of the mixed zone go to the light product. Yield Y (by mass) from ρ̄v, the recovery
  R_i of each component to the light product from C_i v. The mixed zone is cut off at the bottom and
  the top of the bed.
- **Numbers:** 2001 points on h and Simpson's rule.
- **Limits:** King's model is for one particle size: size effects are not modelled.
- **Book example:** King Fig. 7.7 values: 3300 and 2670 kg/m³, heavy Cf 0.8 by volume, α 0.02 m³/kg,
  cut at 0.8 with no velocity profile.
"""


def key(name: str) -> str:
    """Widget key on this page."""
    return page_key(PAGE, name)


class Inputs(NamedTuple):
    """The settings: component names, densities (kg/m3) and feed volume fractions (sum 1), the
    sum of the fractions as typed, alpha (m3/kg), kappa (None = no velocity profile), the cut
    height and the half-width of the mixed zone (relative heights)."""

    names: tuple[str, ...]
    densities: tuple[float, ...]
    cf: tuple[float, ...]
    typed_sum: float
    alpha: float
    kappa: float | None
    cut: float
    delta: float


@st.cache_data(show_spinner=False, max_entries=32)
def stratified(densities: tuple[float, ...], cf: tuple[float, ...], alpha: float,
               kappa: float | None) -> Stratification:
    """The stratified bed (models/jig.py stratify), cached on its inputs."""
    return stratify(densities, cf, alpha, kappa)


def example_values() -> dict[str, Any]:
    """Session values of the example: the settings, the table and a new editor version."""
    version = st.session_state.get(key("version"), 0) + 1
    return {**{key(name): value for name, value in EXAMPLE.items()}, key("version"): version,
            key("components_saved"): EXAMPLE_TABLE}


def start_session() -> None:
    """First run: the example; every run: keep the inputs."""
    for name, value in EXAMPLE.items():
        st.session_state.setdefault(key(name), value)
        st.session_state[key(name)] = st.session_state[key(name)]
    st.session_state.setdefault(key("version"), 0)
    st.session_state.setdefault(key("components_saved"), EXAMPLE_TABLE)


def components_editor() -> pd.DataFrame:
    """The editable components table: name, density and feed fraction."""
    columns = {
        NAME: st.column_config.TextColumn(NAME, help="A short name of the density component."),
        DENSITY: st.column_config.NumberColumn(unit_symbol(DENSITY), min_value=100.0, max_value=25000.0,
                                               step=10.0, format="localized",
                                               help="Density of the component (kg/m³)."),
        FRACTION: st.column_config.NumberColumn(FRACTION, min_value=0.0, max_value=1.0, step=0.01,
                                                format="localized",
                                                help="Share of the feed, by volume or by mass as chosen above; "
                                                     "BeneSim scales the shares to add up to 1."),
    }
    return st.data_editor(st.session_state[key("components_saved")], num_rows="dynamic", hide_index=True,
                          column_config=columns, width="stretch",
                          key=key(f"components_{st.session_state[key('version')]}"))


def read_components(table: pd.DataFrame, basis: str) -> tuple[tuple[str, ...], np.ndarray, np.ndarray, float]:
    """Names, densities (kg/m3), feed volume fractions (sum 1) and the typed sum of the complete
    rows of the table; ValueError for an empty table or names used twice."""
    numbers = table[[DENSITY, FRACTION]].apply(pd.to_numeric, errors="coerce")
    rows = numbers.notna().all(axis=1)
    if not rows.any():
        raise ValueError("Give at least one component with its density (kg/m3) and feed fraction.")
    names = tuple(str(n).strip() if isinstance(n, str) and n.strip() else f"Component {i + 1}"
                  for i, n in enumerate(table.loc[rows, NAME]))
    if len(set(names)) < len(names):
        raise ValueError("Give each component its own name.")
    rho = numbers.loc[rows, DENSITY].to_numpy(float)
    typed = numbers.loc[rows, FRACTION].to_numpy(float)
    if typed.sum() <= 0:
        raise ValueError("At least one feed fraction must be above 0.")
    cf = volume_fractions(typed, rho) if basis == "mass" else typed / typed.sum()
    return names, rho, cf, float(typed.sum())


def settings() -> Inputs:
    """The settings panel: book example, feed, equipment, operating conditions and model."""
    start_session()
    example_button(key("example"), example_values())
    with section("Feed", ":material/input:"):
        basis = st.segmented_control("Feed fractions by", list(BASES), format_func=BASES.get, required=True,
                                     key=key("basis"),
                                     help="Volume fractions Cf, or mass fractions that BeneSim turns into "
                                          "volume fractions with the densities.")
        table = components_editor()
    with section("Equipment", ":material/stacks:"):
        continuous = st.toggle("Continuous jig (velocity profile)", key=key("continuous"),
                               help="Weight the bed by the flow velocity v(h) = κh + (1 − κ)h² (King Eq. 7.43-7.48); "
                                    "off: a batch jig with no velocity profile.")
        st.number_input("Velocity profile constant κ (-)", 0.0, 1.0, step=0.05, format="%.3f", key=key("kappa"),
                        disabled=not continuous, help="Shape of the velocity profile; 1 is a linear profile.")
    with section("Operating conditions", ":material/settings:"):
        st.number_input("Cut height hs (-)", 0.0, 1.0, step=0.01, format="%.3f", key=key("cut"),
                        help="Relative height of the splitter (0 = bottom, 1 = top); the bed above goes to the "
                             "light product.")
        st.number_input("Half-width of the mixed zone δ (-)", 0.0, 0.5, step=0.01, format="%.3f",
                        key=key("delta"), help="Half of the mixed zone around the cut goes to each product.")
    with section("Model", ":material/tune:"):
        st.number_input(unit_symbol("Stratification constant α (m3/kg)"), 0.0001, 1.0, step=0.001,
                        format="%.4f", key=key("alpha"),
                        help="About 0.001 for a poor and 0.5 for a very sharp stratification.")
    s = st.session_state
    names, rho, cf, typed = read_components(table, basis)
    return Inputs(names, tuple(map(float, rho)), tuple(map(float, cf)), typed, float(s[key("alpha")]),
                  float(s[key("kappa")]) if continuous else None, float(s[key("cut")]), float(s[key("delta")]))


def zones(inp: Inputs) -> list[dict]:
    """Shaded zones of the profile chart: the heavy product, the mixed zone and the light product."""
    low, high = max(inp.cut - inp.delta, 0.0), min(inp.cut + inp.delta, 1.0)
    bands = [{"name": "Heavy product", "role": "product2", "x0": 0.0, "x1": low},
             {"name": "Mixed zone", "role": "feed", "x0": low, "x1": high},
             {"name": "Light product", "role": "product1", "x0": high, "x1": 1.0}]
    return [b for b in bands if b["x1"] > b["x0"]]


def profile_chart(inp: Inputs, bed: Stratification) -> dict:
    """Chart 1: the volume fraction of each component against height (King Fig. 7.7-7.8 style)."""
    series = {name: {"y": bed.c[i, ::CHART_STEP]} for i, name in enumerate(inp.names)}
    fig, data = line_chart(H[::CHART_STEP], series, "Relative height in the bed h (-)", "Volume fraction C (-)",
                           title="Stratified bed: volume fraction of each component against height",
                           bands=zones(inp))
    show_chart(fig, data, key=key("chart_profile"))
    return data


def density_chart(bed: Stratification) -> dict:
    """Chart 2: the mean density of the bed against height."""
    fig, data = line_chart(H[::CHART_STEP], {"Mean density": {"y": bed.rho_bar[::CHART_STEP], "role": "feed"}},
                           "Relative height in the bed h (-)", "Mean density (kg/m3)",
                           title="Mean density of the bed against height")
    show_chart(fig, data, key=key("chart_density"))
    return data


def recovery_chart(inp: Inputs, cut: JigSplit) -> dict:
    """Chart 3: each component's recovery to the light and to the heavy product."""
    r = 100.0 * cut.recoveries
    fig, data = bar_chart(list(inp.names), {"To the light product": {"y": r, "role": "product1"},
                                            "To the heavy product": {"y": 100.0 - r, "role": "product2"}},
                          title="Recovery of each component", x_title="Component", y_title="Recovery (%)")
    show_chart(fig, data, key=key("chart_recovery"))
    return data


def alpha_animation(inp: Inputs) -> None:
    """Animated chart on request (8 stratified beds take about half a second the first time): the
    bed profile C_i(h) as alpha rises from poor to very sharp stratification."""
    if not st.toggle("Animate α from poor to sharp stratification", key=key("animate"),
                     help="Eight stratified beds with α from 0.001 to 0.5 m³/kg and these components."):
        return
    try:
        profiles = [(float(alpha), stratified(inp.densities, inp.cf, float(alpha), inp.kappa).c[:, ::CHART_STEP])
                    for alpha in ANIMATION_ALPHAS]
    except ValueError as exc:
        show_error(exc)
        return
    fig, data = jig_animation(inp.names, H[::CHART_STEP], profiles)
    show_chart(fig, data, key=key("chart_animation"))
    st.caption("Press Play: each frame is the stratified bed of these components with a larger α.")


def what_if(inp: Inputs, bed: Stratification) -> pd.DataFrame:
    """Light-product yield and recoveries to the light product for cut heights from 0 to 1."""
    rows = []
    for hs in WHAT_IF_CUTS:
        cut = split(bed, float(hs), inp.delta)
        rows.append({"Cut height (-)": hs, "Light-product yield (%)": 100.0 * cut.yield_light,
                     **{f"{n} to light (%)": 100.0 * r for n, r in zip(inp.names, cut.recoveries)}})
    return pd.DataFrame(rows)


def what_if_chart(inp: Inputs, cut: JigSplit, table: pd.DataFrame) -> dict:
    """Chart 4: yield and recoveries to the light product against the cut height."""
    series = {"Light-product yield": {"y": table["Light-product yield (%)"], "role": "feed", "dash": True},
              **{f"{n} to light": {"y": table[f"{n} to light (%)"]} for n in inp.names},
              "This cut": {"x": [inp.cut], "y": [100.0 * cut.yield_light], "role": "feed", "markers": True}}
    fig, data = line_chart(table["Cut height (-)"], series, "Cut height hs (-)", "Yield or recovery to light (%)",
                           title="What if: yield and recoveries against cut height")
    show_chart(fig, data, key=key("chart_what_if"))
    return data


def component_table(inp: Inputs, bed: Stratification, cut: JigSplit) -> pd.DataFrame:
    """One row per component: density, feed fractions, C at the bottom and the top, recoveries."""
    r = 100.0 * cut.recoveries
    return pd.DataFrame({NAME: inp.names, DENSITY: inp.densities, "Feed volume fraction (-)": inp.cf,
                         "Feed mass fraction (-)": mass_fractions(inp.cf, inp.densities),
                         "C at the bottom (-)": bed.c[:, 0], "C at the top (-)": bed.c[:, -1],
                         "To light (%)": r, "To heavy (%)": 100.0 - r})


def profile_table(inp: Inputs, bed: Stratification) -> pd.DataFrame:
    """The bed at 21 heights: C of each component and the mean density."""
    at = np.searchsorted(H, TABLE_HEIGHTS - 1e-12)
    return pd.DataFrame({"Height h (-)": TABLE_HEIGHTS, **{f"C {n} (-)": bed.c[i, at] for i, n in
                                                           enumerate(inp.names)},
                         "Mean density (kg/m3)": bed.rho_bar[at]})


def heavy_and_light(inp: Inputs) -> tuple[int, int]:
    """Index of the heaviest and of the lightest component."""
    return int(np.argmax(inp.densities)), int(np.argmin(inp.densities))


def result_rows(inp: Inputs, bed: Stratification, cut: JigSplit) -> list[tuple]:
    """The results, for the table, the report and Excel."""
    rows = [("Light-product yield (by mass)", 100.0 * cut.yield_light, "%"),
            ("Heavy-product yield (by mass)", 100.0 * cut.yield_heavy, "%")]
    rows += [(f"Recovery of {n} to light", float(100.0 * r), "%") for n, r in zip(inp.names, cut.recoveries)]
    return rows + [("Iteration passes", bed.passes, "")]


def input_rows(inp: Inputs) -> list[tuple]:
    """The settings, for the report and Excel."""
    rows: list[tuple] = []
    for n, rho, cf in zip(inp.names, inp.densities, inp.cf):
        rows += [(f"Density of {n}", rho, "kg/m3"), (f"Feed volume fraction of {n}", cf, "")]
    return rows + [("Stratification constant alpha", inp.alpha, "m3/kg"),
                   ("Velocity profile kappa", "none (batch jig)" if inp.kappa is None else inp.kappa, ""),
                   ("Cut height hs", inp.cut, ""), ("Half-width of the mixed zone delta", inp.delta, "")]


def equations(inp: Inputs, bed: Stratification, cut: JigSplit) -> list[dict]:
    """Each step of the calculation with its numbers."""
    items = []
    heavy, light = heavy_and_light(inp)
    if len(inp.names) == 2 and heavy != light:
        rho1, rho2, cf1 = inp.densities[heavy], inp.densities[light], inp.cf[heavy]
        items.append({"label": "Two components (King Eq. 7.32-7.34)", "latex": TEX["binary"],
                      "values": {"a": inp.alpha * (rho1 - rho2), "R": binary_constant(inp.alpha, rho1, rho2, cf1),
                                 "C1(0)": bed.c[heavy, 0], "C1(1)": bed.c[heavy, -1]}})
    items.append({"label": "Many components, by iteration (King Eq. 7.24-7.27, 7.41-7.42)", "latex": TEX["many"],
                  "values": {"α": (inp.alpha, "m3/kg"), "Passes": bed.passes,
                             "ρ̄ at the bottom": (bed.rho_bar[0], "kg/m3"),
                             "ρ̄ at the top": (bed.rho_bar[-1], "kg/m3")}})
    if inp.kappa is not None:
        items.append({"label": "Continuous jig (King Eq. 7.43-7.48)", "latex": TEX["velocity"],
                      "values": {"κ": inp.kappa}})
    items += [{"label": "Light-product yield (King Eq. 7.49-7.51)", "latex": TEX["yield"],
               "values": {"hs": inp.cut, "δ": inp.delta, "Y": cut.yield_light}},
              {"label": "Recovery to the light product (King Eq. 7.49-7.51)", "latex": TEX["recovery"],
               "values": {f"R ({n})": r for n, r in zip(inp.names, cut.recoveries)}}]
    return items


def cards(inp: Inputs, cut: JigSplit) -> None:
    """The four result cards."""
    heavy, light = heavy_and_light(inp)
    kpi_row([
        Kpi("Light-product yield", fmt_pct(cut.yield_light), help="Share of the feed mass above the cut."),
        Kpi("Heavy-product yield", fmt_pct(cut.yield_heavy), help="Share of the feed mass below the cut."),
        Kpi("Lightest to light", fmt_pct(cut.recoveries[light]),
            help=f"Recovery of {inp.names[light]} to the light product."),
        Kpi("Heaviest to heavy", fmt_pct(1.0 - cut.recoveries[heavy]),
            help=f"Recovery of {inp.names[heavy]} to the heavy product."),
    ])
    example_badge(key("example"), CHECK_IDS)


def show_tables(rows: list[tuple], tables: dict[str, pd.DataFrame]) -> None:
    """Table tab: the results, then each table."""
    st.markdown("**Results**")
    st.dataframe(values_table({name: (value, u) for name, value, u in rows}), hide_index=True, width="content")
    for name, table in tables.items():
        shown = table.rename(columns=unit_symbol)
        st.markdown(f"**{name}**")
        st.dataframe(fmt_table(shown, {c: "percent" for c in shown.columns if "(%" in c}),
                     hide_index=True, width="stretch")


def notes(inp: Inputs, bed: Stratification) -> None:
    """The size-effect note, a note on scaled fractions and a warning when the iteration did not converge."""
    st.info("King's model is for one particle size: size effects are not modelled.", icon=":material/info:")
    if abs(inp.typed_sum - 1.0) > 1e-6:
        st.info(f"The feed fractions add up to {fmt(inp.typed_sum)}; BeneSim scaled them to add up to 1.",
                icon=":material/info:")
    if not bed.converged:
        st.warning(f"The iteration did not converge in {bed.passes} passes; the profile is approximate.",
                   icon=":material/warning:")


def show_results(inp: Inputs) -> None:
    """Cards, the five tabs, the actions and the footer."""
    start = time.perf_counter()
    try:
        bed = stratified(inp.densities, inp.cf, inp.alpha, inp.kappa)
        cut = split(bed, inp.cut, inp.delta)
        cuts = what_if(inp, bed)
    except ValueError as exc:
        show_error(exc)
        return
    notes(inp, bed)
    cards(inp, cut)
    tabs = result_tabs()
    with tabs.charts:
        charts = [profile_chart(inp, bed), density_chart(bed), recovery_chart(inp, cut), what_if_chart(inp, cut, cuts)]
        if motion.enabled():
            alpha_animation(inp)
    tables = {"Components": component_table(inp, bed, cut), "Bed profile": profile_table(inp, bed),
              "What if cut height": cuts}
    rows, steps = result_rows(inp, bed, cut), equations(inp, bed, cut)
    with tabs.table:
        show_tables(rows, tables)
    with tabs.equations:
        show_equations(steps)
    with tabs.notes:
        st.markdown(NOTES)
    with tabs.check:
        check_panel(CHECK_IDS)
    seconds = time.perf_counter() - start
    page_actions(PAGE, TITLE, KING_REF, input_rows(inp), rows, tables=tables, charts=charts, check_ids=CHECK_IDS,
                 equations=steps, sheets=tables, purpose=PURPOSE)
    status_footer("Jig stratification" + (" with a velocity profile" if inp.kappa is not None else ""), KING_REF,
                  seconds, f"{len(inp.names)} components, {bed.passes} passes")


page_header(TITLE, PURPOSE, KING_REF, "Separation", ":material/stacks:")
settings_box, results_column = settings_panel()
with settings_box:
    try:
        inputs: Inputs | None = settings()
    except ValueError as error:
        show_error(error)
        inputs = None
with results_column:
    if inputs is not None:
        show_results(inputs)
