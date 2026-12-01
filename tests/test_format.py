"""Tests for ui/format.py: significant figures, separators and unit symbols."""

import math

import pandas as pd

from ui.format import fmt, fmt_balance_error, fmt_fixed, fmt_pct, fmt_sci, fmt_table, unit_symbol

MICRO = "µ"


def test_fmt_micrometres() -> None:
    assert fmt(1074.2, "um") == f"1,074 {MICRO}m"


def test_fmt_tonnes_per_hour() -> None:
    assert fmt(552.27, "t/h") == "552.3 t/h"


def test_fmt_small_number() -> None:
    assert fmt(0.0012346) == "0.001235"


def test_fmt_pct() -> None:
    assert fmt_pct(0.89901) == "89.9 %"


def test_fmt_rounding_to_next_decade() -> None:
    assert fmt(9999.6) == "10,000"


def test_fmt_integers_and_missing() -> None:
    assert fmt(3) == "3"
    assert fmt(None, "t/h") == "– t/h"
    assert fmt(math.nan) == "–"


def test_fmt_fixed() -> None:
    assert fmt_fixed(0.04, 2, "s") == "0.04 s"


def test_unit_symbols() -> None:
    assert unit_symbol("t/m3") == "t/m³"
    assert unit_symbol("m3/h") == "m³/h"
    assert unit_symbol("degC") == "°C"
    assert unit_symbol("A2/m3") == "A²/m³"
    assert unit_symbol("um") == f"{MICRO}m"
    assert unit_symbol("drum") == "drum"
    assert unit_symbol("g (m/s2)") == "g (m/s²)"
    assert unit_symbol("lb/ft3") == "lb/ft³" and unit_symbol("short t/h per ft2") == "short t/h per ft²"
    assert unit_symbol("Deck angle (deg)") == "Deck angle (°)"


def test_fmt_table_formats_display_only() -> None:
    df = pd.DataFrame({"Size (um)": [1074.2, 552.27], "Recovery": [0.89901, 0.5]})
    html = fmt_table(df, {"Recovery": "pct"}).to_html()
    assert "1,074" in html and "89.9 %" in html
    assert df["Size (um)"].iloc[0] == 1074.2  # the numbers themselves are unchanged


def test_fmt_sci() -> None:
    assert fmt_sci(1.671004e10, "m/kg") == "1.671e10 m/kg"
    assert fmt_sci(7.0143e-5, "m/s") == "7.014e-5 m/s"
    assert fmt_sci(None) == "–"


def test_unit_symbol_sixth_power() -> None:
    assert unit_symbol("s/m6") == "s/m⁶"


def test_balance_error_reads_closed_below_1e_9() -> None:
    assert fmt_balance_error(6.936e-11) == "below 1e-9 (closed)"
    assert fmt_balance_error(0.0) == "below 1e-9 (closed)"
    assert fmt_balance_error(3.214e-6) == "3.2e-6"
    assert fmt_balance_error(None) == "–"
