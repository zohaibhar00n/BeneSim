# Open choices and questions

Choices taken while building unattended (AUTOPILOT.md rule 6): the simplest safe option,
written down so you can change it.

## P01 - project rules, design system and app shell

1. **Start theme.** Streamlit 1.67 supports both a light and a dark theme table, so both
   are defined. When both exist, Streamlit starts with "Use system setting": on a
   computer in light mode you see the light theme with the dark sidebar. You can switch
   in the app menu (top right) > Settings. There is no option to force light first while
   keeping both themes.
2. **Home hero image.** The hero shows the logo mark (the icon) next to the word
   "BeneSim". The full logo has light text made for the dark sidebar, which would be
   invisible on the white hero.
3. **Logo source.** The logos are drawn by `ui/logo.py`; run
   `.venv/Scripts/python.exe -m ui.logo` to draw them again.
4. **"Reference" status.** A check without a book value is "Reference" only when BeneSim
   is within tolerance of the expected value; otherwise it is "Fail", so a broken model
   cannot hide behind the Reference label.
5. **Tolerances are relative** (0.005 = 0.5 %). If the reference value is 0, the
   absolute difference is used.
6. **settings_panel()** returns two things: the bordered settings box (left third) and
   the results column (right two thirds).
7. **st.page_link** is given `st.Page` objects made by `PageInfo.st_page()` in
   `ui/registry.py`, so home.py also runs on its own in AppTest. Home is tested both on
   its own and through app.py.
8. **Number format.** fmt keeps 4 significant figures including trailing zeros (2.650),
   shows whole numbers (counts) in full, and uses scientific notation below 0.001 and
   from 1e12 (for example 1.000e-06).
9. **fmt_table** returns a pandas Styler: st.dataframe shows the formatted text while the
   numbers stay numbers, so columns still sort correctly.
10. **Excel number formats** show 4 significant figures of each column's largest value.
11. **"Equations implemented"** on Home counts the distinct King equation numbers cited
    ("Eq." or "Eqs.") in the docstrings of models/*.py. A range such as "Eq. 4.30-4.48"
    counts only its two end numbers, so the count never overstates.
12. **King citation.** ui/about.py gives: King, R.P. (2012). Modeling and Simulation of
    Mineral Processing Systems, 2nd ed. Society for Mining, Metallurgy, and Exploration
    (SME), Englewood, Colorado. Please check it against the title page of your copy
    (the editors of the 2nd edition are not named).
13. **Glossary.** The Help glossary uses plain definitions without formulas. Later
    prompts that give an exact definition (for example of the sharpness index) can
    replace them.
14. **Reset all test.** In the real app a click inside the confirmation dialog reruns
    only the dialog. AppTest cannot simulate that, so the test checks that the button
    opens the dialog without clearing anything, and checks reset_all() separately.
15. **Supervisor name** is still "[Supervisor name]" in ui/about.py - fill it in.

## P02 - size grid, stream and the size analysis tool

16. **Top mesh at 100 %.** `fractions_from_passing` needs 100 % passing at the top mesh
    (otherwise the class fractions would not add up to 1). King Table 2.1 starts at 99.5 %
    on 6.80 mm, so the feed editor adds one mesh a root-2 step above the coarsest sieve
    (9.617 mm) at 100 % passing and says so in a note (`add_top_mesh` in models/sizes.py).
    The fits, D50 and D80 use the measured points only, so they match the reference values.
17. **No extrapolation.** `size_at` raises ValueError when the asked fraction lies outside
    the data (for example D80 when the coarsest sieve passes only 70 %). The page then shows
    "–" on the card and a warning.
18. **Fit errors in % points.** SSE is in squared % points and the largest error in % points
    (the reference "largest error 1.02 points"). The least-squares fit itself works on P as
    a fraction, as the prompt says; the ranking is the same either way.
19. **Mass retained.** With the switch on, the table holds the mass on each sieve in g (any
    mass unit works); the row with an empty mesh (or 0; "pan" when pasting) is the pan.
    Pasted masses are kept as % passing, so they show again as masses per 100 g of sample.
20. **Feed sources.** "Own data" starts as a copy of the page's default feed; pasting
    replaces it. A stored feed is shown read-only and returned unchanged, so it keeps all its
    particle types; choose another source to edit a feed.
21. **feed_editor returns only the Stream**, as the prompt says. The sieve points as entered
    (before a top mesh is added) are available from `measured_points(key)`, which the Size
    analysis page uses for the fits.
22. **T-2.1 book page.** The prompt does not give the page number, so the check's page field
    is empty.
23. **P01 test replaced.** `test_no_checks_registered_yet` (P01: "no checks are registered
    yet") no longer holds once T-2.1 is registered. It became
    `test_registered_checks_have_unique_ids_and_none_fails`. No book value was changed.
24. **Size table columns.** In `Stream.to_table()` each row is a size class: "Mesh (um)" is
    its upper size, "Retained (%)" is the share of solids in the class (retained on the next
    finer mesh, or in the pan for the last class) and "Passing (%)" is the passing at the mesh.
25. **Shared Book check tab.** `check_panel(check_ids)` in ui/layout.py shows the status badge,
    the expected, book and BeneSim values and the note of each check. Later tools reuse it.
26. **Unit symbols in messages.** `show_error` now passes the message through `unit_symbol`,
    so a model message about "um" shows "µm".
27. **Input ranges.** Solids feed rate 0.1 to 20,000 t/h (step 10), solids by mass 1 to 100 %
    (step 1), solid density 1 to 20 t/m³ (step 0.05).
28. **Size analysis on Home.** It is the first tool, so it gets a link in the Home hero
    (`main=True` in ui/registry.py).
