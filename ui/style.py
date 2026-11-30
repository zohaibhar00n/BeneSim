"""The only place with CSS. The app still works, only looks plainer, without it.

Selectors are limited to data-testid attributes and the st-key-<key> classes that
Streamlit gives keyed containers.
"""

from collections.abc import Mapping, Sequence

import streamlit as st
from pandas.io.formats.style import Styler

from ui.theme import COLORS, FONT_SIZES

_CSS = f"""
<style>
/* Less empty space above the page title. */
[data-testid="stMainBlockContainer"] {{
    padding-top: 2.5rem;
}}

/* Large hero title on Home (container key "card-hero"). */
.st-key-card-hero [data-testid="stHeading"] h1 {{
    font-size: {FONT_SIZES["hero_title"]}px;
    line-height: 1.1;
    padding-bottom: 0.1rem;
}}

/* Soft shadow on containers whose key starts with "card-". */
[class*="st-key-card-"] {{
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.06), 0 2px 8px rgba(15, 23, 42, 0.06);
}}

/* Large answer card of the goal seek (container key "card-answer"). */
.st-key-card-answer [data-testid="stMetricValue"] {{
    font-size: 2.6rem;
}}

/* Spaced capitals for the group label above a page title. */
.st-key-page-group p {{
    letter-spacing: 0.08em;
    font-weight: 600;
}}
</style>
"""


def apply() -> None:
    """Add BeneSim's small CSS layer to the current page."""
    st.html(_CSS)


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
