BeneSim starter kit 2.0
=======================

WHAT IS IN HERE
  README_FIRST.txt   this guide
  SETUP.md           a task for Claude: installs Python, Git, Pandoc and the libraries
  AUTOPILOT.md       the rules Claude follows to build the app prompt by prompt
  ORDER.txt          the order of the prompts (edit it to skip or reorder prompts)
  run_all.ps1        the fully automatic runner (waits out usage limits by itself)
  prompts\           P01-P23 build the app; E1 is an optional extra;
                     U1 = fix a problem, U2 = explain a tool for the viva,
                     U3 = "where are we?"
  kit_assets\        uet_builder.py: makes the Word report in our department's CEP format

WHAT THE APP WILL HAVE
  - A professional look: dark navigation bar, logo, result cards with units, one
    chart style, light and dark mode, works offline for the live demo
  - Tools from King (2012): size analysis, settling, screen, hydrocyclone, crushers,
    grinding mill and Bond energy, dense-medium separation, flotation, thickening and
    filtration, liberation, magnetic separation, jig, bubbles and froth
  - Flowsheet studio: templates, a builder (with a drag-and-drop canvas if the
    component works), recycle solving, Sankey diagram, stream inspector, plant KPIs,
    water balance
  - Mass balancing of survey data and calibration of the cyclone model (as in
    commercial simulators), project files, a library of feeds and minerals, a case
    manager, and a sensitivity studio (sweeps, maps, tornado, goal seek)
  - A Book checks page that compares BeneSim with the book's worked examples
  - A Word report in the UET CEP format and Excel exports

STEP 1 - PUT THE KIT IN PLACE
  1. Make the folder  C:\Users\<you>\Projects\BeneSim  and unzip the kit into it, so
     README_FIRST.txt sits directly inside BeneSim (not in a sub-folder).
  2. Optional, for the report cover: make a folder BeneSim\assets and copy the UET
     logo and the department logo from an old CEP report into it as uet_logo.png and
     dept_logo.png. (You can also upload an old report on the Report page later.)
  3. In VS Code: File > Open Folder > BeneSim.
  Do not put the book PDF in this folder: its numbers are damaged, and every number
  the build needs is already in the prompts.

STEP 2 - LET CLAUDE INSTALL EVERYTHING (about 15 minutes)
  Open the Claude panel in VS Code (the spark icon) and type:
      Read SETUP.md and do it.
  Allow its steps, and say yes if Windows asks to install Git. If Claude tells you to
  restart VS Code, do so and type:  continue setup

STEP 3 - BUILD. CHOOSE ONE WAY.

  WAY A - in the VS Code panel, watching (good for P01, to see the design)
    Type:  Follow AUTOPILOT.md and do the next prompt.
    Claude shows its plan, waits for your OK, builds, tests and commits. Press + for a
    new chat before each prompt. To let the panel carry on by itself, type instead:
      Follow AUTOPILOT.md, UNATTENDED: do every prompt in ORDER.txt until the next gate.
    If your usage limit is reached, the panel says when it resets. After that, type:
      continue

  WAY B - fully automatic in a terminal (runs while you sleep)
    VS Code menu: Terminal > New Terminal. First test the setup (runs nothing):
      powershell -ExecutionPolicy Bypass -File .\run_all.ps1 -Check
    Then start it:
      powershell -ExecutionPolicy Bypass -File .\run_all.ps1
    It runs each prompt in a fresh Claude session. When a usage limit is reached it
    reads the reset time, waits, and carries on. It keeps the laptop awake while it
    runs and stops by itself if a book check will not pass or a gate fails. Keep the
    laptop plugged in with the lid open. Progress: logs\RUN_SUMMARY.md and git log.
    Useful variants (put "powershell -ExecutionPolicy Bypass -File" in front):
      .\run_all.ps1 -To P11          only up to Gate B
      .\run_all.ps1 -Only P22,P23    only these prompts
      .\run_all.ps1 -Model sonnet    use Sonnet, which uses your limit more slowly
      .\run_all.ps1 -Mode bypass     only if auto mode keeps refusing ordinary steps
    Way B needs the Claude Code command line in the terminal (SETUP.md installs it).
    By default it uses Claude Code's auto mode: a safety check reviews each action.
    -Mode bypass turns that off, so use it only in this folder. Git keeps every step,
    so any change can be undone.

  WAY C - the Claude desktop app
    Its Code tab has an "Auto-continue when limits reset" option for session limits.
    Open the BeneSim folder there and type the Way A message.

STEP 4 - CHECK AT THE GATES (about 10 minutes each)
  After P08 (Gate A), P11 (Gate B) and P17 (Gate C), Claude writes docs\GATE_A.md,
  GATE_B.md and GATE_C.md. Read them, then double-click run_app.bat, open the new
  pages, press "Load book example" on each, and look at the numbers and charts. If
  something looks wrong, open the Claude panel and paste prompts\U1.txt with what you
  saw.

TIME AND PRIORITIES
  The full set is about 40 hours of work at the pace of the earlier plan. Unattended,
  your plan's usage limits set the pace, so start early. If time runs short, keep:
    Must have:              P01-P13, then P22 and P23
    Professional layer:     P14-P17 (plant dashboard, mass balance and calibration,
                            projects and cases, sensitivity)
    More King modules:      P18-P21 (liberation, magnetic, jig, froth)
  To skip prompts, put # in front of them in ORDER.txt. Keep P22 and P23 last.

IF SOMETHING STOPS
  - docs\done\PXX.blocked: a book check would not pass. Claude wrote both numbers and
    its diagnosis there. Fix it with prompts\U1.txt, delete the .blocked file, run
    the script again (finished prompts are skipped).
  - "did not finish after 3 runs": open the Claude panel and paste prompts\U3.txt.
  - "not signed in": run  claude  in a terminal, sign in, type /exit.
  - To undo the last prompt completely: in the terminal, git log --oneline, then
    git reset --hard <the commit before it>, and delete its .done file.

FOR THE VIVA
  In automatic mode you did not read every plan. For each tool, paste prompts\U2.txt
  into the panel so Claude explains it in plain words, and practise the demo script
  that P22 writes in docs\DEMO.md.
