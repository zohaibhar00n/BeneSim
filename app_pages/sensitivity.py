"""Sensitivity studio: how a result of a model, a unit or a whole plant changes with its inputs.
One-way sweeps, two-way maps, tornado charts and goal seek (models/sensitivity.py) on the targets of
models/sensitivity_targets.py."""

import hashlib
import json
import math
import time
from typing import Any, NamedTuple

import numpy as np
import pandas as pd
import streamlit as st

from models.sensitivity import evaluate, goal_seek, grid, sweep, tornado
from models.sensitivity_targets import (GROUPS, Target, TargetParam, flowsheet_target, group_of, target,
                                        target_titles, unit_target)
from models.stream import Stream
from ui.charts import contour_chart, line_chart, show_chart, tornado_chart
from ui.equations import show_equations
from ui.format import fmt, fmt_table, unit_symbol
from ui.inputs import FEEDS_KEY
from ui.layout import (Kpi, check_panel, empty_state, example_badge, example_button, kpi_row, page_actions, page_header,
                       result_tabs, section, settings_panel, show_error, status_footer)
from ui.layout import answer_card as layout_answer_card
from ui.state import page_key

PAGE = "sensitivity"
TITLE = "Sensitivity studio"
PURPOSE = "How the results of a model, a unit or a whole plant change with its inputs"
KING_REF = "King (2012), the models of the chosen target"
CHECK_IDS = ["SENS-1"]
MODES = {"sweep": "One-way sweep", "map": "Two-way map", "tornado": "Tornado", "goal": "Goal seek"}
BUILDER_SPEC = "flowsheet_builder_spec"  # the flowsheet of the Flowsheet studio's Builder tab
FLOWSHEETS_KEY = "flowsheets"  # the flowsheets kept in the project: title -> spec
BUILDER, PROJECT = "builder", "project:"
CHOSEN_FEED = "chosen"
MAX_POINTS = {False: 15, True: 7}  # two-way map points per axis: single models, flowsheets
SWEEP_POINTS = {False: (3, 41, 11), True: (3, 11, 5)}  # (min, max, start) points of a sweep
MAX_SWEEP_METRICS = 3
TORNADO_PARAMS = 6  # parameters a flowsheet tornado starts with
GOAL_TOL = {False: 1e-10, True: 1e-6}  # goal-seek tolerance as a share of the search range
SIZE_UNITS = ("um", "mm")  # parameters in these units are drawn on log axes
EXAMPLE_SCOPE = "tool:bond"
EXAMPLE = {
    "group": GROUPS[0], f"target|{GROUPS[0]}": "tool:bond", "mode": "goal",
    f"goal_param|{EXAMPLE_SCOPE}": "P80", f"lo|{EXAMPLE_SCOPE}|P80": 50.0, f"hi|{EXAMPLE_SCOPE}|P80": 500.0,
    f"goal_metric|{EXAMPLE_SCOPE}": "energy", f"goal_target|{EXAMPLE_SCOPE}|energy": 10.8,
}
TEX = {
    "sweep": r"y_k = f\left(x_1, \ldots, x_i = v_k, \ldots, x_n\right), \qquad k = 1, \ldots, N",
    "map": r"z_{jk} = f\left(x_a = u_j,\; x_b = v_k\right), \quad \text{the other inputs at their base values}",
    "tornado": r"y^{\pm}_i = f\left(x_i^0\,(1 \pm s)\right), \qquad \text{swing}_i = \left|y^{+}_i - y^{-}_i\right|",
    "goal": r"g(x) = f(x) - y^{*} = 0, \qquad x_{lo} \le x \le x_{hi}, \qquad g(x_{lo})\,g(x_{hi}) \le 0",
}
NOTES = """
- **Studies (Prompt 17):** a one-way sweep changes one input over a range; a two-way map changes
  two; a tornado changes each input by -/+ the step around its base value, one at a time, and
  sorts the inputs by the swing of the result; goal seek finds the input that gives a target
  result with Brent's method (scipy.optimize.brentq).
- **No result:** a run that the model refuses (for example an overloaded thickener, or a value
  outside an input's range) is recorded as "no result" and drawn as a gap, never as zero; the
  Table tab gives the reason.
- **Goal seek** needs the target between the results at the two ends of the range; otherwise it
  stops and gives both values, so that a wider range can be tried. It finds one answer in the range.
- **Map size:** up to 15 x 15 points for a single model or unit and 7 x 7 for a flowsheet, as
  each point of a flowsheet is a full solution of the plant.
"""


def key(name: str) -> str:
    """Widget key on this page."""
    return page_key(PAGE, name)


def lowered(text: str) -> str:
    """A label inside a sentence: first letter in lower case unless the word is an abbreviation
    (e.g. "Specific energy W" -> "specific energy W", "AUF" stays)."""
    return text if len(text) < 2 or text[1].isupper() or text[1].isdigit() else text[0].lower() + text[1:]


def keep_hidden_inputs() -> None:
    """Keep the inputs of the other modes and targets: Streamlit forgets the value of a widget that
    a run does not draw, so each stored input is written back (study inputs have "|" in their key)."""
    for name in list(st.session_state.keys()):
        if str(name).startswith(f"{PAGE}_") and ("|" in str(name) or name in (key("group"), key("mode"))):
            st.session_state[name] = st.session_state[name]


class Choice(NamedTuple):
    """The chosen target: registry key (or builder / project key), payload (JSON of a library feed or
    of a builder spec, empty for a registered target) and the scope of its widget keys."""

    key: str
    payload: str
    scope: str


@st.cache_resource(max_entries=32, show_spinner=False)
def resolve(ref: str, payload: str) -> Target:
    """The Target of a choice (built once per choice)."""
    if not payload:
        return target(ref)
    data = json.loads(payload)
    if ref.startswith("unit:"):
        return unit_target(ref.removeprefix("unit:"), Stream.from_dict(data["stream"]), data["name"])
    title = "Builder flowsheet" if ref == BUILDER else ref.removeprefix(PROJECT)
    return flowsheet_target(data, ref, title)


def digest(text: str) -> str:
    """A short fingerprint of a payload, so that widget keys change when the flowsheet does."""
    return hashlib.md5(text.encode("utf-8")).hexdigest()[:8]


# ---- cached studies ---------------------------------------------------------------------------


@st.cache_data(max_entries=64, show_spinner=False)
def base_values(ref: str, payload: str, base_json: str, metrics: tuple[str, ...], size: float) -> tuple[dict, str]:
    """Every chosen metric at the base case, and a note when there is no result."""
    t = resolve(ref, payload)
    return evaluate(t.run, json.loads(base_json), {m: t.metric(m, size) for m in metrics})


@st.cache_data(max_entries=64, show_spinner=False)
def cached_sweep(ref: str, payload: str, base_json: str, name: str, values: tuple[float, ...],
                 metrics: tuple[str, ...], size: float) -> pd.DataFrame:
    """A one-way sweep (models/sensitivity.sweep)."""
    t = resolve(ref, payload)
    return sweep(t.run, json.loads(base_json), name, values, {m: t.metric(m, size) for m in metrics})


@st.cache_data(max_entries=256, show_spinner=False)
def map_row(ref: str, payload: str, base_json: str, name1: str, value1: float, name2: str,
            values2: tuple[float, ...], metric: str, size: float) -> tuple[list[float], list[str]]:
    """One row of a two-way map (models/sensitivity.grid with one value of the first input)."""
    t = resolve(ref, payload)
    row = grid(t.run, json.loads(base_json), name1, [value1], name2, values2, t.metric(metric, size))
    return [float(v) for v in row.values[0]], row.notes


@st.cache_data(max_entries=64, show_spinner=False)
def cached_tornado(ref: str, payload: str, base_json: str, names: tuple[str, ...], metric: str, step: float,
                   size: float) -> tuple[pd.DataFrame | None, str]:
    """A tornado table (models/sensitivity.tornado), or None and the reason."""
    t = resolve(ref, payload)
    try:
        return tornado(t.run, json.loads(base_json), names, t.metric(metric, size), step), ""
    except ValueError as exc:
        return None, str(exc)


@st.cache_data(max_entries=64, show_spinner=False)
def cached_goal(ref: str, payload: str, base_json: str, name: str, lo: float, hi: float, metric: str,
                goal: float, tol: float, size: float) -> tuple[float | None, str]:
    """The goal-seek answer (models/sensitivity.goal_seek), or None and the reason."""
    t = resolve(ref, payload)
    try:
        return goal_seek(t.run, json.loads(base_json), name, lo, hi, t.metric(metric, size), goal, tol), ""
    except ValueError as exc:
        return None, str(exc)


# ---- settings ---------------------------------------------------------------------------------


def keep_valid(widget: str, options: list[str]) -> None:
    """Drop a stored choice that is no longer an option."""
    if st.session_state.get(widget) not in options:
        st.session_state.pop(widget, None)


def flowsheet_choices() -> dict[str, tuple[str, str]]:
    """Flowsheet targets: {key: (title, payload)} of the templates, the builder flowsheet and the
    project's flowsheets."""
    titles = target_titles()
    choices = {k: (title, "") for k, title in titles.items() if group_of(k) == GROUPS[2]}
    if BUILDER_SPEC in st.session_state:
        choices[BUILDER] = ("Builder flowsheet (Flowsheet studio)", json.dumps(st.session_state[BUILDER_SPEC]))
    for name, spec in st.session_state.get(FLOWSHEETS_KEY, {}).items():
        choices[PROJECT + name] = (f"Project flowsheet: {name}", json.dumps(spec))
    return choices


def target_choice() -> Choice:
    """The Target section: group, target and, for a unit, its feed."""
    with section("Target", ":material/target:"):
        group = st.segmented_control("Group", list(GROUPS), required=True, key=key("group"),
                                     help="A tool page's model with its book example, a unit of the flowsheet "
                                          "library with a chosen feed, or a whole flowsheet.")
        if group == GROUPS[2]:
            choices = flowsheet_choices()
        else:
            choices = {k: (title, "") for k, title in target_titles().items() if group_of(k) == group}
        widget = key(f"target|{group}")
        keep_valid(widget, list(choices))
        ref = st.selectbox("Target", list(choices), format_func=lambda k: choices[k][0], key=widget,
                           help="The model, unit or plant to study.")
        payload = choices[ref][1]
        scope = ref if not payload else f"{ref}|{digest(payload)}"
        if group == GROUPS[1]:
            payload, scope = unit_feed(ref)
    return Choice(ref, payload, scope)


def unit_feed(ref: str) -> tuple[str, str]:
    """The feed of a unit target: its chosen feed or a feed of the project's library; returns
    (payload, scope)."""
    library = st.session_state.get(FEEDS_KEY, {})
    options = [CHOSEN_FEED, *library]
    widget = key(f"feed|{ref}")
    keep_valid(widget, options)
    feed = st.selectbox("Feed", options, key=widget,
                        format_func=lambda f: "Chosen feed of the unit" if f == CHOSEN_FEED else f"Library: {f}",
                        help="The feed the unit treats; the Library page lists the project's feeds.")
    if feed == CHOSEN_FEED:
        return "", ref
    payload = json.dumps({"name": feed, "stream": library[feed]["stream"].to_dict()})
    return payload, f"{ref}|{digest(payload)}"


def step_of(p: TargetParam) -> float:
    """A step for the number input of parameter `p`: about a tenth of its starting value."""
    if p.integer:
        return 1.0
    scale = abs(p.default) or (p.high - p.low)
    return float(10.0 ** math.floor(math.log10(scale)) / 10.0) if scale > 0 else 0.01


def param_input(p: TargetParam, label: str, widget: str, value: float, help_text: str) -> float:
    """A number input of parameter `p` with its unit in the label, inside its min and max."""
    st.session_state.setdefault(widget, int(value) if p.integer else float(value))
    if p.integer:
        return float(st.number_input(unit_symbol(label), int(p.low), int(p.high), step=1, key=widget,
                                     help=help_text))
    return float(st.number_input(unit_symbol(label), float(p.low), float(p.high), step=step_of(p), format="%.5g",
                                 key=widget, help=help_text))


def base_case(t: Target, scope: str) -> dict[str, float]:
    """The Base case section: every parameter's base value."""
    with st.expander("Base case", expanded=False, icon=":material/tune:"):
        st.caption("The values the study starts from; the study changes one or two of them.")
        return {p.name: param_input(p, p.title, key(f"base|{scope}|{p.name}"), p.default,
                                    f"Base value; allowed {p.low:g} to {p.high:g}.") for p in t.params}


def range_inputs(t: Target, name: str, scope: str, base: dict[str, float]) -> tuple[float, float]:
    """From and to of parameter `name` (keys shared by all modes)."""
    p = t.param(name)
    low, high = p.sweep_range()
    if not low <= base[name] <= high:
        low, high = min(low, base[name]), max(high, base[name])
    left, right = st.columns(2)
    with left:
        lo = param_input(p, f"From ({p.unit})", key(f"lo|{scope}|{name}"), low, f"Low end of {p.label}.")
    with right:
        hi = param_input(p, f"To ({p.unit})", key(f"hi|{scope}|{name}"), high, f"High end of {p.label}.")
    return lo, hi


def choose_param(t: Target, label: str, widget: str, start: int = 0, exclude: str = "") -> str:
    """A selectbox of the target's parameters."""
    names = [p.name for p in t.params if p.name != exclude]
    keep_valid(widget, names)
    st.session_state.setdefault(widget, names[min(start, len(names) - 1)])
    return st.selectbox(label, names, key=widget, format_func=lambda n: unit_symbol(t.param(n).title),
                        help="The input the study changes.")


def choose_metric(t: Target, label: str, widget: str) -> str:
    """A selectbox of the target's metrics."""
    names = [m.name for m in t.metrics]
    keep_valid(widget, names)
    return st.selectbox(label, names, key=widget, format_func=lambda n: unit_symbol(t.metric_def(n).title),
                        help="The result the study looks at.")


class Study(NamedTuple):
    """The chosen study: mode, target, choice, base values, size for % passing and the mode's
    settings (a dict)."""

    mode: str
    target: Target
    choice: Choice
    base: dict[str, float]
    size: float
    settings: dict[str, Any]

    @property
    def base_json(self) -> str:
        """The base values as JSON (a hashable argument of the cached studies)."""
        return json.dumps(self.base, sort_keys=True)

    def args(self) -> tuple[str, str, str]:
        """(target key, payload, base JSON): the first arguments of every cached study."""
        return self.choice.key, self.choice.payload, self.base_json


def sweep_settings(t: Target, scope: str, base: dict[str, float]) -> dict[str, Any]:
    """One-way sweep: input, range, points and up to three metrics."""
    name = choose_param(t, "Input to change", key(f"sweep_param|{scope}"))
    lo, hi = range_inputs(t, name, scope, base)
    low, high, start = SWEEP_POINTS[t.flowsheet]
    st.session_state.setdefault(key(f"sweep_points|{scope}"), start)
    points = st.slider("Points", low, high, key=key(f"sweep_points|{scope}"),
                       help="Values from From to To, evenly spaced.")
    names = [m.name for m in t.metrics]
    widget = key(f"sweep_metrics|{scope}")
    st.session_state[widget] = [m for m in st.session_state.get(widget, names[:1]) if m in names] or names[:1]
    metrics = st.multiselect("Results", names, key=widget, max_selections=MAX_SWEEP_METRICS,
                             format_func=lambda n: unit_symbol(t.metric_def(n).title),
                             help="One to three results; each gets its own chart.")
    return {"name": name, "lo": lo, "hi": hi, "points": points, "metrics": metrics or names[:1]}


def map_settings(t: Target, scope: str, base: dict[str, float]) -> dict[str, Any]:
    """Two-way map: two inputs with their ranges, points per axis and one metric."""
    first = choose_param(t, "First input (x axis)", key(f"map_param1|{scope}"))
    lo1, hi1 = range_inputs(t, first, scope, base)
    second = choose_param(t, "Second input (y axis)", key(f"map_param2|{scope}"), 1, exclude=first)
    lo2, hi2 = range_inputs(t, second, scope, base)
    most = MAX_POINTS[t.flowsheet]
    st.session_state.setdefault(key(f"map_points|{scope}"), 5 if t.flowsheet else 7)
    points = st.slider("Points per axis", 3, most, key=key(f"map_points|{scope}"),
                       help=f"Up to {most} x {most} points; each point is one run of the model.")
    metric = choose_metric(t, "Result", key(f"map_metric|{scope}"))
    return {"name1": first, "lo1": lo1, "hi1": hi1, "name2": second, "lo2": lo2, "hi2": hi2, "points": points,
            "metrics": [metric]}


def tornado_settings(t: Target, scope: str) -> dict[str, Any]:
    """Tornado: the inputs, the step and one metric."""
    names = [p.name for p in t.params]
    widget = key(f"tornado_params|{scope}")
    start = names[:TORNADO_PARAMS] if t.flowsheet else names
    st.session_state[widget] = [n for n in st.session_state.get(widget, start) if n in names] or start
    chosen = st.multiselect("Inputs", names, key=widget, format_func=lambda n: unit_symbol(t.param(n).title),
                            help="Each input is changed alone, the others stay at their base values.")
    st.session_state.setdefault(key(f"tornado_step|{scope}"), 10)
    step = st.slider("Step (%)", 1, 50, key=key(f"tornado_step|{scope}"),
                     help="Each input goes to its base value x (1 - step) and x (1 + step).")
    metric = choose_metric(t, "Result", key(f"tornado_metric|{scope}"))
    return {"names": chosen or names[:1], "step": step / 100.0, "metrics": [metric]}


def goal_settings(t: Target, choice: Choice, base: dict[str, float]) -> dict[str, Any]:
    """Goal seek: the input, its search range, the metric, its size and the target value (the
    base case's value to start with)."""
    name = choose_param(t, "Input to find", key(f"goal_param|{choice.scope}"))
    lo, hi = range_inputs(t, name, choice.scope, base)
    metric = choose_metric(t, "Result", key(f"goal_metric|{choice.scope}"))
    size = size_input(t, choice.scope, [metric])
    m = t.metric_def(metric)
    widget = key(f"goal_target|{choice.scope}|{metric}")
    if widget not in st.session_state:
        values, _ = base_values(choice.key, choice.payload, json.dumps(base, sort_keys=True), (metric,), size)
        st.session_state[widget] = values[metric] if math.isfinite(values[metric]) else 0.0
    value = float(st.session_state[widget])
    step = float(10.0 ** math.floor(math.log10(abs(value))) / 10.0) if value else 0.1
    goal = st.number_input(unit_symbol(f"Target value ({m.unit})"), step=step, format="%.6g", key=widget,
                           help=f"The {lowered(m.label)} wanted; goal seek finds the input that gives it.")
    return {"name": name, "lo": lo, "hi": hi, "goal": float(goal), "metrics": [metric], "size": size}


def size_input(t: Target, scope: str, metrics: list[str]) -> float:
    """The size for % passing results, when a chosen result needs one."""
    if not any(t.metric_def(m).uses_size for m in metrics):
        return t.passing_size_um
    widget = key(f"size|{scope}")
    st.session_state.setdefault(widget, float(t.passing_size_um))
    return float(st.number_input(unit_symbol("Size for % passing (um)"), 0.01, 1e7, step=10.0, format="%.5g",
                                 key=widget, help="The size whose % passing the result gives; it must lie "
                                                  "within the stream's size data."))


def settings() -> Study:
    """The settings panel: book example, target, base case and the study."""
    keep_hidden_inputs()
    example_button(key("example"), {key(name): value for name, value in EXAMPLE.items()})
    st.session_state.setdefault(key("group"), GROUPS[0])
    choice = target_choice()
    try:
        t = resolve(choice.key, choice.payload)
    except ValueError as exc:
        show_error(exc)
        st.stop()
    base = base_case(t, choice.scope)
    with section("Study", ":material/query_stats:"):
        st.session_state.setdefault(key("mode"), "sweep")
        mode = st.segmented_control("Mode", list(MODES), format_func=MODES.get, required=True, key=key("mode"),
                                    help="One-way sweep, two-way map, tornado or goal seek.")
        if mode == "sweep":
            chosen = sweep_settings(t, choice.scope, base)
        elif mode == "map":
            chosen = map_settings(t, choice.scope, base)
        elif mode == "tornado":
            chosen = tornado_settings(t, choice.scope)
        else:
            chosen = goal_settings(t, choice, base)
        size = chosen["size"] if mode == "goal" else size_input(t, choice.scope, chosen["metrics"])
    return Study(mode, t, choice, base, size, chosen)


# ---- results ----------------------------------------------------------------------------------


def study_values(lo: float, hi: float, points: int, integer: bool) -> tuple[float, ...]:
    """`points` evenly spaced values from lo to hi (whole numbers, without repeats, for a
    whole-number input)."""
    values = np.linspace(lo, hi, points)
    return tuple(float(v) for v in (np.unique(np.round(values)) if integer else values))


def ready(study: Study) -> bool:
    """True when the results may be shown: at once for a quick study, after the primary Run button
    for a flowsheet or a two-way map (the result stays shown until an input changes)."""
    if not (study.target.flowsheet or study.mode == "map"):
        return True
    signature = json.dumps([study.mode, study.args(), study.settings, study.size], sort_keys=True, default=str)
    if st.button("Run", type="primary", icon=":material/play_arrow:", key=key("run"),
                 help="Run the study; each point solves the model once, so this can take a while."):
        st.session_state[key("ran")] = signature
    if st.session_state.get(key("ran")) == signature:
        return True
    empty_state(":material/play_arrow:", "Press Run",
                "This study runs the model many times; press Run to start it. Results are kept for the same inputs.")
    return False


def busy(study: Study, label: str) -> Any:
    """st.status around a slow study (a flowsheet), a plain container otherwise."""
    return st.status(label, expanded=False) if study.target.flowsheet else st.container()


def labels(t: Target, names: list[str]) -> dict[str, str]:
    """Column titles with units for parameter and metric names."""
    titles = {p.name: p.title for p in t.params} | {m.name: m.title for m in t.metrics}
    return {n: unit_symbol(titles.get(n, n)) for n in names}


def log_axis(p: TargetParam, lo: float) -> bool:
    """Log axis for a particle size input with a positive range."""
    return p.unit in SIZE_UNITS and lo > 0


def base_rows(study: Study) -> list[tuple]:
    """Target, mode and every base value, for the report and Excel."""
    t = study.target
    return [("Target", t.title, ""), ("Mode", MODES[study.mode], ""),
            *[(f"Base {p.label}", study.base[p.name], p.unit) for p in t.params]]


def no_result_note(count: int, what: str = "points") -> None:
    """An info line when some runs gave no result."""
    if count:
        st.info(f"{count} {what} gave no result; they are gaps in the charts, and the Table tab gives the reason.",
                icon=":material/info:")


def footer(study: Study, start: float) -> None:
    """The status footer of a study."""
    status_footer(f"Sensitivity study, {MODES[study.mode].lower()}", study.target.king_ref,
                  time.perf_counter() - start, unit_symbol(study.target.title))


def notes_tab(t: Target) -> None:
    """Model notes: the target's model and reference, its assumptions, then the studies."""
    st.markdown(f"- **Target:** {unit_symbol(t.title)}, {t.king_ref}." + (f" {unit_symbol(t.note)}" if t.note else ""))
    st.markdown(NOTES)


def common_tabs(tabs: Any, t: Target, equations: list[dict]) -> None:
    """The Equations, Model notes and Book check tabs of every study."""
    with tabs.equations:
        show_equations(equations)
    with tabs.notes:
        notes_tab(t)
    with tabs.check:
        check_panel(CHECK_IDS)


def actions(study: Study, results: list[tuple], tables: dict[str, pd.DataFrame], charts: list[dict],
            equations: list[dict], settings_rows: list[tuple]) -> None:
    """page_actions for a study's result."""
    page_actions(PAGE, TITLE, study.target.king_ref, base_rows(study) + settings_rows, results, tables=tables,
                 charts=charts, check_ids=CHECK_IDS, equations=equations, sheets=tables, purpose=PURPOSE)


def cards(results: list[tuple]) -> None:
    """3 to 5 result cards; the count of points without result turns amber above 0."""
    kpi_row([Kpi(n, v, u, color="warning" if n == GAPS and v else "") for n, v, u in results])
    example_badge(key("example"), CHECK_IDS)


GAPS = "Points without result"


def sweep_chart(study: Study, table: pd.DataFrame, name: str, metric: str, base: dict, index: int,
                extra: dict | None = None) -> dict:
    """A line of `metric` against parameter `name` (gaps for no result), the base case marked."""
    t = study.target
    p, m = t.param(name), t.metric_def(metric)
    series = {unit_symbol(m.label): {"y": table[metric].to_numpy(float), "role": "product1"},
              "Base case": {"x": [study.base[name]], "y": [base.get(metric, math.nan)], "role": "extra",
                            "markers": True}, **(extra or {})}
    fig, data = line_chart(table[name].to_numpy(float), series, p.title, m.title,
                           log_x=log_axis(p, float(table[name].min())), title=f"{m.label} against {lowered(p.label)}")
    show_chart(fig, data, key=key(f"chart_{study.mode}_{index}"))
    return data


def show_sweep(study: Study) -> None:
    """One-way sweep: cards, a line chart per result with the base case marked, and the table."""
    start, t, s = time.perf_counter(), study.target, study.settings
    p = t.param(s["name"])
    values = study_values(s["lo"], s["hi"], s["points"], p.integer)
    with busy(study, "Running the sweep"):
        table = cached_sweep(*study.args(), s["name"], values, tuple(s["metrics"]), study.size)
        base, note = base_values(*study.args(), tuple(s["metrics"]), study.size)
    first, m = s["metrics"][0], t.metric_def(s["metrics"][0])
    gaps = int(table[s["metrics"]].isna().any(axis=1).sum())
    if note:
        st.warning(f"The base case gives {unit_symbol(note)}.", icon=":material/warning:")
    no_result_note(gaps)
    results = [(f"Base {p.label}", study.base[s["name"]], p.unit), (f"{m.label} at the base case", base[first], m.unit),
               (f"Lowest {lowered(m.label)}", table[first].min(), m.unit),
               (f"Highest {lowered(m.label)}", table[first].max(), m.unit), (GAPS, gaps, "")]
    cards(results)
    tabs = result_tabs()
    with tabs.charts:
        charts = [sweep_chart(study, table, s["name"], metric, base, i) for i, metric in enumerate(s["metrics"])]
    shown = table.rename(columns=labels(t, [s["name"], *s["metrics"]]))
    with tabs.table:
        st.dataframe(fmt_table(shown), hide_index=True, width="stretch")
    equations = [{"label": "One-way sweep (Prompt 17)", "latex": TEX["sweep"],
                  "values": {"Input xi": unit_symbol(p.title), "From": (s["lo"], p.unit), "To": (s["hi"], p.unit),
                             "Points N": len(values)}}]
    common_tabs(tabs, t, equations)
    settings_rows = [("Input changed", p.label, ""), ("From", s["lo"], p.unit), ("To", s["hi"], p.unit),
                     ("Points", len(values), "")]
    actions(study, results, {"Sweep": shown}, charts, equations, settings_rows)
    footer(study, start)


def run_map(study: Study, v1: tuple[float, ...], v2: tuple[float, ...]) -> tuple[np.ndarray, list[str]]:
    """The two-way map row by row (each row cached) with a progress bar and, after the first
    row, an estimate of the time left."""
    s, rows, notes = study.settings, [], []
    with st.status("Running the two-way map", expanded=True) as status:
        bar = st.progress(0.0, text=f"Row 1 of {len(v1)}")
        start = time.perf_counter()
        for i, value in enumerate(v1):
            row, row_notes = map_row(*study.args(), s["name1"], value, s["name2"], v2, s["metrics"][0], study.size)
            rows.append(row)
            notes += row_notes
            done, elapsed = i + 1, time.perf_counter() - start
            left = elapsed / done * (len(v1) - done)
            bar.progress(done / len(v1), text=f"Row {done} of {len(v1)} done" +
                         (f", about {fmt(left, 's')} left" if done < len(v1) else ""))
        status.update(label=f"Two-way map: {len(v1) * len(v2)} points in {fmt(time.perf_counter() - start, 's')}",
                      state="complete", expanded=False)
    return np.array(rows, dtype=float), notes


def map_table(study: Study, v1: tuple[float, ...], v2: tuple[float, ...], z: np.ndarray) -> pd.DataFrame:
    """The map as a long table: first input, second input and the result."""
    s, t = study.settings, study.target
    a, b = np.meshgrid(v1, v2, indexing="ij")
    table = pd.DataFrame({s["name1"]: a.ravel(), s["name2"]: b.ravel(), s["metrics"][0]: z.ravel()})
    return table.rename(columns=labels(t, list(table.columns)))


def show_map(study: Study) -> None:
    """Two-way map: cards, a contour map with the base case marked, and the table."""
    start, t, s = time.perf_counter(), study.target, study.settings
    p1, p2, m = t.param(s["name1"]), t.param(s["name2"]), t.metric_def(s["metrics"][0])
    v1 = study_values(s["lo1"], s["hi1"], s["points"], p1.integer)
    v2 = study_values(s["lo2"], s["hi2"], s["points"], p2.integer)
    z, notes = run_map(study, v1, v2)
    base, _ = base_values(*study.args(), (m.name,), study.size)
    gaps = int(np.isnan(z).sum())
    no_result_note(gaps)
    found = z[~np.isnan(z)]
    results = [(f"{m.label} at the base case", base[m.name], m.unit),
               (f"Lowest {lowered(m.label)}", found.min() if found.size else math.nan, m.unit),
               (f"Highest {lowered(m.label)}", found.max() if found.size else math.nan, m.unit), (GAPS, gaps, "")]
    cards(results)
    tabs = result_tabs()
    with tabs.charts:
        fig, data = contour_chart(v1, v2, z.T, [study.base[p1.name], study.base[p2.name]], p1.title, p2.title,
                                  m.title, f"{m.label}: two-way map", log_x=log_axis(p1, v1[0]),
                                  log_y=log_axis(p2, v2[0]))
        show_chart(fig, data, key=key("chart_map"))
    table = map_table(study, v1, v2, z)
    with tabs.table:
        st.dataframe(fmt_table(table), hide_index=True, width="stretch", height=320)
        if notes:
            with st.expander(GAPS, expanded=False, icon=":material/info:"):
                for line in notes:
                    st.caption(unit_symbol(line))
    equations = [{"label": "Two-way map (Prompt 17)", "latex": TEX["map"],
                  "values": {"Input xa": unit_symbol(p1.title), "Input xb": unit_symbol(p2.title),
                             "Points": f"{len(v1)} x {len(v2)}"}}]
    common_tabs(tabs, t, equations)
    settings_rows = [("First input", p1.label, ""), ("From", s["lo1"], p1.unit), ("To", s["hi1"], p1.unit),
                     ("Second input", p2.label, ""), ("From", s["lo2"], p2.unit), ("To", s["hi2"], p2.unit),
                     ("Points per axis", s["points"], "")]
    actions(study, results, {"Two-way map": table}, [data], equations, settings_rows)
    footer(study, start)


TORNADO_COLUMNS = {"parameter": "Input", "low_value": "Low value", "high_value": "High value",
                   "base_metric": "Base result", "metric_low": "Result at low", "metric_high": "Result at high",
                   "change_low": "Change at low", "change_high": "Change at high", "swing": "Swing"}


def show_tornado(study: Study) -> None:
    """Tornado: cards, horizontal bars of the change at the low and high values, and the table."""
    start, t, s = time.perf_counter(), study.target, study.settings
    m = t.metric_def(s["metrics"][0])
    with busy(study, "Running the tornado"):
        table, error = cached_tornado(*study.args(), tuple(s["names"]), m.name, s["step"], study.size)
    if table is None:
        show_error(ValueError(error))
        return
    names = [unit_symbol(t.param(n).label) for n in table["parameter"]]
    step = fmt(100.0 * s["step"], "%")
    no_result_note(int(table["swing"].isna().sum()), "inputs")
    results = [(f"{m.label} at the base case", table["base_metric"].iloc[0], m.unit), ("Largest swing", names[0], ""),
               (f"Swing of {names[0]}", table["swing"].iloc[0], m.unit), ("Inputs studied", len(table), "")]
    cards(results)
    tabs = result_tabs()
    with tabs.charts:
        fig, data = tornado_chart(names, table["change_low"].to_numpy(float), table["change_high"].to_numpy(float),
                                  f"Input at -{step}", f"Input at +{step}", f"Change in {lowered(m.label)} ({m.unit})",
                                  f"Tornado: change in {lowered(m.label)} for -/+ {step} of each input")
        show_chart(fig, data, key=key("chart_tornado"))
    shown = table.assign(parameter=[unit_symbol(t.param(n).title) for n in table["parameter"]])
    shown = shown.drop(columns="base_value").rename(columns=TORNADO_COLUMNS)
    with tabs.table:
        st.dataframe(fmt_table(shown), hide_index=True, width="stretch")
    equations = [{"label": "Tornado (Prompt 17)", "latex": TEX["tornado"],
                  "values": {"Step s": (100.0 * s["step"], "%"), "Base result": (table["base_metric"].iloc[0], m.unit)}}]
    common_tabs(tabs, t, equations)
    actions(study, results, {"Tornado": shown}, [data], equations,
            [("Step", 100.0 * s["step"], "%"), ("Result", m.label, "")])
    footer(study, start)


def seek(study: Study, tol: float) -> tuple[float | None, str]:
    """The goal-seek answer of the study, or None and the reason."""
    s = study.settings
    if not s["lo"] < s["hi"]:
        return None, f"The search range needs From below To; got {s['lo']:g} to {s['hi']:g}."
    return cached_goal(*study.args(), s["name"], s["lo"], s["hi"], s["metrics"][0], s["goal"], tol, study.size)


def answer_card(p: TargetParam, label: str, answer: float) -> None:
    """The goal-seek answer in a large card with the teal top edge (ui/layout.answer_card)."""
    layout_answer_card(unit_symbol(label), fmt(answer, p.unit), "Found with Brent's method (scipy.optimize.brentq).")


def show_goal(study: Study) -> None:
    """Goal seek: the answer in a large card, cards with the achieved result, and a sweep chart with
    the target line."""
    start, t, s = time.perf_counter(), study.target, study.settings
    p, m = t.param(s["name"]), t.metric_def(s["metrics"][0])
    tol = GOAL_TOL[t.flowsheet] * (s["hi"] - s["lo"])
    with busy(study, "Seeking the goal"):
        answer, error = seek(study, tol)
    if answer is None:
        show_error(ValueError(error))
        return
    achieved, _ = base_values(study.choice.key, study.choice.payload,
                              json.dumps({**study.base, p.name: answer}, sort_keys=True), (m.name,), study.size)
    answer_card(p, f"{p.label} that gives a {lowered(m.label)} of {fmt(s['goal'], m.unit)}", answer)
    results = [(p.label, answer, p.unit), (f"Achieved {lowered(m.label)}", achieved[m.name], m.unit),
               (f"Target {lowered(m.label)}", s["goal"], m.unit), ("Search from", s["lo"], p.unit),
               ("Search to", s["hi"], p.unit)]
    cards(results[1:])
    values = study_values(s["lo"], s["hi"], SWEEP_POINTS[t.flowsheet][2 if t.flowsheet else 1] // 2 + 1, p.integer)
    with busy(study, "Drawing the sweep"):
        table = cached_sweep(*study.args(), p.name, values, (m.name,), study.size)
        base, _ = base_values(*study.args(), (m.name,), study.size)
    tabs = result_tabs()
    with tabs.charts:
        extra = {"Target": {"x": [s["lo"], s["hi"]], "y": [s["goal"], s["goal"]], "role": "feed", "dash": True},
                 "Answer": {"x": [answer], "y": [achieved[m.name]], "role": "product2", "markers": True}}
        charts = [sweep_chart(study, table, p.name, m.name, base, 0, extra)]
    shown = table.rename(columns=labels(t, [p.name, m.name]))
    with tabs.table:
        st.dataframe(fmt_table(shown), hide_index=True, width="stretch")
    equations = [{"label": "Goal seek, Brent's method (Prompt 17)", "latex": TEX["goal"],
                  "values": {"x lo": (s["lo"], p.unit), "x hi": (s["hi"], p.unit), "y*": (s["goal"], m.unit),
                             "x": (answer, p.unit), "Tolerance in x": (tol, p.unit)}}]
    common_tabs(tabs, t, equations)
    actions(study, results, {"Goal seek sweep": shown}, charts, equations,
            [("Input to find", p.label, ""), ("Result", m.label, ""), ("Target value", s["goal"], m.unit)])
    footer(study, start)


SHOW = {"sweep": show_sweep, "map": show_map, "tornado": show_tornado, "goal": show_goal}


def show_results(study: Study) -> None:
    """The results of the chosen study, after Run when it is slow."""
    if not ready(study):
        return
    try:
        SHOW[study.mode](study)
    except ValueError as exc:
        show_error(exc)


page_header(TITLE, PURPOSE, KING_REF, "Plant", ":material/tune:")
settings_box, results_column = settings_panel()
with settings_box:
    inputs = settings()
with results_column:
    show_results(inputs)
