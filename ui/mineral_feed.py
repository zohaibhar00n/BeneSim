"""The mineral feed editor (Prompt 29): a feed of several minerals that starts from the Attock placer sand data
of the CEP (data/attock: sieve analysis, XRF and minerals). The minerals' shares are the same in every size class,
or class by class from a sink-float test in the Task 6 format. The calculation is in models/mineral_feed.py."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from models.mineral_feed import (DESIGN_PERCENT_SOLIDS, DESIGN_SOLIDS_TPH, PCT_PER_GPT, UNITS, Mineral, mineral_feed,
                                 read_minerals, read_sieve, read_xrf, sinkfloat_shares)
from models.stream import Stream
from ui.format import fmt_table, unit_symbol
from ui.inputs import keep_feed
from ui.layout import show_error

ATTOCK = "Attock placer sand"
SOURCE = "Mineral feed editor (data/attock)"
DENSITY = unit_symbol("Density (t/m3)")
COLUMNS: dict[str, Any] = {
    "Mineral": st.column_config.TextColumn("Mineral", width="small", required=True, help="Name of the mineral; the first row is "
                                           "the gangue and takes the rest of the solids."),
    DENSITY: st.column_config.NumberColumn(DENSITY, width="small", min_value=0.5, max_value=25.0, step=0.01, required=True,
                                           help="Density of the mineral, 0.5 to 25 t/m³."),
    "Share": st.column_config.NumberColumn("Share", width="small", min_value=0.0, max_value=100.0, step=0.0001, format="%.6g",
                                           help="Share of the solids in the unit of the next column (not used for "
                                                "the first row, nor for xrf)."),
    "Unit": st.column_config.SelectboxColumn("Unit", width="small", options=list(UNITS), required=True,
                                             help="% or g/t of the solids, or xrf: worked out from the XRF analysis."),
}


def _base(minerals: list[Mineral]) -> pd.DataFrame:
    """The minerals as the editor's starting table."""
    return pd.DataFrame([{"Mineral": m.name, DENSITY: m.density_t_m3, "Share": m.feed_value, "Unit": m.feed_unit}
                         for m in minerals])


def _minerals(start: list[Mineral], table: pd.DataFrame) -> list[Mineral]:
    """The edited rows as minerals; a row keeps the assays and basis of the starting row at its place."""
    minerals = []
    for i, row in enumerate(table.to_dict("records")):
        if not str(row.get("Mineral") or "").strip():
            continue
        old = start[i] if i < len(start) else None
        minerals.append(Mineral(str(row["Mineral"]).strip(), float(row[DENSITY] or 0.0), float(row["Share"] or 0.0),
                                str(row["Unit"] or "%"), dict(old.props) if old else {},
                                (old.status if old else "user") or "user", old.basis if old else "user value"))
    return minerals


def shares_of(stream: Stream) -> pd.DataFrame:
    """Each mineral's share of the feed solids in % and g/t."""
    shares = 100.0 * stream.type_tph / stream.solids_tph
    return pd.DataFrame({"Mineral": stream.type_names, "Share (%)": shares, "Share (g/t)": shares / PCT_PER_GPT})


def status_note(minerals: list[Mineral]) -> str:
    """The minerals whose values are placeholders or upper bounds, as one sentence ("" when there are none)."""
    parts = []
    for status, text in (("placeholder", "Placeholders until Task 6 or the instructor gives values"),
                         ("upper bound", "Upper bound")):
        names = [m.name for m in minerals[1:] if m.status == status]
        if names:
            parts.append(f"{text}: {', '.join(names)}.")
    return " ".join(parts)


def _keep(key: str) -> None:
    """Keep the editor's feed in the Library under the chosen name."""
    stream = st.session_state.get(f"{key}_stream")
    if isinstance(stream, Stream):
        keep_feed(st.session_state.get(f"{key}_name", ATTOCK), stream, SOURCE)
        st.toast("Mineral feed kept in the Library", icon=":material/check_circle:")


def mineral_feed_editor(key: str) -> Stream | None:
    """Draw the mineral feed editor (widget keys start with `key`) and return its feed, or None (with a plain
    error) when the inputs do not make a feed."""
    st.caption("Attock placer sand of the CEP: the instructor's sieve analysis and XRF, and the minerals of "
               "data/attock/minerals.csv. Edit the minerals and their shares; xrf shares come from the XRF.")
    start, xrf = read_minerals(), read_xrf()
    grid, fractions = read_sieve()
    table = st.data_editor(_base(start), num_rows="dynamic", hide_index=True, column_config=COLUMNS,
                           width="stretch", key=f"{key}_minerals")
    left, right = st.columns(2)
    solids = left.number_input("Feed rate (t/h)", 0.1, 5000.0, DESIGN_SOLIDS_TPH, 1.0, format="%.2f",
                               key=f"{key}_solids", help="Dry solids; the CEP design is 1000 t/d = 41.67 t/h.")
    percent = right.number_input("Feed solids (% by mass)", 1.0, 100.0, DESIGN_PERCENT_SOLIDS, 1.0, format="%.1f",
                                 key=f"{key}_percent", help="Solids by mass; the CEP feed has 80 % water.")
    upload = st.file_uploader("Sink-float by size class (CSV in the Task 6 format)", type="csv",
                              key=f"{key}_sinkfloat",
                              help="One row per size class, coarse to fine, as in data/attock/"
                                   "task6_sinkfloat_template.csv. Magnetite and the other heavies then change "
                                   "class by class.")
    try:
        minerals = _minerals(start, table)
        by_size = sinkfloat_shares(pd.read_csv(upload, comment="#"), minerals, xrf) if upload is not None else None
        stream = mineral_feed(grid, fractions, minerals, solids, percent, xrf, by_size)
    except ValueError as exc:
        show_error(exc)
        return None
    st.session_state[f"{key}_stream"] = stream
    st.dataframe(fmt_table(shares_of(stream)), hide_index=True, width="stretch")
    note = status_note(minerals)
    if note:
        st.info(note, icon=":material/info:")
    st.text_input("Name in the Library", ATTOCK, key=f"{key}_name", help="The feed is kept under this name.")
    st.button("Keep in Library", key=f"{key}_keep", icon=":material/bookmark_add:", on_click=_keep, args=(key,),
              help="Keep this feed for every tool and the project file.")
    return stream
