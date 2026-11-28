"""Project files (models/project.py), the Library data and the Project menu (ui/project.py)."""

import json
import math
from pathlib import Path

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from models.project import (DEMO_NAME, MINERALS_FILE, PROJECT_VERSION, SKIP, feed_csv, feed_from_csv, feed_row,
                            file_name, from_json, json_safe, mineral, read_minerals, select_settings,
                            stream_from_points, to_json)
from models.sizes import DATA_DIR, read_size_csv
from models.stream import ParticleType, Stream
from models.templates import template_spec
from ui.report import make_report_item

ROOT = Path(__file__).resolve().parent.parent
DEMO = DATA_DIR / "demo_project.benesim"
TIMEOUT = 120


def book_stream(file: str, solids: float, percent: float, density: float) -> Stream:
    """A book feed of data/ as a Stream."""
    return stream_from_points(*read_size_csv(DATA_DIR / file), solids, percent, density)


def two_type_stream() -> Stream:
    """A stream of two particle types with props, as flotation streams carry."""
    grid_stream = book_stream("table_2_1_sieve.csv", 100.0, 60.0, 2.65)
    types = [ParticleType("chalcopyrite", 4.2, {"Cu": 34.63}), ParticleType("gangue", 2.65, {"Cu": 0.0})]
    solids = np.column_stack([grid_stream.solids[:, 0] * 0.03, grid_stream.solids[:, 0] * 0.97])
    return Stream(grid_stream.grid, types, solids, 40.0)


def same_stream(a: Stream, b: Stream) -> bool:
    """Streams equal within 1e-12: meshes, types, solids and water."""
    return (np.allclose(a.grid.meshes, b.grid.meshes, rtol=1e-12, atol=0)
            and [(t.name, t.density_t_m3, t.props) for t in a.types] == [(t.name, t.density_t_m3, t.props)
                                                                         for t in b.types]
            and np.allclose(a.solids, b.solids, rtol=1e-12, atol=1e-12) and math.isclose(a.water_tph, b.water_tph,
                                                                                        rel_tol=1e-12))


def small_project() -> dict:
    """Two feeds, the grinding template, one report item and one case."""
    item = make_report_item("screen", "Vibrating screen", "King Sec. 4.4", [("Feed rate", 99.4, "t/h")],
                            [("Efficiency", 0.83, "")], charts=[{"kind": "line", "title": "T", "series": []}])
    case = {"page": "flowsheet", "name": "Base case", "inputs": [{"name": "Feed", "value": 163.2, "unit": "t/h"}],
            "results": [{"name": "Circulating load", "value": 238.45, "unit": "%"}], "charts": [],
            "time": "2026-11-28T10:00:00"}
    return {"meta": {"name": "Test plant", "author": "Zohaib", "created": "2026-11-28T09:00:00",
                     "modified": "2026-11-28T09:30:00", "app_version": "1.0"},
            "settings": {"hydrocyclone_Dc": 0.38, "hydrocyclone_mode": "plitt", "screen_dry": True},
            "feeds": {"Table 2.1": {"stream": book_stream("table_2_1_sieve.csv", 100.0, 60.0, 2.65), "source": "book"},
                      "Rougher feed": {"stream": two_type_stream(), "source": "Flotation"}},
            "flowsheets": {"Grinding": template_spec("grinding")}, "report_items": [item], "cases": [case],
            "calibrations": {"calibrated_cyclone": {"kS": 1.903, "kD": 1.043, "kL": 0.3566}}}


# ---- Stream.to_dict -----------------------------------------------------------------------------


def test_stream_dict_round_trip() -> None:
    stream = two_type_stream()
    data = stream.to_dict()
    assert set(data) == {"meshes_um", "types", "solids_tph", "water_tph"}
    assert json.loads(json.dumps(data)) == data
    assert same_stream(Stream.from_dict(data), stream)


def test_stream_from_bad_dict() -> None:
    with pytest.raises(ValueError, match="incomplete"):
        Stream.from_dict({"meshes_um": [100.0, 50.0]})


# ---- to_json and from_json ----------------------------------------------------------------------


def test_project_survives_to_json_and_from_json() -> None:
    state = small_project()
    project = from_json(to_json(state))
    assert project["warnings"] == []
    assert project["benesim_project"] == PROJECT_VERSION
    assert project["meta"] == state["meta"]
    assert project["settings"] == state["settings"]
    for name, feed in state["feeds"].items():
        assert project["feeds"][name]["source"] == feed["source"]
        assert same_stream(Stream.from_dict(project["feeds"][name]["stream"]), feed["stream"])
    assert project["flowsheets"] == json.loads(json.dumps(state["flowsheets"]))
    assert project["report_items"] == state["report_items"]
    assert project["cases"] == state["cases"]
    assert project["calibrations"] == state["calibrations"]


def test_only_json_safe_values_are_saved() -> None:
    state = {"settings": {"a_x": 1.5, "a_arr": np.array([1.0]), "a_nan": math.nan, "a_ok": [1, "two", None]}}
    saved = json.loads(to_json(state))["settings"]
    assert saved == {"a_x": 1.5, "a_ok": [1, "two", None]}
    assert json_safe((1, 2)) == [1, 2]
    assert json_safe({1: "a"}) is SKIP


def test_select_settings_takes_page_values_only() -> None:
    state = {"hydrocyclone_Dc": 0.38, "hydrocyclone_points": (np.array([1.0]),), "feeds": {}, "screen_run": False,
             "hydrocyclonex": 1, "flowsheets": {}}
    assert select_settings(state, ["hydrocyclone", "screen"], exclude={"screen_run"}) == {"hydrocyclone_Dc": 0.38}


def test_newer_file_opens_with_a_warning() -> None:
    data = json.loads(to_json(small_project()))
    data["benesim_project"] = 99
    data["future_section"] = {"x": 1}
    project = from_json(json.dumps(data))
    assert len(project["warnings"]) == 1
    assert "newer BeneSim" in project["warnings"][0] and "99" in project["warnings"][0]
    assert "future_section" not in project
    assert project["cases"] == small_project()["cases"]


def test_unknown_keys_are_ignored() -> None:
    project = from_json(json.dumps({"benesim_project": 1, "extra": [1, 2], "meta": {"name": "A", "colour": "red"}}))
    assert "extra" not in project and project["meta"]["name"] == "A" and "colour" not in project["meta"]
    assert project["feeds"] == {} and project["cases"] == []


@pytest.mark.parametrize("text", ["{not json", "[1, 2]", '{"meta": {}}', '{"benesim_project": "one"}',
                                  '{"benesim_project": 1, "cases": {"a": 1}}',
                                  '{"benesim_project": 1, "feeds": {"F": {"stream": {"meshes_um": [1]}}}}',
                                  b"\xff\xfe\x00"])
def test_broken_file_raises_a_plain_value_error(text: str | bytes) -> None:
    with pytest.raises(ValueError, match="BeneSim project|damaged"):
        from_json(text)


def test_file_name_is_safe() -> None:
    assert file_name("Plant A/B: March") == "Plant A_B_ March.benesim"
    assert file_name("  ") == "BeneSim project.benesim"


# ---- Library data -------------------------------------------------------------------------------


def test_minerals_table_holds_the_prompt_values_only() -> None:
    table = read_minerals().set_index("name")
    assert MINERALS_FILE.name == "minerals.csv"
    assert table["density_kg_m3"].to_dict() == {"quartz": 2670.0, "magnetite": 5010.0, "glass": 2820.0,
                                                "galena": 7500.0, "chalcopyrite": 4200.0, "gangue": 2650.0,
                                                "ore": 3500.0}
    assert table.loc["quartz", "source"] == "King Ex. 4.5" and table.loc["glass", "source"] == "King Ex. 4.1"
    assert table.loc["galena", "source"] == "King Ex. 9.2"
    assert table.loc["chalcopyrite", "assays"] == "Cu_pct=34.63"
    assert table.loc["ore", "source"] == "assumed for Example 10.2"
    assert (table["source"] != "").all()


def test_user_mineral_without_source_is_marked_user() -> None:
    assert mineral(" pyrite ", 5000.0)["source"] == "user"
    assert mineral("pyrite", 5000.0, source="My lab")["source"] == "My lab"
    with pytest.raises(ValueError, match="Density"):
        mineral("pyrite", -1.0)
    with pytest.raises(ValueError, match="name"):
        mineral(" ", 5000.0)


def test_feed_csv_export_and_import_round_trip() -> None:
    stream = book_stream("table_2_1_sieve.csv", 100.0, 60.0, 2.65)
    again = feed_from_csv(feed_csv(stream), 100.0, 60.0, 2.65)
    assert same_stream(again, stream)
    row = feed_row("Table 2.1", "book", stream)
    assert row["Solids (t/h)"] == pytest.approx(100.0) and row["Solids (%)"] == pytest.approx(60.0)
    assert row["Particle types"] == 1 and row["D80 (um)"] > row["D50 (um)"] > 0


@pytest.mark.parametrize(("text", "match"), [("size,passing\n100,50\n", "mesh_um"),
                                             ("mesh_um,percent_passing\n100,50\n200,80\n50,60\n", "Passing"),
                                             ("mesh_um,percent_passing\n100,\n50,20\n", "number"),
                                             ("mesh_um,percent_passing\n", "no sieve points")])
def test_feed_import_uses_the_feed_editor_checks(text: str, match: str) -> None:
    with pytest.raises(ValueError, match=match):
        feed_from_csv(text, 100.0, 60.0, 2.65)


# ---- the demo project ---------------------------------------------------------------------------


def test_demo_project_opens() -> None:
    project = from_json(DEMO.read_text(encoding="utf-8"))
    assert project["warnings"] == [] and project["meta"]["name"] == DEMO_NAME
    assert list(project["feeds"]) == ["Demo: King Table 2.1", "Demo: King Fig. 10.8"]
    assert len(project["flowsheets"]) == 2 and project["report_items"] == []
    assert project["settings"]["hydrocyclone_Dc"] == 0.38 and project["settings"]["hydrocyclone_n_cyclones"] == 3
    loads = [next(r["value"] for r in c["results"] if r["name"] == "Circulating load") for c in project["cases"]]
    assert loads == pytest.approx([193.7, 238.4, 278.7], rel=0.01)


# ---- the Project menu (AppTest) -----------------------------------------------------------------


@pytest.fixture(scope="module")
def demo_app() -> AppTest:
    """The app with Load demo project pressed on Home."""
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=TIMEOUT).run()
    app.button(key="home_demo").click().run()
    assert not app.exception
    return app


def test_load_demo_project_restores_the_session(demo_app: AppTest) -> None:
    state = demo_app.session_state
    assert state["project_name"] == DEMO_NAME
    assert len(state["cases"]) == 3 and state["report_items"] == []
    assert set(state["feeds"]) == {"Demo: King Table 2.1", "Demo: King Fig. 10.8"}
    assert isinstance(state["feeds"]["Demo: King Table 2.1"]["stream"], Stream)
    assert state["hydrocyclone_Dc"] == 0.38
    assert "Saved cases: 3" in demo_app.sidebar.caption[1].value


def test_project_menu_has_its_controls(demo_app: AppTest) -> None:
    assert demo_app.text_input(key="project_name").value == DEMO_NAME
    assert demo_app.button(key="project_new").label == "New"
    assert demo_app.button(key="project_demo").label == "Load demo project"


def test_hydrocyclone_runs_with_the_restored_settings(demo_app: AppTest) -> None:
    demo_app.switch_page("app_pages/hydrocyclone.py").run()
    assert not demo_app.exception
    assert demo_app.number_input(key="hydrocyclone_Dc").value == 0.38


def test_new_project_asks_first() -> None:
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=TIMEOUT).run()
    app.button(key="project_new").click().run()
    assert not app.exception
    assert app.button(key="project_new_yes").label == "New project"


def test_saved_project_opens_again_unchanged() -> None:
    """Runs inside AppTest: open the demo project, collect it and open the collected text again."""
    def script() -> None:
        import streamlit as st

        from models.project import from_json, to_json
        from models.sizes import DATA_DIR
        from ui.project import collect_state, restore_state

        if "first" not in st.session_state:
            restore_state(from_json((DATA_DIR / "demo_project.benesim").read_text(encoding="utf-8")))
            first = to_json(collect_state())
            restore_state(from_json(first))
            st.session_state["first"], st.session_state["second"] = first, to_json(collect_state())

    app = AppTest.from_function(script, default_timeout=TIMEOUT).run()
    assert not app.exception
    first, second = json.loads(app.session_state["first"]), json.loads(app.session_state["second"])
    assert first == second
    demo = json.loads(DEMO.read_text(encoding="utf-8"))
    for name in ("settings", "feeds", "flowsheets", "report_items", "calibrations"):
        assert first[name] == demo[name], name
    assert [{k: v for k, v in c.items() if k != "uid"} for c in first["cases"]] == demo["cases"]


def test_feed_editor_lists_the_library_feeds(demo_app: AppTest) -> None:
    demo_app.switch_page("app_pages/size_analysis.py").run()
    assert not demo_app.exception
    options = demo_app.selectbox(key="size_analysis_feed_source").options
    assert {"Stored feed (Demo: King Table 2.1)", "Stored feed (Demo: King Fig. 10.8)"} <= set(options)
    demo_app.selectbox(key="size_analysis_feed_source").select("Stored feed (Demo: King Fig. 10.8)").run()
    assert not demo_app.exception


def test_builder_lists_the_project_flowsheets(demo_app: AppTest) -> None:
    demo_app.switch_page("app_pages/flowsheet.py").run()
    assert not demo_app.exception
    options = demo_app.selectbox(key="flowsheet_builder_template").options
    assert "Project: Grinding circuit (Geco)" in options
    demo_app.selectbox(key="flowsheet_builder_template").select("Project: Grinding circuit (Geco)").run()
    demo_app.button(key="flowsheet_builder_copy").click().run()
    assert not demo_app.exception
