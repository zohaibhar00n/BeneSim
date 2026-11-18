"""The Settling velocity page with the book example loaded (King Example 4.1), in AppTest."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

PAGE = Path(__file__).resolve().parent.parent / "app_pages" / "settling.py"


@pytest.fixture
def at() -> AppTest:
    """The page with Load book example pressed."""
    app = AppTest.from_file(str(PAGE), default_timeout=60).run()
    app.button(key="settling_example").click().run()
    assert not app.exception
    return app


def cards(app: AppTest) -> list[str]:
    """The values on the result cards."""
    return [m.value for m in app.metric]


def test_example_4_1_cards(at: AppTest) -> None:
    assert cards(at) == ["6.961 mm/s", "0.5258", "50.52", "Stokes"]
    assert not at.error and not at.warning


def test_size_from_velocity_is_example_4_2(at: AppTest) -> None:
    at.segmented_control(key="settling_mode").set_value("size").run()
    assert cards(at)[0] == "103.5 µm"
    at.selectbox(key="settling_size_method").set_value("concha_almendra").run()
    assert cards(at)[0] == "104.0 µm"


def test_every_sphere_method_runs(at: AppTest) -> None:
    expected = {"karamanev_printed": "7.886 mm/s", "concha_almendra": "6.903 mm/s",
                "stokes": "7.705 mm/s", "karamanev": "6.961 mm/s"}
    for method, value in expected.items():
        at.selectbox(key="settling_sphere_method").set_value(method).run()
        assert not at.exception
        assert cards(at)[0] == value


def test_glass_cube_is_example_4_4(at: AppTest) -> None:
    at.number_input(key="settling_size_um").set_value(124.07).run()
    at.number_input(key="settling_psi").set_value(0.806).run()
    assert cards(at)[0] == "8.690 mm/s"
    assert at.selectbox(key="settling_sphere_method").disabled
    assert "Concha-Barrientos" in at.info[0].value


def test_stokes_above_rep_1_warns(at: AppTest) -> None:
    at.selectbox(key="settling_sphere_method").set_value("stokes").run()
    at.number_input(key="settling_size_um").set_value(500.0).run()
    assert "Rep < 1" in at.warning[0].value
    assert cards(at)[3] == "Intermediate"


def test_solid_lighter_than_fluid_shows_a_plain_error(at: AppTest) -> None:
    at.number_input(key="settling_rho_s").set_value(900.0).run()
    assert not at.exception
    assert "must be greater than the fluid density" in at.error[0].value
    assert not at.metric


def test_sphericity_is_disabled_in_size_mode(at: AppTest) -> None:
    at.segmented_control(key="settling_mode").set_value("size").run()
    assert at.number_input(key="settling_psi").disabled


def test_add_to_report_holds_three_charts(at: AppTest) -> None:
    at.button(key="settling_add_report").click().run()
    item = at.session_state["report_items"][0]
    assert item["title"] == "Settling velocity"
    assert item["check_ids"] == ["EX-4.1", "EX-4.1b", "EX-4.2", "EX-4.3", "EX-4.4"]
    drag, velocity, methods = item["charts"]
    assert drag["log_x"] and drag["log_y"]
    assert [s["name"] for s in drag["series"]] == ["Abraham", "Turton-Levenspiel", "This particle"]
    assert velocity["series"][1]["name"].startswith("Quartz")
    assert velocity["series"][2]["name"].startswith("Galena")
    assert velocity["series"][0]["x"][0] == pytest.approx(1.0)
    assert velocity["series"][0]["x"][-1] == pytest.approx(10_000.0)
    assert "Karamanev as printed" in methods["series"][0]["x"]


def test_equations_show_the_route_taken(at: AppTest) -> None:
    assert any("Karamanev drag coefficient (King Eq. 4.93)" in m.value for m in at.markdown)
    at.segmented_control(key="settling_mode").set_value("size").run()
    assert any("King Eq. 4.94" in m.value for m in at.markdown)


def test_book_check_tab(at: AppTest) -> None:
    badges = " ".join(m.value for m in at.markdown)
    assert "EX-4.1: Pass" in badges and "EX-4.4: Differs, explained" in badges


def test_example_resets_changes(at: AppTest) -> None:
    at.number_input(key="settling_size_um").set_value(2000.0).run()
    at.number_input(key="settling_mu_mpas").set_value(5.0).run()
    at.segmented_control(key="settling_mode").set_value("size").run()
    at.button(key="settling_example").click().run()
    assert at.segmented_control(key="settling_mode").value == "velocity"
    assert at.number_input(key="settling_size_um").value == 100.0
    assert at.number_input(key="settling_mu_mpas").value == 1.3
