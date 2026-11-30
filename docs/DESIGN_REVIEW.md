# Design review (P22)

Date: 2026-11-29. Every page was opened in streamlit.testing AppTest with its book example loaded (every tool or
mode of a page with several), and its inputs, cards, tabs, actions, footer and every Plotly chart were read back.
No browser is used in autopilot (AUTOPILOT.md rule 8), so the look at 1366 x 768, at 125 % zoom and in dark mode
was not seen on a screen: please look at it once in the rehearsal (docs/DEMO.md).

Columns: **1** page_header (group, title, purpose, King badge); **2** Load book example first, inputs in named
sections, unit in every number label, help text, min, max and step; **3** 3 to 5 cards with units, book badge after
the example; **4** tabs Charts, Table, Equations, Model notes, Book check; **5** page_actions and status footer;
**6** charts (title, axis titles with units, stream colours, log size axes, legend on top, theme="streamlit");
**7** numbers through ui/format.py, plain errors, no tracebacks; **8** colours from ui/theme.py, no stray HTML, no
emojis; **9** 1366 x 768 and 125 % zoom.

PASS = checked and holds; FIXED = failed and was fixed in P22; NOTE = an agreed exception (see below); n/a = the
item is not part of that kind of page; LOOK = not checked on a screen.

| Page | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|
| Home | NOTE a | n/a | PASS | n/a | n/a | PASS | PASS | PASS | LOOK |
| Library | PASS | NOTE b | PASS | n/a | n/a | PASS | PASS | PASS | LOOK |
| Size analysis | PASS | PASS | FIXED c | PASS | PASS | PASS d | PASS | PASS | LOOK |
| Liberation | PASS | PASS | FIXED c | PASS | PASS | PASS | PASS | PASS | LOOK |
| Settling velocity | PASS | PASS | FIXED c | PASS | PASS | PASS | PASS | PASS | LOOK |
| Vibrating screen | PASS | PASS | FIXED c | PASS | PASS | PASS | PASS | PASS | LOOK |
| Hydrocyclone | PASS | PASS | FIXED c | PASS | PASS | PASS | PASS | PASS | LOOK |
| Crushers | PASS | PASS | FIXED c | PASS | PASS | PASS | PASS | PASS | LOOK |
| Grinding mill | PASS | PASS | FIXED c | PASS | PASS | PASS | PASS | PASS | LOOK |
| Flowsheet studio | PASS | PASS | FIXED c | NOTE e | PASS | FIXED f | PASS | PASS | LOOK |
| Mass balance | PASS | NOTE g | FIXED c | PASS | PASS | NOTE h | PASS | PASS | LOOK |
| Sensitivity studio | PASS | NOTE i | FIXED c | PASS | PASS | PASS | PASS | PASS | LOOK |
| Dense-medium separation | PASS | PASS | FIXED c | PASS | PASS | PASS | FIXED j | PASS | LOOK |
| Jig stratification | PASS | PASS | FIXED c | PASS | PASS | PASS | FIXED j | PASS | LOOK |
| Magnetic separation | PASS | PASS | FIXED c | PASS | PASS | PASS | PASS | PASS | LOOK |
| Flotation | PASS | PASS | FIXED c | PASS | PASS | PASS | PASS | PASS | LOOK |
| Bubbles and froth | PASS | PASS | FIXED c | PASS | PASS | PASS | PASS | PASS | LOOK |
| Thickening and filtration | PASS | PASS | FIXED c | PASS | PASS | PASS | PASS | PASS | LOOK |
| Case manager | PASS | NOTE b | PASS | n/a | n/a | PASS | FIXED k | PASS | LOOK |
| Book checks (new) | PASS | NOTE l | PASS | NOTE l | PASS | PASS | PASS | PASS | LOOK |
| Report | PASS | n/a | PASS | n/a | n/a | n/a | PASS | PASS | LOOK |
| Help | PASS | n/a | n/a | n/a | n/a | n/a | PASS | PASS | LOOK |

Notes:
- a. Home has the hero (logo, name, tagline, Take the tour, main links, Load demo project) instead of page_header,
  as built in P01.
- b. Library and Case manager have no book example; they start with Load demo project.
- c. No tool page showed the book badge after Load book example (ui/layout.book_badge was never called). Fixed:
  ui/layout.example_badge shows it under the cards while the example's values are unchanged, green "Matches King
  Example 10.1 within 1.0 %", amber "Differs from King Example 10.2 by 1.4 %", blue "RG-7.1: Reference value". Tools
  without a book check of their example (WHIMS, batch flotation, cyclone survey, simple cyclone mode) show none.
- d. The residual bars of Size analysis have one bar per sieve (a category axis, in sieve order), not a numeric
  size axis, so there is no log axis to set.
- e. The Flowsheet studio has the plant dashboard of P14 (Overview, Diagram, Sankey, Streams, Water balance,
  Convergence, Equations, Model notes, Book check), with the cards on the Overview tab.
- f. The water-balance bars had no x-axis title; it is now "Plant water". The flowsheet diagrams hide their axes
  on purpose (drawings, like the cyclone and mill drawings).
- g. The cyclone survey mode starts with "Load demo survey": the survey is a demo, not a book example.
- h. The flowsheet drawing with the reconciled flows hides its axes (a drawing).
- i. "Target value" of the goal seek has no fixed min and max: it takes any result of any target (energy, %, t/h,
  um), so no single range suits it; it has a unit, a help text and a step from its size.
- j. One message each formatted a number by hand (the density range of Table 10.6; the sum of the jig feed
  fractions); both now go through ui/format.fmt.
- k. The comparison tables mixed numbers and text in one column, which made Streamlit fall back from Arrow (a
  console warning); the mixed columns are now text from ui/format.fmt_value before display.
- l. The Book checks page is an Evidence page, not a tool page: "Run all checks" takes the place of Load book
  example; its tabs are Table and Charts (no equations or model notes to show).

## Demo readiness

Times in AppTest on this laptop, after Home has loaded the models once (as on the running server); page open plus
Load book example (or Run on the Book checks page):

| Page | Open (s) | Example (s) | Total (s) |
|---|---|---|---|
| Home | 0.38 | - | 0.38 |
| Library | 0.24 | - | 0.24 |
| Size analysis | 0.35 | 0.20 | 0.55 |
| Liberation | 0.27 | 0.09 | 0.36 |
| Settling velocity | 0.31 | 0.13 | 0.44 |
| Vibrating screen | 0.38 | 0.20 | 0.57 |
| Hydrocyclone | 0.40 | 0.22 | 0.61 |
| Crushers | 0.36 | 0.20 | 0.55 |
| Grinding mill | 0.33 | 0.15 | 0.48 |
| Flowsheet studio | 1.09 | 0.57 | 1.66 |
| Mass balance | 0.54 | 0.14 | 0.68 |
| Sensitivity studio | 0.28 | 0.11 | 0.40 |
| Dense-medium separation | 0.42 | 0.26 | 0.68 |
| Jig stratification | 0.37 | 0.17 | 0.54 |
| Magnetic separation | 0.28 | 0.11 | 0.39 |
| Flotation | 0.37 | 0.26 | 0.63 |
| Bubbles and froth | 0.24 | 0.10 | 0.34 (switch to the Froth tool: 1.07 cold, 0.13 cached) |
| Thickening and filtration | 0.37 | 0.19 | 0.56 |
| Case manager | 0.18 | - | 0.18 |
| Book checks (Run all checks) | 0.19 | 0.97 | 1.17 |
| Report | 1.80 | - | 1.80 (the first open imports matplotlib) |
| Help | 0.18 | - | 0.18 |

- Every flowsheet solves in under 5 s: grinding 0.28 s (103 passes), crushing 0.05 s, King Fig. 10.1 0.02 s,
  rougher-scavenger-cleaner flotation 0.04 s; a template switch on the page takes 0.3-0.4 s.
- Fixed: the Flowsheet studio's first open took 2.4 s because it also solved the what-if feed rates (five more
  solutions of the circuit, 1.5-2 s). The what-if now runs on its own "Run what-if" button on the Overview tab.
- Fixed: the Book check tab ran its checks again on every rerun (0.5 s on the Flowsheet studio); the results are
  cached with st.cache_data (ui/layout.check_results).
- Fixed: book tables read from CSV at every rerun are cached with st.cache_data: King Table 10.6 (Dense-medium),
  Example 6.2 (Thickening and filtration), Table 3.1 (Liberation), Table 10.1 (Vibrating screen) and the demo
  survey (Mass balance). The feed editor, Size analysis, Library and Report already cached theirs.
- The Froth tool of Bubbles and froth solves the froth stream function on a grid (about 1 s the first time, then
  cached); the page opens on Bubble rise. Other slow work already runs on a button: the two-way map of the Sensitivity studio and the
  Flowsheet studio's Run.
- Nothing needs the internet: the only http strings in the code are the XML namespaces of the Word file
  (reports/uet_builder.py); no web fonts (theme font "sans-serif"), no remote images (logos from assets/), no CDN;
  Plotly, the flow canvas and the equations come with the installed packages. Usage statistics are off
  (.streamlit/config.toml). The Wi-Fi-off test is for the rehearsal (docs/DEMO.md).
- Reset all (sidebar footer of app.py) and Load demo project (Project popover in the sidebar) are on every page;
  tests/test_app_smoke.py::test_demo_project_and_reset_from_every_page loads the demo project and opens the Reset
  all dialog from each of the 22 pages.

## Motion review (P24)

Date: 2026-11-30. Every page was opened in AppTest inside the app with **Animations** on and off
(tests/test_motion.py, 44 runs). The seven pages with an animated chart were also opened with their book example
loaded, on and off. The result cards are identical both ways; with Animations on there is exactly one more chart,
and with it off the page is the one from before P24. No browser is used in autopilot (AUTOPILOT.md rule 8), so the
motion itself, the 1366 x 768 window and 125 % zoom were not seen on a screen. Please watch them once in the
rehearsal (docs/DEMO.md, step 7 of the preparation).

What could look worse with motion, and what was done about it:

| Risk | Fix |
|---|---|
| Streamlit's HTML sanitizer drops `<svg>` from st.html, so an inline SVG intro would show nothing | The intro is one style-only st.html block; the SVG is a base64 data URI inside the CSS (still offline, no file) |
| An overlay inside the page would take a row of space and would move with the page's 8 px entrance (a moving element becomes the frame of a fixed one) | The overlay is drawn as `::before`/`::after` of `[data-testid="stApp"]`, outside the page block; style-only st.html takes no space |
| On a 1366 x 768 projector at 125 % zoom the window is about 1093 x 614 px | The intro picture is sized `min(92vw, 640px, 100vh)` wide (at most 560 px tall); the text is part of the picture, so it scales with it |
| A replay after the intro was already shown would not restart CSS animations | Every replay gets new keyframe names and a new picture (`benesim-intro-out-<n>`) |
| Cards flickering on every input change | The card entrance keyframes are named after the page, so they play when a page opens, not on each rerun |
| Endless motion on Home | The logo floats two times (6 s) and stops; nothing uses `infinite` (a test checks this) |
| Hydrocyclone example: 2 of 8 evenly spaced spigots (0.1 and 0.23 Do) have no Plitt answer, so the animation had 6 frames | The 8 spigots are spread over the what-if spigots that have an answer (0.05472 to 0.1490 m for Example 10.2) |
| Jig (8 stratified beds, about 0.56 s the first time) and flowsheet replay (40 diagram frames, about 0.2 s) would slow the page | Both run on a toggle (**Animate α from poor to sharp stratification**, **Replay convergence**), so opening the page costs nothing extra |
| Animated charts jumping as frames change | Fixed axis ranges for every frame (from all frames, or 0-100 % and 0-1 where the quantity is bounded) |
| A check mark left over from another page | The confirmation is kept for the page that pressed the button and removed the first time it is shown |

Time added by the animations (AppTest, quickest of two reruns with the example loaded, animations on minus off;
the test allows 0.3 s): Settling 0.06 s, Hydrocyclone 0.06 s, Grinding mill 0.08 s, Flotation 0.03 s,
Jig 0.00 s (toggle off), Dense-medium 0.06 s, Flowsheet studio 0.00 s (toggle off). With its toggle on, the jig
animation adds about 0.6 s the first time for a set of components (8 stratified beds, then cached) and the
flowsheet replay about 0.2 s.
