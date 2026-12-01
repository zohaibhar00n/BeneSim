"""Home: what BeneSim is, how far it is verified, and a card for every tool."""

import streamlit as st

from models.checks import EXPLAINED, FAIL, PASS, REFERENCE, registered, run_all, status_counts
from ui.about import APP_NAME, APP_TAGLINE, APP_VERSION, AUTHOR, DEPARTMENT, REG_NO
from ui.charts import share_bar_chart, show_chart
from ui.layout import Kpi, empty_state, kpi_grid
from ui.project import demo_button
from ui.registry import (PageInfo, by_section, chapters_covered, equations_implemented, existing_pages,
                         tools)

STATUS_LEGEND = {PASS: ("match King", "pass"), EXPLAINED: ("explained", "explained"),
                 REFERENCE: ("reference", "reference"), FAIL: ("fail", "fail")}
STEPS = (
    ("Choose a tool", "Pick a tool in the navigation bar or on a card below."),
    ("Load the book example", "Press Load book example to fill in King's worked example."),
    ("Change one setting at a time", "Watch how the cards and charts respond to each change."),
    ("Add results to your report", "Press Add to report; save cases and download Excel tables."),
)
TOUR = (
    ("app_pages/home.py", "Home", "The tools, how many book checks pass, and Load demo project to fill every "
                                   "page with a worked case."),
    ("app_pages/hydrocyclone.py", "A tool page", "Settings on the left, starting with Load book example; result "
                                                  "cards, charts, equations and the book check on the right."),
    ("app_pages/flowsheet.py", "Flowsheet studio", "Whole circuits with recycle streams: the diagram, the Sankey "
                                                   "of the flows and a stream inspector."),
    ("app_pages/book_checks.py", "Book checks", "Every comparison of BeneSim with the results printed in King "
                                                "(2012), with the reason for each difference."),
    ("app_pages/report.py", "Report", "The results you added, written as a Word report in the UET CEP format."),
)
FEATURED = "app_pages/flowsheet.py"  # the hero's main button opens this page


@st.cache_data(show_spinner=False)
def check_counts(check_ids: tuple[str, ...]) -> dict[str, int]:
    """Run the registered book checks once per set of check ids and count their statuses."""
    return status_counts(run_all())


@st.dialog("Take the tour", icon=":material/tour:", width="medium")
def tour() -> None:
    """Five short steps through BeneSim, each with a link to its page."""
    pages = {p.file: p for p in existing_pages()}
    for number, (file, name, text) in enumerate(TOUR, start=1):
        st.markdown(f"**{number}. {name}** - {text}")
        if file in pages:
            st.page_link(pages[file].st_page(), label=f"Open {pages[file].title}")


def hero(counts: dict[str, int]) -> None:
    """Dark hero band: headline, one sentence, the main actions, and four numbers counted from the code."""
    pages = {p.file: p for p in existing_pages()}
    total = sum(counts.values())
    with st.container(key="home-hero"):
        text, numbers = st.columns([3, 2], gap="large", vertical_alignment="center")
        with text:
            with st.container(key="home-eyebrow"):
                st.markdown(f"{APP_TAGLINE.upper()} · KING (2012)")
            st.title("Simulate a concentrator, unit by unit and as a whole plant", anchor=False)
            st.markdown(f"{len(tools())} steady-state tools, from sieve analysis to flotation, with recycle "
                        "circuits, mass balancing and model calibration. Every model cites King's equation "
                        "numbers and is checked against the book's worked examples.")
            with st.container(horizontal=True, gap="small"):
                if FEATURED in pages and st.button("Open Flowsheet studio", key="home_open_flowsheet",
                                                   type="primary", icon=":material/account_tree:"):
                    st.switch_page(pages[FEATURED].st_page())
                if st.button("Take the tour", key="home_tour", icon=":material/tour:"):
                    tour()
                demo_button("home_demo", width="content")
        with numbers:
            kpi_grid([
                Kpi("Tools", len(tools()), help="Tool pages built so far."),
                Kpi("Equations", equations_implemented(),
                    help="Distinct King equation numbers cited in the model code."),
                Kpi("King chapters", chapters_covered(), help="King chapters that the tools cover."),
                Kpi("Checks failing", f"{counts[FAIL]} of {total}",
                    help="Book checks whose result is outside its tolerance."),
            ])


def verification(counts: dict[str, int]) -> None:
    """One bar of book-check statuses with a sentence that reads the numbers."""
    st.subheader("Verified against the book", anchor=False)
    total = sum(counts.values())
    if not total:
        empty_state(":material/fact_check:", "No checks registered yet",
                    "Each tool adds checks against the book's worked examples.")
        return
    st.markdown(f":gray[{total} checks: {counts[PASS]} match King's printed result, {counts[EXPLAINED]} differ "
                f"for a documented reason (mostly printing errors in the book), {counts[REFERENCE]} are "
                f"reference values computed by BeneSim. {counts[FAIL]} fail.]")
    labels = [STATUS_LEGEND[s][0] for s in counts]
    roles = [STATUS_LEGEND[s][1] for s in counts]
    fig, data = share_bar_chart(labels, list(counts.values()), roles, "Book checks by status")
    show_chart(fig, data, key="home_checks")


def tool_card(page: PageInfo) -> None:
    """One tool card: coloured icon tile, name, one sentence, King chapter badge and an Open link."""
    with st.container(border=True, key=f"card-tool-{page.path.stem}", height="stretch"):
        with st.container(horizontal=True, gap="small", vertical_alignment="center"):
            with st.container(key=f"tile-{page.section.lower()}-{page.path.stem}", width="content"):
                st.markdown(page.icon)
            st.markdown(f"**{page.title}**")
        st.caption(page.summary)
        with st.container(horizontal=True, gap="small", vertical_alignment="center"):
            if page.chapter is not None:
                st.badge(f"King Ch. {page.chapter}", icon=":material/menu_book:", color="blue")
            st.page_link(page.st_page(), label="Open", icon=":material/arrow_forward:")


def tool_cards() -> None:
    """Tool cards grouped by section, three per row."""
    st.subheader("Tools", anchor=False)
    sections = by_section(tools())
    if not sections:
        empty_state(":material/construction:", "No tools yet",
                    "Tools appear here as they are built, one per prompt.")
        return
    for section, pages in sections.items():
        st.caption(f":primary[{section.upper()}]")
        for start in range(0, len(pages), 3):
            for column, page in zip(st.columns(3), pages[start:start + 3]):
                with column:
                    tool_card(page)


def how_to_use() -> None:
    """Four numbered steps in one row."""
    st.subheader("How to use", anchor=False)
    for number, (column, (title, text)) in enumerate(zip(st.columns(4), STEPS), start=1):
        with column.container(border=True, height="stretch", key=f"card-step-{number}"):
            st.markdown(f"### :primary[{number}]")
            st.markdown(f"**{title}**")
            st.caption(text)


counts = check_counts(tuple(c.id for c in registered()))
hero(counts)
verification(counts)
tool_cards()
how_to_use()
st.divider()
st.caption(f"{APP_NAME} {APP_VERSION} - based on King (2012) - {AUTHOR}, {REG_NO}, {DEPARTMENT}")
