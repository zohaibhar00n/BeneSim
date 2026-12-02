"""The Size analysis page with the book example loaded (King Table 2.1), in AppTest."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

PAGE = Path(__file__).resolve().parent.parent / "app_pages" / "size_analysis.py"


@pytest.fixture
def at() -> AppTest:
    """The page with Load book example pressed."""
    app = AppTest.from_file(str(PAGE), default_timeout=60).run()
    app.button(key="size_analysis_example").click().run()
    assert not app.exception
    return app


def test_example_cards(at: AppTest) -> None:
    assert [m.value for m in at.metric] == ["717.6 µm", "1,886 µm", "Rosin-Rammler", "1.024 % points"]
    assert not at.error


def test_every_straight_line_view_runs(at: AppTest) -> None:
    for axes in ("rosin_rammler", "log_normal", "logistic", "ggs"):
        at.segmented_control(key="size_analysis_axes").set_value(axes).run()
        assert not at.exception


def test_use_as_feed_stores_the_stream(at: AppTest) -> None:
    at.button(key="size_analysis_use_feed").click().run()
    feed = at.session_state["feed"]
    assert feed.solids_tph == pytest.approx(100.0) and feed.grid.n == 17
    assert at.session_state["feed_source"] == "Size analysis"
    assert "Stored feed (Size analysis)" in at.selectbox(key="size_analysis_feed_source").options


def test_add_to_report(at: AppTest) -> None:
    at.button(key="size_analysis_add_report").click().run()
    item = at.session_state["report_items"][0]
    assert item["title"] == "Size analysis" and item["check_ids"] == ["T-2.1"]
    assert item["results"][2] == {"name": "Best model", "value": "Rosin-Rammler", "unit": ""}
    assert len(item["charts"]) == 3


def test_book_check_tab_shows_t_2_1(at: AppTest) -> None:
    assert any("T-2.1: Reference value" in m.value for m in at.markdown)


def test_example_resets_changes(at: AppTest) -> None:
    at.number_input(key="size_analysis_feed_solids").set_value(250.0).run()
    at.toggle(key="size_analysis_feed_retained").set_value(True).run()
    at.button(key="size_analysis_example").click().run()
    assert at.number_input(key="size_analysis_feed_solids").value == 100.0
    assert not at.toggle(key="size_analysis_feed_retained").value


LAB_CSV = "size_um,mass_retained_g\n2000,5\n1400,10\n1000,20\n710,25\n500,20\n355,10\n250,5\n180,3\n,2\n"


def test_load_my_lab_data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """P26: "Load my lab data" appears when data/own holds a lab file and loads its masses as Own data."""
    import ui.inputs

    monkeypatch.setattr(ui.inputs, "LAB_DIR", tmp_path)
    (tmp_path / "sieve_template.csv").write_text("size_um,mass_retained_g\n2000,0\n,0\n", encoding="utf-8")
    app = AppTest.from_file(str(PAGE), default_timeout=60).run()
    assert not [b for b in app.button if b.key == "size_analysis_lab_data"]  # only the template: no button
    (tmp_path / "my_sieve_test.csv").write_text(LAB_CSV, encoding="utf-8")
    app.run()
    app.button(key="size_analysis_lab_data").click().run()
    assert not app.exception and not app.error
    assert app.selectbox(key="size_analysis_feed_source").value == "Own data"
    assert app.toggle(key="size_analysis_feed_retained").value is True
    own = app.session_state["size_analysis_feed_own"]
    assert own.meshes_um[0] == 2000.0 and own.passing_pct[0] == pytest.approx(95.0)
    assert own.passing_pct[-1] == pytest.approx(2.0)
    assert [m.label for m in app.metric][:2] == ["D50 from the data", "D80 from the data"]


def test_a_bad_lab_file_gives_a_plain_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import ui.inputs

    monkeypatch.setattr(ui.inputs, "LAB_DIR", tmp_path)
    (tmp_path / "broken.csv").write_text("size_um,mass_retained_g\n2000,abc\n", encoding="utf-8")
    app = AppTest.from_file(str(PAGE), default_timeout=60).run()
    app.button(key="size_analysis_lab_data").click().run()
    assert not app.exception
    assert app.error[0].value.startswith("broken.csv: ")
