"""Book checks: BeneSim's values compared with King's worked examples.

Each tool registers its checks here. run_all() computes every check and gives it a
status:
- Pass: within tolerance of the expected value and of the book value.
- Differs, explained: within tolerance of the expected value; the book value differs
  and the note explains why.
- Reference: there is no book value; within tolerance of the expected value (a
  reference value computed for this project).
- Fail: anything else, including a calculation error.
Tolerances are relative (0.005 = 0.5 %).
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass

import numpy as np
import pandas as pd

from models.breakage import breakage_matrix
from models.bubbles import EXAMPLE_9_1, EXAMPLE_9_2, EXAMPLE_9_3, bubble_load, rate_constant, rise_velocity
from models.calibrate import EXAMPLE_10_2_DIMENSIONS, Survey, calibrate_plitt
from models.crusher import (CONE_REFERENCE_MESHES_MM, CONE_REFERENCE_PASSING, CONE_REFERENCE_SETTINGS,
                            crusher_cone, jaw_passing)
from models.cyclone import FIG_10_8, cyclone_plitt, d50c_for_density
from models.dense_medium import composite_washability, load_table_10_6, separate, washability_curves
from models.dewatering import DATA_SETS, EXAMPLE_6_2, fit_filter_test, load_example_6_2, max_feed_flux
from models.flotation import Mineral, flotation_bank
from models.froth import REFERENCE as FROTH_REFERENCE
from models.froth import stream_function, transmission, weir_streamlines
from models.flowsheet import fig_10_1
from models.jig import FIG_7_7, binary_profile
from models.liberation import EXAMPLE_3_2, load_table_3_1, mean_from_classes, progeny
from models.magnetic import (DRUM_REFERENCE, EXAMPLE_8_1, EXAMPLE_8_2, drum_particle, example_8_2_parts,
                             magnetic_circuit, wire_force)
from models.massbal import reconcile_flows, two_product
from models.mill import FIG_10_12, ball_mill, bond_energy, morrell_power
from models.screen import TABLE_10_1, screen_karra
from models.settling import (size_for_velocity, sphericity, terminal_velocity,
                             terminal_velocity_nonspherical, volume_diameter)
from models.sizes import TABLE_2_1, SizeGrid, fit_model, read_size_csv
from models.stream import Stream
from models.templates import solve_template, summary
from models.units import FOOT_M, INCH_MM, LB_FT3_KG_M3, SHORT_TON_T

PASS = "Pass"
EXPLAINED = "Differs, explained"
REFERENCE = "Reference"
FAIL = "Fail"
STATUSES: tuple[str, ...] = (PASS, EXPLAINED, REFERENCE, FAIL)

COLUMNS: list[str] = [
    "id", "title", "source", "page", "quantity", "unit", "book_value", "expected", "value",
    "diff_expected", "diff_book", "tolerance", "status", "note", "error",
]


@dataclass(frozen=True)
class Check:
    """One comparison of a BeneSim result with a value from King (2012).

    expected is the value BeneSim must reproduce; book_value is the value printed in the
    book (None when the book prints none); tolerance is relative; compute returns
    BeneSim's value in `unit`.
    """

    id: str
    title: str
    source: str
    page: str
    quantity: str
    unit: str
    book_value: float | None
    expected: float
    tolerance: float
    note: str
    compute: Callable[[], float]


_REGISTRY: dict[str, Check] = {}


def register(check: Check) -> Check:
    """Add a check (a check with the same id is replaced) and return it."""
    if check.tolerance < 0:
        raise ValueError(f"Check {check.id}: tolerance must be 0 or more, got {check.tolerance}.")
    _REGISTRY[check.id] = check
    return check


def registered() -> list[Check]:
    """Return the registered checks in the order they were added."""
    return list(_REGISTRY.values())


def rel_diff(value: float, reference: float) -> float:
    """Relative difference |value - reference| / |reference| (absolute when reference is 0)."""
    gap = abs(value - reference)
    return gap / abs(reference) if reference != 0 else gap


def status_of(check: Check, value: float) -> str:
    """Return the status of `check` for BeneSim's `value` (see the module docstring)."""
    if rel_diff(value, check.expected) > check.tolerance:
        return FAIL
    if check.book_value is None:
        return REFERENCE
    if rel_diff(value, check.book_value) <= check.tolerance:
        return PASS
    return EXPLAINED if check.note.strip() else FAIL


def _evaluate(check: Check) -> dict[str, object]:
    """Compute one check and describe the result as a table row."""
    row: dict[str, object] = {name: getattr(check, name) for name in COLUMNS if hasattr(check, name)}
    try:
        value = float(check.compute())
    except Exception as exc:  # a broken model must show as Fail, not stop the whole table
        return {**row, "value": None, "status": FAIL, "error": f"{type(exc).__name__}: {exc}"}
    book = check.book_value
    return {**row, "value": value, "diff_expected": rel_diff(value, check.expected),
            "diff_book": None if book is None else rel_diff(value, book),
            "status": status_of(check, value), "error": ""}


def run_all(checks: Iterable[Check] | None = None) -> pd.DataFrame:
    """Compute every check (default: all registered) and return one row per check."""
    rows = [_evaluate(c) for c in (registered() if checks is None else checks)]
    return pd.DataFrame(rows, columns=COLUMNS)


def status_counts(results: pd.DataFrame) -> dict[str, int]:
    """Count the checks in each status, in the order Pass, Differs explained, Reference, Fail."""
    counts = results["status"].value_counts() if len(results) else pd.Series(dtype=int)
    return {status: int(counts.get(status, 0)) for status in STATUSES}


# ---- Registered book checks, one block per tool -------------------------------------


def _rosin_rammler_d632_table_2_1() -> float:
    """Rosin-Rammler D632 fitted to King Table 2.1, in mm."""
    return fit_model(*read_size_csv(TABLE_2_1), "rosin_rammler").params["D632"] / 1000.0


register(Check(
    id="T-2.1", title="Rosin-Rammler fit of a sieve analysis", source="King Table 2.1", page="",
    quantity="Rosin-Rammler D632", unit="mm", book_value=None, expected=1.074, tolerance=0.005,
    note="The book prints the data only; the expected value was computed for this project.",
    compute=_rosin_rammler_d632_table_2_1,
))


# Liberation, King Sec. 3.1 and 3.4 (Prompt 18).


def _example_3_1_mean() -> float:
    """Mean grade of King Table 3.1 from the class midpoints (King Eq. 3.12)."""
    return mean_from_classes(load_table_3_1()["fraction"].to_numpy())


def _example_3_2_upper_grade() -> float:
    """Upper Andrews-Mika boundary gu at 53 um for the parent of King Example 3.2 (Eq. 3.35-3.36)."""
    return progeny(53.0, **EXAMPLE_3_2, as_in_example=True).gu


register(Check(
    id="EX-3.1", title="Mean grade of a liberation distribution", source="King Example 3.1, Table 3.1",
    page="", quantity="Mean grade from the class midpoints (Eq. 3.12)", unit="", book_value=0.285,
    expected=0.285, tolerance=0.005,
    note="Simpson's rule on the cumulative distribution (Eq. 3.13) gives 0.281; the true mean of the "
         "distribution is 0.275, which gives fractional liberations of 0.364 (mineral) and 0.276 (gangue).",
    compute=_example_3_1_mean,
))
register(Check(
    id="EX-3.2", title="Andrews-Mika boundary of a progeny size", source="King Example 3.2", page="",
    quantity="Upper grade gu at 53 um (parent 3394 um, grade 0.504, Dlib 200 um)", unit="", book_value=1.158,
    expected=1.158, tolerance=0.005,
    note="The book prints delta = 0.243, although delta0 = 2.0 and (200/3394)^0.5 give 0.485; gu and gl are the "
         "same with either value, as the (dp1/dp)^0.2 form is the larger one. The book's a = g1*gam and "
         "b = (1 - g1)*gam (as_in_example) are used here; BeneSim's default a = chi1*gam, b = (1 - chi1)*gam "
         "keeps the mean progeny grade equal to the parent grade (the same when g1 = 0.5).",
    compute=_example_3_2_upper_grade,
))


# Jig stratification, King Sec. 7.3 (Prompt 20).


def _fig_7_7_top() -> float:
    """Volume fraction of the heavy component at the top of the two-component bed of King
    Fig. 7.7 (Eq. 7.32-7.34)."""
    e = FIG_7_7
    return binary_profile(1.0, e["alpha"], *e["densities"], e["cf"][0])


register(Check(
    id="RG-13.1", title="Jig: two-component stratification", source="Prompt 20, King Fig. 7.7, Eq. 7.32-7.34",
    page="", quantity="Volume fraction C1 of the heavy component at the top of the bed (h = 1)", unit="-",
    book_value=None, expected=0.0805, tolerance=0.005,
    note="King Fig. 7.7 values: 3300 and 2670 kg/m3, heavy Cf 0.8, alpha 0.02 m3/kg; a = 12.6 and R = 25948, "
         "so C1(0) = 0.99996 and C1(0.5) = 0.9794. The many-component iteration gives the same profile.",
    compute=_fig_7_7_top,
))


# Magnetic separation, King Ch. 8 (Prompt 19).


def _example_8_1_force() -> float:
    """Force in N on the 100 um sphere of King Example 8.1 near a saturated wire (Eq. 8.26-8.28)."""
    e = EXAMPLE_8_1
    return wire_force(e["d_m"], e["kappa"], e["a_m"], e["Hs"], e["H0"], e["r_m"], e["phi_rad"]).force


def _example_8_2_ampere_turns() -> float:
    """Ampere-turns of the magnetic circuit of King Example 8.2 (Eq. 8.30-8.34)."""
    e = EXAMPLE_8_2
    parts = example_8_2_parts(e["gap_m"], e["width_m"], e["depth_m"], e["path_m"], e["mu_r"])
    return magnetic_circuit(e["B_T"], e["width_m"] * e["depth_m"], parts, e["turns"]).ampere_turns


def _drum_reference_angle() -> float:
    """Detachment angle in degrees of a particle with 2 % magnetite by volume on the drum
    reference case at 45 rev/min (King Eq. 8.29, 8.42 and 8.47)."""
    return drum_particle(0.02, **{k: v for k, v in DRUM_REFERENCE.items() if k != "speed_rpm"},
                         speed_rpm=45.0).angle_deg


register(Check(
    id="EX-8.1", title="Magnetic force near a saturated wire", source="King Example 8.1", page="",
    quantity="Force on a 100 um sphere (kappa 1.36e-3) at r = 1.05 mm, phi = 0", unit="N", book_value=1.49e-11,
    expected=1.49e-11, tolerance=0.005,
    note="dH2/dr = -3.327e10 A2/m3, Vm = 3.559e-16 m3 and fm = 4.18e4 N/m3, so F = Vm fm = 1.49e-11 N.",
    compute=_example_8_1_force,
))
register(Check(
    id="EX-8.2", title="Ampere-turns of a magnetic circuit", source="King Example 8.2", page="",
    quantity="Ampere-turns for 1.2 T in a 2 mm air gap (core 5 cm x 4 cm, iron path 0.598 m, mu_r 300)",
    unit="A", book_value=3813.0, expected=3813.0, tolerance=0.005,
    note="Flux 2.40e-3 Wb; the gap needs 1,910 and the iron 1,903 ampere-turns; 800 turns need 4.77 A.",
    compute=_example_8_2_ampere_turns,
))
register(Check(
    id="RG-12.1", title="Drum separator: detachment angle", source="Prompt 19, King Eq. 8.42-8.47", page="",
    quantity="Detachment angle of a particle with 2 % magnetite by volume at 45 rev/min", unit="deg",
    book_value=None, expected=14.83, tolerance=0.005,
    note="Reference case of Prompt 19 (assumed values): R 0.3 m, phi0 0.2 rad, H0 8e4 A/m, magnetite kappa 3.0 "
         "and 5180 kg/m3 in gangue of 2650 kg/m3; fm = 8.422e5 N/m3, Vm/vp = 0.02941 and the critical speed "
         "52.80 rev/min. With phi_T 20 degrees the particle goes to the tailing.",
    compute=_drum_reference_angle,
))


# Settling velocity, King Sec. 4.5: glass (2820 kg/m3) in a fluid of 982 kg/m3 and
# 0.0013 Pa s. The models work in SI; the checks show mm/s and um.
_GLASS, _RHO_F, _MU = 2820.0, 982.0, 0.0013


def _example_4_1(method: str, as_printed: bool = False) -> float:
    """Terminal velocity of the 0.1 mm glass sphere of King Example 4.1, in mm/s."""
    return terminal_velocity(1e-4, _GLASS, _RHO_F, _MU, method, as_printed)["vT"] * 1e3


def _example_4_2() -> float:
    """Size of the glass sphere that settles at 7.4 mm/s (King Example 4.2), in um."""
    return size_for_velocity(7.4e-3, _GLASS, _RHO_F, _MU, "eq494")["dp"] * 1e6


def _example_4_4() -> float:
    """Terminal velocity of the 0.1 mm glass cube of King Example 4.4, in mm/s."""
    vp, ap = 1e-12, 6e-8
    de, psi = volume_diameter(vp), sphericity(vp, ap)
    return terminal_velocity_nonspherical(de, psi, _GLASS, _RHO_F, _MU)["vT"] * 1e3


_ARCHIMEDES_NOTE = (
    "BeneSim uses the Archimedes number Ar = 0.75*Phi1 in Karamanev's Eq. 4.93. The book "
    "prints Phi1 in its place; as printed the equation does not reduce to Stokes' law "
    "(CD*Rep tends to 20.8, not 24) and gives velocities up to 15 % too high, so the "
    "book's 7.89 mm/s is higher.")

register(Check(
    id="EX-4.1", title="Terminal velocity, Karamanev as printed", source="King Example 4.1",
    page="", quantity="Terminal velocity of a 0.1 mm glass sphere", unit="mm/s",
    book_value=7.89, expected=7.89, tolerance=0.005,
    note="Uses Eq. 4.93 as the book prints it (Phi1 in place of Ar), only to reproduce the "
         "book; BeneSim's default form is check EX-4.1b.",
    compute=lambda: _example_4_1("karamanev", as_printed=True),
))
register(Check(
    id="EX-4.1b", title="Terminal velocity, Karamanev with the Archimedes number",
    source="King Example 4.1", page="", quantity="Terminal velocity of a 0.1 mm glass sphere",
    unit="mm/s", book_value=7.89, expected=6.96, tolerance=0.005, note=_ARCHIMEDES_NOTE,
    compute=lambda: _example_4_1("karamanev"),
))
register(Check(
    id="EX-4.2", title="Size from terminal velocity (route 2)", source="King Example 4.2",
    page="", quantity="Size of a glass sphere settling at 7.4 mm/s", unit="um",
    book_value=104.0, expected=103.5, tolerance=0.005,
    note="Route 2: Phi2 = VT*^3, CD from Eq. 4.94, Rep = CD*Phi2. Concha-Almendra "
         "(Eq. 4.109) gives 104.0 um.",
    compute=_example_4_2,
))
register(Check(
    id="EX-4.3", title="Terminal velocity, Stokes' law", source="King Example 4.3", page="",
    quantity="Terminal velocity of a 0.1 mm glass sphere", unit="mm/s", book_value=7.71,
    expected=7.71, tolerance=0.005,
    note="Stokes' law, Eq. 4.113; Rep = 0.582 is below 1, so the law applies.",
    compute=lambda: _example_4_1("stokes"),
))
register(Check(
    id="EX-4.4", title="Terminal velocity of a cube, Concha-Barrientos", source="King Example 4.4",
    page="", quantity="Terminal velocity of a glass cube of side 0.1 mm", unit="mm/s",
    book_value=8.57, expected=8.69, tolerance=0.005,
    note="The book prints 8.57e-3 m/s, which does not follow from its own VT* of 0.273 "
         "(that gives 8.70e-3 m/s). BeneSim gets VT* = 0.272 and 8.69e-3 m/s.",
    compute=_example_4_4,
))


# Vibrating screen, King Sec. 4.2 (Karra model): King Example 10.1.


def _example_10_1_oversize() -> float:
    """Oversize of the screen of King Example 10.1 (simulator width 0.8 ft), in short t/h."""
    meshes, passing = read_size_csv(TABLE_10_1, "feed")
    feed = Stream.from_passing(SizeGrid(tuple(meshes)), passing, 99.4 * SHORT_TON_T, 100.0, 2.65)
    oversize, _, _ = screen_karra(feed, 1.25 * INCH_MM, 0.5 * INCH_MM, 20.0, 16 * FOOT_M,
                                  0.8 * FOOT_M, 110 * LB_FT3_KG_M3)
    return oversize.solids_tph / SHORT_TON_T


register(Check(
    id="EX-10.1", title="Vibrating screen, Karra model", source="King Example 10.1", page="",
    quantity="Oversize of a dry woven-wire screen fed 99.4 short t/h", unit="short t/h",
    book_value=31.3, expected=31.2, tolerance=0.01,
    note="Fig. 10.5 (the simulator form) gives the width as 0.8 ft, the text 0.88 ft; 0.8 ft "
         "reproduces the book (oversize 31.3, undersize 68.1 short t/h, AUF 1.58). With "
         "0.88 ft the oversize is 30.6 short t/h and the AUF 1.44.",
    compute=_example_10_1_oversize,
))


# Hydrocyclone, King Sec. 4.6: King Examples 4.5 and 10.2.


def _example_10_2_underflow() -> float:
    """Underflow solids of the three Plitt cyclones of King Example 10.2, in t/h (ore
    density 3,500 kg/m3 assumed)."""
    meshes, passing = read_size_csv(FIG_10_8)
    feed = Stream.from_passing(SizeGrid((6717.0, *meshes)), np.r_[100.0, passing], 417.96, 66.9, 3.5)
    underflow, _, _ = cyclone_plitt(feed, 0.38, 0.100, 0.152, 0.076, 1.281, 3.81, 3, 2.0, 1.0, 0.362)
    return underflow.solids_tph


register(Check(
    id="EX-4.5", title="Cut size for another particle density", source="King Example 4.5",
    page="", quantity="d50c of magnetite (5,010 kg/m3) from quartz (2,670 kg/m3, 16.5 um)",
    unit="um", book_value=10.65, expected=10.65, tolerance=0.005,
    note="Eq. 4.145 with m = 0.5 (Stokes regime): d50c = 16.5*(1670/4010)^0.5.",
    compute=lambda: d50c_for_density(16.5, 2670.0, 5010.0, 0.5),
))
register(Check(
    id="EX-10.2", title="Hydrocyclone battery, Plitt model", source="King Example 10.2", page="",
    quantity="Underflow solids of three cyclones fed 417.96 t/h", unit="t/h",
    book_value=254.8, expected=258.5, tolerance=0.01,
    note="The book does not give the ore density; BeneSim assumes 3,500 kg/m3, which sets the "
         "solids volume fraction (0.366) and through it S, d50c and the water split. The book "
         "(Fig. 10.7) gives 254.8 t/h at 82.9 % solids; BeneSim 258.5 t/h at 83.2 %, within 3 %.",
    compute=_example_10_2_underflow,
))


# Crushers and the breakage function, King Sec. 5.3 and 5.5-5.6: King Example 5.2 and the
# reference cases of Prompt 6.


def _example_5_2() -> float:
    """b of progeny class 7.5 to 5.6 mm from parent class 13.4 to 9.5 mm (King Example 5.2)."""
    grid = SizeGrid((13400.0, 9500.0, 7500.0, 5600.0))
    return float(breakage_matrix(grid, 0.3, 0.45, 3.2)[2, 0])


def _cone_reference_p80() -> float:
    """P80 in mm of the cone crusher reference case (Prompt 6)."""
    grid = SizeGrid(tuple(1000.0 * m for m in CONE_REFERENCE_MESHES_MM))
    feed = Stream.from_passing(grid, CONE_REFERENCE_PASSING, 100.0, 100.0, 2.65)
    _, results = crusher_cone(feed, **CONE_REFERENCE_SETTINGS)
    return results["P80"]


register(Check(
    id="EX-5.2", title="Breakage matrix, power-law breakage function", source="King Example 5.2",
    page="", quantity="b of progeny 7.5 to 5.6 mm from parent 13.4 to 9.5 mm", unit="",
    book_value=0.1459, expected=0.1458, tolerance=0.005,
    note="Eq. 5.11 with K = 0.3, n1 = 0.45, n2 = 3.2 and the parent at the representative size "
         "sqrt(13.4 x 9.5) mm: b = B(7.5) - B(5.6) = 0.14583.",
    compute=_example_5_2,
))
register(Check(
    id="RG-5.1", title="Jaw crusher product, King model", source="King Eq. 5.35-5.39", page="",
    quantity="Product passing the OSS of 100 mm, PT = 0.90", unit="%", book_value=None,
    expected=90.10, tolerance=0.001,
    note="Reference value computed for this project: KU = 0.5719, so P(OSS) = 1 - "
         "exp(-(1/KU)^1.5) = 90.10 %, close to PT as King intends.",
    compute=lambda: 100.0 * float(jaw_passing(100.0, 100.0, 0.90)),
))
register(Check(
    id="RG-5.2", title="Cone crusher, classification-and-breakage model",
    source="King Eq. 5.46-5.53", page="", quantity="P80 of the cone reference case (CSS 12 mm)",
    unit="mm", book_value=None, expected=11.5, tolerance=0.01,
    note="Reference value computed for this project: feed of 10 root-2 classes from 64 mm "
         "(F80 43.8 mm), alpha1 0.6, alpha2 2.0, n 2, K 0.3, n1 0.5, n2 2.5; reduction ratio 3.81.",
    compute=_cone_reference_p80,
))


# Grinding mill, King Sec. 5.7: the mill of King Table 10.3 and Fig. 10.12, and Bond's law.


def _table_10_3_net_power() -> float:
    """Net power in kW of the ball mill of King Table 10.3 by the Morrell model (speed and
    slurry assumed: 70 % of critical, phi_v 0.45, ore 3,500 and balls 7,800 kg/m3)."""
    return morrell_power(3.51, 4.11, 0.35, 0.35, 0.70, phi_v=0.45, rho_S=3500.0,
                         rho_b=7800.0)["net_kw"]


register(Check(
    id="T-10.3", title="Ball mill net power, Morrell model", source="King Table 10.3", page="",
    quantity="Net power of the ball mill (Dm 3.51 m, L 4.11 m, Jt = Jb = 35 %)", unit="kW",
    book_value=616.0, expected=657.5, tolerance=0.005,
    note="King Table 10.3 gives 560 kW and Fig. 10.12 gives 616 kW net, but the book does not "
         "give the mill speed or slurry values, so these are assumed: 70 % of critical speed, "
         "E 0.4, U 1, phi_v 0.45, ore 3,500 kg/m3, balls 7,800 kg/m3, overflow discharge.",
    compute=_table_10_3_net_power,
))
def _ball_mill_p80() -> float:
    """P80 in um of the ball mill of King Fig. 10.12 (616 kW, one mixer) fed 254.8 t/h of the
    Fig. 10.8 feed (100 % passing 6717 um)."""
    meshes, passing = read_size_csv(FIG_10_8)
    feed = Stream.from_passing(SizeGrid((6717.0, *meshes)), np.r_[100.0, passing], 254.8, 66.9, 3.5)
    settings = dict(FIG_10_12)
    _, results = ball_mill(feed, settings.pop("net_power_kw"), **settings)
    return results["P80"]


register(Check(
    id="RG-6.1", title="Ball-mill product, perfectly mixed mill", source="King Example 10.3",
    page="", quantity="P80 of the Fig. 10.12 mill (616 kW, 254.8 t/h, one mixer)", unit="um",
    book_value=None, expected=386.7, tolerance=0.01,
    note="Reference value computed for this project. The model comes from King's pages "
         "202-252, which are missing from our PDF (UNCONFIRMED): a perfectly mixed mill with "
         "Herbst-Fuerstenau rates, S1E 0.6 t/kWh, zeta1 0.8, zeta2 -0.312, K 0.72, n1 0.748, "
         "n2 3.7. F80 557.7 um.",
    compute=_ball_mill_p80,
))
register(Check(
    id="RG-6.2", title="Bond's law", source="King Eq. 5.29-5.34", page="",
    quantity="Specific energy, Wi 12 kWh/t, F80 10,000 um to P80 100 um", unit="kWh/t",
    book_value=None, expected=10.8, tolerance=0.005,
    note="Reference value computed for this project: W = 10 x 12 x (1/sqrt(100) - 1/sqrt(10000)) "
         "= 10.8 kWh/t, 1,080 kW at 100 t/h.",
    compute=lambda: bond_energy(12.0, 10000.0, 100.0),
))


# Flowsheets, King Sec. 10.3: the structure of King Fig. 10.1.


def _fig_10_1_tears() -> float:
    """Number of tear streams the engine finds for the structure of King Fig. 10.1."""
    feed = Stream.from_passing(SizeGrid((1000.0, 500.0)), [100.0, 50.0], 100.0, 60.0, 2.7)
    return float(len(fig_10_1(feed).structure().tears))


register(Check(
    id="FIG-10.1", title="Tear streams of a plant with recycles", source="King Fig. 10.1", page="",
    quantity="Smallest number of tear streams that cut every loop", unit="", book_value=2.0,
    expected=2.0, tolerance=0.0,
    note="King tears streams 3 and 5; BeneSim tears the mill product and the rougher feed (the "
         "mixed feed of the rougher, which lies on both rougher loops). With splitters for the "
         "units and 100 t/h of fresh feed, the rougher feed is 129.870 t/h.",
    compute=_fig_10_1_tears,
))


def _circulating_load(key: str) -> float:
    """Circulating load in % of template `key` with its default settings."""
    return summary(key, solve_template(key))["circulating_load_pct"]


register(Check(
    id="RG-7.1", title="Grinding circuit (Geco)", source="King Examples 10.2-10.4", page="",
    quantity="Circulating load, cyclone underflow over fresh feed", unit="%", book_value=None,
    expected=238.4, tolerance=0.01,
    note="Reference value computed for this project: 163.2 t/h of an assumed fresh feed, the "
         "three Plitt cyclones of Example 10.2 (ore 3,500 kg/m3) and the ball mill of Fig. 10.12 "
         "(616 kW, one mixer). King Example 10.4 reports about 160 t/h of overflow and 294.5 t/h "
         "of underflow for the real plant, which also has a rod mill and an untabulated feed.",
    compute=lambda: _circulating_load("grinding"),
))
register(Check(
    id="RG-7.2", title="Crushing circuit (screen and cone crusher)", source="King Sec. 10.3", page="",
    quantity="Circulating load, screen oversize over fresh feed", unit="%", book_value=None,
    expected=89.4, tolerance=0.01,
    note="Reference value computed for this project: 150 t/h of the cone crusher test feed on a "
         "Karra screen (16 mm aperture, 2.4 m x 6.0 m) closed with the cone crusher of Prompt 6.",
    compute=lambda: _circulating_load("crushing"),
))
register(Check(
    id="RG-7.3", title="Rougher-scavenger-cleaner flotation circuit", source="King Sec. 9.8 and 10.3", page="",
    quantity="Cu recovery to the cleaner concentrate", unit="%", book_value=None,
    expected=89.98, tolerance=0.002,
    note="Reference value computed for this project; the rate constants are illustrative, not from the book. "
         "The feed of RG-9.1 (100 t/h at 30 % solids) with the cleaner tailing and scavenger concentrate goes "
         "to a rougher of 4 cells; cleaner 3 cells, scavenger 4 cells, all of 20 m3 with concentrates at 35 % "
         "solids. The final concentrate is 8.429 t/h at 11.09 % Cu.",
    compute=lambda: summary("flotation_circuit", solve_template("flotation_circuit"))["recovery_pct"],
))


# Dense-medium separation, King Sec. 2.7 and 7.2: the coal of King Table 10.6.


def _table_10_6_floats_140() -> float:
    """Cumulative floats yield in % at 1.40 of the Table 10.6 composite (4.64 % ash)."""
    coal = load_table_10_6()
    composite = composite_washability(coal.sizes["weight_pct"], coal.washability)
    return float(washability_curves(composite, coal.densities["ash_pct"])["floats_yield"].iloc[2])


def _dense_medium_yield() -> float:
    """Clean-coal yield in % of the Table 10.6 coal cut at 1.50 (Ic 0.02, form 3)."""
    coal = load_table_10_6()
    return separate(coal.washability, coal.sizes["weight_pct"], coal.rep_sizes_mm,
                    coal.densities["sg_rep"], coal.densities["ash_pct"], 1.50, 0.02, 3)["floats_yield"]


register(Check(
    id="T-10.6", title="Washability of a coal", source="King Table 10.6", page="",
    quantity="Cumulative floats yield at 1.40 of the composite coal", unit="%", book_value=None,
    expected=78.04, tolerance=0.001,
    note="Reference value computed for this project from the book data: the size-by-size table "
         "10.6c weighted by the size fractions of 10.6a gives 78.04 % floats at 1.40, at 4.64 % ash "
         "(whole coal 13.58 % ash).",
    compute=_table_10_6_floats_140,
))
register(Check(
    id="RG-8.1", title="Dense-medium separation of coal", source="King Sec. 7.2, Table 7.1", page="",
    quantity="Clean-coal yield, cut 1.50, Ic 0.02, form 3 (logistic)", unit="%", book_value=None,
    expected=83.04, tolerance=0.001,
    note="Reference value computed for this project: the Table 10.6 coal with no short circuits "
         "gives 83.04 % clean coal at 5.53 % ash, reject ash 52.98 % and an organic efficiency of "
         "99.54 %; a perfect cut at 1.50 gives 83.43 % at 5.53 %.",
    compute=_dense_medium_yield,
))


# Flotation, King Sec. 9.8: the reference bank of Prompt 10 (illustrative rate constants).
REFERENCE_MINERALS: tuple[Mineral, ...] = (
    Mineral("chalcopyrite", 0.03, 4.2, 34.63, ((0.70, 1.5), (0.20, 0.3), (0.10, 0.0))),
    Mineral("gangue", 0.97, 2.65, 0.0, ((0.06, 0.15), (0.94, 0.0))),
)


def _flotation_recovery() -> float:
    """Cu recovery in % of the reference bank: 100 t/h at 30 % solids, 6 cells of 20 m3."""
    return flotation_bank(100.0, 30.0, REFERENCE_MINERALS, 6, 20.0, 1.0, 35.0)["metal_recovery_pct"]


register(Check(
    id="RG-9.1", title="Bank of flotation cells", source="King Sec. 9.8, Eq. 9.122-9.131", page="",
    quantity="Cu recovery of the reference bank (6 cells of 20 m3)", unit="%", book_value=None,
    expected=89.90, tolerance=0.001,
    note="Reference value computed for this project; the rate constants are illustrative, not from "
         "the book. 100 t/h at 30 % solids (3 % chalcopyrite, 34.63 % Cu) in 6 cells of 20 m3 with "
         "gamma 1 and a concentrate at 35 % solids gives 89.90 % Cu recovery in a concentrate of "
         "11.28 % Cu.",
    compute=_flotation_recovery,
))


# Bubbles in flotation, King Sec. 9.2-9.5 (Prompt 21): Examples 9.1-9.3.


def _example_9_1_ub(d_be: float) -> float:
    """Rise velocity in m/s of a clean bubble of diameter d_be (m) in the butanol solution of King
    Example 9.1 (Eq. 9.50-9.59)."""
    return rise_velocity(d_be, **EXAMPLE_9_1).ub


def _example_9_2_ub() -> float:
    """Rise velocity in m/s of the 0.5 mm bubble of King Example 9.2 carrying 5 galena cubes."""
    e = EXAMPLE_9_2
    load = bubble_load(e["n_particles"], e["size_m"], e["rho_particle"], e["d_be"], e["shape"])
    return rise_velocity(e["d_be"], **EXAMPLE_9_1, load=load).ub


def _example_9_3_ea() -> float:
    """Attachment efficiency EA of the galena of King Example 9.3 (Eq. 9.8-9.44)."""
    e = EXAMPLE_9_3
    return rate_constant(e["dp"], e["db"], e["ub"], e["vt"], e["gv"], e["tau_b"], e["mean"],
                         e["variance"]).attachment.ea


register(Check(
    id="EX-9.1a", title="Rise velocity of a 0.5 mm bubble", source="King Example 9.1, Eq. 9.50-9.59", page="",
    quantity="Rise velocity Ub of a clean 0.5 mm bubble in a butanol solution", unit="m/s", book_value=0.056,
    expected=0.0565, tolerance=0.01,
    note="Butanol solution: surface tension 0.052 N/m, 999.1 kg/m3, 0.001 Pa s; Phi 1632, CD 2.049 and the "
         "ratio Dbe/Dbh iterated to 1e-10 (0.9991). The book prints 2 figures.",
    compute=lambda: _example_9_1_ub(0.5e-3),
))

register(Check(
    id="EX-9.1b", title="Rise velocity of a 2 mm bubble", source="King Example 9.1, Eq. 9.50-9.59", page="",
    quantity="Rise velocity Ub of a clean 2 mm bubble in a butanol solution", unit="m/s", book_value=0.132,
    expected=0.124, tolerance=0.005,
    note="CD 0.98 (Phi above 1.14e4). Ub and the ratio Dbe/Dbh depend on each other; iterated to 1e-10 the "
         "ratio is 0.760 and Ub 0.124 m/s. The book stops after one step at a ratio of 0.81 and prints "
         "0.132 m/s (0.136 m/s measured).",
    compute=lambda: _example_9_1_ub(2e-3),
))

register(Check(
    id="EX-9.2", title="Rise velocity of a loaded bubble", source="King Example 9.2, Eq. 9.55-9.59", page="",
    quantity="Rise velocity Ub of a 0.5 mm bubble carrying 5 galena cubes of 100 um", unit="m/s",
    book_value=0.016, expected=0.0298, tolerance=0.005,
    note="Load 573.0 kg/m3 (5 cubes of 100 um at 7500 kg/m3), Phi 696 and CD 3.14. The book prints CD 11.21, "
         "which is Eq. 9.58 without its factor 0.28, and so Ub 0.016 m/s.",
    compute=_example_9_2_ub,
))

register(Check(
    id="EX-9.3", title="Attachment efficiency of galena", source="King Example 9.3, Eq. 9.8-9.44", page="",
    quantity="Attachment efficiency EA of 100 um galena on a 0.5 mm bubble", unit="-", book_value=0.636,
    expected=0.651, tolerance=0.03,
    note="Ub 0.016 m/s (the book's value), vT 0.022 m/s, induction times with mean 0.1 s and variance 0.09 s2: "
         "EC 0.0946, ts_max 0.0285 s, never-attaching fraction 0.2827 (book 0.283) and K 0.657 1/s (book "
         "0.642). EA is integrated numerically; the book's 0.636 is within 3 %.",
    compute=_example_9_3_ea,
))


# Froth transmission, King Sec. 9.7 (Prompt 21): the froth reference case.


def _froth_reference_gamma() -> float:
    """Froth transmission gamma of the Prompt 21 reference froth with R'B 0.2 and sigma 0
    (King Eq. 9.66-9.71, 9.87-9.90 and the first term of 9.108)."""
    r = FROTH_REFERENCE
    return transmission(weir_streamlines(stream_function(r["height"], r["weir"], r["alpha"])), 0.2, 0.0)


register(Check(
    id="RG-14.1", title="Froth transmission", source="Prompt 21, King Sec. 9.7, Eq. 9.66-9.108", page="",
    quantity="Froth transmission gamma with R'B 0.2 and sigma 0", unit="-", book_value=None, expected=0.6388,
    tolerance=0.01,
    note="Reference value computed for this project (assumed froth: H' 0.6, Wh' 0.3, alpha 0.3): the stream "
         "function by finite differences, the weir streamlines (tau' 0.199 to 0.888) traced with solve_ivp; "
         "gamma = 1 - alpha = 0.700 without film breakage.",
    compute=_froth_reference_gamma,
))


# Thickening and filtration, King Sec. 6.1-6.3: the gold ore of Fig. 6.5 and Example 6.2.


def _gold_ore_fmax() -> float:
    """Maximum feed flux in kg/(m2 s) of the flocculated gold ore (numerical tangent at CI)."""
    return max_feed_flux(DATA_SETS["gold_ore"].model)[1]


def _example_6_2_fit(name: str) -> float:
    """One constant of the Example 6.2 filter test fit."""
    data = load_example_6_2()
    return getattr(fit_filter_test(data["time_s"], data["volume_m3"], **EXAMPLE_6_2), name)


register(Check(
    id="RG-10.1", title="Thickener: maximum feed flux", source="King Sec. 6.2, Fig. 6.5", page="",
    quantity="Maximum feed flux fmax of the flocculated gold ore", unit="kg/(m2 s)", book_value=None,
    expected=0.09455, tolerance=0.001,
    note="Reference value computed for this project: Richardson-Zaki settling (vTF 0.778 mm/s, rF "
         "0.973e-3 m3/kg, n 4.65) gives CI 363.8 kg/m3 and fmax 0.09455 kg/(m2 s) = 8.169 t/(m2 day), "
         "by the closed form (Eq. 6.22-6.25) and by the numerical tangent (Eq. 6.21) alike.",
    compute=_gold_ore_fmax,
))
register(Check(
    id="EX-6.2a", title="Filter test: straight line of t/V against V", source="King Example 6.2", page="",
    quantity="Slope of t/V against V", unit="s/m6", book_value=2.54e4, expected=26109, tolerance=0.03,
    note="A least-squares line through the 12 points (the 11th volume read as 0.22, not the misprinted "
         "0.28) gives slope 26109 s/m6 and intercept 17030 s/m3; the book reads 2.54e4 and 17160 from "
         "its graph (2.8 % and 0.8 % apart, within 3 %).",
    compute=lambda: _example_6_2_fit("slope"),
))
register(Check(
    id="EX-6.2b", title="Filter test: specific cake resistance", source="King Example 6.2", page="",
    quantity="Specific cake resistance alpha", unit="m/kg", book_value=1.02e11, expected=1.671e10,
    tolerance=0.005,
    note="BeneSim uses k1 = 2 Ac^2 x slope (Eq. 6.57) with Ac = 0.16 m2: k1 1336.8 and alpha 1.671e10 m/kg "
         "(Rm 4.087e11 1/m). The book computes k1 = 8.13e3 and alpha = 1.02e11 by multiplying the slope "
         "by the area instead of the area squared.",
    compute=lambda: _example_6_2_fit("alpha"),
))


# Mass balancing and calibration (Prompt 15): least-squares reconciliation, the two-product
# formula and the Plitt calibration from a survey (King Sec. 10.2).
GRINDING_SURVEY_TPH = (160.0, 395.0, 560.0, 380.0, 166.0)  # fresh feed, mill discharge, cyclone feed, U, O
GRINDING_NODES = ((1, 1, -1, 0, 0), (0, 0, 1, -1, -1), (0, -1, 0, 1, 0))  # sump, cyclone, mill


def _grinding_reconciled_feed() -> float:
    """Reconciled fresh feed in t/h of the grinding-circuit survey (sigma 2 % of each flow)."""
    x = np.array(GRINDING_SURVEY_TPH)
    return float(reconcile_flows(x, 0.02 * x, GRINDING_NODES).reconciled[0])


def _noise_free_factors() -> float:
    """Largest relative error of kS, kD and kL from the noise-free Example 10.2 survey
    (kS 2.0, kD 1.0, kL 0.362), plus 1, so that the expected value is 1."""
    meshes, passing = read_size_csv(FIG_10_8)
    grid = SizeGrid((6717.0, *meshes))
    feed = Stream.from_passing(grid, np.r_[100.0, passing], 417.96, 66.9, 3.5)
    under, over, _ = cyclone_plitt(feed, 0.38, 0.100, 0.152, 0.076, 1.281, 3.81, 3, 2.0, 1.0, 0.362)
    survey = Survey(grid.meshes, feed.passing, under.passing, over.passing)
    cal = calibrate_plitt(survey, (feed.percent_solids, under.percent_solids, over.percent_solids), 417.96, 3.5,
                          EXAMPLE_10_2_DIMENSIONS)
    return 1.0 + max(abs(cal.kS / 2.0 - 1.0), abs(cal.kD - 1.0), abs(cal.kL / 0.362 - 1.0))


register(Check(
    id="MB-1", title="Flow reconciliation of a grinding circuit", source="Prompt 15 A (least squares)", page="",
    quantity="Reconciled fresh feed", unit="t/h", book_value=None, expected=163.217, tolerance=0.0001,
    note="Reference value computed for this project: measured 160.0, 395.0, 560.0, 380.0 and 166.0 t/h "
         "(fresh feed, mill discharge, cyclone feed, underflow, overflow) with sigma 2 % of each, nodes sump, "
         "cyclone and mill, reconcile to 163.217, 389.057, 552.274, 389.057 and 163.217 t/h; J 4.175 is below "
         "the 95 % value 7.8147.",
    compute=_grinding_reconciled_feed,
))
register(Check(
    id="MB-2", title="Two-product formula", source="Prompt 15 B", page="",
    quantity="Cu recovery from f 1.039, c 11.28, t 0.1144 % Cu", unit="%", book_value=None, expected=89.90,
    tolerance=0.0005,
    note="Reference value computed for this project; same as the Prompt 10 bank (RG-9.1): C/F 0.082808 "
         "(8.280 t/h of concentrate from 100 t/h) and enrichment ratio 10.857.",
    compute=lambda: 100.0 * two_product(1.039, 11.28, 0.1144).recovery,
))
register(Check(
    id="CAL-1", title="Plitt calibration from a noise-free survey", source="Prompt 15 C, King Example 10.2",
    page="", quantity="1 + largest relative error of kS, kD and kL", unit="", book_value=None, expected=1.0,
    tolerance=1e-6,
    note="Reference value computed for this project: a survey made with cyclone_plitt (King Example 10.2 on "
         "the 15-mesh grid, ore 3,500 kg/m3 assumed, kS 2.0, kD 1.0, kL 0.362) is calibrated back to kS 2.0, "
         "kD 1.0 and kL 0.362 within 1e-6, with alpha = Rf = 0.2532 and d50c 243.7 um.",
    compute=_noise_free_factors,
))


# Sensitivity studio: goal seek on Bond's law (Prompt 17).


def _bond_goal_seek() -> float:
    """P80 in um at which Bond's law (King Eq. 5.29-5.34) gives 10.8 kWh/t for Wi 12 kWh/t and
    F80 10,000 um, found by models/sensitivity.goal_seek between 50 and 500 um."""
    from models.sensitivity import goal_seek  # here, as the targets read data from this module
    from models.sensitivity_targets import target

    bond = target("tool:bond")
    return goal_seek(bond.run, bond.base, "P80", 50.0, 500.0, bond.metric("energy"), 10.8, 1e-9)


register(Check(
    id="SENS-1", title="Goal seek on Bond's law", source="Prompt 17, King Eq. 5.29-5.34", page="",
    quantity="P80 that needs 10.8 kWh/t (Wi 12 kWh/t, F80 10,000 um)", unit="um", book_value=None,
    expected=100.0, tolerance=1e-6,
    note="Reference value computed for this project: 10 x 12 x (1/sqrt(100) - 1/sqrt(10,000)) = 10.8 kWh/t, so "
         "Brent's method between 50 and 500 um finds P80 = 100.0 um.",
    compute=_bond_goal_seek,
))
