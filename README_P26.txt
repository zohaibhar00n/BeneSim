BeneSim P26 kit - the engineering fixes from the review (7.8/10 -> about 9/10)
==========================================================================

WHAT IS IN HERE
  prompts\P26.txt     the fixes prompt for the Claude panel (Stage 0 + 6 stages, with checkpoints)
  prompts\U4.txt      updated publishing prompt (now also sends the version tags to GitHub)
  kit_assets\p26\p26_reference.py          independent calculation of every test value in P26
  kit_assets\p26\design_grid_reference.csv the design-study results the new page must reproduce

WHAT P26 ADDS
  1  Validity warnings: the app now says when an underflow is too dense (roping) or a
     circulating load is very high. The default grinding circuit shows a red message: its
     underflow is 66.7 % solids by volume. This is intended; the design study explains it.
  2  +- uncertainty on every reconciled flow (Mass balance page).
  3  Optional "head from flow" for the Plitt cyclone (published Plitt 1976 pressure equation).
  4  A Design study page: number of cyclones x spigot x feed density, against your limits.
  5  Ball-mill model confirmation from photos of King pp. 202-252 (if you can get them).
  6  Clean hand-in zip, an AI-use statement draft, viva notes, and the open questions.

ORDER - DO NOT START P26 BEFORE P25 HAS FINISHED
  STEP 1  Let P25 finish (it ends with the commit "P25: BeneSim 2.0 interface").
  STEP 2  Unzip this kit into E:\BeneSim. Windows asks about prompts\U4.txt: choose Replace.
  STEP 3  New chat in the Claude panel (press +), type:
              Read prompts/P26.txt and do it, following CLAUDE.md and AUTOPILOT.md. Show me the plan first.
          Approve the plan. Claude stops after each stage and asks you things only you can
          answer: your supervisor's name, whether you have photos of King pp. 202-252, your
          lab data, and the open items in QUESTIONS.md. Answer them; "skip" is fine for the
          photos and lab data.
  STEP 4  Check it yourself:  .venv\Scripts\python.exe -m streamlit run app.py
          Open Design study, Flowsheet studio, Hydrocyclone and Mass balance.
  STEP 5  Publish both updates together: new chat, type   Read prompts/U4.txt and do it.

YOUR OWN WORK (the examiner will ask about it)
  - Rewrite docs\AI_USE.md in your own words.
  - Write the conclusion in docs\DESIGN_STUDY.md yourself: which design, why, what it costs.
  - Read docs\VIVA.md until you can answer every question without it.
