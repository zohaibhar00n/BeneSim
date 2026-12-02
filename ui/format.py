"""Number and unit formatting: every number shown in BeneSim goes through here."""

import math
import numbers
import re
from collections.abc import Callable, Mapping, Sequence

import pandas as pd
from pandas.io.formats.style import Styler

from models.checks import STATUSES

MISSING = "–"  # en dash for a missing value

_UNIT_WORDS: dict[str, str] = {
    "um": "µm",
    "degC": "°C",
    "deg": "°",
    "m/s2": "m/s²",
    "A2": "A²",
}
_SUPERSCRIPTS: dict[str, str] = {"2": "²", "3": "³", "6": "⁶"}


def unit_symbol(unit: str) -> str:
    """Return a plain unit name with display symbols, e.g. "t/m3" -> "t/m³", "um" -> "µm",
    "lb/ft3" -> "lb/ft³"."""
    for word, symbol in _UNIT_WORDS.items():
        unit = re.sub(rf"\b{word}\b", symbol, unit)
    return re.sub(r"(m|ft)([236])\b", lambda m: m.group(1) + _SUPERSCRIPTS[m.group(2)], unit)


def _join(number: str, unit: str) -> str:
    """Put a number and its unit symbol together."""
    if not unit:
        return number
    symbol = unit_symbol(unit)
    return number + symbol if symbol == "°" else f"{number} {symbol}"


def _is_missing(value: object) -> bool:
    """True for None and NaN."""
    return value is None or (isinstance(value, float) and math.isnan(value))


def fmt(value: float | None, unit: str = "", sig: int = 4) -> str:
    """Format a number to `sig` significant figures with thousands separators and a unit.

    Integers are shown in full. Values below 0.001 (and from 1e12 up) use scientific
    notation. Example: fmt(1074.2, "um") -> "1,074 µm"; fmt(552.27, "t/h") -> "552.3 t/h".
    """
    if _is_missing(value):
        return _join(MISSING, unit)
    if isinstance(value, bool):
        raise ValueError("fmt needs a number, not True or False.")
    if isinstance(value, numbers.Integral):
        return _join(f"{value:,}", unit)
    value = float(value)
    if math.isinf(value):
        return _join("∞" if value > 0 else "-∞", unit)
    if value == 0:
        return _join("0", unit)
    magnitude = abs(value)
    if magnitude < 1e-3 or magnitude >= 1e12:
        return _join(f"{value:.{sig - 1}e}", unit)
    exponent = math.floor(math.log10(magnitude))
    rounded = round(value, sig - 1 - exponent)
    if rounded != 0 and math.floor(math.log10(abs(rounded))) > exponent:
        exponent += 1  # rounding moved the value up a decade, e.g. 9999.6 -> 10,000
    decimals = max(0, sig - 1 - exponent)
    return _join(f"{rounded:,.{decimals}f}", unit)


def fmt_fixed(value: float | None, decimals: int, unit: str = "") -> str:
    """Format a number with a fixed number of decimals, e.g. a time of 0.04 s."""
    if _is_missing(value):
        return _join(MISSING, unit)
    return _join(f"{value:,.{decimals}f}", unit)


def fmt_sci(value: float | None, unit: str = "", sig: int = 4) -> str:
    """Format a number in scientific notation with `sig` significant figures, for very large
    or small constants, e.g. fmt_sci(1.671e10, "m/kg") -> "1.671e10 m/kg"."""
    if _is_missing(value):
        return _join(MISSING, unit)
    mantissa, exponent = f"{float(value):.{sig - 1}e}".split("e")
    return _join(f"{mantissa}e{int(exponent)}", unit)


def checks_reading(counts: Mapping[str, int]) -> str:
    """The book checks in one sentence, from models/checks.status_counts, e.g. "40 checks: 14 match
    King's printed result, 7 differ for a documented reason, 19 are reference values, 0 fail"."""
    passed, explained, reference, failed = (counts.get(s, 0) for s in STATUSES)
    return (f"{fmt(passed + explained + reference + failed)} checks: {fmt(passed)} match King's printed result, "
            f"{fmt(explained)} differ for a documented reason, {fmt(reference)} are reference values, "
            f"{fmt(failed)} fail")


CLOSED_BALANCE = 1e-9  # relative balance error below which a circuit counts as closed


def fmt_balance_error(relative: float | None) -> str:
    """A relative balance error for a result card: "below 1e-9 (closed)" when it is below 1e-9,
    otherwise 2 significant figures in powers of ten, e.g. 3.21e-6 -> "3.2e-6"."""
    if _is_missing(relative):
        return MISSING
    if abs(relative) < CLOSED_BALANCE:
        return "below 1e-9 (closed)"
    return fmt_sci(relative, sig=2)


def fmt_pct(fraction: float | None, decimals: int = 1) -> str:
    """Format a fraction as a percentage, e.g. 0.89901 -> "89.9 %"."""
    if _is_missing(fraction):
        return f"{MISSING} %"
    return f"{fraction * 100:,.{decimals}f} %"


_TABLE_FORMATS: dict[str, Callable[[float], str]] = {
    "sig": fmt,
    "pct": fmt_pct,
    "percent": lambda v: fmt_fixed(v, 1),
    "int": lambda v: fmt_fixed(v, 0),
    "text": str,
}


def fmt_table(df: pd.DataFrame, formats: Mapping[str, str] | None = None) -> Styler:
    """Return a Styler for st.dataframe that shows numbers through fmt.

    Numeric columns use 4 significant figures unless `formats` names another style for
    the column: "sig", "pct" (fraction shown as %), "percent" (value already in %, one
    decimal), "int" or "text". The numbers stay numbers, so the table still sorts.
    """
    formats = dict(formats or {})
    unknown = {style for style in formats.values() if style not in _TABLE_FORMATS}
    if unknown:
        raise ValueError(f"Unknown table format {sorted(unknown)}; use one of {list(_TABLE_FORMATS)}.")
    numeric = df.select_dtypes("number").columns
    styles = {col: _TABLE_FORMATS[formats.get(col, "sig")] for col in numeric}
    styles.update({col: _TABLE_FORMATS[style] for col, style in formats.items() if col in df})
    return df.style.format(styles, na_rep=MISSING)


def highlight_rows(styler: Styler, rows: Sequence[bool], colour: str) -> Styler:
    """`styler` (fmt_table) with a background `colour` (an rgba tint of ui/theme.py, so it works in
    light and dark mode) on the rows where `rows` is True."""
    marks = list(rows)
    if len(marks) != len(styler.data):
        raise ValueError(f"highlight_rows needs one True/False per table row ({len(styler.data)}); got {len(marks)}.")
    shade = f"background-color: {colour}"
    return styler.apply(lambda row: [shade if marks[styler.data.index.get_loc(row.name)] else ""] * len(row), axis=1)


def fmt_value(value: object) -> str:
    """Any table value as text: numbers through fmt, True and False as Yes and No, a missing
    value as an en dash, anything else as it is."""
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, numbers.Real):
        return fmt(value)
    return MISSING if value is None else str(value)


def _one_decimal(value: object) -> str:
    """A value in % with one decimal; an en dash when it is not a number."""
    return fmt_fixed(value, 1) if isinstance(value, numbers.Real) and not isinstance(value, bool) else MISSING


def fmt_mixed_table(df: pd.DataFrame, columns: Sequence[str], percent: Sequence[str] = ()) -> Styler:
    """A Styler for st.dataframe whose `columns` mix numbers and text (e.g. one column per saved
    case): every cell through fmt_value, the `percent` columns (values already in %) with one
    decimal; other numeric columns through fmt. The mixed columns become text first, so the
    table converts to Arrow without a fallback."""
    numeric = [c for c in df.select_dtypes("number").columns if c not in (*columns, *percent)]
    shown = df.assign(**{str(c): df[c].map(fmt_value) for c in columns})
    return shown.style.format(_one_decimal, subset=list(percent)).format(fmt, subset=numeric, na_rep=MISSING)
