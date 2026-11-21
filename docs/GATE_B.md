# Gate B (after P11)

Date: 2026-11-21. Test suite: 654 passed. Checked with models/checks.py run_all() and AppTest.

- PASS Dense-medium separation page: tests/test_dense_medium_page.py (9 tests) loads the example (Load book example pressed: King Table 10.6 coal cut at 1.50, Ic 0.02, form 3) with no exception; tests/test_dense_medium.py (17 tests) passes.
- PASS Flotation page: tests/test_flotation_page.py (10 tests) loads the example (the reference bank, 89.9 % Cu recovery) with no exception; tests/test_flotation.py (17 tests) passes.
- PASS Thickening and filtration page: tests/test_dewatering_page.py (11 tests) loads the example (King Fig. 6.5 gold ore: 503.3 m² for 100 t/h at 700 kg/m³; Example 6.2: α 1.671e10 m/kg, drum 3.318 m³/h) with no exception and no error; tests/test_dewatering.py (25 test cases) passes every test value of Prompt 11.
- PASS The dewatering screen tab (E1) is optional and not built, because ORDER.txt comments it out.
- PASS Check T-10.6 is registered: Reference (78.04 % floats at 1.40, BeneSim 78.035 %).
- PASS Check EX-6.2a is registered: Pass (slope 26109 s/m⁶ against the book's graph reading 2.54e4, within 3 %; intercept 17030 against 17160 in its note).
- PASS Check EX-6.2b is registered: Differs, explained (α 1.671e10 m/kg; the book's 1.02e11 multiplies the slope by the area instead of the area squared, note in the check).
- PASS RG-10.1 is registered as well: Reference (fmax 0.09455 kg/(m² s)).
- PASS No test fails or is skipped: 654 passed, 0 failed, 0 skipped; no skip or xfail marker in tests/.
- PASS Design rules on the new page: tests/test_design.py (no hex colours, raw HTML, emojis or use_container_width; Material icons only; charts only through ui/charts.py) passes with app_pages/dewatering.py; the page uses page_header, settings_panel, kpi_row, result_tabs, page_actions and status_footer and starts its settings with Load book example.
