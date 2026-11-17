"""The Equations tab: each equation with its King number, LaTeX and the values used."""

from collections.abc import Mapping, Sequence
from typing import Any

import pandas as pd
import streamlit as st

from ui.format import fmt, unit_symbol


def values_table(values: Mapping[str, Any]) -> pd.DataFrame:
    """Return a Quantity / Value / Unit table; each value is a number or (number, unit)."""
    rows = []
    for name, value in values.items():
        number, unit = value if isinstance(value, tuple) else (value, "")
        shown = fmt(number) if isinstance(number, (int, float)) else str(number)
        rows.append({"Quantity": name, "Value": shown, "Unit": unit_symbol(unit)})
    return pd.DataFrame(rows, columns=["Quantity", "Value", "Unit"])


def show_equations(items: Sequence[Mapping[str, Any]]) -> None:
    """Show equations; item = {"label": "... (King Eq. 4.43)", "latex": "...", "values": {...}}."""
    for item in items:
        with st.container(border=True):
            st.markdown(f"**{item['label']}**")
            st.latex(item["latex"])
            if item.get("values"):
                st.dataframe(values_table(item["values"]), hide_index=True, width="content")
