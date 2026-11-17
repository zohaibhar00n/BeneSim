"""Session state helpers: page-prefixed widget keys, resets and plain (JSON-safe) data."""

import math
from collections.abc import Mapping
from datetime import date, datetime
from typing import Any

import numpy as np
import pandas as pd
import streamlit as st


def page_key(page: str, name: str) -> str:
    """Return the widget key for `name` on `page`, e.g. ("cyclone", "feed") -> "cyclone_feed"."""
    return f"{page}_{name}"


def reset_page(prefix: str) -> None:
    """Forget every session value whose key starts with `prefix` + "_" (one page's inputs)."""
    for key in [k for k in st.session_state.keys() if str(k).startswith(f"{prefix}_")]:
        del st.session_state[key]


def reset_all() -> None:
    """Forget everything: inputs, report items and saved cases."""
    st.session_state.clear()


def to_plain(obj: Any) -> Any:
    """Convert numbers, arrays, tables and nested containers into JSON-safe Python values.

    NaN and infinity become None, tuples become lists and DataFrames become
    {"columns": [...], "rows": [[...], ...]} (the index is dropped).
    """
    if obj is None or isinstance(obj, (bool, int, str)):
        return obj
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, np.generic):
        return to_plain(obj.item())
    if isinstance(obj, np.ndarray):
        return to_plain(obj.tolist())
    if isinstance(obj, pd.DataFrame):
        return {"columns": [str(c) for c in obj.columns], "rows": to_plain(obj.to_numpy().tolist())}
    if isinstance(obj, pd.Series):
        return to_plain(obj.tolist())
    if isinstance(obj, Mapping):
        return {str(k): to_plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [to_plain(v) for v in obj]
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    return str(obj)
