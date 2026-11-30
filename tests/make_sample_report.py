"""Build docs/sample_report.docx with the app itself (Prompt 23).

In streamlit's AppTest: Load demo project, then the demo examples of docs/DEMO.md (Hydrocyclone with
King Example 10.2, the grinding circuit of the Flowsheet studio, the cyclone survey calibration of the
Mass balance page and the goal seek of the Sensitivity studio), each with Add to report; then the
Report page's Build Word report button. The .docx is the one the Report page offers for download.

Run it from the project folder (about two minutes):
    .venv/Scripts/python.exe tests/make_sample_report.py
"""

import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

OUT = ROOT / "docs" / "sample_report.docx"
TIMEOUT = 300
# Demo steps: (page, (tool control key, value) or None, example button key).
DEMOS: tuple[tuple[str, tuple[str, str] | None, str], ...] = (
    ("hydrocyclone", None, "hydrocyclone_example"),
    ("flowsheet", None, "flowsheet_example"),
    ("mass_balance", ("mass_balance_mode", "cyclone"), "mass_balance_demo"),
    ("sensitivity", ("sensitivity_mode", "goal"), "sensitivity_example"),
)
COVER = {"report_title": "BeneSim demonstration: simulation of a grinding circuit with King (2012)"}


def checked(app: AppTest) -> AppTest:
    """Stop with the page's error when it raised one or shows an error message."""
    if app.exception:
        raise RuntimeError(app.exception[0].message)
    if app.error:
        raise RuntimeError(app.error[0].value)
    return app


def click(app: AppTest, key: str) -> AppTest:
    """Press the button `key` and run the page again."""
    return checked(app.button(key=key).click().run())


def run_demo(app: AppTest, page: str, tool: tuple[str, str] | None, example: str) -> None:
    """Open a page, choose its tool, load its example, press Run if it has one, and Add to report."""
    if tool:
        app.session_state[tool[0]] = tool[1]
    checked(app.switch_page(f"app_pages/{page}.py").run())
    click(app, example)
    if tool:
        app.session_state[tool[0]] = tool[1]
        checked(app.run())
    if any(b.key == f"{page}_run" for b in app.button):
        click(app, f"{page}_run")
    click(app, f"{page}_add_report")


def build() -> bytes:
    """The Word report of the demo, built by the Report page."""
    app = checked(AppTest.from_file(str(ROOT / "app.py"), default_timeout=TIMEOUT).run())
    click(app, "project_demo")
    for page, tool, example in DEMOS:
        run_demo(app, page, tool, example)
    checked(app.switch_page("app_pages/report.py").run())
    for key, value in COVER.items():
        app.text_input(key=key).input(value)
    click(app, "report_build_word")
    report, _ = app.session_state["report_built_docx"]
    return report.docx


def main() -> None:
    """Write docs/sample_report.docx."""
    OUT.write_bytes(build())
    print(f"Wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
