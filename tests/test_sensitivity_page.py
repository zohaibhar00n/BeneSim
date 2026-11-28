"""The Sensitivity studio page in AppTest: the book example, every mode with a single-unit target,
and a one-way sweep of every template."""

import io
import json
from pathlib import Path

import docx
import pytest
from streamlit.testing.v1 import AppTest

from models.checks import run_all
from models.project import from_json
from models.templates import TEMPLATES
from reports.word_report import build_report

PAGE = Path(__file__).resolve().parent.parent / "app_pages" / "sensitivity.py"
MODES = ("sweep", "map", "tornado", "goal")


def number(card: str) -> float:
    """The number on a card such as "100.0 µm" or ":orange[3]"."""
    return float(card.removeprefix(":orange[").removesuffix("]").split()[0].replace(",", ""))


def page() -> AppTest:
    """The page as it opens."""
    app = AppTest.from_file(str(PAGE), default_timeout=120).run()
    assert not app.exception
    return app


def choose(app: AppTest, group: str, target: str) -> AppTest:
    """Pick a target of a group."""
    app.segmented_control(key="sensitivity_group").set_value(group).run()
    app.selectbox(key=f"sensitivity_target|{group}").set_value(target).run()
    assert not app.exception
    return app


def mode(app: AppTest, name: str) -> AppTest:
    """Switch the mode, and press Run when the study needs it."""
    app.segmented_control(key="sensitivity_mode").set_value(name).run()
    if any(b.key == "sensitivity_run" for b in app.button):
        app.button(key="sensitivity_run").click().run()
    assert not app.exception and not app.error
    return app


def test_book_example_is_the_bond_goal_seek() -> None:
    app = page()
    app.button(key="sensitivity_example").click().run()
    assert not app.exception and not app.error
    assert app.metric[0].value == "100.0 µm"  # the large answer card
    assert [number(m.value) for m in app.metric[1:3]] == [10.8, 10.8]


@pytest.mark.parametrize("name", MODES)
def test_every_mode_runs_with_a_single_unit(name: str) -> None:
    app = mode(choose(page(), "Units", "unit:cyclone_plitt"), name)
    assert 3 <= len(app.metric) <= 6
    assert app.tabs and app.button(key="sensitivity_add_report")
    if name == "map":
        assert app.slider(key="sensitivity_map_points|unit:cyclone_plitt").max == 15
    app.button(key="sensitivity_add_report").click().run()
    item = app.session_state["report_items"][-1]
    assert item["page"] == "sensitivity" and item["charts"]


def test_modes_keep_their_inputs() -> None:
    app = page()
    app.button(key="sensitivity_example").click().run()
    for name in ("sweep", "tornado", "goal"):
        mode(app, name)
    assert app.metric[0].value == "100.0 µm"


def test_a_target_outside_the_range_is_a_plain_error() -> None:
    app = page()
    app.button(key="sensitivity_example").click().run()
    app.number_input(key="sensitivity_goal_target|tool:bond|energy").set_value(50.0).run()
    assert not app.exception
    assert "Try a wider range" in app.error[0].value


@pytest.mark.parametrize("key", list(TEMPLATES))
def test_every_template_runs_a_sweep(key: str) -> None:
    app = choose(page(), "Flowsheets", f"flowsheet:{key}")
    assert any(b.key == "sensitivity_run" for b in app.button)
    app.slider(key=f"sensitivity_sweep_points|flowsheet:{key}").set_value(3).run()
    app.button(key="sensitivity_run").click().run()
    assert not app.exception and not app.error
    assert len(app.metric) == 5
    if key == "grinding":
        assert number(app.metric[1].value) == pytest.approx(238.5, abs=0.1)  # circulating load at the base
    app.segmented_control(key="sensitivity_mode").set_value("map").run()
    assert app.slider(key=f"sensitivity_map_points|flowsheet:{key}").max == 7  # 7 x 7 for flowsheets


def test_map_and_tornado_go_into_the_word_report(tmp_path: Path) -> None:
    app = mode(choose(page(), "Units", "unit:cyclone_plitt"), "map")
    app.button(key="sensitivity_add_report").click().run()
    mode(app, "tornado").button(key="sensitivity_add_report").click().run()
    items = app.session_state["report_items"]
    assert [c["kind"] for item in items for c in item["charts"]] == ["contour", "hbar"]
    data = build_report(items, {}, run_all(), tmp_path)
    xml = docx.Document(io.BytesIO(data)).element.xml
    assert "Sensitivity studio" in xml and xml.count("SEQ Figure") == 2


def test_study_settings_survive_a_project_file() -> None:
    def script() -> None:
        import streamlit as st

        from models.project import to_json
        from ui.project import collect_state

        st.session_state.update({"sensitivity_group": "Tool models", "sensitivity_mode": "goal",
                                 "sensitivity_lo|tool:bond|P80": 50.0, "sensitivity_tornado_params|tool:bond": ["Wi"]})
        st.session_state["text"] = to_json(collect_state())

    app = AppTest.from_function(script, default_timeout=60).run()
    settings = from_json(app.session_state["text"])["settings"]
    assert settings["sensitivity_lo|tool:bond|P80"] == 50.0 and settings["sensitivity_mode"] == "goal"
    assert json.loads(json.dumps(settings)) == settings
