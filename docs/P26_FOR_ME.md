# P26 - questions and jobs only you can do

Prompt 26 ran unattended, so nothing below was answered for you. Answer them later in the Claude panel
("Read docs/P26_FOR_ME.md and ask me the questions one group at a time"). Newest items are last.

1. **Supervisor name:** tell me your supervisor's name; "[Supervisor name]" stays in ui/about.py and on the report cover until you do.
2. **King Sec. 4.4 and the Plitt pressure equation:** does your copy of King print Plitt's pressure-drop equation dP = 1.88 Q^1.78 exp(0.0055 Cv)/(Dc^0.37 Di^0.94 h^0.28 (Du^2 + Do^2)^0.87)? If yes, give its equation number and page (it will be added to the citation); if King's form differs, show me before anything changes. Until then BeneSim cites Plitt (1976), CIM Bulletin 69(776), as given on the SysCAD help page "Cyclone".
3. **Photos of King pp. 202-252:** photograph these pages from a library copy and put the photos in docs/king_pages/ (any names); the folder is empty, so the ball-mill model stays "UNCONFIRMED" and Stage 5 item 1 was skipped.
4. **The 19 Reference checks:** fill the column "Does King print this result? Page?" of the table in docs/QUESTIONS.md (P26 section), in batches of 5; only checks you give a page for will be turned into book comparisons.
5. **Lab sieve data:** do you have sieve results from your own lab work? If yes, copy data/own/sieve_template.csv, fill it in (data/own/README.txt says how) and fill the table "Validation with my own data" in docs/REPORT_NOTES.md.
6. **Open items of docs/QUESTIONS.md:** the list "Open questions for you (all prompts, as of P26)" at the end of docs/QUESTIONS.md - please answer or confirm each (they are listed, not answered).
7. **AI use statement:** rewrite docs/AI_USE.md in your own words (it is a draft; the parts in [square brackets] are yours to write).
8. **Design-study conclusion:** write the four sections at the end of docs/DESIGN_STUDY.md yourself ("Which design I choose and why", "What it costs", "What I am not sure of", "What I would measure in the plant").
9. **Hand-in zip:** tools/make_handin.py puts the AI build material (prompts/, CLAUDE.md, AUTOPILOT.md, ORDER.txt, run_all.ps1, kit_assets/, docs/plans, docs/done) in a development/ folder inside dist/BeneSim_hand_in.zip (the recommended, honest choice). You can change it: `.venv/Scripts/python.exe tools/make_handin.py --no-development` leaves it out.
10. **Viva:** read docs/VIVA.md until you can answer every question without it; question g) waits for your own answer.
