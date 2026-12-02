"""Tests for models/design_study.py (Prompt 26 Stage 4): the design grid of the cyclone battery
must equal kit_assets/p26/design_grid_reference.csv, written by the independent script
kit_assets/p26/p26_reference.py.

Spot values quoted in Prompt 26:
- fixed, 3 cyclones, Du 76 mm, 66.9 %: CL 238.5 %, UF 66.67 % vol, P80 400.4 um, water 176.9 t/h
- fixed, 3, 76, 60 %: CL 434.9 %, P80 357.2 um, water 429.3 t/h, Plitt head needed 23.91 m
- fixed, 6, 85, 62 %: CL 353.6 %, UF 52.13 % vol, P80 394.8 um, meets the default limits
- flow, 6, 85, 62 %: CL 349.0 %, UF 52.85 % vol, P80 392.5 um, head 4.34 m, meets them
- flow, 3, 76, 60 %: UF 88.8 % vol -> fails (error level)
With the default limits exactly 3 of 80 points meet them in each head mode.
"""

from pathlib import Path

import pandas as pd
import pytest

from models import design_study as ds

REL = 1e-3
ROOT = Path(__file__).resolve().parent.parent
# kit_assets/ of the project, or development/kit_assets/ in an unzipped hand-in copy
REFERENCE = next((f / "p26" / "design_grid_reference.csv" for f in (ROOT / "kit_assets", ROOT / "development" /
                  "kit_assets") if f.is_dir()), ROOT / "kit_assets" / "p26" / "design_grid_reference.csv")
# reference column -> run_grid column
MAPPED = {"n_cyclones": ds.N, "Du_mm": ds.DU, "sump_pct_solids": ds.SUMP, "cl_pct": ds.CL,
          "uf_pct_mass": ds.UF_MASS, "uf_pct_vol": ds.UF_VOL, "p80_um": ds.P80, "water_added_tph": ds.WATER,
          "of_pct_mass": ds.OF_MASS, "q_per_cyclone_m3_h": ds.Q, "head_m": ds.HEAD, "plitt_head_m": ds.PLITT_HEAD,
          "passes": ds.PASSES}
MODES = {"fixed": "fixed", "from_flow": "flow"}


@pytest.fixture(scope="module")
def grids() -> dict[str, pd.DataFrame]:
    """The default grid in both head modes (80 points each)."""
    return {mode: ds.run_grid(head_mode=mode) for mode in MODES.values()}


def point(grid: pd.DataFrame, n: int, du_mm: float, sump: float) -> pd.Series:
    """The row of one design point."""
    rows = grid[(grid[ds.N] == n) & (grid[ds.DU].round(3) == du_mm) & (grid[ds.SUMP] == sump)]
    assert len(rows) == 1
    return rows.iloc[0]


def test_grid_equals_the_reference(grids: dict[str, pd.DataFrame]) -> None:
    reference = pd.read_csv(REFERENCE)
    assert len(reference) == 160
    for ref_mode, mode in MODES.items():
        expected = reference[reference["head_mode"] == ref_mode].reset_index(drop=True)
        got = grids[mode]
        assert len(got) == len(expected) == 80
        assert (got[ds.MODE] == mode).all()
        for ref_column, column in MAPPED.items():
            assert got[column].to_numpy() == pytest.approx(expected[ref_column].to_numpy(), rel=REL), column


def test_spot_values_fixed_head(grids: dict[str, pd.DataFrame]) -> None:
    fixed = grids["fixed"]
    base = point(fixed, 3, 76.0, 66.9)
    assert (base[ds.CL], base[ds.UF_VOL], base[ds.P80], base[ds.WATER]) == pytest.approx(
        (238.5, 66.67, 400.4, 176.9), rel=REL)
    dilute = point(fixed, 3, 76.0, 60.0)
    assert (dilute[ds.CL], dilute[ds.P80], dilute[ds.WATER], dilute[ds.PLITT_HEAD]) == pytest.approx(
        (434.9, 357.2, 429.3, 23.91), rel=REL)
    good = point(fixed, 6, 85.0, 62.0)
    assert (good[ds.CL], good[ds.UF_VOL], good[ds.P80]) == pytest.approx((353.6, 52.13, 394.8), rel=REL)
    assert good[ds.MEETS] == ds.YES and good[ds.REASONS] == ""


def test_spot_values_head_from_flow(grids: dict[str, pd.DataFrame]) -> None:
    flow = grids["flow"]
    good = point(flow, 6, 85.0, 62.0)
    assert (good[ds.CL], good[ds.UF_VOL], good[ds.P80], good[ds.HEAD]) == pytest.approx(
        (349.0, 52.85, 392.5, 4.34), rel=REL)
    assert good[ds.MEETS] == ds.YES
    bad = point(flow, 3, 76.0, 60.0)
    assert bad[ds.UF_VOL] == pytest.approx(88.8, rel=REL)
    assert bad[ds.MEETS] == ds.NO and "error level" in bad[ds.REASONS]


def test_three_of_eighty_points_meet_the_default_limits(grids: dict[str, pd.DataFrame]) -> None:
    for grid in grids.values():
        assert (grid[ds.MEETS] == ds.YES).sum() == 3


def test_a_point_without_an_answer_is_a_row_not_a_crash() -> None:
    grid = ds.run_grid(n_values=(3,), du_values_m=(0.050,), sump_values_pct=(66.9,))
    row = grid.iloc[0]
    assert row[ds.MEETS] == ds.NO_RESULT and "lies outside 0 to 1" in row[ds.REASONS]
    assert pd.isna(row[ds.CL])
    short = ds.run_grid(n_values=(3,), du_values_m=(0.076,), sump_values_pct=(66.9,), max_passes=5)
    assert short.iloc[0][ds.MEETS] == ds.NO_RESULT and "did not settle" in short.iloc[0][ds.REASONS]


def test_my_limits_and_progress() -> None:
    calls = []
    grid = ds.run_grid(n_values=(6,), du_values_m=(0.085,), sump_values_pct=(62.0,),
                       limits=ds.DesignLimits(p80_max_um=390.0), progress=lambda done, total: calls.append((done, total)))
    assert grid.iloc[0][ds.MEETS] == ds.NO and "P80 394.8 um above 390 um" in grid.iloc[0][ds.REASONS]
    assert calls == [(1, 1)]
    with pytest.raises(ValueError, match="Head mode"):
        ds.run_grid(head_mode="pressure")
    with pytest.raises(ValueError, match="design limits"):
        ds.DesignLimits(uf_max=0.0)


def test_new_limits_judge_the_grid_again(grids: dict[str, pd.DataFrame]) -> None:
    loose = ds.apply_limits(grids["fixed"], ds.DesignLimits(p80_max_um=500.0, uf_max=0.60, cl_max_pct=1000.0))
    assert (loose[ds.MEETS] == ds.YES).sum() > 3
    assert loose[ds.CL].equals(grids["fixed"][ds.CL])  # no new solving
    same = ds.apply_limits(grids["fixed"], ds.DesignLimits())
    assert same[ds.MEETS].equals(grids["fixed"][ds.MEETS]) and same[ds.REASONS].equals(grids["fixed"][ds.REASONS])


def test_parse_values() -> None:
    assert ds.parse_values("76, 85; 90, 85", "Du (mm)", 5, 1000) == (76.0, 85.0, 90.0)
    assert ds.parse_values("3,4", "Cyclones", 1, 100, whole=True) == (3.0, 4.0)
    with pytest.raises(ValueError, match="at least one number"):
        ds.parse_values(" , ", "Du (mm)", 5, 1000)
    with pytest.raises(ValueError, match="'abc' is not a number"):
        ds.parse_values("76, abc", "Du (mm)", 5, 1000)
    with pytest.raises(ValueError, match="whole numbers from 1 to 100"):
        ds.parse_values("3.5", "Cyclones", 1, 100, whole=True)
