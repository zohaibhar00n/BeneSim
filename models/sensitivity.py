"""Sensitivity studies of any model: one-way sweeps, two-way maps, tornado charts and goal seek.

Every study works on a function run(params) -> results, where params is a dict of parameter
values, and a metric(results) -> float. A run (or a metric) that raises ValueError, for example
an overloaded thickener, is recorded as "no result": NaN in the tables, drawn as a gap and never
as zero, with a note that gives the reason.
"""

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from scipy.optimize import brentq

Run = Callable[[Mapping[str, Any]], Any]
Metric = Callable[[Any], float]
Progress = Callable[[int, int], None]
NO_RESULT = "no result"
NOTE = "Note"
DEFAULT_TOL = 1e-9


@dataclass
class Grid:
    """A two-way map: values[i, j] is the metric at values1[i] and values2[j] (NaN for no
    result); notes say which points gave no result and why."""

    name1: str
    values1: np.ndarray
    name2: str
    values2: np.ndarray
    values: np.ndarray
    notes: list[str] = field(default_factory=list)


def _check_names(base: Mapping[str, Any], names: Sequence[str]) -> None:
    """ValueError when a name is not a parameter of `base`."""
    unknown = sorted(set(names) - set(base))
    if unknown:
        raise ValueError(f"Unknown parameter {', '.join(unknown)}; the parameters are {', '.join(base)}.")


def _with(base: Mapping[str, Any], changes: Mapping[str, float]) -> dict[str, Any]:
    """The base parameters with `changes` put over them; ValueError for an unknown name."""
    _check_names(base, list(changes))
    return {**base, **changes}


def _value(metric: Metric, results: Any) -> float:
    """The metric of `results` as a float; ValueError when it is not a finite number."""
    value = float(metric(results))
    if not math.isfinite(value):
        raise ValueError("the model gives no finite value here")
    return value


def evaluate(run: Run, params: Mapping[str, Any], metrics: Mapping[str, Metric]) -> tuple[dict[str, float], str]:
    """Run the model once and take every metric: ({metric: value}, note). A run that raises
    ValueError gives NaN for every metric; a metric that raises gives NaN for that metric;
    the note then holds "no result: <reason>" (empty when all went well)."""
    try:
        results = run(params)
    except ValueError as exc:
        return dict.fromkeys(metrics, math.nan), f"{NO_RESULT}: {exc}"
    values, reasons = {}, []
    for name, metric in metrics.items():
        try:
            values[name] = _value(metric, results)
        except ValueError as exc:
            values[name] = math.nan
            reasons.append(f"{name}: {exc}")
    return values, f"{NO_RESULT}: {'; '.join(reasons)}" if reasons else ""


def sweep(run: Run, base: Mapping[str, Any], name: str, values: Sequence[float],
          metrics: Mapping[str, Metric], progress: Progress | None = None) -> pd.DataFrame:
    """One-way sweep: a table with the parameter `name` (each of `values`, the others at
    `base`), one column per metric (NaN for no result) and the column "Note"."""
    rows = []
    for k, value in enumerate(values):
        result, note = evaluate(run, _with(base, {name: value}), metrics)
        rows.append({name: float(value), **result, NOTE: note})
        if progress:
            progress(k + 1, len(values))
    return pd.DataFrame(rows, columns=[name, *metrics, NOTE])


def grid(run: Run, base: Mapping[str, Any], name1: str, values1: Sequence[float], name2: str,
         values2: Sequence[float], metric: Metric, progress: Progress | None = None) -> Grid:
    """Two-way map: the metric for every pair of values1 (parameter name1) and values2
    (name2), the other parameters at `base`. `progress(done, total)` is called after each
    row of values1."""
    if name1 == name2:
        raise ValueError(f"A two-way map needs two different parameters; both are '{name1}'.")
    v1, v2 = np.asarray(values1, dtype=float), np.asarray(values2, dtype=float)
    values, notes = np.full((len(v1), len(v2)), math.nan), []
    for i, a in enumerate(v1):
        for j, b in enumerate(v2):
            result, note = evaluate(run, _with(base, {name1: a, name2: b}), {"metric": metric})
            values[i, j] = result["metric"]
            if note:
                notes.append(f"{name1} = {a:.4g}, {name2} = {b:.4g}: {note}")
        if progress:
            progress(i + 1, len(v1))
    return Grid(name1, v1, name2, v2, values, notes)


def tornado(run: Run, base: Mapping[str, Any], names: Sequence[str], metric: Metric,
            rel_step: float = 0.10, progress: Progress | None = None) -> pd.DataFrame:
    """Tornado table: for each parameter the metric at base x (1 - rel_step) and at
    base x (1 + rel_step), the others at base; sorted by the swing |high - low|, largest
    first (a parameter without a result on one side comes last).

    Columns: parameter, base_value, low_value, high_value, base_metric, metric_low,
    metric_high, change_low and change_high (the metric minus its base value), swing and Note.
    """
    if not 0 < rel_step < 1:
        raise ValueError(f"The step must lie between 0 and 100 % of the base value; got {100 * rel_step:g} %.")
    _check_names(base, names)
    base_metric, base_note = evaluate(run, dict(base), {"m": metric})
    if base_note:
        raise ValueError(f"The base case gives no result ({base_note.removeprefix(NO_RESULT + ': ')}).")
    rows = []
    for k, name in enumerate(names):
        value = float(base[name])
        low, low_note = evaluate(run, _with(base, {name: value * (1 - rel_step)}), {"m": metric})
        high, high_note = evaluate(run, _with(base, {name: value * (1 + rel_step)}), {"m": metric})
        rows.append({"parameter": name, "base_value": value, "low_value": value * (1 - rel_step),
                     "high_value": value * (1 + rel_step), "base_metric": base_metric["m"],
                     "metric_low": low["m"], "metric_high": high["m"], "change_low": low["m"] - base_metric["m"],
                     "change_high": high["m"] - base_metric["m"], "swing": abs(high["m"] - low["m"]), NOTE: "; ".join(n for n in (low_note, high_note) if n)})
        if progress:
            progress(k + 1, len(names))
    table = pd.DataFrame(rows, columns=["parameter", "base_value", "low_value", "high_value", "base_metric",
                                        "metric_low", "metric_high", "change_low", "change_high", "swing", NOTE])
    return table.sort_values("swing", ascending=False, na_position="last", kind="stable").reset_index(drop=True)


def _metric_at(run: Run, base: Mapping[str, Any], name: str, value: float, metric: Metric) -> float:
    """The metric with parameter `name` at `value`; ValueError naming the value for no result."""
    result, note = evaluate(run, _with(base, {name: value}), {"m": metric})
    if note:
        raise ValueError(f"At {name} = {value:.6g} the model gives {note}.")
    return result["m"]


def goal_seek(run: Run, base: Mapping[str, Any], name: str, lo: float, hi: float, metric: Metric,
              target: float, tol: float = DEFAULT_TOL) -> float:
    """The value of parameter `name` between lo and hi at which the metric equals `target`,
    found with Brent's method (scipy.optimize.brentq) to within `tol` in the parameter.

    ValueError when lo is not below hi, when the model gives no result at lo or hi, or when
    the target does not lie between the metric values at lo and hi (the message gives both
    values and suggests a wider range).
    """
    if not lo < hi:
        raise ValueError(f"The search range needs the low end below the high end; got {lo:g} to {hi:g}.")
    if not tol > 0:
        raise ValueError(f"The tolerance must be above 0; got {tol:g}.")
    at_lo, at_hi = (_metric_at(run, base, name, x, metric) for x in (lo, hi))
    if at_lo == target:
        return float(lo)
    if at_hi == target:
        return float(hi)
    if (at_lo - target) * (at_hi - target) > 0:
        raise ValueError(f"The target {target:.6g} does not lie between the values at the ends of the range: "
                         f"{at_lo:.6g} at {name} = {lo:.6g} and {at_hi:.6g} at {name} = {hi:.6g}. "
                         "Try a wider range.")
    return float(brentq(lambda x: _metric_at(run, base, name, x, metric) - target, lo, hi, xtol=tol))
