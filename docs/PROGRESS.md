# BeneSim progress

| Prompt | Status | Date | Tests | Built |
|---|---|---|---|---|
| P00 | done | 2026-11-17 | - | Setup: Python 3.14, Git, packages in .venv |
| P01 | done | 2026-11-17 | 47 passed | Project rules (CLAUDE.md), design system (ui/), logos, app shell with Home and Help, book-check registry |
| P02 | done | 2026-11-18 | 122 passed | Size grid and distribution fits (models/sizes.py), Stream (models/stream.py), King Table 2.1 data, feed editor (ui/inputs.py), Size analysis page, check T-2.1 |
| P03 | done | 2026-11-18 | 166 passed | Settling velocity models (models/settling.py: drag curves, Karamanev, Eq. 4.94, Concha-Almendra, Stokes, Concha-Barrientos), Settling velocity page, checks EX-4.1, EX-4.1b, EX-4.2, EX-4.3, EX-4.4 |
| P04 | done | 2026-11-18 | 225 passed | Karra vibrating screen model (models/screen.py), metric/imperial units (models/units.py), King Table 10.1 data and book feed, Vibrating screen page with imperial switch, check EX-10.1 |
| P05 | done | 2026-11-18 | 287 passed | Partition curves and the Plitt hydrocyclone (models/cyclone.py), King Fig. 10.8 data and book feed, cyclone drawing to scale (ui/diagrams.py), Hydrocyclone page (Plitt and simple modes), checks EX-4.5 and EX-10.2 |
| P06 | done | 2026-11-18 | 365 passed | Breakage function and matrix (models/breakage.py), jaw/gyratory and cone crusher models (models/crusher.py), King Table 5.3 data, passing_at in models/sizes.py, example feeds in the feed editor, Crushers page, checks EX-5.2, RG-5.1 and RG-5.2 |
| P07 | done | 2026-11-18 | 448 passed | Mill power: critical speed, simple model (Eq. 5.65, King Fig. 5.24 data) and Morrell model (models/mill.py), energy laws and Bond's law, ball-mill product (perfectly mixed mills, Herbst-Fuerstenau rates, unconfirmed), schematic mill section (ui/diagrams.py), Grinding mill page with three tools, checks T-10.3, RG-6.1 and RG-6.2 |
| P08 | done | 2026-11-20 | 500 passed | Flowsheet engine (models/flowsheet.py: sequential modular method, smallest tear set, direct substitution with damping, plant balance), splitter and sump, grinding and crushing circuit templates (models/templates.py), flowsheet diagram (ui/diagrams.py), Flowsheet studio page, checks FIG-10.1, RG-7.1 and RG-7.2; Gate A (docs/GATE_A.md) |
| P09 | done | 2026-11-20 | 581 passed | Washability and dense-medium partition curves (models/dense_medium.py: composite washability, cumulative floats and sinks, King Table 7.1 forms 1-9, short circuits Eq. 7.6, Gottfried-Jacobsen cut point by size Eq. 7.53-7.54, organic efficiency), King Tables 10.6 and 7.5 data, Dense-medium separation page, checks T-10.6 and RG-8.1 |
| P10 | done | 2026-11-20 | 614 passed | Flotation (models/flotation.py: batch test fit Eq. 9.113-9.114, perfectly mixed cell Eq. 9.125 with the residence time from the tailing flow Eq. 9.122-9.124 and water Eq. 9.129-9.131, bank of cells, size factor Eq. 9.126 and 9.128), Flotation page (batch test and bank of cells), check RG-9.1 |
| P11 | done | 2026-11-21 | 654 passed | Thickening and filtration (models/dewatering.py: Richardson-Zaki Eq. 6.16 and extended Wilhelm-Naide Eq. 6.19 settling, batch flux Eq. 6.1, maximum feed flux Eq. 6.21-6.25, rating and design Eq. 6.27-6.29, underflow % solids, filter test Eq. 6.55-6.57, rotary drum Eq. 6.58), King Example 6.2 data, Thickening and filtration page, checks RG-10.1, EX-6.2a and EX-6.2b; Gate B (docs/GATE_B.md) |
| P12 | done | 2026-11-21 | 676 passed | Report generator in the UET CEP format: report figures redrawn with matplotlib (reports/figures.py), the kit's uet_builder (reports/uet_builder.py), Word report (reports/word_report.py: cover, acknowledgement, abstract from facts, contents, a chapter per item, Book Checks, References), report workbook (reports/excel_report.py, ui/export styling moved there), purpose and King numbers stored in report items, Report page |
| P13 | done | 2026-11-21 | 716 passed | Flowsheet builder: unit library (models/unit_library.py: splitter, sump, Karra screen, Plitt and simple hydrocyclones, jaw and cone crushers, ball mill, dense-medium separator, flotation bank, thickener, separator by type, pass-through), builder specs with plain-word checks, JSON save and open and automatic layout (models/builder.py), templates King Fig. 10.1 (splitters) and rougher-scavenger-cleaner flotation, recycles routed underneath in the diagram, Builder tab on the Flowsheet studio page, check RG-7.3 |
| P14 | done | 2026-11-21 | 745 passed | Plant dashboard: models/plant.py (stream summary, unit power, plant KPIs with specific energy, grade and recovery, water balance, Sankey flows), unit symbols and click-to-inspect markers in the flowsheet diagram, shared results area of the Flowsheet studio (ui/plant_results.py: Overview, Diagram with stream inspector, Sankey, Streams, Water balance, Convergence), drag-and-drop Canvas view in the Builder tab (streamlit-flow-component, ui/flowsheet_canvas.py) |
| P15 | done | 2026-11-27 | 772 passed | Mass balancing and calibration: models/massbal.py (least-squares flow reconciliation with the chi-square test, incidence matrix of any flowsheet, two-product formula, node balance with adjusted values), models/calibrate.py (cyclone survey -> size balance, partition curve fit, water balance, Plitt kS, kD and kL), demo survey data, Mass balance page (three modes), Calibrated from survey on the Hydrocyclone page and in the grinding circuit, checks MB-1, MB-2 and CAL-1 |
| P16 | done | 2026-11-28 | 821 passed | Project files, library and case manager: Stream.to_dict and from_dict, models/project.py (the .benesim JSON document with a warning for newer files and plain errors for broken ones, JSON-safe page settings, feed CSV import and export, minerals table data/minerals.csv), Project popover in the sidebar (ui/project.py: name, New, Open, Save, Load demo project), feed library listed by the feed editor and the builder, project flowsheets in the builder, demo project (tests/make_demo_project.py -> data/demo_project.benesim) with a Home button, Library page (Feeds, Minerals), Case manager page (ui/cases.py: case table, inputs and results side by side, overlay charts, rename, delete, Excel, Add comparison to report) |
| P17 | done | 2026-11-28 | 884 passed | Sensitivity studio: models/sensitivity.py (one-way sweep, two-way grid, tornado sorted by swing, goal seek with brentq; a run that raises ValueError is "no result": NaN, a gap and a note), models/sensitivity_targets.py (registry of 30 targets: 13 tool models with their book examples, every unit of the unit library with a chosen feed, every template; any builder or project flowsheet), contour and tornado charts (ui/charts.py, redrawn in reports/figures.py), Sensitivity studio page (Plant, tune) with One-way sweep, Two-way map (progress and time left), Tornado and Goal seek, check SENS-1; Gate C (docs/GATE_C.md) |
| P18 | done | 2026-11-29 | 928 passed | Liberation: models/liberation.py (beta liberation distribution Eq. 3.1-3.11 with 12 grade classes, mean grade from the class midpoints Eq. 3.12 and by Simpson's rule Eq. 3.13; Andrews-Mika boundaries Eq. 3.32-3.36 and progeny grade distribution Eq. 3.37-3.41 in the default and the Example 3.2 a, b form; grade-class particle types and liberated feed), King Table 3.1 data, Liberation page (Particles, grain) with Liberation spectrum and Andrews-Mika diagram, Use as feed and the Liberated feed choice of the flowsheet builder, checks EX-3.1 and EX-3.2 |
| P19 | done | 2026-11-29 | 958 passed | Magnetic separation: models/magnetic.py (κ = ρχ Eq. 8.25, magnetic volume Eq. 8.26 and the composite rule Eq. 8.29, F = Vm fm Eq. 8.27-8.28, field near a saturated wire of Example 8.1, magnetic circuit Eq. 8.30-8.34, Hopstock drum Eq. 8.42-8.49 with critical speed, detachment angle and the magnetics/middlings/tailing rule, WHIMS of Dobby and Finch Eq. 8.51-8.53, particle types by chi or grade), magnetic drum unit in the unit library and the Sensitivity studio, shaded chart zones, Magnetic separation page (Separation, join) with Force on a particle, Magnetic circuit, Drum separator and WHIMS, checks EX-8.1, EX-8.2 and RG-12.1 |
| P20 | done | 2026-11-29 | 992 passed | Jig stratification: models/jig.py (two components Eq. 7.32-7.34, many components by iteration Eq. 7.24-7.27 and 7.41-7.42 from the perfectly stratified bed with damping 1/2 to 1e-10, continuous jig with v(h) = κh + (1 − κ)h² Eq. 7.43-7.48, split with a mixed zone Eq. 7.49-7.51, 2001 points and Simpson's rule, mass-to-volume fractions), jig unit (light, heavy) in the unit library and the Sensitivity studio, Jig stratification page (Separation, stacks) with components table, bed profile, mean density, recoveries and what-if against cut height, check RG-13.1 |
| P21 | done | 2026-11-29 | 1036 passed | Bubbles and froth: models/bubbles.py (bubble rise Eq. 9.50-9.59 with the ratio Dbe/Dbh damped by half to 1e-10, bubble load, collision Eq. 9.8, 9.14 and 9.25-9.26, sliding time Eq. 9.27-9.28, gamma-distributed induction times Eq. 9.36-9.40, attachment Eq. 9.44, detachment Eq. 9.65, rate constant Eq. 9.33-9.34), models/froth.py (stream function of the froth by finite differences Eq. 9.66-9.71, weir streamlines traced with solve_ivp Eq. 9.87-9.88, transmission and lamellar water, first terms of Eq. 9.108-9.109), Bubbles and froth page (Separation, bubble_chart) with Bubble rise, Collision and attachment and Froth, "Use this gamma in Flotation" read by the Flotation page and new flotation banks of the builder, named marker on contour charts, checks EX-9.1a, EX-9.1b, EX-9.2, EX-9.3 and RG-14.1 |
| P22 | done | 2026-11-29 | 1110 passed | Book checks page (Evidence, verified: Run all checks in st.status, cards, filters by tool and status, table with coloured status words, the note of a chosen row, donut, Excel with the notes), check IDs per page in ui/registry.py, equations counted from docstrings, Take the tour on Home, Corrections to the printed book in Help, design review of every page (docs/DESIGN_REVIEW.md: book badge after Load book example on every tool, chart and format fixes), demo readiness (cached book checks and CSV tables, Flowsheet what-if on its own button, timings), docs/DEMO.md, open questions in docs/QUESTIONS.md |
| P23 | done | 2026-11-30 | 1111 passed | Hand-in: docs/USER_GUIDE.md (start, page layout, every tool with an example and its number, Flowsheet studio, mass balance, projects, library, cases, sensitivity, report, book checks, troubleshooting, limits, 24 screenshots to take), docs/REPORT_NOTES.md (to rewrite in your own words; checks table written by tests/make_report_notes.py from checks.run_all()), docs/sample_report.docx (built by tests/make_sample_report.py through the app), final README.md, docs/DEPLOY.md, cover logos renamed to assets/uet_logo.png and dept_logo.png, every package pinned in requirements.txt, clean-install test (1111 passed), tag v1.0, ../BeneSim_hand_in.zip |
| P24 | done | 2026-11-30 | 1192 passed | Animations: ui/motion.py (starting animation as one style-only st.html block: full-screen overlay in the sidebar colour with a teal glow, inline SVG hydrocyclone that draws itself, 24 particles (coarse amber out of the spigot, fine teal out of the vortex finder), title lines, progress line, fade-out at 2.8-3.3 s, Skip by a click, once per session, Replay intro; interface motion: page entrance, staggered result cards with hover lift, floating Home logo, tool-card hover, badge pop, button press, check mark after Add to report and Save case), sidebar toggle Animations (on by default) and prefers-reduced-motion switch everything off; animated Plotly charts in ui/charts.py (settling race, hydrocyclone spigots, mill power, flotation cells, jig alpha, dense-medium cut density) and the Flowsheet studio's Replay convergence (ui/diagrams.py, FlowsheetResult.pass_flows, models/plant.convergence_frames); tests/test_motion.py |
| P25 | done | 2026-12-01 | 1229 passed | BeneSim 2.0 interface: the kit's design layer merged by hand after P24 (Inter fonts served from static/fonts, ui/benesim.css, header band, wrapping result cards, Home hero with share bar), interface fixes (mill filling what-if without gaps, closed balance error, boxed flowsheet labels with leader lines, fixed Sankey layout, kpi_grid wrap, Karra A in its own card, report legends under the plot, the book-check reading of Home everywhere), page polish (chart heights, Book checks status cards and pills, Report in three steps, Library, Case manager and Help card grids, answer card, empty states, sparklines), every page looked at on screenshots at 1366, 1536 and 1920 px, dark and phone (docs/UI_REVIEW.md, tools/ui_screens.py), docs/DESIGN.md, book checks byte-identical before and after (docs/ui_v2_checks_*.csv), version 1.1, tag v1.1 |
| P26 | done | 2026-12-02 | 1280 passed | Engineering fixes from the review: physical validity checks (models/validity.py: underflow 55 % warning and 64 % error by volume, circulating load 400 %, Plitt head 25 %, each with its basis; shown on the Hydrocyclone page, in the Flowsheet studio and in the Word report; Validity limits expander; Solids (% by volume) column), uncertainty of reconciled flows (covariance, +- 1 sd, 95 % interval), Plitt (1976) pressure equation and cyclone_plitt_flow (head from the flow, kP, calibration from a measured head; Hydrocyclone page and grinding template switch), Design study page (Plant: 80 points x 2 head modes equal the independent reference grid, scatter chart, export, docs/DESIGN_STUDY.md), sensitivity metrics, Load my lab data (data/own), the 19 Reference checks listed for you, docs/AI_USE.md, Help credit line, tools/make_handin.py (hand-in zip with development/, 1280 tests passed in the unzipped copy), docs/VIVA.md, docs/P26_FOR_ME.md; 40 book checks byte-identical before and after; version 1.2, tag v1.2 |
| U4 | done | 2026-12-02 | 1280 passed | Release of v1.1 (BeneSim 2.0 interface) and v1.2 (engineering fixes) for Streamlit Community Cloud: checks before publishing (tests, requirements.txt against the imports, static fonts in git, no file over 10 MB, no secrets), .vscode/settings.json out of git and .vscode/ in .gitignore, docs/RELEASES.md, docs/U4_RESULT.md with what to do next, release commit, then git push origin main and --tags (v1.0, v1.1, v1.2); the push result is docs/done/U4.done (pushed) or docs/done/U4.blocked (not pushed) |
| P27 | done | 2026-12-20 | 1301 passed | Spiral concentrator and shaking table (models/gravity.py: King's partition method, Table 7.1 curve forms, imperfection Eq. 7.8, short circuits Eq. 7.6, cut density by size Eq. 7.53-7.54 with the Table 7.5 shaking-table constants, concentrate at a chosen % solids) in the unit library and the Sensitivity studio; the test count includes P28, run together |
| P28 | done | 2026-12-20 | 1301 passed | Mineral tracking (models/mineral_tracking.py: each chosen mineral's flow, grade in % or g/t and recovery in every stream, mass pull, and each mineral's balance around every unit) in the Streams tab of the Flowsheet studio, with the Excel sheets Minerals and Mineral balance |
| P29 | done | 2026-12-21 | 1342 passed | Mineral feed (models/mineral_feed.py, ui/mineral_feed.py): a feed of several minerals with densities, assays and shares in %, g/t or from the XRF, the same in every size class or by size from a Task 6 sink-float table; the Attock placer sand data in data/attock (instructor's sieve analysis and XRF, minerals with sources, blank Task 6 form); a builder feed source "Mineral feed (Attock data)"; the test count includes P30 and P31, run together |
| P30 | done | 2026-12-21 | 1342 passed | Attock placer template (models/templates.py): wet scalping screen, desliming cyclone, sump, rougher and cleaner spirals, LIMS drum and shaking table on the Attock feed, drawn in a U; cards with Au grade and recovery, magnetite, monazite and gold tracked; every unit setting is a design choice or placeholder (docs/QUESTIONS.md 327-331) |
| P31 | done | 2026-12-21 | 1342 passed | Compare with MODSIM (models/modsim_compare.py, app_pages/modsim_compare.py, Evidence): a template solved by BeneSim beside MODSIM's stream table (CSV with BeneSim's column names, blank form to download), streams matched by name and editable, differences in units and %, parity and difference charts, report and Excel; docs/MODSIM_MAPPING.md lists every input to set the same in MODSIM |

Last test run (P31): `1342 passed`

## How to open the app
Double-click `run_app.bat` in the BeneSim folder, or type in a terminal in this folder:
`.venv/Scripts/python.exe -m streamlit run app.py`. The browser opens at
http://localhost:8501. Stop the app with Ctrl+C in the terminal.

## Open points
- P01: fill in the supervisor's name in `ui/about.py` (SUPERVISOR).
- P01: check the King citation in `ui/about.py` against your copy (docs/QUESTIONS.md, item 12).
- P01: the app starts in the computer's light/dark setting; switch in the menu (top right)
  > Settings (docs/QUESTIONS.md, item 1).
- P02: check T-2.1 has no book value (the book prints the data only), so it shows as
  "Reference", not "Pass". Since P03, Home counts 3 of 6 checks passed (plus 2 explained
  and 1 reference).
- P02: the feed editor adds a top mesh at 100 % passing when the coarsest sieve passes less
  (docs/QUESTIONS.md, item 16). Please confirm this suits you.
- P02: the T-2.1 book page number is not in the prompt (docs/QUESTIONS.md, item 22).
- P03: the flow-regime card calls Rep above 1,000 "Newton"; the prompt gives no Newton
  boundary, so please confirm King's value (docs/QUESTIONS.md, item 29).
- P03: Load book example uses the default Karamanev form (6.961 mm/s); the book's as-printed
  7.89 mm/s is in the bar chart and in check EX-4.1 (docs/QUESTIONS.md, item 30).
- P03: checks EX-4.1b and EX-4.4 show "Differs, explained": the Archimedes number in
  Eq. 4.93, and the book's slip in Example 4.4 (8.57 printed, 8.69 from its own VT*).
- P04: Example 10.1 uses a width of 0.8 ft (the simulator form, Fig. 10.5); the book's text
  says 0.88 ft. 0.8 ft reproduces the book's result (check EX-10.1, Pass at 31.17 short t/h);
  0.88 ft gives 30.61 short t/h and AUF 1.438.
- P04: the input ranges of the screen page and the other unattended choices are in
  docs/QUESTIONS.md, items 40-52. Please check the ranges suit your cases.
- P02/P05: Home now counts 5 of 9 checks passed (plus 3 explained and 1 reference).
- P05: the book shortens three constants of the partition curves (0.693 = ln 2,
  1.572 = 1.5725, 2.1972 = 2 ln 3); BeneSim uses the full values, which the prompt's tests
  need (docs/QUESTIONS.md, item 53). Please confirm.
- P05: Example 10.2 assumes an ore density of 3,500 kg/m³ (the book gives none). BeneSim's
  underflow is 258.5 t/h at 83.2 % solids against the book's 254.8 t/h at 82.9 % (1.4 %),
  so check EX-10.2 shows "Differs, explained".
- P05: in simple mode every particle type splits alike and the water splits like the
  bypass; the simple mode starts on the curve Plitt gives for Example 10.2. The drawing's
  cylinder and vortex-finder lengths are drawing choices (docs/QUESTIONS.md, items 53-66).

- P06: the jaw example uses a feed chosen for this project (Gates-Gaudin-Schuhmann, 400 mm top
  size, slope 1, median 200 mm), as the prompt gives no jaw feed (docs/QUESTIONS.md, item 67).
  Please confirm or give a feed you prefer.
- P06: King's capacity Tables 5.4-5.7 are not typed in; the page takes an optional rated
  capacity and warns when the feed rate exceeds it.
- P06: Home now counts 6 of 12 checks passed (plus 3 explained and 3 reference: T-2.1, RG-5.1,
  RG-5.2). The other unattended choices are in docs/QUESTIONS.md, items 67-78.
- P07: the ball-mill product model is UNCONFIRMED: King's pages 202-252 are missing from our
  PDF, so it rests on the prompt's mass balance and the Herbst-Fuerstenau rates (RG-6.1,
  P80 386.7 µm, is a reference value). Please check it against the book when you can.
- P07: check T-10.3 shows "Differs, explained": the Morrell model gives 657.5 kW net for the
  Table 10.3 mill with an assumed speed (70 % of critical) and slurry (φv 0.45, ore 3,500
  kg/m³); the book gives 616 kW (Fig. 10.12) and 560 kW (Table 10.3).
- P07: the Bond tool's example is the prompt's test case (Wi 12 kWh/t), because the book's mill
  has no work index; a work index per short ton is converted with 1.1023. The other unattended
  choices are in docs/QUESTIONS.md, items 79-96. Home now counts 6 of 15 checks passed (plus 4
  explained and 5 reference).
- P08: the plant balance by size counts the size change of mills and crushers (their products
  minus their feed), so both closed circuits balance below 1e-9 (docs/QUESTIONS.md, item 98).
- P08: the grinding circuit's fresh feed (163.2 t/h at 80 % solids, its size distribution) is an
  assumption, not from the book; the page says so. RG-7.1 (238.4 %) and RG-7.2 (89.4 %) are
  reference values; King Example 10.4 reports about 160 t/h of overflow and 294.5 t/h of underflow
  for the real plant. Home now counts 7 of 18 checks passed (plus 4 explained and 7 reference).
- P08: the other unattended choices (Run button, recycle colours, diagram layout, input ranges)
  are in docs/QUESTIONS.md, items 97-105.
- P09: King Table 7.1 prints 0.693 in forms 5 and 6; BeneSim uses ln 2 so every form cuts at
  Rc = 0.5 (docs/QUESTIONS.md, item 106). The names of the nine curve forms are BeneSim's; please
  check them against the book (item 107).
- P09: T-10.6 (78.04 % floats at 1.40, 4.64 % ash) and RG-8.1 (83.04 % clean coal at 5.53 % ash)
  are reference values. Home now counts 7 of 20 checks passed (plus 4 explained and 9 reference).
  The other unattended choices are in docs/QUESTIONS.md, items 108-115.
- P10: the rate constants of the flotation example are illustrative, not from the book; RG-9.1
  (89.90 % Cu recovery, 11.28 % Cu) is a reference value. Home now counts 7 of 21 checks passed (plus
  4 explained and 10 reference).
- P10: three size-factor values differ from the prompt in the 4th decimal (0.7755 against 0.7757 at
  10 µm), and the batch data rounded to 5 decimals fit back within 1e-5, not 1e-6 (data made exactly
  fit within 1e-6). The other unattended choices are in docs/QUESTIONS.md, items 116-124.
- P11: RG-10.1 (fmax 0.09455 kg/(m² s) = 8.169 t/(m² day) for the gold ore) is a reference value;
  EX-6.2a passes (slope 26109 against the book's 2.54e4, within 3 %); EX-6.2b shows "Differs, explained":
  BeneSim's α is 1.671e10 m/kg, the book's 1.02e11 multiplies by the area instead of the area squared.
  Home now counts 8 of 24 checks passed (plus 5 explained and 11 reference).
- P11: coal refuse 2 has no test value (CI 30.09 kg/m³, fmax 0.02125 kg/(m² s)); please check it against
  King Fig. 6.5. A design target below the underflow at fmax is an error (598.8 kg/m³ for the gold ore).
  The other unattended choices are in docs/QUESTIONS.md, items 125-133.
- P12: the default cover logos are assets/uet_logo.png and assets/dept_logo.png, which do not exist yet: copy the
  two logos there, or upload them (or an earlier report) on the Report page. Without them the report warns "no logos".
- P12: Pandoc is installed here, so equations become Word equations; LibreOffice is not, so the contents show page
  00 until Word updates the fields (click Yes when Word asks). The Word Results section has the results table and
  the figures; the other stored tables go to the Excel workbook. The other choices are in docs/QUESTIONS.md,
  items 134-143.

- P13: the unit library is models/unit_library.py, not models/units.py (that file holds the unit conversions;
  docs/QUESTIONS.md, item 144). The flotation template gives each rate class its own particle type so the recycles keep
  their rate classes; this gives the prompt's 89.98 % (item 145). It settles in 12 passes, not 11 (item 147).
- P13: RG-7.3 (89.98 % Cu recovery, rate constants illustrative) is a reference value. The library defaults the prompt does
  not give (thickener 50 % solids, separator 0.5, sump 60 %) are in item 151; the other choices are in items 144-156.
- P13: two new logo files are in assets/ ("uet logo.png" and 1000292132.png); the report still looks for
  assets/uet_logo.png and assets/dept_logo.png, so rename them to those names if they are the cover logos.
- P14: the Overview cards changed (specific energy in, Passes to the footer); the page tests follow the new layout and
  still check every number (docs/QUESTIONS.md, item 158). The Canvas view was tested without a browser only: please
  try dragging a unit and drawing a connection once (item 164).
- P15: the prompt's "largest adjustment 0.428 % points" is the change of a class fraction, not of the % passing
  (docs/QUESTIONS.md, item 166). Adjusted product fractions may be slightly negative, which is why c goes above 1
  in one demo class (item 167). Default sigma for a 0 t/h stream is 0.01 t/h (item 171); the cyclone results use
  two rows of cards (item 172). MB-1, MB-2 and CAL-1 are reference values. The other choices are in items 166-175.
- P16: the Project popover sits right under the navigation links (Streamlit keeps the navigation at the top of the
  sidebar; docs/QUESTIONS.md, item 176). Buttons, uploaders and edited data-editor tables are not saved in a project
  file, and a page's inputs are saved only if they are in the session (item 177). The demo feeds are called "Demo:
  King Table 2.1" and "Demo: King Fig. 10.8" (item 179). To rebuild the demo project after a model change, run
  `.venv/Scripts/python.exe tests/make_demo_project.py` (about a minute). The other choices are in items 176-183.
- P17: the prompt calls the unit library models/units.py; it is models/unit_library.py (docs/QUESTIONS.md, item
  184). Please check the chosen feed of each unit (item 185), the coal feed of the dense-medium unit (item 186) and
  the input limits chosen for the thickener, the drum filter and the feed rates (item 187). SENS-1 is a reference
  value. A flowsheet point is a full plant solution (about 1 s for the grinding circuit), so a 7 x 7 map takes about
  a minute. The other choices are in items 188-194.
- P18: Simpson's rule takes P(1) = 1 - L1 from Eq. 3.9, which gives the book's 0.281 (docs/QUESTIONS.md, item
  195). In the default a, b form the Example 3.2 parent has no valid distribution below about 10 um (gM above 1),
  so the page shows a plain error there, as the prompt asks. Please check the starting mineral and gangue
  densities (galena 7.5 and 2.65 t/m3, item 200). EX-3.1 and EX-3.2 pass. The other choices are in items 195-203.
- P19: the unit library file is models/unit_library.py, not models/units.py (docs/QUESTIONS.md, item 204). kappa_p
  of Eq. 8.29 is taken as the sum of v_i kappa_i, which gives the prompt's 0.02941 (item 205); g = 9.81 m/s2 (item
  206). At 30 rev/min the full-precision angle is 39.286°, shown as 39.29°; the prompt prints 39.28°, which its own
  rounded Vm/vp 0.02941 gives (item 207) - please confirm. The capacity inputs (1600 kg/m3, 10 mm) and the drum feed
  (Table 3.1 grades as magnetite) are assumed (items 212-213); the WHIMS takes ML as an input because the prompt
  gives no formula for ML (item 214). EX-8.1 and EX-8.2 pass; RG-12.1 is a reference value.
- P20: the jig unit is in models/unit_library.py, not models/units.py (docs/QUESTIONS.md, item 217). "No velocity
  profile" is read as v = 1 (a batch jig), which gives the prompt's Fig. 7.7 split (item 218); in the continuous
  jig v(h) weights the scaling and split integrals, not the exponent (item 219) - both reproduce every number of the
  prompt. kappa is limited to 0-1 and delta to 0-0.5 (items 218, 220). RG-13.1 is a reference value. The other
  choices are in items 220-222.
- P21: the three tools are a Tool control, as the result tabs are fixed by the page rules (docs/QUESTIONS.md, item
  223). EX-9.1a and EX-9.3 pass; EX-9.1b (book 0.132 m/s, the book stops after one step) and EX-9.2 (book 0.016 m/s,
  CD without its factor 0.28) differ, explained; RG-14.1 is a reference value. Example 9.2 is the 0.5 mm bubble with
  5 particles typed in (item 225); dp,max 200 um for the detachment switch is assumed. The Plateau-border drainage
  terms (Eq. 9.91-9.107) are not built. The other choices are in items 224-229.
- P22: all 40 book checks are registered (14 Pass, 7 Differs explained, 19 Reference, 0 Fail); none of the prompt
  is missing. Every tool page now shows the book badge after Load book example; the Flowsheet studio's what-if runs
  on its own "Run what-if" button (docs/QUESTIONS.md, items 233-234). The look at 1366 x 768, 125 % zoom and dark
  mode and the Wi-Fi-off test were not seen on a screen: please check them in the rehearsal (docs/DEMO.md). Every
  open question of all prompts is listed at the end of docs/QUESTIONS.md.

- P23: the hand-in is ready: tag v1.0 and ../BeneSim_hand_in.zip (made with git archive, so without .venv). Three
  things are yours to do: take the 24 screenshots listed at the end of docs/USER_GUIDE.md into docs/screenshots/,
  rewrite docs/REPORT_NOTES.md in your own words, and fill in the supervisor and course code (ui/about.py and the
  Report page). The cover logos are now assets/uet_logo.png and assets/dept_logo.png (docs/QUESTIONS.md, item 240).
- P23: a second clean install failed because lxml 6.2.1 (released that day) has no Windows wheel for Python 3.14;
  requirements.txt now pins all 53 packages at the tested versions and the third clean install passed 1111 tests
  (item 247). The clean-install copy was made inside the project folder and deleted (item 242).
- P24: animations are on by default; the sidebar switch **Animations** turns them all off, and so does the
  computer's "less motion" setting. The motion was checked by code and AppTest only (AUTOPILOT.md rule 8): please
  watch the intro and one animated chart once in a browser, at 1366 x 768 and 125 % zoom (docs/DESIGN_REVIEW.md,
  Motion review; docs/QUESTIONS.md, items 248-259). The tag v1.0 and ../BeneSim_hand_in.zip were made before P24;
  make a new zip with `git archive --format=zip -o ../BeneSim_hand_in.zip HEAD` if you want the animations in it.
- P25: the new interface is local only; run prompts/U4.txt to publish it (it pushes to GitHub, and Streamlit
  Community Cloud then updates the public app). Please look at Home, Hydrocyclone, Flowsheet studio, Book checks
  and Report once yourself. On a phone the Sensitivity studio's long King badge is shortened with "…"
  (docs/UI_REVIEW.md). The kit's patch did not apply after P24 and was merged by hand (docs/QUESTIONS.md, items
  260-286). Your P26 kit (prompts/P26.txt, README_P26.txt, kit_assets/p26/ and
  BeneSim_P26_kit.zip) went into the P25a and P25b commits, as it was unpacked while the work ran.
- U4: v1.1 and v1.2 are sent to GitHub, so Streamlit Community Cloud updates the public app; check it with the
  list in docs/U4_RESULT.md (Ctrl+F5, Reboot if needed, the live checks). The AI build kit stays at the top of the
  repository; you can still move it (docs/RELEASES.md; docs/QUESTIONS.md, items 309-314 and questions 26-28).
  The project test test_saved_project_opens_again_unchanged can fail by chance when the clock ticks over a second
  between its two saves (it did once in U4; the second full run passed); a fix waits for you (item 314).

## P02 - how to try the Size analysis tool
Open the app, choose **Particles > Size analysis**. King Table 2.1 is loaded; press
**Load book example** at any time to get it back. Edit the table, switch to mass retained,
or paste two columns from Excel; the cards, charts and tables update at once. Press
**Use as feed in other tools** to keep the feed for later tools.

## P03 - how to try the Settling velocity tool
Open the app, choose **Particles > Settling velocity**. King Example 4.1 (a 0.1 mm glass
sphere in a fluid of 982 kg/m³ and 1.3 mPa s) is loaded: the cards show 6.961 mm/s,
Rep 0.5258, CD 50.52 and the Stokes regime. Switch **Calculate** to "Size from velocity" to
get Example 4.2 (103.5 µm at 7.4 mm/s), set the sphericity to 0.806 and the size to 124.07 µm
for the glass cube of Example 4.4 (8.690 mm/s), or pick "Stokes" with a 500 µm particle to
see the validity warning. The Charts tab shows the drag curves, velocity against size for
quartz and galena, and every method side by side; the Book check tab shows EX-4.1 to EX-4.4.

## P04 - how to try the Vibrating screen tool
Open the app and choose **Classification > Vibrating screen**: King Example 10.1 is loaded
(a dry feed of 99.4 short t/h from Table 10.1 on a 1.25 in woven-wire screen, 16 ft by 0.8 ft).
Switch on **Imperial units** to see the book's numbers: oversize 31.17 and undersize
68.23 short t/h, efficiency 83.8 %, d50 0.9309 in, and an amber AUF of 1.569 (overloaded).
Change the width to 0.88 ft to get the book's text value (30.61 short t/h, AUF 1.438), or
switch to wet screening to see the wet factor E. The Charts tab shows the partition curve,
the size curves with the measured points of Table 10.1, the factors A to G and what-if
curves of efficiency and AUF against width; the Book check tab shows EX-10.1.

## P05 - how to try the Hydrocyclone tool
Open the app and choose **Classification > Hydrocyclone**: King Example 10.2 is loaded (three
Plitt cyclones fed 417.96 t/h of the Fig. 10.8 feed at 66.9 % solids). The cards show d50c
243.7 µm, λ 0.7631, 25.3 % of the water to the underflow, and 83.2 % and 50.8 % solids in the
underflow and overflow. Make the spigot Du larger or smaller and watch the what-if charts and
the to-scale drawing follow, switch the feed head to a pressure in kPa, or switch to
**Simple (given curve)** to try the Rosin-Rammler, logistic and exponential-sum curves with
your own d50c, sharpness index and bypass. The Book check tab shows EX-4.5 (magnetite d50c
10.65 µm) and EX-10.2.

## P06 - how to try the Crushers tool
Open the app and choose **Comminution > Crushers**. Press **Load book example**: the jaw
crusher with OSS 100 mm and PT 0.90 (ore type "average") crushes the jaw example feed, and the
cards show F80 320.2 mm, P80 78.62 mm, a reduction ratio of 4.073 and 90.1 % passing the OSS.
Pick another ore type (for example "hard slabby", PT 0.75) or the simple model (Eq. 5.40), then
switch **Crusher type** to **Cone**: the cone reference case gives F80 43.81 mm, P80 11.51 mm and
a reduction ratio of 3.807, with charts of the classification function (d1 and d2 marked), the
breakage function B against x/y and P80 against the CSS. The Table tab shows the breakage
matrix; the Book check tab shows EX-5.2, RG-5.1 and RG-5.2.

## P07 - how to try the Grinding mill tool
Open the app and choose **Comminution > Grinding mill**, then press **Load book example**. On
**Mill power** the mill of King Table 10.3 (3.51 m by 4.11 m, 35 % filling, 70 % of critical)
gives a critical speed of 22.58 rev/min, a net power of 657.5 kW, 52.42 kW no-load, 709.9 kW
gross and 630.9 kW by the simple model; switch on **Conical ends** or change the speed and
watch the what-if charts and the schematic mill section. Switch to **Ball-mill product**: the
Fig. 10.12 mill (616 kW, 254.8 t/h of the Fig. 10.8 feed) gives 2.418 kWh/t, F80 557.7 µm and
P80 386.7 µm; press **Take it from Mill power** to use the Mill power result, or set 3 mixers
(P80 373.3 µm). **Bond energy** gives 10.80 kWh/t and 1,080 kW for Wi 12 kWh/t, F80 10,000 µm
and P80 100 µm, with the Kick, Bond and Rittinger laws meeting at that point; the Book check
tab of each tool shows T-10.3, RG-6.1 or RG-6.2.

## P08 - how to try the Flowsheet studio
Open the app and choose **Plant > Flowsheet studio**. The Geco grinding circuit is solved at
once: 163.2 t/h of product, a circulating load of 238.5 %, product P80 400.4 µm, 103 passes and a
balance error near 1e-10. The Charts tab shows the flowsheet (the dashed arrow is the tear
stream, amber arrows the recycle loop), the size curves, the change at each pass and the what-if
of circulating load and P80 against the fresh feed rate. Open a unit's expander, change a value
(for example 3 mixers in the ball mill) and press **Run**; switch **Template** to the crushing
circuit (CL 89.4 %, P80 11.04 mm) and try a 12 mm aperture (CL 144.4 %).

## P09 - how to try the Dense-medium separation tool
Open the app and choose **Separation > Dense-medium separation**, then press **Load book example**:
the coal of King Table 10.6 is cut at 1.50 with Ic 0.02 and the logistic curve (form 3). The cards
show 83.0 % clean coal at 5.5 % ash, a reject ash of 53.0 %, the ideal 83.4 % at 5.5 % and an
organic efficiency of 99.5 %. Try another curve form, give the sharpness as an EPM, add a short
circuit to sinks of 5 % (78.9 % yield), or switch on **Cut density changes with size** (dense-medium
cyclone: 83.9 % at 5.8 % ash). The Charts tab shows the partition curve with the ideal step, the
washability curves, the what-if of yield and ash from 1.30 to 1.90 and the yield of each size
fraction; the Book check tab shows T-10.6 and RG-8.1.

## P10 - how to try the Flotation tool
Open the app and choose **Separation > Flotation**, then press **Load book example**: the reference
bank (100 t/h at 30 % solids, 3 % chalcopyrite at 34.63 % Cu, 6 cells of 20 m³, concentrate at 35 %
solids; illustrative rate constants) gives 89.9 % Cu recovery, a concentrate of 11.28 % Cu, a tailing
of 0.1144 % Cu, a mass pull of 8.3 % and 4.702 min per cell. Edit the minerals table, change the number
of cells or the froth transmission γ; the Charts tab shows cumulative recovery and grade cell by cell,
the grade-recovery curve, the what-if of 1 to 12 cells at the same total volume and the size factor Φ
for galena. Switch **Calculation** to **Batch test** to fit R∞ and K to a table of time and recovery
(the example gives R∞ 90.0 % and K 0.8000 1/min). The Book check tab shows RG-9.1.

## P11 - how to try the Thickening and filtration tool
Open the app and choose **Separation > Thickening and filtration**, then press **Load book example**:
100 t/h of the flocculated gold ore of King Fig. 6.5 thickened to 700 kg/m³ needs 503.3 m² (25.31 m
across), with fmax 8.169 t/(m² day) and CM 586.9 kg/m³. Switch the mode to **Rating** to see 600 m² give
722.2 kg/m³ (49.8 % solids), pick a coal refuse data set, or choose **Own parameters** to type your
constants; the Charts tab shows the flux curve with the operating line and CI, CM and CD, the settling
velocity on log axes and the area against the target underflow. Switch **Calculation** to **Filter**:
King Example 6.2 gives slope 26,110 s/m⁶, intercept 17,030 s/m³, α 1.671e10 m/kg and Rm 4.087e11 1/m, and
the reference drum (2 m by 3 m, 120°, 1 rev/min, 60 kPa) gives 3.318 m³/h of filtrate and 39.82 kg/h of
cake. The Book check tab shows RG-10.1, or EX-6.2a and EX-6.2b.

## P12 - how to try the Report page
Open a tool, for example **Classification > Vibrating screen**, press **Load book example** and then **Add to
report**; do the same on one or two other tools. Open **Evidence > Report**: the items are listed with Include, Up,
Down and Remove, and the cards count items, figures, equations and book checks passed. Fill in the **Cover details**
(course, code, title, supervisor, students, date), upload the UET and department logos (or an earlier report in this
format), edit the Introduction, Acknowledgement and Abstract, and open **Planned outline** to see the chapters. Press
**Build Word report** and then **Download BeneSim_CEP_Report.docx**; when Word asks to update the fields, click Yes.
**Build Excel workbook** gives BeneSim_results.xlsx with a sheet per item and a Checks sheet.

## P13 - how to try the Flowsheet builder
Open **Plant > Flowsheet studio**. On **Templates**, choose **King Fig. 10.1 (splitters)** (27.27 t/h of concentrate, two tear
streams, recycles drawn underneath) or **Rougher-scavenger-cleaner flotation** (8.429 t/h at 11.09 % Cu, 90.0 % recovery, 12
passes). Open the **Builder** tab: King Fig. 10.1 is loaded; press **Check** (no problems), then **Solve** for cards, the diagram,
the stream table and the convergence chart. Edit the units table (name and type), pick a unit in **Unit to edit** to change its
parameters, edit the connections (to a unit or "product: <name>"), or use **Start from template** to copy a template in;
**Save flowsheet (JSON)** and **Open flowsheet (JSON)** keep your plant as a file.

## P14 - how to try the plant dashboard
Open **Plant > Flowsheet studio**: the grinding circuit opens on **Overview** with 163.2 t/h of product, a circulating
load of 238.5 %, P80 400.4 µm, a specific energy of 3.775 kWh/t (616 kW / 163.2 t/h) and the balance error; the footer
says 103 passes. On **Diagram**, click a stream or a unit (or choose it in **Stream to inspect**) to see its cards, size
curve and particle types, then press **Use as feed in other tools** or **Add stream to report**. **Sankey** draws the
solids, water or Cu flows (flotation template), **Streams** lists every stream with an Excel download, and **Water
balance** shows 40.8 t/h in the feed plus 176.8 t/h added at the sump = 217.6 t/h out with the product. In the
**Builder** tab, switch **View** to **Canvas** to drag units, draw a connection between two units or delete one with a
right-click.

## P15 - how to try the Mass balance tool
Open **Plant > Mass balance**. **Flow reconciliation** opens on the grinding-circuit survey (160, 395, 560, 380 and 166 t/h,
sigma 2 %): J = 4.175 is below the 95 % value 7.815 (green), the fresh feed reconciles to 163.2 t/h, and the Charts tab shows
the standardised adjustments and the flowsheet labelled with the reconciled flows. Type 140 for the cyclone overflow (sigma
2.8) to see J = 27.63 in red and a gross-error warning naming the overflow; choose another template, the single node or the
Builder flowsheet under **Network**. **Node with assays** gives C/F 0.08281, 89.9 % recovery and enrichment 10.86 for the
Prompt 10 bank, and s = 0.2375 for the three-component table. **Cyclone survey and calibration** loads the demo survey: U/F
0.6134, d50c 250.6 µm, λ 0.7655 (SI 0.1282), α 0.2593, Rf 0.2383, kS 1.903, kD 1.043, kL 0.3566 and RMS 0.354 % points. Press
**Use calibrated cyclone**, then open the Hydrocyclone page (or the Cyclones of the grinding circuit) and choose
**Calibrated from survey** under Calibration factors.

## P16 - how to try projects, the Library and the Case manager
On **Home**, press **Load demo project** (or open the **Project** popover under the navigation and press it there):
the popover is now called "Project: BeneSim demo project" and the sidebar counts 3 saved cases. Open **Start >
Library**: the Feeds tab lists the three book feeds and the two demo feeds with solids, % solids, D50, D80 and
particle types; preview a size curve, **Export to CSV**, import a CSV file (mesh_um, percent_passing), or rename and
delete a stored feed; the Minerals tab lists the seven minerals of the prompts with their sources, and you can add
your own. Open **Evidence > Case manager**: the 120 and 163.2 t/h cases are compared, with the fresh feed rate
highlighted under Inputs and +44.70 points (+23.1 %) for the circulating load under Results; add the 200 t/h case
for three overlay size curves under Charts, then **Add comparison to report** or **Download Excel**. Change an input
anywhere, press **Save project** in the Project popover, then **New** and open the .benesim file again to get it
all back.

## P17 - how to try the Sensitivity studio
Open **Plant > Sensitivity studio** and press **Load book example**: Bond's law with Wi 12 kWh/t and F80 10,000 µm
needs a P80 of **100.0 µm** for 10.8 kWh/t (goal seek between 50 and 500 µm, check SENS-1); the Charts tab shows the
sweep with the target line. Switch **Mode** to **One-way sweep**, **Tornado** (the work index swings the energy most,
2.16 kWh/t for -/+ 10 %) or **Two-way map** (press **Run**: a contour map of P80 and Wi with the base case marked).
Under **Target**, choose **Units** for any unit of the flowsheet library (pick a feed from the Library if you like) or
**Tool models** for the book examples of the other pages; **Flowsheets** studies a template, the Builder flowsheet or a
project flowsheet: for the grinding circuit, a sweep of the fresh feed from 120 to 200 t/h gives circulating loads of
193.7 to 278.8 %, and a goal seek of 238.4 % gives 163.2 t/h. Runs that the model refuses (an overloaded thickener)
are gaps with their reason in the Table tab; every result has Add to report, Save case and Download Excel.

## P18 - how to try the Liberation tool
Open **Particles > Liberation** and press **Load book example**. **Liberation spectrum** shows King Table 3.1: the
mean grade 0.285 from the class midpoints and 0.281 by Simpson's rule (Table tab), and with the true mean 0.275 the
cards give 36.4 % liberation of the mineral and 27.6 % of the gangue (check EX-3.1). Choose **Beta distribution** to
type L0, L1, the interior mean and standard deviation (gM 0.25 and 0.1 give a = 4.4375, b = 13.3125), then press
**Use as feed**: a feed of 12 grade classes (galena 7.5 t/m³ in gangue 2.65 t/m³) is kept as "Liberated feed" for the
other tools and for the new **Liberated feed** choice of the flowsheet builder's Feed table. Switch **Tool** to
**Andrews-Mika diagram**: the parent of Example 3.2 (3394 µm, grade 0.504, Dlib 200 µm) gives at 53 µm gu 1.158,
gl −0.140, L0 38.2 % and L1 39.7 % (check EX-3.2); the Charts tab draws the attainable region against progeny size
and the progeny grade distribution. Turn off **a and b as in Example 3.2** for BeneSim's default form (L0 0.3896,
L1 0.3887, mean progeny grade 0.504, the parent's grade).

## P19 - how to try the Magnetic separation tool
Open **Separation > Magnetic separation** and press **Load book example**. **Force on a particle** shows King
Example 8.1: a 100 µm sphere (κ 1.36 × 10⁻³) 1.05 mm from the axis of a 1 mm wire gives dH²/dr −3.327 × 10¹⁰ A²/m³,
Vm 3.559 × 10⁻¹⁶ m³, fm 41,810 N/m³ and F 1.488 × 10⁻¹¹ N (check EX-8.1). **Magnetic circuit** shows Example 8.2:
1.2 T in a 2 mm gap needs a flux of 0.002400 Wb, 3,813 ampere-turns and 4.767 A in 800 turns (check EX-8.2).
**Drum separator** is the Prompt 19 reference case: fm 842,200 N/m³; a particle with 2 % magnetite has a critical
speed of 52.80 rev/min and leaves at 14.83° at 45 rev/min, so it goes to the tailing (check RG-12.1). The Charts
tab shows the detachment angle against magnetite content with φT, 90° and the three zones shaded, and the what-if
product split against drum speed; try 30 rev/min (39.29°, middlings). **WHIMS** gives the Dobby and Finch recovery
(50 % at ML = M50, 61.5 % at twice M50). In the Flowsheet studio's Builder, the new unit **Magnetic drum separator**
has the products magnetics, middlings and tailing.

## P20 - how to try the Jig stratification tool
Open **Separation > Jig stratification** and press **Load book example**: the two components of King Fig. 7.7
(3300 and 2670 kg/m³, heavy Cf 0.8, α 0.02 m³/kg) cut at 0.8 give a light-product yield of 17.9 % by mass, 6.5 % of
the heavy and 74.1 % of the light component to the light product. The Charts tab shows the volume fraction of each
component against height (C1 0.99996 at the bottom, 0.0805 at the top, check RG-13.1) with the products shaded, the
mean density, the recoveries and the what-if against cut height. Type the four components 1400, 1600, 2000 and
2600 kg/m³ (0.4, 0.2, 0.2, 0.2) with α 0.03 and cut 0.5 (yield 40.7 %), then turn on **Continuous jig** with κ 0.5
(72.2 %); switch **Feed fractions by** to Mass to type mass fractions instead. In the Flowsheet studio's Builder the
new unit **Jig** has the products light and heavy.

## P21 - how to try the Bubbles and froth tool
Open **Separation > Bubbles and froth** and press **Load book example**. **Bubble rise** shows King Example 9.1: a
clean 0.5 mm bubble in a butanol solution has Φ 1,632, CD 2.049 and Ub 0.05644 m/s (check EX-9.1a); type 2 mm for
CD 0.98, Dbe/Dbh 0.760 and Ub 0.124 m/s (EX-9.1b), and type 5 in **Particles on the bubble** for Example 9.2 (load
573.0 kg/m³, Ub 0.0298 m/s, EX-9.2). **Collision and attachment** is Example 9.3: EC 0.09457, EA 0.6507, ts_max
0.02849 s, 28.3 % never attach and K 0.6566 1/s (EX-9.3). **Froth** is the reference froth (H′ 0.6, W′h 0.3, α 0.3):
γ 0.6388 and Qw/G 0.01916 at R′B 0.2 (RG-14.1), with the streamlines of the gas, γ against σ for four R′B and τ′ of
the weir streamlines; press **Use this gamma in Flotation** and the Flotation page's γ input and every new flotation
bank in the builder start from it.

## P22 - how to try the Book checks page and the demo
Open **Evidence > Book checks** and press **Run all checks**: 40 checks, 14 Pass, 7 Differs explained, 19 Reference
and 0 Fail. Filter by tool or status, tick a row to read its note (EX-6.2b: the book multiplies by the filter area
instead of its square), see the donut under Charts and download the Excel file with the notes. On **Home**, press
**Take the tour** for five steps with links; **Help > Corrections to the printed book** lists the ten slips of the
book that BeneSim corrects. On any tool page, **Load book example** now shows a badge under the cards (Vibrating
screen: "Matches King Example 10.1 within 1.0 %"). docs/DEMO.md is the five-minute demo script with the numbers to
point at, and docs/DESIGN_REVIEW.md the table of pages against the design checks.

## P23 - how to use the hand-in documents
Open docs/USER_GUIDE.md for the guide (section 13 lists the screenshots to take with Win+Shift+S into docs/screenshots/).
Open docs/sample_report.docx in Word and click Yes to update the fields: four chapters (Hydrocyclone, grinding circuit,
cyclone calibration, goal seek), 12 figures, the book checks and both logos. docs/REPORT_NOTES.md holds the material for
your written report, including the table of all 40 checks; after a model change, refresh it with
`.venv/Scripts/python.exe tests/make_report_notes.py` and the sample report with
`.venv/Scripts/python.exe tests/make_sample_report.py`. docs/DEPLOY.md gives the optional steps for a public link.

## P24 - how to try the animations
Start the app: a three-second intro shows the BeneSim hydrocyclone drawing itself while coarse amber particles leave
through the spigot and fine teal ones through the vortex finder (click anywhere to skip). At the bottom of the
sidebar, **Replay intro** shows it again and **Animations** turns every effect off. Open **Classification >
Hydrocyclone**, press **Load book example** and scroll to the end of the **Charts** tab: press **Play** on
"Partition curve and product sizes as the spigot diameter grows" (8 Plitt runs, 0.05472 to 0.1490 m). In the
Flowsheet studio's **Convergence** tab, switch on **Replay convergence** and press **Replay** to watch the cyclone
underflow settle at a circulating load of 238.5 % after 103 passes.

## P25 - how to try the BeneSim 2.0 interface
Start the app and open **Home**: a dark hero with four numbers counted from the code (16 tools, 154 equations,
9 King chapters, checks failing 0 of 40), the bar "40 checks: 14 match King's printed result, 7 differ for a
documented reason, 19 are reference values, 0 fail" and tool cards with coloured icon tiles. On **Hydrocyclone**,
press **Load book example**: the header band, five result cards (cut size and water split with a small what-if
line) and the blue badge "Example 10.2: explained difference of 1.4 % - see Book check". In the **Flowsheet
studio**, open **Diagram** for boxed stream labels and the stream inspector under it, and **Sankey** for the
recycle loop inside the chart. **Book checks** has four status cards and pill filters, **Report** three numbered
steps. With Windows set to dark mode the app opens in its dark theme. To photograph every page:
`.venv/Scripts/python.exe tools/ui_screens.py` (docs/DESIGN.md).

## P26 - how to try the engineering fixes
Open the **Flowsheet studio**: the grinding template now shows a red message, because its cyclone underflow is
66.7 % solids by volume, denser than a random packing of equal spheres (press **Why?** for the basis); change the
limits under **Validity limits**. In the **Cyclones** expander switch **Feed head** to **From flow (Plitt 1976)** and
press **Run**: the circulating load becomes 225.9 % and the cyclones need 6.581 m of head. On the **Hydrocyclone**
page (Load book example) choose **Feed head: From flow** for 4.286 m and 80.52 kPa, and type 3.81 m under
**Calibrate kP from a measured head** for kP 0.8890. On **Mass balance** (Load book example, Table tab) every
reconciled flow has its +- 1 sd and 95 % interval (fresh feed 163.2 +- 2.266 t/h). Open **Plant > Design study**,
press **Load book example** and **Run**: 3 of 80 points meet the default limits; read docs/DESIGN_STUDY.md,
docs/VIVA.md and docs/P26_FOR_ME.md (the questions only you can answer), and build the hand-in zip with
`.venv/Scripts/python.exe tools/make_handin.py --check`.

Open points after P26: supervisor name, King Sec. 4.4 (Plitt pressure equation), photos of King pp. 202-252 (the
ball-mill model is still unconfirmed), the Reference-check table, own lab data, rewriting AI_USE.md and the design
conclusion in your own words (docs/P26_FOR_ME.md and the end of docs/QUESTIONS.md). Publish later with prompts/U4.txt.

## U4 - how to check the published app
docs/RELEASES.md lists what changed in v1.1 and v1.2. docs/U4_RESULT.md says what was checked before publishing
and what to do next: open the app's address and press Ctrl+F5; after 5 minutes without the new version, Reboot the
app on share.streamlit.io; on an error, read the log under **Manage app**; then check the dark hero on Home, every
page, **Load book example** on two tool pages, the Inter fonts, dark mode and a phone. `git status` says "up to date
with 'origin/main'" when the push worked.


## P27 - how to try the spiral and the shaking table
In the **Flowsheet studio**, open the **Builder** tab and add a unit of type **Spiral concentrator** or **Shaking
table** (ports: concentrate, tailing). Set the cut density rho50 (t/m³), the imperfection Ic, the size effect and the
concentrate % solids. In the **Sensitivity studio**, choose **Spiral concentrator** or **Shaking table** (King Table
10.6 coal) and sweep rho50 to see the mass pull change. The spiral's defaults are placeholders until you set them
from a lab test or from your MODSIM run (docs/QUESTIONS.md, item 316).

## P28 - how to try mineral tracking
Solve a circuit whose feed has two or more minerals (for example the rougher-scavenger-cleaner flotation template),
open the **Streams** tab and the **Mineral tracking** expander, choose the minerals and the ones to show in g/t. The
table gives every stream's flow, grade and recovery of each mineral; the second table checks each mineral's balance
around every unit. **Download Excel** adds the sheets Minerals and Mineral balance.

## P29 - how to try the mineral feed
In the **Flowsheet studio**, open the **Builder** tab; in **Feed**, set a feed's source to **Mineral feed (Attock
data)**. The **Mineral feed** section starts from the Attock placer sand: the instructor's sieve analysis and XRF,
and the minerals of data/attock/minerals.csv. Edit a mineral's density or share (in %, g/t, or "xrf" to work it out
from the XRF), the feed rate (t/h) and the % solids; the table under it gives each mineral's share in % and g/t, and
the note lists the placeholders. When your Task 6 results are in, fill data/attock/task6_sinkfloat_template.csv and
upload it under **Sink-float by size class**: the minerals then get their own share in each size class. **Keep in
Library** stores the feed for every tool and the project file.

## P30 - how to try the Attock template
In the **Flowsheet studio**, **Templates** tab, choose **Attock placer sand (wet gravity plant)**. It solves at once:
the cards give the gold concentrate, the circulating load, the Au grade and the Au recovery. **Streams** tracks
magnetite, monazite and gold (in g/t) through every stream, with each mineral's balance around every unit; **Diagram**
draws the plant. Change a unit under its name on the left (for example the spirals' rho50 and Ic) and press **Run**.
In the **Builder** tab, **Start from template** copies the plant so you can change its circuit to match your MODSIM
flowsheet; in the **Sensitivity studio**, the group **Flowsheets** has the template for sweeps and two-way maps
(Task 5). The unit settings are placeholders until your lab tests (docs/QUESTIONS.md, items 327-331).

## P31 - how to compare with MODSIM
Open **Compare with MODSIM** (Evidence) and press **Load example**: the Attock template is compared with its own
results rounded to 4 significant figures, so every difference is small. For your CEP: set up MODSIM with the inputs of
docs/MODSIM_MAPPING.md, solve it, then on this page choose the plant and the minerals, press **Download blank form**,
copy MODSIM's stream values into it and upload it under **Upload CSV**. The cards give the streams and values
compared, the mean and largest difference and the share within the agreement limit; **Charts** has the parity chart
of the solids and the difference of each stream; **Table** lets you change which MODSIM stream matches which BeneSim
stream. **Add to report** and **Download Excel** take the comparison into your report.