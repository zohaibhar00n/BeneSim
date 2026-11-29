"""The Jig stratification page with the book example loaded (King Fig. 7.7 values) and the four
components of Prompt 20, in AppTest."""

from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from models.jig import mass_fractions
from reports.figures import chart_png

PAGE = Path(__file__).resolve().parent.parent / "app_pages" / "jig.py"
FOUR = pd.DataFrame({"Component": ["A", "B", "C", "D"], "Density (kg/m3)": [1400.0, 1600.0, 2000.0, 2600.0],
                     "Feed fraction (-)": [0.4, 0.2, 0.2, 0.2]})


@pytest.fixture
def at() -> AppTest:
    """The page with Load book example pressed."""
    app = AppTest.from_file(str(PAGE), default_timeout=60).run()
    app.button(key="jig_example").click().run()
    assert not app.exception and not app.error
    return app


def cards(app: AppTest) -> list[tuple[str, str]]:
    """Label and value of each result card."""
    return [(m.label, m.value) for m in app.metric]


def report_item(app: AppTest) -> dict:
    """Press Add to report and return the item it stored."""
    app.button(key="jig_add_report").click().run()
    return app.session_state["report_items"][-1]


def result(item: dict, name: str) -> float:
    """A result value of a report item, by name."""
    return next(r["value"] for r in item["results"] if r["name"] == name)


def use_table(app: AppTest, table: pd.DataFrame) -> AppTest:
    """Put `table` into the components editor and rerun."""
    app.session_state["jig_components_saved"] = table
    app.session_state["jig_version"] += 1
    app.run()
    assert not app.exception
    return app


def test_book_example_fig_7_7(at: AppTest) -> None:
    assert cards(at) == [("Light-product yield", "17.9 %"), ("Heavy-product yield", "82.1 %"),
                         ("Lightest to light", "74.1 %"), ("Heaviest to heavy", "93.5 %")]
    assert any("size effects are not modelled" in i.value for i in at.info)
    item = report_item(at)
    assert item["check_ids"] == ["RG-13.1"] and len(item["charts"]) == 4
    assert result(item, "Light-product yield (by mass)") == pytest.approx(17.85, abs=5e-3)
    assert result(item, "Recovery of Heavy to light") == pytest.approx(6.47, abs=5e-3)
    assert result(item, "Recovery of Light to light") == pytest.approx(74.12, abs=5e-3)
    profile = item["charts"][0]
    assert [b["name"] for b in profile["bands"]] == ["Heavy product", "Light product"]
    assert profile["series"][0]["y"][-1] == pytest.approx(0.0805, abs=5e-5)
    assert chart_png(profile)[:4] == b"\x89PNG"


def test_four_components_and_the_continuous_jig(at: AppTest) -> None:
    use_table(at, FOUR)
    at.number_input(key="jig_alpha").set_value(0.03).run()
    at.number_input(key="jig_cut").set_value(0.5).run()
    item = report_item(at)
    assert result(item, "Light-product yield (by mass)") == pytest.approx(40.69, abs=5e-3)
    assert result(item, "Recovery of B to light") == pytest.approx(60.97, abs=5e-3)
    at.toggle(key="jig_continuous").set_value(True).run()
    assert cards(at)[0] == ("Light-product yield", "72.2 %")
    assert cards(at)[3] == ("Heaviest to heavy", "84.5 %")


def test_mass_fractions_give_the_same_bed(at: AppTest) -> None:
    masses = FOUR.assign(**{"Feed fraction (-)": mass_fractions(FOUR["Feed fraction (-)"],
                                                                FOUR["Density (kg/m3)"])})
    use_table(at, masses)
    at.segmented_control(key="jig_basis").set_value("mass").run()
    at.number_input(key="jig_alpha").set_value(0.03).run()
    at.number_input(key="jig_cut").set_value(0.5).run()
    assert cards(at)[0] == ("Light-product yield", "40.7 %")


def test_mixed_zone_is_shaded(at: AppTest) -> None:
    at.number_input(key="jig_delta").set_value(0.05).run()
    bands = report_item(at)["charts"][0]["bands"]
    assert [b["name"] for b in bands] == ["Heavy product", "Mixed zone", "Light product"]
    assert bands[1]["x0"] == pytest.approx(0.75) and bands[1]["x1"] == pytest.approx(0.85)


def test_fractions_are_scaled_with_a_note(at: AppTest) -> None:
    use_table(at, pd.DataFrame({"Component": ["Heavy", "Light"], "Density (kg/m3)": [3300.0, 2670.0],
                                "Feed fraction (-)": [0.4, 0.1]}))
    assert any("scaled them" in i.value for i in at.info)
    assert cards(at)[0] == ("Light-product yield", "17.9 %")


def test_bad_table_shows_a_plain_error(at: AppTest) -> None:
    use_table(at, pd.DataFrame({"Component": ["Heavy", "Light"], "Density (kg/m3)": [3300.0, 2670.0],
                                "Feed fraction (-)": [0.0, 0.0]}))
    assert at.error and "above 0" in at.error[0].value
    use_table(at, pd.DataFrame({"Component": ["A", "A"], "Density (kg/m3)": [3300.0, 2670.0],
                                "Feed fraction (-)": [0.5, 0.5]}))
    assert at.error and "own name" in at.error[0].value
