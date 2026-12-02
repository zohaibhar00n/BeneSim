"""The Hydrocyclone page with the book example loaded (King Example 10.2), in AppTest."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from models.sizes import SizeGrid
from models.stream import ParticleType, Stream

PAGE = Path(__file__).resolve().parent.parent / "app_pages" / "hydrocyclone.py"
EXAMPLE_CARDS = ["243.7 µm", "0.7631", "25.3 %", "83.2 %", "50.8 %"]


@pytest.fixture
def at() -> AppTest:
    """The page with Load book example pressed."""
    app = AppTest.from_file(str(PAGE), default_timeout=60).run()
    app.button(key="hydrocyclone_example").click().run()
    assert not app.exception
    return app


def cards(app: AppTest) -> list[str]:
    """The values on the result cards."""
    return [m.value for m in app.metric]


def mode(app: AppTest, name: str) -> AppTest:
    """Switch the page to the Plitt or the simple mode."""
    app.segmented_control(key="hydrocyclone_mode").set_value(name).run()
    assert not app.exception
    return app


def report_item(app: AppTest) -> dict:
    """Press Add to report and return the item it stored."""
    app.button(key="hydrocyclone_add_report").click().run()
    return app.session_state["report_items"][-1]


def result(item: dict, name: str) -> float:
    """A result value of a report item, by name."""
    return next(r["value"] for r in item["results"] if r["name"] == name)


def test_example_10_2_cards(at: AppTest) -> None:
    assert cards(at) == EXAMPLE_CARDS
    assert [m.label for m in at.metric] == ["Cut size d50c", "Sharpness λ", "Water to underflow",
                                            "Underflow solids", "Overflow solids"]
    assert at.selectbox(key="hydrocyclone_feed_source").value == "King Fig. 10.8"
    # P26: the underflow (82.9 % by mass) is 58 % solids by volume, above the 55 % roping warning
    assert not at.error and len(at.warning) == 1 and "roping is likely" in at.warning[0].value


def test_example_10_2_products(at: AppTest) -> None:
    item = report_item(at)
    assert result(item, "Underflow solids") == pytest.approx(258.5, rel=0.01)
    assert result(item, "Overflow solids") == pytest.approx(159.5, rel=0.01)
    assert result(item, "Underflow solids") == pytest.approx(254.8, rel=0.03)


def test_simple_mode_starts_on_the_plitt_curve(at: AppTest) -> None:
    plitt = result(report_item(at), "Underflow solids")
    d50c, lam, *rest = cards(mode(at, "simple"))
    assert [d50c, *rest] == [EXAMPLE_CARDS[0], *EXAMPLE_CARDS[2:]]
    assert float(lam) == pytest.approx(0.7631, abs=2e-4)  # SI and Rf are given to four figures
    assert result(report_item(at), "Underflow solids") == pytest.approx(plitt, rel=0.001)
    assert any("choose the Plitt model" in note.value for note in at.info)


@pytest.mark.parametrize("curve", ["logistic", "expsum"])
def test_other_curve_shapes(at: AppTest, curve: str) -> None:
    mode(at, "simple").selectbox(key="hydrocyclone_curve").select(curve).run()
    assert not at.exception and len(at.metric) == 5


def test_exponential_sum_needs_si_above_one_ninth(at: AppTest) -> None:
    mode(at, "simple").selectbox(key="hydrocyclone_curve").select("expsum").run()
    at.number_input(key="hydrocyclone_si").set_value(0.1).run()
    assert not at.exception and "1/9" in at.error[0].value and not at.metric


def test_hidden_mode_keeps_its_inputs(at: AppTest) -> None:
    at.number_input(key="hydrocyclone_Du").set_value(0.1).run()
    changed = cards(at)
    mode(mode(at, "simple"), "plitt")
    assert at.number_input(key="hydrocyclone_Du").value == 0.1
    assert cards(at) == changed != EXAMPLE_CARDS


def test_spigot_wider_than_vortex_finder_shows_a_plain_error(at: AppTest) -> None:
    at.number_input(key="hydrocyclone_Du").set_value(0.2).run()
    assert not at.exception
    assert "spigot diameter Du" in at.error[0].value
    assert not at.metric


def test_pressure_gives_the_same_case(at: AppTest) -> None:
    pulp = 1.0 / (0.669 / 3.5 + 0.331)  # t/m3, the Example 10.2 feed
    at.segmented_control(key="hydrocyclone_head_mode").set_value("pressure").run()
    at.number_input(key="hydrocyclone_pressure").set_value(3.81 * pulp * 9.81).run()
    assert cards(at) == EXAMPLE_CARDS
    assert result(report_item(at), "Feed head H") == pytest.approx(3.81)


def test_add_to_report_holds_five_charts(at: AppTest) -> None:
    item = report_item(at)
    assert item["title"] == "Hydrocyclone" and item["check_ids"] == ["EX-4.5", "EX-10.2"]
    partition, sizes, d50c, water, drawing = item["charts"]
    assert partition["log_x"] and partition["y_title"] == "Partition to underflow (%)"
    assert [s["name"] for s in sizes["series"]] == ["Feed", "Underflow", "Overflow"]
    assert d50c["x_title"] == "Spigot diameter Du (m)" and water["y_title"] == "Water to underflow (%)"
    assert drawing["kind"] == "drawing"
    assert "Du = 0.07600 m" in [label["text"].strip() for label in drawing["labels"]]
    assert set(item["tables"]) == {"Size classes", "Streams", "What if spigot diameter"}


def test_what_if_marks_this_cyclone(at: AppTest) -> None:
    d50c = report_item(at)["charts"][2]
    model, here = d50c["series"]
    assert here["x"] == [0.076] and here["y"][0] == pytest.approx(243.7, rel=0.001)
    assert None in model["y"]  # the smallest spigots leave Rf outside 0 to 1
    shown = [y for y in model["y"] if y is not None]
    assert shown == sorted(shown, reverse=True)  # d50c falls as the spigot widens


def test_two_particle_types_from_a_stored_feed() -> None:
    app = AppTest.from_file(str(PAGE), default_timeout=60)
    grid = SizeGrid((1000.0, 300.0, 100.0, 30.0))
    types = [ParticleType("quartz", 2.65), ParticleType("magnetite", 5.0)]
    app.session_state["feed"] = Stream.from_types(grid, types, [0.1, 0.3, 0.3, 0.3], [0.7, 0.3], 100.0, 50.0)
    app.session_state["feed_source"] = "Test"
    app.run()
    assert not app.exception
    assert app.metric[0].label == "Cut size d50c, quartz"
    app.button(key="hydrocyclone_add_report").click().run()
    item = app.session_state["report_items"][-1]
    assert "Particle types" in item["tables"]
    quartz = result(item, "Cut size d50c, quartz")
    assert result(item, "Cut size d50c, magnetite") == pytest.approx(quartz * (1650 / 4000) ** 0.5)


def test_book_check_tab(at: AppTest) -> None:
    badges = " ".join(m.value for m in at.markdown)
    assert "EX-4.5: Pass" in badges and "EX-10.2: Differs, explained" in badges


def test_feed_head_from_flow_and_kp_calibration(at: AppTest) -> None:
    """P26: Feed head from flow (Plitt 1976): head and pressure cards; kP from a measured head."""
    at.segmented_control(key="hydrocyclone_head_source").set_value("flow").run()
    assert not at.exception
    shown = {m.label: m.value for m in at.metric}
    assert shown["Feed head H"] == "4.286 m" and shown["Feed pressure"] == "80.52 kPa"
    assert not any("needs about" in i.value for i in at.info)  # no head check when the head comes from the flow
    assert any("kP for this measured head and feed: 0.8890" in c.value for c in at.caption)
    at.button(key="hydrocyclone_use_kP").click().run()
    assert at.number_input(key="hydrocyclone_kP").value == pytest.approx(0.8890, rel=1e-3)
    assert {m.label: m.value for m in at.metric}["Feed head H"] == "3.810 m"
    item = report_item(at)
    assert any(r["name"] == "Feed pressure (Plitt 1976)" for r in item["results"])
    assert any("Plitt 1976 pressure equation" in eq["label"] for eq in item["equations"])


def test_validity_limits_can_be_changed_and_reset(at: AppTest) -> None:
    """P26: the Validity limits expander changes the underflow warning and Reset restores it."""
    at.number_input(key="hydrocyclone_limit_uf_warn").set_value(60.0).run()
    assert not at.warning  # 58.5 % by volume is now below the warning
    at.button(key="hydrocyclone_limits_reset").click().run()
    assert at.number_input(key="hydrocyclone_limit_uf_warn").value == 55.0
    assert "roping is likely" in at.warning[0].value
