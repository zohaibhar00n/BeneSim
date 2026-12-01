"""Library: the feeds and minerals of the project. Feeds lists the book feeds in data/ and the
feeds stored by pages (the feed editor and the flowsheet builder list the same feeds);
Minerals lists the particle data used in the prompts, each with its source, and the user's own."""

import math
from typing import Any

import pandas as pd
import streamlit as st

from models.project import (MINERALS_FILE, USER_SOURCE, feed_csv, feed_from_csv, feed_row, mineral,
                            read_minerals, stream_from_points)
from models.stream import Stream
from ui.charts import show_chart, size_curve_chart
from ui.format import fmt, fmt_pct, fmt_table, unit_symbol
from ui.inputs import BOOK_FEEDS, book_feeds, delete_feed, keep_feed, rename_feed, stored_feeds
from ui.layout import Kpi, card_cells, info_card, kpi_row, page_header, section, settings_panel, show_error
from ui.project import demo_button
from ui.state import page_key

PAGE = "library"
TITLE = "Library"
PURPOSE = "The feeds and minerals of this project, for every tool"
KING_REF = "King (2012)"
MINERALS_KEY = page_key(PAGE, "minerals")  # the user's minerals: a list of rows, saved with the project
DEFAULTS = {"import_name": "Imported feed", "solids": 100.0, "pct_solids": 60.0, "density": 2.65,
            "m_density": 2650.0}  # first values of the inputs (the pulp of the feed editor's defaults)
MINERAL_COLUMNS = {"name": "Name", "density_kg_m3": "Density (kg/m3)", "assays": "Assays",
                   "magnetic_susceptibility": "Magnetic susceptibility", "rate_classes": "Flotation rate classes",
                   "source": "Source"}


def key(name: str) -> str:
    """Widget key on this page."""
    return page_key(PAGE, name)


def set_defaults() -> None:
    """Give the inputs their first values (through the session, so an opened project keeps its own)."""
    for name, value in DEFAULTS.items():
        st.session_state.setdefault(key(name), value)


def keep_message(tab: str, text: str) -> None:
    """Keep a plain error for the `tab` ("feeds" or "minerals"), shown once on the next run."""
    st.session_state[key(f"message_{tab}")] = text


def show_message(tab: str) -> None:
    """The error of the last action on the `tab`, shown once."""
    message = st.session_state.pop(key(f"message_{tab}"), None)
    if message:
        show_error(ValueError(message))


# ---- feeds -------------------------------------------------------------------------------------


@st.cache_data(show_spinner=False)
def book_streams() -> dict[str, Stream]:
    """The book feeds in data/ as Streams, with their stated pulp settings."""
    return {name: stream_from_points(spec.meshes_um, spec.passing_pct, spec.solids_tph, spec.percent_solids,
                                     spec.density_t_m3) for name, spec in book_feeds().items()}


def all_feeds() -> dict[str, tuple[str, Stream]]:
    """Every feed: name -> (source, Stream); the book feeds first, then the stored feeds."""
    feeds = {name: (f"King (2012), data/{BOOK_FEEDS[name][0]}", stream) for name, stream in book_streams().items()}
    for name, feed in stored_feeds().items():
        if isinstance(feed.get("stream"), Stream):
            feeds[name] = (str(feed.get("source", "")), feed["stream"])
    return feeds


def feeds_table(feeds: dict[str, tuple[str, Stream]]) -> pd.DataFrame:
    """One row per feed: name, source, solids, % solids, D50, D80 and particle types."""
    return pd.DataFrame([feed_row(name, source, stream) for name, (source, stream) in feeds.items()])


def import_feed() -> None:
    """Callback of "Import feed": read the CSV file into the feed library, or keep a plain error."""
    upload, name = st.session_state.get(key("csv")), str(st.session_state.get(key("import_name"), "")).strip()
    try:
        if upload is None:
            raise ValueError("Choose a CSV file with the columns mesh_um and percent_passing first.")
        if name in book_feeds():
            raise ValueError(f"'{name}' is a book feed: choose another name for the imported feed.")
        stream = feed_from_csv(upload.getvalue(), st.session_state[key("solids")],
                               st.session_state[key("pct_solids")], st.session_state[key("density")])
        keep_feed(name, stream, f"Imported from {upload.name}")
    except ValueError as exc:
        keep_message("feeds", str(exc))
        return
    st.toast(f"Feed imported: {name}", icon=":material/upload_file:")


def import_section() -> None:
    """Import a feed from CSV: name, file and the pulp of the feed."""
    with section("Import from CSV", ":material/upload_file:"):
        st.text_input("Feed name", key=key("import_name"), max_chars=60,
                      help="The name the feed editors list it under.")
        st.file_uploader("CSV file (mesh_um, percent_passing)", type=["csv"], key=key("csv"),
                         help="Two columns: sieve size in µm and cumulative % passing; lines starting with # are "
                              "comments. The checks are those of the feed editor.")
        st.number_input(unit_symbol("Solids feed rate (t/h)"), 0.1, 20000.0, step=10.0, key=key("solids"),
                        help="Dry solids in the feed.")
        st.number_input("Solids (% by mass)", 1.0, 100.0, step=1.0, format="%.1f", key=key("pct_solids"),
                        help="Solids by mass in the pulp; 100 % is a dry feed.")
        st.number_input(unit_symbol("Solid density (t/m3)"), 1.0, 20.0, step=0.05, format="%.2f",
                        key=key("density"), help="Density of the solid particles (2.65 t/m³ for quartz).")
        st.button("Import feed", key=key("import"), type="primary", icon=":material/upload_file:",
                  on_click=import_feed, width="stretch", help="Add the feed to the library.")


def rename_stored() -> None:
    """Callback of "Rename": rename the chosen stored feed, or keep a plain error."""
    try:
        rename_feed(st.session_state[key("stored")], str(st.session_state.get(key("new_name"), "")))
    except ValueError as exc:
        keep_message("feeds", str(exc))
        return
    st.toast("Feed renamed", icon=":material/edit:")


def delete_stored() -> None:
    """Callback of "Delete": take the chosen stored feed out of the library."""
    delete_feed(st.session_state[key("stored")])
    st.toast("Feed deleted", icon=":material/delete:")


def manage_section() -> None:
    """Rename or delete a stored feed (the book feeds stay as they are)."""
    with section("Stored feeds", ":material/edit:"):
        names = list(stored_feeds())
        if not names:
            st.caption("No stored feeds yet: store a feed on a tool page or import one above.")
            return
        if st.session_state.get(key("stored")) not in names:
            st.session_state[key("stored")] = names[0]
        st.selectbox("Stored feed", names, key=key("stored"), help="Book feeds cannot be renamed or deleted.")
        st.text_input("New name", key=key("new_name"), max_chars=60, help="A name no other feed has.")
        with st.container(horizontal=True, gap="small"):
            st.button("Rename", key=key("rename"), icon=":material/edit:", on_click=rename_stored)
            st.button("Delete", key=key("delete"), icon=":material/delete:", on_click=delete_stored)


def choose_preview(name: str) -> None:
    """Button callback of a feed card: show this feed in the preview."""
    st.session_state[key("preview")] = name


def feed_cards(feeds: dict[str, tuple[str, Stream]]) -> None:
    """A card per feed, two to a row: book feeds in teal, stored feeds in blue, each with its key
    numbers and a Preview button."""
    book = set(book_streams())
    rows = [feed_row(name, source, stream) for name, (source, stream) in feeds.items()]
    for n, (cell, row) in enumerate(zip(card_cells(len(rows), 2), rows)):
        with cell, info_card(f"feed-{n}", ":material/input:", row["Name"], row["Source"],
                             "brand" if row["Name"] in book else "plant"):
            st.markdown(f"{fmt(row['Solids (t/h)'], 't/h')} · {fmt_pct(row['Solids (%)'] / 100.0)} solids · "
                        f"D80 {fmt(row['D80 (um)'], 'um')}")
            st.button("Preview", key=key(f"preview_{n}"), icon=":material/show_chart:", on_click=choose_preview,
                      args=(row["Name"],), help="Draw this feed's size curve below.")


def preview(feeds: dict[str, tuple[str, Stream]]) -> None:
    """Size curve of one feed and its CSV export."""
    names = list(feeds)
    if st.session_state.get(key("preview")) not in names:
        st.session_state[key("preview")] = names[0]
    name = st.selectbox("Feed to preview", names, key=key("preview"), help="Its size curve is drawn below.")
    stream = feeds[name][1]
    fig, data = size_curve_chart({name: {"x": stream.grid.meshes, "y": stream.passing, "role": "feed"}},
                                 title=f"Size distribution: {name}")
    show_chart(fig, data, key=key("chart"))
    st.download_button("Export to CSV", feed_csv(stream), file_name=f"{name}.csv", mime="text/csv",
                       key=key("export"), icon=":material/download:", on_click="ignore",
                       help="The sieve points (mesh_um, percent_passing), ready to import again.")


def feeds_tab() -> None:
    """Settings on the left (import, rename and delete), the feeds on the right."""
    settings_box, results = settings_panel("feeds")
    with settings_box:
        demo_button(key("demo"))
        import_section()
        manage_section()
    feeds = all_feeds()
    with results:
        show_message("feeds")
        kpi_row([Kpi("Feeds", len(feeds), help="Book feeds and stored feeds."),
                 Kpi("Book feeds", len(book_streams()), help="Sieve analyses of King (2012) in data/."),
                 Kpi("Stored feeds", len(stored_feeds()),
                     help="Feeds stored by pages, imported from CSV or opened with the project.")])
        st.subheader("Feeds", anchor=False)
        feed_cards(feeds)
        with st.expander("Table of all feeds", icon=":material/table:"):
            table = feeds_table(feeds).rename(columns=unit_symbol)
            st.dataframe(fmt_table(table, {"Solids (%)": "percent", "Particle types": "int"}), hide_index=True,
                         width="stretch")
        st.subheader("Preview", anchor=False)
        preview(feeds)


# ---- minerals ----------------------------------------------------------------------------------


def user_minerals() -> list[dict[str, Any]]:
    """The minerals the user added (saved with the project)."""
    return st.session_state.setdefault(MINERALS_KEY, [])


def add_mineral() -> None:
    """Callback of "Add mineral": put the typed mineral into the table, or keep a plain error."""
    get = st.session_state.get
    try:
        row = mineral(str(get(key("m_name"), "")), float(get(key("m_density"), math.nan)), str(get(key("m_assays"), "")),
                      str(get(key("m_susceptibility"), "")), str(get(key("m_rates"), "")),
                      str(get(key("m_source"), "")))
    except ValueError as exc:
        keep_message("minerals", str(exc))
        return
    st.session_state[MINERALS_KEY] = [*user_minerals(), row]
    st.toast(f"Mineral added: {row['name']}", icon=":material/add_circle:")


def mineral_form() -> None:
    """Inputs of a new mineral and the "Add mineral" button."""
    with section("Add a mineral", ":material/add_circle:"):
        st.text_input("Name", key=key("m_name"), max_chars=40, help="For example pyrite.")
        st.number_input(unit_symbol("Density (kg/m3)"), 100.0, 25000.0, step=10.0, format="%.0f",
                        key=key("m_density"), help="Density of the solid mineral.")
        st.text_input("Assays", key=key("m_assays"), max_chars=80, help="For example Cu_pct=34.63; may stay empty.")
        st.text_input("Magnetic susceptibility", key=key("m_susceptibility"), max_chars=40,
                      help="With its unit; may stay empty.")
        st.text_input("Flotation rate classes", key=key("m_rates"), max_chars=80,
                      help="For example k=1.2 1/min, 60 %; may stay empty.")
        st.text_input("Source", key=key("m_source"), max_chars=80,
                      help="Where the values come from; an empty source is marked user.")
        st.button("Add mineral", key=key("m_add"), type="primary", icon=":material/add_circle:",
                  on_click=add_mineral, width="stretch")


def minerals_tab() -> None:
    """The add form on the left, the minerals table on the right."""
    settings_box, results = settings_panel("minerals")
    with settings_box:
        mineral_form()
    book, added = read_minerals(), user_minerals()
    table = pd.concat([book, pd.DataFrame(added, columns=list(MINERAL_COLUMNS))], ignore_index=True)
    with results:
        show_message("minerals")
        kpi_row([Kpi("Minerals", len(table), help="Minerals in the table."),
                 Kpi("From the prompts", len(book), help=f"Particle data used in the prompts ({MINERALS_FILE.name})."),
                 Kpi("Added by you", len(added), help=f"Minerals you added; without a source they are marked "
                                                      f"{USER_SOURCE}.")])
        st.subheader("Minerals", anchor=False)
        shown = table.rename(columns=MINERAL_COLUMNS).rename(columns=unit_symbol)
        st.dataframe(fmt_table(shown, {unit_symbol("Density (kg/m3)"): "int"}), hide_index=True, width="stretch")
        st.caption("Densities are of the solid minerals. Each value comes from the source given; BeneSim adds no "
                   "other mineral data.")


set_defaults()
page_header(TITLE, PURPOSE, KING_REF, "Start", ":material/library_books:")
feeds, minerals = st.tabs([":material/input: Feeds", ":material/diamond: Minerals"])
with feeds:
    feeds_tab()
with minerals:
    minerals_tab()
