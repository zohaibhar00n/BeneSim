"""Tests for ui/state.py and the registry counters."""

import math

import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

from ui.registry import equations_implemented
from ui.state import page_key, to_plain


def reset_one_page() -> None:
    """Runs inside AppTest: fill two pages' keys, then reset one page."""
    import streamlit as st

    from ui.state import reset_page

    if "cyclone_feed" not in st.session_state:
        st.session_state.update({"cyclone_feed": 1, "cyclone_d50": 2, "screen_feed": 3})
        reset_page("cyclone")


def test_page_key() -> None:
    assert page_key("cyclone", "feed") == "cyclone_feed"


def test_reset_page_keeps_other_pages() -> None:
    at = AppTest.from_function(reset_one_page).run()
    assert "cyclone_feed" not in at.session_state and "cyclone_d50" not in at.session_state
    assert at.session_state["screen_feed"] == 3


def test_to_plain_converts_numpy_and_tables() -> None:
    plain = to_plain({"a": np.float64(1.5), "b": (1, np.int64(2)), "c": math.inf,
                      "d": pd.DataFrame({"x": [1.0, np.nan]})})
    assert plain == {"a": 1.5, "b": [1, 2], "c": None,
                     "d": {"columns": ["x"], "rows": [[1.0], [None]]}}


def test_equation_counter(tmp_path) -> None:
    (tmp_path / "m.py").write_text('"""King (2012) Eq. 2.2 and Eqs. 2.3-2.5; Eq. 2.2 again."""')
    assert equations_implemented(tmp_path) == 3
