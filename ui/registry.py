"""Every BeneSim page in one list: app.py builds the navigation from it and Home builds
its tool cards from it. A later prompt adds a page by adding one PageInfo line."""

import ast
import re
from dataclasses import dataclass
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
SECTIONS: tuple[str, ...] = (
    "Start", "Particles", "Classification", "Comminution", "Plant", "Separation", "Evidence",
)


@dataclass(frozen=True)
class PageInfo:
    """A page: its file, navigation title and icon, section and, for tools, a card text.

    tool=False marks Home and Help; main=True puts a link to the page in the Home hero; checks
    are the IDs of the book checks (models/checks.py) that the page shows.
    """

    file: str
    title: str
    icon: str
    section: str
    summary: str = ""
    chapter: int | None = None
    tool: bool = True
    main: bool = False
    default: bool = False
    checks: tuple[str, ...] = ()

    @property
    def path(self) -> Path:
        """Absolute path of the page file."""
        return ROOT / self.file

    def st_page(self) -> st.Page:
        """The st.Page for the navigation and for st.page_link (both must match)."""
        return st.Page(self.path, title=self.title, icon=self.icon, default=self.default)


PAGES: list[PageInfo] = [
    PageInfo("app_pages/home.py", "Home", ":material/home:", "Start",
             summary="Overview of the tools and their book checks.", tool=False, default=True),
    PageInfo("app_pages/library.py", "Library", ":material/library_books:", "Start",
             summary="The feeds and minerals of the project: preview, rename, import and export.", tool=False),
    PageInfo("app_pages/size_analysis.py", "Size analysis", ":material/bar_chart:", "Particles",
             summary="Fit a sieve analysis with four models and find D50 and D80.", chapter=2,
             main=True, checks=("T-2.1",)),
    PageInfo("app_pages/liberation.py", "Liberation", ":material/grain:", "Particles",
             summary="Liberation spectrum of a feed and the Andrews-Mika diagram of a parent particle.",
             chapter=3, checks=("EX-3.1", "EX-3.2")),
    PageInfo("app_pages/settling.py", "Settling velocity", ":material/south:", "Particles",
             summary="How fast a particle settles in a fluid, by size or from its velocity.",
             chapter=4, checks=("EX-4.1", "EX-4.1b", "EX-4.2", "EX-4.3", "EX-4.4")),
    PageInfo("app_pages/screen.py", "Vibrating screen", ":material/grid_on:", "Classification",
             summary="Undersize, oversize and efficiency of a vibrating screen (Karra model).",
             chapter=4, checks=("EX-10.1",)),
    PageInfo("app_pages/hydrocyclone.py", "Hydrocyclone", ":material/cyclone:", "Classification",
             summary="Cut size, sharpness and water split of a hydrocyclone battery (Plitt model).",
             chapter=4, checks=("EX-4.5", "EX-10.2")),
    PageInfo("app_pages/crushers.py", "Crushers", ":material/hardware:", "Comminution",
             summary="Product size from a jaw, gyratory or cone crusher, with the breakage function.",
             chapter=5, checks=("EX-5.2", "RG-5.1", "RG-5.2")),
    PageInfo("app_pages/grinding.py", "Grinding mill", ":material/settings:", "Comminution",
             summary="Mill power, ball-mill product and Bond energy.", chapter=5,
             checks=("T-10.3", "RG-6.1", "RG-6.2")),
    PageInfo("app_pages/flowsheet.py", "Flowsheet studio", ":material/account_tree:", "Plant",
             summary="Solve whole circuits with recycle streams: grinding and crushing templates.",
             chapter=10, checks=("FIG-10.1", "RG-7.1", "RG-7.2", "RG-7.3")),
    PageInfo("app_pages/mass_balance.py", "Mass balance", ":material/balance:", "Plant",
             summary="Reconcile survey data so that mass balances, and calibrate the hydrocyclone on a survey.",
             chapter=10, checks=("MB-1", "MB-2", "CAL-1")),
    PageInfo("app_pages/sensitivity.py", "Sensitivity studio", ":material/tune:", "Plant",
             summary="Sweeps, two-way maps, tornado charts and goal seek on a model, a unit or a whole plant.",
             checks=("SENS-1",)),
    PageInfo("app_pages/design_study.py", "Design study", ":material/science:", "Plant",
             summary="Choose a cyclone battery for the grinding circuit against conflicting design limits.",
             chapter=10),
    PageInfo("app_pages/dense_medium.py", "Dense-medium separation", ":material/layers:", "Separation",
             summary="Clean-coal yield and ash at a cut density, from coal washability.", chapter=7,
             checks=("T-10.6", "RG-8.1")),
    PageInfo("app_pages/jig.py", "Jig stratification", ":material/stacks:", "Separation",
             summary="Stratification of a jig bed by density, with the light and heavy products at a cut height.",
             chapter=7, checks=("RG-13.1",)),
    PageInfo("app_pages/magnetic.py", "Magnetic separation", ":material/join:", "Separation",
             summary="Magnetic force on a particle, magnetic circuits, drum separators and WHIMS recovery.",
             chapter=8, checks=("EX-8.1", "EX-8.2", "RG-12.1")),
    PageInfo("app_pages/flotation.py", "Flotation", ":material/bubble_chart:", "Separation",
             summary="Rate constants from batch tests; recovery and grade of a bank of cells.", chapter=9,
             checks=("RG-9.1",)),
    PageInfo("app_pages/froth.py", "Bubbles and froth", ":material/bubble_chart:", "Separation",
             summary="Bubble rise velocity, particle capture by bubbles and the transmission of the froth.",
             chapter=9, checks=("EX-9.1a", "EX-9.1b", "EX-9.2", "EX-9.3", "RG-14.1")),
    PageInfo("app_pages/dewatering.py", "Thickening and filtration", ":material/filter_alt:", "Separation",
             summary="Thickener area and underflow from batch settling; filter constants and drum output.",
             chapter=6, checks=("RG-10.1", "EX-6.2a", "EX-6.2b")),
    PageInfo("app_pages/cases.py", "Case manager", ":material/compare:", "Evidence",
             summary="Compare saved cases of one tool side by side, with their differences.", tool=False),
    PageInfo("app_pages/modsim_compare.py", "Compare with MODSIM", ":material/compare_arrows:", "Evidence",
             summary="Set BeneSim's stream results beside MODSIM's for the same plant, stream by stream.",
             tool=False),
    PageInfo("app_pages/book_checks.py", "Book checks", ":material/verified:", "Evidence",
             summary="Every comparison between BeneSim and King's printed results.", tool=False),
    PageInfo("app_pages/report.py", "Report", ":material/description:", "Evidence",
             summary="Build the Word report in the UET CEP format and the Excel workbook.", tool=False,
             main=True),
    PageInfo("app_pages/help.py", "Help", ":material/help:", "Evidence",
             summary="How a page works, units, glossary and references.", tool=False, main=True),
]


def existing_pages() -> list[PageInfo]:
    """Pages whose file exists, in registry order."""
    return [p for p in PAGES if p.path.exists()]


def tools() -> list[PageInfo]:
    """Existing tool pages (not Home or Help)."""
    return [p for p in existing_pages() if p.tool]


def by_section(pages: list[PageInfo]) -> dict[str, list[PageInfo]]:
    """Group pages by section in navigation order, leaving out empty sections."""
    groups = {s: [p for p in pages if p.section == s] for s in SECTIONS}
    return {s: group for s, group in groups.items() if group}


def navigation_pages() -> dict[str, list[st.Page]]:
    """The st.navigation input: section name -> st.Page objects with Material icons."""
    return {
        section: [p.st_page() for p in group]
        for section, group in by_section(existing_pages()).items()
    }


def chapters_covered() -> int:
    """Number of distinct King chapters that the existing tools cover."""
    return len({p.chapter for p in tools() if p.chapter is not None})


def tool_of_check(check_id: str) -> str:
    """Title of the first page that shows the book check `check_id`, or "" when none does."""
    return next((p.title for p in PAGES if check_id in p.checks), "")


def docstrings(file: Path) -> list[str]:
    """The docstrings of a Python file: the module's and those of its classes and functions."""
    tree = ast.parse(file.read_text(encoding="utf-8"))
    nodes = [n for n in ast.walk(tree)
             if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))]
    return [text for n in nodes if (text := ast.get_docstring(n))]


def equations_implemented(folder: Path = ROOT / "models") -> int:
    """Count the distinct King equation numbers ("Eq. 4.43", "Eqs. 2.3-2.5") cited in the
    docstrings of models/."""
    numbers: set[str] = set()
    for file in folder.glob("*.py"):
        for text in docstrings(file):
            for citation in re.findall(r"Eqs?\.\s*([\d.,\s\-–and]+)", text):
                numbers.update(re.findall(r"\d+\.\d+[a-z]?", citation))
    return len(numbers)
