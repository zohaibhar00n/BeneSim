"""Report: the stored results as a Word report in the UET CEP format and an Excel workbook, in three
numbered steps: 1 Choose items, 2 Cover details, 3 Build."""

import tempfile
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from models.checks import FAIL, registered, run_all, status_counts
from reports.excel_report import build_report_workbook
from reports.word_report import (DEFAULT_META, DOCX_NAME, INTRODUCTION, ReportBuild, build_report_and_warnings,
                                 default_abstract, outline)
from ui.export import XLSX_MIME
from ui.format import checks_reading, fmt
from ui.layout import Kpi, card_cells, empty_state, kpi_row, page_header, section, show_error, step_card
from ui.registry import ROOT
from ui.report import REPORT_KEY
from ui.state import page_key

PAGE = "report"
TITLE = "Report"
PURPOSE = "Build the Word report in the UET CEP format and an Excel workbook of the stored results"
KING_REF = "King (2012)"
XLSX_NAME = "BeneSim_results.xlsx"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
DEFAULT_LOGOS = (ROOT / "assets" / "uet_logo.png", ROOT / "assets" / "dept_logo.png")
IMAGE_TYPES = ["png", "jpg", "jpeg"]
LOGO_SOURCES = {"images": "Logo images", "docx": "An earlier report (.docx)"}
STUDENT_COLUMNS = ["Name", "Registration number"]
UPDATE_NOTE = ("When Word asks whether to update the fields in this document, click Yes: that fills the "
               "table of contents and the lists of figures and tables.")
BUILT_DOCX, BUILT_XLSX = page_key(PAGE, "built_docx"), page_key(PAGE, "built_xlsx")


@st.cache_data(show_spinner=False)
def check_table(check_ids: tuple[str, ...]) -> pd.DataFrame:
    """Every registered book check, run once per set of check ids."""
    return run_all()


def stored_items() -> list[dict[str, Any]]:
    """The report items of this session; each gets a fixed id for its widgets."""
    items = st.session_state.setdefault(REPORT_KEY, [])
    for item in items:
        item.setdefault("uid", uuid.uuid4().hex)
    return items


def include_key(item: dict[str, Any]) -> str:
    """Widget key of an item's include tick box."""
    return page_key(PAGE, f"include_{item['uid']}")


def chosen_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The items whose include box is ticked, in list order."""
    return [item for item in items if st.session_state.get(include_key(item), True)]


def move_item(index: int, step: int) -> None:
    """Button callback: swap an item with its neighbour above (-1) or below (+1)."""
    items = st.session_state[REPORT_KEY]
    other = index + step
    if 0 <= other < len(items):
        items[index], items[other] = items[other], items[index]


def remove_item(index: int) -> None:
    """Button callback: take an item out of the report."""
    removed = st.session_state[REPORT_KEY].pop(index)
    st.toast(f"Removed from report: {removed.get('title', 'result')}", icon=":material/delete:")


def item_row(item: dict[str, Any], index: int, count: int) -> None:
    """One stored item: include tick box, title, page and time, and the move and remove buttons."""
    with st.container(border=True, horizontal=True, vertical_alignment="center"):
        st.checkbox("Include", value=True, key=include_key(item), help="Untick to leave this result out.")
        with st.container():
            st.markdown(f"**{item['title']}**")
            st.caption(f"{item.get('king_ref', '')} - {len(item.get('charts', []))} charts - "
                       f"added {item.get('time', '').replace('T', ' ')}")
        buttons = (
            ("Up", ":material/arrow_upward:", move_item, (index, -1), index == 0),
            ("Down", ":material/arrow_downward:", move_item, (index, 1), index == count - 1),
            ("Remove", ":material/delete:", remove_item, (index,), False),
        )
        for label, icon, callback, args, disabled in buttons:
            st.button(label, icon=icon, key=page_key(PAGE, f"{label.lower()}_{item['uid']}"),
                      on_click=callback, args=args, disabled=disabled)


def items_panel(items: list[dict[str, Any]]) -> None:
    """The stored items as a list, or an empty state that explains how to add them."""
    if not items:
        empty_state(":material/note_add:", "No results in the report yet",
                    "Open a tool, for example Size analysis, press Load book example, then press Add to "
                    "report. Each result you add appears here and becomes a chapter of the report.")
        return
    for index, item in enumerate(items):
        item_row(item, index, len(items))


def cover_settings() -> dict[str, Any]:
    """The Cover details section: course, title, supervisor, students and date."""
    with section("Cover details", ":material/badge:"):
        meta = {
            "course_name": st.text_input("Course name", DEFAULT_META["course_name"], key=page_key(PAGE, "course"),
                                         help="Shown on the cover under 'Course Project'."),
            "course_code": st.text_input("Course code", DEFAULT_META["course_code"], key=page_key(PAGE, "code"),
                                         help="For example MinE-350."),
            "title": st.text_input("Report title", DEFAULT_META["title"], key=page_key(PAGE, "title"),
                                   help="The title under COMPLEX ENGINEERING PROBLEM."),
            "supervisor": st.text_input("Supervisor", DEFAULT_META["supervisor"], key=page_key(PAGE, "supervisor"),
                                        help="Name and title of the teacher the report is submitted to."),
        }
        students = st.data_editor(pd.DataFrame(DEFAULT_META["students"], columns=STUDENT_COLUMNS),
                                  num_rows="dynamic", hide_index=True, width="stretch",
                                  key=page_key(PAGE, "students"))
        meta["students"] = students.fillna("").astype(str).values.tolist()
        meta["date"] = st.date_input("Submission date", date.today(), key=page_key(PAGE, "date"), format="DD/MM/YYYY",
                                     help="Printed on the cover as DD-Month-YYYY.")
    return meta


def logo_settings() -> dict[str, Any]:
    """The Logos section: two images, or an earlier report whose cover logos are reused."""
    with section("Logos", ":material/image:"):
        source = st.radio("Take the logos from", list(LOGO_SOURCES), format_func=LOGO_SOURCES.get,
                          key=page_key(PAGE, "logo_source"), horizontal=True,
                          help="Upload the two logos, or a report in this format that already has them.")
        if source == "docx":
            return {"earlier": st.file_uploader("Earlier report (.docx)", type=["docx"],
                                                key=page_key(PAGE, "earlier"),
                                                help="Its first two cover pictures become the logos.")}
        uploads = {
            "left": st.file_uploader("UET logo (left)", type=IMAGE_TYPES, key=page_key(PAGE, "logo_left"),
                                     help="PNG or JPEG; it sits at the top left of the cover."),
            "right": st.file_uploader("Department logo (right)", type=IMAGE_TYPES, key=page_key(PAGE, "logo_right"),
                                      help="PNG or JPEG; it sits at the top right of the cover."),
        }
        if all(p.exists() for p in DEFAULT_LOGOS):
            st.caption("assets/uet_logo.png and assets/dept_logo.png are used unless you upload others.")
        return uploads


def reset_abstract(chosen: list[dict[str, Any]], checks: pd.DataFrame) -> None:
    """Button callback: write the abstract again from the facts."""
    st.session_state[page_key(PAGE, "abstract")] = default_abstract(chosen, checks)


def text_settings(chosen: list[dict[str, Any]], checks: pd.DataFrame) -> dict[str, str]:
    """The Texts section: Introduction, Acknowledgement and Abstract, prefilled."""
    abstract_key = page_key(PAGE, "abstract")
    if abstract_key not in st.session_state:
        reset_abstract(chosen, checks)
    with section("Texts", ":material/edit_note:"):
        texts = {
            "introduction": st.text_area("Introduction", INTRODUCTION, key=page_key(PAGE, "introduction"),
                                         help="Leave a blank line between paragraphs."),
            "acknowledgement": st.text_area("Acknowledgement", DEFAULT_META["acknowledgement"],
                                            key=page_key(PAGE, "acknowledgement"),
                                            help="Whom you thank for help with the project."),
            "abstract": st.text_area("Abstract", key=abstract_key,
                                     help="Prefilled from facts: the tools used and the book checks."),
        }
        st.button("Write the abstract again from the facts", key=page_key(PAGE, "abstract_reset"),
                  icon=":material/refresh:", on_click=reset_abstract, args=(chosen, checks))
    return texts


def save_upload(upload: Any, folder: Path, name: str) -> str:
    """Write an uploaded file into `folder` under `name` plus its own extension; return the path."""
    path = folder / f"{name}{Path(upload.name).suffix.lower()}"
    path.write_bytes(upload.getvalue())
    return str(path)


def logo_meta(logos: dict[str, Any], folder: Path) -> dict[str, str]:
    """Builder logo fields: an uploaded report, the uploaded images, or the default asset files."""
    if logos.get("earlier"):
        return {"logos_from_docx": save_upload(logos["earlier"], folder, "earlier_report")}
    meta = {}
    for side, default in zip(("left", "right"), DEFAULT_LOGOS):
        if logos.get(side):
            meta[f"logo_{side}"] = save_upload(logos[side], folder, f"logo_{side}")
        elif default.exists():
            meta[f"logo_{side}"] = str(default)
    return meta


def build_word(chosen: list[dict[str, Any]], meta: dict[str, Any], logos: dict[str, Any],
               checks: pd.DataFrame) -> None:
    """Build the .docx inside st.status and keep it, with its warnings, for the download button."""
    with st.status("Building the Word report: drawing the figures and the equations", expanded=False) as status:
        try:
            with tempfile.TemporaryDirectory() as folder:
                full = {**meta, **logo_meta(logos, Path(folder))}
                st.session_state[BUILT_DOCX] = (build_report_and_warnings(chosen, full, checks, folder),
                                                datetime.now().strftime("%H:%M"))
        except Exception as exc:  # the user sees a plain message, never a traceback
            status.update(label="The Word report could not be built", state="error")
            show_error(exc)
            return
        status.update(label="Word report ready", state="complete")


def build_excel(chosen: list[dict[str, Any]], checks: pd.DataFrame) -> None:
    """Build the workbook inside st.status and keep it for the download button."""
    with st.status("Building the Excel workbook", expanded=False) as status:
        st.session_state[BUILT_XLSX] = (build_report_workbook(chosen, checks), datetime.now().strftime("%H:%M"))
        status.update(label="Excel workbook ready", state="complete")


def downloads() -> None:
    """Download buttons for the files built in this session, and the builder's warnings."""
    if BUILT_DOCX in st.session_state:
        built, at = st.session_state[BUILT_DOCX]
        report: ReportBuild = built
        st.download_button(f"Download {DOCX_NAME}", report.docx, file_name=DOCX_NAME, mime=DOCX_MIME,
                           icon=":material/download:", on_click="ignore", key=page_key(PAGE, "get_docx"),
                           help=f"Built at {at}. Build again after changing the items or the cover.")
        for warning in report.warnings:
            st.warning(warning, icon=":material/warning:")
    if BUILT_XLSX in st.session_state:
        data, at = st.session_state[BUILT_XLSX]
        st.download_button(f"Download {XLSX_NAME}", data, file_name=XLSX_NAME, mime=XLSX_MIME,
                           icon=":material/download:", on_click="ignore", key=page_key(PAGE, "get_xlsx"),
                           help=f"Built at {at}.")


def outline_groups(lines: list[str]) -> list[tuple[str, list[str]]]:
    """The planned outline as (heading, its sections): the front matter, each chapter, the references."""
    groups: list[tuple[str, list[str]]] = [("Front matter", [])]
    for line in lines:
        head = line.split()[0]
        if head.endswith(")") or line == "References":
            groups.append((line, []))
        else:
            groups[-1 if head[0].isdigit() else 0][1].append(line)
    return groups


def outline_preview(chosen: list[dict[str, Any]]) -> None:
    """The planned outline as a card list: a card per chapter with its sections."""
    st.markdown("**Planned outline**")
    groups = outline_groups(outline(chosen))
    for n, (cell, (heading, sections)) in enumerate(zip(card_cells(len(groups)), groups)):
        with cell, st.container(border=True, key=f"card-outline-{n}", height="stretch"):
            st.markdown(f"**{heading}**")
            if sections:
                st.caption(" · ".join(sections))


def build_panel(chosen: list[dict[str, Any]], meta: dict[str, Any], logos: dict[str, Any],
                checks: pd.DataFrame) -> None:
    """The outline, the Word note, the two build buttons and the downloads."""
    outline_preview(chosen)
    st.info(UPDATE_NOTE, icon=":material/info:")
    with st.container(horizontal=True, gap="small"):
        word = st.button("Build Word report", type="primary", icon=":material/description:",
                         key=page_key(PAGE, "build_word"), disabled=not chosen,
                         help="Cover, front matter, a chapter per item, book checks and references.")
        excel = st.button("Build Excel workbook", type="primary", icon=":material/table_view:",
                          key=page_key(PAGE, "build_excel"), disabled=not chosen,
                          help="A sheet per item (inputs, results, tables) and a Checks sheet.")
    if word:
        build_word(chosen, meta, logos, checks)
    if excel:
        build_excel(chosen, checks)
    downloads()


def report_kpis(chosen: list[dict[str, Any]], checks: pd.DataFrame) -> None:
    """Cards: items, figures and equations in the report, and the failing book checks; under them the
    book checks in one sentence (as on Home)."""
    kpi_row([
        Kpi("Items in the report", len(chosen), help="Ticked items; each becomes a chapter."),
        Kpi("Figures", sum(len(i.get("charts", [])) for i in chosen), help="Charts redrawn for Word."),
        Kpi("Equations", sum(len(i.get("equations", [])) for i in chosen), help="Numbered Word equations."),
        Kpi("Checks failing", f"{fmt(int((checks['status'] == FAIL).sum()))} of {fmt(len(checks))}",
            help="Book checks outside their tolerance; the report lists every check."),
    ])
    st.caption(f"Book checks: {checks_reading(status_counts(checks))}.")


page_header(TITLE, PURPOSE, KING_REF, "Evidence", ":material/description:")
items = stored_items()
chosen = chosen_items(items)
checks = check_table(tuple(c.id for c in registered()))
report_kpis(chosen, checks)
with step_card(1, "Choose items", "Tick the results that become chapters and put them in order."):
    items_panel(items)
with step_card(2, "Cover details", "The cover, the logos and the texts before the first chapter."):
    cover_column, text_column = st.columns(2, gap="large")
    with cover_column:
        cover_meta = cover_settings()
        logo_uploads = logo_settings()
    with text_column:
        texts = text_settings(chosen, checks)
with step_card(3, "Build", "Check the outline, then build the Word report and the Excel workbook."):
    build_panel(chosen, {**cover_meta, **texts}, logo_uploads, checks)
