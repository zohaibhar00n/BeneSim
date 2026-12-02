"""Shared inputs: the feed editor that turns a sieve analysis into a Stream, and number
inputs that show metric or imperial units.

A page calls feed_editor(key, default) inside its settings panel. The editor offers the
book feeds in data/, the feeds stored by pages and the Library (st.session_state["feeds"],
the latest also in st.session_state["feed"]) and the user's own data, typed, edited or pasted from Excel. With imperial=True it shows mesh
sizes in inches, the solids rate in short t/h and the density in lb/ft3; the Stream it
returns is always metric.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import streamlit as st

from models.sizes import (DATA_DIR, SizeGrid, add_top_mesh, check_points, passing_from_retained,
                          read_size_csv, retained_from_passing)
from models.stream import Stream
from models.units import SHORT_TON_T, to_display, to_metric, unit
from ui.format import fmt, fmt_pct, fmt_table, unit_symbol
from ui.layout import section, show_error
from ui.state import page_key

FEED_KEY = "feed"
FEED_SOURCE_KEY = "feed_source"
FEEDS_KEY = "feeds"  # the feed library: name -> {"stream": Stream, "source": text}
LIBERATED_FEED = "Liberated feed"  # library name of the grade-class feed of the Liberation page
OWN_DATA = "Own data"
LAB_DIR = DATA_DIR / "own"  # my own lab sieve data (Prompt 26)
LAB_TEMPLATE = "sieve_template.csv"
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


# Book feeds: name -> (file in data/, % passing column, pulp settings). The book gives
# only the sizes of Table 2.1; 100 t/h, 60 % solids and 2.65 t/m3 are stated defaults
# (Prompt 2). Table 10.1 is the dry feed of Example 10.1, 99.4 short t/h (Prompt 4); its
# solid density of 2.65 t/m3 is a stated default that the Karra model does not use.
# Fig. 10.8 is the cyclone feed of Example 10.2, 417.96 t/h at 66.9 % solids (Prompt 5);
# the book does not give the ore density, so 3.5 t/m3 is assumed.
BOOK_FEEDS: dict[str, tuple[str, str, dict[str, float]]] = {
    "King Table 2.1": ("table_2_1_sieve.csv", "percent_passing",
                       {"solids_tph": 100.0, "percent_solids": 60.0, "density_t_m3": 2.65}),
    "King Table 10.1": ("table_10_1_screen.csv", "feed",
                        {"solids_tph": 99.4 * SHORT_TON_T, "percent_solids": 100.0,
                         "density_t_m3": 2.65}),
    "King Fig. 10.8": ("fig_10_8_cyclone_feed.csv", "percent_passing",
                       {"solids_tph": 417.96, "percent_solids": 66.9, "density_t_m3": 3.5}),
}


@dataclass(frozen=True)
class UnitField:
    """A number input for a quantity of models/units.py, shown in metric or imperial units.

    label has no unit (the unit is added); low, high and step are in metric units;
    formats holds the st.number_input formats for metric and for imperial units.
    """

    key: str
    label: str
    quantity: str
    low: float
    high: float
    step: float
    help: str
    formats: tuple[str | None, str | None] = (None, None)

    def display(self, metric: float, imperial: bool) -> float:
        """A metric value in the chosen unit system."""
        return float(to_display(metric, self.quantity, imperial))

    def limits(self, imperial: bool) -> tuple[float, float, float]:
        """(min, max, step) in the chosen system; the step is rounded to one significant figure."""
        low, high, step = (self.display(v, imperial) for v in (self.low, self.high, self.step))
        return low, high, float(f"{step:.1g}")

    def show(self, imperial: bool) -> float:
        """Draw the input in the chosen system and return its value in metric units."""
        low, high, step = self.limits(imperial)
        value = st.number_input(unit_symbol(f"{self.label} ({unit(self.quantity, imperial)})"), low,
                                high, step=step, format=self.formats[int(imperial)], key=self.key,
                                help=self.help)
        return float(to_metric(value, self.quantity, imperial))

    def stored(self, imperial: bool, fallback: float) -> float:
        """The input's value in metric units, read from the session (where it is in the
        `imperial` system); `fallback` (metric) when it has none."""
        value = st.session_state.get(self.key)
        return fallback if value is None else float(to_metric(value, self.quantity, imperial))

    def convert(self, imperial: bool) -> None:
        """After a switch to `imperial` (True) or metric (False): convert the stored value
        into the new system, kept within the limits (Streamlit resets a value outside them)."""
        if st.session_state.get(self.key) is None:
            return
        low, high, _ = self.limits(imperial)
        value = self.display(self.stored(not imperial, 0.0), imperial)
        st.session_state[self.key] = min(max(value, low), high)


def _pulp_fields(key: str) -> tuple[UnitField, UnitField]:
    """The solids rate and solid density inputs of feed editor `key`."""
    return (UnitField(page_key(key, "solids"), "Solids feed rate", "rate", 0.1, 20000.0, 10.0,
                      "Dry solids in the feed."),
            UnitField(page_key(key, "density"), "Solid density", "density_t_m3", 1.0, 20.0, 0.05,
                      "Density of the solid particles (2.65 t/m3 for quartz)."))


@st.cache_data(show_spinner=False)
def book_feeds() -> dict[str, FeedSpec]:
    """The book feeds whose data file exists in data/, by name."""
    feeds = {}
    for name, (file, column, pulp) in BOOK_FEEDS.items():
        if (DATA_DIR / file).exists():
            meshes, passing = read_size_csv(DATA_DIR / file, column)
            feeds[name] = FeedSpec(name, tuple(meshes), tuple(passing), **pulp)
    return feeds


def _pulp_values(key: str, spec: FeedSpec, imperial: bool = False) -> dict[str, float]:
    """Widget values for the pulp inputs of feed editor `key`, in the chosen unit system."""
    solids, density = _pulp_fields(key)
    return {solids.key: solids.display(spec.solids_tph, imperial),
            page_key(key, "pct_solids"): spec.percent_solids,
            density.key: density.display(spec.density_t_m3, imperial)}


def _pulp_metric(key: str, default: FeedSpec, imperial: bool) -> dict[str, float]:
    """The pulp inputs of feed editor `key` as FeedSpec values (metric); `default` fills gaps."""
    solids, density = _pulp_fields(key)
    return {"solids_tph": solids.stored(imperial, default.solids_tph),
            "percent_solids": st.session_state.get(page_key(key, "pct_solids"), default.percent_solids),
            "density_t_m3": density.stored(imperial, default.density_t_m3)}


def feed_example_values(key: str, spec: FeedSpec, imperial: bool = False) -> dict[str, Any]:
    """Widget values that load `spec` into feed editor `key` (for layout.example_button),
    with the pulp in the chosen unit system.

    The table version goes up by one, so earlier edits of the table are dropped.
    """
    version = st.session_state.get(page_key(key, "version"), 0) + 1
    return {page_key(key, "source"): spec.name, page_key(key, "retained"): False,
            **_pulp_values(key, spec, imperial), page_key(key, "version"): version}


def _same_points(points: tuple[np.ndarray, np.ndarray], spec: FeedSpec) -> bool:
    """True when the sieve points (um, %) are those of `spec`."""
    meshes, passing = points
    return (len(meshes) == len(spec.meshes_um) and bool(np.allclose(meshes, spec.meshes_um))
            and bool(np.allclose(passing, spec.passing_pct)))


def feed_units_changed(key: str, default: FeedSpec, imperial: bool) -> None:
    """Call from a page's unit switch: convert the pulp inputs of feed editor `key` into the
    new system and keep an edited sieve table as Own data, then draw a fresh table."""
    for field in _pulp_fields(key):
        field.convert(imperial)
    specs = _specs(key, default)
    source, points = st.session_state.get(page_key(key, "source")), measured_points(key)
    if source in specs and points is not None and (source == OWN_DATA
                                                   or not _same_points(points, specs[source])):
        st.session_state[page_key(key, "own")] = FeedSpec(
            OWN_DATA, tuple(points[0]), tuple(points[1]), **_pulp_metric(key, default, imperial))
        st.session_state[page_key(key, "source")] = OWN_DATA
    st.session_state[page_key(key, "version")] = st.session_state.get(page_key(key, "version"), 0) + 1


def is_book_feed(key: str, name: str) -> bool:
    """True when feed editor `key` holds book feed `name` unchanged in this run."""
    points = measured_points(key)
    return (st.session_state.get(page_key(key, "source")) == name and points is not None
            and _same_points(points, book_feeds()[name]))


def stored_feeds() -> dict[str, dict[str, Any]]:
    """The feed library of this session: name -> {"stream": Stream, "source": text}."""
    return st.session_state.setdefault(FEEDS_KEY, {})


def keep_feed(name: str, stream: Stream, source: str) -> None:
    """Put `stream` into the feed library under `name` (a feed of that name is replaced)."""
    if not name.strip():
        raise ValueError("The feed needs a name, e.g. 'Plant feed March'.")
    stored_feeds()[name.strip()] = {"stream": stream, "source": source}


def rename_feed(old: str, new: str) -> None:
    """Rename a stored feed; ValueError for an empty name or one that is taken."""
    feeds, new = stored_feeds(), new.strip()
    if not new:
        raise ValueError("The new feed name is empty: type a name.")
    if new != old and (new in feeds or new in book_feeds()):
        raise ValueError(f"A feed called '{new}' exists already: choose another name.")
    st.session_state[FEEDS_KEY] = {new if name == old else name: feed for name, feed in feeds.items()}
    if st.session_state.get(FEED_SOURCE_KEY) == old:
        st.session_state[FEED_SOURCE_KEY] = new


def delete_feed(name: str) -> None:
    """Take a stored feed out of the library (and out of the editors' Stored feed choice)."""
    stored_feeds().pop(name, None)
    if st.session_state.get(FEED_SOURCE_KEY) == name:
        st.session_state.pop(FEED_KEY, None)
        st.session_state.pop(FEED_SOURCE_KEY, None)


def store_feed(stream: Stream, source: str) -> None:
    """Keep `stream` in st.session_state["feed"] and in the feed library (named `source`) for
    the other tools, and confirm with a toast."""
    st.session_state[FEED_KEY] = stream
    st.session_state[FEED_SOURCE_KEY] = source
    keep_feed(source, stream, f"Stored by a page ({source})")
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


def _table(spec: FeedSpec, retained: bool, imperial: bool = False) -> pd.DataFrame:
    """Starting rows of the editor: mesh (um, or in) and % passing, or mass retained plus a
    pan row."""
    meshes = list(to_display(spec.meshes_um, "size_um", imperial))
    if not retained:
        return pd.DataFrame({MESH: meshes, VALUE: spec.passing_pct})
    mass, pan = retained_from_passing(spec.passing_pct)
    return pd.DataFrame({MESH: [*meshes, np.nan], VALUE: [*mass, pan]})


def _columns(retained: bool, imperial: bool = False) -> dict[str, Any]:
    """Column labels, help texts and limits of the editor table."""
    size = unit("size_um", imperial)
    mesh = st.column_config.NumberColumn(
        unit_symbol(f"Mesh ({size})"), min_value=0.0, format="localized",
        help=unit_symbol(f"Sieve opening ({size})." + (" Leave it empty for the pan." if retained else "")))
    if retained:
        value = st.column_config.NumberColumn(
            "Mass retained (g)", min_value=0.0, format="localized",
            help="Mass on each sieve in g (any mass unit works: BeneSim uses the share of the total).")
    else:
        value = st.column_config.NumberColumn(
            "Passing (%)", min_value=0.0, max_value=100.0, format="localized",
            help="Cumulative % of the sample finer than the mesh, 0 to 100.")
    return {MESH: mesh, VALUE: value}


def _specs(key: str, default: FeedSpec, extra: Sequence[FeedSpec] = ()) -> dict[str, FeedSpec]:
    """Editable sources by name: the default, the page's other example feeds (`extra`), the
    book feeds, then own data."""
    specs = {default.name: default, **{spec.name: spec for spec in extra}, **book_feeds()}
    specs[OWN_DATA] = st.session_state.get(page_key(key, "own")) or replace(default, name=OWN_DATA)
    return specs


def stored_label(name: str) -> str:
    """Selectbox label of a stored feed, e.g. "Stored feed (Size analysis)"."""
    return f"Stored feed ({name})"


def _latest_label() -> str | None:
    """Selectbox label of the feed stored last by a page, or None when there is none."""
    if not isinstance(st.session_state.get(FEED_KEY), Stream):
        return None
    return stored_label(st.session_state.get(FEED_SOURCE_KEY, "another page"))


def stored_streams() -> dict[str, Stream]:
    """Every stored feed by selectbox label: the feed library, then the feed stored last."""
    streams = {stored_label(name): feed["stream"] for name, feed in stored_feeds().items()
               if isinstance(feed.get("stream"), Stream)}
    latest = _latest_label()
    return {**streams, latest: st.session_state[FEED_KEY]} if latest else streams


def _load_pulp(key: str, specs: Mapping[str, FeedSpec], imperial: bool) -> None:
    """Selectbox callback: put the pulp settings of the chosen source into the inputs."""
    spec = specs.get(st.session_state[page_key(key, "source")])
    if spec is not None:
        st.session_state.update(_pulp_values(key, spec, imperial))


def _metric_meshes(meshes: np.ndarray, imperial: bool) -> np.ndarray:
    """Mesh sizes as typed in the chosen system (um, or in), in um."""
    return np.round(to_metric(meshes, "size_um", imperial), 9)


def _use_pasted(key: str, default: FeedSpec, imperial: bool) -> None:
    """Paste button callback: the pasted rows become the "Own data" source."""
    retained = bool(st.session_state.get(page_key(key, "retained"), False))
    st.session_state[page_key(key, "paste_error")] = ""
    try:
        meshes, passing = read_rows(parse_pasted(st.session_state.get(page_key(key, "paste"), "")),
                                    retained)
    except ValueError as exc:
        st.session_state[page_key(key, "paste_error")] = unit_symbol(str(exc))
        return
    st.session_state[page_key(key, "own")] = FeedSpec(
        OWN_DATA, tuple(_metric_meshes(meshes, imperial)), tuple(passing),
        **_pulp_metric(key, default, imperial))
    st.session_state[page_key(key, "source")] = OWN_DATA
    st.session_state[page_key(key, "version")] = st.session_state.get(page_key(key, "version"), 0) + 1
    st.session_state[page_key(key, "paste")] = ""
    st.toast(f"Pasted {len(meshes)} sieves into Own data", icon=":material/content_paste:")


def lab_files(folder: Path | None = None) -> list[Path]:
    """The .csv files of my own lab data in `folder` (default data/own), by name, without the template."""
    folder = LAB_DIR if folder is None else folder
    return sorted(p for p in folder.glob("*.csv") if p.name != LAB_TEMPLATE) if folder.is_dir() else []


def load_lab_data(key: str, default: FeedSpec, path: Path) -> None:
    """Button callback: the sieve masses of a lab file (columns size in um and mass retained in g; the
    pan row has no size) become the "Own data" source of feed editor `key`, shown as mass retained.
    A file that cannot be read leaves a plain message (lab_error)."""
    st.session_state[page_key(key, "lab_error")] = ""
    try:
        meshes, passing = read_rows(parse_pasted(Path(path).read_text(encoding="utf-8")), retained=True)
    except (OSError, ValueError) as exc:
        st.session_state[page_key(key, "lab_error")] = f"{Path(path).name}: {unit_symbol(str(exc))}"
        return
    st.session_state[page_key(key, "own")] = FeedSpec(OWN_DATA, tuple(_metric_meshes(meshes, False)), tuple(passing),
                                                      **_pulp_metric(key, default, False))
    st.session_state[page_key(key, "source")] = OWN_DATA
    st.session_state[page_key(key, "retained")] = True
    st.session_state[page_key(key, "version")] = st.session_state.get(page_key(key, "version"), 0) + 1
    st.toast(f"Loaded {len(meshes)} sieves from {Path(path).name} into Own data", icon=":material/science:")


def _paste_box(key: str, default: FeedSpec, imperial: bool) -> None:
    """A popover with a text box for two columns copied from Excel."""
    with st.popover("Paste from Excel", icon=":material/content_paste:", width="stretch"):
        st.text_area(unit_symbol(f"Two columns: mesh size ({unit('size_um', imperial)}) and the value"),
                     key=page_key(key, "paste"), height=160,
                     placeholder="1.5\t88.58\n1.0\t72.73" if imperial else "6800\t99.5\n4750\t97.5",
                     help="Copy two columns from Excel: mesh size and % passing (or mass retained "
                          "when the switch is on). A first line of headings is skipped.")
        st.button("Use pasted data", key=page_key(key, "paste_use"), type="primary",
                  icon=":material/check:", on_click=_use_pasted, args=(key, default, imperial))
        if st.session_state.get(page_key(key, "paste_error")):
            st.error(st.session_state[page_key(key, "paste_error")], icon=":material/error:")


def _pulp_inputs(key: str, imperial: bool) -> tuple[float, float, float]:
    """Solids feed rate (t/h), solids by mass (%) and solid density (t/m3), shown in the
    chosen unit system and returned in metric units."""
    solids, density = _pulp_fields(key)
    rate = solids.show(imperial)
    percent = st.number_input("Solids by mass (%)", min_value=1.0, max_value=100.0, step=1.0,
                              key=page_key(key, "pct_solids"),
                              help="Solids as % of the pulp mass; the rest is water.")
    return rate, percent, density.show(imperial)


def _stored_feed(key: str, stream: Stream, imperial: bool) -> Stream:
    """Show a stored feed (read only) and keep its sieve points for measured_points."""
    by_size, _ = stream.to_table()
    size, rate = unit("size_um", imperial), unit("rate", imperial)
    by_size = by_size.assign(**{"Mesh (um)": to_display(by_size["Mesh (um)"], "size_um", imperial),
                                "Solids (t/h)": to_display(by_size["Solids (t/h)"], "rate", imperial)})
    by_size = by_size.rename(columns={"Mesh (um)": f"Mesh ({size})", "Solids (t/h)": f"Solids ({rate})"})
    st.dataframe(fmt_table(by_size.rename(columns=unit_symbol)), hide_index=True, height=240)
    st.caption(f"{fmt(float(to_display(stream.solids_tph, 'rate', imperial)), rate)} solids, "
               f"{fmt(stream.percent_solids, '%')} solids by mass, {len(stream.types)} particle "
               "type(s). Choose another source to edit a feed.")
    st.session_state[page_key(key, "points")] = (stream.grid.meshes, stream.passing)
    return stream


def _init(key: str, default: FeedSpec, options: list[str], imperial: bool, first: str) -> None:
    """First run (or after a reset): start the editor on source `first`, with the pulp of
    `default` in the chosen unit system."""
    if st.session_state.get(page_key(key, "source")) not in options:
        st.session_state[page_key(key, "source")] = first
        st.session_state.update(_pulp_values(key, default, imperial))
    for name, value in _pulp_values(key, default, imperial).items():
        st.session_state.setdefault(name, value)
    st.session_state.setdefault(page_key(key, "version"), 0)
    st.session_state.pop(page_key(key, "points"), None)


def _build(key: str, table: pd.DataFrame, retained: bool, pulp: tuple[float, float, float],
           imperial: bool) -> Stream:
    """Turn the edited table and the pulp inputs (metric) into a Stream; ValueError on bad data."""
    typed, passing = read_rows(table, retained)
    meshes = _metric_meshes(typed, imperial)
    grid_meshes, grid_passing = add_top_mesh(meshes, passing)
    stream = Stream.from_passing(SizeGrid(tuple(grid_meshes)), grid_passing, *pulp)
    st.session_state[page_key(key, "points")] = (meshes, passing)
    if grid_meshes.size > meshes.size:
        top = fmt(float(to_display(grid_meshes[0], "size_um", imperial)), unit("size_um", imperial))
        st.info(f"A top mesh of {top} (one root-2 step above the coarsest "
                f"sieve) with 100 % passing was added, so the {fmt_pct(1.0 - passing[0] / 100.0)} on the "
                "coarsest sieve forms a size class.", icon=":material/info:")
    return stream


def feed_editor(key: str, default: FeedSpec, imperial: bool = False,
                prefer_stored: bool = False, extra: Sequence[FeedSpec] = ()) -> Stream | None:
    """The Feed section: choose a book feed, a stored feed or own data; edit the sieve
    analysis (% passing or mass retained, or paste two columns from Excel) and the pulp.

    imperial=True shows mesh sizes in inches, the solids rate in short t/h and the density
    in lb/ft3 (the page calls feed_units_changed when its unit switch changes).
    prefer_stored=True starts on the feed stored by another page when there is one.
    extra: more example feeds of the page, listed after the default.
    Returns the feed Stream (metric), or None after a plain message when the data are not
    valid. The sieve points as entered (um, %) are kept for measured_points(key).
    """
    specs = _specs(key, default, extra)
    stored, latest = stored_streams(), _latest_label()
    options = list(specs) + list(stored)
    _init(key, default, options, imperial, latest if prefer_stored and latest else default.name)
    error: ValueError | None = None
    stream = None
    with section("Feed", ":material/input:"):
        source = st.selectbox("Feed source", options, key=page_key(key, "source"),
                              on_change=_load_pulp, args=(key, specs, imperial),
                              help="A feed from the book, a feed stored by a page or in the Library, or your own data.")
        if source in stored:
            return _stored_feed(key, stored[source], imperial)
        retained = st.toggle("Enter mass retained instead of % passing", key=page_key(key, "retained"),
                             help="Type the mass on each sieve and in the pan; BeneSim works out % passing.")
        version = st.session_state[page_key(key, "version")]
        table = st.data_editor(_table(specs[source], retained, imperial), num_rows="dynamic",
                               hide_index=True, column_config=_columns(retained, imperial),
                               width="stretch",
                               key=page_key(key, f"table_{options.index(source)}_{retained:d}_"
                                                 f"{imperial:d}_{version}"))
        _paste_box(key, default, imperial)
        pulp = _pulp_inputs(key, imperial)
        try:
            stream = _build(key, table, retained, pulp, imperial)
        except ValueError as exc:
            error = exc
    if error is not None:
        show_error(error)
    return stream
