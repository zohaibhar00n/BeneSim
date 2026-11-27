"""The calibrated cyclone of the Mass balance page, shared with the Hydrocyclone page and the
grinding-circuit template: the Plitt factors kS, kD and kL found from a survey (King Sec. 10.2)."""

from collections.abc import Mapping

import streamlit as st

from ui.format import fmt

STORE = "calibrated_cyclone"  # session key, shared by the pages
FACTORS = ("kS", "kD", "kL")
ENTERED, SURVEY = "entered", "survey"
CHOICES = {ENTERED: "Entered values", SURVEY: "Calibrated from survey"}


def store_calibration(factors: Mapping[str, float], source: str) -> None:
    """Keep kS, kD and kL (from `factors`) and a short description of the survey in the session."""
    st.session_state[STORE] = {**{name: float(factors[name]) for name in FACTORS}, "source": source}
    st.toast("Calibrated cyclone stored: the Hydrocyclone page and the grinding circuit can use it",
             icon=":material/check_circle:")


def stored_calibration() -> dict[str, float] | None:
    """The stored calibration ({"kS", "kD", "kL", "source"}), or None."""
    return st.session_state.get(STORE)


def factors_text(calibration: Mapping[str, float]) -> str:
    """"kS 1.903, kD 1.043, kL 0.3566" through ui/format.py."""
    return ", ".join(f"{name} {fmt(calibration[name])}" for name in FACTORS)


def factor_choice(widget_key: str) -> dict[str, float] | None:
    """When a calibration is stored: the choice "Entered values" | "Calibrated from survey";
    returns kS, kD and kL of the survey when it is chosen, otherwise None (also when nothing is
    stored, and then nothing is drawn)."""
    calibration = stored_calibration()
    if calibration is None:
        return None
    choice = st.segmented_control(
        "Calibration factors", list(CHOICES), format_func=CHOICES.get, required=True, key=widget_key,
        default=ENTERED if widget_key not in st.session_state else None,
        help="Use the factors typed below, or those found on the Mass balance page from a cyclone survey.")
    if choice != SURVEY:
        return None
    st.caption(f"From the survey ({calibration['source']}): {factors_text(calibration)}.")
    return {name: calibration[name] for name in FACTORS}
