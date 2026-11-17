# Setup task for Claude Code (BeneSim)

I am on Windows and I am not an experienced programmer. Set up this folder for the
BeneSim project. Explain each step in one simple sentence. Ask me before anything that
needs administrator rights and wait for my answer. Use forward slashes in paths.

1. Check what is installed and show me a small table: `winget --version`,
   `py --version`, `python --version`, `git --version`, `pandoc --version`,
   `claude --version`.
2. Python 3.14 for my user only, if it is missing:
   `winget install -e --id Python.Python.3.14 --scope user --accept-package-agreements --accept-source-agreements`
   If that ID is not found, run `winget search Python.Python` and use the 3.14 entry.
   If winget itself is missing, tell me to install Python 3.14 from python.org (with
   "Add python.exe to PATH" ticked) and stop.
3. Git, if it is missing:
   `winget install -e --id Git.Git --accept-package-agreements --accept-source-agreements`
   (Windows may ask me to allow it.)
4. Optional, for real Word equations in the report: Pandoc, if it is missing:
   `winget install -e --id JohnMacFarlane.Pandoc --accept-package-agreements --accept-source-agreements`
   If this fails, carry on: the report will then show equations as plain text.
5. Programs installed just now are not yet on this terminal's PATH. Use their full
   paths (Python is usually in %LOCALAPPDATA%/Programs/Python/Python314/python.exe), or
   tell me to close and reopen VS Code and then type "continue setup".
6. Create the environment with Python 3.14: `<that python> -m venv .venv`, then
   `.venv/Scripts/python.exe -m pip install --upgrade pip` and
   `.venv/Scripts/python.exe -m pip install streamlit plotly numpy scipy pandas openpyxl networkx python-docx matplotlib pytest`
7. Check: `.venv/Scripts/python.exe -m streamlit version`, and one Python command that
   imports all ten packages and prints their versions.
8. Git: `git init` if needed. If `git config user.name` or `git config user.email` is
   empty, ask me for them and set them for this repository only. Create .gitignore with
   the lines .venv/  __pycache__/  .pytest_cache/  logs/  *.pyc
   Then commit everything as "P00: setup".
9. The Claude Code command line, needed only for the fully automatic mode
   (run_all.ps1). The VS Code panel has its own copy, but the terminal needs this one.
   If `claude --version` fails, install it with
   `winget install -e --id Anthropic.ClaudeCode`
   and tell me to open a NEW terminal, run `claude` once, sign in, and type /exit.
10. Logos for the Word report: create the folder assets/ if needed. If
    assets/uet_logo.png and assets/dept_logo.png are missing, remind me to copy the
    university and department logos from an earlier CEP report into assets/ with those
    names (or to upload an earlier report on the Report page later).
11. Tell me how to choose .venv as the Python interpreter in VS Code.
12. Write docs/SETUP_REPORT.md with the table of installed versions and show it to me.

Do not change prompts/, kit_assets/, AUTOPILOT.md, ORDER.txt, README_FIRST.txt or
run_all.ps1.
