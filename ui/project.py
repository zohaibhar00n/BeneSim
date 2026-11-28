"""The Project menu at the top of the sidebar: project name, New, Open, Save and Load demo project.

A project file (models/project.py) holds every session value whose key starts with a page
prefix (the inputs of the pages), the feed library, the flowsheets kept in the project, the
report items, the saved cases and the calibrated cyclone. Buttons, download buttons, file
uploaders and table editors are never saved: Streamlit does not let a session value set them.
"""

from collections.abc import Mapping
from datetime import datetime
from typing import Any

import streamlit as st
from streamlit.runtime.state import get_session_state

from models.project import DEMO_NAME, file_name, from_json, new_meta, select_settings, to_json
from models.sizes import DATA_DIR
from models.stream import Stream
from ui.about import APP_VERSION, AUTHOR
from ui.calibration import STORE as CALIBRATION_KEY
from ui.cases import CASES_KEY
from ui.flowsheet_builder import FLOWSHEETS_KEY
from ui.inputs import FEED_KEY, FEED_SOURCE_KEY, FEEDS_KEY
from ui.layout import show_error
from ui.registry import PAGES
from ui.report import REPORT_KEY
from ui.state import page_key

PREFIX = "project"
NAME_KEY, CREATED_KEY = page_key(PREFIX, "name"), page_key(PREFIX, "created")
OPEN_VERSION_KEY, MESSAGES_KEY = page_key(PREFIX, "open_version"), page_key(PREFIX, "messages")
READ_ONLY_KEY = page_key(PREFIX, "read_only")
DEFAULT_NAME = "Untitled project"
DEMO_FILE = DATA_DIR / "demo_project.benesim"
STORE_KEYS = frozenset({FEEDS_KEY, FLOWSHEETS_KEY, REPORT_KEY, CASES_KEY, CALIBRATION_KEY, FEED_KEY,
                        FEED_SOURCE_KEY})
# Streamlit value types of widgets that a session value may not set.
READ_ONLY_TYPES = frozenset({"trigger_value", "string_trigger_value", "json_trigger_value",
                             "file_uploader_state_value", "chat_input_value", "json_value"})
WIDGET_STATE_WORDS = ("edited_rows", "selection")  # table editor and chart selection states


def page_prefixes() -> list[str]:
    """The key prefix of every page: the page file's name, e.g. "hydrocyclone"."""
    return [p.path.stem for p in PAGES]


def _read_only_keys() -> set[str]:
    """Keys of the buttons, download buttons and file uploaders of this run and earlier runs.

    Streamlit has no public list of them, so its session state is read; when that fails, the
    keys found before are used."""
    known: set[str] = st.session_state.setdefault(READ_ONLY_KEY, set())
    try:
        state = get_session_state()._state
        names = state._key_id_mapper.id_key_mapping
        widgets = state._new_widget_state.widget_metadata
        known.update(names[w] for w, meta in widgets.items() if w in names and meta.value_type in READ_ONLY_TYPES)
    except (AttributeError, KeyError):
        pass
    return known


def _widget_states(state: Mapping[str, Any]) -> set[str]:
    """Keys whose value is the state of a table editor or a chart selection."""
    return {k for k, v in state.items()
            if isinstance(v, Mapping) and any(word in v for word in WIDGET_STATE_WORDS)}


def meta() -> dict[str, str]:
    """Name, author, created and modified times and the app version of this project."""
    data = new_meta(st.session_state.get(NAME_KEY) or DEFAULT_NAME, AUTHOR, APP_VERSION)
    return {**data, "created": st.session_state.get(CREATED_KEY, data["created"])}


def collect_state() -> dict[str, Any]:
    """The project of this session, for models/project.to_json."""
    state = st.session_state
    exclude = STORE_KEYS | _read_only_keys() | _widget_states({k: state[k] for k in state.keys()})
    calibration = state.get(CALIBRATION_KEY)
    return {"meta": meta(), "settings": select_settings(state, page_prefixes(), exclude),
            "feeds": {name: dict(feed) for name, feed in state.get(FEEDS_KEY, {}).items()},
            "flowsheets": state.get(FLOWSHEETS_KEY, {}), "report_items": state.get(REPORT_KEY, []),
            "cases": state.get(CASES_KEY, []),
            "calibrations": {CALIBRATION_KEY: calibration} if calibration else {}}


def _clear_project() -> None:
    """Forget the page inputs and the stored feeds, flowsheets, report items, cases and calibration
    (the states of buttons and file uploaders stay: Streamlit owns them)."""
    starts, read_only = tuple(f"{p}_" for p in page_prefixes()), _read_only_keys()
    for key in [k for k in st.session_state.keys()
                if (str(k).startswith(starts) and k not in read_only) or k in STORE_KEYS]:
        del st.session_state[key]


def restore_state(project: Mapping[str, Any]) -> None:
    """Replace this session's project by `project` (from models/project.from_json)."""
    feeds = {name: {"stream": Stream.from_dict(feed["stream"]), "source": str(feed.get("source", "Project file"))}
             for name, feed in project["feeds"].items()}
    _clear_project()
    starts, read_only = tuple(f"{p}_" for p in page_prefixes()), _read_only_keys()
    for key, value in project["settings"].items():
        if key.startswith(starts) and key not in read_only:
            st.session_state[key] = value
    st.session_state.update({FEEDS_KEY: feeds, FLOWSHEETS_KEY: dict(project["flowsheets"]),
                             REPORT_KEY: list(project["report_items"]), CASES_KEY: list(project["cases"])})
    if isinstance(project["calibrations"].get(CALIBRATION_KEY), Mapping):
        st.session_state[CALIBRATION_KEY] = dict(project["calibrations"][CALIBRATION_KEY])
    st.session_state[NAME_KEY] = project["meta"]["name"] or DEFAULT_NAME
    st.session_state[CREATED_KEY] = project["meta"]["created"] or meta()["created"]


def open_text(text: str | bytes) -> bool:
    """Open a project file's text: restore it and confirm, or keep a plain error for the menu.
    Returns whether it opened."""
    try:
        project = from_json(text)
        restore_state(project)
    except ValueError as exc:
        st.session_state[MESSAGES_KEY] = [("error", str(exc))]
        return False
    st.session_state[MESSAGES_KEY] = [("warning", w) for w in project["warnings"]]
    st.toast(f"Project opened: {st.session_state[NAME_KEY]}", icon=":material/folder_open:")
    return True


def _upload_key() -> str:
    """Key of the Open uploader; a new key after each file, so the same file can be opened again."""
    return page_key(PREFIX, f"open_{st.session_state.get(OPEN_VERSION_KEY, 0)}")


def open_upload() -> None:
    """Callback of the Open uploader."""
    upload = st.session_state.get(_upload_key())
    if upload is not None:
        open_text(upload.getvalue())
        st.session_state[OPEN_VERSION_KEY] = st.session_state.get(OPEN_VERSION_KEY, 0) + 1


def load_demo() -> None:
    """Callback of "Load demo project": open data/demo_project.benesim."""
    if not DEMO_FILE.exists():
        st.session_state[MESSAGES_KEY] = [("error", f"The demo project file {DEMO_FILE.name} is missing in data/.")]
        return
    open_text(DEMO_FILE.read_text(encoding="utf-8"))


def new_project() -> None:
    """Forget everything and start an untitled project."""
    st.session_state.clear()
    st.session_state[NAME_KEY] = DEFAULT_NAME
    st.session_state[CREATED_KEY] = datetime.now().isoformat(timespec="seconds")


@st.dialog("New project?", icon=":material/note_add:")
def confirm_new() -> None:
    """Ask before a new project clears the inputs, feeds, report items and saved cases."""
    st.write("A new project clears every input, stored feed, flowsheet, report item and saved case of this "
             "session. Save the project first to keep them.")
    with st.container(horizontal=True):
        if st.button("New project", type="primary", icon=":material/note_add:", key=page_key(PREFIX, "new_yes")):
            new_project()
            st.rerun()
        if st.button("Cancel", key=page_key(PREFIX, "new_no")):
            st.rerun()


def demo_button(key: str, width: str = "stretch") -> None:
    """The "Load demo project" button."""
    st.button("Load demo project", key=key, icon=":material/folder_special:", on_click=load_demo, width=width,
              help=f"Open {DEMO_NAME}: book feeds, the grinding and crushing templates, the Example 10.2 cyclone "
                   "and three saved cases of the grinding circuit.")


def _messages() -> None:
    """The warning or error of the last Open, shown once."""
    for kind, text in st.session_state.pop(MESSAGES_KEY, []):
        if kind == "error":
            show_error(ValueError(text))
        else:
            st.warning(text, icon=":material/warning:")


def project_menu() -> None:
    """The Project popover: name, New, Open, Save and Load demo project. Draw it after the page,
    in a sidebar container made before it, so that Save sees the page's buttons."""
    st.session_state.setdefault(NAME_KEY, DEFAULT_NAME)
    st.session_state.setdefault(CREATED_KEY, datetime.now().isoformat(timespec="seconds"))
    name = st.session_state[NAME_KEY] or DEFAULT_NAME
    with st.popover(f"Project: {name}", icon=":material/folder:", width="stretch"):
        st.text_input("Project name", key=NAME_KEY, max_chars=80,
                      help="The name of the project; the saved file is called after it.")
        if st.button("New", key=page_key(PREFIX, "new"), icon=":material/note_add:", width="stretch",
                     help="Start an empty project (asks first)."):
            confirm_new()
        st.file_uploader("Open project (.benesim)", type=["benesim"], key=_upload_key(), on_change=open_upload,
                         help="A project file saved by BeneSim.")
        st.download_button("Save project", to_json(collect_state()), file_name=file_name(name),
                           mime="application/json", key=page_key(PREFIX, "save"), icon=":material/download:",
                           on_click="ignore", width="stretch",
                           help="Download the inputs, feeds, flowsheets, report items and cases as one file.")
        demo_button(page_key(PREFIX, "demo"))
    _messages()
