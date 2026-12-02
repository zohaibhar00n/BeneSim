"""Help: a short table of contents, then how a page works, the units, a glossary, the limits, the
corrections to the book, references and About."""

import pandas as pd
import streamlit as st

from ui import about
from ui.format import unit_symbol
from ui.layout import card_cells, info_card, page_header

PAGE_PARTS = (
    ("Header", "the group, the tool's name and purpose, and badges with the King reference "
               "and 'Steady state'."),
    ("Settings panel", "on the left. It starts with **Load book example**, then groups the "
                       "inputs in sections: Feed, Equipment, Operating conditions, Model. Every "
                       "label shows its unit; hover over the question mark for help."),
    ("Result cards", "three to five key results with their units, and the change against a "
                     "base case where there is one."),
    ("Result tabs", "**Charts**, **Table**, **Equations** (with King's equation numbers and the "
                    "values used), **Model notes** (the model, its assumptions and limits) and "
                    "**Book check** (BeneSim against the book's worked example)."),
    ("Actions", "**Add to report** stores the results for the Word report, **Save case** keeps "
                "a named snapshot, **Download Excel** saves the tables."),
    ("Status line", "the model, its King reference and the time the calculation took."),
    ("Sidebar", "the navigation, the number of report items and saved cases, and **Reset all**."),
)

UNITS = (
    ("Solids and water flow", "t/h", "tonnes per hour"),
    ("Particle size", "um", "micrometres; some book tables give mm"),
    ("Solid density", "t/m3", "kg/m3 only where a page says so"),
    ("Pulp volume flow", "m3/h", "solids volume plus water volume"),
    ("Percent solids", "%", "by mass: solids / (solids + water)"),
    ("Assays, recovery, passing", "%", "shown with one decimal"),
    ("Calculation time", "s", "seconds"),
)

GLOSSARY = (
    ("P80", "The size that 80 % of the mass of a stream passes; it describes the fineness of "
            "crusher and mill products."),
    ("d50c", "The corrected cut size of a classifier such as a hydrocyclone: the size with an "
             "equal chance of going to underflow and overflow, after removing the material that "
             "short-circuits with the water."),
    ("Sharpness index", "A number that describes how steep a classification (partition) curve "
                        "is. A steeper curve means a sharper separation with fewer misplaced "
                        "particles."),
    ("Circulating load", "The mass flow that a closed circuit returns to a unit, usually given "
                         "as a percentage of the new feed rate."),
    ("Recovery", "The percentage of a valuable component in the feed that reports to a given "
                 "product, usually the concentrate."),
    ("Grade", "The content of a valuable component in a stream, for example % Cu in a "
              "concentrate."),
    ("Percent solids", "The mass of solids as a percentage of the total mass of pulp (solids "
                       "plus water)."),
    ("Imperfection", "A measure of how far a real separation, for example in dense-medium "
                     "separation, is from a perfect one, read from the spread of its partition "
                     "curve; a smaller value means a sharper separation."),
    ("Liberation", "The extent to which the grains of a mineral are freed as separate particles "
                   "by size reduction, so that they can be separated."),
    ("Mass balance", "A set of stream flows and assays in which, for every unit, what goes in "
                     "equals what comes out; measured survey data are adjusted slightly to "
                     "achieve this."),
)

LIMITS = (
    "BeneSim is **steady state only**: it describes a plant running at constant conditions, "
    "not start-up, surges or process control.",
    "Models show **trends until they are calibrated** against plant data, as King Sec. 10.2 "
    "warns. Use the book examples to learn how a unit responds, not to predict a real plant "
    "without calibration.",
    "Each model is valid only inside the ranges stated on its page; the page warns when an "
    "input lies outside them.",
)

CORRECTIONS = (
    ("Eq. 4.93", "Karamanev's equation uses the Archimedes number (0.75*Phi1), not Phi1 as printed "
                 "(check EX-4.1b)."),
    ("Example 4.4", "The book prints 8.57 mm/s, but its own numbers give 8.69 mm/s (check EX-4.4)."),
    ("Example 10.1", "The screen needs the 0.8 ft width of Fig. 10.5, not the 0.88 ft of the text (check EX-10.1)."),
    ("Cone crusher", "The classification condition prints \"<= d2\" where it should read \">= d2\"."),
    ("Eq. 5.69", "The mill volume prints a factor 2 where the geometry of the two conical ends gives 1/3."),
    ("Eq. 6.28", "The thickener rating equation is printed upside down; BeneSim uses the form that follows "
                 "from the book's own tangent construction."),
    ("Example 6.2", "The filter test multiplies by the filter area instead of its square (check EX-6.2b)."),
    ("Example 3.2", "The book prints delta = 0.243 where its delta0 = 2.0 and sizes give 0.485, and takes "
                    "a = g1*gam, b = (1 - g1)*gam; BeneSim's default a, b form keeps the mean progeny grade "
                    "equal to the parent grade, and the example form is a switch (check EX-3.2)."),
    ("Example 9.1", "The iteration for the 2 mm bubble stops after one step, so the book's 0.132 m/s is too high "
                    "(check EX-9.1b)."),
    ("Example 9.2", "The drag coefficient is Eq. 9.58 without its factor 0.28, so the book's 0.016 m/s is too low "
                    "(check EX-9.2)."),
)


def how_a_page_works() -> None:
    """Name the parts of a tool page."""
    for number, (part, text) in enumerate(PAGE_PARTS, start=1):
        st.markdown(f"{number}. **{part}**: {text}")


def units() -> None:
    """The units BeneSim uses, with their symbols."""
    table = pd.DataFrame([(q, unit_symbol(u), unit_symbol(note)) for q, u, note in UNITS],
                         columns=["Quantity", "Unit", "Note"])
    st.dataframe(table, hide_index=True, width="stretch")


def glossary() -> None:
    """Short definitions of the words used across BeneSim."""
    for term, text in GLOSSARY:
        st.markdown(f"**{term}** - {text}")


def corrections() -> None:
    """One line for each correction BeneSim makes to the printed book."""
    st.markdown("BeneSim follows the book, except where the printed text has a slip. Each line names the "
                "place in King (2012) and what BeneSim does instead; the Book checks page shows the numbers.")
    for place, text in CORRECTIONS:
        st.markdown(f"- **{place}**: {unit_symbol(text)}")


CONTENTS = (  # the tabs below, as the table of contents at the top of the page
    (":material/dashboard:", "How a page works", "The parts of a tool page, from header to status line."),
    (":material/straighten:", "Units", "The units BeneSim uses and how they are shown."),
    (":material/menu_book:", "Glossary", "The words of mineral processing used in the tools."),
    (":material/report:", "Limits", "What the models do not cover."),
    (":material/edit_note:", "Corrections to the book", "The slips of King (2012) that BeneSim corrects."),
    (":material/library_books:", "References", "The book and the papers the tools use."),
)


def contents() -> None:
    """The table of contents: a card for each tab below, as on Home."""
    st.subheader("Contents", anchor=False)
    for n, (cell, (icon, title, text)) in enumerate(zip(card_cells(len(CONTENTS)), CONTENTS)):
        with cell:
            info_card(f"help-{n}", icon, title, text)
    st.caption("Open a part in the tabs below.")


def about_box() -> None:
    """The details of the project from ui/about.py."""
    with st.container(border=True, key="card-about"):
        st.subheader(":material/info: About", anchor=False)
        st.markdown(f"**{about.APP_NAME} {about.APP_VERSION}** - {about.APP_TAGLINE}")
        st.markdown(f"{about.AUTHOR}, {about.REG_NO}  \n{about.DEPARTMENT}")
        st.markdown(f"Course: {about.COURSE}  \nSupervisor: {about.SUPERVISOR}")
        st.markdown(about.CREDIT)
        st.caption(about.REFERENCE)


page_header("Help", "How BeneSim works: its pages, units, words and limits", "King (2012)",
            "Evidence", ":material/help:")
contents()
guide, side = st.columns([2, 1], gap="large")
with guide:
    parts, unit_tab, words, limits, fixes, refs = st.tabs([
        ":material/dashboard: How a page works", ":material/straighten: Units",
        ":material/menu_book: Glossary", ":material/report: Limits",
        ":material/edit_note: Corrections to the printed book", ":material/library_books: References"])
    with parts:
        how_a_page_works()
    with unit_tab:
        units()
    with words:
        glossary()
    with limits:
        for line in LIMITS:
            st.markdown(f"- {line}")
    with fixes:
        corrections()
    with refs:
        for reference in about.REFERENCES:
            st.markdown(f"- {reference}")
        st.caption("Each tool adds the papers it uses to this list.")
with side:
    about_box()
