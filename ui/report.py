"""The report store: results that pages add for the Word report (reports/word_report.py)."""

import re
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any

import pandas as pd
import streamlit as st

from ui import motion
from ui.state import to_plain

REPORT_KEY = "report_items"
KING_IN_LABEL = re.compile(r"\((King [^)]*)\)")

# Inputs and results: [(name, value, unit), ...], [{"name", "value", "unit"}, ...]
# or {name: (value, unit)}.
RowsInput = Sequence[tuple[str, Any, str]] | Sequence[Mapping[str, Any]] | Mapping[str, Any]


def as_rows(items: RowsInput | None) -> list[dict[str, Any]]:
    """Normalise inputs or results into a list of {"name", "value", "unit"} dicts."""
    if not items:
        return []
    if isinstance(items, Mapping):
        pairs = [(k, *(v if isinstance(v, tuple) else (v, ""))) for k, v in items.items()]
        return [{"name": n, "value": v, "unit": u} for n, v, u in pairs]
    rows = []
    for item in items:
        if isinstance(item, Mapping):
            rows.append({"name": item["name"], "value": item["value"], "unit": item.get("unit", "")})
        else:
            name, value, unit = item
            rows.append({"name": name, "value": value, "unit": unit})
    return rows


def rows_frame(items: RowsInput | None) -> pd.DataFrame:
    """Return inputs or results as a Quantity / Value / Unit table (plain unit names)."""
    rows = as_rows(items)
    return pd.DataFrame({"Quantity": [r["name"] for r in rows],
                         "Value": [r["value"] for r in rows],
                         "Unit": [r["unit"] for r in rows]})


def king_number(label: str) -> str:
    """The King reference in an equation label, e.g. "Cut size (King Eq. 4.43)" ->
    "King Eq. 4.43"; empty when the label names none."""
    match = KING_IN_LABEL.search(label)
    return match.group(1) if match else ""


def make_report_item(page: str, title: str, king_ref: str, inputs: RowsInput | None,
                     results: RowsInput | None, tables: Mapping[str, pd.DataFrame] | None = None,
                     charts: Sequence[Mapping[str, Any]] | None = None,
                     equations: Sequence[Mapping[str, Any]] | None = None,
                     check_ids: Sequence[str] | None = None, purpose: str = "",
                     validity: Sequence[str] | None = None) -> dict[str, Any]:
    """Collect one page's results as a plain, JSON-safe dict for the report.

    Each equation ({"label", "latex", "values"}) gets "king", the King number in its label.
    validity: the sentences of the physical validity checks (models/validity.py), for the
    report's Validity paragraph; the item holds "validity" only when they are given.
    """
    item = {
        "page": page,
        "title": title,
        "purpose": purpose,
        "king_ref": king_ref,
        "inputs": as_rows(inputs),
        "results": as_rows(results),
        "tables": dict(tables or {}),
        "charts": list(charts or []),
        "equations": [{**eq, "king": king_number(eq.get("label", ""))} for eq in equations or []],
        "check_ids": list(check_ids or []),
        "time": datetime.now().isoformat(timespec="seconds"),
    }
    if validity is not None:
        item["validity"] = list(validity)
    return to_plain(item)


def add_to_report(item: Mapping[str, Any]) -> None:
    """Append a report item to st.session_state["report_items"] and confirm with a toast."""
    st.session_state.setdefault(REPORT_KEY, []).append(to_plain(item))
    st.toast(f"Added to report: {item.get('title', 'result')}", icon=":material/note_add:")


def _add_and_confirm(item: Mapping[str, Any]) -> None:
    """"Add to report" button callback: store `item`, then let its page show the check mark."""
    add_to_report(item)
    motion.confirm(str(item.get("page", "")))


def add_to_report_button(item: Mapping[str, Any], key: str) -> None:
    """The primary "Add to report" button; it stores `item` when clicked."""
    st.button("Add to report", key=key, type="primary", icon=":material/note_add:",
              on_click=_add_and_confirm, args=(item,))
