"""Loads the CSS design layer (ui/benesim.css). The app still works, only looks plainer, without it.

Selectors are limited to data-testid attributes and the st-key-<key> classes that
Streamlit gives keyed containers.
"""

from collections.abc import Mapping, Sequence
from pathlib import Path

import streamlit as st
from pandas.io.formats.style import Styler

from ui.theme import COLORS, FONT_SIZES

CSS_FILE = Path(__file__).with_name("benesim.css")


def _css() -> str:
    """The stylesheet ui/benesim.css (design layer of P25) plus the few rules that use tokens
    from ui/theme.py."""
    tokens = f"""
.st-key-card-hero [data-testid="stHeading"] h1 {{ font-size: {FONT_SIZES["hero_title"]}px; line-height: 1.1; }}
.st-key-card-answer [data-testid="stMetricValue"] {{ font-size: 2.6rem; }}
"""
    return f"<style>\n{CSS_FILE.read_text(encoding='utf-8')}{tokens}</style>"


def apply() -> None:
    """Add BeneSim's small CSS layer to the current page."""
    st.html(_css())


def highlight_rows(styler: Styler, rows: Sequence[bool]) -> Styler:
    """Give the table rows marked True an amber background (e.g. changed inputs)."""
    marks = list(rows)
    style = f"background-color: {COLORS['changed']}"
    return styler.apply(lambda row: [style if marks[row.name] else ""] * len(row), axis=1)


def status_colors(styler: Styler, column: str, roles: Mapping[str, str]) -> Styler:
    """Colour the words of a status `column` (e.g. "Pass" in green): `roles` maps each status word
    to its colour name in ui/theme.py; the word stays, so the table also reads in black and white."""
    def style(value: object) -> str:
        """CSS of one cell: the colour of its status word, or none."""
        role = roles.get(str(value))
        return f"color: {COLORS[role]}; font-weight: 600" if role else ""
    return styler.map(style, subset=[column])
