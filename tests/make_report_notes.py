"""Write the book-checks table of docs/REPORT_NOTES.md from models.checks.run_all() (Prompt 23).

The table sits between the two marker lines BEGIN and END of the notes; the rest of the file is
left as it is. Run it again after a model change, from the project folder:
    .venv/Scripts/python.exe tests/make_report_notes.py
"""

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from models.checks import run_all, status_counts  # noqa: E402
from ui.format import fmt, fmt_sci, unit_symbol  # noqa: E402
from ui.registry import tool_of_check  # noqa: E402

NOTES = ROOT / "docs" / "REPORT_NOTES.md"
BEGIN = "<!-- BEGIN book checks: written by tests/make_report_notes.py -->"
END = "<!-- END book checks -->"
HEADER = ("| ID | Tool | Source | Quantity | Unit | Book | Expected | BeneSim | Status |\n"
          "|---|---|---|---|---|---|---|---|---|")


def cell(text: object) -> str:
    """Table cell text: units with their symbols, no line breaks or pipes."""
    return unit_symbol(str(text)).replace("|", "/").replace("\n", " ")


def number(value: float | None) -> str:
    """A table number: 4 significant figures, powers of ten from a million up."""
    if value is None or pd.isna(value):
        return "none"
    return fmt_sci(value) if abs(value) >= 1e6 else fmt(value)


def table_row(row: pd.Series) -> str:
    """One Markdown table row of a check."""
    values = [row["id"], tool_of_check(row["id"]), row["source"], row["quantity"], row["unit"] or "-",
              number(row["book_value"]), number(row["expected"]), number(row["value"]), row["status"]]
    return "| " + " | ".join(cell(v) for v in values) + " |"


def checks_section(results: pd.DataFrame) -> str:
    """The generated section: counts, the table and the note of every check."""
    counts = "; ".join(f"{status}: {n}" for status, n in status_counts(results).items())
    lines = [BEGIN, f"{len(results)} checks. {counts}.", "", HEADER]
    lines += [table_row(row) for _, row in results.iterrows()]
    lines += ["", "Notes of the checks:", ""]
    lines += [f"- **{row['id']}**: {cell(row['note'])}" for _, row in results.iterrows() if row["note"]]
    return "\n".join(lines + [END])


def with_section(text: str, section: str) -> str:
    """`text` with the part from BEGIN to END replaced by `section`."""
    start, end = text.index(BEGIN), text.index(END) + len(END)
    return text[:start] + section + text[end:]


def main() -> None:
    """Rewrite the checks section of docs/REPORT_NOTES.md."""
    text = NOTES.read_text(encoding="utf-8")
    NOTES.write_text(with_section(text, checks_section(run_all())), encoding="utf-8")


if __name__ == "__main__":
    main()
