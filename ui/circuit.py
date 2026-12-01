"""Shared parts of the Flowsheet studio: number inputs, the solver settings, and the results
every solved circuit shows (convergence chart, stream table, engine equations), King
(2012) Sec. 10.3."""

from collections.abc import Callable, Mapping
from typing import Any, NamedTuple

import numpy as np
import pandas as pd
import streamlit as st

from models.flowsheet import FlowsheetResult, stream_table
from models.unit_library import Param
from models.validity import solids_volume_fraction
from ui.charts import line_chart, show_chart
from ui.diagrams import SIZE_UNITS
from ui.format import fmt_table, unit_symbol
from ui.layout import section

TOLERANCE = 1e-10
SOLVER = {"damping": 1.0, "max_passes": 500}


class Field(NamedTuple):
    """A unit input: label with unit, min, max, step, format ("" for a whole number, "toggle"
    for on/off) and help text."""

    label: str
    low: float
    high: float
    step: float
    format: str
    help: str


SOLVER_FIELDS: dict[str, Field] = {
    "damping": Field("Damping (-)", 0.05, 1.0, 0.05, "%.2f",
                     "New guess = damping × calculated + (1 − damping) × old; 1 is plain direct substitution."),
    "max_passes": Field("Largest number of passes (-)", 10, 5000, 10, "", "The solver stops after this many passes."),
}

TEX = {
    "mix": r"m_{ij}^{\,feed} = \sum_{k} m_{ij}^{(k)}, \qquad W^{feed} = \sum_k W^{(k)}",
    "ds": r"x^{(n+1)} = d\,F\!\left(x^{(n)}\right) + (1 - d)\,x^{(n)}",
    "change": r"\Delta^{(n)} = \max \frac{\left|F\!\left(x^{(n)}\right) - x^{(n)}\right|}"
              r"{\max\left(\left|F\!\left(x^{(n)}\right)\right|, \left|x^{(n)}\right|\right)} < \varepsilon",
    "cl": r"CL = \frac{\text{recycle solids}}{\text{fresh feed solids}} \times 100\ \%",
    "balance": r"\text{error} = \frac{\max\left|\text{feeds} + \text{water added} + \text{size change}"
               r" - \text{products}\right|}{\text{feeds} + \text{water added}}",
}


def param_field(p: Param) -> Field:
    """The input of a unit-library parameter (numbers and toggles only); the format shows the
    default's decimals (1 to 4)."""
    if p.kind == "bool":
        return Field(p.title, 0, 1, 1, "toggle", p.help)
    if p.kind == "int":
        return Field(p.title, p.low, p.high, 1, "", p.help)
    if p.kind != "float":
        raise ValueError(f"Parameter '{p.name}' is a {p.kind}, not a number.")
    decimals = min(max(len(repr(float(p.default)).split(".")[1].rstrip("0")), 1), 4)
    return Field(p.title, p.low, p.high, float(f"{(p.high - p.low) / 100.0:.1g}"), f"%.{decimals}f", p.help)


def widget_value(field: Field, value: Any) -> Any:
    """`value` as the type of its input: bool for a toggle, int for a whole number, else float."""
    return bool(value) if field.format == "toggle" else int(value) if not field.format else float(value)


def unit_input(field: Field, widget: str) -> Any:
    """Draw one input; returns its value as float, int or bool."""
    label = unit_symbol(field.label)
    if field.format == "toggle":
        return bool(st.toggle(label, key=widget, help=field.help))
    if not field.format:
        return int(st.number_input(label, int(field.low), int(field.high), step=int(field.step), key=widget,
                                   help=field.help))
    return float(st.number_input(label, float(field.low), float(field.high), step=float(field.step),
                                 format=field.format, key=widget, help=field.help))


def solver_settings(key: Callable[[str], str]) -> dict[str, Any]:
    """The Model section: damping and the largest number of passes (widget keys key(name))."""
    with section("Model", ":material/tune:"):
        return {name: unit_input(f, key(name)) for name, f in SOLVER_FIELDS.items()}


def solver_values(key: Callable[[str], str]) -> dict[str, Any]:
    """Session values of the solver's defaults (widget keys key(name))."""
    return {key(name): widget_value(SOLVER_FIELDS[name], value) for name, value in SOLVER.items()}


def history_chart(result: FlowsheetResult, chart_key: str) -> dict:
    """The change of each pass, log axis, with the tolerance."""
    passes = np.arange(1, result.passes + 1)
    series = {"Largest relative change": {"y": result.changes, "role": "product1"},
              "Tolerance": {"y": np.full(result.passes, TOLERANCE), "role": "extra", "dash": True}}
    fig, data = line_chart(passes, series, "Pass (-)", "Largest relative change (-)", log_y=True,
                           title="Convergence: change of the tear streams at each pass")
    show_chart(fig, data, key=chart_key)
    return data


def streams_table(result: FlowsheetResult, size_unit: str) -> pd.DataFrame:
    """The stream table with the solids by volume (%) and P80 in `size_unit`."""
    streams = stream_table(result)
    by_volume = [100.0 * solids_volume_fraction(s) if s.solids_tph + s.water_tph > 0 else np.nan
                 for s in result.streams.values()]
    streams.insert(streams.columns.get_loc("Solids by mass (%)") + 1, "Solids (% by volume)", by_volume)
    streams["P80 (um)"] = streams["P80 (um)"] / SIZE_UNITS[size_unit]
    return streams.rename(columns={"P80 (um)": f"P80 ({size_unit})"})


def passes_table(result: FlowsheetResult) -> pd.DataFrame:
    """The change of each pass."""
    return pd.DataFrame({"Pass": np.arange(1, result.passes + 1), "Change": result.changes})


def engine_equations(result: FlowsheetResult, damping: float) -> list[dict]:
    """The engine's steps (mixing, direct substitution, stopping rule) with their numbers."""
    return [
        {"label": "Mixing where several streams enter a unit (King Sec. 10.3)", "latex": TEX["mix"],
         "values": {"Tear streams": ", ".join(result.tears), "Calculation order": " → ".join(result.order)}},
        {"label": "Direct substitution on the tear streams (King Eq. 10.19), with damping d",
         "latex": TEX["ds"], "values": {"Damping d": damping, "Passes": result.passes}},
        {"label": "Change of a pass and the stopping rule", "latex": TEX["change"],
         "values": {"Last change": result.changes[-1], "Tolerance ε": TOLERANCE}},
    ]


def balance_equation(result: FlowsheetResult) -> dict:
    """The plant balance with its numbers."""
    return {"label": "Plant balance", "latex": TEX["balance"],
            "values": {"Water added": (result.water_added_tph, "t/h"), "Balance error": result.balance_error}}


def show_tables(results: pd.DataFrame, tables: Mapping[str, pd.DataFrame]) -> None:
    """Table tab: the results (from values_table), then each table."""
    st.markdown("**Results**")
    st.dataframe(results, hide_index=True, width="content")
    for name, table in tables.items():
        shown = table.rename(columns=unit_symbol)
        st.markdown(f"**{name}**")
        st.dataframe(fmt_table(shown, {c: "percent" for c in shown.columns if c.endswith("(%)")}),
                     hide_index=True, width="stretch")
