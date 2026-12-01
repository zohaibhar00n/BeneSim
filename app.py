"""BeneSim entry point: page setup, logo, navigation and the sidebar footer.

Start it with: .venv/Scripts/python.exe -m streamlit run app.py
"""

import streamlit as st

from ui import motion, style
from ui.about import APP_NAME, APP_VERSION
from ui.cases import CASES_KEY
from ui.format import fmt
from ui.project import project_menu
from ui.registry import ROOT, navigation_pages
from ui.report import REPORT_KEY
from ui.state import reset_all

ICON = ROOT / "assets" / "benesim_icon.png"
LOGO = ROOT / "assets" / "benesim_logo.png"


@st.dialog("Reset all?", icon=":material/restart_alt:")
def confirm_reset() -> None:
    """Ask before clearing every input, report item and saved case."""
    st.write("This clears every input, report item and saved case of this session.")
    with st.container(horizontal=True):
        if st.button("Reset all", type="primary", icon=":material/restart_alt:", key="app_reset_yes"):
            reset_all()
            st.rerun()
        if st.button("Cancel", key="app_reset_no"):
            st.rerun()


def sidebar_footer() -> None:
    """Counts of report items and saved cases, the Animations toggle with Replay intro, the
    version, and the Reset all button."""
    with st.sidebar:
        st.divider()
        st.caption(f":material/description: Report items: {fmt(len(st.session_state.get(REPORT_KEY, [])))}")
        st.caption(f":material/bookmark: Saved cases: {fmt(len(st.session_state.get(CASES_KEY, [])))}")
        st.session_state.setdefault(motion.ANIMATIONS_KEY, True)
        st.toggle("Animations", key=motion.ANIMATIONS_KEY,
                  help="Page entrances, card effects, animated charts and the starting animation. "
                       "Off: every page looks as without motion.")
        st.button("Replay intro", icon=":material/replay:", key="app_replay_intro", width="stretch",
                  on_click=motion.replay_intro, disabled=not motion.enabled(),
                  help="Show the starting animation again, e.g. at the start of a demo.")
        st.caption(f"{APP_NAME} {APP_VERSION}")
        if st.button("Reset all", icon=":material/restart_alt:", key="app_reset_all", width="stretch"):
            confirm_reset()


st.set_page_config(page_title=APP_NAME, page_icon=str(ICON), layout="wide",
                   initial_sidebar_state="auto")
st.logo(str(LOGO), icon_image=str(ICON), size="large")
style.apply()

menu = st.sidebar.container()
page = st.navigation(navigation_pages(), expanded=True)
motion.apply(page.title)
motion.show_intro()
page.run()
with menu:
    project_menu()
sidebar_footer()
