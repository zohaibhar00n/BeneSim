"""Design system checks: theme file, logos and the DESIGN RULES of CLAUDE.md."""

import re
import tomllib
from pathlib import Path

from PIL import Image

from ui.theme import COLORS

ROOT = Path(__file__).resolve().parent.parent
PAGE_FILES = [ROOT / "app.py", *sorted((ROOT / "app_pages").glob("*.py"))]


def test_config_parses_and_holds_brand_colour() -> None:
    config = tomllib.loads((ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    assert config["theme"]["light"]["primaryColor"] == "#0F766E"
    assert config["theme"]["light"]["primaryColor"] == COLORS["brand"]
    assert config["theme"]["light"]["sidebar"]["backgroundColor"] == COLORS["sidebar"]
    assert config["theme"]["dark"]["primaryColor"] == COLORS["brand_light"]
    assert config["browser"]["gatherUsageStats"] is False


def test_logos_exist_with_their_sizes() -> None:
    sizes = {"benesim_icon.png": (96, 96), "benesim_logo.png": (440, 96)}
    for name, size in sizes.items():
        path = ROOT / "assets" / name
        assert path.exists(), name
        with Image.open(path) as image:
            assert image.size == size
            assert image.mode == "RGBA" and image.getpixel((0, 0))[3] == 0  # transparent


def test_pages_have_no_hex_colours_or_raw_html() -> None:
    for path in PAGE_FILES:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"#[0-9A-Fa-f]{6}\b", text), f"hex colour in {path.name}"
        assert "unsafe_allow_html" not in text and "st.html" not in text, path.name


def test_no_emojis_and_material_icons_only() -> None:
    for path in [*PAGE_FILES, *sorted((ROOT / "ui").glob("*.py"))]:
        text = path.read_text(encoding="utf-8")
        assert not re.search("[\U0001F300-\U0001FAFF☀-➿]", text), path.name
        for icon in re.findall(r'icon="([^"]+)"', text):
            assert icon.startswith(":material/"), f"{path.name}: {icon}"


def test_css_is_short_and_only_in_style() -> None:
    # P25: the CSS lives in ui/benesim.css (loaded by ui/style.py): at most 250 lines, no "<"
    # (Streamlit then drops the whole style block) and no hashed class names (they change with
    # every Streamlit release).
    css = (ROOT / "ui" / "benesim.css").read_text(encoding="utf-8")
    assert len(css.splitlines()) <= 250
    assert "<" not in css
    assert not re.search(r"st-emotion-cache|\.css-[a-z0-9]+|\.e[0-9][a-z0-9]{4,}", css)
    assert "benesim.css" in (ROOT / "ui" / "style.py").read_text(encoding="utf-8")
    for path in (ROOT / "ui").glob("*.py"):
        if path.name not in ("style.py", "motion.py"):  # P24: motion.py holds the animation CSS
            assert "<style" not in path.read_text(encoding="utf-8"), path.name


def test_plotly_charts_only_in_charts_module() -> None:
    for path in [*PAGE_FILES, *sorted((ROOT / "ui").glob("*.py"))]:
        if path.name != "charts.py":
            assert "st.plotly_chart" not in path.read_text(encoding="utf-8"), path.name
