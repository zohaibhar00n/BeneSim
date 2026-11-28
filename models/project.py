"""BeneSim project files, like the project files of commercial simulators: one JSON document
that holds a session's page settings, feeds, flowsheets, report items, saved cases and
calibrations. Also the data of the Library page: the minerals table and feeds as CSV.

    {"benesim_project": 1,
     "meta": {"name", "author", "created", "modified", "app_version"},
     "settings": {...}, "feeds": {...}, "flowsheets": {...},
     "report_items": [...], "cases": [...], "calibrations": {...}}

Only JSON-safe values are saved (numbers, strings, booleans, lists and dicts); a Stream is
saved through Stream.to_dict. No streamlit here.
"""

import json
import math
from collections.abc import Container, Iterable, Mapping
from datetime import datetime
from io import StringIO
from typing import Any

import numpy as np
import pandas as pd

from models.plant import stream_summary
from models.sizes import DATA_DIR, SizeGrid, add_top_mesh, check_points
from models.stream import Stream

PROJECT_VERSION = 1
VERSION_KEY = "benesim_project"
META_KEYS = ("name", "author", "created", "modified", "app_version")
SECTIONS: dict[str, type] = {"settings": dict, "feeds": dict, "flowsheets": dict, "report_items": list,
                             "cases": list, "calibrations": dict}
FILE_SUFFIX = ".benesim"
DEMO_NAME = "BeneSim demo project"
MINERALS_FILE = DATA_DIR / "minerals.csv"
USER_SOURCE = "user"
MESH_COLUMN, PASSING_COLUMN = "mesh_um", "percent_passing"


class _Skip:
    """Marks a value that cannot be saved as JSON."""


SKIP = _Skip()


# ---- JSON-safe values -------------------------------------------------------------------------


def json_safe(value: Any) -> Any:
    """`value` as plain JSON: None, booleans, whole numbers, finite floats and strings as they
    are, tuples as lists, dicts with string keys, a Stream through Stream.to_dict; SKIP when any
    part is something else (an array, a table, a file, NaN)."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else SKIP
    if isinstance(value, Stream):
        return value.to_dict()
    if isinstance(value, (list, tuple)):
        items = [json_safe(v) for v in value]
        return SKIP if any(v is SKIP for v in items) else items
    if isinstance(value, Mapping) and all(isinstance(k, str) for k in value):
        items = {k: json_safe(v) for k, v in value.items()}
        return SKIP if any(v is SKIP for v in items.values()) else items
    return SKIP


def _safe_section(value: Any) -> dict[str, Any] | list[Any]:
    """A dict or list section with every entry that cannot be saved left out."""
    if isinstance(value, Mapping):
        items = {str(k): json_safe(v) for k, v in value.items()}
        return {k: v for k, v in items.items() if v is not SKIP}
    return [v for v in (json_safe(item) for item in value or []) if v is not SKIP]


def select_settings(state: Mapping[str, Any], prefixes: Iterable[str],
                    exclude: Container[str] = ()) -> dict[str, Any]:
    """The values of `state` whose key starts with a page prefix and "_" (e.g. "hydrocyclone_Dc"),
    leaving out the keys in `exclude` and values that cannot be saved as JSON; sorted by key."""
    starts = tuple(f"{p}_" for p in prefixes)
    chosen = {}
    for key in sorted(str(k) for k in state.keys()):
        if key.startswith(starts) and key not in exclude:
            value = json_safe(state[key])
            if value is not SKIP:
                chosen[key] = value
    return chosen


# ---- the project document ---------------------------------------------------------------------


def new_meta(name: str, author: str, app_version: str, now: datetime | None = None) -> dict[str, str]:
    """Meta data of a new project; created and modified are ISO times (seconds)."""
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    return {"name": name, "author": author, "created": stamp, "modified": stamp, "app_version": app_version}


def to_json(state: Mapping[str, Any]) -> str:
    """The project text of `state` ({"meta": {...}, "settings": {...}, "feeds": {...}, ...}; a
    missing section is saved empty). Entries that cannot be saved as JSON are left out."""
    meta = {k: str(state.get("meta", {}).get(k, "")) for k in META_KEYS}
    document = {VERSION_KEY: PROJECT_VERSION, "meta": meta,
                **{name: _safe_section(state.get(name, kind())) for name, kind in SECTIONS.items()}}
    return json.dumps(document, indent=1)


def _parse(text: str | bytes) -> dict[str, Any]:
    """The JSON object of a project file; ValueError when it is not one."""
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ValueError("The file is not a BeneSim project: it is not valid JSON text.") from None
    if not isinstance(data, dict) or VERSION_KEY not in data:
        raise ValueError(f"The file is not a BeneSim project: it has no '{VERSION_KEY}' number.")
    number = data[VERSION_KEY]
    if isinstance(number, bool) or not isinstance(number, int) or number < 1:
        raise ValueError(f"The project file is damaged: '{VERSION_KEY}' must be a whole number from 1; got {number!r}.")
    return data


def _check_feeds(feeds: Mapping[str, Any]) -> None:
    """ValueError naming the feed whose stream data cannot be read."""
    for name, feed in feeds.items():
        try:
            Stream.from_dict(feed["stream"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"The project file is damaged: feed '{name}' has no valid stream ({exc}).") from None


def from_json(text: str | bytes) -> dict[str, Any]:
    """Read a project file into plain dicts: "benesim_project", "meta", the six sections and
    "warnings" (a list of plain sentences, empty when there is nothing to say).

    A file from a newer BeneSim (a higher "benesim_project" number) is read with a warning;
    unknown keys are ignored; a broken file raises ValueError with a plain message.
    """
    data = _parse(text)
    warnings = []
    if data[VERSION_KEY] > PROJECT_VERSION:
        warnings.append(f"This project was saved by a newer BeneSim (project file {data[VERSION_KEY]}; this "
                        f"BeneSim reads {PROJECT_VERSION}). It is opened as far as it can be read: check the "
                        "settings, and save it again to keep it in this version.")
    meta = data.get("meta", {})
    if not isinstance(meta, dict):
        raise ValueError("The project file is damaged: 'meta' must be a group of names and values.")
    project = {VERSION_KEY: data[VERSION_KEY], "meta": {k: str(meta.get(k, "")) for k in META_KEYS}}
    for name, kind in SECTIONS.items():
        value = data.get(name, kind())
        if not isinstance(value, kind):
            raise ValueError(f"The project file is damaged: '{name}' must be a {'list' if kind is list else 'group'}.")
        project[name] = value
    _check_feeds(project["feeds"])
    return {**project, "warnings": warnings}


def file_name(name: str) -> str:
    """The file name of a project: its name with unsafe characters replaced, plus .benesim."""
    safe = "".join(c if c.isalnum() or c in " -_" else "_" for c in name).strip() or "BeneSim project"
    return f"{safe}{FILE_SUFFIX}"


# ---- the Library: feeds and minerals ----------------------------------------------------------


def feed_row(name: str, source: str, stream: Stream) -> dict[str, Any]:
    """One row of the feeds table: name, source, solids (t/h), solids (% by mass), D50 and D80
    (um; NaN where they cannot be found) and the number of particle types."""
    summary = stream_summary(stream)
    return {"Name": name, "Source": source, "Solids (t/h)": summary["solids_tph"],
            "Solids (%)": summary["percent_solids"], "D50 (um)": summary["d50_um"], "D80 (um)": summary["d80_um"],
            "Particle types": len(stream.types)}


def feed_csv(stream: Stream) -> str:
    """The size distribution of `stream` as CSV text: mesh_um and percent_passing, coarse to fine."""
    table = pd.DataFrame({MESH_COLUMN: stream.grid.meshes, PASSING_COLUMN: stream.passing})
    return table.to_csv(index=False)


def csv_points(text: str | bytes) -> pd.DataFrame:
    """The columns mesh_um and percent_passing of a CSV file (lines starting with # are
    comments); ValueError when the file cannot be read or a column is missing."""
    try:
        table = pd.read_csv(StringIO(text.decode("utf-8-sig") if isinstance(text, bytes) else text), comment="#")
    except (UnicodeDecodeError, pd.errors.ParserError, pd.errors.EmptyDataError):
        raise ValueError("The CSV file cannot be read: save it as plain CSV text with a heading line.") from None
    missing = [c for c in (MESH_COLUMN, PASSING_COLUMN) if c not in table]
    if missing:
        raise ValueError(f"The CSV file needs the columns {MESH_COLUMN} and {PASSING_COLUMN}; it has no "
                         f"{' or '.join(missing)}.")
    return table[[MESH_COLUMN, PASSING_COLUMN]]


def stream_from_points(meshes_um: Iterable[float], passing_pct: Iterable[float], solids_tph: float,
                       percent_solids: float, density_t_m3: float) -> Stream:
    """A one-type feed from a sieve analysis, with the checks of the feed editor: meshes in um
    (above 0, each once) with % passing (0 to 100, rising towards coarser meshes); a top mesh
    with 100 % passing is added when the coarsest point is below 100 %. solids_tph in t/h,
    percent_solids in % by mass, density_t_m3 in t/m3. ValueError for bad data."""
    meshes, passing = check_points(np.asarray(list(meshes_um), float), np.asarray(list(passing_pct), float))
    grid_meshes, grid_passing = add_top_mesh(meshes, passing)
    return Stream.from_passing(SizeGrid(tuple(grid_meshes)), grid_passing, solids_tph, percent_solids, density_t_m3)


def feed_from_csv(text: str | bytes, solids_tph: float, percent_solids: float, density_t_m3: float) -> Stream:
    """A feed from a CSV file with the columns mesh_um and percent_passing (csv_points) and the
    pulp: solids_tph in t/h, percent_solids in % by mass, density_t_m3 in t/m3. Empty rows are
    ignored; ValueError for a missing number or a bad sieve analysis."""
    table = csv_points(text).dropna(how="all").apply(pd.to_numeric, errors="coerce")
    if table.empty:
        raise ValueError("The CSV file holds no sieve points: add rows of mesh_um and percent_passing.")
    if table.isna().any().any():
        raise ValueError("Every row of the CSV file needs a number in mesh_um and in percent_passing.")
    return stream_from_points(table[MESH_COLUMN], table[PASSING_COLUMN], solids_tph, percent_solids, density_t_m3)


def read_minerals() -> pd.DataFrame:
    """The particle data used in the prompts (data/minerals.csv), each with its source: name,
    density in kg/m3, assays, magnetic susceptibility, flotation rate classes and source."""
    table = pd.read_csv(MINERALS_FILE, comment="#", dtype=str, keep_default_na=False)
    return table.assign(density_kg_m3=table["density_kg_m3"].astype(float))


def mineral(name: str, density_kg_m3: float, assays: str = "", susceptibility: str = "",
            rate_classes: str = "", source: str = "") -> dict[str, Any]:
    """A user mineral as a row of the minerals table; an empty source becomes "user".

    density_kg_m3 in kg/m3 (above 0 up to 25,000); assays, susceptibility and rate classes are
    free text, e.g. "Cu_pct=34.63". ValueError for an empty name or a density out of range.
    """
    if not name.strip():
        raise ValueError("The mineral needs a name, e.g. 'pyrite'.")
    if not (math.isfinite(density_kg_m3) and 0 < density_kg_m3 <= 25000):
        raise ValueError(f"Density of '{name.strip()}' must lie above 0 and up to 25,000 kg/m3; got {density_kg_m3}.")
    return {"name": name.strip(), "density_kg_m3": float(density_kg_m3), "assays": assays.strip(),
            "magnetic_susceptibility": susceptibility.strip(), "rate_classes": rate_classes.strip(),
            "source": source.strip() or USER_SOURCE}
