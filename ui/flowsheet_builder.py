"""The Builder tab of the Flowsheet studio: a plant drawn from the unit library
(models/unit_library.py) as tables of feeds, units and connections, checked in plain words,
solved by the engine of models/flowsheet.py (King (2012) Sec. 10.3) and saved or opened as
a JSON file (models/builder.py)."""

import copy
import math
import time
from collections.abc import Sequence
from typing import Any

import numpy as np
import pandas as pd
import streamlit as st

from models.builder import (PRODUCT, Spec, build, connection_name, from_json, layout, problems, solve_spec,
                            stream_to_dict, to_json)
from models.flowsheet import FlowsheetResult
from models.sizes import SizeGrid, add_top_mesh
from models.stream import Stream
from models.templates import TEMPLATES, fig_10_1_spec, template_spec
from models.unit_library import LIBRARY, Param
from models.validity import check_plant
from ui.charts import show_chart, size_curve_chart
from ui.circuit import (TOLERANCE, balance_equation, engine_equations, param_field, passes_table, solver_settings,
                        solver_values, streams_table, unit_input, widget_value)
from ui.diagrams import SIZE_UNITS
from ui.flowsheet_canvas import positions_free, show_canvas
from ui.format import unit_symbol
from ui.inputs import FEED_KEY, LIBERATED_FEED, book_feeds, feed_editor, stored_feeds, stored_streams
from ui.layout import (empty_state, example_button, page_actions, section, settings_panel, show_error,
                       status_footer)
from ui.mineral_feed import mineral_feed_editor
from ui.plant_results import PlantView, first_assay, show_plant_results
from ui.state import page_key, sent_froth_gamma
from ui.validity import page_limits, report_lines

PAGE = "flowsheet_builder"
LIMITS_PAGE = "flowsheet"  # the validity limits are set in the Templates tab
TITLE = "Flowsheet builder"
PURPOSE = "Build a circuit from the unit library and solve it"
KING_REF = "King Sec. 10.3"
EXAMPLE_FEED = "King Table 2.1"
AS_LOADED, EXAMPLE, STORED, EDITOR = "As loaded", f"Example feed ({EXAMPLE_FEED})", "Stored feed", "Feed editor"
LIBERATED = LIBERATED_FEED  # the grade-class feed kept by the Liberation page
MINERAL = "Mineral feed (Attock data)"  # the mineral feed editor (Prompt 29)
SOURCES = (AS_LOADED, EXAMPLE, STORED, EDITOR, LIBERATED, MINERAL)
TYPE_TITLES = {t.title: k for k, t in LIBRARY.items()}
PORTS = sorted({p for t in LIBRARY.values() for p in t.ports})
MM_FROM_UM = 10000.0  # feeds with a top mesh from 10 mm show their sizes in mm
FEED_COLUMNS = ["Name", "Receiving unit", "Stream"]
UNIT_COLUMNS = ["Name", "Type"]
LINK_COLUMNS = ["From unit", "Port", "To", "Stream name"]
FLOWSHEETS_KEY = "flowsheets"  # the flowsheets kept in the project: title -> spec
PROJECT = "project: "  # start-from choices of the project's flowsheets


def key(name: str) -> str:
    """Widget key of the builder, e.g. "flowsheet_builder_spec"."""
    return page_key(PAGE, name)


# ---- loading a spec --------------------------------------------------------------------------


def load_values(spec: Spec) -> dict[str, Any]:
    """Session values that put `spec` into the builder (new editor versions, no results)."""
    return {key("spec"): spec, key("version"): st.session_state.get(key("version"), 0) + 1,
            key("params"): {u["name"]: dict(u.get("params", {})) for u in spec["units"]},
            key("ran"): None, key("checked"): None, **solver_values(key)}


def load(spec: Spec, message: str) -> None:
    """Callback: put `spec` into the builder and confirm."""
    st.session_state.update(load_values(spec))
    st.toast(message, icon=":material/construction:")


def project_flowsheets() -> dict[str, Spec]:
    """The flowsheets kept in the project, by title."""
    return st.session_state.setdefault(FLOWSHEETS_KEY, {})


def start_title(choice: str) -> str:
    """Label of a start-from choice: a template's title, or "Project: <title>"."""
    return f"Project: {choice.removeprefix(PROJECT)}" if choice.startswith(PROJECT) else TEMPLATES[choice].title


def copy_template() -> None:
    """Callback of "Start from": the chosen template with its default settings, or a flowsheet
    kept in the project."""
    chosen = st.session_state[key("template")]
    if chosen.startswith(PROJECT):
        load(copy.deepcopy(project_flowsheets()[chosen.removeprefix(PROJECT)]), f"Opened: {start_title(chosen)}")
        return
    load(template_spec(chosen), f"Template copied: {TEMPLATES[chosen].title}")


def keep_in_project(spec: Spec) -> None:
    """Callback of "Keep in project": store the builder's flowsheet under its title."""
    project_flowsheets()[str(spec.get("title") or "Flowsheet")] = copy.deepcopy(spec)
    st.toast(f"Kept in the project: {spec.get('title') or 'Flowsheet'}", icon=":material/bookmark_added:")


def open_file() -> None:
    """Callback of the file uploader: read the JSON flowsheet, or keep a plain error."""
    upload = st.session_state.get(key("open"))
    if upload is None:
        return
    try:
        load(from_json(upload.getvalue()), f"Flowsheet opened: {upload.name}")
    except ValueError as exc:
        st.session_state[key("open_error")] = str(exc)


def start_session() -> None:
    """First visit: King Fig. 10.1 with splitters in the builder, not solved yet."""
    if key("spec") not in st.session_state:
        st.session_state.update(load_values(fig_10_1_spec()))


# ---- the tables ------------------------------------------------------------------------------


def _text(value: Any) -> str:
    """A table cell as stripped text ("" for an empty cell)."""
    return "" if value is None or (isinstance(value, float) and math.isnan(value)) else str(value).strip()


def _rows(table: pd.DataFrame) -> list[dict[str, str]]:
    """The non-empty rows of an edited table, as text."""
    rows = [{c: _text(v) for c, v in row.items()} for row in table.to_dict("records")]
    return [r for r in rows if any(r.values())]


def table_editor(name: str, base: pd.DataFrame, columns: dict[str, Any]) -> list[dict[str, str]]:
    """An editable table that starts from `base` (rebuilt only when a spec is loaded)."""
    edited = st.data_editor(base, num_rows="dynamic", hide_index=True, column_config=columns, width="stretch",
                            key=key(f"{name}_{st.session_state[key('version')]}"))
    return _rows(edited)


def example_feed() -> Stream:
    """The example feed: King Table 2.1 at its stated pulp (100 t/h, 60 % solids, 2.65 t/m3),
    with a top mesh at 100 % passing added as in the feed editor."""
    spec = book_feeds()[EXAMPLE_FEED]
    meshes, passing = add_top_mesh(np.array(spec.meshes_um), np.array(spec.passing_pct))
    return Stream.from_passing(SizeGrid(tuple(meshes)), passing, spec.solids_tph, spec.percent_solids,
                               spec.density_t_m3)


def feed_stream(source: str, name: str, loaded: dict[str, Any], editor: Stream | None,
                mineral: Stream | None = None) -> dict | None:
    """The stream data of one feed row from its source (None when there is none); `mineral` is the feed of the
    mineral feed editor."""
    if source == AS_LOADED:
        return loaded.get(name)
    if source == EXAMPLE:
        return stream_to_dict(example_feed())
    library = stored_streams()
    stream = (st.session_state.get(FEED_KEY) if source == STORED else editor if source == EDITOR
              else mineral if source == MINERAL
              else stored_feeds().get(LIBERATED_FEED, {}).get("stream") if source == LIBERATED
              else library.get(source))
    return stream_to_dict(stream) if isinstance(stream, Stream) else None


def feeds_section(spec: Spec) -> list[dict[str, Any]]:
    """The Feed section: name, receiving unit and stream source of each feed; the feed editor
    below when a feed uses it."""
    base = pd.DataFrame([[f["name"], f["to"], AS_LOADED] for f in spec["feeds"]], columns=FEED_COLUMNS)
    columns = {"Name": st.column_config.TextColumn("Name", help="Name of the feed stream."),
               "Receiving unit": st.column_config.TextColumn("Receiving unit", help="Unit the feed enters."),
               "Stream": st.column_config.SelectboxColumn(
                   "Stream", options=[*SOURCES, *stored_streams()], required=True, default=EXAMPLE,
                   help="As loaded (from a template or file), the example feed, the feed stored last by another "
                        "page, the feed editor below, the grade-class feed of the Liberation page (Use as feed), "
                        "the mineral feed of the Attock data (several minerals) or a feed of the Library.")}
    with section("Feed", ":material/input:"):
        rows = table_editor("feeds", base, columns)
    editor = feed_editor(key("feed"), book_feeds()[EXAMPLE_FEED]) if any(r["Stream"] == EDITOR for r in rows) \
        else None
    mineral = None
    if any(r["Stream"] == MINERAL for r in rows):
        with section("Mineral feed", ":material/diamond:"):
            mineral = mineral_feed_editor(key("mineral_feed"))
    loaded = {f["name"]: f["stream"] for f in spec["feeds"]}
    return [{"name": r["Name"], "to": r["Receiving unit"], "stream": feed_stream(r["Stream"], r["Name"], loaded,
                                                                                    editor, mineral)} for r in rows]


def param_input(p: Param, value: Any, widget: str) -> Any:
    """Draw the input of one unit parameter (starting at `value`); returns its value."""
    if p.kind == "choice":
        st.session_state.setdefault(widget, value if value in p.options else p.default)
        return st.selectbox(p.label, p.options, key=widget, help=p.help)
    if p.kind == "by_type":
        base = st.session_state.setdefault(f"{widget}_base", pd.DataFrame(
            {"Particle type": list(value), "Recovery (-)": list(value.values())}))
        edited = st.data_editor(base, num_rows="dynamic", hide_index=True, key=widget, width="stretch",
                                column_config={"Recovery (-)": st.column_config.NumberColumn(
                                    min_value=p.low, max_value=p.high, help=p.help)})
        return {r["Particle type"]: float(r["Recovery (-)"]) for r in _rows(edited)
                if r["Particle type"] and r["Recovery (-)"]}
    field = param_field(p)
    try:
        start = widget_value(field, value)
    except (TypeError, ValueError):
        start = widget_value(field, p.default)
    st.session_state.setdefault(widget, start if field.format == "toggle" else min(max(start, field.low), field.high))
    return unit_input(field, widget)


def unit_form(units: Sequence[dict[str, Any]]) -> None:
    """The parameters of the unit chosen in "Unit to edit", with their units and help texts."""
    names = [u["name"] for u in units if u["name"]]
    if not names:
        st.caption("Add a unit to the table to set its parameters.")
        return
    if st.session_state.get(key("edit")) not in names:
        st.session_state[key("edit")] = names[0]
    chosen = st.selectbox("Unit to edit", names, key=key("edit"), help="Choose a unit to see and set its parameters.")
    type_key = next(u["type"] for u in units if u["name"] == chosen)
    if type_key not in LIBRARY:
        st.caption("Choose a type for this unit in the table first.")
        return
    t = LIBRARY[type_key]
    st.caption(f"{t.title} ({t.king_ref}); ports: {', '.join(t.ports)}. {t.note}")
    params = st.session_state[key("params")].setdefault(chosen, {})
    version = st.session_state[key("version")]
    for p in t.params:
        params[p.name] = param_input(p, params.get(p.name, p.default), key(f"p{version}_{chosen}_{p.name}"))


def froth_defaults(units: Sequence[dict[str, Any]], loaded: set[str]) -> None:
    """A new flotation bank (not in the loaded flowsheet) starts with the froth transmission γ sent by
    the Bubbles and froth page, when there is one."""
    sent = sent_froth_gamma()
    if not sent:
        return
    gamma = next(p for p in LIBRARY["flotation_bank"].params if p.name == "gamma")
    params = st.session_state[key("params")]
    for u in units:
        if u["type"] == "flotation_bank" and u["name"] and u["name"] not in loaded:
            params.setdefault(u["name"], {}).setdefault("gamma", min(max(sent["gamma"], gamma.low), gamma.high))


def units_section(spec: Spec) -> list[dict[str, Any]]:
    """The Equipment section: the units table (name and type) and the form of one unit."""
    base = pd.DataFrame([[u["name"], LIBRARY[u["type"]].title if u["type"] in LIBRARY else None]
                         for u in spec["units"]], columns=UNIT_COLUMNS)
    columns = {"Name": st.column_config.TextColumn("Name", help="A unique name, e.g. 'rougher'."),
               "Type": st.column_config.SelectboxColumn("Type", options=list(TYPE_TITLES), required=True,
                                                        help="The unit model from the library.")}
    with section("Equipment", ":material/precision_manufacturing:"):
        rows = table_editor("units", base, columns)
        units = [{"name": r["Name"], "type": TYPE_TITLES.get(r["Type"], r["Type"])} for r in rows]
        froth_defaults(units, {u["name"] for u in spec["units"]})
        unit_form(units)
    stored = st.session_state[key("params")]
    for u in units:
        names = {p.name for p in LIBRARY[u["type"]].params} if u["type"] in LIBRARY else set()
        u["params"] = {k: v for k, v in stored.get(u["name"], {}).items() if k in names}
    return units


def connections_section(spec: Spec) -> list[dict[str, str]]:
    """The connections table: from unit, port, to a unit or "product: <name>", stream name."""
    base = pd.DataFrame([[c["from"], c["port"], c["to"], c.get("name", "")] for c in spec["connections"]],
                        columns=LINK_COLUMNS)
    columns = {"From unit": st.column_config.TextColumn("From unit", help="The unit the stream leaves."),
               "Port": st.column_config.SelectboxColumn("Port", options=PORTS, help="The product port of that unit."),
               "To": st.column_config.TextColumn("To", help=f"A unit name, or '{PRODUCT}<name>' for a plant product."),
               "Stream name": st.column_config.TextColumn(
                   "Stream name", help="Optional; empty gives '<unit> <port>'. Products take their name from To.")}
    with section("Connections", ":material/conversion_path:"):
        rows = table_editor("links", base, columns)
        st.caption(f"Every port of every unit needs one row: to another unit or to '{PRODUCT}<name>'.")
    return [{"from": r["From unit"], "port": r["Port"], "to": r["To"], "name": r["Stream name"]} for r in rows]


def file_section(current: Spec) -> None:
    """Start from a template, open a JSON file, or save the flowsheet as one."""
    with section("Start from", ":material/folder_open:"):
        choices = [*TEMPLATES, *(PROJECT + title for title in project_flowsheets())]
        if st.session_state.get(key("template")) not in choices:
            st.session_state.pop(key("template"), None)
        st.selectbox("Template", choices, format_func=start_title, key=key("template"),
                     help="A ready-made plant of the Templates tab with its default settings, or a flowsheet "
                          "kept in the project.")
        st.button("Start from template", key=key("copy"), icon=":material/content_copy:", on_click=copy_template,
                  width="stretch", help="Copy the template's (or kept flowsheet's) feeds, units and connections "
                                        "into the builder.")
        st.file_uploader("Open flowsheet (JSON)", type=["json"], key=key("open"), on_change=open_file,
                         help="A flowsheet saved from this builder.")
        st.download_button("Save flowsheet (JSON)", to_json(current), file_name="BeneSim_flowsheet.json",
                           mime="application/json", key=key("save"), icon=":material/download:", width="stretch",
                           help="Save the feeds, units and connections as a JSON file.")
        st.button("Keep in project", key=key("keep"), icon=":material/bookmark_add:", on_click=keep_in_project,
                  args=(current,), width="stretch",
                  help="Keep this flowsheet in the project file, under its title; Start from lists it.")
    error = st.session_state.pop(key("open_error"), None)
    if error:
        show_error(ValueError(error))


def builder_settings() -> tuple[Spec, dict[str, Any], bool, bool]:
    """The settings panel: returns the current spec, the solver settings and whether Check or
    Solve was pressed."""
    start_session()
    example_button(key("example"), load_values(fig_10_1_spec()))
    spec = st.session_state[key("spec")]
    current = {**spec, "feeds": feeds_section(spec), "units": units_section(spec),
               "connections": connections_section(spec)}
    solver = solver_settings(key)
    file_section(current)
    with st.container(horizontal=True, gap="small"):
        check = st.button("Check", key=key("check"), icon=":material/rule:",
                          help="List what stops the flowsheet from being solved.")
        solve = st.button("Solve", key=key("solve"), type="primary", icon=":material/play_arrow:",
                          help="Solve the flowsheet with the sequential modular method.")
    return current, solver, check, solve


# ---- results ---------------------------------------------------------------------------------


@st.cache_data(show_spinner=False, max_entries=16)
def solved(text: str, damping: float, max_passes: int) -> FlowsheetResult:
    """The solved spec (cached by its JSON text)."""
    return solve_spec(from_json(text), tol=TOLERANCE, damping=damping, max_passes=max_passes)


def show_problems(found: list[str], spec: Spec) -> None:
    """The result of Check: every problem in plain words, or a note that there are none."""
    if found:
        st.error(f"The flowsheet has {len(found)} problem{'s' * (len(found) > 1)}: fix "
                 f"{'them' if len(found) > 1 else 'it'}, then press Solve.", icon=":material/error:")
        st.markdown("\n".join(f"- {unit_symbol(p)}" for p in found))
    else:
        st.info(f"No problems found: {len(spec['units'])} units, {len(spec['feeds'])} feeds and "
                f"{len(spec['connections'])} connections. Press Solve.", icon=":material/check_circle:")


def size_unit_of(result: FlowsheetResult) -> str:
    """"mm" when the feeds' top mesh is 10 mm or more, else "um"."""
    return "mm" if result.streams[result.feeds[0]].grid.meshes[0] >= MM_FROM_UM else "um"


def _solids(result: FlowsheetResult, names: Sequence[str]) -> float:
    """Solids in t/h of the streams `names` together."""
    return float(sum(result.streams[n].solids_tph for n in names))


def headline(result: FlowsheetResult) -> dict[str, float]:
    """Fresh feed, products and recycle (tear streams) solids in t/h, passes and balance error."""
    return {"feed_tph": _solids(result, result.feeds), "product_tph": _solids(result, result.products),
            "recycle_tph": _solids(result, result.tears), "passes": result.passes,
            "balance_error": result.balance_error}


def unit_table(result: FlowsheetResult) -> pd.DataFrame:
    """Every number each unit returned besides its products."""
    rows = [{"Unit": unit, "Quantity": name, "Value": float(value)} for unit, details in result.unit_results.items()
            for name, value in details.items()
            if isinstance(value, (int, float, np.number)) and not isinstance(value, bool)]
    return pd.DataFrame(rows, columns=["Unit", "Quantity", "Value"])


def size_chart(result: FlowsheetResult, size_unit: str) -> dict | None:
    """Size curves of the feeds and products (none for a single size class)."""
    if result.streams[result.feeds[0]].grid.n < 2:
        return None
    roles = ["feed"] * len(result.feeds) + [f"product{i % 3 + 1}" for i in range(len(result.products))]
    curves = {}
    for name, role in zip([*result.feeds, *result.products], roles):
        s = result.streams[name]
        passing = s.passing if s.solids_tph > 0 else np.full(s.grid.n, np.nan)
        curves[name.capitalize()] = {"x": s.grid.meshes / SIZE_UNITS[size_unit], "y": passing, "role": role}
    fig, data = size_curve_chart(curves, title="Size distributions of the feeds and products",
                                 x_title=f"Particle size ({size_unit})")
    show_chart(fig, data, key=key("chart_sizes"))
    return data


def input_rows(spec: Spec, solver: dict[str, Any]) -> list[tuple]:
    """The flowsheet as rows, for the report and Excel."""
    rows: list[tuple] = [("Flowsheet", spec.get("title", ""), "")]
    for f in spec["feeds"]:
        rows.append((f"Feed '{f['name']}' to {f['to']}", float(np.sum(f["stream"]["solids_tph"])), "t/h"))
    for u in spec["units"]:
        t = LIBRARY[u["type"]]
        rows.append((f"Unit '{u['name']}'", t.title, ""))
        for p in t.params:
            value = u["params"].get(p.name, p.default)
            rows.append((f"{u['name']}: {p.label}", value if not isinstance(value, dict) else str(value),
                         "" if p.unit == "-" else p.unit))
    rows += [(f"Stream '{connection_name(c)}'", f"{c['from']} {c['port']} to {c['to']}", "")
             for c in spec["connections"]]
    return rows + [("Damping", solver["damping"], ""), ("Largest number of passes", solver["max_passes"], "")]


def result_rows(result: FlowsheetResult, values: dict[str, float]) -> list[tuple]:
    """The solved flowsheet's results, for the report and Excel."""
    rows = [("Fresh feed", values["feed_tph"], "t/h")]
    rows += [(f"Product '{name}'", result.streams[name].solids_tph, "t/h") for name in result.products]
    return rows + [("Tear streams", values["recycle_tph"], "t/h"), ("Passes", values["passes"], ""),
                   ("Balance error", values["balance_error"], ""), ("Tear stream names", ", ".join(result.tears), ""),
                   ("Calculation order", ", ".join(result.order), "")]


def notes(spec: Spec, engine_notes: str) -> str:
    """The engine's notes and those of the unit types the flowsheet uses."""
    used = dict.fromkeys(u["type"] for u in spec["units"])
    lines = [f"- **{LIBRARY[k].title} ({LIBRARY[k].king_ref}):** {LIBRARY[k].note or 'Model of its tool page.'}"
             for k in used]
    return engine_notes + "\n**Units of this flowsheet**\n\n" + "\n".join(lines) + (
        "\n- **Layout:** units left to right in calculation order; recycles routed underneath, streams that "
        "skip units routed above.\n")


def messages(result: FlowsheetResult) -> None:
    """The units' warnings and notes."""
    for unit, details in result.unit_results.items():
        for warning in details.get("warnings", []):
            st.warning(f"{unit.capitalize()}: {unit_symbol(warning)}", icon=":material/warning:")
        for note in details.get("notes", []):
            st.info(f"{unit.capitalize()}: {note}", icon=":material/info:")


def show_solved(text: str, solver: dict[str, Any], check_ids: list[str], engine_notes: str) -> None:
    """Solve the stored spec and show cards, tabs, actions and footer like the Templates tab."""
    start = time.perf_counter()
    try:
        with st.status("Solving the flowsheet", expanded=False) as status:
            result = solved(text, solver["damping"], solver["max_passes"])
            status.update(label=f"Solved in {result.passes} passes", state="complete")
    except ValueError as exc:
        show_error(exc)
        return
    spec, values = from_json(text), headline(result)
    plant, size_unit = build(spec), size_unit_of(result)
    messages(result)
    lay, assay = layout(plant), first_assay(result)
    view = PlantView(PAGE, TITLE, KING_REF, plant, result, lay.positions, lay.routes, size_unit,
                     f"Flowsheet: {spec['title']}", result.products[0] if assay else None, (), assay,
                     assay.removesuffix("_pct"))
    equation_items = [*engine_equations(result, solver["damping"]), balance_equation(result)]
    limits = page_limits(LIMITS_PAGE)
    findings = check_plant(plant, result, limits)
    shown = show_plant_results(view, unit_table(result), lambda: [size_chart(result, size_unit)], equation_items,
                               notes(spec, engine_notes), check_ids, findings)
    charts = [c for c in (shown["diagram"], shown["history"], *shown["extra"]) if c is not None]
    tables = {"Streams": streams_table(result, size_unit), "Units": unit_table(result), "Passes": passes_table(result)}
    page_actions(PAGE, TITLE, KING_REF, input_rows(spec, solver), result_rows(result, values), tables=tables,
                 charts=charts, check_ids=check_ids, equations=equation_items, sheets=tables, purpose=PURPOSE,
                 validity=report_lines(findings, limits))
    status_footer("Sequential modular, direct substitution", KING_REF, time.perf_counter() - start,
                  f"{result.passes} passes - tear streams: {', '.join(result.tears) or 'none'}")


def builder_results(current: Spec, solver: dict[str, Any], check: bool, solve: bool, check_ids: list[str],
                    engine_notes: str) -> None:
    """The results column: the problems of the last Check and the last Solve."""
    run = {"spec": to_json(positions_free(current)), "solver": solver}
    if check:
        st.session_state[key("checked")] = problems(current)
    if solve:
        st.session_state[key("ran")], st.session_state[key("checked")] = run, None
    found, ran = st.session_state.get(key("checked")), st.session_state.get(key("ran"))
    if found is not None:
        show_problems(found, current)
    if ran is None:
        if found is None:
            empty_state(":material/construction:", "Not solved yet",
                        "Edit the feeds, units and connections, then press Check or Solve.")
        return
    if ran != run:
        st.info("The flowsheet has changed: press Solve to solve it again. The results below are for the "
                "last Solve.", icon=":material/info:")
    show_solved(ran["spec"], ran["solver"], check_ids, engine_notes)


def show_builder(check_ids: list[str], engine_notes: str) -> None:
    """The Builder tab: settings on the left; on the right the results, or the canvas."""
    settings_box, results_column = settings_panel("builder-settings")
    with settings_box:
        current, solver, check, solve = builder_settings()
    with results_column:
        view = st.segmented_control("View", ["Results", "Canvas"], default="Results", key=key("view"),
                                    help="Results of the last Check and Solve, or the flowsheet as a canvas to "
                                         "edit with the mouse.")
        if view == "Canvas" and not (check or solve):
            show_canvas(current)
        else:
            builder_results(current, solver, check, solve, check_ids, engine_notes)
