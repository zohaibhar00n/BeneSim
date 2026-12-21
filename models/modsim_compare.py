"""BeneSim's stream results beside MODSIM's (Prompt 31).

MODSIM reports every stream of a solved plant. The user copies MODSIM's values into a CSV with one row per stream,
a column "Stream" and the column names of BeneSim's stream table (for example "Solids (t/h)" or
"gold grade (g/t)"); modsim_form gives the blank form. compare() matches the streams and gives each value of both
programs with the difference. No MODSIM code or data is used here.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import IO, Any

import numpy as np
import pandas as pd

from models.flowsheet import Flowsheet, FlowsheetResult
from models.mineral_tracking import mineral_table

STREAM = "Stream"
MODSIM_STREAM = "MODSIM stream"
QUANTITY = "Quantity"
BENESIM, MODSIM = "BeneSim", "MODSIM"
DIFFERENCE, DIFFERENCE_PCT = "Difference", "Difference (%)"
TEXT_COLUMNS = ("Kind",)  # columns of BeneSim's table that hold no numbers


def name_key(name: str) -> str:
    """A stream name for matching: lower case, single spaces."""
    return " ".join(str(name).lower().split())


def read_modsim(source: str | IO[Any]) -> pd.DataFrame:
    """MODSIM's stream values from a CSV file (path or file object): a column "Stream" with the stream names and
    number columns named as in BeneSim's stream table, for example "Solids (t/h)" or "gold grade (g/t)". Lines
    starting with # are comments; an empty cell is a value MODSIM did not give. ValueError for a missing Stream
    column, repeated stream names, text in a number column, negative values or no number column."""
    table = pd.read_csv(source, comment="#", skipinitialspace=True)
    table.columns = [str(c).strip() for c in table.columns]
    if STREAM not in table.columns:
        raise ValueError('The MODSIM table needs a column "Stream" with the stream names; download the blank form '
                         "to see the layout.")
    table[STREAM] = table[STREAM].astype(str).str.strip()
    repeated = table[STREAM][table[STREAM].map(name_key).duplicated()].tolist()
    if repeated:
        raise ValueError(f"Each stream may appear once in the MODSIM table; repeated: {', '.join(repeated)}.")
    numbers = [c for c in table.columns if c != STREAM and c not in TEXT_COLUMNS]
    if not numbers:
        raise ValueError('The MODSIM table has no value columns; add for example "Solids (t/h)".')
    for column in numbers:
        values = pd.to_numeric(table[column], errors="coerce")
        bad = table[column][values.isna() & table[column].notna()]
        if not bad.empty:
            raise ValueError(f'Column "{column}" of the MODSIM table must hold numbers; it has "{bad.iloc[0]}".')
        if (values < 0).any():
            raise ValueError(f'Column "{column}" of the MODSIM table must be 0 or more.')
        table[column] = values.astype(float)
    return table[[STREAM, *numbers]]


def benesim_table(plant: Flowsheet, result: FlowsheetResult, minerals: Sequence[str] = (),
                  gpt: Sequence[str] = ()) -> pd.DataFrame:
    """BeneSim's stream table for the comparison: solids and water (t/h), solids (%), mass pull (%) and, for each
    mineral, its t/h, grade (% or g/t for those in `gpt`) and recovery (%) (models/mineral_tracking.py)."""
    return mineral_table(plant, result, list(minerals), list(gpt)).drop(columns=list(TEXT_COLUMNS))


def modsim_form(benesim: pd.DataFrame) -> str:
    """The blank MODSIM table as CSV text: BeneSim's stream names and columns, with empty values to fill in."""
    form = pd.DataFrame({c: benesim[STREAM] if c == STREAM else np.nan for c in benesim.columns})
    return form.to_csv(index=False)


def match_streams(benesim_names: Sequence[str], modsim_names: Sequence[str]) -> dict[str, str]:
    """BeneSim stream -> MODSIM stream of the same name (case and spaces ignored); unmatched streams are left out."""
    by_key = {name_key(n): n for n in modsim_names}
    return {n: by_key[name_key(n)] for n in benesim_names if name_key(n) in by_key}


def compare(benesim: pd.DataFrame, modsim: pd.DataFrame, mapping: Mapping[str, str]) -> pd.DataFrame:
    """Every value MODSIM gives for a matched stream, beside BeneSim's: Stream, MODSIM stream, Quantity, BeneSim,
    MODSIM, Difference (BeneSim - MODSIM, in the quantity's unit; percentage points for a value in %) and
    Difference (%) (of the MODSIM value; 0 when both are 0, empty when only MODSIM's is 0). ValueError when the
    tables share no value column or a mapped stream is missing."""
    shared = [c for c in modsim.columns if c != STREAM and c in benesim.columns]
    if not shared:
        raise ValueError("The MODSIM table has no column that BeneSim gives; use the column names of the blank "
                         "form, for example \"Solids (t/h)\".")
    ours, theirs = benesim.set_index(STREAM), modsim.set_index(STREAM)
    rows = []
    for name, other in mapping.items():
        if name not in ours.index or other not in theirs.index:
            raise ValueError(f'The stream pair "{name}" - "{other}" is not in both tables.')
        for column in shared:
            m, b = float(theirs.at[other, column]), float(ours.at[name, column])
            if np.isnan(m):
                continue
            pct = 100.0 * (b - m) / m if m != 0 else (0.0 if b == 0 else np.nan)
            rows.append({STREAM: name, MODSIM_STREAM: other, QUANTITY: column, BENESIM: b, MODSIM: m,
                         DIFFERENCE: b - m, DIFFERENCE_PCT: pct})
    return pd.DataFrame(rows, columns=[STREAM, MODSIM_STREAM, QUANTITY, BENESIM, MODSIM, DIFFERENCE, DIFFERENCE_PCT])


def agreement(comparison: pd.DataFrame, limit_pct: float) -> dict[str, Any]:
    """Summary of a comparison: values compared, streams compared, mean and largest absolute difference (% of
    MODSIM), where the largest is, and the % of values within `limit_pct` of MODSIM's (both 0 counts as within).
    limit_pct must be above 0."""
    if limit_pct <= 0:
        raise ValueError(f"The agreement limit must be above 0 %; got {limit_pct}.")
    pct = comparison[DIFFERENCE_PCT].abs()
    known = pct.dropna()
    worst = comparison.loc[known.idxmax()] if not known.empty else None
    return {"values": len(comparison), "streams": comparison[STREAM].nunique(),
            "mean_abs_pct": float(known.mean()) if not known.empty else np.nan,
            "max_abs_pct": float(known.max()) if not known.empty else np.nan,
            "worst": f"{worst[STREAM]}: {worst[QUANTITY]}" if worst is not None else "",
            "within_pct": 100.0 * float((known <= limit_pct).sum()) / len(comparison) if len(comparison) else np.nan}


def rounded(table: pd.DataFrame, digits: int = 4) -> pd.DataFrame:
    """`table` with every number rounded to `digits` significant figures, as a printed report gives them."""
    def round_sig(x: float) -> float:
        """One number to `digits` significant figures."""
        return x if x == 0 or np.isnan(x) else float(f"{x:.{digits - 1}e}")
    return table.apply(lambda col: col if col.name == STREAM else col.map(round_sig))
