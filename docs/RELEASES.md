# BeneSim releases

Each version is a git tag. The public app on Streamlit Community Cloud runs the `main` branch of
https://github.com/zohaibhar00n/BeneSim, so it shows the newest version a few moments after a push.

## v1.3 - 2026-12-21
Whole-plant gravity concentration for the Attock placer sand CEP, and a page to set BeneSim beside MODSIM
(prompts P27 to P31). No book value changed: the 40 book checks give the same results.
- **Spiral concentrator and shaking table** in the unit library and the Sensitivity studio, with King's
  partition method (Sec. 7.2: Table 7.1 curve forms, imperfection Eq. 7.8, short circuits Eq. 7.6, cut
  density by size Eq. 7.53-7.54, the Table 7.5 shaking-table constants).
- **Mineral tracking.** The Streams tab of the Flowsheet studio follows each chosen mineral through every
  stream (t/h, grade in % or g/t, recovery) and checks its balance around every unit.
- **Mineral feed.** A feed of several minerals with densities, assays and shares in %, g/t or from an XRF
  analysis, the same in every size class or by size from a sink-float test; the Attock placer sand data
  (sieve analysis, XRF, minerals with their sources) in data/attock.
- **Attock placer template.** A wet gravity plant (screen, desliming cyclone, rougher and cleaner spirals,
  LIMS drum, shaking table) with gold grade and recovery on the cards; its settings are placeholders until
  the lab tests (docs/QUESTIONS.md 327-331).
- **Compare with MODSIM** (Evidence): MODSIM's stream table beside BeneSim's, stream by stream, with the
  differences, a parity chart, report and Excel; docs/MODSIM_MAPPING.md lists the inputs to set the same in
  both programs.
## v1.2 - 2026-12-02 (published 2026-12-02, together with v1.1)
Engineering fixes from the review (prompt P26). No book value changed: the 40 book checks give the
same results before and after.
- **Validity limits.** BeneSim now warns when a result is physically doubtful: a cyclone underflow
  above 55 % solids by volume (warning) or 64 % (error, denser than a random packing of equal
  spheres), a circulating load above 400 % and a fixed cyclone head that differs by more than 25 %
  from the head the flow needs. Each message says where its limit comes from (**Why?**). The
  messages appear on the Hydrocyclone page, in the Flowsheet studio and in the Word report, and the
  limits can be changed under **Validity limits**.
- **Uncertainty of reconciled flows.** The Mass balance page gives every reconciled flow its
  +- 1 standard deviation and 95 % interval, also in the Excel export.
- **Cyclone feed head from the flow.** An optional mode (off by default) works out the head the
  cyclones need from the flow with Plitt's (1976) pressure equation, on the Hydrocyclone page and in
  the grinding template; kP can be calibrated from a measured head.
- **Design study page** (Plant > Design study): runs a grid of cyclone-battery designs, shows which
  points meet your limits on a scatter chart and exports the table (docs/DESIGN_STUDY.md).
- **Smaller additions.** Solids by volume as a sensitivity result, **Load my lab data** on the Size
  analysis page (data/own), a credit line under Help, version 1.2 in the app, the hand-in zip tool
  (tools/make_handin.py), docs/AI_USE.md, docs/VIVA.md and docs/P26_FOR_ME.md.

## v1.1 - 2026-12-01 (published 2026-12-02, together with v1.2)
The BeneSim 2.0 interface (prompt P25). No model or book value changed.
- **New look.** Inter fonts served by the app itself (works offline), a header band on every tool
  page, result cards that wrap on small screens, a light and a dark theme.
- **Home.** A dark hero with four numbers counted from the code (tools, equations, King chapters,
  checks failing), a bar with the book-check results and tool cards with coloured icon tiles.
- **Fixes.** The mill-filling what-if line has no gaps, the flowsheet diagram has boxed stream
  labels with a stream inspector under it, the Sankey chart keeps the recycle loop inside the
  chart, and the report charts have their legends under the plot.
- **Page polish.** Book checks has status cards and pill filters, Report works in three numbered
  steps, and Library, Case manager and Help use card grids.

## v1.0 - 2026-11-30
The hand-in version (prompts P01 to P23): the tools from King (2012), the Flowsheet studio, mass
balance, projects, cases, sensitivity, the Word report in the UET format and the book checks. The
animations of P24 came after this tag and were already on GitHub before v1.1. Until the U4 publish
no tag was on GitHub; `git push origin --tags` sends v1.0, v1.1 and v1.2 together.

## Note on the AI build kit
The AI build kit (prompts/, AUTOPILOT.md, run_all.ps1, kit_assets/, with ORDER.txt, SETUP.md and
README_FIRST.txt) stays in the top folder of the public repository, because run_all.ps1 needs
prompts/ there. Keeping it is honest and fine. You can still move it into a folder named
development/ later if you want a tidier top folder; then run_all.ps1 must be changed to match.
