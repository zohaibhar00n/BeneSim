"""Flotation: batch tests, perfectly mixed cells and banks (King Sec. 9.8), with the values of
Prompt 10."""

import numpy as np
import pytest

from models.checks import registered, run_all
from models.flotation import (Mineral, batch_recovery, cell_recovery, check_minerals, fit_batch,
                              flotation_bank, flotation_cell, size_factor)

TIMES = np.array([0.5, 1.0, 2.0, 4.0, 8.0, 16.0])  # min
PRINTED_R = np.array([0.29671, 0.49560, 0.71829, 0.86331, 0.89850, 0.90000])
CHALCOPYRITE = Mineral("chalcopyrite", 0.03, 4.2, 34.63, ((0.70, 1.5), (0.20, 0.3), (0.10, 0.0)))
GANGUE = Mineral("gangue", 0.97, 2.65, 0.0, ((0.06, 0.15), (0.94, 0.0)))
MINERALS = [CHALCOPYRITE, GANGUE]


@pytest.fixture(scope="module")
def bank() -> dict:
    """The reference bank: 100 t/h at 30 % solids, 6 cells of 20 m3, gamma 1, 35 % solids."""
    return flotation_bank(100.0, 30.0, MINERALS, 6, 20.0, 1.0, 35.0, "tailing")


def test_batch_data_made_with_rinf_and_k() -> None:
    assert batch_recovery(TIMES, 0.9, 0.8) == pytest.approx(PRINTED_R, abs=5e-6)


def test_fit_batch_returns_rinf_and_k() -> None:
    fit = fit_batch(TIMES, batch_recovery(TIMES, 0.9, 0.8))
    assert fit.r_inf == pytest.approx(0.9, abs=1e-6) and fit.k == pytest.approx(0.8, abs=1e-6)
    assert fit.rmse < 1e-9 and fit.r2 == pytest.approx(1.0)


def test_fit_batch_of_the_printed_five_decimals() -> None:
    fit = fit_batch(TIMES, PRINTED_R)  # the rounding to 5 decimals moves the fit by about 1e-5
    assert fit.r_inf == pytest.approx(0.9, abs=1e-5) and fit.k == pytest.approx(0.8, abs=1e-5)
    assert 0 < fit.r_inf <= 1 and fit.k > 0


def test_fit_batch_rejects_bad_data() -> None:
    with pytest.raises(ValueError, match="at least 3"):
        fit_batch([1.0, 2.0], [0.2, 0.3])
    with pytest.raises(ValueError, match="between 0 and 100"):
        fit_batch(TIMES, PRINTED_R * 1.2)
    with pytest.raises(ValueError, match="above 0 min"):
        fit_batch(TIMES - 1.0, PRINTED_R)


def test_one_cell_with_tau_fixed() -> None:
    tau = 4.0
    feed = [100.0 * m.feed_fraction * m.fractions for m in MINERALS]
    cell = flotation_cell(feed, 233.3, MINERALS, 20.0, tau_min=tau)
    for m, f, c in zip(MINERALS, feed, cell["conc"]):
        expected = sum(fr * k * tau / (1.0 + k * tau) for fr, k in m.classes)
        assert c.sum() / f.sum() == pytest.approx(expected, rel=1e-12)
    assert cell["tau"] == tau
    assert cell_recovery([1.5], tau) == pytest.approx([6.0 / 7.0])


def test_reference_bank_residence_times(bank: dict) -> None:
    assert bank["tau_min"] == pytest.approx([4.602, 4.673, 4.711, 4.732, 4.745, 4.752], rel=1e-3)
    assert list(bank["cells"]["tau_min"]) == pytest.approx(bank["tau_min"])


def test_reference_bank_concentrate(bank: dict) -> None:
    assert bank["conc_solids_tph"] == pytest.approx(8.280, rel=1e-3)
    conc = dict(zip(bank["minerals"]["mineral"], bank["minerals"]["conc_tph"]))
    assert conc["chalcopyrite"] == pytest.approx(2.697, rel=1e-3)
    assert conc["gangue"] == pytest.approx(5.583, rel=1e-3)
    assert bank["conc_water_tph"] == pytest.approx(15.38, rel=1e-3)


def test_reference_bank_recovery_and_grades(bank: dict) -> None:
    assert bank["metal_recovery_pct"] == pytest.approx(89.90, rel=1e-3)
    recovery = dict(zip(bank["minerals"]["mineral"], bank["minerals"]["recovery_pct"]))
    assert recovery["chalcopyrite"] == pytest.approx(89.90, rel=1e-3)
    assert recovery["gangue"] == pytest.approx(5.756, rel=1e-3)
    assert bank["conc_grade_pct"] == pytest.approx(11.28, rel=1e-3)
    assert bank["tail_grade_pct"] == pytest.approx(0.1144, rel=1e-3)
    assert bank["feed_grade_pct"] == pytest.approx(1.039, rel=1e-3)
    assert bank["mass_pull_pct"] == pytest.approx(8.280, rel=1e-3)


def test_cumulative_values_along_the_bank(bank: dict) -> None:
    cells = bank["cells"]
    assert np.all(np.diff(cells["cum_recovery_pct"]) > 0) and np.all(np.diff(cells["cum_grade_pct"]) < 0)
    assert cells["cum_recovery_pct"].iloc[-1] == pytest.approx(bank["metal_recovery_pct"])
    assert cells["cum_grade_pct"].iloc[-1] == pytest.approx(bank["conc_grade_pct"])
    assert cells["conc_solids_tph"].sum() == pytest.approx(bank["conc_solids_tph"])


@pytest.mark.parametrize(("n", "recovery"), [(1, 86.28), (2, 89.13), (4, 89.78), (8, 89.94), (12, 89.97)])
def test_same_total_volume(n: int, recovery: float) -> None:
    r = flotation_bank(100.0, 30.0, MINERALS, n, 120.0 / n, 1.0, 35.0)
    assert r["metal_recovery_pct"] == pytest.approx(recovery, rel=1e-3)
    assert r["metal_recovery_pct"] < 90.0  # plug flow


def test_size_factor() -> None:
    phi = size_factor([10.0, 14.97, 20.0, 40.0, 60.0, 92.0], 14.97, 92.0)
    assert phi == pytest.approx([0.7757, 0.9337, 0.8374, 0.4100, 0.1886, 0.0], rel=1e-3, abs=1e-4)
    assert size_factor([100.0, 200.0], 14.97, 92.0) == pytest.approx([0.0, 0.0])
    with pytest.raises(ValueError, match="fastest flotation"):
        size_factor([10.0], 100.0, 92.0)


def test_solids_and_water_balance(bank: dict) -> None:
    assert bank["solids_balance_error"] < 1e-9 and bank["water_balance_error"] < 1e-9
    cells = bank["cells"]
    solids = cells["feed_solids_tph"] - cells["conc_solids_tph"] - cells["tail_solids_tph"]
    assert np.abs(solids).max() < 1e-9
    assert bank["feed_water_tph"] == pytest.approx(700.0 / 3.0)
    water_in = np.r_[bank["feed_water_tph"], cells["tail_water_tph"].iloc[:-1]]
    assert np.abs(water_in - cells["conc_water_tph"] - cells["tail_water_tph"]).max() < 1e-9


def test_residence_from_the_feed_flow() -> None:
    r = flotation_bank(100.0, 30.0, MINERALS, 1, 20.0, residence="feed")
    flow = (3.0 / 4.2 + 97.0 / 2.65 + 700.0 / 3.0) / 60.0  # m3/min
    assert r["tau_min"][0] == pytest.approx(20.0 / flow)


def test_froth_transmission_lowers_recovery(bank: dict) -> None:
    r = flotation_bank(100.0, 30.0, MINERALS, 6, 20.0, gamma=0.5)
    assert r["metal_recovery_pct"] < bank["metal_recovery_pct"]


def test_fractions_that_do_not_add_to_1() -> None:
    with pytest.raises(ValueError, match="add to 1"):
        Mineral("chalcopyrite", 0.03, 4.2, 34.63, ((0.70, 1.5), (0.20, 0.3)))
    with pytest.raises(ValueError, match="add to 100"):
        check_minerals([CHALCOPYRITE, Mineral("gangue", 0.90, 2.65, 0.0, ((1.0, 0.0),))])


def test_bad_bank_inputs() -> None:
    with pytest.raises(ValueError, match="too wet|more water"):
        flotation_bank(100.0, 30.0, MINERALS, 6, 20.0, conc_solids_pct=1.0)
    with pytest.raises(ValueError, match="number of cells"):
        flotation_bank(100.0, 30.0, MINERALS, 0, 20.0)
    with pytest.raises(ValueError, match="gamma"):
        flotation_bank(100.0, 30.0, MINERALS, 6, 20.0, gamma=1.5)
    with pytest.raises(ValueError, match="density"):
        Mineral("x", 1.0, 0.0, 0.0, ((1.0, 0.0),))


def test_check_rg_9_1() -> None:
    check = next(c for c in registered() if c.id == "RG-9.1")
    assert check.expected == 89.90 and check.book_value is None
    assert run_all([check])["status"].iloc[0] == "Reference"
