"""Magnetic separation, King (2012) Ch. 8: the magnetic force on a particle, the field near a
saturated wire (Example 8.1), a magnetic circuit (Example 8.2), the drum separator of Hopstock
(Eq. 8.37-8.50) and the WHIMS recovery of Dobby and Finch (Eq. 8.51-8.53).

Every function works in SI units: m, m3, kg/m3, A/m, T, N and rad/s, unless its docstring
says otherwise (drum speed in rev/min, angles in degrees).
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from models.liberation import liberated_feed, load_table_3_1
from models.stream import ParticleType, Stream

ArrayLike = Sequence[float] | np.ndarray

MU0 = 4.0 * math.pi * 1e-7  # permeability of free space (H/m)
G = 9.81  # acceleration of gravity (m/s2)
N_SPHERE = 0.333  # demagnetization factor of a sphere
PRODUCTS: tuple[str, ...] = ("magnetics", "middlings", "tailing")

# King Example 8.1: a 100 um sphere near a saturated wire.
EXAMPLE_8_1: dict[str, float] = {"d_m": 100e-6, "kappa": 1.36e-3, "a_m": 1e-3, "Hs": 2e3, "H0": 3e3,
                                 "r_m": 1.05e-3, "phi_rad": 0.0}
# King Example 8.2: 1.2 T in a 2 mm air gap, core 5 cm x 4 cm, path 60 cm, mu_r 300, 800 turns.
EXAMPLE_8_2: dict[str, float] = {"B_T": 1.2, "gap_m": 0.002, "width_m": 0.05, "depth_m": 0.04, "path_m": 0.60,
                                 "mu_r": 300.0, "turns": 800}
# Prompt 19 drum reference case (assumed values): magnetite in gangue.
DRUM_REFERENCE: dict[str, float] = {"R_m": 0.3, "phi0_rad": 0.2, "H0_A_m": 8e4, "kappa_mineral": 3.0,
                                    "rho_mineral": 5180.0, "rho_gangue": 2650.0, "speed_rpm": 45.0,
                                    "phi_T_deg": 20.0}
# The WHIMS of Dobby and Finch (King Sec. 8.4).
DOBBY_FINCH: dict[str, float] = {"beta": 1.8, "B": 0.383, "M50": 2.63e-2}
WHIMS_LOW, WHIMS_HIGH, WHIMS_SPAN = 0.05, 0.95, 0.45


def _positive(value: float, name: str) -> None:
    """ValueError unless `value` is a finite number above 0."""
    if not (math.isfinite(value) and value > 0):
        raise ValueError(f"{name} must be above 0; got {value}.")


def _not_negative(value: float, name: str) -> None:
    """ValueError unless `value` is a finite number of 0 or more."""
    if not (math.isfinite(value) and value >= 0):
        raise ValueError(f"{name} must be 0 or more; got {value}.")


# ---- the force on a particle ---------------------------------------------------------------


def volume_susceptibility(density_kg_m3: float, chi: float) -> float:
    """Volume susceptibility kappa = rho_p chi, King (2012) Eq. 8.25.

    density_kg_m3: particle density (kg/m3); chi: mass susceptibility (m3/kg). Returns kappa (-).
    """
    _positive(density_kg_m3, "Particle density (kg/m3)")
    _not_negative(chi, "Mass susceptibility chi (m3/kg)")
    return density_kg_m3 * chi


def sphere_volume(d_m: float) -> float:
    """Volume (m3) of a sphere of diameter d_m (m)."""
    _positive(d_m, "Particle diameter (m)")
    return math.pi * d_m**3 / 6.0


def magnetic_volume(vp_m3: float, kappa: float, n: float = N_SPHERE) -> float:
    """Magnetic volume Vm = 0.5 vp kappa/(1 + kappa N), King (2012) Eq. 8.26.

    vp_m3: particle volume (m3); kappa: volume susceptibility (-); n: demagnetization factor
    (-), 0.333 for a sphere. Returns Vm in m3.
    """
    _not_negative(vp_m3, "Particle volume (m3)")
    _not_negative(kappa, "Volume susceptibility kappa")
    _not_negative(n, "Demagnetization factor N")
    return 0.5 * vp_m3 * kappa / (1.0 + kappa * n)


def composite_magnetic_volume(vp_m3: float, fractions: ArrayLike, kappas: ArrayLike, n: float = N_SPHERE) -> float:
    """Magnetic volume of a composite particle, King (2012) Eq. 8.29: component i adds
    0.5 v_i vp kappa_i/(1 + N kappa_p), with kappa_p = sum of v_i kappa_i.

    vp_m3: particle volume (m3); fractions: volume fraction v_i of each component (-, sum 1 at
    most); kappas: volume susceptibility kappa_i of each component (-); n: demagnetization
    factor (-). Returns Vm in m3.
    """
    v, k = np.asarray(fractions, dtype=float), np.asarray(kappas, dtype=float)
    if v.shape != k.shape:
        raise ValueError("Give one volume susceptibility for each volume fraction of the composite particle.")
    if np.any(v < 0) or v.sum() > 1.0 + 1e-9:
        raise ValueError("Volume fractions of a composite particle must be 0 or more and add up to 1 at most.")
    if np.any(k < 0) or not np.all(np.isfinite(k)):
        raise ValueError("Volume susceptibilities of a composite particle must be 0 or more.")
    _not_negative(vp_m3, "Particle volume (m3)")
    kappa_p = float((v * k).sum())
    return float((0.5 * v * vp_m3 * k / (1.0 + n * kappa_p)).sum())


def magnetic_force(vm_m3: float, grad_h2: float) -> float:
    """Magnetic force F = Vm fm with fm = mu0 grad(H^2), King (2012) Eq. 8.27-8.28.

    vm_m3: magnetic volume (m3); grad_h2: gradient of H^2 (A2/m3). Returns F in N (its sign
    follows the gradient).
    """
    return vm_m3 * MU0 * grad_h2


# ---- King Example 8.1: the field near a saturated wire ------------------------------------------


def _wire_inputs(r_m: float, a_m: float) -> None:
    """ValueError unless the wire radius is above 0 and the point lies outside the wire."""
    _positive(a_m, "Wire radius a (m)")
    if not (math.isfinite(r_m) and r_m >= a_m):
        raise ValueError(f"Distance r from the wire axis must be at least the wire radius {a_m:g} m; got {r_m}.")


def wire_field_squared(r_m: float, phi_rad: float, a_m: float, hs: float, h0: float) -> float:
    """H^2 near a saturated wire of radius a, King (2012) Example 8.1:
    H^2 = (Hs a^2/r^2 + H0)^2 cos(phi)^2 + (Hs a^2/r^2 - H0)^2 sin(phi)^2.

    r_m: distance from the wire axis (m, at least a); phi_rad: angle from the applied field
    (rad); a_m: wire radius (m); hs: saturation field term Hs (A/m); h0: applied field H0
    (A/m). Returns H^2 in A2/m2.
    """
    _wire_inputs(r_m, a_m)
    w = hs * a_m**2 / r_m**2
    return (w + h0) ** 2 * math.cos(phi_rad) ** 2 + (w - h0) ** 2 * math.sin(phi_rad) ** 2


def wire_field_gradient(r_m: float, phi_rad: float, a_m: float, hs: float, h0: float) -> tuple[float, float]:
    """The radial and angular parts of grad(H^2) of King (2012) Example 8.1: dH^2/dr =
    -(4w/r)(w + H0 cos 2phi) and (1/r) dH^2/dphi = -4 w H0 sin 2phi/r, with w = Hs a^2/r^2
    (the derivatives of wire_field_squared).

    Arguments as wire_field_squared. Returns (dH2/dr, (1/r) dH2/dphi) in A2/m3.
    """
    _wire_inputs(r_m, a_m)
    w = hs * a_m**2 / r_m**2
    radial = -(4.0 * w / r_m) * (w + h0 * math.cos(2.0 * phi_rad))
    angular = -4.0 * w * h0 * math.sin(2.0 * phi_rad) / r_m
    return radial, angular


@dataclass(frozen=True)
class WireForce:
    """The force on a sphere near a saturated wire: the parts of grad(H^2) (A2/m3), the
    particle and magnetic volumes (m3), fm = mu0 |grad H^2| (N/m3) and F = Vm fm (N)."""

    dh2_dr: float
    dh2_dphi_r: float
    vp: float
    vm: float
    fm: float
    force: float


def wire_force(d_m: float, kappa: float, a_m: float, hs: float, h0: float, r_m: float, phi_rad: float,
               n: float = N_SPHERE) -> WireForce:
    """The magnetic force on a sphere near a saturated wire, King (2012) Example 8.1 with
    Eq. 8.26-8.28.

    d_m: particle diameter (m); kappa: its volume susceptibility (-); a_m: wire radius (m);
    hs: Hs (A/m); h0: applied field H0 (A/m); r_m: distance from the wire axis (m); phi_rad:
    angle from the applied field (rad); n: demagnetization factor (-).
    """
    radial, angular = wire_field_gradient(r_m, phi_rad, a_m, hs, h0)
    vp = sphere_volume(d_m)
    vm = magnetic_volume(vp, kappa, n)
    fm = MU0 * math.hypot(radial, angular)
    return WireForce(radial, angular, vp, vm, fm, vm * fm)


# ---- King Example 8.2: a magnetic circuit --------------------------------------------------------


@dataclass(frozen=True)
class CircuitPart:
    """One part of a magnetic circuit: name, length l (m), cross-section area a (m2) and
    relative permeability mu_r (-, 1 for air)."""

    name: str
    length_m: float
    area_m2: float
    mu_r: float

    def __post_init__(self) -> None:
        _positive(self.length_m, f"Length of the {self.name} (m)")
        _positive(self.area_m2, f"Cross-section of the {self.name} (m2)")
        _positive(self.mu_r, f"Relative permeability of the {self.name}")

    @property
    def reluctance(self) -> float:
        """l/(a mu0 mu_r) in 1/H."""
        return self.length_m / (self.area_m2 * MU0 * self.mu_r)


@dataclass(frozen=True)
class Circuit:
    """A solved magnetic circuit: flux (Wb), ampere-turns of each part and in total (A) and
    the coil current (A)."""

    flux: float
    part_ampere_turns: dict[str, float]
    ampere_turns: float
    current: float


def magnetic_circuit(b_t: float, gap_area_m2: float, parts: Sequence[CircuitPart], turns: float) -> Circuit:
    """A magnetic circuit, King (2012) Eq. 8.30-8.34: Phi = B x gap area; ampere-turns =
    Phi x sum of l_i/(a_i mu0 mu_r_i) over the parts; current = ampere-turns/turns.

    b_t: flux density in the gap (T); gap_area_m2: gap area (m2); parts: the parts of the
    circuit; turns: turns of the coil (-).
    """
    _positive(b_t, "Flux density in the gap B (T)")
    _positive(gap_area_m2, "Gap area (m2)")
    _positive(turns, "Number of turns")
    if not parts:
        raise ValueError("A magnetic circuit needs at least one part.")
    flux = b_t * gap_area_m2
    each = {p.name: flux * p.reluctance for p in parts}
    total = sum(each.values())
    return Circuit(flux, each, total, total / turns)


def example_8_2_parts(gap_m: float, width_m: float, depth_m: float, path_m: float,
                      mu_r: float) -> list[CircuitPart]:
    """The air gap and the iron of King Example 8.2: one cross-section width x depth (m), the
    iron path = path_m (the whole path, m) less the gap (m), relative permeability mu_r (-)."""
    if not path_m > gap_m:
        raise ValueError(f"The magnetic path ({path_m:g} m) must be longer than the air gap ({gap_m:g} m).")
    area = width_m * depth_m
    return [CircuitPart("air gap", gap_m, area, 1.0), CircuitPart("iron", path_m - gap_m, area, mu_r)]


# ---- the drum separator (Hopstock) ---------------------------------------------------------------


def rpm_to_rad_s(rpm: float | np.ndarray) -> float | np.ndarray:
    """Rotational speed in rev/min as rad/s."""
    return rpm * 2.0 * math.pi / 60.0


def rad_s_to_rpm(omega: float | np.ndarray) -> float | np.ndarray:
    """Rotational speed in rad/s as rev/min."""
    return omega * 60.0 / (2.0 * math.pi)


def _drum_inputs(h0: float, phi0_rad: float, r_m: float) -> None:
    """ValueError for a drum field, pole pitch or radius that is not above 0."""
    _positive(h0, "Field at the drum surface H0 (A/m)")
    _positive(phi0_rad, "Pole pitch phi0 (rad)")
    _positive(r_m, "Drum radius R (m)")


def drum_force_density(h0: float, phi0_rad: float, r_m: float) -> float:
    """Magnetic force density at the drum surface fm = 2 pi mu0 H0^2/(phi0 R), King (2012)
    Eq. 8.42 (Hopstock).

    h0: field at the drum surface (A/m); phi0_rad: pole pitch (rad); r_m: drum radius (m).
    Returns fm in N/m3.
    """
    _drum_inputs(h0, phi0_rad, r_m)
    return 2.0 * math.pi * MU0 * h0**2 / (phi0_rad * r_m)


def critical_speed(vm_ratio: float, rho_p: float, h0: float, phi0_rad: float, r_m: float) -> float:
    """Critical drum speed omega_c = (2 pi Vm mu0/(phi0 rho_p vp))^0.5 H0/R, King (2012) Eq. 8.46.

    vm_ratio: Vm/vp of the particle (-); rho_p: particle density (kg/m3); h0: field at the
    drum surface (A/m); phi0_rad: pole pitch (rad); r_m: drum radius (m). Returns rad/s.
    """
    _drum_inputs(h0, phi0_rad, r_m)
    _not_negative(vm_ratio, "Vm/vp")
    _positive(rho_p, "Particle density (kg/m3)")
    return math.sqrt(2.0 * math.pi * vm_ratio * MU0 / (phi0_rad * rho_p)) * h0 / r_m


def detachment_sine(vm_ratio: float, rho_p: float, omega: float, h0: float, phi0_rad: float, r_m: float) -> float:
    """sin(phi_d) = Vm fm/(rho_p vp g) - omega^2 R/g, King (2012) Eq. 8.47, with fm of Eq. 8.42.

    vm_ratio: Vm/vp (-); rho_p: particle density (kg/m3); omega: drum speed (rad/s); h0, phi0_rad,
    r_m as drum_force_density. A value of 1 or more means the particle stays on the drum.
    """
    _not_negative(vm_ratio, "Vm/vp")
    _positive(rho_p, "Particle density (kg/m3)")
    _not_negative(omega, "Drum speed (rad/s)")
    return vm_ratio * drum_force_density(h0, phi0_rad, r_m) / (rho_p * G) - omega**2 * r_m / G


def detachment_angle(sine: float) -> float:
    """The detachment angle phi_d in degrees from sin(phi_d) of Eq. 8.47, held between -90 and
    90 degrees (90 means the particle stays on the drum)."""
    return math.degrees(math.asin(min(max(sine, -1.0), 1.0)))


def drum_product(sine: float, phi_t_deg: float) -> str:
    """The product of a particle, King (2012) Sec. 8.3: sin(phi_d) >= 1 -> "magnetics";
    phi_d below the tailing splitter angle phi_T (degrees) -> "tailing"; between phi_T and
    90 degrees -> "middlings". The split does not depend on particle size."""
    if not (math.isfinite(phi_t_deg) and -90.0 <= phi_t_deg <= 90.0):
        raise ValueError(f"Tailing splitter angle phi_T must lie between -90 and 90 degrees; got {phi_t_deg}.")
    if sine >= 1.0:
        return "magnetics"
    return "tailing" if detachment_angle(sine) < phi_t_deg else "middlings"


def drum_capacity(omega: float, r_m: float, rho_b: float, b_m: float) -> float:
    """Capacity per metre of drum width = omega R rho_b b, King (2012) Eq. 8.49.

    omega: drum speed (rad/s); r_m: drum radius (m); rho_b: bulk density of the layer on the
    drum (kg/m3); b_m: thickness of the layer (m). Returns kg/s per m of width.
    """
    _not_negative(omega, "Drum speed (rad/s)")
    _positive(r_m, "Drum radius R (m)")
    _positive(rho_b, "Bulk density of the layer (kg/m3)")
    _positive(b_m, "Layer thickness b (m)")
    return omega * r_m * rho_b * b_m


def composite_ratio(volume_fraction: float, kappa_mineral: float, n: float = N_SPHERE) -> float:
    """Vm/vp of a particle with a volume fraction (0-1) of a magnetic mineral of volume
    susceptibility kappa_mineral (-) in non-magnetic gangue, King (2012) Eq. 8.29."""
    if not (math.isfinite(volume_fraction) and 0.0 <= volume_fraction <= 1.0):
        raise ValueError(f"Volume fraction of the magnetic mineral must lie between 0 and 1; got {volume_fraction}.")
    return composite_magnetic_volume(1.0, [volume_fraction], [kappa_mineral], n)


@dataclass(frozen=True)
class DrumParticle:
    """A particle on the drum: Vm/vp (-), density (kg/m3), critical speed (rev/min),
    sin(phi_d), detachment angle (degrees) and product."""

    vm_ratio: float
    rho_p: float
    critical_rpm: float
    sine: float
    angle_deg: float
    product: str


def drum_particle(volume_fraction: float, kappa_mineral: float, rho_mineral: float, rho_gangue: float,
                  R_m: float, phi0_rad: float, H0_A_m: float, speed_rpm: float, phi_T_deg: float) -> DrumParticle:
    """A particle of a magnetic mineral (volume fraction 0-1, kappa (-), density kg/m3) in
    gangue (density kg/m3) on a drum of radius R_m (m), pole pitch phi0_rad (rad), surface
    field H0_A_m (A/m), speed (rev/min) and tailing splitter angle phi_T_deg (degrees),
    King (2012) Eq. 8.29, 8.42, 8.46 and 8.47."""
    _positive(rho_mineral, "Mineral density (kg/m3)")
    _positive(rho_gangue, "Gangue density (kg/m3)")
    ratio = composite_ratio(volume_fraction, kappa_mineral)
    rho_p = volume_fraction * rho_mineral + (1.0 - volume_fraction) * rho_gangue
    return _drum_particle(ratio, rho_p, R_m, phi0_rad, H0_A_m, speed_rpm, phi_T_deg)


def _drum_particle(ratio: float, rho_p: float, r_m: float, phi0_rad: float, h0: float, speed_rpm: float,
                   phi_t_deg: float) -> DrumParticle:
    """A DrumParticle from Vm/vp (-) and density (kg/m3)."""
    _not_negative(speed_rpm, "Drum speed (rev/min)")
    sine = detachment_sine(ratio, rho_p, float(rpm_to_rad_s(speed_rpm)), h0, phi0_rad, r_m)
    return DrumParticle(ratio, rho_p, float(rad_s_to_rpm(critical_speed(ratio, rho_p, h0, phi0_rad, r_m))), sine,
                        detachment_angle(sine), drum_product(sine, phi_t_deg))


def type_magnetic_ratio(t: ParticleType, kappa_mineral: float) -> float:
    """Vm/vp (-) of a particle type: from props "chi" (m3/kg) with kappa = density x chi
    (King Eq. 8.25-8.26); for a grade-class type (props "grade", Prompt 18) the composite
    rule (Eq. 8.29) with the grade as the volume fraction of a magnetic mineral of volume
    susceptibility kappa_mineral (-); 0 (non-magnetic) for a type with neither."""
    props = t.props
    if "chi" in props:
        return magnetic_volume(1.0, volume_susceptibility(1000.0 * t.density_t_m3, float(props["chi"])))
    if "grade" in props:
        return composite_ratio(float(props["grade"]), kappa_mineral)
    return 0.0


def magnetic_drum(feed: Stream, R_m: float, phi0_rad: float, H0_A_m: float, speed_rpm: float, phi_T_deg: float,
                  kappa_mineral: float) -> tuple[Stream, Stream, Stream, dict[str, Any]]:
    """A magnetic drum separator, King (2012) Sec. 8.3, Eq. 8.42-8.47 (Hopstock): each
    particle type goes to the magnetics, the middlings or the tailing by its detachment angle,
    the same in every size class.

    R_m: drum radius (m); phi0_rad: pole pitch (rad); H0_A_m: field at the drum surface (A/m);
    speed_rpm: drum speed (rev/min); phi_T_deg: tailing splitter angle (degrees); kappa_mineral:
    volume susceptibility (-) of the magnetic mineral of grade-class types. The water splits
    like the solids (every product keeps the feed % solids; without solids it goes to the
    tailing). Returns (magnetics, middlings, tailing, results).
    """
    _not_negative(kappa_mineral, "Volume susceptibility of the magnetic mineral")
    particles = [_drum_particle(type_magnetic_ratio(t, kappa_mineral), 1000.0 * t.density_t_m3, R_m, phi0_rad,
                                H0_A_m, speed_rpm, phi_T_deg) for t in feed.types]
    solids = {p: feed.solids * np.array([q.product == p for q in particles], dtype=float)[None, :]
              for p in PRODUCTS[:2]}
    solids["tailing"] = feed.solids - solids["magnetics"] - solids["middlings"]
    total = feed.solids_tph
    water = {p: feed.water_tph * float(solids[p].sum()) / total if total > 0 else 0.0 for p in PRODUCTS[:2]}
    water["tailing"] = feed.water_tph - water["magnetics"] - water["middlings"]
    products = tuple(Stream(feed.grid, feed.types, solids[p], water[p]) for p in PRODUCTS)
    results = {"fm_N_m3": drum_force_density(H0_A_m, phi0_rad, R_m),
               "angle_by_type_deg": {t.name: q.angle_deg for t, q in zip(feed.types, particles)},
               "product_by_type": {t.name: q.product for t, q in zip(feed.types, particles)},
               "yield_pct": {p: 100.0 * s.solids_tph / total if total > 0 else 0.0
                             for p, s in zip(PRODUCTS, products)}}
    return (*products, results)


def magnetite_feed(base: Stream, rho_mineral: float = DRUM_REFERENCE["rho_mineral"],
                   rho_gangue: float = DRUM_REFERENCE["rho_gangue"]) -> Stream:
    """The grade classes of King Table 3.1 as magnetite in gangue (densities in kg/m3, the drum
    reference case by default), with the size distribution, solids (t/h) and % solids of
    `base` (models/liberation.py)."""
    return liberated_feed(base.grid, base.fractions, load_table_3_1()["fraction"].to_numpy(), rho_mineral / 1000.0,
                          rho_gangue / 1000.0, "magnetite", base.solids_tph, base.percent_solids)


# ---- WHIMS (Dobby and Finch) ---------------------------------------------------------------------


def whims_limits(m50: float, b: float) -> tuple[float, float]:
    """The ML range M50 10^(-0.45/B) to M50 10^(0.45/B) of the straight part of the WHIMS
    recovery curve, King (2012) Eq. 8.51-8.53."""
    _positive(m50, "M50")
    _positive(b, "Slope B")
    return m50 * 10.0 ** (-WHIMS_SPAN / b), m50 * 10.0 ** (WHIMS_SPAN / b)


def whims_recovery(ml: float | ArrayLike, m50: float = DOBBY_FINCH["M50"],
                   b: float = DOBBY_FINCH["B"]) -> float | np.ndarray:
    """Recovery to the magnetics in a WHIMS, Dobby and Finch, King (2012) Eq. 8.51-8.53:
    RM = 0.5 + B log10(ML/M50) between M50 10^(-0.45/B) and M50 10^(0.45/B); 0.05 below and
    0.95 above.

    ml: the magnetic parameter ML of the particle (in the unit of M50, above 0); m50: ML at
    50 % recovery; b: slope B (-). Their machine: B 0.383, M50 2.63e-2.
    """
    low, high = whims_limits(m50, b)
    values = np.asarray(ml, dtype=float)
    if np.any(~np.isfinite(values)) or np.any(values <= 0):
        raise ValueError("The magnetic parameter ML must be above 0.")
    rm = np.where(values < low, WHIMS_LOW, np.where(values > high, WHIMS_HIGH,
                                                    0.5 + b * np.log10(values / m50)))
    return float(rm) if np.ndim(ml) == 0 else rm
