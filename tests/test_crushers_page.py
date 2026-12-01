"""The Crushers page with its examples loaded (jaw OSS 100 mm, PT 0.90; the cone reference
case), in AppTest."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from models.sizes import SizeGrid
from models.stream import ParticleType, Stream

PAGE = Path(__file__).resolve().parent.parent / "app_pages" / "crushers.py"
JAW_CARDS = ["320.2 mm", "78.62 mm", "4.073", "90.1 %"]
CONE_CARDS = ["43.81 mm", "11.51 mm", "3.807", "82.4 %"]
JAW_PASSING = (99.86, 98.57, 90.10, 77.73, 55.82, 36.44, 22.23)  # at 200 to 12.5 mm


@pytest.fixture
def at() -> AppTest:
    """The page with Load book example pressed (jaw crusher)."""
    app = AppTest.from_file(str(PAGE), default_timeout=60).run()
    app.button(key="crushers_example").click().run()
    assert not app.exception
    return app


def cards(app: AppTest) -> list[str]:
    """The values on the result cards."""
    return [m.value for m in app.metric]


def crusher(app: AppTest, kind: str) -> AppTest:
    """Switch the crusher type."""
    app.segmented_control(key="crushers_type").set_value(kind).run()
    assert not app.exception
    return app


def report_item(app: AppTest) -> dict:
    """Press Add to report and return the item it stored."""
    app.button(key="crushers_add_report").click().run()
    return app.session_state["report_items"][-1]


def column(item: dict, table: str, name: str) -> list:
    """One column of a report table."""
    data = item["tables"][table]
    index = data["columns"].index(name)
    return [row[index] for row in data["rows"]]


def test_jaw_example(at: AppTest) -> None:
    assert cards(at) == JAW_CARDS
    assert [m.label for m in at.metric] == ["F80", "P80", "Reduction ratio", "Passing the OSS"]
    assert at.selectbox(key="crushers_feed_source").value == "Jaw example feed (GGS, 400 mm)"
    assert at.selectbox(key="crushers_ore").value == "average"
    assert not at.error and not at.warning


def test_jaw_product_table_shows_the_reference_values(at: AppTest) -> None:
    item = report_item(at)
    passing = column(item, "Size classes", "Product passing (%)")
    # approx: 99.99999999999999 on Linux (P25)
    assert passing[0] == pytest.approx(100.0, abs=1e-9) and passing[2:] == pytest.approx(JAW_PASSING, abs=0.02)
    assert column(item, "Size classes", "Mesh (mm)")[2:] == [200.0, 150.0, 100.0, 75.0, 50.0, 25.0, 12.5]


def test_cone_example(at: AppTest) -> None:
    assert cards(crusher(at, "cone")) == CONE_CARDS
    assert at.metric[3].label == "Passing the CSS"
    assert at.selectbox(key="crushers_feed_source").value == "Cone reference feed"
    item = report_item(at)
    product = column(item, "Size classes", "Product (t/h)")
    assert [p / 100.0 for p in product] == pytest.approx(
        [0, 0, 0, 0.0440, 0.1653, 0.2091, 0.1716, 0.1031, 0.0678, 0.2391], abs=0.0005)


def test_ore_type_sets_pt(at: AppTest) -> None:
    assert at.number_input(key="crushers_pt").disabled
    at.selectbox(key="crushers_ore").select("hard slabby").run()
    assert at.number_input(key="crushers_pt").value == 0.75
    assert cards(at)[3] == "75.1 %"
    at.selectbox(key="crushers_ore").select("own").run()
    assert not at.number_input(key="crushers_pt").disabled
    at.number_input(key="crushers_pt").set_value(0.8).run()
    assert cards(at)[3] == "80.1 %"


def test_simple_jaw_model(at: AppTest) -> None:
    at.segmented_control(key="crushers_jaw_model").set_value("simple").run()
    assert not at.exception and cards(at)[3] == "82.9 %"


def test_feed_median_below_the_oss_warns(at: AppTest) -> None:
    at.selectbox(key="crushers_feed_source").select("Cone reference feed").run()
    assert not at.exception and len(at.metric) == 4
    assert "median size of the feed" in at.warning[0].value


def test_hidden_type_keeps_its_inputs(at: AppTest) -> None:
    at.number_input(key="crushers_oss").set_value(150.0).run()
    changed = cards(at)
    crusher(crusher(at, "cone"), "jaw")
    assert at.number_input(key="crushers_oss").value == 150.0
    assert cards(at) == changed != JAW_CARDS


def test_alpha2_not_above_alpha1_shows_a_plain_error(at: AppTest) -> None:
    crusher(at, "cone").number_input(key="crushers_alpha2").set_value(0.6).run()
    assert not at.exception
    assert "alpha2 must be larger than alpha1" in at.error[0].value
    assert not at.metric


def test_rated_capacity_and_typical_ranges(at: AppTest) -> None:
    crusher(at, "cone").number_input(key="crushers_capacity").set_value(50.0).run()
    assert "exceeds the rated capacity" in at.warning[0].value
    at.number_input(key="crushers_alpha1").set_value(0.3).run()
    assert "typical range" in at.info[0].value


def test_add_to_report_jaw(at: AppTest) -> None:
    item = report_item(at)
    assert item["title"] == "Crushers" and item["check_ids"] == ["EX-5.2", "RG-5.1", "RG-5.2"]
    sizes, jaw, what_if = item["charts"]
    assert sizes["log_x"] and sizes["x_title"] == "Particle size (mm)"
    assert [s["name"] for s in sizes["series"]] == ["Feed", "Product"]
    assert jaw["x_title"] == "Relative size D/OSS (-)"
    assert what_if["x_title"] == "OSS (mm)" and what_if["series"][1]["x"] == [100.0]
    assert set(item["tables"]) == {"Size classes", "Streams", "What if OSS"}


def test_add_to_report_cone(at: AppTest) -> None:
    item = report_item(crusher(at, "cone"))
    sizes, classification, breakage, what_if = item["charts"]
    marks = {s["name"]: s for s in classification["series"]}
    assert marks["d1"]["x"] == [pytest.approx(7.2)] and marks["d2"]["x"] == [pytest.approx(24.0)]
    assert breakage["log_x"] and breakage["log_y"]
    assert what_if["x_title"] == "CSS (mm)"
    p80 = [y for y in what_if["series"][0]["y"] if y is not None]
    assert p80 == sorted(p80)  # P80 rises with the CSS
    assert set(item["tables"]) == {"Size classes", "Streams", "Breakage matrix", "What if CSS"}


def test_two_particle_types_from_a_stored_feed() -> None:
    app = AppTest.from_file(str(PAGE), default_timeout=60)
    grid = SizeGrid((400000.0, 200000.0, 100000.0, 50000.0, 25000.0))
    types = [ParticleType("quartz", 2.65), ParticleType("galena", 7.5)]
    app.session_state["feed"] = Stream.from_types(grid, types, [0.3, 0.3, 0.2, 0.1, 0.1], [0.8, 0.2],
                                                  200.0, 100.0)
    app.session_state["feed_source"] = "Test"
    app.run()
    assert not app.exception and len(app.metric) == 4
    item = report_item(app)
    assert column(item, "Streams", "Solids (t/h)") == pytest.approx([200.0, 200.0])


def test_book_check_tab(at: AppTest) -> None:
    badges = " ".join(m.value for m in at.markdown)
    assert "EX-5.2: Pass" in badges
    assert "RG-5.1: Reference value" in badges and "RG-5.2: Reference value" in badges
