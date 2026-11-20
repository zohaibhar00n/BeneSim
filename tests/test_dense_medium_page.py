"""The Dense-medium separation page with the book example loaded (King Table 10.6 coal), in
AppTest."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

PAGE = Path(__file__).resolve().parent.parent / "app_pages" / "dense_medium.py"
EXAMPLE_CARDS = ["83.0 %", "5.5 %", "53.0 %", "83.4 / 5.5 %", "99.5 %"]


@pytest.fixture
def at() -> AppTest:
    """The page with Load book example pressed."""
    app = AppTest.from_file(str(PAGE), default_timeout=60).run()
    app.button(key="dense_medium_example").click().run()
    assert not app.exception
    return app


def cards(app: AppTest) -> list[str]:
    """The values on the result cards."""
    return [m.value for m in app.metric]


def report_item(app: AppTest) -> dict:
    """Press Add to report and return the item it stored."""
    app.button(key="dense_medium_add_report").click().run()
    return app.session_state["report_items"][-1]


def result(item: dict, name: str) -> float:
    """A result value of a report item, by name."""
    return next(r["value"] for r in item["results"] if r["name"] == name)


def test_example_cards(at: AppTest) -> None:
    assert cards(at) == EXAMPLE_CARDS
    assert [m.label for m in at.metric] == ["Clean-coal yield", "Clean-coal ash", "Reject ash",
                                            "Ideal yield / ash", "Organic efficiency"]
    assert not at.error and not at.warning


def test_example_results(at: AppTest) -> None:
    item = report_item(at)
    assert result(item, "Clean-coal yield") == pytest.approx(83.04, abs=0.01)
    assert result(item, "Clean-coal ash") == pytest.approx(5.53, abs=0.01)
    assert result(item, "Reject ash") == pytest.approx(52.98, abs=0.01)
    assert result(item, "Organic efficiency") == pytest.approx(99.54, abs=0.01)
    assert result(item, "Sharpness lambda") == pytest.approx(54.95, abs=0.01)


def test_add_to_report_holds_five_charts_and_four_tables(at: AppTest) -> None:
    item = report_item(at)
    assert item["title"] == "Dense-medium separation" and item["check_ids"] == ["T-10.6", "RG-8.1"]
    partition, washability, yields, ashes, sizes = item["charts"]
    assert partition["x_title"] == "Density (t/m³)" and partition["y_title"] == "Partition to floats (%)"
    assert [s["name"] for s in partition["series"]] == ["Partition curve", "Ideal step", "Density fractions"]
    assert washability["x_title"] == "Ash (%)"
    assert yields["series"][0]["x"][0] == pytest.approx(1.30) and yields["series"][0]["x"][-1] == pytest.approx(1.90)
    assert ashes["y_title"] == "Clean-coal ash (%)"
    assert sizes["kind"] == "bar" and len(sizes["series"][0]["x"]) == 7
    assert set(item["tables"]) == {"Density fractions", "Size fractions", "Washability of the feed",
                                   "What if cut density"}


def test_epm_gives_the_same_case(at: AppTest) -> None:
    at.segmented_control(key="dense_medium_sharp_mode").set_value("epm").run()
    assert cards(at) == EXAMPLE_CARDS  # EPM 0.03 t/m3 at 1.50 is Ic 0.02
    assert result(report_item(at), "Imperfection Ic") == pytest.approx(0.02)


def test_size_effect(at: AppTest) -> None:
    at.toggle(key="dense_medium_size_effect").set_value(True).run()
    item = report_item(at)
    assert result(item, "Clean-coal yield") == pytest.approx(83.95, abs=0.01)
    assert result(item, "Clean-coal ash") == pytest.approx(5.77, abs=0.01)
    assert result(item, "Mean size d_mean") == pytest.approx(17.84, abs=0.01)


@pytest.mark.parametrize("form", range(1, 10))
def test_every_curve_form(at: AppTest, form: int) -> None:
    at.selectbox(key="dense_medium_form").set_value(form).run()
    assert not at.exception and len(at.metric) == 5
    assert (form == 9) == bool([n for n in at.number_input if n.key == "dense_medium_n"])


def test_short_circuit(at: AppTest) -> None:
    at.number_input(key="dense_medium_alpha").set_value(5.0).run()
    item = report_item(at)
    assert result(item, "Clean-coal yield") == pytest.approx(78.89, abs=0.01)


def test_cut_outside_the_data_warns(at: AppTest) -> None:
    at.number_input(key="dense_medium_rho50").set_value(2.4).run()
    assert not at.exception and "outside the density limits" in at.warning[0].value


def test_book_check_tab(at: AppTest) -> None:
    badges = " ".join(m.value for m in at.markdown)
    assert "T-10.6: Reference value" in badges and "RG-8.1: Reference value" in badges
