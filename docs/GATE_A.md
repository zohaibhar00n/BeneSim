# Gate A (after P08)

Date: 2026-11-20. Test suite: 500 passed. Checked with models/checks.py run_all() and AppTest.

- PASS T-2.1: Reference (1.074, no book value; the book prints the data only).
- PASS EX-4.1: Pass (7.886 mm/s against the book's 7.89).
- PASS EX-4.1b: Differs, explained (6.961 mm/s by the default Karamanev form; the Archimedes number in Eq. 4.93, note in the check).
- PASS EX-4.2: Pass (103.5 µm).
- PASS EX-4.3: Pass (7.705 mm/s).
- PASS EX-4.4: Differs, explained (8.690 mm/s; the book prints 8.57, a slip in its own VT*, note in the check).
- PASS EX-4.5: Pass (d50c 10.65 µm).
- PASS EX-5.2: Pass (0.1458).
- PASS EX-10.1: Pass (31.17 short t/h of oversize).
- PASS EX-10.2: Differs, explained (underflow 258.5 t/h against the book's 254.8; the ore density of 3,500 kg/m³ is assumed, note in the check).
- PASS FIG-10.1 finds two tear streams (the mill product and the rougher feed); rougher feed 129.870 t/h.
- PASS Both closed circuits balance to 1e-9: grinding 6.9e-11, crushing 6.9e-12 (relative; the balance by size counts the size change of the mill and the crusher, docs/QUESTIONS.md item 98).
- PASS Every page runs in AppTest with its example loaded: size analysis, settling, screen, hydrocyclone, crushers, grinding and flowsheet pages (Load book example pressed), plus home and help; no exception and no error. The screen page shows its one intended warning (AUF 1.569, overloaded).
- PASS Design rules of CLAUDE.md on every page: tests/test_design.py (no hex colours or raw HTML in pages, no emojis, Material icons only, CSS only in ui/style.py, st.plotly_chart only in ui/charts.py); no use_container_width anywhere; every tool page uses page_header, settings_panel, kpi_row, result_tabs, page_actions and status_footer and starts its settings with Load book example. The flowsheet diagram labels use Plotly's line break inside the chart (docs/QUESTIONS.md item 103).
- PASS The tests pass: 500 passed in 76.48 s.
