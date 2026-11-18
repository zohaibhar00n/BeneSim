# BeneSim progress

| Prompt | Status | Date | Tests | Built |
|---|---|---|---|---|
| P00 | done | 2026-11-17 | - | Setup: Python 3.14, Git, packages in .venv |
| P01 | done | 2026-11-17 | 47 passed | Project rules (CLAUDE.md), design system (ui/), logos, app shell with Home and Help, book-check registry |
| P02 | done | 2026-11-18 | 122 passed | Size grid and distribution fits (models/sizes.py), Stream (models/stream.py), King Table 2.1 data, feed editor (ui/inputs.py), Size analysis page, check T-2.1 |
| P03 | done | 2026-11-18 | 166 passed | Settling velocity models (models/settling.py: drag curves, Karamanev, Eq. 4.94, Concha-Almendra, Stokes, Concha-Barrientos), Settling velocity page, checks EX-4.1, EX-4.1b, EX-4.2, EX-4.3, EX-4.4 |
| P04 | done | 2026-11-18 | 225 passed | Karra vibrating screen model (models/screen.py), metric/imperial units (models/units.py), King Table 10.1 data and book feed, Vibrating screen page with imperial switch, check EX-10.1 |

Last test run (P04): `225 passed in 25.01s`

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
- P02/P04: Home now counts 4 of 7 checks passed (plus 2 explained and 1 reference).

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
