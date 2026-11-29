"""Home: what BeneSim is, how far it is verified, and a card for every tool."""

import streamlit as st

from models.checks import EXPLAINED, FAIL, PASS, REFERENCE, registered, run_all, status_counts
from ui.about import APP_NAME, APP_TAGLINE, APP_VERSION, AUTHOR, DEPARTMENT, REG_NO
from ui.charts import donut_chart, show_chart
from ui.layout import Kpi, empty_state, kpi_row
from ui.project import demo_button
from ui.registry import (ROOT, PageInfo, by_section, chapters_covered, equations_implemented,
                         existing_pages, tools)

STATUS_LEGEND = {PASS: ("Pass", "pass"), EXPLAINED: ("Differs explained", "explained"),
                 REFERENCE: ("Reference", "reference"), FAIL: ("Fail", "fail")}
STEPS = (
    ("Choose a tool", "Pick a tool in the navigation bar or on a card above."),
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


def hero() -> None:
    """Logo mark, name, tagline, the tour, links to the main tools and Help, and Load demo project."""
    with st.container(border=True, key="card-hero"):
        mark, text = st.columns([1, 9], vertical_alignment="center")
        mark.image(str(ROOT / "assets" / "benesim_icon.png"), width=96)
        text.title(APP_NAME, anchor=False)
        text.markdown(f"**{APP_TAGLINE}**")
        st.markdown(":gray[Steady-state models from King (2012), checked against the book's "
                    "worked examples]")
        links = sorted((p for p in existing_pages() if p.main), key=lambda p: not p.tool)
        with st.container(horizontal=True, gap="small"):
            if st.button("Take the tour", key="home_tour", icon=":material/tour:", type="primary"):
                tour()
            for p in links:
                st.page_link(p.st_page())
            demo_button("home_demo", width="content")


def metrics(counts: dict[str, int]) -> None:
    """Four numbers counted from the code: tools, checks passed, chapters, equations."""
    total = sum(counts.values())
    kpi_row([
        Kpi("Tools available", len(tools()), help="Tool pages built so far."),
        Kpi("Book checks passed", f"{counts[PASS]} / {total}",
            help="Checks that match King's worked examples, out of all registered checks."),
        Kpi("Chapters covered", chapters_covered(), help="King chapters that the tools cover."),
        Kpi("Equations implemented", equations_implemented(),
            help="Distinct King equation numbers cited in the model code."),
    ])


def verification(counts: dict[str, int]) -> None:
    """Donut of book-check statuses, or a note while no checks exist."""
    st.subheader("Verified against the book", anchor=False)
    if not sum(counts.values()):
        empty_state(":material/fact_check:", "No checks registered yet",
                    "Each tool adds checks against the book's worked examples.")
        return
    labels = [STATUS_LEGEND[s][0] for s in counts]
    roles = [STATUS_LEGEND[s][1] for s in counts]
    fig, data = donut_chart(labels, list(counts.values()), roles, "Book checks by status")
    show_chart(fig, data, key="home_checks")


def tool_card(page: PageInfo) -> None:
    """One tool card: icon, name, one sentence, King chapter badge and an Open link."""
    with st.container(border=True, key=f"card-tool-{page.path.stem}", height="stretch"):
        st.markdown(f"**{page.icon} {page.title}**")
        st.caption(page.summary)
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
        st.markdown(f"**{section}**")
        for start in range(0, len(pages), 3):
            for column, page in zip(st.columns(3), pages[start:start + 3]):
                with column:
                    tool_card(page)


def how_to_use() -> None:
    """Four numbered steps in one row."""
    st.subheader("How to use", anchor=False)
    for number, (column, (title, text)) in enumerate(zip(st.columns(4), STEPS), start=1):
        with column.container(border=True, height="stretch"):
            st.markdown(f"### :primary[{number}]")
            st.markdown(f"**{title}**")
            st.caption(text)


hero()
counts = check_counts(tuple(c.id for c in registered()))
metrics(counts)
verification(counts)
tool_cards()
how_to_use()
st.divider()
st.caption(f"{APP_NAME} {APP_VERSION} - based on King (2012) - {AUTHOR}, {REG_NO}, {DEPARTMENT}")
