"""Help: how a page works, the units, a glossary, the limits, references and About."""

import pandas as pd
import streamlit as st

from ui import about
from ui.format import unit_symbol
from ui.layout import page_header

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


def about_box() -> None:
    """The details of the project from ui/about.py."""
    with st.container(border=True, key="card-about"):
        st.subheader(":material/info: About", anchor=False)
        st.markdown(f"**{about.APP_NAME} {about.APP_VERSION}** - {about.APP_TAGLINE}")
        st.markdown(f"{about.AUTHOR}, {about.REG_NO}  \n{about.DEPARTMENT}")
        st.markdown(f"Course: {about.COURSE}  \nSupervisor: {about.SUPERVISOR}")
        st.caption(about.REFERENCE)


page_header("Help", "How BeneSim works: its pages, units, words and limits", "King (2012)",
            "Evidence", ":material/help:")
guide, side = st.columns([2, 1], gap="large")
with guide:
    parts, unit_tab, words, limits, refs = st.tabs([
        ":material/dashboard: How a page works", ":material/straighten: Units",
        ":material/menu_book: Glossary", ":material/report: Limits",
        ":material/library_books: References"])
    with parts:
        how_a_page_works()
    with unit_tab:
        units()
    with words:
        glossary()
    with limits:
        for line in LIMITS:
            st.markdown(f"- {line}")
    with refs:
        for reference in about.REFERENCES:
            st.markdown(f"- {reference}")
        st.caption("Each tool adds the papers it uses to this list.")
with side:
    about_box()
