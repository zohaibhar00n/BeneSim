"""Draw the BeneSim mark: a hydrocyclone (teal cone under a short cylinder) with three
amber particles. Run once with `.venv/Scripts/python.exe -m ui.logo`; it writes
assets/benesim_icon.png (96 x 96 px) and assets/benesim_logo.png (440 x 96 px)."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.axes import Axes  # noqa: E402
from matplotlib.patches import Circle, FancyBboxPatch, Polygon  # noqa: E402

from ui.about import APP_NAME  # noqa: E402
from ui.theme import COLORS  # noqa: E402

DPI = 96
ASSETS = Path(__file__).resolve().parent.parent / "assets"


def _canvas(width_px: int, height_px: int) -> tuple[plt.Figure, Axes]:
    """A transparent figure whose data units are pixels."""
    fig = plt.figure(figsize=(width_px / DPI, height_px / DPI), dpi=DPI)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, width_px)
    ax.set_ylim(0, height_px)
    ax.set_aspect("equal")
    ax.axis("off")
    return fig, ax


def draw_mark(ax: Axes, x0: float = 0.0) -> None:
    """Draw the hydrocyclone and particles in a 96 x 96 px box starting at x0."""
    teal, light, amber = COLORS["brand"], COLORS["brand_light"], COLORS["product2"]
    edge = {"edgecolor": light, "linewidth": 2.0, "joinstyle": "round"}
    ax.add_patch(Polygon([(x0 + 22, 58), (x0 + 58, 58), (x0 + 43, 12), (x0 + 37, 12)],
                         facecolor=teal, **edge))  # cone
    ax.add_patch(FancyBboxPatch((x0 + 22, 58), 36, 17, boxstyle="round,pad=0,rounding_size=2",
                                facecolor=teal, **edge))  # cylinder
    ax.add_patch(FancyBboxPatch((x0 + 34, 75), 12, 11, boxstyle="round,pad=0,rounding_size=1.5",
                                facecolor=light, edgecolor="none"))  # overflow pipe
    ax.add_patch(FancyBboxPatch((x0 + 8, 64), 14, 8, boxstyle="round,pad=0,rounding_size=1.5",
                                facecolor=light, edgecolor="none"))  # feed inlet
    for cx, cy, r in ((70, 42, 6.0), (80, 29, 4.5), (70, 18, 3.5)):
        ax.add_patch(Circle((x0 + cx, cy), r, facecolor=amber, edgecolor="none"))


def save(fig: plt.Figure, name: str) -> Path:
    """Save a figure as a transparent PNG in assets/ and close it."""
    ASSETS.mkdir(exist_ok=True)
    path = ASSETS / name
    fig.savefig(path, dpi=DPI, transparent=True)
    plt.close(fig)
    return path


def make_logos() -> list[Path]:
    """Write the icon (mark only) and the logo (mark plus the light word BeneSim)."""
    fig, ax = _canvas(96, 96)
    draw_mark(ax)
    icon = save(fig, "benesim_icon.png")
    fig, ax = _canvas(440, 96)
    draw_mark(ax, x0=4)
    ax.text(112, 47, APP_NAME, color=COLORS["sidebar_text"], fontsize=40, fontweight="bold",
            family="sans-serif", va="center", ha="left")
    logo = save(fig, "benesim_logo.png")
    return [icon, logo]


if __name__ == "__main__":
    for written in make_logos():
        print(f"Wrote {written}")
