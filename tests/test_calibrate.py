"""Tests for models/calibrate.py: cyclone survey -> partition curve -> Plitt calibration (Prompt 15 C)."""

import math

import numpy as np
import pandas as pd
import pytest

from models.calibrate import (EXAMPLE_10_2_DIMENSIONS, SURVEY_DEMO, Survey, calibrate_plitt, demo_survey,
                              fit_partition, parse_survey_text, read_survey, rosin_rammler_partition,
                              survey_from_table)
from models.cyclone import FIG_10_8, cyclone_plitt
from models.sizes import SizeGrid, read_size_csv
from models.stream import Stream


def noise_free_survey() -> tuple[Survey, tuple[float, float, float], dict]:
    """A survey made with cyclone_plitt: King Example 10.2 on the 15-mesh grid of Prompt 5."""
    meshes, passing = read_size_csv(FIG_10_8)
    grid = SizeGrid((6717.0, *meshes))
    feed = Stream.from_passing(grid, np.r_[100.0, passing], 417.96, 66.9, 3.5)
    under, over, r = cyclone_plitt(feed, 0.38, 0.100, 0.152, 0.076, 1.281, 3.81, 3, 2.0, 1.0, 0.362)
    survey = Survey(grid.meshes, feed.passing, under.passing, over.passing)
    return survey, (feed.percent_solids, under.percent_solids, over.percent_solids), r


def test_demo_csv_reads() -> None:
    lines = SURVEY_DEMO.read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("# Synthetic survey for demonstration: feed = King Fig. 10.8;")
    assert lines[1].startswith("# % solids: feed 66.9, underflow 83.6, overflow 50.4;")
    survey = read_survey()
    assert len(survey.meshes_um) == 15
    assert survey.meshes_um[0] == 6717.0 and survey.overflow[-1] == 28.7


def test_noise_free_calibration() -> None:
    survey, pct, r = noise_free_survey()
    cal = calibrate_plitt(survey, pct, 417.96, 3.5, EXAMPLE_10_2_DIMENSIONS)
    assert cal.kS == pytest.approx(2.0, abs=1e-6)
    assert cal.kD == pytest.approx(1.0, abs=1e-6)
    assert cal.kL == pytest.approx(0.362, abs=1e-6)
    assert cal.fit.alpha == pytest.approx(0.2532, abs=5e-5)
    assert cal.water.rf == pytest.approx(cal.fit.alpha, abs=1e-6)
    assert cal.water.rf == pytest.approx(r["Rf"], abs=1e-9)
    assert cal.fit.d50c_um == pytest.approx(243.7, abs=0.05)
    assert cal.rms_pct < 1e-9


def test_demo_survey() -> None:
    cal = calibrate_plitt(*demo_survey(), EXAMPLE_10_2_DIMENSIONS)
    expected = {"split": (cal.split, 0.61336), "underflow": (cal.underflow_tph, 256.36),
                "largest adjustment": (cal.sizes.largest_adjustment_pct, 0.428),
                "alpha": (cal.fit.alpha, 0.2593), "d50c": (cal.fit.d50c_um, 250.6),
                "lam": (cal.fit.lam, 0.7655), "SI": (cal.fit.si, 0.1283), "Rf": (cal.water.rf, 0.2383),
                "S": (cal.water.s_volume, 0.5997), "kS": (cal.kS, 1.903), "kD": (cal.kD, 1.043),
                "kL": (cal.kL, 0.3566)}
    for name, (value, book) in expected.items():
        assert value == pytest.approx(book, rel=0.005), name
    assert int(cal.sizes.used.sum()) == 12
    assert cal.rms_pct == pytest.approx(0.354, abs=0.01)


def test_demo_balances_close() -> None:
    cal = calibrate_plitt(*demo_survey(), EXAMPLE_10_2_DIMENSIONS)
    f, u, o = (cal.sizes.adjusted[n] for n in ("feed", "underflow", "overflow"))
    assert np.max(np.abs(f - cal.split * u - (1 - cal.split) * o)) < 1e-12
    for values in (f, u, o):
        assert values.sum() == pytest.approx(1.0, abs=1e-12)
    w = cal.water.adjusted
    assert w["feed"] == pytest.approx(cal.split * w["underflow"] + (1 - cal.split) * w["overflow"], abs=1e-12)
    assert cal.sizes.flagged[1]  # c above 1 in the class 4750 to 3350 um (drawn hollow)
    assert len(cal.predicted_underflow.passing) == 15


def test_fit_recovers_its_curve() -> None:
    d = np.geomspace(20.0, 3000.0, 12)
    fit = fit_partition(d, rosin_rammler_partition(d, 0.3, 180.0, 1.4))
    assert (fit.alpha, fit.d50c_um, fit.lam) == pytest.approx((0.3, 180.0, 1.4), rel=1e-8)
    assert fit.si == pytest.approx(math.exp(-1.5725 / 1.4), rel=1e-4)


def test_survey_errors() -> None:
    table = pd.DataFrame({"mesh_um": [1000, 500, 250, 125], "feed": [100, 80, 50, 20],
                          "underflow": [100, 60, 30, 10], "overflow": [100, 98, 85, 40]})
    survey = survey_from_table(table)
    with pytest.raises(ValueError, match="Feed solids"):
        calibrate_plitt(survey, (60, 75, 40), 0.0, 3.5, EXAMPLE_10_2_DIMENSIONS)
    with pytest.raises(ValueError, match="Underflow solids by mass"):
        calibrate_plitt(survey, (60, 0, 40), 100.0, 3.5, EXAMPLE_10_2_DIMENSIONS)
    coarse_feed = survey_from_table(table.assign(feed=[100, 50, 20, 5]))
    with pytest.raises(ValueError, match="outside 0 to 1"):
        calibrate_plitt(coarse_feed, (60, 75, 40), 100.0, 3.5, EXAMPLE_10_2_DIMENSIONS)


def test_parse_pasted_survey() -> None:
    text = "\n".join(["mesh_um\tfeed\tunderflow\toverflow", "1000\t100\t100\t100", "500, 80, 60, 98",
                      "250;50;30;85", "125 20 10 40"])
    table = parse_survey_text(text)
    assert list(table.columns) == ["mesh_um", "feed", "underflow", "overflow"]
    assert table["overflow"].tolist() == [100.0, 98.0, 85.0, 40.0]
    with pytest.raises(ValueError, match="at least 4"):
        parse_survey_text("1000 100 100 100")
