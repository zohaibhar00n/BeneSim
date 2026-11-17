# BeneSim setup report

Date: 2026-11-17 · Windows 11 Pro (build 26100) · Project folder: `E:/BebeSim`

## Installed tools

| Tool | Before setup | After setup | Where it is |
|---|---|---|---|
| winget | v1.29.380 | v1.29.380 | built into Windows |
| py (Python launcher) | not installed | Python 3.14.10 | `%LOCALAPPDATA%/Programs/Python/Launcher/py.exe` (your user only) |
| python | not installed (only the Microsoft Store shortcut) | Python 3.14.10 | `%LOCALAPPDATA%/Programs/Python/Python314/python.exe` (your user only) |
| git | not installed | 2.56.0.windows.4 | `C:/Program Files/Git/cmd/git.exe` (all users) |
| pandoc | not installed | 3.14 | `%LOCALAPPDATA%/Pandoc/pandoc.exe` (your user only) |
| claude (Claude Code command line) | 2.1.293 | 2.1.293, signed in | `%APPDATA%/npm/claude.cmd` |

## Project environment (`.venv`)

Python 3.14.10 with pip 26.3. Always run Python for this project as `.venv/Scripts/python.exe`.

| Package | Version |
|---|---|
| streamlit | 1.67.0 |
| plotly | 7.1.0 |
| numpy | 2.5.5 |
| scipy | 1.18.1 |
| pandas | 3.1.1 |
| openpyxl | 3.1.5 |
| networkx | 3.7 |
| python-docx | 1.2.0 |
| matplotlib | 3.11.2 |
| pytest | 9.2.0 |

Checks: `.venv/Scripts/python.exe -m streamlit version` printed "Streamlit, version 1.67.0",
and all ten packages import without errors.

## Git

- This folder is a Git repository (branch `master`).
- Name and email are set for this repository only: Zohaib Haroon, 2023min6@student.uet.edu.pk.
- `.gitignore` skips `.venv/`, `__pycache__/`, `.pytest_cache/`, `logs/` and `*.pyc`.
- First commit: "P00: setup".

## Still to do

1. Close VS Code completely and open it again, so the terminal and the Claude panel find
   python, git and pandoc by name.
2. Logos for the Word report: copy the university and department logos from an earlier CEP
   report into `assets/` as `uet_logo.png` and `dept_logo.png` (or upload an earlier report
   on the Report page later).
3. Install the VS Code "Python" extension (by Microsoft) and choose `.venv` as the
   interpreter.

## Notes

- Python was installed with `InstallLauncherAllUsers=0`, so it needed no administrator rights.
  Git was installed for all users, with your permission.
- Windows blocks PowerShell scripts on this computer, so in a PowerShell terminal type
  `claude.cmd` instead of `claude`. `run_all.ps1` is not affected, because it is started
  with `-ExecutionPolicy Bypass`.
- The `claude` command line knows every option `run_all.ps1` uses.
