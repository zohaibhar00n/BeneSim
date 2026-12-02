"""Write the material of docs/DESIGN_STUDY.md: the design grid of the Design study page in both
head modes (CSV, as the page's export), its scatter chart as a PNG (as in the Word report) and the
tables in Markdown, into docs/design_study/.

Run from the project folder:  .venv/Scripts/python.exe tests/make_design_study.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from models import design_study as ds  # noqa: E402
from reports.figures import chart_png  # noqa: E402
from ui.charts import scatter_chart  # noqa: E402

OUT = ROOT / "docs" / "design_study"
TITLES = {"fixed": "fixed head (King, 3.81 m)", "flow": "head from flow (Plitt 1976, kP 1)"}
SHOWN = [ds.N, ds.DU, ds.SUMP, ds.CL, ds.UF_VOL, ds.P80, ds.WATER, ds.Q, ds.HEAD, ds.PLITT_HEAD, ds.MEETS]


def markdown(table: pd.DataFrame) -> str:
    """A table as Markdown with 4 significant figures (whole numbers as they are)."""
    def cell(value: object) -> str:
        if isinstance(value, float):
            return f"{value:.4g}"
        return str(value)
    lines = ["| " + " | ".join(table.columns) + " |", "|" + "---|" * len(table.columns)]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in table.itertuples(index=False)]
    return "\n".join(lines)


def chart(grid: pd.DataFrame, mode: str) -> bytes:
    """The page's scatter chart of one head mode as a PNG."""
    groups = {}
    for name, meets, symbol in (("Meets my limits", ds.YES, "circle"), ("Fails", ds.NO, "x")):
        part = grid[grid[ds.MEETS] == meets]
        if len(part):
            groups[name] = {"x": part[ds.CL], "y": part[ds.P80], "c": part[ds.UF_VOL], "hover": [""] * len(part),
                            "symbol": symbol}
    _, data = scatter_chart(groups, ds.CL, ds.P80, "Underflow (% by volume)",
                            f"Product P80 against circulating load, {TITLES[mode]}")
    return chart_png(data)


def main() -> None:
    """Run the default grid in both head modes and write the CSV files, charts and tables."""
    OUT.mkdir(parents=True, exist_ok=True)
    parts = []
    for mode in ("fixed", "flow"):
        grid = ds.run_grid(head_mode=mode)
        grid.to_csv(OUT / f"grid_{mode}.csv", index=False)
        (OUT / f"scatter_{mode}.png").write_bytes(chart(grid, mode))
        meets = grid[grid[ds.MEETS] == ds.YES][SHOWN[:-1]]
        dilution = grid[(grid[ds.N] == 3) & (grid[ds.DU].round(3) == 76.0)][SHOWN]
        parts += [f"### Points that meet my limits, {TITLES[mode]}\n\n{markdown(meets)}\n",
                  f"### Three cyclones, Du 76 mm, diluting the cyclone feed, {TITLES[mode]}\n\n{markdown(dilution)}\n"]
        print(f"{mode}: {(grid[ds.MEETS] == ds.YES).sum()} of {len(grid)} points meet the default limits")
    (OUT / "tables.md").write_text("\n".join(parts), encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
