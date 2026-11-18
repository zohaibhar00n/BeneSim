"""Shared inputs: the feed editor that turns a sieve analysis into a Stream.

A page calls feed_editor(key, default) inside its settings panel. The editor offers the
book feeds in data/, a feed stored by another page (st.session_state["feed"]) and the
user's own data, typed, edited or pasted from Excel.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Any

import numpy as np
import pandas as pd
import streamlit as st

from models.sizes import (DATA_DIR, SizeGrid, add_top_mesh, check_points, passing_from_retained,
                          read_size_csv, retained_from_passing)
from models.stream import Stream
from ui.format import fmt, fmt_pct, fmt_table, unit_symbol
from ui.layout import section, show_error
from ui.state import page_key

FEED_KEY = "feed"
FEED_SOURCE_KEY = "feed_source"
OWN_DATA = "Own data"
MESH, VALUE = "mesh_um", "value"
PAN_WORDS = ("", "pan")


@dataclass(frozen=True)
class FeedSpec:
    """Data that fill the feed editor: a sieve analysis (meshes in um and % passing,
    coarse to fine) and the pulp (solids in t/h, % solids by mass, solid density in t/m3).
    """

    name: str
    meshes_um: tuple[float, ...]
    passing_pct: tuple[float, ...]
    solids_tph: float = 100.0
    percent_solids: float = 60.0
    density_t_m3: float = 2.65


# Book feeds: name -> (file in data/, pulp settings). The book gives only the sizes of
# Table 2.1; 100 t/h, 60 % solids and 2.65 t/m3 are stated defaults (Prompt 2).
BOOK_FEEDS: dict[str, tuple[str, dict[str, float]]] = {
    "King Table 2.1": ("table_2_1_sieve.csv",
                       {"solids_tph": 100.0, "percent_solids": 60.0, "density_t_m3": 2.65}),
}


@st.cache_data(show_spinner=False)
def book_feeds() -> dict[str, FeedSpec]:
    """The book feeds whose data file exists in data/, by name."""
    feeds = {}
    for name, (file, pulp) in BOOK_FEEDS.items():
        if (DATA_DIR / file).exists():
            meshes, passing = read_size_csv(DATA_DIR / file)
            feeds[name] = FeedSpec(name, tuple(meshes), tuple(passing), **pulp)
    return feeds


def _pulp_values(key: str, spec: FeedSpec) -> dict[str, float]:
    """Widget values for the pulp inputs of feed editor `key`."""
    return {page_key(key, "solids"): spec.solids_tph, page_key(key, "pct_solids"): spec.percent_solids,
            page_key(key, "density"): spec.density_t_m3}


def feed_example_values(key: str, spec: FeedSpec) -> dict[str, Any]:
    """Widget values that load `spec` into feed editor `key` (for layout.example_button).

    The table version goes up by one, so earlier edits of the table are dropped.
    """
    version = st.session_state.get(page_key(key, "version"), 0) + 1
    return {page_key(key, "source"): spec.name, page_key(key, "retained"): False,
            **_pulp_values(key, spec), page_key(key, "version"): version}


def store_feed(stream: Stream, source: str) -> None:
    """Keep `stream` in st.session_state["feed"] for the other tools and confirm with a toast."""
    st.session_state[FEED_KEY] = stream
    st.session_state[FEED_SOURCE_KEY] = source
    st.toast(f"Feed stored: other tools list it as Stored feed ({source})",
             icon=":material/check_circle:")


def measured_points(key: str) -> tuple[np.ndarray, np.ndarray] | None:
    """The sieve points read by feed editor `key` in this run: (meshes in um, % passing),
    coarse to fine, before a top mesh is added. None when the data were not valid."""
    return st.session_state.get(page_key(key, "points"))


def _split_line(line: str) -> list[str]:
    """Split one pasted line on tabs, semicolons, commas or spaces; drop empty end cells."""
    for separator in ("\t", ";", ","):
        if separator in line:
            cells = [c.strip() for c in line.split(separator)]
            break
    else:
        cells = line.split()
    while len(cells) > 2 and not cells[-1]:
        cells.pop()
    return cells


def _number(cell: str) -> float | None:
    """A pasted cell as a number (thousands separators allowed), or None if it is not one."""
    try:
        return float(re.sub(r"[,\s]", "", cell))
    except ValueError:
        return None


def parse_pasted(text: str) -> pd.DataFrame:
    """Read two pasted columns: mesh size in um and a value (% passing or mass retained).

    Columns may be split by tabs (Excel), semicolons, commas or spaces. A first line of
    headings is skipped; a mesh written as "pan" or left empty marks the pan row.
    """
    rows: list[tuple[float | None, float]] = []
    lines = [(n, line) for n, line in enumerate(text.splitlines(), start=1) if line.strip()]
    for index, (number, line) in enumerate(lines):
        cells = _split_line(line)
        if len(cells) != 2:
            raise ValueError(f"Line {number} of the pasted text needs two columns (mesh size and "
                             f"value); it has {len(cells)}.")
        mesh, value = _number(cells[0]), _number(cells[1])
        if value is None and index == 0:
            continue  # a heading line
        if value is None or (mesh is None and cells[0].lower() not in PAN_WORDS):
            raise ValueError(f"Line {number} of the pasted text is not two numbers: '{line.strip()}'.")
        rows.append((mesh, value))
    if not rows:
        raise ValueError("The pasted text holds no rows of numbers.")
    return pd.DataFrame(rows, columns=[MESH, VALUE], dtype=float)


def read_rows(table: pd.DataFrame, retained: bool) -> tuple[np.ndarray, np.ndarray]:
    """The sieve points of an editor table: (meshes in um, % passing), coarse to fine.

    With retained=True the values are masses on each sieve; the row without a mesh size
    (or with 0) is the pan. Empty rows are ignored.
    """
    rows = table.dropna(how="all")
    mesh = pd.to_numeric(rows[MESH], errors="coerce")
    value = pd.to_numeric(rows[VALUE], errors="coerce")
    if value.isna().any():
        raise ValueError("Every row needs a value: fill in the empty cells or delete the row.")
    if not retained:
        if mesh.isna().any():
            raise ValueError("Every row needs a mesh size in um: fill it in or delete the row.")
        return check_points(mesh.to_numpy(), value.to_numpy())
    pan = mesh.isna() | (mesh == 0)
    if pan.sum() > 1:
        raise ValueError("Only one row may be the pan (the row without a mesh size).")
    sieves = pd.DataFrame({"mesh": mesh[~pan], "mass": value[~pan]}).sort_values("mesh", ascending=False)
    passing = passing_from_retained(sieves["mass"].to_numpy(), float(value[pan].sum()))
    return check_points(sieves["mesh"].to_numpy(), passing)


def _table(spec: FeedSpec, retained: bool) -> pd.DataFrame:
    """Starting rows of the editor: mesh and % passing, or mass retained plus a pan row."""
    if not retained:
        return pd.DataFrame({MESH: spec.meshes_um, VALUE: spec.passing_pct})
    mass, pan = retained_from_passing(spec.passing_pct)
    return pd.DataFrame({MESH: [*spec.meshes_um, np.nan], VALUE: [*mass, pan]})


def _columns(retained: bool) -> dict[str, Any]:
    """Column labels, help texts and limits of the editor table."""
    mesh = st.column_config.NumberColumn(
        unit_symbol("Mesh (um)"), min_value=0.0, format="localized",
        help=unit_symbol("Sieve opening in um." + (" Leave it empty for the pan." if retained else "")))
    if retained:
        value = st.column_config.NumberColumn(
            "Mass retained (g)", min_value=0.0, format="localized",
            help="Mass on each sieve in g (any mass unit works: BeneSim uses the share of the total).")
    else:
        value = st.column_config.NumberColumn(
            "Passing (%)", min_value=0.0, max_value=100.0, format="localized",
            help="Cumulative % of the sample finer than the mesh, 0 to 100.")
    return {MESH: mesh, VALUE: value}


def _specs(key: str, default: FeedSpec) -> dict[str, FeedSpec]:
    """Editable sources by name: the default, the other book feeds, then own data."""
    specs = {default.name: default, **book_feeds()}
    specs[OWN_DATA] = st.session_state.get(page_key(key, "own")) or replace(default, name=OWN_DATA)
    return specs


def _stored_label() -> str | None:
    """Selectbox label of the feed stored by a page, or None when there is none."""
    if not isinstance(st.session_state.get(FEED_KEY), Stream):
        return None
    return f"Stored feed ({st.session_state.get(FEED_SOURCE_KEY, 'another page')})"


def _load_pulp(key: str, specs: Mapping[str, FeedSpec]) -> None:
    """Selectbox callback: put the pulp settings of the chosen source into the inputs."""
    spec = specs.get(st.session_state[page_key(key, "source")])
    if spec is not None:
        st.session_state.update(_pulp_values(key, spec))


def _use_pasted(key: str, default: FeedSpec) -> None:
    """Paste button callback: the pasted rows become the "Own data" source."""
    retained = bool(st.session_state.get(page_key(key, "retained"), False))
    st.session_state[page_key(key, "paste_error")] = ""
    try:
        meshes, passing = read_rows(parse_pasted(st.session_state.get(page_key(key, "paste"), "")),
                                    retained)
    except ValueError as exc:
        st.session_state[page_key(key, "paste_error")] = unit_symbol(str(exc))
        return
    pulp = {name: st.session_state.get(page_key(key, widget), getattr(default, name))
            for name, widget in (("solids_tph", "solids"), ("percent_solids", "pct_solids"),
                                 ("density_t_m3", "density"))}
    st.session_state[page_key(key, "own")] = FeedSpec(OWN_DATA, tuple(meshes), tuple(passing), **pulp)
    st.session_state[page_key(key, "source")] = OWN_DATA
    st.session_state[page_key(key, "version")] = st.session_state.get(page_key(key, "version"), 0) + 1
    st.session_state[page_key(key, "paste")] = ""
    st.toast(f"Pasted {len(meshes)} sieves into Own data", icon=":material/content_paste:")


def _paste_box(key: str, default: FeedSpec) -> None:
    """A popover with a text box for two columns copied from Excel."""
    with st.popover("Paste from Excel", icon=":material/content_paste:", width="stretch"):
        st.text_area(unit_symbol("Two columns: mesh size (um) and the value"), key=page_key(key, "paste"),
                     height=160, placeholder="6800\t99.5\n4750\t97.5",
                     help="Copy two columns from Excel: mesh size and % passing (or mass retained "
                          "when the switch is on). A first line of headings is skipped.")
        st.button("Use pasted data", key=page_key(key, "paste_use"), type="primary",
                  icon=":material/check:", on_click=_use_pasted, args=(key, default))
        if st.session_state.get(page_key(key, "paste_error")):
            st.error(st.session_state[page_key(key, "paste_error")], icon=":material/error:")


def _pulp_inputs(key: str) -> tuple[float, float, float]:
    """Solids feed rate (t/h), solids by mass (%) and solid density (t/m3)."""
    solids = st.number_input(unit_symbol("Solids feed rate (t/h)"), min_value=0.1, max_value=20000.0,
                             step=10.0, key=page_key(key, "solids"), help="Dry solids in the feed.")
    percent = st.number_input("Solids by mass (%)", min_value=1.0, max_value=100.0, step=1.0,
                              key=page_key(key, "pct_solids"),
                              help="Solids as % of the pulp mass; the rest is water.")
    density = st.number_input(unit_symbol("Solid density (t/m3)"), min_value=1.0, max_value=20.0,
                              step=0.05, key=page_key(key, "density"),
                              help="Density of the solid particles (2.65 t/m3 for quartz).")
    return solids, percent, density


def _stored_feed(key: str) -> Stream:
    """Show the stored feed (read only) and keep its sieve points for measured_points."""
    stream: Stream = st.session_state[FEED_KEY]
    by_size, _ = stream.to_table()
    st.dataframe(fmt_table(by_size.rename(columns=unit_symbol)), hide_index=True, height=240)
    st.caption(f"{fmt(stream.solids_tph, 't/h')} solids, {fmt(stream.percent_solids, '%')} solids "
               f"by mass, {len(stream.types)} particle type(s). Choose another source to edit a feed.")
    st.session_state[page_key(key, "points")] = (stream.grid.meshes, stream.passing)
    return stream


def _init(key: str, default: FeedSpec, options: list[str]) -> None:
    """First run (or after a reset): start the editor on `default`."""
    if st.session_state.get(page_key(key, "source")) not in options:
        st.session_state[page_key(key, "source")] = default.name
        st.session_state.update(_pulp_values(key, default))
    for name, value in _pulp_values(key, default).items():
        st.session_state.setdefault(name, value)
    st.session_state.setdefault(page_key(key, "version"), 0)
    st.session_state.pop(page_key(key, "points"), None)


def _build(key: str, table: pd.DataFrame, retained: bool, pulp: tuple[float, float, float]) -> Stream:
    """Turn the edited table and the pulp inputs into a Stream; ValueError on bad data."""
    meshes, passing = read_rows(table, retained)
    grid_meshes, grid_passing = add_top_mesh(meshes, passing)
    stream = Stream.from_passing(SizeGrid(tuple(grid_meshes)), grid_passing, *pulp)
    st.session_state[page_key(key, "points")] = (meshes, passing)
    if grid_meshes.size > meshes.size:
        st.info(f"A top mesh of {fmt(grid_meshes[0], 'um')} (one root-2 step above the coarsest "
                f"sieve) with 100 % passing was added, so the {fmt_pct(1.0 - passing[0] / 100.0)} on the "
                "coarsest sieve forms a size class.", icon=":material/info:")
    return stream


def feed_editor(key: str, default: FeedSpec) -> Stream | None:
    """The Feed section: choose a book feed, a stored feed or own data; edit the sieve
    analysis (% passing or mass retained, or paste two columns from Excel) and the pulp.

    Returns the feed Stream, or None after a plain message when the data are not valid.
    The sieve points as entered are kept for measured_points(key).
    """
    specs = _specs(key, default)
    stored = _stored_label()
    options = list(specs) + ([stored] if stored else [])
    _init(key, default, options)
    error: ValueError | None = None
    stream = None
    with section("Feed", ":material/input:"):
        source = st.selectbox("Feed source", options, key=page_key(key, "source"),
                              on_change=_load_pulp, args=(key, specs),
                              help="A feed from the book, a feed stored by another page, or your own data.")
        if source == stored:
            return _stored_feed(key)
        retained = st.toggle("Enter mass retained instead of % passing", key=page_key(key, "retained"),
                             help="Type the mass on each sieve and in the pan; BeneSim works out % passing.")
        version = st.session_state[page_key(key, "version")]
        table = st.data_editor(_table(specs[source], retained), num_rows="dynamic", hide_index=True,
                               column_config=_columns(retained), width="stretch",
                               key=page_key(key, f"table_{options.index(source)}_{retained:d}_{version}"))
        _paste_box(key, default)
        pulp = _pulp_inputs(key)
        try:
            stream = _build(key, table, retained, pulp)
        except ValueError as exc:
            error = exc
    if error is not None:
        show_error(error)
    return stream
