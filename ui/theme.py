"""BeneSim colours and font sizes: the only place where colour codes live.

The theme colours repeat .streamlit/config.toml so that charts, logos and exports use
the same values as the app.
"""

COLORS: dict[str, str] = {
    # Brand
    "brand": "#0F766E",
    "brand_light": "#2DD4BF",
    "sidebar": "#0B2530",
    "sidebar_text": "#E2EEF0",
    "text": "#0F172A",
    "surface": "#F1F5F9",
    "border": "#E2E8F0",
    # Page background of the light and dark theme (.streamlit/config.toml backgroundColor)
    "page_light": "#FFFFFF",
    "page_dark": "#0B1220",
    # Streams
    "feed": "#64748B",
    "product1": "#0F766E",
    "product2": "#D97706",
    "product3": "#2563EB",
    "extra": "#7C3AED",
    "recycle": "#D97706",
    "water": "#7DD3FC",  # light blue: water added (Sankey)
    # Check status
    "pass": "#15803D",
    "explained": "#B45309",
    "reference": "#1D4ED8",
    "fail": "#B91C1C",
    # Text
    "muted": "#64748B",
    # Chart grid (slate, mostly transparent so it suits light and dark mode)
    "grid": "rgba(100, 116, 139, 0.22)",
    # Fill of equipment drawings (slate, mostly transparent)
    "equipment": "rgba(100, 116, 139, 0.15)",
    # Fill of a mill charge in drawings (teal, half transparent)
    "charge": "rgba(15, 118, 110, 0.45)",
    # Background of a changed value in a table (amber, mostly transparent)
    "changed": "rgba(217, 119, 6, 0.18)",
}

# Streamlit Markdown colour names for text, as in ":orange[1.57]"; orange is Streamlit's
# amber, used for a value beyond its limit.
TEXT_COLORS: dict[str, str] = {"warning": "orange", "success": "green", "error": "red"}

# Sequential scale of contour maps: one hue (teal), light for low values to dark for high.
CONTOUR_SCALE: tuple[tuple[float, str], ...] = (
    (0.0, "#CCFBF1"), (0.35, "#2DD4BF"), (0.7, "#0F766E"), (1.0, "#134E4A"))

# Colour order for chart series that have no stream role.
SERIES_ORDER: tuple[str, ...] = ("product1", "product2", "product3", "extra", "feed")

# Chart and page font sizes in px.
FONT_SIZES: dict[str, int] = {
    "chart_label": 13,
    "chart_title": 15,
    "hero_title": 52,
    "page_title": 32,
}


def rgba(colour: str, alpha: float) -> str:
    """A "#RRGGBB" colour of this module as CSS rgba() with opacity `alpha` (0-1)."""
    red, green, blue = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
    return f"rgba({red}, {green}, {blue}, {alpha})"
