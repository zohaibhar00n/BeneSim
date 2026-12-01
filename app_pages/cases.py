"""Case manager: the saved cases of every tool, and two to four cases of one tool compared side by
side: inputs with the changed values highlighted, results with the difference to the first (base)
case, and overlay charts where the cases stored charts of the same kind (ui/cases.py)."""

from typing import Any

import pandas as pd
import streamlit as st

from ui.cases import (CHANGED, QUANTITY, UNIT, case_table, column_names, compare_inputs, compare_results,
                      comparison_rows, delete_case, difference_columns, display_units, overlay_charts, rename_case,
                      stored_cases)
from ui.charts import figure_from_data, show_chart
from ui.export import excel_download
from ui.format import fmt_mixed_table
from ui.layout import (Kpi, card_cells, empty_state, info_card, kpi_row, page_header, section, settings_panel,
                       show_error)
from ui.project import demo_button
from ui.registry import PAGES
from ui.report import add_to_report, make_report_item
from ui.state import page_key
from ui.style import highlight_rows

PAGE = "cases"
TITLE = "Case manager"
PURPOSE = "Compare saved cases of one tool side by side"
KING_REF = "King (2012)"
MIN_CASES, MAX_CASES = 2, 4
MESSAGE_KEY = page_key(PAGE, "message")
TITLES = {p.path.stem: p.title for p in PAGES}
INFOS = {p.path.stem: p for p in PAGES}


def key(name: str) -> str:
    """Widget key on this page."""
    return page_key(PAGE, name)


def case_label(case: dict[str, Any]) -> str:
    """A case in a list: its name and time."""
    return f"{case['name']} ({str(case.get('time', '')).replace('T', ' ')})"


def case_cards(cases: list[dict[str, Any]], chosen: list[dict[str, Any]]) -> None:
    """The saved cases as cards grouped by tool, as Home's tool cards: the tool's icon in its section
    colour, the case name, when it was saved, its numbers of inputs and results, and a badge on the
    cases being compared."""
    compared = {id(c) for c in chosen}
    for page in dict.fromkeys(c["page"] for c in cases):
        info = INFOS.get(page)
        group = [c for c in cases if c["page"] == page]
        st.caption(f":primary[{TITLES.get(page, page).upper()}]")
        for n, (cell, case) in enumerate(zip(card_cells(len(group)), group)):
            with cell, info_card(f"case-{page}-{n}", info.icon if info else ":material/bookmark:", case["name"],
                                 f"Saved {str(case.get('time', '')).replace('T', ' ')}",
                                 info.section.lower() if info else "brand"):
                st.caption(f"{len(case.get('inputs', []))} inputs · {len(case.get('results', []))} results")
                if id(case) in compared:
                    st.badge("Compared", icon=":material/compare:", color="blue")


def keep_valid(widget: str, options: list[str], many: bool = False) -> None:
    """Drop a stored choice that is no longer an option (a case deleted, a project opened)."""
    value = st.session_state.get(key(widget))
    if many and isinstance(value, list):
        st.session_state[key(widget)] = [v for v in value if v in options]
    elif not many and value not in options:
        st.session_state.pop(key(widget), None)


def choose_cases(cases: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    """The tool and the cases (two to four, the first is the base) to compare."""
    tools = list(dict.fromkeys(case["page"] for case in cases))
    keep_valid("tool", tools)
    with section("Cases to compare", ":material/compare:"):
        tool = st.selectbox("Tool", tools, key=key("tool"), format_func=lambda p: TITLES.get(p, p),
                            help="Only cases of one tool can be compared.")
        by_uid = {case["uid"]: case for case in cases if case["page"] == tool}
        keep_valid("chosen", list(by_uid), many=True)
        st.session_state.setdefault(key("chosen"), list(by_uid)[:MIN_CASES])
        chosen = st.multiselect("Cases (the first is the base)", list(by_uid), key=key("chosen"),
                                format_func=lambda uid: case_label(by_uid[uid]), max_selections=MAX_CASES,
                                help="Two to four cases; the differences are to the first case chosen.")
    return tool, [by_uid[uid] for uid in chosen]


def rename_chosen() -> None:
    """Callback of "Rename": rename the case chosen under Rename or delete, or keep a plain error."""
    try:
        rename_case(st.session_state[key("edit")], str(st.session_state.get(key("new_name"), "")))
    except ValueError as exc:
        st.session_state[MESSAGE_KEY] = str(exc)
        return
    st.toast("Case renamed", icon=":material/edit:")


def delete_chosen() -> None:
    """Callback of "Delete": take the chosen case out of the saved cases."""
    delete_case(st.session_state[key("edit")])
    st.toast("Case deleted", icon=":material/delete:")


def manage_section(cases: list[dict[str, Any]]) -> None:
    """Rename or delete one saved case."""
    by_uid = {case["uid"]: case for case in cases}
    keep_valid("edit", list(by_uid))
    with section("Rename or delete", ":material/edit:"):
        st.selectbox("Case", list(by_uid), key=key("edit"), format_func=lambda uid: case_label(by_uid[uid]),
                     help="Any saved case.")
        st.text_input("New name", key=key("new_name"), max_chars=60, help="For example High feed rate.")
        with st.container(horizontal=True, gap="small"):
            st.button("Rename", key=key("rename"), icon=":material/edit:", on_click=rename_chosen)
            st.button("Delete", key=key("delete"), icon=":material/delete:", on_click=delete_chosen)


def inputs_tab(inputs: pd.DataFrame, names: list[str]) -> None:
    """The inputs side by side; changed rows have an amber background."""
    changed = int(inputs[CHANGED].sum())
    st.caption(f"{changed} of {len(inputs)} inputs differ between the cases (highlighted).")
    shown = display_units(inputs.drop(columns=CHANGED))
    st.dataframe(highlight_rows(fmt_mixed_table(shown, names), inputs[CHANGED].tolist()), hide_index=True,
                 width="stretch")


def results_tab(results: pd.DataFrame, names: list[str]) -> None:
    """The results side by side with the difference to the base case in units and in %."""
    st.caption(f"Δ is the difference to the base case {names[0]}: in the unit of the row (percentage points for a "
               "value in %) and in % of the base value.")
    percent = [difference_columns(n)[1] for n in names[1:]]
    values = [c for c in results.columns if c not in (QUANTITY, UNIT, *percent)]
    st.dataframe(fmt_mixed_table(display_units(results), values, percent), hide_index=True, width="stretch")


def charts_tab(charts: list[dict[str, Any]]) -> None:
    """The overlay charts, or a note when the cases stored no charts of the same kind."""
    if not charts:
        empty_state(":material/show_chart:", "No charts to overlay",
                    "The cases stored no line or bar charts of the same kind.")
        return
    for i, data in enumerate(charts):
        show_chart(figure_from_data(data), data, key=key(f"chart_{i}"))


def actions(tool: str, chosen: list[dict[str, Any]], sheets: dict[str, pd.DataFrame],
            charts: list[dict[str, Any]]) -> None:
    """Add comparison to report and Download Excel."""
    title = f"Case comparison: {TITLES.get(tool, tool)}"
    inputs = [("Tool", TITLES.get(tool, tool), ""), ("Base case", chosen[0]["name"], ""),
              *((f"Case {i + 1}", c["name"], "") for i, c in enumerate(chosen[1:], start=1))]
    item = make_report_item(PAGE, title, KING_REF, inputs, comparison_rows(sheets["Results"], chosen),
                            tables={"Inputs compared": sheets["Inputs"], "Results compared": sheets["Results"]},
                            charts=charts, purpose=PURPOSE)
    with st.container(horizontal=True, gap="small"):
        st.button("Add comparison to report", key=key("add_report"), type="primary", icon=":material/note_add:",
                  on_click=add_to_report, args=(item,),
                  help="Put the comparison tables and overlay charts into the Word report.")
        excel_download(sheets, "BeneSim_case_comparison", title, key=key("excel"))


def comparison(tool: str, chosen: list[dict[str, Any]], cases: list[dict[str, Any]]) -> None:
    """Cards, the tabs Saved cases, Inputs, Results and Charts, and the actions."""
    ready = len(chosen) >= MIN_CASES
    inputs = compare_inputs(chosen) if ready else None
    kpi_row([Kpi("Saved cases", len(cases), help="Cases of every tool in this project."),
             Kpi("Tools with cases", len({c["page"] for c in cases}), help="Tools that have saved cases."),
             Kpi("Cases compared", len(chosen), help="Two to four cases of one tool."),
             Kpi("Inputs changed", int(inputs[CHANGED].sum()) if inputs is not None else "–",
                 help="Inputs whose value differs between the cases compared.")])
    table = case_table(cases, TITLES)
    saved, inputs_view, results_view, charts_view = st.tabs(
        [":material/bookmarks: Saved cases", ":material/tune: Inputs", ":material/table: Results",
         ":material/show_chart: Charts"])
    with saved:
        case_cards(cases, chosen)
    if inputs is None:
        for tab in (inputs_view, results_view, charts_view):
            with tab:
                empty_state(":material/compare:", "Nothing to compare yet",
                            "Choose two to four cases of one tool on the left to compare them.")
        return
    names, results, charts = column_names(chosen), compare_results(chosen), overlay_charts(chosen)
    with inputs_view:
        inputs_tab(inputs, names)
    with results_view:
        results_tab(results, names)
    with charts_view:
        charts_tab(charts)
    actions(tool, chosen, {"Inputs": inputs, "Results": results, "Cases": table}, charts)


page_header(TITLE, PURPOSE, KING_REF, "Evidence", ":material/compare:")
all_cases = stored_cases()
settings_box, results_column = settings_panel()
with settings_box:
    demo_button(key("demo"))
    if all_cases:
        chosen_tool, chosen_cases = choose_cases(all_cases)
        manage_section(all_cases)
with results_column:
    message = st.session_state.pop(MESSAGE_KEY, None)
    if message:
        show_error(ValueError(message))
    if all_cases:
        comparison(chosen_tool, chosen_cases, all_cases)
    else:
        empty_state(":material/bookmarks:", "No saved cases yet",
                    "Press Save case on a tool page, or Load demo project for three cases of the grinding circuit.")
