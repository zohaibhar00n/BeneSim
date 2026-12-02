"""Build the hand-in zip dist/BeneSim_hand_in.zip and prove that it is complete.

Usage (from the project folder, with the project environment):
    .venv/Scripts/python.exe tools/make_handin.py                     zip with the development/ folder
    .venv/Scripts/python.exe tools/make_handin.py --no-development    zip without the AI build material
    .venv/Scripts/python.exe tools/make_handin.py --check             also unzip it and run the tests there

The zip holds the app (app.py, models, ui, app_pages, reports, data, assets, static, .streamlit), the
docs (without docs/ui_review, docs/plans and docs/done), the tests with pytest.ini, requirements.txt,
README.md, SETUP.md and run_app.bat. The AI build material (prompts/, CLAUDE.md, AUTOPILOT.md,
ORDER.txt, run_all.ps1, kit_assets/, tools/, docs/plans, docs/done) goes in a development/ folder
inside the zip, so the method is shown openly. Caches, the virtual environment, .git, logs and dist
are left out.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ZIP_PATH = ROOT / "dist" / "BeneSim_hand_in.zip"
APP_PARTS = ("app.py", "models", "ui", "app_pages", "reports", "data", "assets", "static", "docs", "tests",
             ".streamlit", "requirements.txt", "pytest.ini", "README.md", "SETUP.md", "run_app.bat")
DEVELOPMENT_PARTS = ("prompts", "CLAUDE.md", "AUTOPILOT.md", "ORDER.txt", "run_all.ps1", "kit_assets", "tools",
                     "docs/plans", "docs/done")
DEVELOPMENT = "development"
SKIPPED_NAMES = {"__pycache__", ".pytest_cache", ".venv", ".vscode", ".git", "logs", "dist"}
SKIPPED_DOCS = ("docs/ui_review", "docs/plans", "docs/done")  # docs/plans and docs/done go to development/


def skipped(relative: Path) -> bool:
    """True for caches, the environment, git, logs and dist, and the docs that do not go in the app part."""
    if SKIPPED_NAMES.intersection(relative.parts) or relative.suffix == ".pyc":
        return True
    text = relative.as_posix()
    return any(text == d or text.startswith(d + "/") for d in SKIPPED_DOCS)


def files_of(part: str) -> list[Path]:
    """The files of one part (a file or a folder) relative to ROOT; missing parts give nothing."""
    path = ROOT / part
    if path.is_file():
        return [Path(part)]
    if not path.is_dir():
        return []
    return sorted(p.relative_to(ROOT) for p in path.rglob("*") if p.is_file())


def build_zip(development: bool = True, target: Path = ZIP_PATH) -> Path:
    """Write the hand-in zip to `target`; with `development`, the AI build material under development/."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for part in APP_PARTS:
            for relative in files_of(part):
                if not skipped(relative):
                    z.write(ROOT / relative, relative.as_posix())
        if development:
            for part in DEVELOPMENT_PARTS:
                for relative in files_of(part):
                    if not SKIPPED_NAMES.intersection(relative.parts) and relative.suffix != ".pyc":
                        z.write(ROOT / relative, f"{DEVELOPMENT}/{relative.as_posix()}")
    return target


def run_tests_in_copy(zip_path: Path) -> int:
    """Unzip `zip_path` into a temporary folder and run the test suite there with this project's
    Python; returns pytest's exit code (0 = every test passed)."""
    python = Path(sys.executable)
    with tempfile.TemporaryDirectory(prefix="benesim_handin_") as folder:
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(folder)
        print(f"Running the tests in {folder} ...")
        return subprocess.run([str(python), "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=folder,
                              check=False).returncode


def main() -> int:
    """Build the zip, print its size and, with --check, run the tests in an unzipped copy."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--no-development", action="store_true", help="leave the AI build material out")
    parser.add_argument("--check", action="store_true", help="unzip to a temporary folder and run the tests there")
    args = parser.parse_args()
    path = build_zip(development=not args.no_development)
    with zipfile.ZipFile(path) as z:
        count = len(z.namelist())
    print(f"{path.relative_to(ROOT).as_posix()}: {path.stat().st_size / 1e6:.1f} MB, {count} files")
    return run_tests_in_copy(path) if args.check else 0


if __name__ == "__main__":
    sys.exit(main())
