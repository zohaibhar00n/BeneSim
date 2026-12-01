"""P25 interface checks: every chart draws, the CSS follows the design rules, the fonts are served.

Copy to tests/test_ui_v2.py. These are interface tests: they never touch an engineering value.
"""

import json
import re
import tomllib
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
PAGES = sorted((ROOT / "app_pages").glob("*.py"))
CSS = ROOT / "ui" / "benesim.css"


def figures_with_example(page: Path) -> list[dict]:
    """Run a page, press "Load book example" if it has one, and return its Plotly figures as dicts."""
    at = AppTest.from_file(str(page), default_timeout=180)
    at.run()
    for button in at.button:
        if button.label == "Load book example":
            button.click()
            at.run()
            break
    assert not at.exception, f"{page.name}: {at.exception}"
    return [json.loads(chart.proto.spec) for chart in at.get("plotly_chart")]


@pytest.mark.parametrize("page", PAGES, ids=[p.stem for p in PAGES])
def test_no_chart_puts_text_labels_on_a_linear_axis(page: Path) -> None:
    """Text labels on an axis forced to "linear" draw nothing (9 blank charts in the review)."""
    for fig in figures_with_example(page):
        layout = fig.get("layout", {})
        title = (layout.get("title") or {}).get("text", "") if isinstance(layout.get("title"), dict) else ""
        for trace in fig.get("data", []):
            for axis in ("x", "y"):
                values = trace.get(axis)
                ref = str(trace.get(f"{axis}axis", axis))
                settings = layout.get(f"{axis}axis{ref[1:]}", {})
                if isinstance(values, list) and any(isinstance(v, str) for v in values):
                    assert settings.get("type") != "linear", f"{page.name}: '{title}' has text on a linear {axis} axis"


def test_axes_have_no_hoverformat() -> None:
    """In this Plotly version an axis hoverformat also formats the ticks ("10.00", "0.000001000")."""
    from ui.charts import base_layout
    layout = base_layout()
    assert "hoverformat" not in layout["xaxis"] and "hoverformat" not in layout["yaxis"]


def test_css_follows_the_design_rules() -> None:
    text = CSS.read_text(encoding="utf-8")
    assert "<" not in text, "a '<' anywhere in the CSS makes Streamlit drop the whole style block"
    assert not re.search(r"st-emotion-cache|\.css-[a-z0-9]+|\.e[0-9][a-z0-9]{4,}", text), "hashed class names break on upgrades"
    assert len(text.splitlines()) <= 250


def test_fonts_are_served_by_the_app() -> None:
    config = tomllib.loads((ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    assert config["server"]["enableStaticServing"] is True
    for face in config["theme"]["fontFaces"]:
        assert face["url"].startswith("app/static/")
        assert (ROOT / face["url"].removeprefix("app/")).exists(), face["url"]
    assert (ROOT / "static" / "fonts" / "Inter-LICENSE.txt").exists()


def test_the_redesign_left_every_book_check_unchanged() -> None:
    """P25 rule 1: the book checks saved before Stage A and after Stage C (id, value, status) are equal."""
    before = pd.read_csv(ROOT / "docs" / "ui_v2_checks_before.csv")
    after = pd.read_csv(ROOT / "docs" / "ui_v2_checks_after.csv")
    assert len(before) == 40
    pd.testing.assert_frame_equal(before, after, check_exact=True)
