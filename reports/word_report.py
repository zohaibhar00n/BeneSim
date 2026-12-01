"""The Word report in the UET CEP format (Department of Mining Engineering, UET Lahore).

build_report turns the stored report items into a spec for reports/uet_builder.py and calls
it the way the builder's own main() does. Item fields are those of ui/report.make_report_item.
"""

import contextlib
import io
import math
import re
from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path
from typing import Any, NamedTuple

import pandas as pd

from models.checks import EXPLAINED, FAIL, PASS, REFERENCE, status_counts
from reports import uet_builder
from reports.figures import WIDTH_IN, chart_png
from ui import about
from ui.format import MISSING, checks_reading, fmt, unit_symbol

DOCX_NAME = "BeneSim_CEP_Report.docx"
DEFAULT_META: dict[str, Any] = {
    "course_name": "Mineral Processing",
    "course_code": "[Course code]",
    "title": "BeneSim: Mineral Processing Simulation Suite",
    "supervisor": about.SUPERVISOR,
    "students": [[about.AUTHOR, about.REG_NO]],
    "acknowledgement": "[Write your acknowledgement here.]",
}
CATEGORY = "COMPLEX ENGINEERING PROBLEM"
INTRODUCTION = (
    "BeneSim is a simulation suite for mineral processing unit operations, built with the look and "
    "workflow of professional process simulators. Its models, equation numbers and book checks follow "
    "King (2012), Modeling and Simulation of Mineral Processing Systems."
)
FRONT_MATTER = ("Acknowledgement", "Abstract", "Table of Contents", "List of Figures", "List of Tables")
ITEM_SECTIONS = ("Purpose", "Input Data", "Model Equations", "Results", "Comparison with the Book")
VALIDITY_HEADING = "Validity"
BADGES: dict[str, str] = {PASS: "Pass", EXPLAINED: "Differs, explained", REFERENCE: "Reference value",
                          FAIL: "Fail"}
ROWS_HEADER = ["Quantity", "Value", "Unit"]
ROWS_WIDTHS = [3.3, 1.6, 1.6]  # inches, 6.5 in of text width
CHECKS_HEADER = ["ID", "Quantity", "Book value", "BeneSim value", "Status"]
CHECKS_WIDTHS = [0.9, 2.5, 1.0, 1.1, 1.0]
LITERAL_STAR = "∗"  # asterisk operator: looks like "*" but is not builder markup
WARNINGS: dict[str, str] = {
    "pandoc not found": "Pandoc is not installed, so the equations are written as plain text, "
                        "not as Word equations.",
    "equation conversion failed": "Pandoc could not convert the equations, so they are written as "
                                  "plain text, not as Word equations.",
    "cover built without logos": "The cover has no logos: upload the UET and department logos, or an "
                                 "earlier report in this format.",
}


class ReportBuild(NamedTuple):
    """A built report: the .docx bytes and the builder's warnings as plain sentences."""

    docx: bytes
    warnings: list[str]


def safe(text: Any) -> str:
    """Text for the builder: a literal "*" becomes a look-alike only where the builder would
    read it as bold or italic markup; everything else stays as it is."""
    text = str(text)
    markup = any(tok.startswith("*") for tok in uet_builder.INLINE.findall(text))
    return text.replace("*", LITERAL_STAR) if markup else text


def report_date(value: date | str | None = None) -> str:
    """A date as DD-Month-YYYY, e.g. 21-November-2026; text is kept as given, None is today."""
    if isinstance(value, str) and value.strip():
        return value.strip()
    day = value if isinstance(value, date) else date.today()
    return f"{day.day:02d}-{day.strftime('%B')}-{day.year}"


def paragraphs(text: str) -> list[str]:
    """Split a text box into paragraphs at blank lines (single line breaks are kept)."""
    return [safe(p.strip()) for p in str(text).replace("\r\n", "\n").split("\n\n") if p.strip()]


def _meta(meta: Mapping[str, Any], key: str) -> Any:
    """A meta value, or its default when it is missing or empty."""
    value = meta.get(key)
    return value if value not in (None, "", []) else DEFAULT_META.get(key)


def cover(meta: Mapping[str, Any]) -> dict[str, Any]:
    """The cover part of the builder spec: course, category, title, names, date and logos."""
    students = [[str(v) for v in s] for s in _meta(meta, "students") if any(str(v).strip() for v in s)]
    spec = {
        "course_name": _meta(meta, "course_name"), "course_code": _meta(meta, "course_code"),
        "category": CATEGORY, "title": _meta(meta, "title"),
        "submitted_to": [_meta(meta, "supervisor")], "submitted_by": students,
        "date": report_date(meta.get("date")),
    }
    for key in ("logo_left", "logo_right", "logos_from_docx"):
        if meta.get(key):
            spec[key] = str(meta[key])
    return spec


def tool_names(items: Sequence[Mapping[str, Any]]) -> list[str]:
    """The distinct item titles, in report order."""
    return list(dict.fromkeys(item["title"] for item in items))


def _joined(names: Sequence[str]) -> str:
    """"A", "A and B", "A, B and C"."""
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def default_abstract(items: Sequence[Mapping[str, Any]], check_table: pd.DataFrame) -> str:
    """An abstract from facts only: the tools used and the book checks, read as on Home."""
    names = tool_names(items)
    used = (f"This report presents the results of {len(names)} BeneSim "
            f"{'tool' if len(names) == 1 else 'tools'}: {_joined(names)}."
            if names else "This report presents no tool results yet.")
    counts = status_counts(check_table) if len(check_table) else {}
    return f"{used} The models follow King (2012) and are checked against the book ({checks_reading(counts)})."


def value_text(value: Any, unit: str = "") -> str:
    """A table value: numbers through ui/format.py (4 significant figures), text as it is."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return fmt(None, unit_symbol(unit))
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return fmt(value, unit_symbol(unit))
    return f"{value} {unit_symbol(unit)}".strip()


def rows_table(rows: Sequence[Mapping[str, Any]], caption: str) -> dict[str, Any]:
    """A Quantity / Value / Unit table block with its caption (tables carry captions above)."""
    body = [[safe(r["name"]), safe(value_text(r["value"])), unit_symbol(str(r.get("unit", "")))] for r in rows]
    return {"table": [ROWS_HEADER, *body], "caption": safe(caption), "widths": ROWS_WIDTHS}


def equation_blocks(item: Mapping[str, Any]) -> list[dict[str, Any]]:
    """For each equation a paragraph "King Eq. x.y: name", then the equation."""
    blocks: list[dict[str, Any]] = []
    for eq in item.get("equations", []):
        label, king = eq.get("label", ""), eq.get("king", "")
        name = re.sub(rf"\s*\({re.escape(king)}\)", "", label) if king else label
        blocks.append({"p": safe(f"{king}: {name}" if king else name)})
        blocks.append({"equation": eq["latex"]})
    return blocks or [{"p": "This tool stores no equations."}]


def figure_blocks(item: Mapping[str, Any], workdir: Path, first: int,
                  warnings: list[str]) -> list[dict[str, Any]]:
    """Draw each stored chart as figure_<n>.png in `workdir` and return the figure blocks."""
    blocks = []
    for n, chart in enumerate(item.get("charts", []), start=first):
        name = f"figure_{n}.png"
        try:
            (workdir / name).write_bytes(chart_png(chart))
        except (KeyError, TypeError, ValueError):
            warnings.append(f"The chart '{chart.get('title', name)}' could not be drawn and is left out.")
            continue
        blocks.append({"figure": name, "caption": safe(chart.get("title", item["title"])), "width": WIDTH_IN})
    return blocks


def check_line(row: Mapping[str, Any]) -> str:
    """One check as text: its ID and badge, the quantity, the book's and BeneSim's values."""
    unit = str(row.get("unit") or "")
    book = value_text(row.get("book_value"), unit) if not _missing(row.get("book_value")) else "none"
    line = (f"{row['id']} ({BADGES.get(row['status'], row['status'])}): {unit_symbol(row['quantity'])}; "
            f"book {book}, BeneSim {value_text(row.get('value'), unit)}.")
    return safe(f"{line} {unit_symbol(row['note'])}" if row.get("note") else line)


def _missing(value: Any) -> bool:
    """True for None and NaN."""
    return value is None or (isinstance(value, float) and math.isnan(value))


def comparison_blocks(item: Mapping[str, Any], check_table: pd.DataFrame) -> list[dict[str, Any]]:
    """The item's book checks with their badge text, or a note that it has none."""
    ids = item.get("check_ids", [])
    rows = check_table[check_table["id"].isin(ids)].to_dict("records") if len(check_table) else []
    if not rows:
        return [{"p": "This tool has no registered book check yet."}]
    return [{"bullets": [check_line(r) for r in rows]}]


def validity_blocks(item: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The Validity paragraph of an item that holds the sentences of the validity checks
    (a flowsheet); nothing for other items."""
    if "validity" not in item:
        return []
    lines = [safe(line) for line in item["validity"]]
    return [{"h2": VALIDITY_HEADING}, {"bullets": lines} if len(lines) > 1 else {"p": lines[0] if lines else ""}]


def item_blocks(item: Mapping[str, Any], check_table: pd.DataFrame, workdir: Path, first_figure: int,
                warnings: list[str]) -> list[dict[str, Any]]:
    """One report item: h1 title, then Purpose, Input Data, Model Equations, Results, Validity
    (flowsheets only) and Comparison with the Book."""
    title = item["title"]
    purpose = item.get("purpose") or f"Results of the {title} tool of BeneSim"
    purpose_text = f"{purpose.rstrip('.')}. Book reference: {item.get('king_ref', 'King (2012)')}."
    purpose_h, inputs_h, equations_h, results_h, comparison_h = ITEM_SECTIONS
    return [
        {"h1": safe(title)},
        {"h2": purpose_h}, {"p": safe(purpose_text)},
        {"h2": inputs_h}, rows_table(item.get("inputs", []), f"Input data for {title}"),
        {"h2": equations_h}, *equation_blocks(item),
        {"h2": results_h}, rows_table(item.get("results", []), f"Results of {title}"),
        *figure_blocks(item, workdir, first_figure, warnings),
        *validity_blocks(item),
        {"h2": comparison_h}, *comparison_blocks(item, check_table),
    ]


def checks_table(check_table: pd.DataFrame) -> dict[str, Any]:
    """Every registered check: ID, quantity, book value, BeneSim value and status."""
    body = []
    for row in check_table.to_dict("records"):
        unit = str(row.get("unit") or "")
        book = MISSING if _missing(row.get("book_value")) else value_text(row["book_value"], unit)
        body.append([row["id"], safe(unit_symbol(row["quantity"])), book, value_text(row.get("value"), unit),
                     BADGES.get(row["status"], row["status"])])
    return {"table": [CHECKS_HEADER, *body], "caption": "Book checks of BeneSim against King (2012)",
            "widths": CHECKS_WIDTHS}


def report_spec(items: Sequence[Mapping[str, Any]], meta: Mapping[str, Any], check_table: pd.DataFrame,
                workdir: Path, warnings: list[str] | None = None) -> dict[str, Any]:
    """The uet_builder spec; the figures are drawn into `workdir`. Drawing problems are
    appended to `warnings`."""
    warnings = [] if warnings is None else warnings
    body: list[dict[str, Any]] = [{"h1": "Introduction"},
                                  *[{"p": p} for p in paragraphs(meta.get("introduction") or INTRODUCTION)]]
    figures = 1
    for item in items:
        blocks = item_blocks(item, check_table, workdir, figures, warnings)
        figures += sum("figure" in b for b in blocks)
        body += blocks
    body += [{"h1": "Book Checks"}, checks_table(check_table),
             {"h1": "References", "unnumbered": True}, {"references": [safe(r) for r in about.REFERENCES]}]
    abstract = meta.get("abstract") or default_abstract(items, check_table)
    return {"cover": cover(meta), "acknowledgement": paragraphs(_meta(meta, "acknowledgement")),
            "abstract": paragraphs(abstract), "equation_numbers": True, "body": body}


def outline(items: Sequence[Mapping[str, Any]]) -> list[str]:
    """The planned section titles, numbered as in the report: 1), 1.1, ..."""
    lines = list(FRONT_MATTER) + ["1) Introduction"]
    for n, item in enumerate(items, start=2):
        lines.append(f"{n}) {item['title']}")
        sections = list(ITEM_SECTIONS)
        if "validity" in item:
            sections.insert(-1, VALIDITY_HEADING)
        lines += [f"{n}.{k} {s}" for k, s in enumerate(sections, start=1)]
    return lines + [f"{len(items) + 2}) Book Checks", "References"]


def plain_warnings(stderr: str) -> list[str]:
    """The builder's WARN lines as plain sentences, each once."""
    found = []
    for line in stderr.splitlines():
        if not line.startswith("WARN:"):
            continue
        text = line.removeprefix("WARN:").strip()
        found.append(next((v for k, v in WARNINGS.items() if k in text), text))
    return list(dict.fromkeys(found))


def build_report_and_warnings(items: Sequence[Mapping[str, Any]], meta: Mapping[str, Any],
                              check_table: pd.DataFrame, workdir: str | Path) -> ReportBuild:
    """Build the .docx in `workdir` (figures are drawn there) and return it with the warnings
    (no logos, equations as plain text because pandoc is not installed, ...)."""
    base = Path(workdir)
    warnings: list[str] = []
    spec = report_spec(items, meta, check_table, base, warnings)
    out = base / DOCX_NAME
    stderr = io.StringIO()
    with contextlib.redirect_stderr(stderr):
        equations = [b["equation"] for b in spec["body"] if "equation" in b]
        omml = uet_builder.latex_to_omml(equations)
        pages = uet_builder.paginate(spec, str(base), omml)
        uet_builder.write_docx(spec, str(base), str(out), omml, pages=pages or {})
    return ReportBuild(out.read_bytes(), warnings + plain_warnings(stderr.getvalue()))


def build_report(items: Sequence[Mapping[str, Any]], meta: Mapping[str, Any], check_table: pd.DataFrame,
                 workdir: str | Path) -> bytes:
    """The bytes of a .docx report in the UET CEP format: cover, acknowledgement, abstract,
    contents, lists of figures and tables, Introduction, one chapter per item, Book Checks and
    References. `meta` holds the cover details and texts; empty fields take the defaults."""
    return build_report_and_warnings(items, meta, check_table, workdir).docx
