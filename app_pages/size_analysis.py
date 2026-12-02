"""Size analysis: fit a sieve analysis with four distribution models and find D50 and D80."""

import time

import numpy as np
import pandas as pd
import streamlit as st

from models.sizes import MODELS, FitResult, fit_all, linear_coordinate, size_at
from models.stream import Stream
from ui.charts import bar_chart, line_chart, show_chart, size_curve_chart
from ui.equations import show_equations, values_table
from ui.format import fmt, fmt_table, unit_symbol
from ui.inputs import (book_feeds, feed_editor, feed_example_values, lab_files, load_lab_data, measured_points,
                       store_feed)
from ui.layout import (Kpi, check_panel, empty_state, example_badge, example_button, kpi_row, page_actions,
                       page_header, result_tabs, settings_panel, show_error, status_footer)
from ui.state import page_key

PAGE = "size_analysis"
TITLE = "Size analysis"
PURPOSE = "Fit a sieve analysis and find D50 and D80"
KING_REF = "King Ch. 2, Eq. 2.1-2.21"
FEED = page_key(PAGE, "feed")
EXAMPLE = "King Table 2.1"
CHECK_IDS = ["T-2.1"]
ROLES = {"rosin_rammler": "product1", "log_normal": "product2", "logistic": "product3", "ggs": "extra"}
AXES = {"rosin_rammler": "Rosin-Rammler", "log_normal": "Log-probability", "logistic": "Logistic",
        "ggs": "Log-log"}
LATEX = {
    "rosin_rammler": r"P(D) = 1 - \exp\left[-\left(\frac{D}{D_{63.2}}\right)^{\lambda}\right]",
    "log_normal": r"P(D) = G\left(\frac{\ln(D/D_{50})}{\sigma}\right)",
    "logistic": r"P(D) = \frac{1}{1 + (D/D_{50})^{-\lambda}}",
    "ggs": r"P(D) = \left(\frac{D}{D_{\max}}\right)^{\lambda} \quad (D \le D_{\max})",
}
NOTES = """
- **Models (King Ch. 2):** Rosin-Rammler (Eq. 2.2), log-normal (Eqs. 2.3-2.5), logistic
  (Eq. 2.6) and Gates-Gaudin-Schuhmann (Eq. 2.13). Each has a size parameter and a spread
  parameter; P is the fraction passing.
- **Fitting:** a straight line in each model's linear coordinates gives the starting guess;
  least squares on the fraction passing then refines it, with both parameters kept
  positive. The models are ranked by the sum of squared errors (SSE).
- **D50 and D80** come from the data, by monotone PCHIP interpolation of % passing against
  ln(size), not from a fitted model.
- **Size classes:** class i lies between mesh i and mesh i+1; the last class is everything
  finer than the smallest mesh. Representative size = sqrt(upper x lower) (Eq. 2.45).
- **Limits:** at least 3 sieve points, 2 of them strictly between 0 and 100 % passing.
  D50 and D80 are not extrapolated beyond the data. The Gates-Gaudin-Schuhmann curve is
  100 % above Dmax.
- **Top mesh:** when the coarsest sieve passes less than 100 %, the feed stream gets one
  mesh a root-2 step above it at 100 % passing; the fits use the measured points only.
- **Book example:** King Table 2.1 gives only the sizes; 100 t/h, 60 % solids and
  2.65 t/m3 are stated defaults.
"""


@st.cache_data(show_spinner=False)
def fits(sizes: tuple[float, ...], passing: tuple[float, ...]) -> list[FitResult]:
    """All four models fitted to the sieve points (um, %), best first; cached per data set."""
    return fit_all(sizes, passing)


def data_size(sizes: np.ndarray, passing: np.ndarray, fraction: float) -> float | None:
    """Size in um at `fraction` passing from the data, or None (with a warning) if out of range."""
    try:
        return size_at(sizes, passing, fraction)
    except ValueError as exc:
        st.warning(unit_symbol(str(exc)), icon=":material/warning:")
        return None


def in_model_order(ranked: list[FitResult]) -> list[FitResult]:
    """The fits in the fixed order of MODELS, so each model keeps its colour."""
    by_model = {f.model: f for f in ranked}
    return [by_model[m] for m in MODELS]


def curve_sizes(sizes: np.ndarray) -> np.ndarray:
    """Sizes in um for drawing smooth model curves a little beyond the data."""
    return np.geomspace(sizes.min() * 0.7, sizes.max() * 1.4, 150)


def passing_chart(sizes: np.ndarray, passing: np.ndarray, models: list[FitResult]) -> dict:
    """Chart 1: % passing against size, data as markers and the four fitted curves."""
    curve = curve_sizes(sizes)
    series = {"Data": {"x": sizes, "y": passing, "role": "feed", "markers": True}}
    series.update({f.name: {"x": curve, "y": f.passing(curve), "role": ROLES[f.model]} for f in models})
    fig, data = size_curve_chart(series, title="Measured and fitted size distributions")
    show_chart(fig, data, key=page_key(PAGE, "chart_passing"))
    return data


def straight_line_chart(sizes: np.ndarray, passing: np.ndarray, models: list[FitResult]) -> dict:
    """Chart 2: the data and fits in one model's linear coordinates, chosen by the user."""
    axes = st.segmented_control("Straight-line axes", list(AXES), format_func=AXES.get,
                                default="rosin_rammler", required=True, key=page_key(PAGE, "axes"),
                                help="On the axes of a model, data that follow that model lie on a "
                                     "straight line.")
    spec = MODELS[axes]
    curve = curve_sizes(sizes)
    series = {"Data": {"x": sizes, "y": linear_coordinate(axes, passing), "role": "feed",
                       "markers": True}}
    series.update({f.name: {"x": curve, "y": linear_coordinate(axes, f.passing(curve)),
                            "role": ROLES[f.model]} for f in models})
    fig, data = line_chart(sizes, series, "Particle size (um)", spec.linear_title, log_x=True,
                           title=f"{AXES[axes]} axes: {spec.name} data plot as a straight line")
    show_chart(fig, data, key=page_key(PAGE, "chart_linear"))
    return data


def residual_chart(models: list[FitResult]) -> dict:
    """Chart 3: model minus data at each sieve, grouped bars for each model."""
    labels = [fmt(s) for s in models[0].sizes]
    values = {f.name: {"y": f.residuals, "role": ROLES[f.model]} for f in models}
    fig, data = bar_chart(labels, values, "Residuals: model minus data", x_title="Sieve size (um)",
                          y_title="Residual (% points)")
    show_chart(fig, data, key=page_key(PAGE, "chart_residuals"))
    return data


def fits_table(ranked: list[FitResult]) -> pd.DataFrame:
    """The ranked fits with their parameters, SSE and largest error (plain unit names)."""
    rows = []
    for rank, f in enumerate(ranked, start=1):
        size_name, spread_name = MODELS[f.model].params
        rows.append({"Rank": rank, "Model": f.name, "King": MODELS[f.model].equation,
                     "Size parameter": size_name, "Size (um)": f.params[size_name],
                     "Spread parameter": spread_name, "Spread": f.params[spread_name],
                     "SSE (% points squared)": f.sse, "Largest error (% points)": f.max_error})
    return pd.DataFrame(rows)


def feed_summary(stream: Stream) -> dict[str, tuple[float, str]]:
    """The feed stream's pulp values: name -> (value, plain unit)."""
    return {"Solids": (stream.solids_tph, "t/h"), "Water": (stream.water_tph, "t/h"),
            "Solids by mass": (stream.percent_solids, "%"),
            "Solid density": (stream.mean_density_t_m3, "t/m3"),
            "Pulp density": (stream.pulp_density_t_m3, "t/m3"),
            "Pulp volume flow": (stream.volume_flow_m3_h, "m3/h")}


def equations(models: list[FitResult]) -> list[dict]:
    """The four model equations with their fitted numbers."""
    items = []
    for f in models:
        spec = MODELS[f.model]
        size_name, spread_name = spec.params
        items.append({"label": f"{spec.name} (King {spec.equation})", "latex": LATEX[f.model],
                      "values": {size_name: (f.params[size_name], "um"), spread_name: f.params[spread_name],
                                 "SSE": (f.sse, "% points squared"),
                                 "Largest error": (f.max_error, "% points")}})
    return items


def show_tables(stream: Stream, fit_df: pd.DataFrame) -> pd.DataFrame:
    """Table tab: the size classes of the feed, the ranked fits and the pulp values."""
    by_size, _ = stream.to_table()
    st.markdown("**Size classes of the feed**")
    st.dataframe(fmt_table(by_size.rename(columns=unit_symbol),
                           {"Retained (%)": "percent", "Passing (%)": "percent"}),
                 hide_index=True, width="stretch")
    st.markdown("**Fitted models, best first**")
    st.dataframe(fmt_table(fit_df.rename(columns=unit_symbol), {"Rank": "int"}), hide_index=True,
                 width="stretch")
    st.markdown("**Feed pulp**")
    st.dataframe(values_table(feed_summary(stream)), hide_index=True, width="content")
    return by_size


def results_rows(d50: float | None, d80: float | None, ranked: list[FitResult]) -> list[tuple]:
    """Results for the report and Excel: D50, D80, best model and every fitted parameter."""
    rows: list[tuple] = [("D50 from the data", d50, "um"), ("D80 from the data", d80, "um"),
                         ("Best model", ranked[0].name, ""),
                         ("Largest error of the best model", ranked[0].max_error, "% points")]
    for f in ranked:
        size_name, spread_name = MODELS[f.model].params
        rows += [(f"{f.name} {size_name}", f.params[size_name], "um"),
                 (f"{f.name} {spread_name}", f.params[spread_name], "")]
    return rows


def lab_data_button() -> None:
    """"Load my lab data" when data/own holds a lab file (data/own/README.txt): the chosen file's sieve
    masses become the Own data of the feed."""
    files = lab_files()
    if not files:
        return
    names = {f.name: f for f in files}
    chosen = next(iter(names))
    if len(names) > 1:
        chosen = st.selectbox("My lab data file", list(names), key=page_key(PAGE, "lab_file"),
                              help="A .csv file in data/own: size in um and mass retained in g, the pan without a "
                                   "size.")
    st.button("Load my lab data", key=page_key(PAGE, "lab_data"), icon=":material/science:", width="stretch",
              on_click=load_lab_data, args=(FEED, book_feeds()[EXAMPLE], names[chosen]),
              help=f"Load the sieve masses of {chosen} (data/own) as Own data.")
    if st.session_state.get(page_key(FEED, "lab_error")):
        st.error(st.session_state[page_key(FEED, "lab_error")], icon=":material/error:")


def show_results(stream: Stream | None, points: tuple[np.ndarray, np.ndarray] | None) -> None:
    """Cards, the five tabs, the actions and the footer for a valid feed."""
    if stream is None or points is None:
        empty_state(":material/bar_chart:", "No valid size analysis",
                    "Correct the feed data on the left, or press Load book example.")
        return
    sizes, passing = points
    start = time.perf_counter()
    try:
        ranked = fits(tuple(sizes), tuple(passing))
    except ValueError as exc:
        show_error(exc)
        return
    seconds = time.perf_counter() - start
    models = in_model_order(ranked)
    d50, d80 = data_size(sizes, passing, 0.5), data_size(sizes, passing, 0.8)
    kpi_row([
        Kpi("D50 from the data", d50, "um", "Size at 50 % passing, interpolated in the sieve data."),
        Kpi("D80 from the data", d80, "um", "Size at 80 % passing, interpolated in the sieve data."),
        Kpi("Best model", ranked[0].name, help="The model with the smallest sum of squared errors."),
        Kpi("Largest error", ranked[0].max_error, "% points",
            "Largest gap between the best model and the data."),
    ])
    example_badge(page_key(PAGE, "example"), CHECK_IDS)
    tabs = result_tabs()
    with tabs.charts:
        charts = [passing_chart(sizes, passing, models), straight_line_chart(sizes, passing, models),
                  residual_chart(models)]
    fit_df = fits_table(ranked)
    with tabs.table:
        by_size = show_tables(stream, fit_df)
    with tabs.equations:
        show_equations(equations(models))
    with tabs.notes:
        st.markdown(unit_symbol(NOTES))
    with tabs.check:
        check_panel(CHECK_IDS)
    st.button("Use as feed in other tools", key=page_key(PAGE, "use_feed"), icon=":material/output:",
              on_click=store_feed, args=(stream, TITLE),
              help="Keep this feed so the other tools can choose it as their feed.")
    data_df = pd.DataFrame({"Mesh (um)": sizes, "Passing (%)": passing})
    inputs = [("Feed source", st.session_state.get(page_key(FEED, "source"), ""), ""),
              ("Sieve points", len(sizes), ""),
              *[(name, value, unit) for name, (value, unit) in feed_summary(stream).items()][:4]]
    tables = {"Sieve data": data_df, "Size classes": by_size, "Ranked fits": fit_df}
    page_actions(PAGE, TITLE, KING_REF, inputs, results_rows(d50, d80, ranked), tables=tables,
                 charts=charts, check_ids=CHECK_IDS, equations=equations(models), sheets=tables,
                 purpose=PURPOSE)
    status_footer("Rosin-Rammler, log-normal, logistic and Gates-Gaudin-Schuhmann fits", KING_REF,
                  seconds)


page_header(TITLE, PURPOSE, KING_REF, "Particles",
            ":material/bar_chart:")
settings, results = settings_panel()
with settings:
    example_button(page_key(PAGE, "example"), feed_example_values(FEED, book_feeds()[EXAMPLE]))
    lab_data_button()
    feed = feed_editor(FEED, book_feeds()[EXAMPLE])
with results:
    show_results(feed, measured_points(FEED))
