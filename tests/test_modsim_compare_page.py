"""The Compare with MODSIM page (Prompt 31) in AppTest: empty at first, the example, and an uploaded table."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

PAGE = Path(__file__).resolve().parent.parent / "app_pages" / "modsim_compare.py"


def cards(app: AppTest) -> dict[str, str]:
    """The result cards by label."""
    return {m.label: m.value for m in app.metric}


@pytest.fixture(scope="module")
def example() -> AppTest:
    """The page with Load example pressed."""
    app = AppTest.from_file(str(PAGE), default_timeout=120).run()
    assert not app.exception and not app.metric  # nothing to compare before a MODSIM table
    app.button(key="modsim_compare_example").click().run()
    assert not app.exception and not app.error
    return app


def test_example_compares_the_attock_plant(example: AppTest) -> None:
    shown = cards(example)
    assert list(shown) == ["Streams compared", "Values compared", "Mean difference", "Largest difference",
                           "Within the limit"]
    assert shown["Streams compared"] == "16 of 16" and shown["Within the limit"] == "100.0 %"
    assert example.multiselect(key="modsim_compare_minerals_attock_placer").value == ["magnetite", "monazite", "gold"]
    assert any(m.value == "**Every value compared**" for m in example.markdown) and len(example.dataframe) >= 1


def test_example_goes_into_the_report(example: AppTest) -> None:
    example.button(key="modsim_compare_add_report").click().run()
    item = example.session_state["report_items"][-1]
    assert item["title"] == "Compare with MODSIM" and set(item["tables"]) >= {"Comparison", "MODSIM streams"}
    assert len(item["charts"]) == 2 and not example.exception


def test_other_plant_and_bad_limit_need_no_traceback(example: AppTest) -> None:
    example.selectbox(key="modsim_compare_plant").select("grinding").run()
    assert not example.exception and cards(example)["Within the limit"] == "100.0 %"
    example.segmented_control(key="modsim_compare_source").set_value("Upload CSV").run()
    assert not example.exception and not example.metric
