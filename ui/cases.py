"""Saved cases: named snapshots of a page's inputs and results, and their comparison for the
Case manager page (Prompt 16).

A case is a plain dict: page, name, inputs and results ({"name", "value", "unit"} rows),
charts (the plain data of ui/charts.py) and time. The comparison functions take a list of
cases of one tool; the first case is the base.
"""

import math
import numbers
import uuid
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any

import pandas as pd
import streamlit as st

from ui.format import fmt, unit_symbol
from ui.report import RowsInput, as_rows
from ui.state import to_plain
from ui.theme import COLORS, SERIES_ORDER

CASES_KEY = "cases"
KEY_RESULTS = 3  # key results shown in the case table
OVERLAY_KINDS = ("line", "bar")  # chart kinds that can be drawn over each other
DASHES = ("solid", "dash", "dot", "dashdot")  # one dash style per series of a case
QUANTITY, UNIT, CHANGED = "Quantity", "Unit", "Changed"


def save_case(page: str, name: str, inputs: RowsInput | None, results: RowsInput | None,
              charts: Sequence[Mapping[str, Any]] | None = None) -> dict[str, Any]:
    """Store a named case in st.session_state["cases"] as a plain dict and return it."""
    if not name.strip():
        raise ValueError("Case name is empty: type a name for the case, e.g. 'Base case'.")
    case = to_plain({
        "page": page,
        "name": name.strip(),
        "inputs": as_rows(inputs),
        "results": as_rows(results),
        "charts": list(charts or []),
        "time": datetime.now().isoformat(timespec="seconds"),
    })
    st.session_state.setdefault(CASES_KEY, []).append(case)
    st.toast(f"Case saved: {case['name']}", icon=":material/bookmark_added:")
    return case


# ---- the store ---------------------------------------------------------------------------------


def stored_cases() -> list[dict[str, Any]]:
    """The saved cases of this session; each gets a fixed id ("uid") for the Case manager."""
    cases = st.session_state.setdefault(CASES_KEY, [])
    for case in cases:
        case.setdefault("uid", uuid.uuid4().hex)
    return cases


def rename_case(uid: str, name: str) -> None:
    """Give the case with id `uid` a new name; ValueError for an empty name."""
    if not name.strip():
        raise ValueError("The new case name is empty: type a name, e.g. 'High feed rate'.")
    for case in stored_cases():
        if case["uid"] == uid:
            case["name"] = name.strip()


def delete_case(uid: str) -> None:
    """Take the case with id `uid` out of the saved cases."""
    st.session_state[CASES_KEY] = [case for case in stored_cases() if case["uid"] != uid]


# ---- comparison --------------------------------------------------------------------------------


def is_number(value: Any) -> bool:
    """True for a finite int or float (not True or False)."""
    return (isinstance(value, numbers.Real) and not isinstance(value, bool)
            and math.isfinite(float(value)))


def column_names(cases: Sequence[Mapping[str, Any]]) -> list[str]:
    """One column name per case: its name, with " (2)", " (3)" ... for a repeated name."""
    names: list[str] = []
    for case in cases:
        name, n = str(case["name"]), 2
        while name in names:
            name, n = f"{case['name']} ({n})", n + 1
        names.append(name)
    return names


def key_results(case: Mapping[str, Any], n: int = KEY_RESULTS) -> list[dict[str, Any]]:
    """The first `n` results of a case that are numbers."""
    return [row for row in case.get("results", []) if is_number(row["value"])][:n]


def case_table(cases: Sequence[Mapping[str, Any]], titles: Mapping[str, str]) -> pd.DataFrame:
    """The saved cases: name, tool (its title from `titles`, page -> title), time and three key
    results as text, e.g. "Circulating load 238.5 %"."""
    rows = []
    for case in cases:
        results = [f"{r['name']} {fmt(r['value'], r['unit'])}" for r in key_results(case)]
        results += [""] * (KEY_RESULTS - len(results))
        rows.append({"Name": case["name"], "Tool": titles.get(case["page"], case["page"]),
                     "Time": str(case.get("time", "")).replace("T", " "),
                     **{f"Result {i + 1}": text for i, text in enumerate(results)}})
    return pd.DataFrame(rows, columns=["Name", "Tool", "Time", *(f"Result {i + 1}" for i in range(KEY_RESULTS))])


def _side_by_side(cases: Sequence[Mapping[str, Any]], part: str) -> tuple[pd.DataFrame, list[str]]:
    """The rows `part` ("inputs" or "results") of every case: Quantity, Unit and one column per
    case, in the order the quantities first appear; missing values are None."""
    names = column_names(cases)
    order: dict[tuple[str, str], dict[str, Any]] = {}
    for name, case in zip(names, cases):
        for row in case.get(part, []):
            order.setdefault((str(row["name"]), str(row.get("unit", ""))), {})[name] = row["value"]
    table = pd.DataFrame([{QUANTITY: q, UNIT: u, **{n: values.get(n) for n in names}}
                          for (q, u), values in order.items()], columns=[QUANTITY, UNIT, *names])
    return table.astype(object).where(table.notna(), None), names


def _same(values: Sequence[Any]) -> bool:
    """True when all values are equal (numbers within 1e-12 relative)."""
    first = values[0]
    if all(is_number(v) for v in values):
        return all(math.isclose(float(v), float(first), rel_tol=1e-12, abs_tol=0.0) for v in values)
    return all(v == first for v in values)


def compare_inputs(cases: Sequence[Mapping[str, Any]]) -> pd.DataFrame:
    """The inputs of the cases side by side (Quantity, Unit, one column per case) with "Changed":
    True where a case's value differs from another's."""
    table, names = _side_by_side(cases, "inputs")
    table[CHANGED] = [not _same([row[n] for n in names]) for _, row in table.iterrows()]
    return table


def difference_columns(name: str) -> tuple[str, str]:
    """Column names of a case's difference to the base case: in the row's unit and in %."""
    return f"Δ {name}", f"Δ {name} (%)"


def compare_results(cases: Sequence[Mapping[str, Any]]) -> pd.DataFrame:
    """The results of the cases side by side with, for every case after the first (the base), its
    difference to the base in the row's unit (percentage points for a value in %) and in % of
    the base value. Differences are None where a value is not a number or the base is 0."""
    table, names = _side_by_side(cases, "results")
    base = names[0]
    columns = [QUANTITY, UNIT, base]
    for name in names[1:]:
        units, percent = difference_columns(name)
        pairs = [difference(row[base], row[name]) for _, row in table.iterrows()]
        table[units] = pd.Series([d for d, _ in pairs], index=table.index, dtype=object)
        table[percent] = pd.Series([r for _, r in pairs], index=table.index, dtype=object)
        columns += [name, units, percent]
    return table[columns]


def difference(base: Any, value: Any) -> tuple[float | None, float | None]:
    """value - base in the values' unit, and in % of the base; None where a value is not a
    number (and the % also where the base is 0)."""
    if not (is_number(base) and is_number(value)):
        return None, None
    change = float(value) - float(base)
    return change, 100.0 * change / abs(float(base)) if base != 0 else None


def _chart_signature(chart: Mapping[str, Any]) -> tuple[Any, ...]:
    """What makes two stored charts of the same kind: kind, title and axis titles."""
    return chart.get("kind"), chart.get("title"), chart.get("x_title"), chart.get("y_title")


def overlay_charts(cases: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Chart data (ui/charts.py) that draw the cases over each other: one chart for every line or
    bar chart that each case stored with the same kind, title and axis titles (for example the
    size curves). Each case has its own colour; its series differ by dash style."""
    names = column_names(cases)
    by_case = [{_chart_signature(c): c for c in case.get("charts", []) if c.get("kind") in OVERLAY_KINDS}
               for case in cases]
    charts = []
    for signature, first in by_case[0].items():
        if not all(signature in charts_of_case for charts_of_case in by_case[1:]):
            continue
        series = [{**s, "name": f"{name}: {s['name']}", "color": COLORS[SERIES_ORDER[i % len(SERIES_ORDER)]],
                   "dash": DASHES[j % len(DASHES)]}
                  for i, (name, charts_of_case) in enumerate(zip(names, by_case))
                  for j, s in enumerate(charts_of_case[signature]["series"])]
        charts.append({**first, "title": f"{first['title']} (cases compared)", "series": series})
    return charts


def comparison_rows(results: pd.DataFrame, cases: Sequence[Mapping[str, Any]]) -> list[tuple[str, Any, str]]:
    """The report results of a comparison: each later case's difference to the base for the
    base case's key results, e.g. ("Circulating load: Fresh feed 163.2 t/h vs base", 44.7, "%")."""
    names = column_names(cases)
    keys = {str(r["name"]) for r in key_results(cases[0])}
    rows = []
    for name in names[1:]:
        units, percent = difference_columns(name)
        for _, row in results[results[QUANTITY].isin(keys)].iterrows():
            rows.append((f"{row[QUANTITY]}: {name} vs base", row[units], row[UNIT]))
            rows.append((f"{row[QUANTITY]}: {name} vs base, relative", row[percent], "%"))
    return rows


def display_units(table: pd.DataFrame) -> pd.DataFrame:
    """The table with display symbols in its Unit column and column names (um -> µm)."""
    shown = table.assign(**{UNIT: table[UNIT].map(unit_symbol)}) if UNIT in table else table
    return shown.rename(columns=unit_symbol)
