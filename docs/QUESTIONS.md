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

## P03 - settling velocity

29. **Newton boundary - please confirm.** The prompt asks for a flow-regime card (Stokes,
    intermediate, Newton) but gives only the Stokes limit (Rep < 1, Eq. 4.113). BeneSim
    calls Rep above 1,000 "Newton", a common textbook value that is **not** from the prompt
    or the book (`NEWTON_LIMIT` in models/settling.py, marked there and in the card's help).
    Tell me King's value if it differs. It changes only the label, never a number.
30. **Book example.** "Load book example" loads Example 4.1 with the default method
    (Karamanev with Ar = 0.75 Phi1): 6.961 mm/s. The bar chart shows the book's
    as-printed 7.886 mm/s next to it; choose "Karamanev as printed" to see it on the card.
    The example also sets 7.4 mm/s for size from velocity, so switching mode gives
    Example 4.2 (103.5 µm).
31. **Non-spherical particles.** A sphericity below 1 uses Concha-Barrientos (the only
    non-spherical method) and the size is the equivalent volume diameter; the method box is
    then disabled. Size from velocity treats the particle as a sphere, because the prompt
    gives no non-spherical route 2, so the sphericity input is disabled in that mode.
32. **Chart 2 method.** The curves use the chosen method; in size-from-velocity mode they
    use the matching route-1 method (Eq. 4.94 -> Karamanev, Concha-Almendra ->
    Concha-Almendra). A solid that is not denser than the fluid (for example quartz in a
    fluid of 3,000 kg/m³) is left out of the chart.
33. **Chart 3** shows the velocity of the current particle (the computed size in
    size-from-velocity mode) by every route-1 method, plus Concha-Barrientos when the
    sphericity is below 1.
34. **Check units and statuses.** The checks show mm/s and µm (the prompt's m/s and m
    values times 1,000 and 1,000,000). EX-4.1b has the book's 7.89 mm/s as its book value,
    so it shows "Differs, explained" with the note on the Archimedes number. EX-4.2
    (103.5 against the book's 104 µm) is within 0.5 % and passes. The prompt gives no page
    numbers, so the page fields are empty.
35. **Drag-curve ranges.** `drag_coefficient` raises ValueError outside the prompt's ranges
    (Abraham Rep < 3,000; Turton-Levenspiel Rep < 2 × 10⁵); the chart draws each curve over
    its own range.
36. **Input ranges.** Size 1 to 10,000 µm (the chart range), velocity 0.001 to 10,000 mm/s,
    solid density 100 to 25,000 kg/m³, fluid density 0.5 to 20,000 kg/m³, viscosity 0.001 to
    100,000 mPa s, sphericity 0.1 to 1 (the model needs more than 0.065).
37. **Settings sections** are "Particle", "Fluid" and "Model": this page has no feed stream
    or equipment.
38. **Result dicts** use the prompt's names as keys ("vT", "dp", "Rep", "CD", "dp*", "VT*")
    and also carry "Phi1", "Phi2", the method name, and "Ar" for Karamanev; the non-spherical
    result adds psi, lam, fA to eta, "deM*" and "VM*". Every result has both dp and vT.
39. **Small ui changes.** `unit_symbol` shows "m/s2" as m/s², and the Book check tab shows
    its notes with unit symbols (µm).

## P04 - vibrating screen (Karra model)

40. **P(x) outside the feed's meshes.** Above the top mesh P is 100 % (exact for a stream).
    Below the smallest mesh P is held at the passing of the smallest mesh, and the page warns
    which of 0.5·hT, 0.75·hT, hT and 1.25·hT lie below the data.
41. **Feed without fines.** A feed with nothing finer than hT (P(hT) = 0) raises ValueError:
    K would be 0 and d50 infinite.
42. **Lower limits.** hT of 0 or less, or a capacity A of 0 or less (hT below about 0.6 mm),
    raises ValueError with a plain message. The model accepts decks 1 to 10 (D stays
    positive); the page offers 1 to 4.
43. **Water to undersize** is not a page input: the page uses the function default (1.0 wet,
    0.0 dry), as the prompt states.
44. **Table 10.1 book feed.** 99.4 short t/h, 100 % solids (dry). Its solid density of
    2.65 t/m³ is a stated default; the Karra model does not use it. The feed is offered on
    every page that has the feed editor.
45. **Imperial switch.** Every input (the feed editor too) and every result changes unit;
    the stored values are converted, so the physical case stays the same. A converted value
    is kept inside its input's limits, because Streamlit silently resets a value outside them
    to the minimum. The Equations tab stays in the model's units (mm, t/h, m², kg/m³). An
    edited sieve table is kept as "Own data" when the units switch.
46. **Sizes on the screen page** are shown in mm (in when imperial), like the aperture and
    d50; the shared feed editor keeps µm in metric mode.
47. **Measured points of Table 10.1** are drawn whenever the feed is King Table 10.1 unchanged.
48. **What-if chart** covers widths from 0.25 to 3 times the current width, as two stacked
    charts (efficiency in %, AUF), so each stays readable at 1366 × 768 and 125 % zoom.
49. **Factor bars.** A to F and G = Gc share one axis; A's bar label carries its capacity
    unit (t/h per m², or short t/h per ft²).
50. **Load book example** loads Example 10.1 in the units shown (width 0.8 ft, the value on
    the simulator form, Fig. 10.5). The page starts on the example in metric units, or on
    the stored feed when another page has stored one.
51. **Input ranges.** Aperture 1 to 250 mm, wire 0 to 50 mm, deck angle 0 to 45°, length
    0.5 to 20 m, width 0.05 to 10 m, bulk density 300 to 4,000 kg/m³; imperial limits are the
    same values converted.
52. **Amber card.** `Kpi(color="warning")` shows the value in Streamlit's orange, the
    Markdown colour nearest to amber (`TEXT_COLORS` in ui/theme.py).
