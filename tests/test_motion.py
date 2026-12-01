"""Tests for P24: the starting animation and interface motion (ui/motion.py), the animated charts
(ui/charts.py, ui/diagrams.py), the convergence history of the flowsheet engine, and every page
with Animations on and off."""

import base64
import json
import re
import time
from pathlib import Path

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from models.cyclone import cyclone_plitt
from models.dense_medium import separate
from models.flotation import flotation_bank
from models.jig import H, stratify
from models.mill import FIG_10_12, ball_mill
from models.plant import convergence_frames, plant_kpis
from models.settling import terminal_velocity
from models.templates import grinding_circuit
from models.validity import UF_LIMIT_MESSAGE
from tests.test_cyclone import EXAMPLE_10_2, example_feed
from tests.test_dense_medium import CURVES, DATA
from tests.test_flotation import MINERALS
from tests.test_mill import ball_feed
from ui import motion
from ui.about import APP_HEADLINE
from ui.charts import (COLUMN_M, FRAME_MS, cyclone_animation, dense_medium_animation, flotation_animation,
                       jig_animation, mill_animation, settling_animation)
from ui.diagrams import convergence_animation
from ui.format import fmt
from ui.registry import existing_pages

ROOT = Path(__file__).resolve().parent.parent
TIMEOUT = 60
ANIMATED_PAGES = {  # page file name -> (tool control and value, or None; toggle that shows the chart, or None)
    "settling": (None, None),
    "hydrocyclone": (("mode", "plitt"), None),
    "grinding": (("tool", "product"), None),
    "flotation": (("tool", "bank"), None),
    "jig": (None, "animate"),
    "dense_medium": (None, None),
    "flowsheet": (None, "replay"),
}


def svg_of(markup: str) -> str:
    """The SVG picture inside the intro markup (a base64 data URI)."""
    encoded = re.search(r"data:image/svg\+xml;base64,([A-Za-z0-9+/=]+)", markup).group(1)
    return base64.b64decode(encoded).decode()


# ---- Starting animation -----------------------------------------------------------------------


def test_intro_is_offline_with_keyframes_and_reduced_motion() -> None:
    markup = motion.intro(True)
    assert markup.startswith("<style>") and markup.rstrip().endswith("</style>")
    assert "http" not in markup and "url(http" not in markup and "@import" not in markup
    assert "@keyframes" in markup and "prefers-reduced-motion: reduce" in markup
    assert "forwards" in markup and "pointer-events: none" in markup and '"Skip"' in markup
    assert "infinite" not in markup and "<script" not in markup


def test_intro_picture_draws_the_cyclone_particles_and_titles() -> None:
    svg = svg_of(motion.intro(True))
    assert svg.count('pathLength="1"') == 4  # cylinder, cone, outlets, progress line
    assert "stroke-dashoffset" in svg
    assert len(re.findall(r'<circle class="p\d+ c"', svg)) == 12  # coarse, amber
    assert len(re.findall(r'<circle class="p\d+ n"', svg)) == 12  # fine, teal
    for line in ("BeneSim", "Mineral Processing Simulation Suite", "Based on King (2012) - UET Lahore"):
        assert f">{line}</text>" in svg
    assert "infinite" not in svg


def test_particles_leave_coarse_through_the_spigot_and_fine_through_the_vortex_finder() -> None:
    for i in range(motion.PARTICLES):
        path = motion.particle_path(i)
        assert path[0] == (10.0, 28.0)  # the feed inlet
        if i % 2 == 0:
            assert path[-1][1] > motion.APEX_Y  # below the spigot
        else:
            assert path[-1][1] < motion.ROOF_Y  # above the roof, out of the vortex finder
            assert max(y for _, y in path) < motion.APEX_Y  # turns before the apex


def test_intro_timing_follows_the_prompt() -> None:
    svg = svg_of(motion.intro(True))
    delays = [float(d) for d in re.findall(r"animation:m\d+ \.9s linear ([\d.]+)s both", svg)]
    assert len(delays) == motion.PARTICLES
    assert min(delays) == pytest.approx(0.6) and max(delays) + 0.9 == pytest.approx(1.8)
    assert "animation-delay:1.4s" in svg and "ease-in-out 2.2s forwards" in svg
    assert "500ms ease-in 2.8s forwards" in motion.intro(True)


def test_intro_returns_nothing_when_off_and_replays_with_new_names() -> None:
    assert motion.intro(False) == ""
    first, again = motion.intro(True, run=0), motion.intro(True, run=1)
    assert "benesim-intro-out-0" in first and "benesim-intro-out-1" in again
    assert svg_of(first) != svg_of(again)


def intro_in_session() -> None:
    """Runs inside AppTest: keep the intro markup as the session's toggle gives it."""
    import streamlit as st

    from ui import motion as session_motion

    st.session_state["markup"] = session_motion.intro()


@pytest.mark.parametrize("on", [True, False])
def test_intro_follows_the_animations_toggle(on: bool) -> None:
    at = AppTest.from_function(intro_in_session)
    at.session_state[motion.ANIMATIONS_KEY] = on
    at.run()
    assert bool(at.session_state["markup"]) is on


def test_intro_shows_once_per_session_and_replays() -> None:
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=TIMEOUT).run()
    assert at.session_state[motion.INTRO_SEEN_KEY] is True
    assert at.toggle(key=motion.ANIMATIONS_KEY).value is True
    at.run()
    assert motion.INTRO_RUN_KEY not in at.session_state
    at.button(key="app_replay_intro").click().run()
    assert at.session_state[motion.INTRO_RUN_KEY] == 1 and at.session_state[motion.INTRO_SEEN_KEY]
    assert not at.exception


def test_replay_button_is_disabled_with_animations_off() -> None:
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=TIMEOUT)
    at.session_state[motion.ANIMATIONS_KEY] = False
    at.run()
    assert at.button(key="app_replay_intro").disabled
    assert at.toggle(key=motion.ANIMATIONS_KEY).value is False


# ---- Interface motion -------------------------------------------------------------------------


def test_interface_css_is_short_calm_and_switched_off_by_reduced_motion() -> None:
    css = motion.interface_css("Grinding mill")
    assert "@media (prefers-reduced-motion: no-preference)" in css
    assert "benesim-enter-grinding-mill 250ms" in css and "translateY(8px)" in css
    assert "animation-delay: 60ms" in css and "animation-delay: 240ms" in css
    for selector in ('[data-testid="stMetric"]:hover', '[class*="st-key-card-tool-"]:hover',
                     '.st-key-card-hero [data-testid="stImage"]', '[class*="st-key-badges-"][class*="-pass"]',
                     '[data-testid^="stBaseButton"]:active', '[class*="st-key-motion-check-"]'):
        assert selector in css
    assert "infinite" not in css and "http" not in css
    effects = [int(ms) for ms in re.findall(r"(\d+)ms ease", css)]
    assert effects and all(150 <= ms <= 400 for ms in effects)
    assert motion.interface_css("Home") != css  # a new page replays its entrance


def page_with_actions() -> None:
    """Runs inside AppTest: one page_actions row, as on a tool page."""
    from ui.layout import page_actions

    page_actions("demo", "Demo", "King", [("Rate", 1.0, "t/h")], [("Out", 2.0, "t/h")])


@pytest.mark.parametrize("on", [True, False])
def test_add_to_report_shows_the_check_mark_once_with_animations_on(on: bool) -> None:
    at = AppTest.from_function(page_with_actions)
    at.session_state[motion.ANIMATIONS_KEY] = on
    at.run()
    at.button(key="demo_add_report").click().run()
    marks = [m for m in at.markdown if "check_circle" in m.value]
    assert len(marks) == (1 if on else 0)
    assert len(at.session_state["report_items"]) == 1 and motion.CHECK_KEY not in at.session_state
    at.run()
    assert not [m for m in at.markdown if "check_circle" in m.value]


# ---- Animated charts: at least 2 frames, each from the models -------------------------------------


def frame_y(fig, frame: int, trace: int) -> list[float]:
    """The y values of one trace of one frame of a figure."""
    return list(fig.frames[frame].data[trace].y)


def test_settling_animation_moves_at_the_terminal_velocities() -> None:
    velocities = {f"{s} um": terminal_velocity(s * 1e-6, 2650.0, 982.0, 1.3e-3)["vT"] for s in (50, 100, 200)}
    fig, data = settling_animation(velocities)
    assert len(fig.frames) == 16 and data["kind"] == "animation"
    end = COLUMN_M / min(velocities.values())
    t = end / 15
    for i, v in enumerate(velocities.values()):
        assert frame_y(fig, 1, i)[0] == pytest.approx(min(v * t, COLUMN_M))
        assert frame_y(fig, 15, i)[0] == pytest.approx(COLUMN_M)  # all at the bottom in the end
    assert list(fig.layout.yaxis.range) == pytest.approx([1.08, -0.08])  # depth down, fixed


def test_cyclone_animation_frames_are_plitt_runs() -> None:
    feed = example_feed()
    spigots = (0.076, 0.1, 0.12)
    dims = list(EXAMPLE_10_2)
    runs = []
    for du in spigots:
        dims[3] = du
        runs.append((du, *cyclone_plitt(feed, *dims)))
    fig, data = cyclone_animation(feed, runs, {"Feed": "feed", "Underflow": "product1", "Overflow": "product2"})
    assert len(fig.frames) == 3 and [f.name for f in fig.frames] == [fmt(du, "m") for du in spigots]
    dims[3] = 0.076
    underflow, overflow, r = cyclone_plitt(feed, *dims)
    assert frame_y(fig, 0, 0) == pytest.approx(100.0 * r["c"][:, 0])
    assert frame_y(fig, 0, 2) == pytest.approx(underflow.passing)
    assert frame_y(fig, 0, 3) == pytest.approx(overflow.passing)
    assert fig.layout.xaxis.type == "log" and fig.layout.xaxis.autorange is False


def test_mill_animation_gets_finer_with_power() -> None:
    feed, args = ball_feed(), {**FIG_10_12, "mixers": 1}
    base = args.pop("net_power_kw")
    runs = [(p, ball_mill(feed, p, **args)[0]) for p in (0.5 * base, base, 2.0 * base)]
    fig, _ = mill_animation(feed, runs)
    assert len(fig.frames) == 3
    assert frame_y(fig, 1, 1) == pytest.approx(ball_mill(feed, base, **args)[0].passing)
    assert frame_y(fig, 2, 1)[5] > frame_y(fig, 0, 1)[5]  # finer: more passes each mesh


def test_flotation_animation_adds_one_cell_per_frame() -> None:
    cells = flotation_bank(100.0, 30.0, MINERALS, 6, 20.0, 1.0, 35.0, "tailing")["cells"]
    fig, _ = flotation_animation(cells)
    assert len(fig.frames) == 6 and len(fig.frames[2].data[0].x) == 3
    assert frame_y(fig, 5, 0) == pytest.approx(list(cells["cum_recovery_pct"]))
    assert frame_y(fig, 5, 1) == pytest.approx(list(cells["cum_grade_pct"]))
    assert list(fig.layout.xaxis.range) == [0.5, 6.5]


def test_jig_animation_frames_are_stratified_beds() -> None:
    alphas = (0.001, 0.02, 0.5)
    profiles = [(a, stratify([3300.0, 2670.0], [0.8, 0.2], a).c[:, ::10]) for a in alphas]
    fig, _ = jig_animation(["Heavy", "Light"], H[::10], profiles)
    assert len(fig.frames) == 3
    assert frame_y(fig, 1, 0) == pytest.approx(stratify([3300.0, 2670.0], [0.8, 0.2], 0.02).c[0, ::10])
    assert list(fig.layout.yaxis.range) == [-0.05, 1.05]


def test_dense_medium_animation_moves_along_the_washability_curve() -> None:
    cuts = (1.30, 1.60, 1.90)
    points = [(c, (r := separate(*DATA, rho50=c, Ic=0.02, form=3))["floats_ash"], r["floats_yield"]) for c in cuts]
    fig, _ = dense_medium_animation(CURVES, points)
    assert len(fig.frames) == 3
    direct = separate(*DATA, rho50=1.60, Ic=0.02, form=3)
    assert list(fig.frames[1].data[1].x) == pytest.approx([direct["floats_ash"]])
    assert frame_y(fig, 1, 1) == pytest.approx([direct["floats_yield"]])
    assert frame_y(fig, 0, 0) == pytest.approx(list(CURVES["floats_yield"]))


def test_animations_start_paused_with_600_ms_frames() -> None:
    fig, _ = flotation_animation(flotation_bank(100.0, 30.0, MINERALS, 3, 20.0)["cells"])
    play, pause = fig.layout.updatemenus[0].buttons
    assert play.label == "Play" and pause.label == "Pause"
    assert play.args[1]["frame"]["duration"] == FRAME_MS == 600
    assert fig.layout.sliders[0].active == 0 and len(fig.layout.sliders[0].steps) == 3
    with pytest.raises(ValueError, match="at least 2 frames"):
        flotation_animation(flotation_bank(100.0, 30.0, MINERALS, 1, 20.0)["cells"])


# ---- Flowsheet convergence replay -------------------------------------------------------------


@pytest.fixture(scope="module")
def solved():
    """The grinding-circuit template, solved."""
    plant, positions = grinding_circuit()
    return plant, positions, plant.solve()


def test_solve_keeps_the_flows_of_every_pass(solved) -> None:
    _, _, result = solved
    assert len(result.pass_flows) == result.passes
    last = result.pass_flows[-1]
    for name in result.tears:
        assert last[name][0] == pytest.approx(result.streams[name].solids_tph)
        assert last[name][1] == pytest.approx(result.streams[name].water_tph)
    assert result.pass_flows[0][result.tears[0]] != last[result.tears[0]]


def test_convergence_frames_pick_up_to_40_passes(solved) -> None:
    plant, _, result = solved
    frames = convergence_frames(result)
    assert 2 <= len(frames) <= 40 and frames[0]["pass"] == 1 and frames[-1]["pass"] == result.passes
    load = plant_kpis(plant, result)["circulating_load_pct"]
    assert frames[-1]["circulating_load_pct"] == pytest.approx(load)
    assert len(convergence_frames(result, max_frames=5)) == 5
    with pytest.raises(ValueError, match="at least 2 frames"):
        convergence_frames(result, max_frames=1)


def test_convergence_animation_labels_follow_the_passes(solved) -> None:
    plant, positions, result = solved
    frames = convergence_frames(result)
    fig, data = convergence_animation(plant, result, positions, frames, "Grinding circuit")
    assert len(fig.frames) == len(frames) and data["passes"][-1] == result.passes
    tear = result.tears[0]
    solids = result.pass_flows[frames[3]["pass"] - 1][tear][0]
    texts = [a.text for a in fig.frames[3].layout.annotations]
    assert any(t.startswith(f"{tear}<br>{fmt(solids, 't/h')}") for t in texts)
    assert f"pass {frames[3]['pass']} of {result.passes}" in fig.frames[3].layout.title.text
    assert "circulating load" in fig.frames[-1].layout.title.text
    assert fig.layout.updatemenus[0].buttons[0].label == "Replay"


# ---- Every page with Animations on and off ------------------------------------------------------


@pytest.mark.parametrize("on", [True, False], ids=["on", "off"])
@pytest.mark.parametrize("page", existing_pages(), ids=lambda p: p.title)
def test_every_page_runs_with_animations_on_and_off(page, on: bool) -> None:
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=TIMEOUT)
    at.session_state[motion.ANIMATIONS_KEY] = on
    at.run()
    if not page.default:
        at.switch_page(page.file).run()
    assert not at.exception
    assert at.title[0].value == (APP_HEADLINE if page.default else page.title)
    assert at.toggle(key=motion.ANIMATIONS_KEY).value is on


def animated_page(stem: str, on: bool, show: bool = True) -> AppTest:
    """A page with an animated chart, its book example loaded, Animations `on`; `show` turns on the
    toggle of an animation that runs on request."""
    tool, toggle = ANIMATED_PAGES[stem]
    at = AppTest.from_file(str(ROOT / "app_pages" / f"{stem}.py"), default_timeout=TIMEOUT)
    at.session_state[motion.ANIMATIONS_KEY] = on
    if tool:
        at.session_state[f"{stem}_{tool[0]}"] = tool[1]
    at.run()
    examples = [b for b in at.button if b.key == f"{stem}_example"]
    if examples:
        examples[0].click().run()
    if tool:
        at.session_state[f"{stem}_{tool[0]}"] = tool[1]
        at.run()
    if toggle and on and show:
        at.toggle(key=f"{stem}_{toggle}").set_value(True).run()
    return at


@pytest.mark.parametrize("stem", list(ANIMATED_PAGES))
def test_animated_chart_only_with_animations_on(stem: str) -> None:
    on, off = animated_page(stem, True), animated_page(stem, False)
    for at in (on, off):  # P26: the grinding underflow's validity error is intended, not a failure
        errors = [e.value for e in at.error if UF_LIMIT_MESSAGE not in e.value]
        assert not at.exception and not errors, errors
    charts_on, charts_off = (len(at.get("plotly_chart")) for at in (on, off))
    assert charts_on == charts_off + 1
    assert [m.value for m in on.metric] == [m.value for m in off.metric]  # same results


def run_seconds(stem: str, on: bool) -> float:
    """The quickest of two reruns of a page with its example loaded (warm caches)."""
    at = animated_page(stem, on, show=False)
    times = []
    for _ in range(2):
        start = time.perf_counter()
        at.run()
        times.append(time.perf_counter() - start)
    return min(times)


@pytest.mark.parametrize("stem", list(ANIMATED_PAGES))
def test_animations_cost_under_0_3_s(stem: str) -> None:
    assert run_seconds(stem, True) - run_seconds(stem, False) < 0.3


def test_jig_animation_has_eight_alphas_from_poor_to_very_sharp() -> None:
    at = animated_page("jig", True)
    spec = json.loads(at.get("plotly_chart")[-1].proto.spec)
    assert "Stratified bed as α rises" in spec["layout"]["title"]["text"]
    assert [f["name"] for f in spec["frames"]] == [fmt(a, "m3/kg") for a in np.geomspace(0.001, 0.5, 8)]
