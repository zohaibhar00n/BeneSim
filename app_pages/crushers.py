"""Crushers: product size from a jaw, gyratory or cone crusher, King (2012) Sec. 5.3 and
5.5-5.6."""

import time
from typing import Any, NamedTuple

import numpy as np
import pandas as pd
import streamlit as st

from models.breakage import breakage_power
from models.crusher import (CONE_REFERENCE_MESHES_MM, CONE_REFERENCE_PASSING, CONE_REFERENCE_SETTINGS,
                            JAW_EXAMPLE_DMAX_MM, JAW_EXAMPLE_MESHES_MM, JAW_EXAMPLE_SLOPE,
                            JAW_MODELS, classification_function, crusher_cone, crusher_jaw,
                            jaw_passing, product_types)
from models.sizes import gates_gaudin_schuhmann
from models.stream import Stream
from ui.charts import line_chart, partition_chart, show_chart, size_curve_chart
from ui.equations import show_equations, values_table
from ui.format import fmt, fmt_fixed, fmt_pct, fmt_table, unit_symbol
from ui.inputs import FeedSpec, feed_editor, feed_example_values
from ui.layout import (Kpi, check_panel, empty_state, example_badge, example_button, kpi_row, page_actions,
                       page_header, result_tabs, section, settings_panel, show_error, status_footer)
from ui.state import page_key

PAGE = "crushers"
TITLE = "Crushers"
PURPOSE = "Product size from a jaw, gyratory or cone crusher"
KING_REF = "King Sec. 5.5-5.6, Eq. 5.11 and 5.35-5.53"
FEED = page_key(PAGE, "feed")
CHECK_IDS = ["EX-5.2", "RG-5.1", "RG-5.2"]
TYPES = {"jaw": "Jaw or gyratory", "cone": "Cone"}
OWN_PT = "own"
ORE_TYPES = product_types()  # King Table 5.3
WHAT_IF_SETTINGS = np.linspace(0.5, 2.0, 31)  # multiples of the current setting
STREAMS = {"Feed": "feed", "Product": "product1"}

# Example feeds, 100 t/h of dry solids at 2.65 t/m3. The jaw feed follows Gates-Gaudin-
# Schuhmann with Dmax 400 mm and slope 1 (models/crusher.py); the cone feed is the reference case.
_JAW_MESHES_UM = tuple(1000.0 * m for m in JAW_EXAMPLE_MESHES_MM)
FEEDS: dict[str, FeedSpec] = {
    "jaw": FeedSpec("Jaw example feed (GGS, 400 mm)", _JAW_MESHES_UM,
                    tuple(100.0 * gates_gaudin_schuhmann(_JAW_MESHES_UM, 1000.0 * JAW_EXAMPLE_DMAX_MM,
                                                         JAW_EXAMPLE_SLOPE)), 100.0, 100.0),
    "cone": FeedSpec("Cone reference feed", tuple(1000.0 * m for m in CONE_REFERENCE_MESHES_MM),
                     CONE_REFERENCE_PASSING, 100.0, 100.0),
}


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
    "oss": Field("Open-side setting OSS (mm)", 1.0, 1000.0, 5.0, "%.1f",
                 "Widest gap between the jaws (or the gyratory's mantle and concaves) at the discharge."),
    "pt": Field("Product type PT (-)", 0.5, 0.99, 0.01, "%.2f",
                "Fraction of the product passing the OSS. Set by the ore type (King Table 5.3); "
                "choose Own PT value to type it."),
    "css": Field("Closed-side setting CSS (mm)", 1.0, 500.0, 1.0, "%.1f",
                 "Narrowest gap between the mantle and the bowl liner."),
    "alpha1": Field("α1 (-)", 0.1, 1.5, 0.05, "%.2f",
                    "d1 = α1 × CSS: smaller particles are not caught and broken again. Typical 0.5 to 0.95."),
    "alpha2": Field("α2 (-)", 0.5, 6.0, 0.1, "%.2f",
                    "d2 = α2 × CSS + d*: larger particles are always caught and broken again. "
                    "Typical 1.7 to 3.5; it must be larger than α1."),
    "n": Field("Exponent n (-)", 0.5, 5.0, 0.1, "%.2f",
               "Shape of the classification function between d1 and d2. About 2 (1 to 3)."),
    "d_star": Field("d* (mm)", 0.0, 100.0, 1.0, "%.1f", "Added to d2; typical 0 mm."),
    "K": Field("K (-)", 0.0, 1.0, 0.05, "%.2f", "Weight of the first term of the breakage function."),
    "n1": Field("n1 (-)", 0.05, 5.0, 0.05, "%.2f", "First exponent of the breakage function; about 0.5."),
    "n2": Field("n2 (-)", 0.1, 10.0, 0.1, "%.2f",
                "Second exponent of the breakage function: about 2.5 for a short-head cone, 4.5 for a "
                "standard cone."),
}
# Load example: the jaw with OSS 100 mm and PT 0.90, and the cone reference case.
EXAMPLE: dict[str, Any] = {"oss": 100.0, "ore": "average", "pt": 0.90, "jaw_model": "king",
                           **{name: float(value) for name, value in CONE_REFERENCE_SETTINGS.items()
                              if name != "css_mm"},
                           "css": CONE_REFERENCE_SETTINGS["css_mm"], "capacity": None}

TEX = {
    "jaw_constants": r"K_U = \left[\ln\frac{1}{1 - PT}\right]^{-0.67}, \qquad"
                     r" P_b = 1 - \exp\left[-\left(\frac{0.5}{K_U}\right)^{1.5}\right], \qquad"
                     r" K_L = 0.5\left[\ln\frac{1}{1 - P_b}\right]^{-1.18}",
    "jaw_king": r"P(D) = \left\{\begin{array}{ll} 1 - \exp\left[-(r/K_U)^{1.5}\right] & r > 0.5 \\"
                r" 1 - \exp\left[-(r/K_L)^{0.85}\right] & r \le 0.5 \end{array}\right. \qquad"
                r" r = \frac{D}{OSS}",
    "jaw_simple": r"P(D) = \left\{\begin{array}{ll} (r/1.25)^{0.843} & r \le 1.25 \\ 1 & r > 1.25"
                  r" \end{array}\right. \qquad r = \frac{D}{OSS}",
    "c": r"c_i = \left\{\begin{array}{ll} 0 & d_i \le d_1 \\ 1 - \left(\frac{d_i - d_2}{d_1 - d_2}"
         r"\right)^n & d_1 < d_i < d_2 \\ 1 & d_i \ge d_2 \end{array}\right. \qquad"
         r" d_1 = \alpha_1\,CSS, \quad d_2 = \alpha_2\,CSS + d^*",
    "B": r"B(x; y) = K\left(\frac{x}{y}\right)^{n_1} + (1 - K)\left(\frac{x}{y}\right)^{n_2}"
         r"\quad (x < y), \qquad B = 1 \quad (x \ge y)",
    "b": r"b_{ij} = B(D_i; d_j) - B(D_{i+1}; d_j)\quad (i > j), \qquad b_{jj} = 1 - B(D_{j+1}; d_j),"
         r" \qquad b_{ij} = 0\quad (i < j)",
    "m": r"m_i = \frac{p_{F,i} + \sum_{j<i} c_j\,m_j\,b_{ij}}{1 - c_i\,b_{ii}}, \qquad"
         r" p_{P,i} = (1 - c_i)\,m_i",
    "rr": r"\text{reduction ratio} = \frac{F_{80}}{P_{80}}",
}
NOTES = """
- **Jaw and gyratory crushers (King Eq. 5.35-5.40):** the product depends only on the
  open-side setting OSS and the product type PT, the fraction of the product passing the
  OSS (King Table 5.3). With r = D/OSS: KU = [ln(1/(1 − PT))]^−0.67,
  Pb = 1 − exp(−(0.5/KU)^1.5), KL = 0.5·[ln(1/(1 − Pb))]^−1.18;
  P(D) = 1 − exp(−(r/KU)^1.5) for r > 0.5 and 1 − exp(−(r/KL)^0.85) for r ≤ 0.5.
  The simple alternative (Eq. 5.40) is P(D) = (r/1.25)^0.843 for r ≤ 1.25 and 1 above.
- **Validity:** the book says to use these only when the median size of the feed is larger
  than the OSS; the page warns when it is not.
- **Jaw product:** the feed's solids rate with the size distribution P(D) at the meshes;
  anything above the top mesh goes into the top class.
- **Cone crusher (King Eq. 5.46-5.53):** c_i is the fraction of class i that is caught and
  broken again: 0 for sizes up to d1 = α1·CSS, 1 − ((d − d2)/(d1 − d2))^n between d1 and d2,
  and 1 from d2 = α2·CSS + d* up (the book prints "≤ d2" on the last line; it must be
  "≥ d2"). Typical values: α1 0.5 to 0.95, α2 1.7 to 3.5, n about 2 (1 to 3), d* 0.
- **Solution:** once, from the coarsest class to the finest: the hold-up per unit feed
  m_i = (pF_i + Σ_(j<i) c_j·m_j·b_ij)/(1 − c_i·b_ii) (Eq. 5.46) and the product
  pP_i = (1 − c_i)·m_i (Eq. 5.47).
- **Breakage function (King Sec. 5.3, Eq. 5.11):** B(x; y) = K·(x/y)^n1 + (1 − K)·(x/y)^n2
  for x < y and 1 for x ≥ y, the fraction of the progeny finer than x when a parent of
  size y breaks. The breakage matrix (Eq. 5.52-5.53) takes the parent at the representative
  size of its class; every column sums to 1. Typical n1 about 0.5, n2 about 2.5 (short head)
  or 4.5 (standard).
- **Capacity:** King's capacity Tables 5.4-5.7 are not in BeneSim. Enter a rated capacity
  to be warned when the feed rate exceeds it.
- **Both crushers:** every particle type gets the same size change, and the water passes
  through. Settings are in mm; the size grid is in µm.
- **Examples:** the jaw with OSS 100 mm and PT 0.90 on a feed chosen for this project
  (Gates-Gaudin-Schuhmann, 400 mm top size, slope 1); the cone with the reference case:
  CSS 12 mm, α1 0.6, α2 2.0, n 2, d* 0, K 0.3, n1 0.5, n2 2.5. Neither is a King example.
"""


class Inputs(NamedTuple):
    """The settings: feed, crusher type, jaw inputs (mm), cone inputs (mm) and capacity (t/h)."""

    feed: Stream | None
    cone: bool
    oss: float
    ore: str
    pt: float
    jaw_model: str
    css: float
    cone_params: dict[str, float]
    capacity: float | None

    @property
    def setting(self) -> float:
        """The crusher's setting in mm: CSS for the cone, OSS for the jaw."""
        return self.css if self.cone else self.oss

    @property
    def setting_name(self) -> str:
        """"CSS" or "OSS"."""
        return "CSS" if self.cone else "OSS"

    def run(self, setting: float | None = None) -> tuple[Stream, dict[str, Any]]:
        """The crusher of these settings (or with another setting in mm)."""
        if self.cone:
            return crusher_cone(self.feed, setting or self.css, **self.cone_params,
                                capacity_tph=self.capacity)
        return crusher_jaw(self.feed, setting or self.oss, self.pt, self.jaw_model, self.capacity)


def example_values() -> dict[str, Any]:
    """Widget values of both examples, with the example feed of the crusher type chosen."""
    kind = st.session_state.get(key("type"), "jaw")
    return {**{key(name): value for name, value in EXAMPLE.items()},
            **feed_example_values(FEED, FEEDS[kind])}


def type_changed() -> None:
    """Crusher type switch: an example feed follows the type; other feed sources stay."""
    if st.session_state.get(page_key(FEED, "source")) in {spec.name for spec in FEEDS.values()}:
        st.session_state.update(feed_example_values(FEED, FEEDS[st.session_state[key("type")]]))


def ore_changed() -> None:
    """Ore type choice: put its PT from King Table 5.3 into the PT input."""
    ore = st.session_state[key("ore")]
    if ore != OWN_PT:
        st.session_state[key("pt")] = ORE_TYPES[ore]


def ore_label(ore: str) -> str:
    """Ore type with its PT, e.g. "Hard tough (PT 0.82)"."""
    return "Own PT value" if ore == OWN_PT else f"{ore.capitalize()} (PT {fmt_fixed(ORE_TYPES[ore], 2)})"


def number(name: str, disabled: bool = False) -> None:
    """Draw the number input `name` of FIELDS."""
    f = FIELDS[name]
    st.number_input(unit_symbol(f.label), f.low, f.high, step=f.step, format=f.format, key=key(name),
                    help=f.help, disabled=disabled)


def jaw_settings() -> None:
    """Equipment and model inputs of the jaw and gyratory crusher."""
    with section("Equipment", ":material/hardware:"):
        number("oss")
        capacity_input()
    with section("Model", ":material/tune:"):
        st.segmented_control("Product model", list(JAW_MODELS), format_func=JAW_MODELS.get,
                             required=True, key=key("jaw_model"),
                             help="King's model uses PT; the simple model (Eq. 5.40) does not.")
        st.selectbox("Ore type (King Table 5.3)", [*ORE_TYPES, OWN_PT], format_func=ore_label,
                     key=key("ore"), on_change=ore_changed,
                     help="Sets the product type PT, the fraction of the product passing the OSS.")
        number("pt", disabled=st.session_state[key("ore")] != OWN_PT)


def cone_settings() -> None:
    """Equipment and model inputs of the cone crusher."""
    with section("Equipment", ":material/hardware:"):
        number("css")
        capacity_input()
    with section("Model", ":material/tune:"):
        st.caption("Classification function")
        for name in ("alpha1", "alpha2", "n", "d_star"):
            number(name)
        st.caption("Breakage function (Eq. 5.11)")
        for name in ("K", "n1", "n2"):
            number(name)


def capacity_input() -> None:
    """Optional rated capacity in t/h; empty means not checked."""
    st.number_input("Rated capacity (t/h)", 0.1, 100000.0, step=10.0, format="%.1f", key=key("capacity"),
                    placeholder="Not given",
                    help="Optional: the crusher's rated capacity from the maker's tables. The page warns "
                         "when the feed rate exceeds it. Leave it empty to skip the check.")


def read_inputs(feed: Stream | None) -> Inputs:
    """The settings of both crusher types, read from the session (the hidden type's are kept)."""
    s = {name: st.session_state[key(name)] for name in EXAMPLE}
    cone = {name: float(s[name]) for name in ("alpha1", "alpha2", "n", "d_star", "K", "n1", "n2")}
    capacity = None if s["capacity"] is None else float(s["capacity"])
    return Inputs(feed, st.session_state[key("type")] == "cone", float(s["oss"]), s["ore"],
                  float(s["pt"]), s["jaw_model"], float(s["css"]), cone, capacity)


def settings() -> Inputs:
    """The settings panel: book example, crusher type, feed, then the type's inputs."""
    example = example_values()
    for name, value in example.items():
        if not name.startswith(FEED):  # the feed editor starts itself (stored feed first)
            st.session_state.setdefault(name, value)
    st.session_state.setdefault(key("type"), "jaw")
    for name in EXAMPLE:  # keep the values of inputs that the other crusher type hides
        st.session_state[key(name)] = st.session_state[key(name)]
    example_button(key("example"), example)
    kind = st.segmented_control("Crusher type", list(TYPES), format_func=TYPES.get, required=True,
                                key=key("type"), on_change=type_changed,
                                help="Jaw or gyratory: product from the OSS and PT (Eq. 5.35-5.40). "
                                     "Cone: classification and breakage (Eq. 5.46-5.53).")
    feed = feed_editor(FEED, FEEDS["jaw"], prefer_stored=True, extra=(FEEDS["cone"],))
    if kind == "cone":
        cone_settings()
    else:
        jaw_settings()
    return read_inputs(feed)


def stream_passing(stream: Stream) -> np.ndarray:
    """% passing at each mesh; empty (NaN) for a stream without solids."""
    return stream.passing if stream.solids_tph > 0 else np.full(stream.grid.n, np.nan)


def size_curves(streams: dict[str, Stream]) -> dict:
    """Chart 1: feed and product % passing against size in mm."""
    curves = {name: {"x": s.grid.meshes / 1000.0, "y": stream_passing(s), "role": STREAMS[name]}
              for name, s in streams.items()}
    fig, data = size_curve_chart(curves, title="Size distributions of the feed and product",
                                 x_title="Particle size (mm)")
    show_chart(fig, data, key=key("chart_sizes"))
    return data


def jaw_curves(inp: Inputs, r: dict[str, Any]) -> dict:
    """Chart 2 (jaw): product passing against D/OSS for both jaw models, the OSS marked."""
    ratios = np.geomspace(0.02, 3.0, 121)
    curves = {f"King, Eq. 5.35-5.39 (PT {fmt_fixed(inp.pt, 2)})":
              {"y": 100.0 * jaw_passing(ratios, 1.0, inp.pt, "king"), "role": "product1"},
              "Simple, Eq. 5.40": {"y": 100.0 * jaw_passing(ratios, 1.0, inp.pt, "simple"),
                                   "role": "product3"}}
    points = {"At the OSS": {"x": [1.0], "y": [r["passing_setting"]], "role": "extra"}}
    fig, data = partition_chart(ratios, curves, points, title="Jaw crusher product against D/OSS",
                                y_title="Product passing (%)", x_title="Relative size D/OSS (-)")
    show_chart(fig, data, key=key("chart_jaw"))
    return data


def classification_curve(inp: Inputs, r: dict[str, Any]) -> dict:
    """Chart 2 (cone): the classification function against size, d1 and d2 marked."""
    p = inp.cone_params
    rep = inp.feed.grid.rep / 1000.0
    sizes = np.geomspace(r["d1"] / 2.0, r["d2"] * 2.0, 161)
    c = classification_function(sizes, inp.css, p["alpha1"], p["alpha2"], p["n"], p["d_star"])
    points = {"Size classes": {"x": rep, "y": 100.0 * r["c"], "role": "product3"},
              "d1": {"x": [r["d1"]], "y": [0.0], "role": "extra"},
              "d2": {"x": [r["d2"]], "y": [100.0], "role": "product2"}}
    fig, data = partition_chart(sizes, {"Classification function c": {"y": 100.0 * c, "role": "product1"}},
                                points, title="Classification function: share of each size caught and "
                                              "broken again",
                                y_title="Caught and broken c (%)", x_title="Particle size (mm)")
    show_chart(fig, data, key=key("chart_classification"))
    return data


def breakage_curve(inp: Inputs) -> dict:
    """Chart 3 (cone): the breakage function B against x/y (Eq. 5.11)."""
    p = inp.cone_params
    ratios = np.geomspace(0.01, 1.0, 121)
    name = f"K {fmt(p['K'])}, n1 {fmt(p['n1'])}, n2 {fmt(p['n2'])}"
    fig, data = line_chart(ratios, {name: {"y": breakage_power(ratios, 1.0, p["K"], p["n1"], p["n2"]),
                                           "role": "product1"}},
                           "Relative size x/y (-)", "Cumulative breakage B (-)", log_x=True, log_y=True,
                           title="Breakage function B against x/y (Eq. 5.11)")
    show_chart(fig, data, key=key("chart_breakage"))
    return data


def what_if(inp: Inputs) -> pd.DataFrame:
    """P80 and the reduction ratio for settings from 0.5 to 2 times the current setting; a
    setting without an answer is left empty."""
    rows = []
    for setting in WHAT_IF_SETTINGS * inp.setting:
        try:
            _, r = inp.run(setting)
            values = (r["P80"], r["reduction_ratio"])
        except ValueError:
            values = (np.nan, np.nan)
        rows.append({f"{inp.setting_name} (mm)": setting, "P80 (mm)": values[0],
                     "Reduction ratio (-)": values[1]})
    return pd.DataFrame(rows)


def what_if_chart(inp: Inputs, r: dict[str, Any], table: pd.DataFrame) -> dict:
    """Chart 4: P80 against the setting, this crusher marked."""
    model = "Cone model" if inp.cone else JAW_MODELS[inp.jaw_model]
    series = {model: {"y": table["P80 (mm)"], "role": "product1"},
              "This crusher": {"x": [inp.setting], "y": [r["P80"]], "role": "extra", "markers": True}}
    fig, data = line_chart(table.iloc[:, 0], series, table.columns[0], "P80 (mm)",
                           title=f"What if: P80 against the {inp.setting_name}")
    show_chart(fig, data, key=key("chart_what_if"))
    return data


def class_label(grid_mm: np.ndarray, i: int) -> str:
    """Size range of class i in mm, e.g. "64.00 to 45.25"; the last class "below 2.828"."""
    if i == len(grid_mm) - 1:
        return f"below {fmt(grid_mm[i])}"
    return f"{fmt(grid_mm[i])} to {fmt(grid_mm[i + 1])}"


def class_table(inp: Inputs, streams: dict[str, Stream], r: dict[str, Any]) -> pd.DataFrame:
    """One row per size class: sizes, (cone: c and hold-up), flows and % passing."""
    feed = streams["Feed"]
    table = pd.DataFrame({"Mesh (mm)": feed.grid.meshes / 1000.0,
                          "Representative size (mm)": feed.grid.rep / 1000.0})
    if inp.cone:
        table["Caught and broken c (%)"] = 100.0 * r["c"]
        table["Hold-up m (-)"] = r["m"]
    for name, stream in streams.items():
        table[f"{name} (t/h)"] = stream.class_tph
    for name, stream in streams.items():
        table[f"{name} passing (%)"] = stream_passing(stream)
    return table


def breakage_table(feed: Stream, r: dict[str, Any]) -> pd.DataFrame:
    """The breakage matrix b: one row per progeny class, one column per parent class (mm)."""
    meshes = feed.grid.meshes / 1000.0
    labels = [class_label(meshes, i) for i in range(feed.grid.n)]
    table = pd.DataFrame(r["b"], columns=[f"Parent {label} mm" for label in labels])
    table.insert(0, "Progeny class (mm)", labels)
    return table


def stream_table(streams: dict[str, Stream]) -> pd.DataFrame:
    """Solids, water and % solids of the feed and the product."""
    return pd.DataFrame({
        "Stream": list(streams),
        "Solids (t/h)": [s.solids_tph for s in streams.values()],
        "Water (t/h)": [s.water_tph for s in streams.values()],
        "Solids by mass (%)": [s.percent_solids for s in streams.values()]})


def result_rows(inp: Inputs, streams: dict[str, Stream], r: dict[str, Any]) -> list[tuple]:
    """The crusher's results, for the table, the report and Excel."""
    rows = [("F80", r["F80"], "mm"), ("P80", r["P80"], "mm"), ("Reduction ratio", r["reduction_ratio"], ""),
            (f"Product passing the {inp.setting_name}", r["passing_setting"], "%")]
    if inp.cone:
        rows += [("d1", r["d1"], "mm"), ("d2", r["d2"], "mm")]
    else:
        rows += [("Feed median size", r["feed_d50"], "mm")]
        if inp.jaw_model == "king":
            rows += [("KU", r["KU"], ""), ("Pb", r["Pb"], ""), ("KL", r["KL"], "")]
    return rows + [("Product solids", streams["Product"].solids_tph, "t/h"),
                   ("Product water", streams["Product"].water_tph, "t/h")]


def input_rows(inp: Inputs) -> list[tuple]:
    """The settings, for the report and Excel."""
    rows = [("Feed source", st.session_state.get(page_key(FEED, "source"), ""), ""),
            ("Feed solids", inp.feed.solids_tph, "t/h"),
            ("Feed solids by mass", inp.feed.percent_solids, "%"),
            ("Crusher type", TYPES["cone" if inp.cone else "jaw"], "")]
    if inp.cone:
        rows.append(("Closed-side setting CSS", inp.css, "mm"))
        rows += [(FIELDS[name].label.rsplit(" (", 1)[0], value, "mm" if name == "d_star" else "")
                 for name, value in inp.cone_params.items()]
    else:
        rows += [("Open-side setting OSS", inp.oss, "mm"), ("Product model", JAW_MODELS[inp.jaw_model], ""),
                 ("Ore type", ore_label(inp.ore), ""), ("Product type PT", inp.pt, "")]
    if inp.capacity is not None:
        rows.append(("Rated capacity", inp.capacity, "t/h"))
    return rows


def jaw_equations(inp: Inputs, r: dict[str, Any]) -> list[dict]:
    """The jaw model's steps with their numbers (mm)."""
    sizes = {"F80": (r["F80"], "mm"), "P80": (r["P80"], "mm"), "Reduction ratio": r["reduction_ratio"]}
    if inp.jaw_model == "simple":
        return [{"label": "Product size distribution, simple form (King Eq. 5.40)", "latex": TEX["jaw_simple"],
                 "values": {"OSS": (inp.oss, "mm"), "P(OSS)": (r["passing_setting"], "%")}},
                {"label": "Reduction ratio", "latex": TEX["rr"], "values": sizes}]
    return [
        {"label": "Product type constants (King Eq. 5.35-5.39)", "latex": TEX["jaw_constants"],
         "values": {"PT": inp.pt, "KU": r["KU"], "Pb": r["Pb"], "KL": r["KL"]}},
        {"label": "Product size distribution (King Eq. 5.35-5.39)", "latex": TEX["jaw_king"],
         "values": {"OSS": (inp.oss, "mm"), "P(OSS)": (r["passing_setting"], "%")}},
        {"label": "Reduction ratio", "latex": TEX["rr"], "values": sizes},
    ]


def cone_equations(inp: Inputs, streams: dict[str, Stream], r: dict[str, Any]) -> list[dict]:
    """The cone model's steps with their numbers (mm)."""
    p = inp.cone_params
    return [
        {"label": "Classification function (King Eq. 5.46-5.53)", "latex": TEX["c"],
         "values": {"CSS": (inp.css, "mm"), "α1": p["alpha1"], "α2": p["alpha2"], "n": p["n"],
                    "d*": (p["d_star"], "mm"), "d1": (r["d1"], "mm"), "d2": (r["d2"], "mm")}},
        {"label": "Breakage function (King Eq. 5.11)", "latex": TEX["B"],
         "values": {"K": p["K"], "n1": p["n1"], "n2": p["n2"]}},
        {"label": "Breakage matrix (King Eq. 5.52-5.53)", "latex": TEX["b"],
         "values": {"Size classes": inp.feed.grid.n, "b11, coarsest class": float(r["b"][0, 0])}},
        {"label": "Hold-up and product (King Eq. 5.46-5.47)", "latex": TEX["m"],
         "values": {"Feed": (streams["Feed"].solids_tph, "t/h"),
                    "Product": (streams["Product"].solids_tph, "t/h")}},
        {"label": "Reduction ratio", "latex": TEX["rr"],
         "values": {"F80": (r["F80"], "mm"), "P80": (r["P80"], "mm"), "Reduction ratio": r["reduction_ratio"]}},
    ]


def cards(inp: Inputs, r: dict[str, Any]) -> None:
    """The four result cards."""
    kpi_row([
        Kpi("F80", r["F80"], "mm", "Size that 80 % of the feed passes."),
        Kpi("P80", r["P80"], "mm", "Size that 80 % of the product passes."),
        Kpi("Reduction ratio", r["reduction_ratio"], help="F80/P80."),
        Kpi(f"Passing the {inp.setting_name}", fmt_pct(r["passing_setting"] / 100.0),
            help=f"Share of the product finer than the {inp.setting_name} of {fmt(inp.setting, 'mm')}."),
    ])
    example_badge(key("example"), ["RG-5.2"] if inp.cone else ["RG-5.1"])


def messages(r: dict[str, Any]) -> None:
    """Warnings (model validity, capacity) and notes (parameters outside King's typical ranges)."""
    for warning in r["warnings"]:
        st.warning(unit_symbol(warning), icon=":material/warning:")
    for note in r.get("notes", []):
        st.info(note, icon=":material/info:")


def show_tables(inp: Inputs, streams: dict[str, Stream], r: dict[str, Any],
                tables: dict[str, pd.DataFrame]) -> None:
    """Table tab: the results, then each table."""
    st.markdown("**Results**")
    st.dataframe(values_table({name: (value, u) for name, value, u in result_rows(inp, streams, r)}),
                 hide_index=True, width="content")
    for name, table in tables.items():
        shown = table.rename(columns=unit_symbol)
        st.markdown(f"**{name}**")
        st.dataframe(fmt_table(shown, {c: "percent" for c in shown.columns if c.endswith("(%)")}),
                     hide_index=True, width="stretch")


def show_charts(inp: Inputs, streams: dict[str, Stream], r: dict[str, Any],
                settings_table: pd.DataFrame) -> list[dict]:
    """Charts tab: size curves; jaw: P against D/OSS; cone: classification and breakage
    functions; then the what-if."""
    charts = [size_curves(streams)]
    charts += [classification_curve(inp, r), breakage_curve(inp)] if inp.cone else [jaw_curves(inp, r)]
    return charts + [what_if_chart(inp, r, settings_table)]


def show_results(inp: Inputs) -> None:
    """Cards, the five tabs, the actions and the footer."""
    if inp.feed is None:
        empty_state(":material/hardware:", "No valid feed",
                    "Correct the feed data on the left, or press Load book example.")
        return
    start = time.perf_counter()
    try:
        product, r = inp.run()
        settings_table = what_if(inp)
    except ValueError as exc:
        show_error(exc)
        return
    streams = {"Feed": inp.feed, "Product": product}
    messages(r)
    cards(inp, r)
    tabs = result_tabs()
    with tabs.charts:
        charts = show_charts(inp, streams, r, settings_table)
    tables = {"Size classes": class_table(inp, streams, r), "Streams": stream_table(streams)}
    if inp.cone:
        tables["Breakage matrix"] = breakage_table(inp.feed, r)
    tables[f"What if {inp.setting_name}"] = settings_table
    equations = cone_equations(inp, streams, r) if inp.cone else jaw_equations(inp, r)
    with tabs.table:
        show_tables(inp, streams, r, tables)
    with tabs.equations:
        show_equations(equations)
    with tabs.notes:
        st.markdown(NOTES)
    with tabs.check:
        check_panel(CHECK_IDS)
    seconds = time.perf_counter() - start
    page_actions(PAGE, TITLE, KING_REF, input_rows(inp), result_rows(inp, streams, r), tables=tables,
                 charts=charts, check_ids=CHECK_IDS, equations=equations, sheets=tables, purpose=PURPOSE)
    model = "Cone crusher, classification and breakage" if inp.cone else \
        f"Jaw or gyratory crusher, {JAW_MODELS[inp.jaw_model]}"
    status_footer(model, KING_REF, seconds, f"{inp.setting_name} {fmt(inp.setting, 'mm')}")


page_header(TITLE, PURPOSE, KING_REF, "Comminution",
            ":material/hardware:")
settings_box, results_column = settings_panel()
with settings_box:
    inputs = settings()
with results_column:
    show_results(inputs)
