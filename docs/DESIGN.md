# BeneSim design system (BeneSim 2.0, P25)

How BeneSim looks, where each part of the look lives, and the rules that keep it working after a Streamlit
upgrade. The look was installed from kit_assets/ui_v2/ in P25 and checked page by page on real screenshots
(docs/UI_REVIEW.md).

## Fonts

- **Inter** for text and **Inter Display** for headings (SIL Open Font License, static/fonts/Inter-LICENSE.txt).
- The app serves the fonts itself: static/fonts/*.woff2 with `[server] enableStaticServing = true` and
  `[[theme.fontFaces]]` in .streamlit/config.toml. No web fonts, CDN files or remote images, so the app works
  offline.
- Page titles 2.1 rem; result cards and tables use tabular numbers.

## Colours

All colour codes live in ui/theme.py (Python) and .streamlit/config.toml (Streamlit theme); the CSS repeats a few.

| Use | Light theme | Dark theme |
|---|---|---|
| Brand teal | #0F766E | #2DD4BF |
| Page background | #FFFFFF | #0B1220 |
| Sidebar (always dark petrol, teal glow) | #0B2530 | #07161D |
| Status: pass, explained, reference, fail | #15803D, #B45309, #1D4ED8, #B91C1C | the same |
| Streams: feed, product 1, 2, 3, extra | #64748B, #0F766E, #D97706, #2563EB, #7C3AED | the same |

Recycle streams are amber and dashed. Section colours of the icon tiles are mid-tone shades (indigo #6366F1,
teal #0D9488, copper #EA580C, blue #3B82F6, violet #8B5CF6) that keep about 3.5:1 or more against both pages.

**Tints for dark mode.** A colour that must work on the light and on the dark page is a transparent tint
(rgba), for example the card top tint `rgba(20, 184, 166, 0.07)`, the chart grid `rgba(100, 116, 139, 0.22)` or
a tile background `rgba(13, 148, 136, 0.16)`. Fixed colours are used only on surfaces that are always dark (the
sidebar and the Home hero). Text keeps a contrast of at least 4.5:1.

## Components (ui/layout.py, ui/charts.py, ui/diagrams.py)

| Component | Function | Key (for the CSS) |
|---|---|---|
| Header band: section label, title with icon, purpose, King and steady-state badges | `page_header` | `page-hero` |
| Settings panel with a faint teal top tint, sections with icons | `settings_panel`, `section` | `card-settings` |
| Result cards: 3 to 5, wrapping row, at least 165 px each, 3 px teal top edge | `kpi_row` | `kpis-...`, `kpis-wide-...` |
| Cards in a narrow panel, at most 2 or 4 to a row | `kpi_grid` | `kpis-grid2-...`, `kpis-grid4-...` |
| Book-check status cards, each with its status colour | `status_cards` | `kpis-status-ROLE` |
| One large answer (goal seek) | `answer_card` | `card-answer` |
| Card with a coloured icon tile, title and one line (as Home's tool cards) | `info_card`, `card_cells` | `card-...`, `tile-SECTION-...` |
| Numbered step | `step_card` | `card-step-N` |
| Empty panel | `empty_state` | - |
| Result tabs as pills | `result_tabs` | (ARIA `role="tab"`) |
| Charts: Inter, title top left with the legend under it, thin axes, outside ticks | `charts.base_layout` | - |
| Chart heights: 420 px, what-if charts 320 px | `charts.chart_height` (in `show_chart`) | - |
| Flowsheet diagram: boxed stream labels beside their arrows, 520 px tall | `diagrams.flowsheet_diagram` | - |

Charts: text labels get a category axis, powers of ten only for tiny or huge numbers, and no axis "hoverformat"
(in this Plotly version it also formats the ticks). Every chart goes through `show_chart`, so it follows the
light and dark theme.

## CSS rules

1. All CSS is in **ui/benesim.css** (loaded by ui/style.py; at most 250 lines) and the animation CSS in
   ui/motion.py. No CSS or HTML in pages.
2. **Never put the character "<" anywhere in the CSS**, not even in a comment: Streamlit's HTML sanitiser then
   silently drops the whole style block. tests/test_design.py and tests/test_ui_v2.py check this.
3. Selectors: `data-testid` attributes, ARIA role and state attributes (`role="tab"`, `aria-selected`) and the
   `st-key-KEY` classes of keyed containers only. Never hashed class names (`st-emotion-cache-...`, `css-...`,
   `e1...`): they change with every Streamlit release.
4. Colours for both themes as rgba tints (see above).

## How to add a page

1. Write app_pages/NAME.py in the order of CLAUDE.md: `page_header`, `settings_panel` (Load book example first,
   then sections Feed, Equipment, Operating conditions, Model), `kpi_row`, `result_tabs`, `page_actions`,
   `status_footer`. Use only ui/layout.py and ui/charts.py; give containers that need a style a key from the
   table above.
2. Register it in ui/registry.py (navigation and Home card).
3. Add its tests (AppTest with the example loaded).
4. Look at it: run tools/ui_screens.py for the page (below) and open the pictures.

## How to look at the pages (tools/ui_screens.py)

A development tool (Playwright in .venv only, not in requirements.txt; it drives the Edge that comes with
Windows). It starts the app headless, opens each page, presses Load book example and saves screenshots in
docs/ui_review/ (ignored by git).

```
.venv/Scripts/python.exe -m pip install playwright          (once)
.venv/Scripts/python.exe tools/ui_screens.py                 all pages at 1366, 1536 and 1920 px, light
.venv/Scripts/python.exe tools/ui_screens.py --dark          dark theme (add --widths 1920)
.venv/Scripts/python.exe tools/ui_screens.py --phone         390 x 844
.venv/Scripts/python.exe tools/ui_screens.py --widths 1366 --height 3200    tall: every chart under the fold
.venv/Scripts/python.exe tools/ui_screens.py --pages flowsheet --select "Template=King Fig. 10.1 (splitters)" --tab Diagram
.venv/Scripts/python.exe tools/ui_screens.py --guide         docs/screenshots/*.png for docs/USER_GUIDE.md
```

After every interface change, run it for the pages you changed and look at the pictures: tests check the code,
only the pictures show what the user sees.
