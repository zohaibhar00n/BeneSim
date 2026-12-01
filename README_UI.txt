BeneSim UI kit - BeneSim 2.0 interface and publishing updates
===========================================================

WHAT IS IN HERE
  prompts\P25.txt        the redesign prompt for the Claude panel (4 stages, with checkpoints)
  prompts\U4.txt         publishes your changes to the public Streamlit app
  kit_assets\ui_v2\      the tested design layer:
     ui_v2.patch         the changes to 7 files, made and tested on your hand-in
     files\              the same 7 files in full, plus the Inter fonts (open licence)
     test_ui_v2.py       new tests: every chart draws, CSS rules, fonts served
     ui_screens.py       screenshot tool: Claude uses it to LOOK at every page
     screens\            target look, before/after, and the bugs Stage B fixes

STEP 1 - PUT THE KIT IN PLACE
  Unzip into your BeneSim folder (E:\BeneSim), so prompts\P25.txt lands next to P24.txt
  and kit_assets\ui_v2\ appears next to kit_assets\uet_builder.py. Nothing is overwritten.

STEP 2 - RUN THE REDESIGN IN THE CLAUDE PANEL (watch it; about 4 to 6 hours of work)
  Open the Claude panel in VS Code, press + for a new chat, and type:
      Read prompts/P25.txt and do it, following CLAUDE.md and AUTOPILOT.md. Show me the plan first.
  Approve the plan. Claude stops after each stage and shows you screenshots:
    A  new design installed (Home, a tool page, the flowsheet)  -> look, say OK
    B  interface bugs fixed (diagram labels, Sankey, gaps, report figures)
    C  every page polished
    D  every page checked at 3 screen widths, dark mode and phone size
  When Claude asks to install Playwright (a screenshot tool, development only), allow it.
  If your usage limit is reached, wait for the reset time it shows, then type:  continue
  Nothing changes on the public website during this step.

STEP 3 - LOOK AT IT YOURSELF
  Start the app:  .venv\Scripts\python.exe -m streamlit run app.py
  Click through Home, Hydrocyclone, Flowsheet studio, Book checks and Report.

STEP 4 - PUBLISH THE UPDATE (about 10 minutes)
  In a new chat in the Claude panel, type:
      Read prompts/U4.txt and do it.
  It checks everything, writes a release note, commits, and pushes to GitHub. Streamlit
  Community Cloud then updates the public app by itself. If the app still shows the old
  version after 5 minutes: share.streamlit.io -> the three dots next to your app -> Reboot.

LATER UPDATES
  For any future change: make it with Claude, check it locally, then run prompts/U4.txt again.
  Do not push half-finished work: the public app updates on every push.
