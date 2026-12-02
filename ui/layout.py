"""Shared page parts. Tool pages call them in this order: page_header, settings_panel,
kpi_row, result_tabs, page_actions, status_footer."""

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, NamedTuple

import pandas as pd
import streamlit as st
from streamlit.delta_generator import DeltaGenerator

from models.checks import EXPLAINED, FAIL, PASS, REFERENCE, registered, run_all
from models.stream import Stream
from models.validity import ERROR, INFO, WARNING, Finding
from ui import motion
from ui.cases import save_case
from ui.export import excel_download
from ui.format import fmt, fmt_fixed, fmt_pct, fmt_table, unit_symbol
from ui.report import RowsInput, add_to_report_button, make_report_item, rows_frame
from ui.state import page_key, to_plain
from ui.theme import TEXT_COLORS

TAB_LABELS: tuple[str, ...] = (
    ":material/show_chart: Charts",
    ":material/table: Table",
    ":material/function: Equations",
    ":material/description: Model notes",
    ":material/verified: Book check",
)


@dataclass
class Kpi:
    """One result card: the value is formatted with its unit; delta is against a base case.

    color: a key of TEXT_COLORS in ui/theme.py, e.g. "warning" (amber) for a value beyond
    its limit; empty for the normal text colour.
    """

    label: str
    value: float | int | str | None
    unit: str = ""
    help: str = ""
    delta: float | None = None
    sparkline: Sequence[float] | None = None
    color: str = ""


class ResultTabs(NamedTuple):
    """The five result tabs of a tool page."""

    charts: DeltaGenerator
    table: DeltaGenerator
    equations: DeltaGenerator
    notes: DeltaGenerator
    check: DeltaGenerator


def page_header(title: str, purpose: str, king_ref: str, group: str, icon: str) -> None:
    """The header band of a tool page (key "page-hero"): section label, title with icon, purpose
    in muted text, and King / steady-state badges."""
    with st.container(key="page-hero"):
        with st.container(key="page-group"):
            st.caption(f":primary[{group.upper()}]")
        st.title(title, icon=icon, anchor=False)
        st.markdown(f":gray[{purpose}]")
        with st.container(horizontal=True, gap="small"):
            st.badge(king_ref, icon=":material/menu_book:", color="blue")
            st.badge("Steady state", icon=":material/balance:", color="gray")


def settings_panel(card: str = "settings") -> tuple[DeltaGenerator, DeltaGenerator]:
    """Split the page: return (settings box, results column); settings take a third. `card`
    names the box (key "card-<card>"), so that one page can have two panels."""
    left, right = st.columns([1, 2], gap="large")
    box = left.container(border=True, key=f"card-{card}")
    box.subheader(":material/tune: Settings", anchor=False)
    return box, right


def section(title: str, icon: str) -> DeltaGenerator:
    """An expanded group of inputs, e.g. section("Feed", ":material/input:")."""
    return st.expander(title, expanded=True, icon=icon)


def _metric_value(kpi: Kpi) -> str:
    """Card value text: strings as given, numbers through fmt with the unit, in the card's
    colour when it has one."""
    text = kpi.value if isinstance(kpi.value, str) else fmt(kpi.value, kpi.unit)
    return f":{TEXT_COLORS[kpi.color]}[{text}]" if kpi.color else text


WIDE_VALUE = 16  # characters: a row with a longer card value gets wider cards (key "kpis-wide-...")


def kpi_row(items: Sequence[Kpi | Mapping[str, Any]], key: str | None = None) -> None:
    """Show 3 to 5 bordered metric cards with units, optional delta and sparkline. The cards sit in
    a wrapping row (key "kpis-..."), so on a narrow screen they move to a second line instead of
    cutting their values off; a row with a value longer than WIDE_VALUE characters gets wider
    cards (key "kpis-wide-...") so a long number wraps only at its unit. Pass `key` when the same
    cards can appear twice on one page (e.g. in two tabs); otherwise the row is named after the
    card labels."""
    kpis = [k if isinstance(k, Kpi) else Kpi(**k) for k in items]
    if not 3 <= len(kpis) <= 5:
        raise ValueError(f"kpi_row shows 3 to 5 cards, but got {len(kpis)}.")
    name = key or hashlib.md5("|".join(k.label for k in kpis).encode()).hexdigest()[:10]
    wide = any(len(_metric_value(k)) > WIDE_VALUE for k in kpis)  # e.g. "-33,270,000,000 A²/m³"
    row_key = f"kpis-{'wide-' if wide else ''}{name}"
    with st.container(horizontal=True, gap="small", key=row_key):
        for kpi in kpis:
            delta = None
            if kpi.delta is not None:
                delta = ("+" if kpi.delta > 0 else "") + fmt(kpi.delta, kpi.unit)
            st.metric(kpi.label, _metric_value(kpi), delta=delta, help=kpi.help or None,
                      border=True, chart_data=kpi.sparkline)


def kpi_grid(items: Sequence[Kpi], columns: int = 2, key: str | None = None) -> None:
    """Bordered metric cards, at most `columns` (2 or 4) to a row, in the same wrapping row as
    kpi_row (key "kpis-grid<columns>-..."): on a narrow panel such as an inspector they move to the
    next line instead of cutting their values off. Pass `key` when the same cards can appear twice
    on one page."""
    name = key or hashlib.md5("|".join(k.label for k in items).encode()).hexdigest()[:10]
    with st.container(horizontal=True, gap="small", key=f"kpis-grid{columns}-{name}"):
        for kpi in items:
            st.metric(kpi.label, _metric_value(kpi), help=kpi.help or None, border=True)


def result_tabs() -> ResultTabs:
    """Create the tabs Charts, Table, Equations, Model notes and Book check."""
    return ResultTabs(*st.tabs(list(TAB_LABELS)))


def book_badge(name: str, rel_diff: float, tol: float) -> None:
    """Green badge when BeneSim matches King's value within `tol` (fraction), amber otherwise."""
    if abs(rel_diff) <= tol:
        within = f" within {fmt_pct(tol)}" if tol > 0 else ""
        st.badge(f"Matches King {name}{within}", icon=":material/check_circle:", color="green")
    else:
        st.badge(f"Differs from King {name} by {fmt_pct(abs(rel_diff))}", icon=":material/warning:",
                 color="orange")


def _load_values(values: Mapping[str, Any], button_key: str = "") -> None:
    """Button callback: write example values into the session before widgets are drawn, and
    remember them under "<button_key>_values" for example_badge."""
    for key, value in values.items():
        st.session_state[key] = value
    if button_key:
        st.session_state[f"{button_key}_values"] = dict(values)
    st.toast("Book example loaded", icon=":material/menu_book:")


def example_button(key: str, values: Mapping[str, Any], label: str = "Load book example") -> None:
    """A button that writes `values` (widget key -> value) into st.session_state and reruns."""
    st.button(label, key=key, icon=":material/menu_book:", on_click=_load_values,
              args=(dict(values), key), width="stretch")


def _plain(value: Any) -> Any:
    """A session value in plain form, so that example values and widget values compare."""
    return to_plain(value.to_dict() if isinstance(value, Stream) else value)


def example_loaded(button_key: str, ignore: Sequence[str] = ()) -> bool:
    """True after the example button `button_key` was pressed, while every value it set (except the
    keys in `ignore`, e.g. a tool control) is unchanged."""
    values = st.session_state.get(f"{button_key}_values")
    if not values:
        return False
    return all(_plain(st.session_state.get(k)) == _plain(v) for k, v in values.items() if k not in ignore)


def example_badge(button_key: str, check_ids: Sequence[str], ignore: Sequence[str] = ()) -> None:
    """Under the result cards, while the book example is loaded: a badge for each book check of the
    example (green when BeneSim matches King, amber when it differs; a reference value in blue)."""
    if not check_ids or not example_loaded(button_key, ignore):
        return
    results = check_results(tuple(check_ids))
    green = all(r.status in (PASS, EXPLAINED) and abs(r.diff_book) <= r.tolerance for r in results.itertuples())
    with st.container(horizontal=True, gap="small", key=f"badges-{button_key}{'-pass' if green else ''}"):
        for row in results.itertuples():
            name = row.source.split(",")[0].removeprefix("King ")
            if row.status == EXPLAINED:
                st.badge(f"{name}: explained difference of {fmt_pct(abs(row.diff_book))} - see Book check",
                         icon=":material/info:", color="blue")
            elif row.status == PASS:
                book_badge(name, row.diff_book, row.tolerance)
            else:
                status_badge(row.status, row.id)


def _save_case_from_popover(page: str, inputs: RowsInput | None, results: RowsInput | None,
                            charts: Sequence[Mapping[str, Any]] | None) -> None:
    """Save-case button callback: store the case under the typed name, then clear the name."""
    name_key = page_key(page, "case_name")
    save_case(page, st.session_state.get(name_key, ""), inputs, results, charts)
    st.session_state[name_key] = ""
    motion.confirm(page)


def page_actions(page: str, title: str, king_ref: str, inputs: RowsInput | None,
                 results: RowsInput | None, tables: Mapping[str, pd.DataFrame] | None = None,
                 charts: Sequence[Mapping[str, Any]] | None = None,
                 check_ids: Sequence[str] | None = None,
                 equations: Sequence[Mapping[str, Any]] | None = None,
                 sheets: Mapping[str, pd.DataFrame] | None = None, purpose: str = "",
                 validity: Sequence[str] | None = None) -> None:
    """One row of actions: "Add to report", "Save case" and "Download Excel".

    The report item stores `purpose` (the page's one-line purpose) for the report's Purpose
    section and `validity` (sentences of the validity checks) for its Validity paragraph. The
    Excel file holds the inputs (first sheet), the results and then `sheets`.
    """
    item = make_report_item(page, title, king_ref, inputs, results, tables, charts, equations,
                            check_ids, purpose, validity)
    with st.container(horizontal=True, gap="small"):
        add_to_report_button(item, key=page_key(page, "add_report"))
        with st.popover("Save case", icon=":material/bookmark:"):
            name = st.text_input("Case name", key=page_key(page, "case_name"),
                                 placeholder="Base case", help="A short name to find this case later.")
            st.button("Save", key=page_key(page, "save_case"), type="primary",
                      disabled=not name.strip(), on_click=_save_case_from_popover,
                      args=(page, inputs, results, charts))
        workbook = {"Inputs": rows_frame(inputs), "Results": rows_frame(results), **(sheets or {})}
        excel_download(workbook, f"BeneSim_{page}", title, key=page_key(page, "excel"))
        motion.check_mark(page)


def status_footer(model: str, king_ref: str, seconds: float, extra: str = "") -> None:
    """One caption line, e.g. "Model: Karra (1979) - King Eq. 4.30-4.48 - computed in 0.04 s"."""
    parts = [f"Model: {model}", king_ref, f"computed in {fmt_fixed(seconds, 2, 's')}"]
    st.caption(" - ".join(parts + ([extra] if extra else [])))


def empty_state(icon: str, title: str, text: str) -> None:
    """A centred bordered box for a page or panel that has no data yet."""
    with st.container(border=True, horizontal_alignment="center"):
        st.markdown(f"### {icon}", text_alignment="center")
        st.markdown(f"**{title}**", text_alignment="center")
        st.caption(text, text_alignment="center")


def info_card(key: str, icon: str, title: str, text: str = "", tile: str = "brand") -> DeltaGenerator:
    """A card like Home's tool cards (key "card-KEY"): `icon` (a Material icon or a short text such
    as a step number) in a coloured tile, the title in bold and one line of `text`. `tile` is "brand"
    (teal) or a Home section name such as "plant". Returns the card for more content."""
    card = st.container(border=True, key=f"card-{key}", height="stretch")
    with card:
        with st.container(horizontal=True, gap="small", vertical_alignment="center", key=f"cardhead-{key}"):
            with st.container(key=f"tile-{tile}-{key}", width="content"):
                st.markdown(icon)
            st.markdown(f"**{title}**")
        if text:
            st.caption(text)
    return card


def card_cells(count: int, columns: int = 3) -> list[DeltaGenerator]:
    """`count` places for cards, in rows of `columns` (as Home's tool cards)."""
    cells: list[DeltaGenerator] = []
    for start in range(0, count, columns):
        cells += st.columns(columns)[:min(columns, count - start)]
    return cells


def step_card(number: int, title: str, text: str) -> DeltaGenerator:
    """A numbered step of a page in a card (key "card-step-N"), the number in a teal tile; returns
    the card for the step's content."""
    return info_card(f"step-{number}", f"**{number}**", title, text)


STATUS_ROLES: dict[str, str] = {PASS: "pass", EXPLAINED: "explained", REFERENCE: "reference", FAIL: "fail"}


def status_cards(items: Sequence[tuple[str, Kpi]]) -> None:
    """Result cards of book-check statuses, each in its own container (key "kpis-status-ROLE": pass,
    explained, reference or fail) that gives the card its status colour on the top edge."""
    with st.container(horizontal=True, gap="small", key="kpis-status"):
        for status, kpi in items:
            with st.container(key=f"kpis-status-{STATUS_ROLES[status]}"):
                st.metric(kpi.label, _metric_value(kpi), help=kpi.help or None, border=True)


def answer_card(label: str, value: str, help: str = "") -> None:
    """A single answer in a large card (key "card-answer", teal top edge), e.g. of a goal seek."""
    with st.container(border=True, key="card-answer"):
        st.metric(label, value, help=help or None)


def show_error(exc: Exception) -> None:
    """Show a plain one-sentence error; the technical details sit in a closed expander."""
    plain = unit_symbol(str(exc)) if isinstance(exc, ValueError) and str(exc) else (
        "The calculation could not be completed. Check the inputs and try again.")
    st.error(plain, icon=":material/error:")
    with st.expander("Details", expanded=False, icon=":material/info:"):
        st.code(f"{type(exc).__name__}: {exc}", language=None)


FINDING_STYLES: dict[str, tuple[Any, str]] = {
    ERROR: (st.error, ":material/error:"), WARNING: (st.warning, ":material/warning:"),
    INFO: (st.info, ":material/info:"),
}


def finding_line(finding: Finding) -> str:
    """One plain line for a validity finding: where, the value against its limit, the message."""
    where = finding.where.capitalize()
    if finding.unit == "m":
        return f"{where}: {finding.message}"
    if finding.unit == "fraction":
        return (f"{where}: {fmt_pct(finding.value)} solids by volume (limit {fmt_pct(finding.limit)}). "
                f"{finding.message}.")
    return (f"{where}: {finding.quantity.lower()} {fmt_pct(finding.value / 100.0)} (limit "
            f"{fmt_pct(finding.limit / 100.0)}). {finding.message}.")


def validity_messages(findings: Sequence[Finding]) -> None:
    """The validity findings (models/validity.py), one line each coloured by level (st.error,
    st.warning or st.info), each with a closed "Why?" expander that gives its basis."""
    for finding in findings:
        show, icon = FINDING_STYLES[finding.level]
        show(finding_line(finding), icon=icon)
        with st.expander("Why?", icon=":material/help:"):
            st.caption(f"Basis: {finding.basis}.")


STATUS_BADGES: dict[str, tuple[str, str, str]] = {
    PASS: ("Pass", ":material/check_circle:", "green"),
    EXPLAINED: ("Differs, explained", ":material/info:", "orange"),
    REFERENCE: ("Reference value", ":material/bookmark:", "blue"),
    FAIL: ("Fail", ":material/error:", "red"),
}


def status_badge(status: str, prefix: str = "") -> None:
    """A book-check status as a coloured badge with its word and icon, so that it also reads in
    black and white; `prefix` comes first, e.g. the check ID."""
    label, icon, color = STATUS_BADGES[status]
    st.badge(f"{prefix}: {label}" if prefix else label, icon=icon, color=color)


@st.cache_data(show_spinner=False, max_entries=64)
def check_results(check_ids: tuple[str, ...]) -> pd.DataFrame:
    """The results of the registered checks `check_ids`, computed once per set of IDs (the models
    do not change while the app runs)."""
    return run_all([c for c in registered() if c.id in check_ids])


def check_panel(check_ids: Sequence[str]) -> None:
    """The Book check tab: each registered check with its expected, book and BeneSim values."""
    results = check_results(tuple(check_ids))
    if results.empty:
        empty_state(":material/fact_check:", "No book check",
                    "This tool has no registered book check yet.")
        return
    for row in results.itertuples():
        status_badge(row.status, row.id)
    table = pd.DataFrame({
        "Check": results["id"], "Source": results["source"], "Quantity": results["quantity"],
        "Unit": results["unit"].map(unit_symbol), "Book": results["book_value"],
        "Expected": results["expected"], "BeneSim": results["value"],
        "Difference": results["diff_expected"], "Status": results["status"],
    })
    st.dataframe(fmt_table(table, {"Book": "sig", "Difference": "pct"}), hide_index=True, width="stretch")
    for row in results.itertuples():
        st.caption(f"{row.id}: {unit_symbol(row.note)}" + (f" Error: {row.error}" if row.error else ""))
