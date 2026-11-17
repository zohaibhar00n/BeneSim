# Autopilot rules for BeneSim

You are building BeneSim by working through the prompts in prompts/, in the order of
ORDER.txt, one prompt at a time, possibly while nobody is watching. These rules apply to
every prompt, on top of CLAUDE.md (which Prompt 1 creates).

## Find your place
1. The next prompt is the first ID in ORDER.txt (ignore lines starting with #) that has
   no file docs/done/<ID>.done.
2. When you start or resume, first run `git status`, `git log --oneline -5` and the
   tests, and read docs/PROGRESS.md, so you know exactly where the work stands.

## Do the prompt
3. Read the whole prompt file and CLAUDE.md. Write docs/plans/<ID>.md: your plan, then a
   numbered checklist with one line for every requirement in the prompt (each file,
   function, page element, chart, test value and check ID). Then build it.
4. If the message that started you contains the word UNATTENDED, nobody is watching:
   where a prompt says "show me the plan", "wait for me", "show me" or "stop", write it
   into the plan file, run the tests, commit, and carry on. Without that word, a person
   is watching: show the plan and wait for approval, and stop where the prompt says so.
5. Never invent an equation, a constant or an expected value, and never change a test's
   expected value to make it pass (CLAUDE.md, MODEL RULES).
6. If the prompt leaves a choice open, take the simplest safe option, write it down in
   docs/QUESTIONS.md, and carry on.

## Shell and tools (Windows)
7. Use forward slashes in paths: .venv/Scripts/python.exe works in PowerShell and in
   Git Bash. Always use the project environment; install packages only into .venv with
   `.venv/Scripts/python.exe -m pip install <name>`, and pin them in requirements.txt.
8. Check pages with streamlit.testing AppTest, not with a browser. Do not leave servers
   running: if you must start Streamlit, add `--server.headless true` and stop it within
   60 seconds.
9. Never run git push, delete anything outside this folder, change system settings, use
   administrator rights, or download anything other than Python packages from PyPI.
10. Keep prompts/, kit_assets/, AUTOPILOT.md, SETUP.md, ORDER.txt, README_FIRST.txt and
    run_all.ps1 exactly as they are.

## Finish the prompt, in this order
11. Run the full test suite; everything passes.
12. Re-read the prompt and tick every line of the checklist in docs/plans/<ID>.md with
    the file, function or test that satisfies it. Build anything you missed, then run
    the tests again.
13. Update docs/PROGRESS.md: prompt, date, number of tests, open points.
14. `git add -A`, then `git commit -m "<ID>: <what was built>"`.
15. Create the empty file docs/done/<ID>.done LAST, and only when 11 to 14 are done.

## If you are stuck
16. If a test or book check still fails after two honest attempts, do not fake it:
    commit what works, write both numbers, your diagnosis and the options to
    docs/done/<ID>.blocked, and stop.

## Gates (after P08, P11 and P17)
17. Write the gate file with one line per item, each starting with PASS or FAIL. Fix a
    FAIL if you can; if you cannot, explain it in the gate file and stop.
    - docs/GATE_A.md after P08: checks T-2.1, EX-4.1 to EX-4.5, EX-5.2, EX-10.1 and
      EX-10.2 pass or are explained; FIG-10.1 finds two tear streams; both closed
      circuits balance to 1e-9; every page runs in AppTest with its example loaded; the
      design rules of CLAUDE.md hold on every page; the tests pass.
    - docs/GATE_B.md after P11: the dense-medium, flotation and dewatering pages pass
      their tests and load their examples; checks T-10.6, EX-6.2a and EX-6.2b are
      registered; no test fails or is skipped without a written reason.
    - docs/GATE_C.md after P17: the Report page builds a .docx in the UET format; the
      flowsheet results tabs, the mass-balance page and the sensitivity page run for
      every template; a project saves and opens again unchanged; the tests pass.

## Quality
18. Code: short functions, type hints, docstrings, no dead code and no debug prints.
19. Interface: follow the PAGE RULES and DESIGN RULES of CLAUDE.md on every page you
    create or touch.
