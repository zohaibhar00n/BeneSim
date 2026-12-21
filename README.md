# BeneSim - Mineral Processing Simulation Suite

BeneSim is a steady-state simulator for mineral processing unit operations and whole plants, built as a
CEP at the Department of Mining Engineering, UET Lahore. Every model follows R.P. King, *Modeling and
Simulation of Mineral Processing Systems*, 2nd ed., SME, 2012, cites its equation numbers, and is checked
against the book's worked examples. It runs in the browser as a Streamlit app on your own computer, works
offline, and exports results to Excel and to a Word report in the UET CEP format.

Version 1.1 brings the BeneSim 2.0 interface: Inter fonts served by the app, a header band and wrapping result
cards on every tool page, light and dark themes, and pages checked at three screen widths and on a phone
(docs/DESIGN.md, docs/UI_REVIEW.md).

![Home page](docs/screenshots/home.png)

## Features

- **17 tools** on one page layout (settings on the left; result cards, charts, table, equations, model
  notes and book check on the right):
  - Particles: Size analysis, Liberation, Settling velocity
  - Classification: Vibrating screen (Karra), Hydrocyclone (Plitt)
  - Comminution: Crushers (jaw, gyratory, cone), Grinding mill (power, ball-mill product, Bond)
  - Separation: Dense-medium separation, Jig stratification, Magnetic separation, Flotation, Bubbles and
    froth, Thickening and filtration
- **Flowsheet studio**: grinding, crushing, King Fig. 10.1, flotation and Attock placer (spirals, LIMS, shaking table)
  templates; a builder with a
  unit library and a drag-and-drop canvas; sequential modular solution of recycles; Overview, Diagram with
  a stream inspector, Sankey, Streams (with each mineral's flow, grade and recovery), Water balance and Convergence
  tabs; feeds of several minerals from a sieve analysis, an XRF and a sink-float test.
- **Mass balance and calibration**: least-squares flow reconciliation with the chi-square test and the
  uncertainty (+- 1 sd, 95 % interval) of every reconciled flow, the two-product formula, and Plitt
  calibration from a cyclone survey.
- **Validity limits**: the Hydrocyclone page and the Flowsheet studio say when an underflow is too dense
  (roping) or a circulating load very high, each limit with its basis; the cyclone feed head can come from
  the flow (Plitt's 1976 pressure equation) instead of a fixed head.
- **Design study**: the cyclone battery of the grinding circuit (cyclones x spigot x feed solids) against
  my design limits, in both head modes (docs/DESIGN_STUDY.md).
- **Sensitivity studio**: one-way sweeps, two-way maps, tornado charts and goal seek on any model, unit or
  flowsheet.
- **Compare with MODSIM**: MODSIM's stream table beside BeneSim's for the same plant, with the differences and a
  parity chart (docs/MODSIM_MAPPING.md).
- **Projects, Library and Case manager**: save and open a whole session as a .benesim file, a feed and
  mineral library, and side-by-side comparison of saved cases.
- **Book checks**: 40 checks: 14 match King's printed result, 7 differ for a documented reason (mostly slips
  in the book), 19 are reference values, 0 fail.
- **Reports**: a Word report in the UET CEP format (cover, contents, a chapter per result with figures and
  Word equations, the book checks) and an Excel workbook. See docs/sample_report.docx.

![Hydrocyclone with King Example 10.2](docs/screenshots/hydrocyclone.png)

![Flowsheet studio: diagram and stream inspector](docs/screenshots/flowsheet_diagram.png)

![Book checks](docs/screenshots/book_checks.png)

## Install (Windows, once)

You need Python 3 (BeneSim was built with Python 3.14). In the BeneSim folder:

```
py -3 -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
```

## Run

Double-click `run_app.bat`, or type in a terminal in this folder:

```
.venv/Scripts/python.exe -m streamlit run app.py
```

The app opens in your browser at http://localhost:8501. Stop it with Ctrl+C in the terminal. The user
guide is docs/USER_GUIDE.md.

## Tests

```
.venv/Scripts/python.exe -m pytest -q
```

About 1,350 tests: every model against its equations and the book examples, and every page in Streamlit's
AppTest with its book example loaded (about five minutes).

## Folder structure

```
app.py              start of the app: navigation and sidebar
run_app.bat         double-click to start BeneSim
app_pages/          one file per page
models/             engineering models (numpy, scipy, pandas, networkx; no Streamlit)
                    checks.py holds the book checks
reports/            Word report in the UET format, Excel workbook, report figures
ui/                 design system: layout, theme, format, charts, inputs, diagrams, page registry
data/               book tables as CSV, the demo project and the demo survey
assets/             logos
tests/              one test file per model file, page tests; scripts that rebuild the demo project,
                    the sample report and the checks table of the report notes
docs/               USER_GUIDE.md, REPORT_NOTES.md, DEPLOY.md, DEMO.md, sample_report.docx,
                    PROGRESS.md, QUESTIONS.md, plans/ and the gate reviews
requirements.txt    the pinned Python packages
```

## Reference

King, R.P. (2012). *Modeling and Simulation of Mineral Processing Systems*, 2nd ed. Society for Mining,
Metallurgy, and Exploration (SME), Englewood, Colorado.

The equation, example and table numbers in BeneSim refer to this book.
