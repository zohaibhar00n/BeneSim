"""Terminal settling velocity of a particle in a fluid, King (2012) Sec. 4.5.

Every function works in SI units: sizes in m, densities in kg/m3, velocities in m/s,
viscosity in Pa s. Pages convert from um, mm/s and mPa s at their inputs and outputs.

Dimensionless groups: Rep = dp*v*rho_f/mu, Phi1 = CD*Rep^2, Phi2 = Rep/CD. With the
dimensionless size dp* (Eq. 4.100) and velocity VT* (Eq. 4.101), at terminal velocity
Phi1 = dp*^3, Phi2 = VT*^3, Rep = dp*·VT* and CD = dp*/VT*^2.
"""

import math
from collections.abc import Mapping

G = 9.81  # m/s2
STOKES_LIMIT = 1.0  # Stokes' law holds for Rep < 1 (King Eq. 4.113)
# Newton regime above this Rep. NOT from the prompt or the book: a common textbook
# value used only for the flow-regime label; to confirm (docs/QUESTIONS.md).
NEWTON_LIMIT = 1000.0
DRAG_MODELS: dict[str, tuple[str, float]] = {  # name and largest valid Rep
    "abraham": ("Abraham", 3e3),
    "turton_levenspiel": ("Turton-Levenspiel", 2e5),
}
VELOCITY_METHODS: dict[str, str] = {
    "karamanev": "Karamanev", "concha_almendra": "Concha-Almendra", "stokes": "Stokes",
}
SIZE_METHODS: dict[str, str] = {"eq494": "King Eq. 4.94", "concha_almendra": "Concha-Almendra"}
MIN_SPHERICITY = 0.065  # Concha-Barrientos uses log10(psi/0.065), so psi must exceed it

Result = dict[str, float | str]


def _positive(value: float, name: str) -> float:
    """Return `value` as a float; ValueError unless it is a finite number above 0."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number, got {value!r}.") from None
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"{name} must be above 0, got {value}.")
    return number


def _fluid(rho_s: float, rho_f: float, mu: float) -> tuple[float, float, float]:
    """Check the densities (kg/m3) and viscosity (Pa s); the solid must be denser."""
    rho_s = _positive(rho_s, "Solid density (kg/m3)")
    rho_f = _positive(rho_f, "Fluid density (kg/m3)")
    mu = _positive(mu, "Viscosity (Pa s)")
    if rho_s <= rho_f:
        raise ValueError(f"Solid density ({rho_s:,g} kg/m3) must be greater than the fluid "
                         f"density ({rho_f:,g} kg/m3), otherwise the particle does not settle.")
    return rho_s, rho_f, mu


def _method(method: str, methods: Mapping[str, object]) -> str:
    """Return `method` if it is one of `methods`, else ValueError naming the choices."""
    if method not in methods:
        raise ValueError(f"Method must be one of {', '.join(methods)}; got '{method}'.")
    return method


def size_scale(rho_s: float, rho_f: float, mu: float) -> float:
    """Factor k in dp* = k*dp, King (2012) Eq. 4.100 (SI units).

    k = [(4/3)*(rho_s - rho_f)*rho_f*g/mu^2]^(1/3) in 1/m; rho_s and rho_f in kg/m3,
    mu in Pa s, g = 9.81 m/s2.
    """
    rho_s, rho_f, mu = _fluid(rho_s, rho_f, mu)
    return ((4.0 / 3.0) * (rho_s - rho_f) * rho_f * G / mu**2) ** (1.0 / 3.0)


def velocity_scale(rho_s: float, rho_f: float, mu: float) -> float:
    """Factor k in VT* = k*vT, King (2012) Eq. 4.101 (SI units).

    k = [(3/4)*rho_f^2/((rho_s - rho_f)*mu*g)]^(1/3) in s/m; rho_s and rho_f in kg/m3,
    mu in Pa s, g = 9.81 m/s2.
    """
    rho_s, rho_f, mu = _fluid(rho_s, rho_f, mu)
    return (0.75 * rho_f**2 / ((rho_s - rho_f) * mu * G)) ** (1.0 / 3.0)


def reynolds(dp: float, v: float, rho_f: float, mu: float) -> float:
    """Particle Reynolds number Rep = dp*v*rho_f/mu, King (2012) Sec. 4.5 (SI units).

    dp in m, v in m/s, rho_f in kg/m3, mu in Pa s. Dimensionless.
    """
    return dp * v * rho_f / mu


def drag_coefficient(rep: float, model: str = "turton_levenspiel") -> float:
    """Drag coefficient CD of a sphere at Reynolds number `rep` (dimensionless, SI groups).

    model "abraham": King (2012) Eq. 4.89, CD = 0.28*(1 + 9.06/Rep^0.5)^2, Rep < 3e3.
    model "turton_levenspiel": King (2012) Eq. 4.90, CD = (24/Rep)*(1 + 0.173*Rep^0.657)
    + 0.413/(1 + 16300*Rep^-1.09), Rep < 2e5. A Rep outside the range raises ValueError.
    """
    name, largest = DRAG_MODELS[_method(model, DRAG_MODELS)]
    rep = _positive(rep, "Reynolds number")
    if rep >= largest:
        raise ValueError(f"The {name} drag curve holds for a Reynolds number below {largest:,g}; "
                         f"got {rep:,g}.")
    if model == "abraham":
        return 0.28 * (1.0 + 9.06 / math.sqrt(rep)) ** 2
    return (24.0 / rep) * (1.0 + 0.173 * rep**0.657) + 0.413 / (1.0 + 16300.0 * rep**-1.09)


def archimedes(phi1: float, as_printed: bool = False) -> float:
    """Archimedes number Ar = 0.75*Phi1 (dimensionless) for Karamanev's equation.

    as_printed=True returns Phi1 itself, as King (2012) prints Eq. 4.93.
    """
    phi1 = _positive(phi1, "Phi1")
    return phi1 if as_printed else 0.75 * phi1


def karamanev_drag(phi1: float, as_printed: bool = False) -> float:
    """Karamanev drag coefficient, King (2012) Eq. 4.93 (dimensionless; SI groups).

    CD = (432/Ar)*(1 + 0.0470*Ar^(2/3)) + 0.517/(1 + 154*Ar^(-1/3)) with the Archimedes
    number Ar = 0.75*Phi1 and Phi1 = CD*Rep^2. The book prints Phi1 in place of Ar; that
    form does not reduce to Stokes' law (CD*Rep tends to 20.8, not 24) and gives
    velocities up to 15 % too high. as_printed=True uses Phi1, only to reproduce King
    Example 4.1.
    """
    ar = archimedes(phi1, as_printed)
    return (432.0 / ar) * (1.0 + 0.0470 * ar ** (2.0 / 3.0)) + 0.517 / (1.0 + 154.0 * ar ** (-1.0 / 3.0))


def drag_from_phi2(phi2: float) -> float:
    """Drag coefficient from Phi2 = Rep/CD, King (2012) Eq. 4.94 (dimensionless; SI groups).

    CD = (4.90/Phi2^0.5)*(1 + 0.243*Phi2^(1/3)) + 0.416/(1 + 3.91e4/Phi2).
    """
    phi2 = _positive(phi2, "Phi2")
    return (4.90 / math.sqrt(phi2)) * (1.0 + 0.243 * phi2 ** (1.0 / 3.0)) + 0.416 / (1.0 + 3.91e4 / phi2)


def concha_almendra_velocity(dp_star: float) -> float:
    """Dimensionless terminal velocity VT* from dp*, Concha-Almendra, King (2012) Eq. 4.108.

    VT* = (20.52/dp*)*[(1 + 0.0921*dp*^1.5)^0.5 - 1]^2; dp* and VT* are dimensionless
    (Eq. 4.100 and 4.101, SI units).
    """
    dp_star = _positive(dp_star, "Dimensionless size dp*")
    return (20.52 / dp_star) * (math.sqrt(1.0 + 0.0921 * dp_star**1.5) - 1.0) ** 2


def concha_almendra_size(vt_star: float) -> float:
    """Dimensionless size dp* from VT*, Concha-Almendra, King (2012) Eq. 4.109.

    dp* = 0.070*[(1 + 68.49/VT*^1.5)^0.5 + 1]^2 * VT*^2; dp* and VT* are dimensionless
    (Eq. 4.100 and 4.101, SI units).
    """
    vt_star = _positive(vt_star, "Dimensionless velocity VT*")
    return 0.070 * (math.sqrt(1.0 + 68.49 / vt_star**1.5) + 1.0) ** 2 * vt_star**2


def flow_regime(rep: float) -> str:
    """Name of the flow regime at particle Reynolds number `rep` (dimensionless).

    "Stokes" below Rep = 1 (King Eq. 4.113), "Newton" above NEWTON_LIMIT (1,000, a
    common textbook value that is not from the prompt; see docs/QUESTIONS.md), else
    "Intermediate".
    """
    rep = _positive(rep, "Reynolds number")
    if rep < STOKES_LIMIT:
        return "Stokes"
    return "Newton" if rep > NEWTON_LIMIT else "Intermediate"


def _result(method: str, dp: float, v: float, rho_s: float, rho_f: float, mu: float) -> Result:
    """The dimensionless groups of a particle of size dp (m) settling at v (m/s), SI units."""
    dp_star = size_scale(rho_s, rho_f, mu) * dp
    vt_star = velocity_scale(rho_s, rho_f, mu) * v
    return {"method": method, "dp": dp, "vT": v, "Rep": reynolds(dp, v, rho_f, mu),
            "CD": dp_star / vt_star**2, "dp*": dp_star, "VT*": vt_star,
            "Phi1": dp_star**3, "Phi2": vt_star**3}


def terminal_velocity(dp: float, rho_s: float, rho_f: float, mu: float,
                      method: str = "karamanev", as_printed: bool = False) -> Result:
    """Terminal settling velocity of a sphere of size dp, King (2012) Sec. 4.5 (SI units).

    dp in m, rho_s and rho_f in kg/m3, mu in Pa s. Methods:
    - "karamanev" (route 1): Phi1 = dp*^3 (Eq. 4.100), CD from Eq. 4.93,
      Rep = sqrt(Phi1/CD), vT = Rep*mu/(dp*rho_f). as_printed=True uses the book's
      printed form of Eq. 4.93 (Phi1 in place of Ar); it has no effect on other methods.
    - "concha_almendra": VT* from dp* by Eq. 4.108, vT from VT* (Eq. 4.101).
    - "stokes": vT = (rho_s - rho_f)*g*dp^2/(18*mu), Eq. 4.113, valid for Rep < 1; a
      larger Rep adds a "warning" to the result.
    Returns a dict: dp and vT (m, m/s), Rep, CD, dp*, VT*, Phi1, Phi2 and the method name.
    """
    dp = _positive(dp, "Particle size (m)")
    rho_s, rho_f, mu = _fluid(rho_s, rho_f, mu)
    _method(method, VELOCITY_METHODS)
    dp_star = size_scale(rho_s, rho_f, mu) * dp
    extra: Result = {}
    if method == "karamanev":
        phi1 = dp_star**3
        cd = karamanev_drag(phi1, as_printed)
        v = math.sqrt(phi1 / cd) * mu / (dp * rho_f)
        extra = {"Ar": archimedes(phi1, as_printed)}
    elif method == "concha_almendra":
        v = concha_almendra_velocity(dp_star) / velocity_scale(rho_s, rho_f, mu)
    else:
        v = (rho_s - rho_f) * G * dp**2 / (18.0 * mu)
    name = "Karamanev as printed" if method == "karamanev" and as_printed else VELOCITY_METHODS[method]
    result = {**_result(name, dp, v, rho_s, rho_f, mu), **extra}
    if method == "stokes" and result["Rep"] > STOKES_LIMIT:
        result["warning"] = (f"Stokes' law holds for Rep < 1 (King Eq. 4.113), but here "
                             f"Rep = {result['Rep']:.3g}; choose another method.")
    return result


def size_for_velocity(v: float, rho_s: float, rho_f: float, mu: float,
                      method: str = "eq494") -> Result:
    """Size of a sphere that settles at terminal velocity v, King (2012) Sec. 4.5 (SI units).

    v in m/s, rho_s and rho_f in kg/m3, mu in Pa s. Methods:
    - "eq494" (route 2): Phi2 = VT*^3 (Eq. 4.101), CD from Eq. 4.94, Rep = CD*Phi2,
      dp = Rep*mu/(vT*rho_f).
    - "concha_almendra": dp* from VT* by Eq. 4.109, dp from dp* (Eq. 4.100).
    Returns a dict: dp and vT (m, m/s), Rep, CD, dp*, VT*, Phi1, Phi2 and the method name.
    """
    v = _positive(v, "Terminal velocity (m/s)")
    rho_s, rho_f, mu = _fluid(rho_s, rho_f, mu)
    _method(method, SIZE_METHODS)
    vt_star = velocity_scale(rho_s, rho_f, mu) * v
    if method == "eq494":
        phi2 = vt_star**3
        dp = drag_from_phi2(phi2) * phi2 * mu / (v * rho_f)
    else:
        dp = concha_almendra_size(vt_star) / size_scale(rho_s, rho_f, mu)
    return _result(SIZE_METHODS[method], dp, v, rho_s, rho_f, mu)


def volume_diameter(vp: float) -> float:
    """Equivalent volume diameter de = (6*vp/pi)^(1/3), King (2012) Eq. 4.114-4.134.

    vp = particle volume in m3; returns de in m (SI units).
    """
    vp = _positive(vp, "Particle volume (m3)")
    return (6.0 * vp / math.pi) ** (1.0 / 3.0)


def sphericity(vp: float, ap: float) -> float:
    """Sphericity psi = pi*de^2/ap, King (2012) Eq. 4.114-4.134 (dimensionless).

    vp = particle volume in m3, ap = particle surface area in m2 (SI units). A sphere has
    psi = 1; ap smaller than the surface of the equal-volume sphere raises ValueError.
    """
    ap = _positive(ap, "Particle surface area (m2)")
    psi = math.pi * volume_diameter(vp) ** 2 / ap
    if psi > 1.0 + 1e-12:
        raise ValueError(f"Surface area {ap:g} m2 is smaller than that of a sphere of the same "
                         f"volume, which is impossible (sphericity {psi:.4g} > 1).")
    return min(psi, 1.0)


def concha_barrientos_factors(psi: float, lam: float) -> dict[str, float]:
    """Shape and density factors of Concha-Barrientos, King (2012) Eq. 4.114-4.134.

    psi = sphericity (above 0.065, at most 1), lam = rho_s/rho_f (both dimensionless).
    fA = (5.42 - 4.75*psi)/0.67; fB = [0.843*fA*log10(psi/0.065)]^-0.5; fC = lam^-0.0145;
    fD = lam^0.00725; alpha = fB^2; beta = 1/(fA^0.5*fB^2); gamma = fD^2;
    eta = 1/(fC^0.5*fD^2).
    """
    psi = _positive(psi, "Sphericity")
    if not MIN_SPHERICITY < psi <= 1.0:
        raise ValueError(f"Sphericity must be above {MIN_SPHERICITY} and at most 1 (a sphere); "
                         f"got {psi:g}.")
    lam = _positive(lam, "Density ratio rho_s/rho_f")
    f_a = (5.42 - 4.75 * psi) / 0.67
    f_b = (0.843 * f_a * math.log10(psi / MIN_SPHERICITY)) ** -0.5
    f_c, f_d = lam**-0.0145, lam**0.00725
    return {"fA": f_a, "fB": f_b, "fC": f_c, "fD": f_d, "alpha": f_b**2,
            "beta": 1.0 / (math.sqrt(f_a) * f_b**2), "gamma": f_d**2,
            "eta": 1.0 / (math.sqrt(f_c) * f_d**2)}


def terminal_velocity_nonspherical(de: float, psi: float, rho_s: float, rho_f: float,
                                   mu: float) -> Result:
    """Terminal velocity of a non-spherical particle, Concha-Barrientos, King (2012)
    Eq. 4.114-4.134 (SI units).

    de = equivalent volume diameter in m, psi = sphericity, rho_s and rho_f in kg/m3,
    mu in Pa s. deM* = de*·beta^(2/3)·eta^(2/3) with de* from Eq. 4.100;
    VM* = (20.52/deM*)*[(1 + 0.0921*deM*^1.5)^0.5 - 1]^2;
    VT* = VM*·alpha·gamma·beta^(2/3)·eta^(2/3); vT from VT* (Eq. 4.101).
    Returns a dict: dp (= de, m), vT (m/s), Rep and CD (based on de), dp*, VT*, Phi1,
    Phi2, psi, the factors fA to eta, deM* and VM*.
    """
    de = _positive(de, "Equivalent volume diameter (m)")
    rho_s, rho_f, mu = _fluid(rho_s, rho_f, mu)
    factors = concha_barrientos_factors(psi, rho_s / rho_f)
    shape = (factors["beta"] * factors["eta"]) ** (2.0 / 3.0)
    dem_star = size_scale(rho_s, rho_f, mu) * de * shape
    vm_star = concha_almendra_velocity(dem_star)
    vt_star = vm_star * factors["alpha"] * factors["gamma"] * shape
    v = vt_star / velocity_scale(rho_s, rho_f, mu)
    result = _result("Concha-Barrientos", de, v, rho_s, rho_f, mu)
    return {**result, "psi": float(psi), "lam": rho_s / rho_f, **factors, "deM*": dem_star,
            "VM*": vm_star}
