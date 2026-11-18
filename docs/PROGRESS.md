# BeneSim progress

| Prompt | Status | Date | Tests | Built |
|---|---|---|---|---|
| P00 | done | 2026-11-17 | - | Setup: Python 3.14, Git, packages in .venv |
| P01 | done | 2026-11-17 | 47 passed | Project rules (CLAUDE.md), design system (ui/), logos, app shell with Home and Help, book-check registry |
| P02 | done | 2026-11-18 | 122 passed | Size grid and distribution fits (models/sizes.py), Stream (models/stream.py), King Table 2.1 data, feed editor (ui/inputs.py), Size analysis page, check T-2.1 |

Last test run (P02): `122 passed in 9.20s`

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
  "Reference", not "Pass"; Home counts 0 of 1 checks passed until a tool with a book
  value is added.
- P02: the feed editor adds a top mesh at 100 % passing when the coarsest sieve passes less
  (docs/QUESTIONS.md, item 16). Please confirm this suits you.
- P02: the T-2.1 book page number is not in the prompt (docs/QUESTIONS.md, item 22).

## P02 - how to try the Size analysis tool
Open the app, choose **Particles > Size analysis**. King Table 2.1 is loaded; press
**Load book example** at any time to get it back. Edit the table, switch to mass retained,
or paste two columns from Excel; the cards, charts and tables update at once. Press
**Use as feed in other tools** to keep the feed for later tools.
