"""The "Validity limits" settings expander and the validity sentences of the report
(models/validity.py). Each limit is shown with its basis."""

from typing import NamedTuple

import streamlit as st

from models.validity import CL_BASIS, CL_WARN, UF_LIMIT, UF_LIMIT_BASIS, UF_WARN, UF_WARN_BASIS, Finding, Limits
from ui.format import fmt_pct
from ui.layout import finding_line, show_error
from ui.state import page_key


class LimitField(NamedTuple):
    """A limit input: label with unit, default, min, max, step and its basis."""

    label: str
    default: float
    low: float
    high: float
    step: float
    basis: str


FIELDS: dict[str, LimitField] = {
    "uf_warn": LimitField("Underflow warning (% solids by volume)", round(100.0 * UF_WARN, 6), 1.0, 99.0, 1.0,
                          UF_WARN_BASIS),
    "uf_limit": LimitField("Underflow limit (% solids by volume)", round(100.0 * UF_LIMIT, 6), 2.0, 100.0, 1.0,
                           UF_LIMIT_BASIS),
    "cl_warn": LimitField("Circulating load warning (%)", CL_WARN, 10.0, 5000.0, 25.0, CL_BASIS),
}
UNIT_FIELDS = ("uf_warn", "uf_limit")  # a single cyclone has no circulating load


def limit_key(page: str, name: str) -> str:
    """Widget key of one limit on `page`."""
    return page_key(page, f"limit_{name}")


def reset_limits(page: str) -> None:
    """Button callback: every limit of `page` back to its default."""
    for name, field in FIELDS.items():
        st.session_state[limit_key(page, name)] = field.default


def current_limits(page: str) -> Limits:
    """The limits of `page` from its inputs (the defaults until they are changed)."""
    value = {name: float(st.session_state.get(limit_key(page, name), f.default)) for name, f in FIELDS.items()}
    return Limits(value["uf_warn"] / 100.0, value["uf_limit"] / 100.0, value["cl_warn"])


def page_limits(page: str) -> Limits:
    """current_limits of `page`, or the defaults when its limits contradict each other."""
    try:
        return current_limits(page)
    except ValueError:
        return Limits()


def limits_settings(page: str, names: tuple[str, ...] = tuple(FIELDS)) -> Limits:
    """The "Validity limits" expander with the inputs `names` (each with its basis) and a Reset
    button; returns the limits (the defaults, after an error message, when they contradict)."""
    with st.expander("Validity limits", icon=":material/rule:"):
        for name in names:
            f = FIELDS[name]
            st.session_state.setdefault(limit_key(page, name), f.default)
            st.number_input(f.label, f.low, f.high, step=f.step, format="%.1f", key=limit_key(page, name),
                            help=f"Basis: {f.basis}.")
            st.caption(f"Basis: {f.basis}.")
        st.button("Reset", key=page_key(page, "limits_reset"), icon=":material/restart_alt:", on_click=reset_limits,
                  args=(page,), help="Put the validity limits back to their defaults.")
        try:
            return current_limits(page)
        except ValueError as exc:
            show_error(exc)
            return Limits()


def report_lines(findings: list[Finding], limits: Limits) -> list[str]:
    """The sentences of the report's Validity paragraph: one per finding with its basis, or one
    saying that no limit is exceeded."""
    if not findings:
        return [f"No validity limit is exceeded: every cyclone underflow holds at most "
                f"{fmt_pct(limits.uf_warn)} solids by volume and every circulating load is at most "
                f"{fmt_pct(limits.cl_warn / 100.0)}."]
    return [f"{finding_line(f)} Basis: {f.basis}." for f in findings]
