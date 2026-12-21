"""Comparison of BeneSim's stream results with a MODSIM stream table (models/modsim_compare.py, Prompt 31)."""

import io

import numpy as np
import pandas as pd
import pytest

from models.modsim_compare import (DIFFERENCE, DIFFERENCE_PCT, agreement, benesim_table, compare, match_streams,
                                   modsim_form, read_modsim, rounded)
from models.templates import attock_circuit, solve_template


@pytest.fixture(scope="module")
def ours() -> pd.DataFrame:
    """BeneSim's table of the Attock template with gold in g/t."""
    plant, _ = attock_circuit()
    return benesim_table(plant, solve_template("attock_placer", tol=1e-10, max_passes=500), ["gold"], ["gold"])


def csv(text: str) -> io.StringIO:
    """A CSV file in memory."""
    return io.StringIO(text)


def test_read_modsim_checks_its_input() -> None:
    table = read_modsim(csv("# from MODSIM\nStream, Solids (t/h), gold grade (g/t)\nSlimes,2.5,\nfeed,41.67,0.5\n"))
    assert list(table.columns) == ["Stream", "Solids (t/h)", "gold grade (g/t)"]
    assert np.isnan(table.loc[0, "gold grade (g/t)"]) and table.loc[1, "Solids (t/h)"] == 41.67
    with pytest.raises(ValueError, match='column "Stream"'):
        read_modsim(csv("Name,Solids (t/h)\na,1\n"))
    with pytest.raises(ValueError, match="repeated: A"):
        read_modsim(csv("Stream,Solids (t/h)\na,1\nA,2\n"))
    with pytest.raises(ValueError, match="must hold numbers"):
        read_modsim(csv("Stream,Solids (t/h)\na,one\n"))
    with pytest.raises(ValueError, match="0 or more"):
        read_modsim(csv("Stream,Solids (t/h)\na,-1\n"))
    with pytest.raises(ValueError, match="no value columns"):
        read_modsim(csv("Stream\na\n"))


def test_blank_form_reads_back_with_the_same_streams(ours: pd.DataFrame) -> None:
    form = read_modsim(csv(modsim_form(ours)))
    assert list(form.columns) == list(ours.columns) and list(form["Stream"]) == list(ours["Stream"])
    assert form.drop(columns="Stream").isna().all().all()
    assert compare(ours, form, match_streams(ours["Stream"], form["Stream"])).empty  # nothing filled in yet


def test_streams_match_by_name_without_case_or_spaces() -> None:
    assert match_streams(["gold concentrate", "slimes", "fresh feed"], ["Gold  Concentrate", "SLIMES"]) == {
        "gold concentrate": "Gold  Concentrate", "slimes": "SLIMES"}


def test_compare_gives_differences(ours: pd.DataFrame) -> None:
    solids = float(ours.set_index("Stream").at["slimes", "Solids (t/h)"])
    theirs = pd.DataFrame({"Stream": ["Slimes", "LIMS middlings"], "Solids (t/h)": [2.0, 0.0],
                           "Water (t/h)": [np.nan, 0.0]})
    table = compare(ours, theirs, {"slimes": "Slimes", "LIMS middlings": "LIMS middlings"})
    row = table.iloc[0]
    assert row[DIFFERENCE] == pytest.approx(solids - 2.0)
    assert row[DIFFERENCE_PCT] == pytest.approx(100.0 * (solids - 2.0) / 2.0)
    assert len(table) == 3  # the empty water cell of Slimes is left out
    assert table.iloc[1][DIFFERENCE_PCT] == 0.0  # both 0
    summary = agreement(table, 5.0)
    assert summary["values"] == 3 and summary["streams"] == 2 and summary["worst"] == "slimes: Solids (t/h)"
    assert summary["within_pct"] == pytest.approx(200.0 / 3.0)
    with pytest.raises(ValueError, match="above 0"):
        agreement(table, 0.0)
    with pytest.raises(ValueError, match="not in both tables"):
        compare(ours, theirs, {"slimes": "Tailing"})
    with pytest.raises(ValueError, match="no column that BeneSim gives"):
        compare(ours, pd.DataFrame({"Stream": ["Slimes"], "Pulp (m3/h)": [3.0]}), {"slimes": "Slimes"})


def test_rounded_table_agrees_within_rounding(ours: pd.DataFrame) -> None:
    theirs = rounded(ours)
    assert float(theirs.set_index("Stream").at["fresh feed", "Solids (t/h)"]) == 41.67
    summary = agreement(compare(ours, theirs, match_streams(ours["Stream"], theirs["Stream"])), 0.05)
    assert summary["max_abs_pct"] < 0.05 and summary["within_pct"] == 100.0
