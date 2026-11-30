"""BeneSim's motion: the starting animation and the small interface effects.

Together with ui/style.py, this is the only module that holds raw HTML or CSS. Everything here is
CSS keyframes and inline SVG. There is no JavaScript and nothing comes from the internet. The
sidebar toggle "Animations" switches every effect off, and so does the browser setting
prefers-reduced-motion. With it off, the pages look exactly as they did before. Selectors use only
data-testid attributes and the st-key-<key> classes of keyed containers.
"""

import base64
import math
import re
from functools import lru_cache

import streamlit as st

from ui.about import APP_NAME, APP_TAGLINE
from ui.theme import COLORS, TEXT_COLORS, rgba

ANIMATIONS_KEY = "app_animations"  # the sidebar toggle "Animations" (on by default)
INTRO_SEEN_KEY = "motion_intro_seen"  # True once the intro was shown in this session
INTRO_RUN_KEY = "motion_intro_run"  # replay number: new keyframe names restart the intro
CHECK_KEY = "motion_check"  # page whose "Add to report" or "Save case" was just confirmed
CREDIT = "Based on King (2012) - UET Lahore"
PARTICLES = 24  # half coarse (amber), half fine (teal)
INTRO_OUT_S = 2.8  # the overlay fades out from 2.8 s to 3.3 s
APP = '[data-testid="stApp"]'

# The hydrocyclone of the BeneSim mark (ui/logo.py) in a 96-unit box, y pointing down.
CYLINDER = "M22 21 H58 V38 H22 Z M22 24 H8 V32 H22"  # cylinder and feed inlet
CONE = "M22 38 L37 84 H43 L58 38"
OUTLETS = "M34 6 V30 H46 V6 M37 84 V92 M43 84 V92"  # vortex finder (top) and spigot (bottom)
AXIS_X, ROOF_Y, CONE_TOP_Y, APEX_Y, CYL_HALF, APEX_HALF = 40.0, 21.0, 38.0, 84.0, 18.0, 3.0


def enabled() -> bool:
    """True while the sidebar toggle "Animations" is on (the default)."""
    return bool(st.session_state.get(ANIMATIONS_KEY, True))


def _half_width(y: float) -> float:
    """Inner half-width of the cyclone at height y of the mark: the cylinder, then the cone."""
    if y <= CONE_TOP_Y:
        return CYL_HALF
    return CYL_HALF - (CYL_HALF - APEX_HALF) * min((y - CONE_TOP_Y) / (APEX_Y - CONE_TOP_Y), 1.0)


def _spiral(phase: float, y0: float, y1: float, steps: int, width: float, turns: float) -> list[tuple[float, float]]:
    """Points of a spiral seen from the side, from height y0 to y1. The particle swings across
    `width` times the half-width of the cyclone."""
    points = []
    for k in range(1, steps + 1):
        t = k / steps
        y = y0 + (y1 - y0) * t
        x = AXIS_X + width * _half_width(y) * math.sin(phase + 2.0 * math.pi * turns * t)
        points.append((x, y))
    return points


def particle_path(i: int) -> list[tuple[float, float]]:
    """The path of intro particle i in the mark's units. Every particle enters through the
    inlet and swirls down. Coarse ones (even i) leave through the spigot at the bottom; fine
    ones turn and rise in the inner vortex, out through the vortex finder at the top."""
    phase = 2.39996 * i  # golden angle: the particles spread round the cyclone
    start = [(10.0, 28.0), (22.0, 28.0)]
    if i % 2 == 0:
        return start + _spiral(phase, 30.0, APEX_Y, 10, 0.8, 2.5) + [(AXIS_X, 92.0), (AXIS_X, 102.0)]
    turn_y = 52.0 + 3.0 * (i % 5)
    down = _spiral(phase, 30.0, turn_y, 6, 0.8, 1.5)
    up = _spiral(phase + 3.0 * math.pi, turn_y, ROOF_Y - 9.0, 5, 0.25, 1.0)
    return start + down + up + [(AXIS_X, 0.0)]


def _particle_css(i: int) -> str:
    """Class and keyframes of intro particle i. It starts between 0.6 and 0.9 s and moves for
    0.9 s, so the last particle is gone by 1.8 s. It fades in at its first point and out at
    its last."""
    points = particle_path(i)
    steps = []
    for k, (x, y) in enumerate(points):
        opacity = 0 if k in (0, len(points) - 1) else 1
        steps.append(f"{100 * k / (len(points) - 1):.1f}%{{transform:translate({x:.1f}px,{y:.1f}px);"
                     f"opacity:{opacity}}}")
    delay = 0.6 + 0.3 * i / (PARTICLES - 1)
    return f".p{i}{{animation:m{i} .9s linear {delay:.3f}s both}}@keyframes m{i}{{{''.join(steps)}}}"


def intro_svg(run: int = 0) -> str:
    """The intro picture as SVG text. The cyclone draws itself (0-1.2 s), particles swirl
    through it (0.6-1.8 s), the three title lines rise in (1.4-2.2 s), and the progress line
    runs under them (2.2-2.8 s). `run` makes each replay a new picture."""
    light, teal, amber, text = COLORS["brand_light"], COLORS["brand"], COLORS["product2"], COLORS["sidebar_text"]
    css = (
        f".d{{fill:none;stroke:{light};stroke-width:2;stroke-linejoin:round;stroke-dasharray:1;"
        "stroke-dashoffset:1;animation:draw .4s ease-out forwards}"
        ".d2{animation-delay:.4s}.d3{animation-delay:.8s}"
        f".f{{fill:{teal};opacity:0;animation:show .4s ease-out 1s forwards}}"
        f".c{{fill:{amber}}}.n{{fill:{light}}}"
        f".t{{font-family:'Segoe UI','Source Sans Pro',Arial,sans-serif;text-anchor:middle;fill:{text};"
        "animation:rise .4s ease-out both}"
        ".t1{font-size:54px;font-weight:700;animation-delay:1.4s}"
        f".t2{{font-size:19px;fill:{light};animation-delay:1.6s}}"
        ".t3{font-size:13px;opacity:.75;animation-delay:1.8s}"
        f".bar{{fill:none;stroke:{light};stroke-width:2;stroke-linecap:round;stroke-dasharray:1;"
        "stroke-dashoffset:1;animation:draw .6s ease-in-out 2.2s forwards}"
        "@keyframes draw{to{stroke-dashoffset:0}}@keyframes show{to{opacity:.4}}"
        "@keyframes rise{from{opacity:0;transform:translateY(12px)}}"
        + "".join(_particle_css(i) for i in range(PARTICLES))
    )
    particles = "".join(f'<circle class="p{i} {"c" if i % 2 == 0 else "n"}" r="{2.6 if i % 2 == 0 else 1.5}"/>'
                        for i in range(PARTICLES))
    mark = (f'<g transform="translate(160 4) scale(2)"><path class="f" d="{CYLINDER} {CONE}"/>'
            f'<path class="d" pathLength="1" d="{CYLINDER}"/><path class="d d2" pathLength="1" d="{CONE}"/>'
            f'<path class="d d3" pathLength="1" d="{OUTLETS}"/>{particles}</g>')
    words = (f'<text class="t t1" x="240" y="268">{APP_NAME}</text>'
             f'<text class="t t2" x="240" y="304">{APP_TAGLINE}</text>'
             f'<text class="t t3" x="240" y="332">{CREDIT}</text>'
             f'<path class="bar" pathLength="1" d="M170 352 H310"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 380" data-run="{run}">'
            f"<style>{css}</style>{mark}{words}</svg>")


@lru_cache(maxsize=8)
def _intro_markup(run: int) -> str:
    """The intro overlay of replay `run` (see intro); cached, since it never changes."""
    picture = "data:image/svg+xml;base64," + base64.b64encode(intro_svg(run).encode()).decode()
    glow = COLORS["brand"]
    return f"""<style>
{APP}::after, {APP}::before {{
    position: fixed; z-index: 1000200; pointer-events: auto; cursor: pointer;
    animation: benesim-intro-out-{run} 500ms ease-in {INTRO_OUT_S}s forwards;
    transition: opacity 0s 9999s, visibility 0s 9999s;
}}
{APP}::after {{
    content: ""; inset: 0;
    background: url("{picture}") center / min(92vw, 640px, 100vh) auto no-repeat,
        radial-gradient(circle at 50% 42%, {rgba(glow, 0.45)} 0%, {rgba(glow, 0)} 55%), {COLORS["sidebar"]};
}}
{APP}::before {{
    content: "Skip"; right: 28px; bottom: 20px; z-index: 1000201;
    color: {rgba(COLORS["sidebar_text"], 0.75)}; font-size: 0.85rem; letter-spacing: 0.08em;
}}
{APP}:active::after, {APP}:active::before {{ opacity: 0; visibility: hidden; transition: none; }}
@keyframes benesim-intro-out-{run} {{ to {{ opacity: 0; visibility: hidden; pointer-events: none; }} }}
@media (prefers-reduced-motion: reduce) {{
    {APP}::after, {APP}::before {{ content: none; display: none; }}
}}
</style>"""


def intro(on: bool | None = None, run: int = 0) -> str:
    """The starting animation: a style-only block for st.html that draws a full-screen overlay
    over the app for 3.3 s. Returns "" when Animations is off. `on` overrides the sidebar toggle,
    and `run` is the replay number."""
    if not (enabled() if on is None else on):
        return ""
    return _intro_markup(run)


def show_intro() -> None:
    """Show the intro once per session, on the first page load ("Replay intro" and "Reset all"
    show it again)."""
    if st.session_state.get(INTRO_SEEN_KEY):
        return
    st.session_state[INTRO_SEEN_KEY] = True
    markup = intro(run=int(st.session_state.get(INTRO_RUN_KEY, 0)))
    if markup:
        st.html(markup)


def replay_intro() -> None:
    """Button callback of "Replay intro": show the intro again on this run."""
    st.session_state[INTRO_SEEN_KEY] = False
    st.session_state[INTRO_RUN_KEY] = int(st.session_state.get(INTRO_RUN_KEY, 0)) + 1


def _slug(page: str) -> str:
    """A page name as a CSS name part, e.g. "Grinding mill" -> "grinding-mill"."""
    return re.sub(r"[^a-z0-9]+", "-", page.lower()).strip("-") or "home"


@lru_cache(maxsize=64)
def interface_css(page: str) -> str:
    """The interface motion of `page`, active only under prefers-reduced-motion: no-preference.
    The keyframes carry the page name, so the entrance plays again when the page changes."""
    name, teal = _slug(page), COLORS["brand"]
    shadow = f"0 6px 16px {rgba(COLORS['text'], 0.12)}"
    stagger = "\n".join(f'    [data-testid="stColumn"]:nth-child({n}) [data-testid="stMetric"] '
                        f"{{ animation-delay: {60 * (n - 1)}ms; }}" for n in range(2, 6))
    return f"""<style>
@media (prefers-reduced-motion: no-preference) {{
    [data-testid="stMainBlockContainer"] {{ animation: benesim-enter-{name} 250ms ease-out; }}
    @keyframes benesim-enter-{name} {{ from {{ opacity: 0; transform: translateY(8px); }} }}
    [data-testid="stMetric"] {{
        animation: benesim-card-{name} 300ms ease-out backwards;
        transition: transform 200ms ease-out, box-shadow 200ms ease-out;
    }}
{stagger}
    @keyframes benesim-card-{name} {{ from {{ opacity: 0; transform: translateY(6px); }} }}
    [data-testid="stMetric"]:hover {{ transform: translateY(-2px); box-shadow: {shadow}; }}
    .st-key-card-hero [data-testid="stImage"] {{ animation: benesim-float 3s ease-in-out 2; }}
    @keyframes benesim-float {{ 50% {{ transform: translateY(-4px); }} }}
    [class*="st-key-card-tool-"] {{
        transition: transform 200ms ease-out, border-color 200ms ease-out, box-shadow 200ms ease-out;
    }}
    [class*="st-key-card-tool-"]:hover {{ transform: translateY(-3px); border-color: {teal}; box-shadow: {shadow}; }}
    [class*="st-key-badges-"][class*="-pass"] [data-testid="stElementContainer"] {{
        animation: benesim-pop 300ms ease-out backwards;
    }}
    @keyframes benesim-pop {{ 0% {{ opacity: 0; transform: scale(0.85); }} 60% {{ opacity: 1; transform: scale(1.06); }} }}
    [data-testid^="stBaseButton"] {{ transition: transform 150ms ease-out; }}
    [data-testid^="stBaseButton"]:active {{ transform: scale(0.96); }}
    [class*="st-key-motion-check-"] {{ animation: benesim-check 1.6s ease-out forwards; }}
    @keyframes benesim-check {{
        0% {{ opacity: 0; transform: scale(0.4); }} 15% {{ opacity: 1; transform: scale(1.15); }}
        25% {{ transform: scale(1); }} 80% {{ opacity: 1; }} 100% {{ opacity: 0; }}
    }}
}}
</style>"""


def apply(page: str) -> None:
    """Add the interface motion of `page` (its navigation title) while Animations is on."""
    if enabled():
        st.html(interface_css(page))


def confirm(page: str) -> None:
    """Remember that `page` just confirmed "Add to report" or "Save case", for check_mark."""
    st.session_state[CHECK_KEY] = page


def check_mark(page: str) -> None:
    """Once after a confirmation on `page`: a green check mark that pops up and fades (only
    while Animations is on; the st.toast is shown either way)."""
    if st.session_state.get(CHECK_KEY) != page:
        return
    del st.session_state[CHECK_KEY]
    if enabled():
        with st.container(key=f"motion-check-{page}", width="content"):
            st.markdown(f":{TEXT_COLORS['success']}[:material/check_circle:]")
