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
