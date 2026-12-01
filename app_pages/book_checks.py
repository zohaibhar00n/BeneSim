"""Book checks: every comparison between BeneSim and King's printed results in one table, with a
card and a share of the bar per status, filters by tool and status as pills, the note of a chosen
check and a donut of the statuses."""

import time

import pandas as pd
import streamlit as st

from models.checks import EXPLAINED, FAIL, PASS, REFERENCE, STATUSES, run_all, status_counts
from ui.charts import donut_chart, share_bar_chart, show_chart
from ui.format import checks_reading, fmt_table, unit_symbol
from ui.layout import (Kpi, empty_state, page_actions, page_header, section, settings_panel, status_badge,
                       status_cards, status_footer)
from ui.registry import tool_of_check
from ui.state import page_key
from ui.style import status_colors

PAGE = "book_checks"
TITLE = "Book checks"
PURPOSE = "Every comparison between BeneSim and King's printed results"
KING_REF = "King (2012), Examples, Tables and Figures"
RESULTS_KEY, SECONDS_KEY = page_key(PAGE, "results"), page_key(PAGE, "seconds")
ROLES = {PASS: "pass", EXPLAINED: "explained", REFERENCE: "reference", FAIL: "fail"}
STATUS_TEXT = (
    ("Pass", "BeneSim reproduces the value King prints, within the check's tolerance."),
    ("Differs, explained", "BeneSim gives the value it should, but the book prints another one; the note "
                           "says why, for example a misprint or a step the book leaves out."),
    ("Reference", "The book prints no value to compare with, so BeneSim's value was computed for this "
                  "project and is kept as a reference that later changes must still reproduce."),
    ("Fail", "BeneSim's value is outside the tolerance, or the calculation stopped with an error."),
)


def key(name: str) -> str:
    """Widget key on this page."""
    return page_key(PAGE, name)


def run_checks() -> None:
    """Run every registered check inside st.status and keep the results and the time taken."""
    with st.status("Running every book check...", expanded=False) as status:
        start = time.perf_counter()
        results = run_all()
        results.insert(1, "tool", results["id"].map(tool_of_check))
        st.session_state[RESULTS_KEY] = results
        st.session_state[SECONDS_KEY] = time.perf_counter() - start
        status.update(label=f"{len(results)} book checks run", state="complete")


def explain_statuses() -> None:
    """The four statuses, each with its coloured label and one sentence."""
    with section("What the statuses mean", ":material/help:"):
        for status, (_, text) in zip(STATUSES, STATUS_TEXT):
            status_badge(status)
            st.caption(text)


def filters(results: pd.DataFrame) -> tuple[list[str], list[str]]:
    """The chosen tools and statuses as pills (none chosen means all)."""
    with section("Filters", ":material/filter_alt:"):
        statuses = st.pills("Status", list(STATUSES), selection_mode="multi", key=key("statuses"),
                            help="Show only the checks with these statuses; none chosen shows all.")
        tools = st.pills("Tool", list(dict.fromkeys(results["tool"])), selection_mode="multi", key=key("tools"),
                         help="Show only the checks of these tools; none chosen shows all.")
    return list(tools or []), list(statuses or [])


def chosen(results: pd.DataFrame, tools: list[str], statuses: list[str]) -> pd.DataFrame:
    """The checks that pass the filters, numbered from 0."""
    keep = results["tool"].isin(tools or results["tool"]) & results["status"].isin(statuses or STATUSES)
    return results[keep].reset_index(drop=True)


def cards(counts: dict[str, int]) -> None:
    """Four cards, one per status, each with its status colour on the top edge; then the share bar
    of Home with the sentence that reads it."""
    status_cards([
        (PASS, Kpi("Pass", counts[PASS], help=STATUS_TEXT[0][1])),
        (EXPLAINED, Kpi("Differs explained", counts[EXPLAINED], help=STATUS_TEXT[1][1])),
        (REFERENCE, Kpi("Reference", counts[REFERENCE], help=STATUS_TEXT[2][1])),
        (FAIL, Kpi("Fail", counts[FAIL], help=STATUS_TEXT[3][1], color="error" if counts[FAIL] else "")),
    ])
    st.markdown(f":gray[{checks_reading(counts)}.]")
    labels = ["match King", "explained", "reference", "fail"]
    fig, data = share_bar_chart(labels, list(counts.values()), [ROLES[s] for s in counts], "Book checks by status")
    show_chart(fig, data, key=key("share"))


def difference(results: pd.DataFrame) -> pd.Series:
    """BeneSim against the book value; against the expected value where the book prints none."""
    return results["diff_book"].where(results["book_value"].notna(), results["diff_expected"])


def check_table(results: pd.DataFrame) -> pd.DataFrame:
    """The shown table: one row per check, with plain unit names."""
    return pd.DataFrame({
        "ID": results["id"], "Tool": results["tool"], "Source in King": results["source"],
        "Quantity": results["quantity"], "Unit": results["unit"], "Book value": results["book_value"],
        "BeneSim value": results["value"], "Difference": difference(results), "Status": results["status"],
    })


def workbook_table(results: pd.DataFrame) -> pd.DataFrame:
    """The table for Excel: the shown columns, the expected value, the tolerance and the notes."""
    return check_table(results).assign(**{"Expected value": results["expected"],
                                          "Tolerance": results["tolerance"], "Note": results["note"],
                                          "Error": results["error"]})


def show_table(shown: pd.DataFrame) -> int | None:
    """The checks table with coloured status words; return the chosen row, if any."""
    table = check_table(shown).assign(Unit=lambda t: t["Unit"].map(unit_symbol))
    styled = status_colors(fmt_table(table, {"Difference": "pct"}), "Status", ROLES)
    event = st.dataframe(styled, hide_index=True, width="stretch", key=key("table"), on_select="rerun",
                         selection_mode="single-row",
                         column_config={"Difference": st.column_config.Column(
                             help="BeneSim against the book value; against the expected value where the "
                                  "book prints none.")})
    rows = event.selection.rows if event else []
    return rows[0] if rows and rows[0] < len(shown) else None


def show_note(shown: pd.DataFrame, row: int | None) -> None:
    """The note of the chosen check, or a hint to choose one."""
    if row is None:
        st.caption("Choose a row (the box at its left) to read its note.")
        return
    check = shown.iloc[row]
    with st.container(border=True, key="card-check-note"):
        status_badge(check["status"], check["id"])
        st.markdown(f"**{check['title']}** - {check['source']}")
        st.markdown(unit_symbol(check["note"]) or "No note.")
        if check["error"]:
            st.error("The calculation of this check stopped with an error.", icon=":material/error:")
            with st.expander("Details", expanded=False, icon=":material/info:"):
                st.code(check["error"], language=None)


def status_donut(counts: dict[str, int]) -> dict:
    """Donut of the statuses in the theme's status colours."""
    labels = ["Pass", "Differs explained", "Reference", "Fail"]
    fig, data = donut_chart(labels, list(counts.values()), [ROLES[s] for s in counts], "Book checks by status")
    show_chart(fig, data, key=key("donut"))
    return data


def results_area(results: pd.DataFrame, tools: list[str], statuses: list[str]) -> None:
    """Cards, the table with the chosen note, the donut, the actions and the footer."""
    counts = status_counts(results)
    cards(counts)
    shown = chosen(results, tools, statuses)
    table_tab, chart_tab = st.tabs([":material/table: Table", ":material/donut_large: Charts"])
    with table_tab:
        st.caption(f"Showing {len(shown)} of {len(results)} checks.")
        show_note(shown, show_table(shown))
    with chart_tab:
        chart = status_donut(counts)
    inputs = [("Tools shown", ", ".join(tools) or "All", ""), ("Statuses shown", ", ".join(statuses) or "All", "")]
    page_actions(PAGE, TITLE, KING_REF, inputs, {s: (n, "") for s, n in counts.items()},
                 charts=[chart], check_ids=list(results["id"]), sheets={"Book checks": workbook_table(shown)},
                 purpose=PURPOSE)
    status_footer("Book checks of models/checks.py", KING_REF, st.session_state.get(SECONDS_KEY, 0.0),
                  f"{len(results)} checks")


page_header(TITLE, PURPOSE, KING_REF, "Evidence", ":material/verified:")
settings, right = settings_panel()
with settings:
    if st.button("Run all checks", key=key("run"), type="primary", icon=":material/play_arrow:", width="stretch",
                 help="Compute every registered check again and compare it with the book."):
        run_checks()
    results = st.session_state.get(RESULTS_KEY)
    tools, statuses = filters(results) if results is not None else ([], [])
    explain_statuses()
with right:
    if results is None:
        empty_state(":material/fact_check:", "No checks run yet",
                    "Press Run all checks to compare BeneSim with every printed result of King (2012).")
    else:
        results_area(results, tools, statuses)
