"""Saved cases: named snapshots of a page's inputs and results (Prompt 16 adds the manager)."""

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any

import streamlit as st

from ui.report import RowsInput, as_rows
from ui.state import to_plain

CASES_KEY = "cases"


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
