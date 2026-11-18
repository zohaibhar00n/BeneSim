"""Grinding mills, King (2012) Sec. 5.7: mill speed and power (Eq. 5.61-5.75), and the
energy laws with Bond's law (Eq. 5.29-5.34).

Lengths in m, densities in kg/m3 (as the Morrell model uses them), power in kW, flows in
t/h and particle sizes in um. phi_c is the mill speed as a fraction of the critical
speed; Jt and Jb are fractions of the mill volume.
"""

import math
from collections.abc import Callable
from functools import cache

import numpy as np
import pandas as pd

from models.sizes import DATA_DIR, ArrayLike
from models.units import SHORT_TON_T

FIG_5_24 = DATA_DIR / "fig_5_24_loading_factor.csv"
MILL_TYPES: tuple[str, ...] = ("dry grate", "wet grate", "wet overflow")  # King Fig. 5.24
MORRELL_K: dict[str, float] = {"overflow": 7.98, "grate": 9.10}  # net power constant K
JT_RANGE = (0.05, 0.5)
PHI_C_RANGE = (0.4, 1.0)
WATER_KG_M3 = 1000.0


def _positive(value: float, name: str) -> float:
    """`value` as a float; ValueError unless it is a number above 0."""
    if not (math.isfinite(value) and value > 0):
        raise ValueError(f"{name} must be above 0; got {value}.")
    return float(value)


def _fraction(value: float, name: str, low: float = 0.0, high: float = 1.0) -> float:
    """`value` as a float; ValueError unless it lies between `low` and `high`."""
    if not (math.isfinite(value) and low <= value <= high):
        raise ValueError(f"{name} must lie between {low:g} and {high:g}; got {value}.")
    return float(value)


def _speed(phi_c: float) -> float:
    """phi_c as a float; ValueError outside 0.4 to 1.0."""
    return _fraction(phi_c, "Mill speed phi_c (fraction of the critical speed)", *PHI_C_RANGE)


def _charge(Jt: float, Jb: float) -> tuple[float, float]:
    """(Jt, Jb) as floats; ValueError unless 0.05 <= Jt <= 0.5 and 0 <= Jb <= Jt."""
    Jt = _fraction(Jt, "Charge filling Jt (fraction of the mill volume)", *JT_RANGE)
    Jb = _fraction(Jb, "Ball filling Jb (fraction of the mill volume)")
    if Jb > Jt:
        raise ValueError(f"Ball filling Jb ({Jb:g}) cannot be larger than the whole charge Jt ({Jt:g}).")
    return Jt, Jb


def _centre_length(L: float, Lc: float | None) -> float:
    """Centre-line length Lc in m (L for flat ends); ValueError when shorter than L."""
    if Lc is None:
        return L
    if not (math.isfinite(Lc) and Lc >= L):
        raise ValueError(f"Centre-line length Lc must be at least the belly length L ({L:g} m); got {Lc}.")
    return float(Lc)


# ---- Part A: mill speed and power --------------------------------------------------


def critical_speed(Dm: float) -> float:
    """Critical speed of a mill in rev/min, King (2012) Eq. 5.61: Nc = 42.3/sqrt(Dm).

    Dm: mill diameter inside the liners in m, above 0.
    """
    return 42.3 / math.sqrt(_positive(Dm, "Mill diameter Dm (m)"))


@cache
def _fig_5_24() -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """King Fig. 5.24 from data/: mill type -> (load in %, Kl), sorted by load."""
    table = pd.read_csv(FIG_5_24, comment="#").sort_values("load_pct")
    return {name: (group["load_pct"].to_numpy(float), group["kl"].to_numpy(float))
            for name, group in table.groupby("mill_type")}


def loading_factor(load_pct: float, mill_type: str) -> float:
    """Loading factor Kl (dimensionless) from King (2012) Fig. 5.24, by linear interpolation.

    load_pct: mill loading, % of the mill volume filled by the charge; mill_type: "dry
    grate", "wet grate" or "wet overflow". ValueError outside the figure's loading range.
    """
    curves = _fig_5_24()
    if mill_type not in curves:
        raise ValueError(f"Unknown mill type '{mill_type}'; use one of {', '.join(MILL_TYPES)}.")
    loads, kl = curves[mill_type]
    if not (math.isfinite(load_pct) and loads[0] <= load_pct <= loads[-1]):
        raise ValueError(f"King Fig. 5.24 gives Kl for a {mill_type} mill from {loads[0]:g} to "
                         f"{loads[-1]:g} % loading; got {load_pct:g} %.")
    return float(np.interp(load_pct, loads, kl))


def simple_power(Dm: float, L: float, phi_c: float, load_pct: float, mill_type: str) -> float:
    """Mill power in kW by the simple model, King (2012) Eq. 5.65: P = 2.00*phi_c*Dm^2.5*L*Kl.

    Dm: mill diameter in m; L: mill length in m; phi_c: speed as a fraction of the
    critical speed, 0.4 to 1.0; load_pct and mill_type give Kl (loading_factor, Fig. 5.24).
    """
    Dm, L = _positive(Dm, "Mill diameter Dm (m)"), _positive(L, "Mill length L (m)")
    return 2.00 * _speed(phi_c) * Dm**2.5 * L * loading_factor(load_pct, mill_type)


def mill_volume(Dm: float, L: float, Lc: float | None = None, Dt: float = 0.0) -> float:
    """Mill volume in m3 inside the liners, a cylinder with two conical ends (cone
    frusta), King (2012) Eq. 5.69:
    Vm = (pi/4)*Dm^2*L*(1 + ((Lc - L)/(3*L))*(1 - (Dt/Dm)^3)/(1 - Dt/Dm)).

    The book's Eq. 5.69 prints a factor 2 where the geometry of two cone frusta gives 1/3;
    BeneSim uses 1/3, and writes (1 - r^3)/(1 - r) as 1 + r + r^2 (the same value).
    Dm: diameter in m; L: belly length in m; Lc: centre-line length in m, at least L
    (None or L for flat ends); Dt: trunnion diameter in m, 0 or more and below Dm (not
    used with flat ends).
    """
    Dm, L = _positive(Dm, "Mill diameter Dm (m)"), _positive(L, "Belly length L (m)")
    Lc = _centre_length(L, Lc)
    if not (math.isfinite(Dt) and 0 <= Dt < Dm):
        raise ValueError(f"Trunnion diameter Dt must be 0 m or more and smaller than Dm ({Dm:g} m); got {Dt}.")
    r = Dt / Dm
    return math.pi / 4.0 * Dm**2 * L * (1.0 + (Lc - L) / (3.0 * L) * (1.0 + r + r**2))


def charge_volumes(Vm: float, Jt: float, Jb: float, E: float = 0.4,
                   U: float = 1.0) -> tuple[float, float, float]:
    """Volumes of balls VB, slurry VS and rock media VMed in m3, King (2012) Eq. 5.70:
    VB = Jb*(1 - E)*Vm, VS = Jt*U*E*Vm, VMed = (Jt - Jb)*(1 - E)*Vm.

    Vm: mill volume in m3; Jt, Jb: fractions of the mill volume filled by the whole
    charge and by balls (Jt 0.05 to 0.5, Jb up to Jt); E: charge voidage, between 0 and 1
    (default 0.4); U: fraction of the voids filled with slurry, 0 to 1 (default 1.0).
    """
    Vm = _positive(Vm, "Mill volume Vm (m3)")
    Jt, Jb = _charge(Jt, Jb)
    if not (math.isfinite(E) and 0 < E < 1):
        raise ValueError(f"Charge voidage E must lie between 0 and 1; got {E}.")
    U = _fraction(U, "Fraction of the voids filled with slurry U")
    return Jb * (1.0 - E) * Vm, Jt * U * E * Vm, (Jt - Jb) * (1.0 - E) * Vm


def charge_density(Jt: float, Jb: float, phi_v: float, rho_S: float, rho_b: float,
                   rho_m: float | None = None, E: float = 0.4, U: float = 1.0) -> float:
    """Density of the charge in kg/m3, King (2012) Eq. 5.71:
    rho_c = (VB*rho_b + VMed*rho_m + VS*(1 - phi_v)*1000 + VS*phi_v*rho_S)/(Jt*Vm),
    with VB, VS and VMed from Eq. 5.70 (charge_volumes; Vm cancels out).

    Jt, Jb, E, U: as in charge_volumes; phi_v: volume fraction of solids in the slurry,
    0 to 1; rho_S: ore density, rho_b: ball density, rho_m: rock media density (default
    the ore density), all in kg/m3 and above 0. Water is 1000 kg/m3.
    """
    VB, VS, VMed = charge_volumes(1.0, Jt, Jb, E, U)
    phi_v = _fraction(phi_v, "Volume fraction of solids in the slurry phi_v")
    rho_S = _positive(rho_S, "Ore density rho_S (kg/m3)")
    rho_b = _positive(rho_b, "Ball density rho_b (kg/m3)")
    rho_m = rho_S if rho_m is None else _positive(rho_m, "Rock media density rho_m (kg/m3)")
    mass = VB * rho_b + VMed * rho_m + VS * (1.0 - phi_v) * WATER_KG_M3 + VS * phi_v * rho_S
    return mass / Jt


def effective_length(L: float, Lc: float | None, Jt: float) -> float:
    """Effective length of the mill in m, King (2012) Eq. 5.72:
    Le = L*(1 + 2.28*Jt*(1 - Jt)*Ld/L), with Ld = (Lc - L)/2 the mean length of the
    conical ends.

    L: belly length in m; Lc: centre-line length in m (None or L for flat ends); Jt:
    fraction of the mill volume filled by the charge, 0.05 to 0.5.
    """
    L = _positive(L, "Belly length L (m)")
    Ld = (_centre_length(L, Lc) - L) / 2.0
    Jt = _fraction(Jt, "Charge filling Jt (fraction of the mill volume)", *JT_RANGE)
    return L * (1.0 + 2.28 * Jt * (1.0 - Jt) * Ld / L)


def charge_alpha(Jt: float, phi_c: float) -> tuple[float, float]:
    """(omega, alpha) of the Morrell net power, King (2012) Eq. 5.66-5.75 (Morrell model):
    omega = 2*(2.986*phi_c - 2.213*phi_c^2 - 0.4927), alpha = Jt*(omega - Jt)/omega^2.

    Jt: fraction of the mill volume filled by the charge, 0.05 to 0.5; phi_c: speed as a
    fraction of the critical speed, 0.4 to 1.0. Both results are dimensionless.
    """
    Jt = _fraction(Jt, "Charge filling Jt (fraction of the mill volume)", *JT_RANGE)
    phi_c = _speed(phi_c)
    omega = 2.0 * (2.986 * phi_c - 2.213 * phi_c**2 - 0.4927)
    return omega, Jt * (omega - Jt) / omega**2


def speed_factor(Jt: float, phi_c: float) -> tuple[float, float]:
    """(phi_max, delta) of the Morrell net power, King (2012) Eq. 5.74-5.75:
    delta = phi_c*(1 - (1 - phi_max)*exp(-19.42*(phi_max - phi_c))), phi_max = 0.954 - 0.135*Jt.

    Jt: fraction of the mill volume filled by the charge, 0.05 to 0.5; phi_c: speed as a
    fraction of the critical speed, 0.4 to 1.0. Both results are dimensionless.
    """
    Jt = _fraction(Jt, "Charge filling Jt (fraction of the mill volume)", *JT_RANGE)
    phi_c = _speed(phi_c)
    phi_max = 0.954 - 0.135 * Jt
    return phi_max, phi_c * (1.0 - (1.0 - phi_max) * math.exp(-19.42 * (phi_max - phi_c)))


def no_load_power(Dm: float, L: float, Lc: float | None, phi_c: float) -> float:
    """No-load power in kW, King (2012) Eq. 5.66-5.75 (Morrell model):
    no-load = 1.68*Dm^2.05*(phi_c*(0.667*Ld + L))^0.82, Ld = (Lc - L)/2.

    Dm: mill diameter in m; L: belly length in m; Lc: centre-line length in m (None or L
    for flat ends); phi_c: speed as a fraction of the critical speed, 0.4 to 1.0.
    """
    Dm, L = _positive(Dm, "Mill diameter Dm (m)"), _positive(L, "Belly length L (m)")
    Ld = (_centre_length(L, Lc) - L) / 2.0
    return 1.68 * Dm**2.05 * (_speed(phi_c) * (0.667 * Ld + L)) ** 0.82


def morrell_power(Dm: float, L: float, Jt: float, Jb: float, phi_c: float, *, phi_v: float,
                  rho_S: float, rho_b: float, rho_m: float | None = None, Lc: float | None = None,
                  Dt: float = 0.0, E: float = 0.4, U: float = 1.0,
                  discharge: str = "overflow") -> dict[str, float]:
    """Gross mill power by the Morrell model, King (2012) Eq. 5.66-5.75 (Eq. 5.73 is not
    used): gross = no-load + net, net = K*Dm^2.5*Le*rho_c*alpha*delta (W; K 7.98 for an
    overflow mill, 9.10 for grate discharge).

    Dm: mill diameter in m; L: belly length in m; Lc: centre-line length in m (None for
    flat ends); Dt: trunnion diameter in m; Jt, Jb, E, U, phi_v, rho_S, rho_b, rho_m (kg/m3)
    as in charge_volumes and charge_density; phi_c: speed as a fraction of the critical
    speed, 0.4 to 1.0; discharge: "overflow" or "grate".

    Returns Nc and N (rev/min), Vm, VB, VS, VMed (m3), rho_c (kg/m3), Ld, Le (m), omega,
    alpha, phi_max, delta, K, and net_kw, no_load_kw, gross_kw (kW).
    """
    if discharge not in MORRELL_K:
        raise ValueError(f"Unknown discharge '{discharge}'; use one of {', '.join(MORRELL_K)}.")
    Vm = mill_volume(Dm, L, Lc, Dt)
    VB, VS, VMed = charge_volumes(Vm, Jt, Jb, E, U)
    rho_c = charge_density(Jt, Jb, phi_v, rho_S, rho_b, rho_m, E, U)
    Le = effective_length(L, Lc, Jt)
    omega, alpha = charge_alpha(Jt, phi_c)
    phi_max, delta = speed_factor(Jt, phi_c)
    if not delta > 0:
        raise ValueError(f"At {100 * phi_c:.4g} % of the critical speed and a filling of {100 * Jt:.4g} % "
                         "the charge gives no net power in the Morrell model: lower the speed.")
    K = MORRELL_K[discharge]
    net = K * Dm**2.5 * Le * rho_c * alpha * delta / 1000.0
    no_load = no_load_power(Dm, L, Lc, phi_c)
    Nc = critical_speed(Dm)
    return {"Nc": Nc, "N": phi_c * Nc, "Vm": Vm, "VB": VB, "VS": VS, "VMed": VMed, "rho_c": rho_c,
            "Ld": (_centre_length(L, Lc) - L) / 2.0, "Le": Le, "omega": omega, "alpha": alpha,
            "phi_max": phi_max, "delta": delta, "K": K, "net_kw": net, "no_load_kw": no_load,
            "gross_kw": net + no_load}


# ---- Part C: energy laws and Bond ----------------------------------------------------


def _sizes(d_in: float, d_out: float | ArrayLike, names: tuple[str, str]) -> np.ndarray:
    """d_out as an array; ValueError unless 0 < d_out < d_in."""
    _positive(d_in, names[0])
    out = np.asarray(d_out, dtype=float)
    if not np.all(np.isfinite(out)) or np.any(out <= 0) or np.any(out >= d_in):
        raise ValueError(f"{names[1]} must be above 0 and smaller than {names[0]} ({d_in:g}).")
    return out


_LAW_NAMES = ("Feed size d_in", "Product size d_out")


def kick_law(K: float, d_in: float, d_out: float | ArrayLike) -> float | np.ndarray:
    """Kick's law, King (2012) Eq. 5.29-5.34: E = K*ln(d_in/d_out).

    K: constant (energy per unit mass, kWh/t in BeneSim); d_in, d_out: feed and product
    size, same unit, 0 < d_out < d_in. Returns E in the unit of K.
    """
    return K * np.log(d_in / _sizes(d_in, d_out, _LAW_NAMES))


def bond_law(K: float, d_in: float, d_out: float | ArrayLike) -> float | np.ndarray:
    """Bond's law, King (2012) Eq. 5.29-5.34: E = 2*K*(1/sqrt(d_out) - 1/sqrt(d_in)).

    K: constant (kWh/t times the square root of the size unit); d_in, d_out: feed and
    product size, same unit, 0 < d_out < d_in. Returns E in kWh/t.
    """
    return 2.0 * K * (1.0 / np.sqrt(_sizes(d_in, d_out, _LAW_NAMES)) - 1.0 / math.sqrt(d_in))


def rittinger_law(K: float, d_in: float, d_out: float | ArrayLike) -> float | np.ndarray:
    """Rittinger's law, King (2012) Eq. 5.29-5.34: E = K*(1/d_out - 1/d_in).

    K: constant (kWh/t times the size unit); d_in, d_out: feed and product size, same
    unit, 0 < d_out < d_in. Returns E in kWh/t.
    """
    return K * (1.0 / _sizes(d_in, d_out, _LAW_NAMES) - 1.0 / d_in)


ENERGY_LAWS: dict[str, Callable[[float, float, float | ArrayLike], float | np.ndarray]] = {
    "Kick": kick_law, "Bond": bond_law, "Rittinger": rittinger_law}


def law_constants(d_in: float, d_out: float, energy: float) -> dict[str, float]:
    """The constant K of each energy law (ENERGY_LAWS) that gives `energy` (kWh/t) for a
    size reduction from d_in to d_out (King Eq. 5.29-5.34 are linear in K), so that the
    three laws meet at that point."""
    return {name: energy / float(law(1.0, d_in, d_out)) for name, law in ENERGY_LAWS.items()}


def bond_energy(Wi: float, F80: float, P80: float, multiplier: float = 1.0) -> float:
    """Specific energy in kWh/t by Bond's law, King (2012) Eq. 5.29-5.34:
    W = multiplier*10*Wi*(1/sqrt(P80) - 1/sqrt(F80)).

    Wi: Bond work index in kWh per tonne, above 0 (on the same tonne basis as the
    tonnage; work_index_metric converts a work index per short ton); F80, P80: sizes in
    um that 80 % of the feed and of the product pass, P80 < F80; multiplier: one optional
    efficiency multiplier, above 0 (default 1.0).
    """
    Wi = _positive(Wi, "Work index Wi (kWh/t)")
    multiplier = _positive(multiplier, "Efficiency multiplier")
    if not (math.isfinite(P80) and math.isfinite(F80) and 0 < P80 < F80):
        raise ValueError(f"P80 must be above 0 and smaller than F80 ({F80:g} um); got {P80:g} um.")
    return multiplier * 10.0 * Wi * (1.0 / math.sqrt(P80) - 1.0 / math.sqrt(F80))


def bond_power(Wi: float, F80: float, P80: float, tph: float, multiplier: float = 1.0) -> float:
    """Power in kW by Bond's law, King (2012) Eq. 5.29-5.34: power = W*tonnage, with W from
    bond_energy (kWh/t). tph: solids rate in t/h, above 0; the other arguments as in
    bond_energy."""
    return bond_energy(Wi, F80, P80, multiplier) * _positive(tph, "Tonnage (t/h)")


def operating_work_index(power_kw: float, tph: float, f80: float, p80: float) -> float:
    """The work index in kWh/t that Bond's law (King Eq. 5.29-5.34) gives back from a mill's
    power: Wi = (power/tph)/(10*(1/sqrt(P80) - 1/sqrt(F80))).

    power_kw: power in kW, above 0; tph: solids rate in t/h, above 0; f80, p80: sizes in
    um, p80 < f80.
    """
    energy = _positive(power_kw, "Power (kW)") / _positive(tph, "Tonnage (t/h)")
    return energy / bond_energy(1.0, f80, p80)


def work_index_metric(wi_short_ton: float) -> float:
    """A Bond work index in kWh per short ton as kWh per metric tonne: x 1.102
    (1 t = 1/0.90718474 short ton). wi_short_ton above 0."""
    return _positive(wi_short_ton, "Work index Wi (kWh/short ton)") / SHORT_TON_T
