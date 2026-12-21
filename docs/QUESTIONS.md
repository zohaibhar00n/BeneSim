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

## P05 - partition curves and the hydrocyclone

53. **Full constants in the partition functions.** The book's 0.693 is ln 2, its 1.572 is
    ln(ln 4/ln(4/3)) = 1.5725 (cut to three decimals) and its 2.1972 is 2·ln 3. The prompt's
    tests (e = 0.5 at x = 1; the SI read from the curve equals the SI put in within 1e-6)
    hold only with the full values, so BeneSim uses them. The results change in the fourth
    significant figure at most (Example 4.5: lam 6.6886 either way; Example 10.2 unchanged
    to four figures). Please confirm.
54. **Simple mode.** The given curve applies to every particle type alike (no density
    correction; d50c_for_density does that when you need it), and the water splits like
    the bypass: a fraction alpha of the water goes to the underflow, as Rf does in Plitt's
    c = Rf + (1 - Rf)·e.
55. **Cut size with several particle types.** results["d50c"] is the cut size of the first
    particle type; results["d50c_types"] holds one per type. The card shows the first type
    and names it ("Cut size d50c, quartz"); the Table tab lists every type.
56. **Rf outside 0 to 1** (for example a spigot far too small for the solids) raises
    ValueError with a plain message. The what-if chart leaves those spigots empty.
57. **Book feed "King Fig. 10.8"** in the feed editor: 417.96 t/h at 66.9 % solids with an
    assumed ore density of 3.5 t/m³ (the book gives none). The editor adds the top mesh one
    root-2 step above 4,750 µm (6,717.5 µm); the model test and check EX-10.2 use 6,717 µm
    as the prompt says. The difference does not show in four figures.
58. **Check statuses.** EX-4.5 (tolerance 0.5 %) passes at 10.648 µm. EX-10.2 uses the
    prompt's 1 % reference tolerance: BeneSim's 258.5 t/h is 1.4 % above the book's
    254.8 t/h, so it shows "Differs, explained" with the note on the assumed ore density
    (the prompt's 3 % book limit is tested in tests/test_cyclone.py).
59. **Feed head input.** The head is given in m of slurry or as a feed pressure in kPa;
    head_from_pressure turns the pressure into a head with the feed's pulp density and
    g = 9.81 m/s² (the value of the settling module). The pressure input starts at 70 kPa,
    a round default (Example 10.2's 3.81 m is about 71.6 kPa with the assumed ore density).
60. **Simple-mode start values.** The simple mode starts on the curve that the Plitt model
    gives for Example 10.2, to four figures (Rosin-Rammler, d50c 243.7 µm, SI 0.1274,
    bypass 25.32 %), so both modes give the same products (lambda 0.7632 against 0.7631
    from the rounding). Example 4.5's quartz curve (logistic, 16.5 µm, 0.72, 18.5 %) sends
    almost all of the coarse Fig. 10.8 feed to the underflow (0.1 % solids in the overflow),
    so it is not the start; it is checked in EX-4.5 and tests/test_cyclone.py.
61. **What-if range.** Spigot diameters from 0.1 to 0.98 times Do (45 points); the d50c is
    that of the first particle type.
62. **Drawing proportions.** The prompt gives Dc, Di, Do, Du and h only. The drawing shows
    the cylinder one Dc long (at most half the height), the vortex finder reaching Di below
    the roof (level with the bottom of the inlet), and the overflow and inlet pipes a
    quarter and a half of Dc long. The page says so under the drawing. The drawing is stored
    for the report as kind "drawing" (polygons, lines, arrows and labels in metres), so the
    Word report (P12) can redraw it.
63. **Input ranges.** Dc 0.01 to 3 m; Di and Do 0.005 to 1.5 m; Du 0.005 to 1 m; h 0.05 to
    10 m; 1 to 200 cyclones; head 0.5 to 100 m; pressure 5 to 1,000 kPa; kS, kD and kL 0.01
    to 10; d50c 1 to 10,000 µm; SI 0.05 to 0.99 (the exponential sum needs more than 1/9 and
    shows an error below); bypass 0 to 95 %. The model also checks Du < Do and Di, Do,
    Du < Dc, and m from 0.5 to 1.0 in d50c_for_density.
64. **Units.** The page is metric only; the prompt asks for no imperial switch.
65. **Partition chart.** Sizes from the smaller of the finest representative size and
    d50c/10 to the larger of the top mesh and 10·d50c. The actual curve is solid and the
    corrected curve dashed in the same colour; the d50c point is violet. With several
    particle types each type gets its own colour.
66. **Mode switch.** The inputs of the hidden mode are kept, so switching back restores
    them. Load book example loads Example 10.2 in Plitt mode.

## P06 - crushers and the breakage function

67. **Jaw example feed.** The prompt gives no feed for the jaw example, and King's model needs
    a feed whose median is above the OSS. The page offers "Jaw example feed (GGS, 400 mm)":
    a Gates-Gaudin-Schuhmann feed with Dmax 400 mm and slope 1 at meshes 400, 300, 200, 150,
    100, 75, 50, 25 and 12.5 mm (median 200 mm). It is a demo chosen for this project, not a
    King feed; its meshes hold the reference sizes, so the Table tab shows the reference
    % passing (99.86 ... 22.23). Please confirm or give a feed you prefer.
68. **Example feed pulp.** Both example feeds are 100 t/h of dry solids (100 % solids) at
    2.65 t/m³, the feed editor's stated defaults. A crusher's product size does not depend
    on them.
69. **Load book example** loads the inputs of both crusher types and the example feed of the
    type chosen; the crusher type stays as it is. Switching the type swaps an example feed
    for the other type's example feed; a book feed, own data or a stored feed stays.
70. **PT limits.** PT must lie strictly between 0 and 1 (PT = 0 or 1 makes KU infinite or 0).
    The simple model (Eq. 5.40) does not use PT, but PT is still checked. The page's PT
    input runs from 0.50 to 0.99; it follows the ore type (Table 5.3) and can be typed only
    with "Own PT value".
71. **Median check.** The jaw warning compares the feed's d50 (PCHIP against ln size, as for
    D80) with the OSS. When the d50 lies below the smallest mesh the condition cannot be
    confirmed, so the page warns too.
72. **"% passing the setting".** Jaw: the model's P(OSS). Cone: the product's % passing at
    the CSS, read with the same PCHIP interpolation as P80 (new function
    models/sizes.py passing_at); "–" when the CSS lies below the smallest mesh.
73. **d* must be 0 mm or more**, so that alpha2 > alpha1 keeps d2 above d1.
74. **Finest class caught.** The last class has b = 1: when the cone catches all of it
    (c = 1, a CSS far below the feed's smallest mesh) nothing could leave, so the model raises
    a plain ValueError asking for a wider CSS or finer meshes.
75. **Rated capacity** is optional on both crusher types (empty = not checked); it is an extra
    keyword (capacity_tph) of crusher_jaw and crusher_cone. No capacities are typed in.
76. **Typical ranges.** alpha1, alpha2 or n outside King's typical ranges (0.5-0.95, 1.7-3.5,
    1-3) give an info note, not an error. Input ranges: OSS 1-1,000 mm, CSS 1-500 mm,
    alpha1 0.1-1.5, alpha2 0.5-6, n 0.5-5, d* 0-100 mm, K 0-1, n1 0.05-5, n2 0.1-10, rated
    capacity 0.1-100,000 t/h.
77. **Charts.** The breakage function chart is drawn for the cone only (the jaw model has no
    breakage function); the jaw gets a chart of P against D/OSS for both jaw models instead.
    The what-if runs from 0.5 to 2 times the current setting (31 points); a setting without
    an answer is left empty.
78. **Check statuses.** EX-5.2 (tolerance 0.5 %) passes at 0.14583 (book 0.1459). RG-5.1
    (tolerance 0.1 %) and RG-5.2 (1 %) have no book value, so they show "Reference".

## P07 - grinding mill: power, ball-mill product and Bond energy

79. **Stage stop.** The prompt asks to stop after stage 1. In UNATTENDED mode stage 1 (power
    and Bond) was tested and committed on its own ("P07 stage 1"), and stage 2 followed
    without waiting (docs/plans/P07.md).
80. **Mill volume.** Eq. 5.69 is used with 1/3 where the book prints 2 (as the prompt says),
    and (1 - r^3)/(1 - r) is written as 1 + r + r^2 with r = Dt/Dm: the same value, without a
    division by zero. With flat ends (Lc = L) Dt is not used.
81. **Rock media density** rho_m defaults to the ore density rho_S; it only matters when
    Jt > Jb. The page's example uses 3,500 kg/m³.
82. **Input limits.** Model: Dm and L above 0; Lc at least L; Dt from 0 to below Dm; E between
    0 and 1; U, phi_v from 0 to 1; densities above 0; Jb from 0 to Jt (plus the prompt's Jt
    0.05-0.5 and phi_c 0.4-1.0). Page: Dm 0.3-15 m, L 0.3-30 m, Lc 0.3-40 m, Dt 0-5 m, speed
    40-100 % of critical, Jt 5-50 %, Jb 0-50 %, E 0.05-0.95, U 0-1, phi_v 0-1, densities
    1,000-20,000 kg/m³, net power 0-50,000 kW, mixers 1-20, S1E 0-10 t/kWh, zeta1 and zeta2
    -5 to 5, K 0-1, n1 0.05-5, n2 0.1-10, F80 and P80 1-1,000,000 µm, Wi 0.1-100, tonnage
    0.1-20,000 t/h, efficiency multiplier 0.1-5. Please check that they suit your cases.
83. **No net power.** When delta <= 0 (near the critical speed with a large filling, e.g.
    100 % of critical at Jt = 50 %) the Morrell model gives no net power; BeneSim raises a
    plain ValueError instead of showing a negative power.
84. **Mill type.** One selector serves both models: the three curves of Fig. 5.24 for Kl, and
    for the Morrell constant K overflow = 7.98 and both grate types = 9.10. The simple model
    reads Kl at a loading of Jt x 100 %.
85. **What-if charts.** Speed from 50 to 95 % of critical (46 points); filling Jt from 15 to
    50 % (36 points) with the ball share Jb/Jt kept, so a ball mill (Jb = Jt) stays a ball
    mill. Points outside Fig. 5.24 (below 20 % loading) have no simple estimate and are left
    empty.
86. **Work index per short ton.** BeneSim multiplies by the exact factor 1/0.90718474 =
    1.1023 of models/units.py (the prompt's 1.102 rounded). The efficiency multiplier
    multiplies the Bond energy W; operating_work_index keeps the prompt's four arguments
    (no multiplier).
87. **Bond example.** The book's mill (Table 10.3, Fig. 10.12) has no work index, so Load book
    example loads the prompt's Bond test case: Wi 12 kWh/t, F80 10,000 µm, P80 100 µm,
    100 t/h (10.8 kWh/t, 1,080 kW).
88. **Ball-mill feed.** The example feed is Fig. 10.8 on the 15 meshes from 6,717 µm at
    254.8 t/h, with the Fig. 10.8 book feed's 66.9 % solids and 3.5 t/m³ (water passes
    through, so these do not change the product). The plain "King Fig. 10.8" book feed in
    the feed editor (417.96 t/h) gets the editor's root-2 top mesh of 6,717.5 µm instead.
89. **Ball mill.** The last class has k = 0 (SE set to 0). S1E must be 0 or more and the net
    power 0 kW or more (0 returns the feed). The what-if runs from 0.25 to 2 times the net
    power (36 points) and is not drawn at 0 kW.
90. **Take it from Mill power.** The button copies the Morrell net power of the Mill power
    settings (657.5 kW for its example); the ball-mill example itself uses the 616 kW of
    Fig. 10.12.
91. **Energy-law chart.** Product sizes from P80/10 up to F80 (120 points, log axes); each
    law's K is chosen so that it gives the Bond energy at P80 (bond_duty and law_constants in
    models/mill.py).
92. **Mill section.** A schematic: the shell is a circle of diameter Dm and the charge lies
    at rest below a level surface, with an area of Jt of the circle; no liners, lifters,
    toe or shoulder.
93. **UNCONFIRMED note.** The ball-mill tool shows "UNCONFIRMED - not in our PDF" as an
    st.info note above its cards and in its model notes; its equations are labelled
    "unconfirmed", except Eq. 5.11 and 5.52-5.53 from Prompt 6.
94. **Sections.** Mill power groups its charge inputs under "Charge" and Bond groups P80
    under "Product", besides Feed, Equipment, Operating conditions and Model, because these
    inputs fit none of the four.
95. **Switching tools.** The inputs of the hidden tools are kept. On the ball-mill tool the
    feed source and pulp inputs are kept too, but an edited sieve table returns to the
    chosen source's data after a switch (Streamlit drops a hidden table's edits); pasted
    Own data is kept.
96. **Check statuses.** T-10.3 (tolerance 0.5 %) shows "Differs, explained": 657.46 kW
    against the book's 616 kW. RG-6.1 (1 %, 386.67 µm) and RG-6.2 (0.5 %, 10.80 kWh/t) have
    no book value, so they show "Reference". Home now counts 6 of 15 checks passed (plus 4
    explained and 5 reference).

## P08 - flowsheet engine and the Flowsheet studio (unattended choices)

97. **Mixed feeds.** A unit with two or more inlets gets a mixed feed stream "<unit> feed" of
    its own, which the tear search may cut. King Fig. 10.1 then needs two tears (the mill
    product and the rougher feed), as the prompt asks; King tears streams 3 and 5.
98. **Plant balance with mills and crushers.** The prompt asks for the balance "by size, type
    and water" and for both templates to balance below 1e-9. A mill or crusher moves solids
    between size classes, so the balance by size adds the size change of each unit (its
    products minus its feed); the balance of each particle type and of water has no such
    term. Without it the circuits would show 4.6 % (grinding) and 24 % (crushing) by size.
99. **Recycle streams.** Every stream on a loop counts as a recycle and is drawn amber in the
    diagram (for the grinding circuit: cyclone feed, underflow and mill discharge); tear
    streams are dashed.
100. **Run button.** The grinding circuit takes about 0.25 s and its what-if five more solves
     (about 1.2 s), so the page solves on Run (inside st.status, cached). The first visit
     and Load book example solve at once; changed settings show a note until Run is pressed.
101. **Solver inputs.** The page offers the damping (0.05 to 1) and the largest number of
     passes (10 to 5,000); the tolerance stays at 1e-10.
102. **Template sizes.** The grinding circuit shows sizes in µm and the crushing circuit in mm
     (the crushing grid runs from 64 to 2.8 mm).
103. **Diagram positions and labels.** The positions of the units are drawing choices. Two
     streams between the same two units are drawn 0.1 units off centre on either side.
     Labels use Plotly's line break; mixed feeds are not drawn as arrows of their own.
104. **Check statuses.** RG-7.1 (238.4 %, 1 %) and RG-7.2 (89.4 %, 1 %) are reference values
     without a book value, so they show "Reference". Home now counts 7 of 18 checks passed
     (plus 4 explained and 7 reference).
105. **Unit inputs.** The page's input ranges for the units follow the Hydrocyclone, Grinding
     mill, Vibrating screen and Crushers pages; the sump target runs from 5 to 95 % solids.

## P09 - dense-medium separation of coal (unattended choices)

106. **ln 2 in forms 5 and 6.** King Table 7.1 prints 0.693 in the Rosin-Rammler forms 5 and 6;
     BeneSim uses ln 2 (as in P05, item 53), so every form gives Rc = 0.5 exactly at x = 1, as the
     prompt asks. The lambda relations keep the printed 0.415 and 2.411, so lambda for Ic 0.02
     is 39.22 and 39.43 as in the prompt; the Ic read back from every curve is within 0.08 % of
     the Ic put in.
107. **Curve names.** The prompt numbers the Table 7.1 forms but does not name them. The page
     calls them 1 Normal, 2 Log-normal, 3 Logistic, 4 Log-logistic, 5 Rosin-Rammler, 6 Reversed
     Rosin-Rammler, 7 Exponential sum, 8 Arctangent, 9 Logistic in x to the power n. Please
     replace them with King's names if they differ.
108. **Form 9 power n.** separate() has an extra keyword n = 2 (after size_unit) for form 9; the
     page shows "Power n of form 9" (0.1 to 10) only when form 9 is chosen.
109. **Ideal yield and ash.** The ideal is a perfect cut at the same cut density on the
     representative densities (all of a fraction to floats below rho50, none above, half at
     rho50); at 1.50 it is the washability's 83.43 % at 5.53 % ash. With the size effect on, the
     ideal uses the target cut density.
110. **Organic efficiency.** It uses the composite washability of the whole feed; when there is
     no clean coal (or its ash lies outside the floats curve) it shows a dash. yield_at_ash
     raises a ValueError for an ash outside the floats points (2.96 % to 13.58 %); it does not
     extrapolate.
111. **Cut density for a target ash.** The prompt's test (6.00 % ash at 1.548) needs a search;
     cut_density_for_ash() solves it between the lightest and heaviest representative density
     (1.299 to 2.500). The page does not show it.
112. **Representative sizes.** The representative sizes (mm) live in models/dense_medium.py
     (REP_SIZES_MM), not in the CSV, which keeps the four columns the prompt names. The
     washability CSV has a header size_1 to size_7 (Table 10.6a order).
113. **EPM in the what-if.** When the sharpness is given as an EPM, the what-if keeps the EPM
     fixed (Ic = EPM/rho50 at each cut density); when it is given as Ic, it keeps Ic fixed.
114. **Inputs and limits.** Cut density 1.20 to 2.50 t/m³ (a warning outside the data's 1.30 to
     2.17); Ic and EPM 0.0001 to 0.5; short circuits 0 to 50 % each. The ideal card shows
     "yield / ash" to fit the card width. The partition chart is drawn from 1.2 to 2.6 t/m³ at
     the target cut density; with the size effect on, the cut density of each size is in the
     Table tab.
115. **Check statuses.** T-10.6 (78.04 %) and RG-8.1 (83.04 %) are reference values without a
     book value (tolerance 0.1 %), so they show "Reference". Home now counts 7 of 20 checks
     passed (plus 4 explained and 9 reference).

## P10 - flotation: batch tests and a bank of cells (unattended choices)

116. **Size factor values.** BeneSim gives Phi(10, 20, 40 um) = 0.7755, 0.8375 and 0.4101; the
     prompt gives 0.7757, 0.8374 and 0.4100 (at most 0.03 % apart; 14.97, 60 and 92 um agree to 4
     decimals). The prompt names no tolerance for Phi; the test uses 0.1 %, as for the bank.
117. **Batch fit within 1e-6.** The printed data (5 decimals) carry a rounding of up to 5e-6, so
     fitting them gives Rinf 0.8999985 and K 0.7999931 (within 1e-5, not 1e-6). The test makes the
     data with Rinf 0.9 and K 0.8 (fitted back within 1e-6), checks that the printed values are
     those data to 5e-6, and fits the printed values within 1e-5.
118. **Minerals table.** Each mineral has a fast and a slow rate class; the rest (1 - fast - slow)
     has k = 0. Fractions of a mineral and feed % of the minerals must add to 1 (100 %) within
     1e-6, otherwise a plain error; fast + slow above 1 is an error.
119. **Grade format.** Concentrate and tailing grades show 4 significant figures with the unit
     "% metal" (0.1144 % metal), because one decimal would show the tailing as 0.1 %. Recovery and
     mass pull show 1 decimal.
120. **Metal recovery and mean residence time.** The card "Metal recovery" is the metal in the
     concentrate over the metal in the feed, over all minerals (with 0 % Cu in the gangue it equals
     the chalcopyrite recovery). "Mean residence time" is the mean of the cells; the total is in the
     card's help and the Table tab.
121. **Batch tool.** Its example is the prompt's test data (Rinf 0.9, K 0.8); its table sits in the
     "Feed" section; it has no book check (the Book check tab says so). fit_batch uses 1e-12 as the
     lower bound of Rinf and K (curve_fit needs closed bounds) and reports the RMS error and R2.
122. **What-if and size chart.** The what-if keeps the bank's total volume (cells x volume per cell)
     for 1 to 12 cells. The size chart runs from 1 to 200 um on a log axis; dpm and dp_max are
     inputs of the Model section (galena by default) and do not enter the bank.
123. **Input ranges.** Feed 0.1 to 10,000 t/h at 1 to 70 % solids; 1 to 50 cells of 0.1 to 1,000
     m3; concentrate 1 to 90 % solids; gamma 0.01 to 1; residence time from the tailing (default)
     or the feed flow. The edited tables are kept when the tool changes.
124. **Check RG-9.1.** One reference check on the Cu recovery (89.90 %); the 11.28 % Cu grade is in
     its note and in the tests. Home now counts 7 of 21 checks passed (plus 4 explained and 10
     reference).

## P11 - thickening and filtration (unattended choices)

125. **Lowest target underflow.** Design needs CM > CI, so the target underflow must lie above
     CI - psi(CI)/psi'(CI), the underflow at the maximum feed flux (598.8 kg/m3 for the gold ore,
     735.8 for coal refuse 1, 131.5 for coal refuse 2), and below the model's largest concentration.
     A target outside this range is a plain error (lowest_underflow). The prompt names no rule here.
126. **Search range of Wilhelm-Naide curves.** Eq. 6.19 has no natural end, so roots are searched up
     to 10 c0 (Richardson-Zaki: up to 1/rF). The root finder brackets on a geometric grid of 2,000
     points, then uses Brent's method; derivatives use central differences with a step of 1e-4 C.
127. **Coal refuse 2.** The prompt gives no test value for it. BeneSim finds its flux maximum at 16.4
     kg/m3, CI 30.09 kg/m3 and fmax 0.02125 kg/(m2 s) (1.836 t/(m2 day)); 100 t/h on 600 m2 is
     overloaded for it. Please check these against King Fig. 6.5.
128. **Units on the page.** Fluxes show in t/(m2 day); settling constants in mm/s; rF in m3/t (0.973
     m3/t = 0.973e-3 m3/kg); solid density in t/m3; viscosity in mPa s; pressures in kPa; the drum
     angle in degrees and its speed in rev/min. They are converted to SI at the inputs. The error of
     an overloaded thickener names the fluxes in kg/(m2 s), as the model does.
129. **Data set and own parameters.** Choosing a data set writes its constants into the model inputs,
     which are then locked; "Own parameters" unlocks them (starting from the last data set). A
     Wilhelm-Naide term with a = 0 is left out, so two-term data sets have a3 = 0.
130. **Thickener cards.** Design: fmax, area, diameter, CM and q. Rating: fmax, CD, underflow %
     solids, CM and q. The minimum area (solids/fmax) is in the help of the fmax card and in the Table
     tab. q shows in m/s in scientific notation (7.884e-5 m/s).
131. **Filter cards and drum.** Five cards: slope, intercept, alpha, Rm and the drum filtrate; the dry
     cake is in the card's help, the Table tab and the drum what-if (0.1 to 5 rev/min). The drum uses
     alpha and Rm of the test at the drum's own pressure drop (the prompt's k1 and k2). The example
     drum is the prompt's reference drum (2 m by 3 m, 120 degrees, 1 rev/min, 60 kPa).
132. **Scientific notation.** ui/format.py has a new fmt_sci (4 significant figures, "1.671e10"),
     used for alpha, Rm and q; results of 1e9 and more in the Table tab use it too. unit_symbol now also
     writes s/m6 as s/m⁶.
133. **Checks.** RG-10.1 is a reference value (fmax 0.09455 kg/(m2 s)); EX-6.2a compares the slope
     (26109 s/m6 against the book's graph reading 2.54e4, Pass within 3 %) and names the intercept in
     its note (17030 against 17160); EX-6.2b shows "Differs, explained" (alpha 1.671e10 against the
     book's 1.02e11). Home now counts 8 of 24 checks passed (plus 5 explained and 11 reference).

## P12 - report generator (unattended choices)
134. **Purpose of an item.** The prompt asks for a Purpose paragraph but names no source. Each tool page
     now stores its header sentence (a PURPOSE constant) in the report item; the paragraph is that
     sentence plus "Book reference: <the page's King reference>".
135. **Equation paragraphs.** Each report item's equation now stores "king", the "(King ...)" part of its
     label. The paragraph above an equation reads "King Eq. 4.43: Cut size"; a label without a King
     number (for example "Oversize factor B") is shown as it is.
136. **Results in Word.** The Results section has the results table and the figures, as the prompt lists.
     The other stored tables (size distributions, what-if tables) go to the Excel workbook only, to keep
     the Word report readable.
137. **Markup escaping.** uet_builder has no escape character. A literal "*" is replaced by the look-alike
     asterisk operator (U+2217) only when the builder would read it as bold or italic; "^{...}" and
     "_{...}" are left as superscripts and subscripts, which is what they mean in BeneSim's labels.
138. **Report page.** It is a non-tool page (like Help) in the Evidence section, with a link in the Home hero;
     it calculates nothing, so it has no Load book example button and no result tabs. It keeps the
     two-column layout, with four cards (items, figures, equations, book checks passed).
139. **Building.** "Build Word report" and "Build Excel workbook" run inside st.status; the download button
     that follows keeps the last file of the session (its help text gives the build time). Build again
     after changing the items or the cover. The abstract is prefilled once; "Write the abstract again
     from the facts" refreshes it.
140. **Logos.** assets/uet_logo.png and assets/dept_logo.png do not exist yet; copy the two logos there to
     have them used by default. An uploaded image replaces its default; an earlier report gives both.
141. **Excel styling.** ui/export.py imports streamlit, so reports/ cannot use it. Its styling (sheet
     names, number formats, bold grey header) moved to reports/excel_report.py, and ui/export.py now
     imports it; every public name of ui/export.py is kept.
142. **Pandoc and LibreOffice.** Pandoc is installed on this computer, so equations become Word equations;
     LibreOffice is not, so the page numbers of the contents show 00 until Word updates the fields.
143. **Comparison with the Book.** Each of the item's checks is one bullet: ID and badge text, quantity,
     book and BeneSim values with units, and the check's note. The Book Checks table shows "–" as the
     book value of reference checks.

## P13 - flowsheet builder (unattended choices)
144. **File of the unit library.** The prompt names models/units.py, but that file already holds the metric
     and imperial unit conversions of Prompt 4 and models/sizes.py imports it, so the library there would
     make a circular import. The library is models/unit_library.py; models/units.py is unchanged.
145. **Rate classes in circuits.** A Stream carries solids by size and particle type, not by rate class. If a
     mineral's rate classes were applied again at every bank, a recycled cleaner tailing would float like
     fresh feed. The flotation template therefore gives each rate class its own particle type (for example
     "chalcopyrite (k 1.5)"); this reproduces the prompt's values (8.429 t/h, 11.09 % Cu, 89.98 %). With one
     type per mineral the circuit would give 3.29 t/h at 31.1 % Cu. The flotation bank still accepts
     several rate classes per type, for a bank fed only fresh feed.
146. **Water rounding in flotation.** The cleaner is fed at the concentrate % solids (35 %), so its tailing
     water is a rounding error around 0 (the cleaner tailing comes out empty). models/flotation.py now
     counts a shortfall of the tailing water below 1e-9 x feed water + 1e-12 t/h as 0 instead of raising
     "too wet"; P10's results do not change.
147. **Passes.** The flotation circuit settles in 12 passes with BeneSim's tolerance of 1e-10 (the prompt says
     "about 11"); the test accepts 9 to 13.
148. **Size class of the flotation feed.** The Prompt 10 case has no sizes; the template's feed has one size
     class (all finer than 150 µm). The flotation model does not use the size, so the size chart is left out
     and P80 shows "–".
149. **Recycle of the flotation circuit.** "Recycle 0.706 t/h" is the cleaner tailing (0 t/h) plus the
     scavenger concentrate (0.7063 t/h); the circulating load of that template is this recycle over the fresh
     feed (0.71 %).
150. **Fig. 10.1 template.** The mills of King Fig. 10.1 are a "pass-through" unit (it wraps the existing
     `identity`); the splitters' first products are the classifier coarse and the concentrates. The feed and
     fractions are those of the Prompt 8 test.
151. **Library defaults the prompt does not give.** Splitter 0.5; sump target 60 %; thickener underflow
     50 % solids; separator by type: 0.5 for unnamed types and 0.5 of the water; dense-medium separator
     the Dense-medium page example (ρ50 1.50, Ic 0.02, form 3) with the water split like the solids; jaw
     crusher the Crushers page example (OSS 100 mm, PT 0.90); the cyclones, ball mill, screen and cone
     crusher the template values. Please change them if you prefer others.
152. **Thickener drier than its target.** When the feed is already thicker than the underflow target, all its
     water goes to the underflow and the unit warns (an error would stop recycles from their empty start).
153. **Builder tables.** Streamlit's editable tables cannot select a row, so a "Unit to edit" box picks the
     unit whose form is shown. "From unit" and "To" are typed (a unit name, or "product: <name>"), so that
     renaming a unit cannot break the table; Check names any unknown name. A unit's parameters are kept by
     its name.
154. **Builder feeds.** A feed's stream is "As loaded" (from a template or JSON file), the example feed (King
     Table 2.1 at 100 t/h, 60 % solids, 2.65 t/m³, with the editor's added top mesh), the stored feed, or
     the feed editor (one editor shared by the feeds that use it).
155. **Builder results.** The builder has no fresh-feed or product roles, so its cards are fresh feed,
     products, tear streams (t/h), passes and balance error; the size chart shows the feeds and products. It
     solves only on Solve (the page's Run button), and "Load book example" loads King Fig. 10.1.
156. **Automatic layout.** Units left to right in calculation order; recycles routed underneath, streams
     that skip a unit routed above; the first feed of the first unit on its left, other feeds and products
     above their unit (the last unit's first product to its right). The grinding and crushing templates keep
     their drawn positions.
157. **P14 - one results area.** "The Templates and Builder tabs share one results area" is read as one shared
     component (ui/plant_results.py) that both tabs show, not one panel below both tabs. Its tabs are Overview,
     Diagram, Sankey, Streams, Water balance and Convergence, followed by the Equations, Model notes and Book
     check tabs that the PAGE RULES ask for on every tool page. The old Table tab's tables moved to Overview
     (products, plant KPIs, unit results, what-if table), Streams and Convergence.
158. **P14 - cards.** The Overview cards are product, circulating load, product P80 (only when there is room for
     it), specific energy (with a mill), grade and recovery (with an assay) and the balance error; Passes moved to
     the status footer. The page tests were changed to this layout; every number they checked before (163.2 t/h,
     238.5 %, 400.4 µm, 103 passes, 89.4 %, 11.04 mm, 19 passes, 27.27 t/h, 150.0 %, 630.0 µm, 46 passes, 8.429 t/h,
     11.09 %, 90.0 %, 0.7063 t/h, 12 passes, 100.0 t/h, 379.9) is still asserted, now on a card, in the footer or in
     the report rows. The template card keeps the template's circulating load (its recycle streams over the fresh
     feed); the Plant KPIs table lists the prompt's circulating load of each tear stream. For the builder (no roles)
     the card is the tear streams over the fresh feed (King Fig. 10.1: 379.9 %), and the grade and recovery use the
     feeds' first assay and the first product.
159. **P14 - recycle links in the Sankey.** The prompt says recycle = tear stream. When the tear is the mixed feed
     of a unit (the flotation template tears "rougher feed"), no link is that stream, so the unit streams that
     enter the torn mixed feed are drawn as recycles. The water-added links have the kind "water".
160. **P14 - the ball mill's power.** The ball mill already reported "net_power_kw" in its results (Prompt 7), so
     models/mill.py is unchanged; unit_power reads that key. No other unit reports power.
161. **P14 - symbols.** Each unit's symbol outline is one polygon (so the report redraw keeps one shape per unit);
     the cyclone's neck line, the mill's axis, the crusher's V and the cell walls are "strokes", drawn in the
     report as well. The symbol is chosen from the unit-library type of the unit's function. Sump: a trapezoid
     wider at the bottom; crusher: an inverted trapezoid (wider at the top) with a V; a flotation bank always shows
     four squares.
162. **P14 - unit inspector.** Clicking a unit opens its (mixed) feed in the inspector, with the numbers the unit
     reported below; the selectbox lists every stream (with the mixed feeds) and every unit.
163. **P14 - water chart.** The water balance chart has two bars, water in and water out; the table lists each
     feed, each sump addition and each product.
164. **P14 - canvas kept.** streamlit-flow-component 1.6.1 installed without changing Streamlit, imports and works
     without internet (its frontend is bundled), so the Canvas view is kept and pinned. The round trip (spec ->
     canvas -> spec) is tested without a browser (tests/test_flowsheet_canvas.py); dragging in a real browser was
     not tried in this unattended run. Positions are stored in the spec under "positions" (pixels, saved in the
     JSON file) and do not count as a change that needs Solve. Edges are deleted with the right-click edge menu;
     edges to products or from feeds cannot be drawn on the canvas (use the tables). Recycle colours are not
     shown on the canvas, because that would need CSS styles.
165. **P14 - stream table formats.** The Streams tab uses st.column_config for the headers with unit symbols and the
     help texts, and the Styler of ui/format.py (fmt_table) for the numbers, so that every number still goes through
     ui/format.py (4 significant figures, thousands separators, % with 1 decimal).
166. **P15 - "largest adjustment 0.428 % points".** It is the largest change of a class fraction (adjusted minus
     measured, in % points) over the three streams; the largest change of the cumulative % passing is 0.221.
     `SizeBalance.largest_adjustment_pct` uses the class fractions, which gives the prompt's 0.428.
167. **P15 - negative adjusted fractions.** The method B adjustment can make a product's class fraction slightly
     negative (the demo overflow in the class 4750 to 3350 um), and that is why c goes above 1 there (the hollow
     point). The adjusted values are kept as they are (no clipping), so the balances still close exactly; their %
     passing is the plain cumulative sum. Only a negative reconciled feed fraction raises ValueError, because the
     model needs a real feed stream.
168. **P15 - full constants.** The fit uses efficiency_rr of models/cyclone.py (0.693 = ln 2) and SI comes from
     si_from_lam (1.572 = 1.5725), as everywhere else in BeneSim (QUESTIONS on Prompt 5). Only with the same
     curve as cyclone_plitt does the noise-free survey give kL = 0.362 within 1e-6. SI of the demo is 0.1282
     (0.1283 with 1.572), within the 0.5 % of the test.
169. **P15 - S(kS = 1).** It is computed with plitt_water_split (King Eq. 4.161) on the reconciled feed's phi, the
     same equation that cyclone_plitt uses; cyclone_plitt with kS = 1 itself could stop with Rf outside 0 to 1. The
     d50c and lam of the model come from cyclone_plitt with the calibrated kS, as the prompt says.
170. **P15 - fit start.** d50c starts from a linear interpolation in ln(d) between the first two neighbouring sizes
     (from fine to coarse) whose corrected values bracket 0.5; when none do, the geometric mean of the sizes.
     Points outside 0 to 1 stay in the fit when their class has f' >= 0.005 (the prompt only flags them).
171. **P15 - flow reconciliation defaults.** The grinding template starts from the survey of the prompt's test
     (160.0, 395.0, 560.0, 380.0, 166.0 t/h; that is the "Load book example"); the other templates and the Builder
     flowsheet start from their simulated solids flows (J = 0). Sigma starts at 2 % of each value; a stream
     simulated at 0 t/h (the cleaner tailing of the flotation template) gets 0.01 t/h, since sigma must be above
     0. The single-node example keeps the test's sigma 2, 1, 1. Sigma does not follow later edits of a measured
     value: the user edits both columns.
172. **P15 - cards.** The cyclone mode lists nine cards; they are shown in two rows (five, then four), each row
     within the 3 to 5 cards of the PAGE RULES. The flow mode has five cards: J (green or red), the 95 % value, the
     test result, the largest adjustment and the largest standardised adjustment.
173. **P15 - calibrated cyclone.** "Use calibrated cyclone" stores kS, kD and kL under the session key
     "calibrated_cyclone". The Hydrocyclone page (Plitt model, Model section) and the Cyclones expander of the
     grinding template show a "Calibration factors" choice (Entered values | Calibrated from survey) only once a
     calibration is stored; with the survey chosen, the three factor inputs are replaced by the stored values. The
     dimensions of the other page are not changed.
174. **P15 - paste.** "Use pasted data" reads lines of four numbers (mesh in um, feed, underflow, overflow % passing)
     separated by commas, semicolons, tabs or spaces and skips the other lines (models/calibrate.parse_survey_text).
175. **P15 - check CAL-1.** A check has one number, so CAL-1 computes 1 + the largest relative error of kS, kD and kL
     and expects 1 within 1e-6.
176. **P16 - Project menu place.** Streamlit always draws the page navigation at the very top of the sidebar, so
     the "Project" popover sits directly under the navigation links, above the report and case counts. It is drawn
     after the page so that Save knows the keys of the page's buttons.
177. **P16 - what a project file holds.** Settings are every session value whose key starts with a page prefix
     (the page file's name and "_") and that is plain JSON. Buttons, download buttons, file uploaders, table
     editors and chart selections are never saved, because Streamlit does not let a session value set them; a
     table edited in a data editor therefore opens with its starting rows. Widget values of a page that was not
     open at the last run are not in the session (Streamlit forgets them), so they are not saved either.
178. **P16 - flowsheets in the project.** The builder gets a "Keep in project" button that stores its flowsheet
     under its title; "Start from" lists the project's flowsheets as "Project: <title>".
179. **P16 - demo feeds.** The demo project's two book feeds are stored as "Demo: King Table 2.1" and "Demo: King
     Fig. 10.8" (with the stated pulp settings of the feed editor), so they do not hide the book feeds of the same
     data in the Library and the feed editor.
180. **P16 - imported feeds.** The CSV import asks for the pulp (solids 100 t/h, 60 % solids, 2.65 t/m3 to start,
     the defaults of the feed editor) because the CSV holds only mesh_um and percent_passing.
181. **P16 - user minerals.** Assays, magnetic susceptibility and flotation rate classes of a user mineral are free
     text (e.g. "Cu_pct=34.63"); they are saved with the project under the Library page's settings. The Library
     shows them but no tool reads them yet.
182. **P16 - case comparison.** Cases of one tool are compared; the first chosen is the base. A difference is given
     in the row's unit (percentage points for a value in %) and in % of the base value; text values get none. Overlay
     charts are drawn for every line or bar chart that all chosen cases stored with the same title and axes; each
     case has its own colour and its series differ by dash style (solid, dashed, dotted, dash-dot).
183. **P16 - circulating loads.** The demo cases give 193.7, 238.5 and 278.8 % (the prompt's 238.4 and 278.7 are
     within the 1 % of the test; the unrounded values are 238.45 and 278.76 %). 163.2 against 120 t/h gives +44.70
     points and +23.07 %.
184. **P17 - unit library file.** The prompt names models/units.py as the unit library; the library is
     models/unit_library.py (models/units.py holds the metric and imperial conversions of Prompt 4), so the
     targets read models/unit_library.py.
185. **P17 - chosen feeds of the units.** Each unit type of the library is studied on one feed: the grinding fresh
     feed (splitter, sump, ball mill, thickener, separator by type, pass-through), the crushing fresh feed (screen,
     cone crusher), King Fig. 10.8 at 417.96 t/h (both hydrocyclones), the jaw example feed (jaw crusher), the
     King Table 10.6 coal (dense-medium separator) and the Prompt 10 flotation feed (flotation bank). The page also
     offers every feed of the project's library.
186. **P17 - coal feed of the dense-medium unit.** One particle type per Table 10.6b density fraction (representative
     density, ash %) in the composite proportions, over the Table 10.6a size fractions (limits 76.2 to 0.075 mm, as
     in Prompt 9), 100 t/h dry. The unit acts on density only, so the floats give the same 83.04 % yield and
     5.53 % ash as the Dense-medium page.
187. **P17 - parameter ranges.** Unit parameters keep the ranges of the unit library (the screen width of Example
     10.1, 0.244 m, is allowed down to 0.05 m as on the Screen page; the jaw OSS up to 1,000 mm as on the Crushers
     page); tool models use the ranges of their pages. Chosen here as input limits: feed rates from 1 % to 10 times
     their starting value; thickener solid density 1 to 8 t/m3, target underflow 1 to 3,000 kg/m3, area 1 to
     100,000 m2; drum 0.1 to 10 m by 0.1 to 20 m, 1 to 359 deg, 0.01 to 20 rev/min, 1 to 100 kPa; dense-medium
     short circuits 0 to 0.5. A value outside its range is "no result".
188. **P17 - grid result.** grid() returns a Grid with values (the 2-D array, rows = first input), the two value
     lists and the notes of the points without result.
189. **P17 - tornado.** The swing is |metric at high - metric at low|; an input without a result on one side is
     listed last; a base case without a result stops the tornado with a plain error. Whole-number inputs (number
     of cells, mixers) are rounded, so a 10 % step of 4 cells changes nothing.
190. **P17 - live or Run.** Single models and units update live, except the two-way map; the map and every
     flowsheet study run on the primary Run button inside st.status and stay shown until an input changes.
     Points: sweeps 11 (3 to 41) for single models, 5 (3 to 11) for flowsheets; maps 7 x 7 (up to 15 x 15) and
     5 x 5 (up to 7 x 7). The map shows the time left after its first row.
191. **P17 - goal seek.** The tolerance in the input is 1e-10 (single models) or 1e-6 (flowsheets) of the search
     range; the target value starts at the base case's value. The book example of the page is the Bond goal seek
     of the Prompt 17 test (Wi 12 kWh/t, F80 10,000 um, 10.8 kWh/t, P80 50 to 500 um -> 100.0 um), registered as
     check SENS-1 (a reference value, as the prompt gives no King value).
192. **P17 - circulating load of a flowsheet.** Templates use their recycle streams (as the Flowsheet studio's
     summary); builder and project flowsheets use their tear streams. The grinding circuit gives 193.7, 238.45 and
     278.8 % at 120, 163.2 and 200 t/h, and the goal seek of 238.4 % gives 163.15 t/h (within the 0.5 % of the test).
193. **P17 - % passing a size.** The size starts at the middle mesh of the feed's size grid and can be typed on the
     page; P80 and % passing results are left out for one-size-class feeds (flotation).
194. **P17 - shared constants.** The jaw example feed (GGS, Dmax 400 mm, slope 1, nine meshes) moved from the
     Crushers page to models/crusher.py, so the page and the targets use the same numbers. The contour maps use a
     one-hue teal scale (ui/theme.py CONTOUR_SCALE, with two new teal shades).

## P18 - liberation (unattended choices)
195. **P18 - Simpson's rule (Eq. 3.13).** The mean grade is the integral of 1 - P(g) from 0 to 1, with P at g = 0,
     0.1, ..., 1.0 taken from Eq. 3.9: P(0) = L0 and P(1) = 1 - L1 (the liberated mineral is the step at g = 1).
     This gives the book's 0.281 for Table 3.1 (0.2805); taking P(1) = 1 would give 0.277.
196. **P18 - boundary at dp1 = Dlib.** The prompt's cases are dp1 < Dlib, Dlib < dp <= dp1 and dp <= Dlib < dp1;
     a parent exactly at the liberation size uses the first case (dp1 <= Dlib).
197. **P18 - progeny at the parent size.** am_boundaries accepts dp = dp1 (gu = gl = g1, the end of the attainable
     region), but the progeny distribution needs dp below dp1 and raises a plain ValueError otherwise.
198. **P18 - no liberation.** When gl >= 0 and gu <= 1, L0 = L1 = 0 and the progeny are the beta distribution of chi
     between gl and gu; gM is then their mean gl + (gu - gl) a/(a + b), and aM, bM are not used.
199. **P18 - printed delta.** am_boundaries and progeny take an optional delta in place of Eq. 3.32, to show that the
     book's printed 0.243 gives the same gu and gl in Example 3.2 as Eq. 3.32's 0.485.
200. **P18 - grade-class feed.** The 12 class fractions are used as mass fractions of the solids. Particle type names
     are "Liberated gangue", "Grade 0.0-0.1", ..., "Grade 0.9-1.0" and "Liberated <mineral>". The page starts with
     galena 7.5 t/m3 (King Ex. 9.2) and gangue 2.65 t/m3, as in data/minerals.csv, on the size distribution and flow
     of the example feed (King Table 2.1, 100 t/h, 60 % solids) or of any stored feed.
201. **P18 - liberated feed in the builder.** "Use as feed" stores the feed in the feed library as "Liberated feed"
     (so it is saved with the project and listed in the Library); the builder's new Stream choice "Liberated feed"
     reads that entry.
202. **P18 - starting values.** The beta inputs start at L0 0.2 and L1 0.1 (Table 3.1) with gM 0.25 and standard
     deviation 0.1 (the prompt's beta-parameter test); their overall mean is 0.1 + 0.7 x 0.25 = 0.275, the true mean
     of Example 3.1. Load book example sets Table 3.1 with the typed mean 0.275 and Example 3.2 at 53 um with a and b
     as in the example; the page otherwise starts in BeneSim's default a, b form.
203. **P18 - chart range.** The Andrews-Mika chart runs from a tenth of the smaller of dp and Dlib up to dp1, with
     gu and gl held between 0 and 1; the Table tab lists the unheld values at root-2 steps.

## P19 - magnetic separation (unattended choices)
204. **P19 - file of the drum unit.** The prompt names models/units.py; the unit library is models/unit_library.py
     (models/units.py holds the metric and imperial conversions of Prompt 4), as in P13 and P17. The model of the
     unit, magnetic_drum, is in models/magnetic.py; the library entry is "magnetic_drum".
205. **P19 - kappa_p of Eq. 8.29.** The prompt writes 1 + N kappa_p without defining kappa_p; BeneSim takes the
     volume-weighted kappa_p = sum of v_i kappa_i, which gives the prompt's Vm/vp = 0.02941 for 2 % magnetite
     (kappa_p = 0 would give 0.03000). N is the prompt's 0.333, not 1/3.
206. **P19 - g.** The prompt does not give g; BeneSim uses 9.81 m/s2, as models/settling.py and models/cyclone.py.
     With it the drum reference reproduces fm 8.422e5 N/m3, the critical speed 52.80 rev/min and the angles 14.83,
     -15.80, -11.68 and 44.18 degrees to 0.005 degrees. (9.80665 gives 39.30, 14.83 and -15.81.)
207. **P19 - 39.28 or 39.29 degrees at 30 rev/min.** With full precision the 2 % particle at 30 rev/min leaves at
     39.286 degrees, which the page shows as 39.29; the prompt prints 39.28. The prompt's rounded Vm/vp = 0.02941
     gives 39.282, so the difference is rounding inside the prompt's calculation. The test checks 39.28 with the
     prompt's 0.02941 (to 0.005 degrees) and 14.83 and -15.80 with the full-precision particle; its tolerance was
     not widened. Please confirm 39.286 is acceptable.
208. **P19 - gradient of H2.** The prompt gives H2 near the wire (Example 8.1); BeneSim differentiates it:
     dH2/dr = -(4w/r)(w + H0 cos 2phi) and (1/r) dH2/dphi = -4 w H0 sin 2phi/r with w = Hs a^2/r^2; fm is mu0 times
     the length of this gradient. At phi = 0 this is the prompt's -3.327e10 A2/m3.
209. **P19 - Example 8.2 parts.** The air gap and the iron share the core cross-section 5 cm x 4 cm; the iron path
     is the whole 60 cm path less the gap (0.598 m), and the gap has mu_r 1.
210. **P19 - detachment beyond -1 and +1.** sin(phi_d) >= 1 goes to the magnetics and is drawn at 90 degrees; a
     value below -1 is drawn at -90 degrees (the particle leaves at once) and goes to the tailing when phi_T is above
     -90 degrees.
211. **P19 - particle types on the drum.** A type with props "chi" (m3/kg) has kappa = 1000 x density (t/m3) x chi
     and Vm/vp of Eq. 8.26; a type with props "grade" (Prompt 18) uses Eq. 8.29 with the grade as the volume
     fraction of the mineral of kappa "kappa_mineral"; "chi" wins when a type has both; a type with neither is
     non-magnetic (Vm = 0) and so leaves at phi_d <= 0, which is the tailing for phi_T above 0. The water splits
     like the solids (each product keeps the feed % solids), as in the dense-medium unit.
212. **P19 - drum feed and what-if.** The product split uses the King Table 3.1 grade classes as magnetite in gangue
     (the page's mineral and gangue densities, 5180 and 2650 kg/m3) on the King Table 2.1 sizes at 100 t/h and 60 %
     solids, or any stored feed. The Sensitivity studio's drum target uses the same grade classes on the grinding
     fresh feed. The what-if runs from 0 to 150 rev/min (an input). The detachment chart runs from 0 to twice the
     content that stays on the drum (at least 10 %, at most 100 %); its zones are the runs of contents that go to
     the same product, with the edges halfway between two chart points.
213. **P19 - capacity inputs.** Eq. 8.49 needs the bulk density and the thickness of the layer on the drum; the
     prompt gives neither, so the page starts at 1600 kg/m3 (the screen's bulk density) and 10 mm (an assumed
     value). The capacity is shown in kg/s and t/h per metre of drum width in the Table tab.
214. **P19 - WHIMS.** The prompt gives RM against ML/M50 but not the formula of ML (where Dobby and Finch's beta 1.8
     appears), so the WHIMS tool takes ML as an input in the unit of M50 and starts at ML = M50 (50 %); beta is only
     quoted in the Model notes. The WHIMS has no book check (the prompt registers none).
215. **P19 - force tool.** The susceptibility is typed as kappa, or as density and chi (Eq. 8.25); chi starts at
     1.36e-3/5180 m3/kg so both give Example 8.1's force. The force chart runs from the wire surface to 5 wire radii
     on a log axis; the second chart shows H2 around the wire (0 to 180 degrees) at the chosen distance.
216. **P19 - chart zones.** Line charts can carry shaded zones ("bands", horizontal or vertical) in the stream
     colours, 12 % opaque; the report redraws them. Magnetics are teal, middlings amber and tailing blue (first,
     second and third product).
217. **P20 - unit file.** The prompt names models/units.py for the "jig" unit; that file holds the unit conversions,
     so the jig unit type is in models/unit_library.py (as in P13, P17 and P19), calling jig() in models/jig.py.
218. **P20 - "no velocity profile".** With no velocity profile the integrals are not weighted (v = 1, a batch jig);
     this gives the prompt's Fig. 7.7 split (yield 0.1785, recoveries 0.0647 and 0.7412). The continuous jig is a
     switch with kappa; kappa is limited to 0-1 (1 = linear profile), as the prompt gives no range.
219. **P20 - velocity weighting.** In the continuous jig v(h) weights the scaling integrals (the flow-weighted mean
     of C_i is Cf_i) and the split integrals; the exponent's integral of rho_bar is not weighted. This gives the
     prompt's kappa 0.5 values (yield 0.7219, recoveries 0.9992, 0.9926, 0.8546, 0.1545).
220. **P20 - mixed zone and integrals.** The split integrals come from the cumulative Simpson integral (the same rule
     as scipy's cumulative_simpson, written out so that a sharp bed iterates in well under a second), read at
     hs - delta and hs + delta by linear interpolation; the mixed zone is cut off at the bottom and the top of the
     bed, and delta is limited to 0-0.5. The iteration stops after 20,000 passes with a warning if rho_bar has not
     settled (none of the tests comes near).
221. **P20 - jig unit.** Defaults are the Fig. 7.7 values (alpha 0.02, cut 0.8, no mixed zone, batch); the water
     splits like the solids, and a feed without solids goes to the heavy product. A particle type absent from the
     feed has no recovery (NaN on the page, 0 in the unit). The Sensitivity studio feeds the jig the King Table
     10.6 coal (its 10 density fractions are the components).
222. **P20 - page.** The fractions in the components table are by volume or by mass (switch); BeneSim scales them to
     add up to 1 and says so. The profile chart has h on the x axis with the heavy product, mixed zone and light
     product shaded; a second chart shows the mean density of the bed. The cards are the light and heavy yields
     (by mass), the lightest component to the light product and the heaviest to the heavy product. RG-13.1 has no
     book value (the prompt gives the Fig. 7.7 values), so it shows as a reference value.
223. **P21 - tabs or tool control.** The prompt asks for "tabs Bubble rise | Collision and attachment | Froth"; the
     result tabs (Charts, Table, Equations, Model notes, Book check) are fixed by the PAGE RULES, so the three tools
     are a "Tool" control above the settings, as on the Magnetic separation page.
224. **P21 - icon.** The prompt gives the page the icon bubble_chart, which the Flotation page already uses; both
     keep it, as the prompt asks.
225. **P21 - Load book example.** One press loads Example 9.1 (a clean 0.5 mm bubble), Example 9.3 and the froth
     reference case. Example 9.2 is the same bubble with 5 particles on it: type 5 in "Particles on the bubble"; the
     Table tab lists all four book bubbles with their book values. Example 9.3's Ub is the book's 0.016 m/s, typed in
     the Collision tool (not taken from the Bubble rise tool). Detachment is off (ED = 0) in the example; switched on
     it starts at dp,max = 200 um (assumed).
226. **P21 - froth grid and streamlines.** The stream function uses 160 cells across the cell depth and as many per
     unit of height; 41 weir streamlines (Psi from alpha to 1) are traced and integrated by Simpson's rule. The upward
     gas velocity on a streamline is kept above 1e-9 so that the trace never divides by zero at the corners. tau' of
     the reference froth runs from 0.1992 to 0.8921 (prompt 0.199 to 0.888, within 1 %).
227. **P21 - the streamline chart.** The streamlines of King Fig. 9.15 are the contour lines of Psi, so the chart is
     a contour map of Psi (every second grid point) with the weir lip marked; contour charts can now name their
     marked point (the Sensitivity studio keeps "Base case"), also in the report.
228. **P21 - sending gamma.** "Use this gamma in Flotation" keeps gamma in the session (ui/state.py). The Flotation
     page takes each newly sent gamma once into its gamma input (at least 0.01, the input's lowest value) and shows
     the last one under the input. In the flowsheet builder a flotation bank that is new (not in the loaded
     flowsheet or template) starts with the sent gamma; the banks of a loaded flowsheet keep their own values.
229. **P21 - Flotation model notes.** The note "King's froth model (Sec. 9.7) is not built" on the Flotation page
     now says that the Bubbles and froth page computes gamma and can send it.

## P22 - book checks page, design review and demo readiness (unattended choices)

230. **Book checks page: Run first.** The prompt's "Run all checks" button runs checks.run_all() inside st.status;
     until it is pressed the page shows an empty state. The results stay for the session (they are not saved in a
     project file). The cards count all checks; the table follows the filters. "Difference" is BeneSim against
     the book value, or against the expected value where the book prints none. The tabs are Table and Charts (the
     page has no equations or model notes), and Add to report takes every check into the report.
231. **Tool of a check.** Each page in ui/registry.py now lists the IDs of its book checks (PageInfo.checks); the
     Tool column is the first page that lists a check. EX-10.2 shows as Hydrocyclone (the Mass balance page shows
     it too). SENS-1 (P17) is registered as well, so there are 40 checks: 14 Pass, 7 Differs explained, 19
     Reference, 0 Fail. No check of the prompt is missing; EX-6.1 is not expected, as E1 was not built.
232. **Equations from docstrings.** Home counts the King equation numbers cited in the docstrings of models/ (154);
     before P22 it counted every citation in the files (157), including comments and check notes.
233. **Book badge after the example.** No page showed it (book_badge was never called). ui/layout.example_badge now
     shows it under the cards while every value that Load book example set is unchanged, for the check of that
     example: Settling EX-4.1b (BeneSim's default Karamanev form, so amber "differs by 11.8 %"), Hydrocyclone
     EX-10.2, Crushers RG-5.1 (jaw) or RG-5.2 (cone), each template its own check, Mass balance MB-1 and MB-2;
     none for the cyclone survey (CAL-1 is a noise-free survey, the demo survey is not), WHIMS, batch flotation
     and the simple cyclone mode. A check without a book value shows the blue "Reference value" badge.
234. **Flowsheet what-if on a button.** The prompt asks for slow what-if charts on a button: the what-if feed rates
     (five more solutions of the circuit, 1.5-2 s) now run on "Run what-if" on the Overview tab, so the page opens
     in under 2 s. tests/test_flowsheet_page.py now presses that button before it checks the report's what-if
     charts; its expected values are unchanged.
235. **Goal-seek target without limits.** "Target value" in the Sensitivity studio keeps no fixed min and max,
     because it takes any result of any target (kWh/t, %, t/h, um).
236. **Tour.** The tool page of the tour is the Hydrocyclone (the demo's first tool).
237. **Corrections wording.** The prompt gives no equation number for the cone-crusher condition, so the Help line
     names it "Cone crusher".
238. **Not seen on a screen.** The look at 1366 x 768, at 125 % zoom and in dark mode, overlapping chart labels and
     the Wi-Fi-off test need a browser and a person; docs/DEMO.md puts them in the rehearsal.
239. **Cached CSV.** The models stay free of Streamlit: the pages wrap the book-table readers with st.cache_data.

## P23 - user guide, report notes and hand-in (unattended choices)
240. **Cover logos renamed.** The two pictures in assets/ are clearly the UET logo ("uet logo.png") and the
     department logo (1000292132.png); they are now assets/uet_logo.png and assets/dept_logo.png (git mv), the names
     the Report page looks for, so reports have their cover logos. This closes open question 2 of P22.
241. **A page test followed the logos.** test_report_page_with_two_items expected the "no logos" warning, which was
     only true while the logo files were missing. It now expects that warning exactly when the files are missing;
     the warning itself is still tested by test_without_logos_and_pandoc_warns. No book value changed.
242. **Clean-install folder inside the project.** AUTOPILOT.md forbids deleting anything outside the project folder,
     so the temporary copy for the clean-install test was made in BeneSim/_clean_install_tmp (not tracked by git)
     and deleted afterwards, instead of in the system's temp folder.
243. **Scripts in tests/.** The checks table of docs/REPORT_NOTES.md is written by tests/make_report_notes.py and
     docs/sample_report.docx by tests/make_sample_report.py, next to tests/make_demo_project.py. A test checks that
     the notes hold the current table.
244. **Sample report contents.** The demo steps of docs/DEMO.md that have Add to report: Hydrocyclone (Example 10.2),
     the grinding circuit, the cyclone survey calibration and the Sensitivity goal seek, after Load demo project.
     Only the report title was typed; the other cover fields keep their placeholders ([Course code], [Supervisor
     name]) for you to fill in.
245. **Screenshots.** The guide and the README point to docs/screenshots/<name>.png; the folder does not exist yet
     and the list of pictures to take is at the end of docs/USER_GUIDE.md.
246. **Nested helpers.** Five small functions inside other functions (and one test fixture) got one-line
     docstrings; reports/uet_builder.py is left without them because it must stay identical to the kit file.

247. **Every package pinned.** A second clean install failed: pip picked lxml 6.2.1 (needed by python-docx), released
     after the first install, which has no Windows wheel for Python 3.14 and cannot be compiled without build tools.
     requirements.txt now also pins the 42 packages that the direct ones need, at the versions of the tested .venv
     (lxml 6.1.3), so every new install gets the tested set.

## P24 - animations and the starting animation (unattended choices)
248. **Plan not shown.** The prompt says to show the plan before writing any file; unattended, the plan is in
     docs/plans/P24.md and the work went on.
249. **SVG as a data URI.** Streamlit 1.67 cleans st.html with DOMPurify's HTML profile, which drops `<svg>`. The
     intro's SVG is therefore a base64 data URI inside the intro's CSS: still inline, offline and without JavaScript.
     The SVG's own `xmlns="http://www.w3.org/2000/svg"` is a name, not a link, and is inside the base64 text; the
     intro markup holds no "http".
250. **Skip.** A click anywhere (also on "Skip") hides the overlay through CSS `:active` with a 9999 s transition delay
     (no checkbox, as the overlay is drawn as pseudo-elements). If a browser does not keep it hidden, the intro
     still ends by itself at 3.3 s, as the prompt allows.
251. **Browser session.** The intro shows once per Streamlit session: reloading the browser tab starts a new
     session and shows it again; "Reset all" and "Replay intro" also show it.
252. **Settling race.** The prompt says "particles of the chosen sizes"; the page has one size, so the race shows
     this particle and particles of half and twice its size (same solid, fluid and method). The column is 1 m deep,
     a drawing choice and not a model input; the frames run until the slowest particle reaches the bottom.
253. **Spigot range.** The 8 spigots run evenly over the what-if spigots (0.1 to 0.98 times Do) that have a Plitt
     answer; the partition curve drawn is that of the first particle type at the size classes.
254. **Powers, alphas and cuts.** Grinding: 8 net powers from 0.25 to 2 times the current one (the what-if range).
     Jig: 8 values of α from 0.001 to 0.5 m³/kg, the "poor" and "very sharp" values of the α help text, spaced
     evenly on a log scale. Dense-medium: 1.30 to 1.90 t/m³ in steps of 0.05 (13 frames, from the what-if runs).
255. **On request.** The jig animation and the flowsheet replay sit behind a toggle, because they take up to 0.56 s
     and 0.2 s, beyond the 0.3 s the prompt allows for opening a page.
256. **Replay data.** FlowsheetResult.pass_flows keeps (solids, water) in t/h of every stream after each pass (the
     tear streams included); it is only recorded and changes no result. The replay labels show solids and % solids
     (P80 is not stored per pass). models/plant.convergence_frames picks up to 40 evenly spaced passes, the first
     and the last always, with the circulating load defined as in plant_kpis.
257. **Design test.** tests/test_design.py allowed `<style` only in ui/style.py; it now also allows ui/motion.py, as
     the prompt says. No expected value changed.
258. **KPI count-up.** st.metric cannot count up without JavaScript, so the cards stay as they are (allowed by the
     prompt).
259. **Not seen on a screen.** The motion, the intro at 1366 x 768 and 125 % zoom and the dark theme were checked
     only by code and AppTest (AUTOPILOT.md rule 8); please watch them once (docs/DESIGN_REVIEW.md, Motion review).

## P25 - BeneSim 2.0 interface (choices and changed tests)

260. **Kit installed by hand.** `git apply --3way` of kit_assets/ui_v2/ui_v2.patch failed on every file: the patch
     mixes CRLF and LF line endings, and P24 changed app.py, ui/charts.py and ui/layout.py after the hand-in it was
     made on. Each file was merged with `git merge-file` (base: the hand-in 461d477; mine: P24; theirs:
     kit_assets/ui_v2/files/). ui/layout.py, ui/style.py and app_pages/home.py merged cleanly. Two conflicts: app.py
     takes the kit's `st.navigation(..., expanded=True)`; ui/charts.py keeps P24's animated charts and adds the kit's
     `share_bar_chart`. The .streamlit/config.toml hunks were applied by script (the file was unchanged since the
     hand-in). A check confirmed that every line the kit adds and every line P24 added is in the result.
261. **Headline in one place.** The Home hero headline is `APP_HEADLINE` in ui/about.py, so the page and the tests
     read the same text.
262. **Changed interface tests (Stage A; the prompt names each one).**
     - tests/test_app_smoke.py::test_app_runs: Home's first title is the hero headline (was "BeneSim"); the cards
       are Tools, Equations, King chapters, Checks failing (were Tools available, Book checks passed, Chapters
       covered, Equations implemented).
     - tests/test_app_smoke.py::test_demo_project_and_reset_from_every_page[Home] and
       tests/test_motion.py::test_every_page_runs_with_animations_on_and_off[Home-on/off]: Home's first title is
       the hero headline.
     - tests/test_book_checks_page.py::test_home_figures_come_from_the_code: the hero numbers, with "Checks failing:
       0 of 40" instead of "Book checks passed 14 / 40" (which read as 26 failures).
     - tests/test_book_checks_page.py::test_book_badge_shows_while_the_example_is_loaded: an explained difference is
       now the blue info badge "Example 10.2: explained difference of 1.4 % - see Book check" (was the orange
       "Differs from King Example 10.2 by 1.4 %"); the badge helper also finds this wording.
     - tests/test_design.py::test_css_is_short_and_only_in_style: the CSS is in ui/benesim.css, at most 250 lines,
       without "<" and without hashed class names (was: at most 60 lines inside ui/style.py).
     No engineering test and no expected value changed.
263. **Duplicate card-row key (bug in the kit, found by the tests).** The kit's kpi_row names its row after a hash
     of the card labels. The Flowsheet studio shows the same plant cards in the Templates and the Builder tab, so
     both rows got the same key and Streamlit stopped the page after Solve in the Builder
     (tests/test_flowsheet_page.py::test_builder_starts_from_a_template). kpi_row now takes an optional `key`
     (default: the label hash, as in the kit) and the plant results pass their tab prefix. The test was not
     changed, and its AppTest timeout was not raised: it was not a timeout.
264. **Screenshot tool.** tools/ui_screens.py (the copy; kit_assets is unchanged) now opens the browser with
     "reduced motion": every page.goto starts a new Streamlit session, so P24's once-per-session intro covered
     the pages at 1366 px. Reduced motion leaves out only the intro and the entrance effects (P24 design). It also
     waits for the page title before waiting for the run to end; it had photographed the loading skeleton.
     Playwright 1.65.2 is installed in .venv only (not in requirements.txt). docs/ui_review/ is in .gitignore.
     Stage B added --select "Label=Option", --tab and --scroll, to photograph each flowsheet template and panels
     lower on a page.
265. **Mill filling what-if (Stage B 1).** models/mill.py `_charge` compares `Jb > Jt*(1 + 1e-9)`; the grinding page
     uses `min(Jb/Jt, 1)*Jt_new` for the what-if fillings only. The main result keeps the Jb typed in, so Jb above Jt
     still shows the plain error (tests/test_grinding_page.py caught a first version that clamped it there too).
     New tests: test_grinding_page.py::test_filling_what_if_has_no_gaps (Morrell net and gross at every point from
     15 to 50 %) and test_mill.py::test_ball_filling_equal_to_the_charge_in_floating_point. The 40 book checks are
     unchanged.
266. **Balance error card (Stage B 2).** ui/format.fmt_balance_error: "below 1e-9 (closed)" under 1e-9, otherwise 2
     significant figures written like fmt_sci ("3.2e-6"). Changed interface tests:
     test_flowsheet_page.py::test_grinding_example and ::test_builder_example_checks_and_solves read the card as a
     number (`float(...) < 1e-9`); they now compare it with "below 1e-9 (closed)", which the card shows only when
     the error is below 1e-9, so they check the same thing.
267. **Flowsheet diagram (Stage B 3).**
     - Labels: Plotly annotations with the page colour at 85 % (`st.context.theme`, so light or dark) and a thin
       grid-colour border. Plotly cannot round an annotation's corners, and rounding them in CSS would need Plotly's
       own SVG classes, which rule 3 does not allow, so the corners are square in the app (rounded in the report).
     - Placement: each box is sized from its text and placed beside its arrow; if it would cover an earlier box,
       a unit symbol, a unit name or another arrow, it slides along its arrow, then tries the other side and up
       to six half-box steps further out. Unit symbols and names count four times. Labels of short arrows are
       placed first. A label that moved away from its arrow gets a thin leader line in the stream's colour.
     - Sizing: the boxes are sized for the narrowest diagram (560 px plot, a 1366 px screen) and must stay inside
       what that plot shows, so they never shrink the drawing. On wider screens the same layout has more room.
     - Size: 520 px tall, over the full width of the Diagram tab, with the stream inspector under it (it was
       beside it). The drawing's ranges come from autorange on two invisible corner points: a chart in a hidden
       tab is first drawn at 700 px, and with fixed ranges Plotly kept that scale after the resize (the drawing
       was a third too small).
     - Arrows stop at a box round each unit that takes in its name (unit names had been crossed by arrows).
     - A stream without a size distribution (flotation) has no "P80 – µm" line.
     - Known limit: King Fig. 10.1 has 11 streams round 6 units in one row; at 1366 px two of its boxes may touch.
       No box covers a unit name in any template (tests/test_diagrams.py::test_stream_labels_are_boxed_and_keep_clear).
268. **Sankey (Stage B 4).** As asked: arrangement "fixed", pad 24, thickness 18, label size 13, right margin 40,
     feeds at x 0.02, units from 0.2 to 0.8 in calculation order (FlowsheetResult.order, passed to sankey_chart as
     `order`), products at 0.98. Added, because with these numbers alone the grinding loop still left the plot and
     product labels ran into the last unit: the units zig-zag about 0.4 of the height, the products sit in the
     lower band 0.55-0.95, feed and product nodes get slots as tall as their flows (a small concentrate node sat
     inside the tailing node), the chart is 500 px tall with an 80 px bottom margin for the recycle loops.
     Checked for every template on the solids and water basis at both widths.
269. **Card rows (Stage B 5).** kpi_grid is a wrapping row like kpi_row (key "kpis-grid2-..." or "kpis-grid4-..."),
     at most 2 or 4 cards to a row and none narrower than 165 px; the stream inspector, now full width, shows 4 to
     a row; Home's hero keeps its 2 by 2 block. kpi_grid takes an optional key, like kpi_row (item 263).
270. **Karra factors (Stage B 6, the owner's choice).** A (t/h per m², about 18) is a card "Basic capacity A" above
     the chart, which now holds B to G (dimensionless, near 1); no log axis. The card is in the Charts tab, so the
     top row keeps its 5 cards. Changed interface tests in tests/test_screen_page.py: the `cards` helper leaves the
     A card out (the tests read the top cards), test_stored_feed_is_the_default counts with that helper,
     test_add_to_report_holds_five_charts and test_imperial_charts_use_inches_and_feet check the chart's B to G and
     the A card's unit (t/h per m², short t/h per ft²) instead of A in the chart.
271. **Report figures (Stage B 7).** reports/figures.py puts every legend under the plot area (a figure legend
     "outside lower center" with constrained layout; the figure stays 6 in wide). Flowsheet labels are drawn in
     rounded boxes with their leader lines. docs/sample_report.docx was rebuilt and all 12 figures were looked at:
     no title touches a legend.
272. **Check wording (Stage B 8).** ui/format.checks_reading gives "40 checks: 14 match King's printed result, 7
     differ for a documented reason, 19 are reference values, 0 fail" from status_counts. Used on Home, under the
     Report page cards (whose card is now "Checks failing: 0 of 40", as on Home) and in the Word abstract;
     docs/DEMO.md and docs/USER_GUIDE.md say the same. Changed interface test:
     test_reports.py::test_date_outline_abstract_and_king_number looks for "(40 checks: " and "match King's printed
     result" in the abstract (was "of the 40 book checks").
273. **Float tests (Stage B 9).** test_crusher.py::test_crusher_jaw_product and
     test_crushers_page.py::test_jaw_product_table_shows_the_reference_values compare 100.0 with
     `pytest.approx(100.0, abs=1e-9)`; the expected value is unchanged.
274. **Chart heights (Stage C).** ui/charts.show_chart gives every chart without a height of its own 420 px, and
     320 px when its title starts with "What if" (all what-if charts are titled so). Drawings, the Sankey and the
     share bar keep their own heights.
275. **Book checks page (Stage C).** Four status cards (ui/layout.status_cards; keys "kpis-status-pass",
     "-explained", "-reference", "-fail", each with its status colour on the top edge; 2 by 2 on a narrow column,
     4 in a row on a wide one), then Home's share bar and sentence; filters as pills; the coloured status words
     stay. Changed interface tests: test_book_checks_page.py::test_cards_and_table (four cards, no total card) and
     ::test_filters_by_tool_and_status (pills instead of multiselects); test_app_smoke.py::
     test_book_checks_page_runs_all_checks (labels Pass, Differs explained, Reference, Fail).
276. **Report page (Stage C).** Three numbered step cards (ui/layout.step_card): 1 Choose items, 2 Cover details
     (cover, logos and texts side by side), 3 Build (the outline as a card list: front matter, a card per chapter
     with its sections, references; both build buttons primary). The steps replace the settings column of the
     page rules, as the prompt asks for steps. Widget keys are unchanged, so tests/make_sample_report.py works.
277. **Library, Case manager, Help (Stage C).** ui/layout.info_card and card_cells give cards like Home's tool cards.
     Library: a card per feed (book feeds teal, stored feeds blue) with its numbers and a Preview button; the full
     table is in an expander under the cards (the tests read it there); minerals stay a table under a heading.
     Case manager: the saved cases as cards grouped by tool, the compared ones with a badge. Help: a Contents
     grid of six cards, one per tab, at the top.
278. **Plant pages (Stage C).** The goal-seek answer is ui/layout.answer_card (key "card-answer", teal top edge);
     Mass balance draws the flowsheet with the reconciled flows first, then the adjustment bars; result cards of
     the three pages already went through kpi_row.
279. **Empty states (Stage C).** The Case manager tabs before two cases are chosen, the stream inspector's chart of
     a stream without a size distribution and the Sankey of a basis no stream carries now use the shared empty
     state. Changed interface test: test_flowsheet_page.py::test_sankey_bases reads that message from the empty
     state's caption (it was an info box); the text is the same.
280. **Sparklines (optional, Stage C).** Hydrocyclone: cut size and water to underflow; Vibrating screen: efficiency
     and AUF. Each is the what-if series the page already computes, and the card's help says so.
281. **CSS found by looking (Stage C).** Metric labels did not wrap (Streamlit sets `white-space: nowrap` on the
     label's paragraph, so it needs `!important`); cards of one row now have equal heights; a card's title stays
     beside its tile (header key "cardhead-..."). ui/benesim.css has 137 lines.
282. **Book checks unchanged.** docs/ui_v2_checks_after.csv is byte-identical to docs/ui_v2_checks_before.csv;
     tests/test_ui_v2.py::test_the_redesign_left_every_book_check_unchanged compares the two files.
283. **Stage D fixes (seen on screenshots, docs/UI_REVIEW.md).** Card values could still run past the card edge
     (Magnetic, Thickening and filtration, Flotation at 1366 px): a value now wraps, shrinks a little in a
     narrow card (clamp 1.3 to 1.7 rem) and breaks inside a long number only as the last resort; a row with a
     value longer than 16 characters gets cards of at least 230 px (kpi_row key "kpis-wide-..."). Disabled
     primary buttons now show Streamlit's own disabled look (the gradient hid "Build Word report"). The icon tile
     colours are mid-tone shades that read on the light and the dark page.
284. **Screenshot tool (Stage D).** tools/ui_screens.py got `--height` (tall windows, to see every chart), and it
     now moves the mouse away and waits for the toast to close before each picture. Pages without a book example
     are prepared with Run all checks (Book checks) or Load demo project (Library, Case manager, Report).
285. **Version 1.1.** ui/about.APP_VERSION is "1.1", to match the git tag v1.1 the prompt asks for; it is shown on
     Home and Help and written into new project files (opening older 1.0 projects is unchanged).
286. **Not fixed: one phone badge.** On a 390 px phone the Sensitivity studio's long King badge is shortened with
     "…" by Streamlit's badge (UI_REVIEW note a).

## P26 - engineering fixes from the review (unattended choices and changed tests)

287. **Validity limits as their own fields.** models/validity.Limits has the fields uf_warn, uf_limit, cl_warn and
     head_tol; the module constants UF_WARN (0.55), UF_LIMIT (0.64), CL_WARN (400 %) and HEAD_TOL (0.25) are their
     defaults. A Finding also carries `unit` ("fraction", "%" or "m") so that the page can format its numbers.
288. **Circulating load in the checks.** check_plant judges the circulating load of every tear stream (its solids
     over the fresh feed solids), the same definition as the Plant KPIs table. For the grinding circuit the tear
     stream is the cyclone underflow, so it is the template's circulating load.
289. **Head check.** For every fixed-head Plitt unit the check computes the head that Plitt's pressure equation
     needs (kP = 1) for the unit's converged feed and compares it with the unit's head_m; above 25 % it is an
     "info" message. The simple cyclone has no head, so it gets only the underflow check.
290. **Hydrocyclone limits.** The Hydrocyclone page's "Validity limits" expander shows only the two underflow
     limits: a single cyclone has no circulating load. The Flowsheet studio shows all three. The Builder tab uses
     the limits set in the Templates tab.
291. **Report.** A report item may now hold "validity" (a list of sentences). The Flowsheet studio (Templates and
     Builder) always writes it: the findings with their basis, or one sentence that no limit is exceeded. The
     Word report then has a "Validity" section between Results and Comparison with the Book.
292. **Solids by volume column.** "Solids (% by volume)" was added to the Streams tab of the plant dashboard and to
     the "Streams" table of the report and Excel (ui/circuit.streams_table); models/flowsheet.stream_table is
     unchanged.
293. **Changed interface tests (rule 4 of Prompt 26).** The pages gained the validity messages, so three tests that
     said "no message" now expect the intended one:
     - tests/test_flowsheet_page.py::test_grinding_example: one red message (underflow 66.7 % by volume) and the
       head info (7.04 m), instead of no error and no warning.
     - tests/test_flowsheet_page.py::test_every_template_and_results_tab: the grinding template has exactly that
       one red message; the other templates still have none.
     - tests/test_flowsheet_page.py::test_report_has_the_charts_and_tables: the Streams table has the new column
       "Solids (% by volume)", and the report item holds the Validity sentences.
     - tests/test_hydrocyclone_page.py::test_example_10_2_cards: King Example 10.2's underflow (82.9 % by mass)
       is 58.5 % by volume, above the 55 % warning, so the page shows "Dense underflow: roping is likely".
     - tests/test_app_smoke.py::test_page_runs_with_its_book_example and
       tests/test_motion.py::test_animated_chart_only_with_animations_on: an st.error that is the validity
       message "Underflow denser than a random packing ..." is an intended result, not a failure of the page;
       every other error still fails the test.
     No engineering test or expected value changed.
294. **4.29 m or 4.286 m.** Stage 1 quotes the head Plitt needs for Example 10.2 as 4.29 m and Stage 3 as
     4.286 m; tests/test_validity.py uses 4.286 (relative 1e-3 cannot hold on a 3-figure value).

295. **Reconciliation uncertainty (Stage 2).** The Streams table of the Mass balance page has "Reconciled (t/h)"
     (it was "Reconciled flow (t/h)"), "+- 1 sd (t/h)", "95 % interval (t/h)" written as text "low to high"
     (reconciled +- 1.96 sd, 4 significant figures) and "sd after / sd before". The Excel download and a new
     "Download streams (CSV)" button carry the same columns; the report rows add "Reconciled <stream> +- 1 sd".

296. **Head mode settings (Stage 3).** GRINDING_DEFAULTS is unchanged (King's cyclones), so the independent
     script kit_assets/p26/p26_reference.py still runs. The template's defaults are GRINDING_TEMPLATE_DEFAULTS =
     GRINDING_DEFAULTS with cyclones.head_mode "fixed" and cyclones.kP 1.0; models/templates.cyclone_unit turns
     them into cyclone_plitt (fixed, head_m) or cyclone_plitt_flow (flow, kP; head_m unused). "Copy to builder"
     gives the unit type "Hydrocyclone, Plitt, head from flow" in flow mode.
297. **Hydrocyclone page with the head from the flow.** The five cards become d50c, water to underflow,
     underflow solids, feed head H (m) and feed pressure (kPa) (sharpness and overflow solids stay in the Table
     tab), so the page keeps 3 to 5 cards. The head check (info) runs only with a fixed head. "Calibrate kP from a
     measured head" shows kP = measured head / head with kP 1 for the current feed and a "Use this kP" button.
298. **Plitt pressure equation in SI form.** The test writes the equation with Q in m3/s, sizes in m and
     exp(0.55 phi); its constant is 1.88 x 60000^1.78 / (100^(0.37 + 0.94 + 0.28) x (10^4)^0.87) = 131.60.
     Please check in your copy of King Sec. 4.4 whether King prints the pressure equation (docs/P26_FOR_ME.md).

299. **Design study page (Stage 4).** One head mode per run (the Feed head switch); each design point is cached, so a
     grid that was run once shows again at once, and changing my design limits judges the points again without
     solving (models/design_study.apply_limits). The value lists are typed as text ("3, 4, 5, 6"). "Load book
     example" loads the review's grid (King's cyclones, 163.2 t/h). The cards: design points, points that meet my
     limits, points without a result, the finest product and the least water of the points that meet them.
     A point is also marked with the error level when its underflow is above 64 % by volume (it fails my 55 %
     limit anyway). The Book check tab has no check (no book value; the 40 checks stay 40).
300. **Design study page is a tool.** It is registered in the Plant section as a tool page (chapter 10), so the Home
     hero now counts 17 tools; the number of King chapters (9) and of checks (40) is unchanged.
301. **Scatter chart.** ui/charts.scatter_chart is a new chart kind "scatter" (colour from the one-hue scale of the
     contour maps, a colour bar, circles for points that meet my limits and crosses for those that fail);
     reports/figures.py draws it for the Word report. ui/format.highlight_rows highlights the rows that meet my
     limits with a green rgba tint (works in light and dark mode).
302. **docs/DESIGN_STUDY.md** takes its tables and two charts from tests/make_design_study.py (docs/design_study/:
     the page's CSV export in both head modes, the scatter charts as PNG, the tables in Markdown). The four
     closing sections are empty with guiding questions in italics, for you to write.
303. **Sensitivity metrics.** Every flowsheet target now ends with "<stream> solids by volume" (%) of each stream
     that leaves a cyclone by its underflow port, and "Water added" (t/h).

304. **Ball mill still unconfirmed (Stage 5 item 1).** docs/king_pages/ does not exist (no photos of King pp.
     202-252), so the comparison of models/mill.py Part B with the book was skipped: the ball-mill product model is
     **still unconfirmed** and keeps its "UNCONFIRMED" label. Please photograph the pages (docs/P26_FOR_ME.md item 3).
305. **The 19 Reference checks (Stage 5 item 2).** These checks have no printed book value in BeneSim; their
     expected values were computed for this project. Please fill the last column from your copy of King, in batches
     of 5 (rows 1-5, 6-10, 11-15, 16-19). Only a check you give a page for will be turned into a comparison with the
     book; no expected value changes.

     | Check | Source | Quantity | BeneSim value | Does King print this result? Page? |
     |---|---|---|---|---|
     | T-2.1 | King Table 2.1 | Rosin-Rammler D632 | 1.074 mm | |
     | RG-13.1 | Prompt 20, King Fig. 7.7, Eq. 7.32-7.34 | Volume fraction C1 of the heavy component at the top of the bed (h = 1) | 0.08046 | |
     | RG-12.1 | Prompt 19, King Eq. 8.42-8.47 | Detachment angle, 2 % magnetite by volume at 45 rev/min | 14.83° | |
     | RG-5.1 | King Eq. 5.35-5.39 | Product passing the OSS of 100 mm, PT = 0.90 | 90.1 % | |
     | RG-5.2 | King Eq. 5.46-5.53 | P80 of the cone reference case (CSS 12 mm) | 11.51 mm | |
     | RG-6.1 | King Example 10.3 | P80 of the Fig. 10.12 mill (616 kW, 254.8 t/h, one mixer) | 386.7 µm | |
     | RG-6.2 | King Eq. 5.29-5.34 | Specific energy, Wi 12 kWh/t, F80 10,000 µm to P80 100 µm | 10.8 kWh/t | |
     | RG-7.1 | King Examples 10.2-10.4 | Circulating load, cyclone underflow over fresh feed | 238.5 % | |
     | RG-7.2 | King Sec. 10.3 | Circulating load, screen oversize over fresh feed | 89.42 % | |
     | RG-7.3 | King Sec. 9.8 and 10.3 | Cu recovery to the cleaner concentrate | 89.98 % | |
     | T-10.6 | King Table 10.6 | Cumulative floats yield at 1.40 of the composite coal | 78.04 % | |
     | RG-8.1 | King Sec. 7.2, Table 7.1 | Clean-coal yield, cut 1.50, Ic 0.02, form 3 (logistic) | 83.04 % | |
     | RG-9.1 | King Sec. 9.8, Eq. 9.122-9.131 | Cu recovery of the reference bank (6 cells of 20 m³) | 89.9 % | |
     | RG-14.1 | Prompt 21, King Sec. 9.7, Eq. 9.66-9.108 | Froth transmission gamma with R'B 0.2 and sigma 0 | 0.6388 | |
     | RG-10.1 | King Sec. 6.2, Fig. 6.5 | Maximum feed flux fmax of the flocculated gold ore | 0.09455 kg/(m² s) | |
     | MB-1 | Prompt 15 A (least squares) | Reconciled fresh feed | 163.2 t/h | |
     | MB-2 | Prompt 15 B | Cu recovery from f 1.039, c 11.28, t 0.1144 % Cu | 89.9 % | |
     | CAL-1 | Prompt 15 C, King Example 10.2 | 1 + largest relative error of kS, kD and kL | 1 | |
     | SENS-1 | Prompt 17, King Eq. 5.29-5.34 | P80 that needs 10.8 kWh/t (Wi 12 kWh/t, F80 10,000 µm) | 100 µm | |

306. **Own lab data (Stage 5 item 3).** data/own/README.txt says how to fill data/own/sieve_template.csv (size um,
     mass retained g; the template's masses are placeholders, all 0). The Size analysis page shows **Load my lab
     data** when data/own holds a .csv file other than the template; it loads the masses into the sieve table as
     "mass retained" data. docs/REPORT_NOTES.md has a section "Validation with my own data" with an empty table.
     Do you have lab sieve results from your own lab work (docs/P26_FOR_ME.md item 5)?

307. **Hand-in zip (Stage 6 item 3).** tools/make_handin.py builds dist/BeneSim_hand_in.zip with the app, docs
     (without docs/ui_review, docs/plans and docs/done), tests, .streamlit, requirements.txt, README.md, SETUP.md and
     run_app.bat, plus pytest.ini (the tests need it to run in the unzipped copy). Unattended, the recommended and
     honest choice was taken: the AI build material (prompts/, CLAUDE.md, AUTOPILOT.md, ORDER.txt, run_all.ps1,
     kit_assets/, docs/plans, docs/done, and tools/) goes in a development/ folder inside the zip. You can change
     it: `--no-development` leaves it out (two tests that read kit_assets then skip, with that reason). dist/ is in
     .gitignore. `--check` unzips the file into a temporary folder and runs the whole test suite there.
308. **Hand-in texts (Stage 6).** "[Supervisor name]" was left as it is (docs/P26_FOR_ME.md item 1). docs/AI_USE.md is
     a draft for you to rewrite. The Help page's About box has the line "Developed by Zohaib, 2023-MIN-06 with the
     help of an AI coding assistant; models from King (2012); results checked against the book or by tests."
     (ui/about.CREDIT, name and registration number as on the report cover). docs/VIVA.md answers questions a) to j)
     with numbers computed with BeneSim; question g) leaves "my answer:" for you. ui/about.APP_VERSION is "1.2", for
     the git tag v1.2.

## U4 - publish v1.1 and v1.2 (unattended choices)
309. **AI build kit kept in place.** Unattended, the prompt's question "keep the AI build kit in the public
     repository, or move it into development/?" was not asked: prompts/, AUTOPILOT.md, run_all.ps1, kit_assets/
     (with ORDER.txt, SETUP.md and README_FIRST.txt) stay at the top, because run_all.ps1 needs prompts/ there.
     docs/RELEASES.md says you can still move them.
310. **pytest stays in requirements.txt.** The prompt names playwright, ruff and pytest-cov as development tools that
     must not be listed; none of them is. pytest (with iniconfig and pluggy) was left in, because README.md installs
     everything with `pip install -r requirements.txt` and then runs the tests with pytest, so a new computer (for
     example from the hand-in zip) needs it. It only adds a few seconds to the cloud install; delete those three
     lines if you want the cloud to skip them.
311. **Tags already existed.** P25 made v1.1 and P26 made v1.2, so no tag was made (the prompt says skip if it
     exists). v1.2 stays on the P26 commit ead14b2; the release commit after it only adds docs, extends .gitignore
     and takes .vscode/settings.json out of git, so the app code of v1.2 and of the release commit is the same.
     Tags were not moved.
312. **.vscode/settings.json** was removed from git with `git rm --cached` (the file stays on your disk) and .vscode/
     was added to .gitignore.
313. **Your student e-mail is public.** docs/SETUP_REPORT.md names 2023min6@student.uet.edu.pk, and every commit
     carries it as the author's address (GitHub already shows it for the commits pushed before). It is not a secret,
     so it was left as it is.
314. **A test that can fail by chance.** tests/test_project.py::test_saved_project_opens_again_unchanged failed
     once in U4: it saves the demo project twice and compares the two files, and ui/project.meta() stamps
     "modified" with the time of each save to the second, so the two saves differ when the clock ticks over a
     second between them (09:27:59 against 09:28:00; everything else was identical). The full suite run again
     gave 1280 passed, and U4 published after that. Nothing was changed, because U4 only publishes and a test is
     never changed to make it pass. A fix for you to approve: compare the two saves without meta "modified", or
     give both saves the same clock time in the test.

## P27 - spiral and shaking table (choices to confirm)
315. **Model.** Both units use the partition method BeneSim already had for the dense-medium separator: King
     Table 7.1 curve forms, imperfection Ic (Eq. 7.8), short circuits (Eq. 7.6) and the cut density changing with
     size (Eq. 7.53-7.54). MODSIM describes its gravity separators by the same generalised partition method (R.P.
     King, MODSIM training note "Manufactured-media gravity separators"). No MODSIM code was seen or copied: MODSIM
     is copyrighted and not open source.
316. **No spiral constants.** King Table 7.5 has rows for the water-only cyclone, dense-medium cyclone, shaking table
     and coal washing drum, but none for a spiral. The spiral therefore starts with no size effect and with the
     dense-medium unit's defaults (rho50 1.50 t/m3, Ic 0.02, form 3). These are placeholders: set them from a lab
     spiral test (Prompt 31) or from your MODSIM run.
317. **Shaking table** starts with the Table 7.5 "shaking table" constants (0.97, 0.3, 7.7) for the cut density by size.
318. **Water.** The concentrate leaves at the chosen % solids; if the feed has too little water for that, all the
     water goes to the concentrate and a warning shows. The imperfection Ic does not change with size (Eq. 7.53-7.54
     move only the cut density).

## P28 - mineral tracking (choices to confirm)
319. **Grades and recoveries.** The Mineral tracking table (Flowsheet studio, Streams tab) gives each chosen mineral
     in t/h, its grade in % or in g/t (1 g/t = 10^-6 of the solids by mass) and its recovery from all fresh feeds.
     Mass pull = stream solids / fresh feed solids. The balance table gives each mineral in and out of every unit;
     the error is (out - in) / in.

## P29 - mineral feed and Attock data (choices to confirm)
320. **Attock data files.** data/attock holds the instructor's sieve analysis (13 classes, 495.1 g), the XRF and the
     minerals with the source of every value. The +1 mm class gets a top mesh of 1.414 mm (the feed editor's root-2
     rule, King Sec. 2.2); the real top size of that class is not known. Its weight % add up to 100.02 and are scaled
     to 100.
321. **Shares from the XRF** (a normative calculation from the ideal formulas): ilmenite takes all the TiO2 (0.1964 %),
     zircon all the ZrO2 (0.00506 %), and magnetite the Fe left after ilmenite and garnet (0.5195 %). The magnetite
     share is an upper bound, because amphibole and other silicates also hold Fe. A hand-magnet split of the Task 6
     sinks gives the real value.
322. **Placeholders** until Task 6 or your instructor gives values: other heavies 2.0 % at 3.2 t/m3 (Indus heavy
     minerals are mostly amphibole with epidote, minor garnet and pyroxene), garnet 0.2 %, monazite 0.10 % (at most
     0.318 % if all the P2O5 were monazite, but apatite also holds P) and gold 0.5 g/t (no published Attock grade).
323. **Densities** from the AusIMM "List of common minerals in order of density": quartz 2.65, hornblende 3.2,
     almandite 4.25, ilmenite 4.7, zircon 4.68, magnetite 5.18, monazite 5.0-5.3 (5.15 used), gold 15.0-19.3 (19.3,
     pure gold, used; placer gold with silver is lighter).
324. **Quartz is non-magnetic in BeneSim.** It is diamagnetic (-0.62e-8 m3/kg, IRM Minnesota), but King's magnetic
     models need chi of 0 or more. Magnetite's chi is kappa 3.0 / 5,180 kg/m3 = 5.79e-4 m3/kg, the drum reference of
     Prompt 19.
325. **data/minerals.csv is unchanged.** Its test holds only the King prompt values, and it already has King's
     magnetite at 5,010 kg/m3, so the Attock minerals have their own file.
326. **Sink-float to shares by size.** From a Task 6 table, magnetite in each class = the sinks a hand magnet picks up;
     the other heavies = the sinks minus magnetite minus the other named minerals at their overall shares. Every
     mineral but the gangue is taken as a sink (denser than the heavy liquid).

## P30 - Attock placer template (choices to confirm)
327. **Circuit.** A wet gravity plant only: wet scalping screen, desliming cyclone, sump, rougher and cleaner spirals
     (cleaner tailing back to the sump), LIMS drum for magnetite, shaking table for gold. The non-magnetic heavy
     mineral concentrate (monazite, ilmenite, zircon, garnet) is a product for a later dry plant, which is not
     modelled (no electrostatic, WHIMS or dryer units, to keep BeneSim to what the MODSIM comparison needs). The LIMS
     middlings are a product of their own (0 t/h with this feed, because only magnetite has a susceptibility).
328. **Design choices, not from the book or a source:** screen 1 mm aperture, 0.5 mm wire, 15 deg, 3 m x 1.5 m, wet,
     bulk density 1,600 kg/m3; cyclone d50c 75 um (the usual lower limit of spirals), sharpness 0.5, bypass 0.15;
     sump to 30 % solids (spiral feed); spiral and table concentrates at 40 % and 50 % solids. Change them to match
     your MODSIM run.
329. **Placeholders until the lab tests or MODSIM:** rougher spiral rho50 3.0 t/m3, Ic 0.10; cleaner spiral rho50 3.5,
     Ic 0.08; shaking table rho50 10, Ic 0.05 with King's Table 7.5 size effect; LIMS = the drum defaults of
     Prompt 19. With these the table concentrate is 88 % Au (too sharp for a real table) and gold recovery 78.7 %.
330. **Even shares by size.** Every mineral has the same share in each size class until Task 6 gives them by size, so
     the screen oversize (14.7 %) and the slimes (6.6 %) take the same share of the gold, magnetite and monazite as
     of the quartz. Real placer gold is mostly fine, so the gold lost to the oversize is overstated.
331. **Au assay and diagram.** The gold particles carry Au_pct 100 (pure gold) so the cards show Au grade and
     recovery; placer gold holds some silver. The diagram has fixed positions in a U; with 16 streams in the 560 px
     drawing a few stream labels touch (as in King Fig. 10.1); every stream can be opened in the inspector.

## P31 - Compare with MODSIM (choices to confirm)
332. **MODSIM table format.** MODSIM's export format could not be read here (MODSIM is not on this computer and its
     manual is not reachable), so the page takes a CSV with BeneSim's own column names; **Download blank form**
     gives it. If your MODSIM export has other names, rename the columns in the CSV.
333. **Which run.** The page solves the template with the settings of its last run in the Flowsheet studio (or its
     defaults); a builder flowsheet is not offered yet.
334. **Agreement limit 5 %** (engineering judgement - adjustable). Difference (%) is of MODSIM's value; when MODSIM
     gives 0 and BeneSim does not, the % is left empty and the value counts as outside the limit.
335. **Example.** BeneSim's own results rounded to 4 significant figures stand in for a MODSIM report, so the
     example only shows the method; it is not MODSIM data. docs/MODSIM_MAPPING.md lists every input to set the same
     in both programs.

## Open questions for you (all prompts, as of P26)
Please answer or confirm these; the item numbers above give the details. They are grouped in fives so you can
answer one group at a time ("Read docs/P26_FOR_ME.md and ask me the questions one group at a time"); write each
answer under its item as "Answer, date: ...". Code changes only where an answer requires it.

**Group 1 - names, book and cover**
1. Fill in the supervisor's name in `ui/about.py` (SUPERVISOR; it is still "[Supervisor name]") and check the King
   citation there (item 12).
2. The cover logos are now assets/uet_logo.png and assets/dept_logo.png (item 240): please check them on the
   cover of docs/sample_report.docx.
3. Flow regime: Rep above 1,000 is called "Newton"; please give King's boundary (item 29).
4. The feed editor adds a top mesh at 100 % passing (item 16); the T-2.1 page number is missing (item 22).
5. The input ranges of the screen page (items 40-52) and of the library units and the Sensitivity studio
   (items 185-187).

**Group 2 - constants and assumed data**
6. The full values of the partition-curve constants (ln 2, 1.5725, 2 ln 3) instead of the book's rounded ones
   (item 53) and ln 2 in King Table 7.1 forms 5 and 6 (item 106); the names of the nine curve forms (item 107).
7. Assumed data: the Example 10.2 ore density 3,500 kg/m³, the jaw-crusher feed (item 67), the mill speed and slurry
   of T-10.3, the grinding circuit's fresh feed (P08), the illustrative flotation rate constants (P10), the
   liberation densities (item 200), the drum-capacity inputs and drum feed (items 212-213), dp,max 200 µm (item 225).
8. The ball-mill product model is still unconfirmed: King's pages 202-252 are missing from our PDF (P07, item 304);
   please photograph them into docs/king_pages/.
9. Coal refuse 2 against King Fig. 6.5 (P11); 39.29° against the prompt's 39.28° at 30 rev/min (item 207).
10. Does King Sec. 4.4 print Plitt's pressure equation, and with which equation number (items 296-298)?

**Group 3 - things to look at in a browser**
11. Please try the drag-and-drop Canvas of the flowsheet builder once in a browser (item 164).
12. Please look at every page at 1366 x 768, at 125 % zoom and in dark mode, and run the demo once with Wi-Fi off
    (item 238, docs/DEMO.md).
13. Please confirm "Run what-if" on the Flowsheet studio (item 234) and the badge choice of item 233.
14. Take the screenshots listed at the end of docs/USER_GUIDE.md (item 245).
15. Watch the starting animation and the animated charts once in a browser (item 259).

**Group 4 - Prompt 26 choices to confirm**
16. The validity limits: 55 % (warning) and 64 % (error) solids by volume, 400 % circulating load, 25 % head
    difference, and the interface tests changed for them (items 287-294). Do you have a roping criterion you can
    cite, or plant data, to set the 55 % warning?
17. The reconciliation table: the 95 % interval written as "low to high" and the renamed column "Reconciled (t/h)"
    (item 295).
18. The Design study: one head mode per run, the default lists and my design limits (P80 at most 400 µm), and the
    page counted as a 17th tool on Home (items 299-303).
19. The 19 Reference checks: fill the column "Does King print this result? Page?" (item 305), in batches of 5.
20. Lab sieve data of your own (item 306): do you have any?

**Group 5 - your own writing**
21. Rewrite docs/REPORT_NOTES.md in your own words before you use it in the CEP report.
22. Rewrite docs/AI_USE.md in your own words (the [square brackets] are yours to fill).
23. Write the conclusion of docs/DESIGN_STUDY.md (sections 6 to 9) yourself.
24. Read docs/VIVA.md until you can answer every question without it; write your answer to question g).
25. The hand-in zip puts the AI build material in a development/ folder (item 307); keep it or build with
    `--no-development`.

**Group 6 - publishing (U4)**
26. Keep the AI build kit at the top of the public repository, or move it into development/ (item 309)?
27. Keep pytest in requirements.txt (item 310)?
28. May the project test compare the two saves without the "modified" time (item 314)?
