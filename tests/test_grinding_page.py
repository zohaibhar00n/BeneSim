"""The Grinding mill page with its examples loaded (the mill of King Table 10.3, the ball mill
of Fig. 10.12 and the Bond case of Prompt 7), in AppTest."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from models.mill import UNCONFIRMED
from models.sizes import SizeGrid
from models.stream import ParticleType, Stream

PAGE = Path(__file__).resolve().parent.parent / "app_pages" / "grinding.py"
POWER_CARDS = ["22.58 rev/min", "657.5 kW", "52.42 kW", "709.9 kW", "630.9 kW"]
PRODUCT_CARDS = ["2.418 kWh/t", "557.7 µm", "386.7 µm", "1.442"]
BOND_CARDS = ["10.80 kWh/t", "1,080 kW", "100.0", "12.00 kWh/t"]


@pytest.fixture
def at() -> AppTest:
    """The page with Load book example pressed (Mill power)."""
    app = AppTest.from_file(str(PAGE), default_timeout=60).run()
    app.button(key="grinding_example").click().run()
    assert not app.exception
    return app


def cards(app: AppTest) -> list[str]:
    """The values on the result cards."""
    return [m.value for m in app.metric]


def tool(app: AppTest, name: str) -> AppTest:
    """Switch the calculation."""
    app.segmented_control(key="grinding_tool").set_value(name).run()
    assert not app.exception
    return app


def report_item(app: AppTest) -> dict:
    """Press Add to report and return the item it stored."""
    app.button(key="grinding_add_report").click().run()
    return app.session_state["report_items"][-1]


def column(item: dict, table: str, name: str) -> list:
    """One column of a report table."""
    data = item["tables"][table]
    index = data["columns"].index(name)
    return [row[index] for row in data["rows"]]


def test_mill_power_example(at: AppTest) -> None:
    assert cards(at) == POWER_CARDS
    assert [m.label for m in at.metric] == ["Critical speed", "Net power", "No-load power", "Gross power",
                                            "Simple estimate"]
    assert not at.error and not at.warning


def test_ball_mill_example(at: AppTest) -> None:
    assert cards(tool(at, "product")) == PRODUCT_CARDS
    assert at.selectbox(key="grinding_feed_source").value == "Ball-mill feed (King Fig. 10.8, 254.8 t/h)"
    assert UNCONFIRMED in at.info[0].value
    item = report_item(at)
    passing = dict(zip(column(item, "Size classes", "Mesh (um)"),
                       column(item, "Size classes", "Product passing (%)")))
    assert [passing[m] for m in (300.0, 150.0, 75.0, 53.0)] == pytest.approx([71.30, 46.19, 27.34, 21.62],
                                                                            abs=0.1)


def test_bond_example(at: AppTest) -> None:
    assert cards(tool(at, "bond")) == BOND_CARDS
    at.segmented_control(key="grinding_basis").set_value("short").run()
    assert at.number_input(key="grinding_Wi").label == "Bond work index Wi (kWh/short ton)"
    assert cards(at)[3] == "13.23 kWh/t"


def test_take_net_power_from_mill_power(at: AppTest) -> None:
    tool(at, "product")
    assert at.button(key="grinding_power_from_mill").label == "Take it from Mill power (657.5 kW)"
    at.button(key="grinding_power_from_mill").click().run()
    assert at.number_input(key="grinding_power_kw").value == pytest.approx(657.46, abs=0.01)
    assert cards(at)[0] == "2.580 kWh/t"


def test_three_mixers(at: AppTest) -> None:
    tool(at, "product").number_input(key="grinding_mixers").set_value(3).run()
    assert cards(at)[2] == "373.3 µm"


def test_zero_power_returns_the_feed(at: AppTest) -> None:
    tool(at, "product").number_input(key="grinding_power_kw").set_value(0.0).run()
    assert not at.exception and cards(at)[1] == cards(at)[2] == "557.7 µm"
    assert "needs a net power above 0" in at.info[1].value


def test_hidden_tools_keep_their_inputs(at: AppTest) -> None:
    at.number_input(key="grinding_Dm").set_value(4.0).run()
    changed = cards(at)
    tool(at, "product").number_input(key="grinding_mixers").set_value(2).run()
    tool(tool(at, "bond"), "power")
    assert at.number_input(key="grinding_Dm").value == 4.0 and cards(at) == changed != POWER_CARDS
    assert tool(at, "product").number_input(key="grinding_mixers").value == 2


def test_conical_ends(at: AppTest) -> None:
    at.toggle(key="grinding_conical").set_value(True).run()
    assert at.number_input(key="grinding_Lc").value == 5.11 and at.number_input(key="grinding_Dt").value == 1.0
    assert cards(at)[1:3] == ["699.0 kW", "55.89 kW"]


def test_ball_filling_above_the_charge_shows_a_plain_error(at: AppTest) -> None:
    at.number_input(key="grinding_Jb").set_value(40.0).run()
    assert not at.exception
    assert "cannot be larger than the whole charge" in at.error[0].value
    assert not at.metric


def test_loading_outside_fig_5_24_warns(at: AppTest) -> None:
    at.number_input(key="grinding_Jt").set_value(15.0).run()
    at.number_input(key="grinding_Jb").set_value(15.0).run()
    assert "Fig. 5.24 has no Kl" in at.warning[0].value
    assert cards(at)[4] == "– kW"


def test_p80_not_below_f80_shows_a_plain_error(at: AppTest) -> None:
    tool(at, "bond").number_input(key="grinding_P80").set_value(20000.0).run()
    assert not at.exception and "P80 must be above 0 and smaller than F80" in at.error[0].value


def test_add_to_report_mill_power(at: AppTest) -> None:
    item = report_item(at)
    assert item["title"] == "Grinding mill: mill power" and item["check_ids"] == ["T-10.3"]
    speed, filling, drawing = item["charts"]
    assert speed["x_title"] == "Mill speed (% of critical)" and len(speed["series"]) == 4
    assert speed["series"][0]["x"][0] == 50.0 and speed["series"][0]["x"][-1] == 95.0
    assert filling["series"][0]["x"][0] == 15.0 and filling["series"][2]["y"][0] is None  # no Kl at 15 %
    assert drawing["kind"] == "drawing" and "schematic" in drawing["title"].lower()
    assert set(item["tables"]) == {"What if speed", "What if filling"}


def test_filling_what_if_has_no_gaps(at: AppTest) -> None:
    # P25: 18, 36 and 37 % were empty, as 0.35*0.18/0.35 > 0.18 in floating point refused Jb = Jt
    item = report_item(at)
    assert column(item, "What if filling", "Charge filling Jt (%)") == [float(p) for p in range(15, 51)]
    for name in ("Net power, Morrell (kW)", "Gross power, Morrell (kW)"):
        assert all(v is not None for v in column(item, "What if filling", name)), name


def test_add_to_report_ball_mill(at: AppTest) -> None:
    item = report_item(tool(at, "product"))
    assert item["title"] == "Grinding mill: ball-mill product" and item["check_ids"] == ["RG-6.1"]
    sizes, selection, what_if = item["charts"]
    assert [s["name"] for s in sizes["series"]] == ["Feed", "Product"]
    assert selection["log_x"] and selection["y_title"] == "Specific selection function SE (t/kWh)"
    p80 = [y for y in what_if["series"][0]["y"] if y is not None]
    assert p80 == sorted(p80, reverse=True)  # more power, finer product
    assert set(item["tables"]) == {"Size classes", "Breakage matrix", "Streams", "What if power"}


def test_add_to_report_bond(at: AppTest) -> None:
    item = report_item(tool(at, "bond"))
    (laws,) = item["charts"]
    assert laws["log_x"] and laws["log_y"]
    point = laws["series"][3]
    assert point["name"] == "This duty" and point["x"] == [100.0] and point["y"] == [pytest.approx(10.8)]


def test_two_particle_types_from_a_stored_feed() -> None:
    app = AppTest.from_file(str(PAGE), default_timeout=60)
    grid = SizeGrid((4750.0, 1700.0, 600.0, 212.0, 75.0))
    types = [ParticleType("quartz", 2.65), ParticleType("galena", 7.5)]
    app.session_state["feed"] = Stream.from_types(grid, types, [0.2, 0.3, 0.2, 0.2, 0.1], [0.8, 0.2],
                                                  200.0, 70.0)
    app.session_state["feed_source"] = "Test"
    app.session_state["grinding_tool"] = "product"
    app.run()
    assert not app.exception and len(app.metric) == 4
    item = report_item(app)
    assert column(item, "Streams", "Solids (t/h)") == pytest.approx([200.0, 200.0])


@pytest.mark.parametrize("name, check", [("power", "T-10.3: Differs, explained"),
                                         ("product", "RG-6.1: Reference value"),
                                         ("bond", "RG-6.2: Reference value")])
def test_book_check_tab(at: AppTest, name: str, check: str) -> None:
    badges = " ".join(m.value for m in tool(at, name).markdown)
    assert check in badges
