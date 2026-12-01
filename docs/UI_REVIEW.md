# Interface review (P25, Stage D)

Date: 2026-12-01. Every page in ui/registry.py was opened in a real browser (Microsoft Edge, driven by
tools/ui_screens.py), with its book example loaded (Book checks: Run all checks; Library, Case manager:
Load demo project), and every screenshot was looked at:

- light theme at 1366 x 768, 1536 x 864 and 1920 x 1080, the top of each page;
- light theme at 1366 px in a 3,200 px tall window, so that every chart under the fold was seen;
- dark theme at 1920 x 1080;
- phone at 390 x 844.

The flowsheet diagram and the Sankey of all four templates were also checked at 1366 and 1920 px (Stage B), and
the 12 figures of docs/sample_report.docx were looked at (Stage B). The screenshots are in docs/ui_review/
(not in git; run `tools/ui_screens.py` to make them again).

Checks: **A** nothing cut off or overlapping; **B** every chart drawn (no empty axes); **C** legends clear of
titles; **D** numbers readable; **E** dark mode readable; **F** on a phone nothing covers the page.
PASS = seen and holds; FIXED = seen failing and fixed in Stage D (or in the stage named); NOTE = see below.

| Page | A | B | C | D | E | F |
|---|---|---|---|---|---|---|
| Home | PASS | PASS | PASS | PASS | FIXED 3 | PASS |
| Library | PASS | PASS | PASS | PASS | FIXED 3 | PASS |
| Size analysis | PASS | PASS | PASS | PASS | PASS | PASS |
| Liberation | PASS | PASS | PASS | PASS | PASS | PASS |
| Settling velocity | PASS | PASS | PASS | PASS | PASS | PASS |
| Vibrating screen | PASS | PASS | PASS | PASS | PASS | PASS |
| Hydrocyclone | PASS | PASS | PASS | PASS | PASS | PASS |
| Crushers | PASS | PASS | PASS | PASS | PASS | PASS |
| Grinding mill | PASS | FIXED (B 1) | PASS | PASS | PASS | PASS |
| Flowsheet studio | FIXED (B 3, B 4) | PASS | PASS | FIXED 1 | PASS | PASS |
| Mass balance | PASS | PASS | PASS | PASS | PASS | PASS |
| Sensitivity studio | FIXED (C) | PASS | PASS | PASS | PASS | NOTE a |
| Dense-medium separation | PASS | PASS | PASS | PASS | PASS | PASS |
| Jig stratification | PASS | PASS | PASS | PASS | PASS | PASS |
| Magnetic separation | FIXED 1 | PASS | PASS | FIXED 1 | PASS | PASS |
| Flotation | FIXED 1 | PASS | PASS | PASS | PASS | PASS |
| Bubbles and froth | PASS | PASS | PASS | PASS | PASS | PASS |
| Thickening and filtration | FIXED 1 | PASS | PASS | PASS | PASS | PASS |
| Case manager | PASS | PASS | PASS | PASS | FIXED 3 | PASS |
| Book checks | PASS | PASS | PASS | PASS | PASS | PASS |
| Report | FIXED 2 | n/a | n/a | PASS | FIXED 3 | PASS |
| Help | PASS | n/a | n/a | PASS | FIXED 3 | PASS |

## What was fixed in Stage D

1. **Card values cut off.** Long values ("−33,270,000,000 A²/m³", "8.169 t/(m² d)", "11.28 % metal") ran past
   the card edge at 1366 px. A card's value may now wrap (Streamlit sets `white-space: nowrap` on it), shrinks a
   little in a narrow card (never below 1.3 rem) and, as the last resort, breaks inside a long number; a row with
   a value longer than 16 characters gets wider cards (ui/layout.kpi_row, key "kpis-wide-...").
2. **Disabled primary buttons.** The teal gradient also covered disabled primary buttons, so "Build Word report"
   was unreadable before an item was added; a disabled primary button now shows Streamlit's own disabled look.
3. **Icon tiles in dark mode.** The section colours of the icon tiles (Home tool cards, Help contents, Library
   feed cards, Case manager cards, Report step numbers) were too dark on the dark page; they are now mid-tone
   shades that keep at least about 3.5:1 against both the white and the dark page.

The screenshot tool itself was also fixed: it waits for the page title and for a run that has just started,
moves the mouse away and waits for the toast to close before it takes the picture (a tooltip and the "Book
example loaded" toast covered parts of the first pictures), and it shows the starting animation only once.

## Notes

a. On a 390 px phone the Sensitivity studio's long King badge ("King (2012), the models of the chosen target")
   is shortened with "…" by Streamlit's badge; it shows in full at 1366 px and wider.

The "Steady state" badge is Streamlit's grey badge; on the dark header it looks warm grey, and its text is light
grey and readable.
