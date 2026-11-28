"""Build data/demo_project.benesim from book data only (Prompt 16):

- the feeds King Table 2.1 and King Fig. 10.8 (data/, with their stated pulp settings);
- the grinding and crushing templates as flowsheets of the builder;
- the Example 10.2 cyclone settings: the Hydrocyclone page with Load book example pressed;
- three cases of the grinding circuit, saved through the Flowsheet studio at a fresh feed of
  120, 163.2 and 200 t/h;
- no report items.

Run it from the project folder: .venv/Scripts/python.exe tests/make_demo_project.py
"""

import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from models.project import DEMO_NAME, new_meta, stream_from_points, to_json  # noqa: E402
from models.templates import template_spec  # noqa: E402
from ui.about import APP_VERSION, AUTHOR  # noqa: E402
from ui.inputs import book_feeds  # noqa: E402

OUT = ROOT / "data" / "demo_project.benesim"
FEEDS = {"Demo: King Table 2.1": "King Table 2.1", "Demo: King Fig. 10.8": "King Fig. 10.8"}  # name -> book feed
TEMPLATES = ("grinding", "crushing")
FEED_RATES = (120.0, 163.2, 200.0)  # t/h, fresh feed of the three grinding cases
FEED_RATE_KEY = "flowsheet_grinding_feed_solids_tph"
CREATED = datetime(2026, 11, 28, 9, 0, 0)  # fixed, so the file only changes with its contents
TIMEOUT = 300


def page_with_project(page: str) -> None:
    """AppTest script: run one page, then keep the project of the session in "demo_project"."""
    import runpy

    import streamlit as st

    from ui.project import collect_state

    runpy.run_path(page, run_name="__main__")
    st.session_state["demo_project"] = collect_state()


def open_page(name: str) -> AppTest:
    """The page app_pages/<name>.py in AppTest, run once."""
    app = AppTest.from_function(page_with_project, args=(str(ROOT / "app_pages" / f"{name}.py"),),
                                default_timeout=TIMEOUT)
    return checked(app.run())


def checked(app: AppTest) -> AppTest:
    """Stop with the page's error when it raised one."""
    if app.exception:
        raise RuntimeError(app.exception[0].message)
    return app


def cyclone_settings() -> dict[str, Any]:
    """The Hydrocyclone page's settings with King Example 10.2 loaded."""
    app = open_page("hydrocyclone")
    checked(app.button(key="hydrocyclone_example").click().run())
    return app.session_state["demo_project"]["settings"]


def grinding_cases() -> list[dict[str, Any]]:
    """Three cases of the grinding circuit, solved and saved on the Flowsheet studio page."""
    app = open_page("flowsheet")
    checked(app.button(key="flowsheet_example").click().run())
    for rate in FEED_RATES:
        app.number_input(key=FEED_RATE_KEY).set_value(rate)
        checked(app.button(key="flowsheet_run").click().run())
        checked(app.text_input(key="flowsheet_case_name").input(f"Fresh feed {rate:g} t/h").run())
        checked(app.button(key="flowsheet_save_case").click().run())
    return app.session_state["cases"]


def feeds() -> dict[str, dict[str, Any]]:
    """The two book feeds as library entries, with the pulp settings of the feed editor."""
    feeds = {}
    for name, book in FEEDS.items():
        spec = book_feeds()[book]
        stream = stream_from_points(spec.meshes_um, spec.passing_pct, spec.solids_tph, spec.percent_solids,
                                    spec.density_t_m3)
        feeds[name] = {"stream": stream, "source": f"{book}, data/ (demo project)"}
    return feeds


def demo_state() -> dict[str, Any]:
    """The whole demo project, for models/project.to_json."""
    flowsheets = {spec["title"]: spec for spec in (template_spec(t) for t in TEMPLATES)}
    return {"meta": new_meta(DEMO_NAME, AUTHOR, APP_VERSION, CREATED), "settings": cyclone_settings(),
            "feeds": feeds(), "flowsheets": flowsheets, "report_items": [], "cases": grinding_cases(),
            "calibrations": {}}


if __name__ == "__main__":
    OUT.write_text(to_json(demo_state()), encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)}")
