"""Liberation of a mineral from its gangue (King (2012) Ch. 3).

A grade g is the volume fraction of the valuable mineral in a particle: g = 0 is liberated
gangue, g = 1 is liberated mineral. A liberation distribution is kept in 12 grade classes:
class 1 is g = 0, classes 2 to 11 are 0-0.1, ..., 0.9-1.0 and class 12 is g = 1.

- Beta liberation distribution (King Sec. 3.1, Eq. 3.1-3.13).
- Andrews-Mika diagram: the grades that the progeny of one parent particle can have, and
  their distribution (King Sec. 3.4, Eq. 3.32-3.41).
- A feed whose particle types are the 12 grade classes.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.special import beta as beta_function
from scipy.special import betainc

from models.sizes import DATA_DIR, ArrayLike, SizeGrid
from models.stream import ParticleType, Stream

TABLE_3_1 = DATA_DIR / "table_3_1_liberation.csv"
N_CLASSES = 12
GRADE_EDGES = np.linspace(0.0, 1.0, 11)  # class boundaries 0, 0.1, ..., 1.0 of classes 2 to 11
CLASS_GRADES = np.array([0.0, *(GRADE_EDGES[:-1] + 0.05), 1.0])  # 0, 0.05, 0.15, ..., 0.95, 1
SIMPSON_STEP = 0.1
EXAMPLE_3_1_TRUE_MEAN = 0.275  # the true mean grade of King Example 3.1 (Prompt 18)
# King Example 3.2: parent 3394 um of grade 0.504, liberation size 200 um (Prompt 18).
EXAMPLE_3_2 = {"dp1_um": 3394.0, "g1": 0.504, "d_lib_um": 200.0, "delta0": 2.0, "x": 0.5, "s": 1.0,
               "lam": 1.0}
EXAMPLE_3_2_PROGENY_UM = (212.0, 53.0)
EXAMPLE_3_2_PRINTED_DELTA = 0.243  # the book prints this; Eq. 3.32 gives 0.485
DELTA_MAX = 3.0
SMALL_POWER = 0.2  # power of dp1/dp in Eq. 3.34-3.36


def _check_open(value: float, name: str) -> None:
    """ValueError unless 0 < value < 1."""
    if not (math.isfinite(value) and 0.0 < value < 1.0):
        raise ValueError(f"{name} must lie between 0 and 1 (both left out); got {value}.")


def _check_positive(value: float, name: str) -> None:
    """ValueError unless value is a number above 0."""
    if not (math.isfinite(value) and value > 0.0):
        raise ValueError(f"{name} must be above 0; got {value}.")


def _check_liberated(l0: float, l1: float) -> None:
    """ValueError unless L0 and L1 are 0 or more and add up to less than 1."""
    if not (math.isfinite(l0) and math.isfinite(l1) and l0 >= 0.0 and l1 >= 0.0):
        raise ValueError(f"Liberated gangue L0 and liberated mineral L1 must be 0 or more; got {l0} and {l1}.")
    if l0 + l1 >= 1.0:
        raise ValueError(f"L0 + L1 must be below 1, so that some particles are locked; got {l0 + l1:.4g}.")


def _check_classes(fractions: ArrayLike) -> np.ndarray:
    """The 12 class fractions as an array; ValueError unless they are 0 or more and add up to 1."""
    values = np.asarray(fractions, dtype=float)
    if values.shape != (N_CLASSES,):
        raise ValueError(f"A liberation distribution needs {N_CLASSES} grade-class fractions; got {values.size}.")
    if not np.all(np.isfinite(values)) or np.any(values < 0):
        raise ValueError("Grade-class fractions must all be numbers of 0 or more.")
    if abs(values.sum() - 1.0) > 1e-4:
        raise ValueError(f"Grade-class fractions must add up to 1; they add up to {values.sum():.6g}.")
    return values


# ---- A: beta liberation distribution ---------------------------------------------------------


def beta_parameters(g_mean: float, variance: float) -> tuple[float, float]:
    """Parameters (a, b) of the beta distribution of the locked particles from their mean grade
    and variance: gam = (gM - gM^2 - var)/var, a = gM*gam, b = (1 - gM)*gam, so that
    gM = a/(a + b). King (2012) Eq. 3.3, 3.5-3.8.

    g_mean: interior mean grade gM (-), between 0 and 1; variance: of the grade (-), above 0
    and below gM*(1 - gM).
    """
    _check_open(g_mean, "Interior mean grade gM")
    limit = g_mean * (1.0 - g_mean)
    if not (math.isfinite(variance) and 0.0 < variance < limit):
        raise ValueError(f"The grade variance must lie above 0 and below gM(1 - gM) = {limit:.4g} "
                         f"(standard deviation below {math.sqrt(limit):.4g}); got {variance:.4g}.")
    gam = (g_mean - g_mean**2 - variance) / variance
    return g_mean * gam, (1.0 - g_mean) * gam


def beta_density(g: ArrayLike, l0: float, l1: float, a: float, b: float) -> np.ndarray:
    """Density of the locked particles, p(g) = (1 - L0 - L1) g^(a-1) (1 - g)^(b-1) / B(a, b) for
    0 < g < 1 (0 elsewhere; L0 sits at g = 0 and L1 at g = 1). King (2012) Eq. 3.1.

    g: grades (-); l0, l1: liberated gangue and mineral (mass fractions); a, b: beta parameters.
    """
    _check_liberated(l0, l1)
    _check_positive(a, "Beta parameter a")
    _check_positive(b, "Beta parameter b")
    grades = np.asarray(g, dtype=float)
    inside = (grades > 0.0) & (grades < 1.0)
    safe = np.where(inside, grades, 0.5)
    values = (1.0 - l0 - l1) * safe ** (a - 1.0) * (1.0 - safe) ** (b - 1.0) / beta_function(a, b)
    return np.where(inside, values, 0.0)


def beta_cumulative(g: ArrayLike, l0: float, l1: float, a: float, b: float) -> np.ndarray:
    """Cumulative distribution P(g) = L0 + (1 - L0 - L1) I_g(a, b), with I the regularised
    incomplete beta function. King (2012) Eq. 3.9.

    g: grades (-) from 0 to 1; at g = 1 this gives 1 - L1 (the liberated mineral is the step
    up to 1 at g = 1). l0, l1: liberated fractions; a, b: beta parameters.
    """
    _check_liberated(l0, l1)
    _check_positive(a, "Beta parameter a")
    _check_positive(b, "Beta parameter b")
    grades = np.asarray(g, dtype=float)
    if np.any((grades < 0.0) | (grades > 1.0)):
        raise ValueError("Grades must lie between 0 and 1.")
    return l0 + (1.0 - l0 - l1) * betainc(a, b, grades)


def mean_grade(l0: float, l1: float, g_mean: float) -> float:
    """Overall mean grade gbar = L1 + (1 - L0 - L1) gM. King (2012) Eq. 3.11.

    l0, l1: liberated gangue and mineral (mass fractions); g_mean: interior mean grade (-).
    """
    _check_liberated(l0, l1)
    _check_open(g_mean, "Interior mean grade gM")
    return l1 + (1.0 - l0 - l1) * g_mean


def fractional_liberation(l0: float, l1: float, g_bar: float) -> tuple[float, float]:
    """Fractional liberation (of the mineral, of the gangue) = (L1/gbar, L0/(1 - gbar)).
    King (2012) Eq. 3.11.

    l0, l1: liberated gangue and mineral (mass fractions); g_bar: overall mean grade (-).
    """
    _check_liberated(l0, l1)
    _check_open(g_bar, "Mean grade")
    return l1 / g_bar, l0 / (1.0 - g_bar)


def beta_classes(l0: float, l1: float, a: float, b: float) -> np.ndarray:
    """The 12-class distribution of a beta liberation distribution: L0, the 10 interior classes
    from Eq. 3.9 at g = 0, 0.1, ..., 1.0, and L1. King (2012) Eq. 3.9.

    l0, l1: liberated fractions; a, b: beta parameters. Returns mass fractions (sum 1).
    """
    interior = np.diff(beta_cumulative(GRADE_EDGES, l0, l1, a, b))
    return np.array([l0, *interior, l1])


def mean_from_classes(fractions: ArrayLike) -> float:
    """Mean grade of a 12-class distribution from the class midpoints 0, 0.05, ..., 0.95, 1.
    King (2012) Eq. 3.12.

    fractions: 12 mass fractions (sum 1).
    """
    return float(np.dot(_check_classes(fractions), CLASS_GRADES))


def cumulative_from_classes(fractions: ArrayLike) -> np.ndarray:
    """P at g = 0, 0.1, ..., 1.0 of a 12-class distribution: P(0) = L0, P(1) = 1 - L1, as in
    Eq. 3.9 (King (2012) Eq. 3.13).

    fractions: 12 mass fractions (sum 1). Returns 11 values.
    """
    values = _check_classes(fractions)
    return np.cumsum(values[:-1])


def mean_simpson(fractions: ArrayLike) -> float:
    """Mean grade by Simpson's rule on the cumulative distribution at g = 0, 0.1, ..., 1.0:
    gbar = integral from 0 to 1 of (1 - P(g)) dg. King (2012) Eq. 3.13.

    fractions: 12 mass fractions (sum 1).
    """
    above = 1.0 - cumulative_from_classes(fractions)
    weights = np.array([1.0, *([4.0, 2.0] * 4), 4.0, 1.0])
    return float(SIMPSON_STEP / 3.0 * np.dot(weights, above))


def class_labels() -> list[str]:
    """Names of the 12 grade classes: "g = 0", "0.0-0.1", ..., "0.9-1.0", "g = 1"."""
    return ["g = 0", *[f"{lo:.1f}-{hi:.1f}" for lo, hi in zip(GRADE_EDGES[:-1], GRADE_EDGES[1:])], "g = 1"]


def load_table_3_1() -> pd.DataFrame:
    """King Table 3.1: the liberation distribution of Example 3.1 (columns grade_low,
    grade_high, fraction; 12 rows)."""
    table = pd.read_csv(TABLE_3_1, comment="#")
    _check_classes(table["fraction"].to_numpy())
    return table


# ---- B: Andrews-Mika diagram -----------------------------------------------------------------


def am_delta(dp1_um: float, d_lib_um: float, delta0: float = 2.0, x: float = 0.5) -> float:
    """Power of the Andrews-Mika boundaries, delta = min(delta0 (Dlib/dp1)^x, 3).
    King (2012) Eq. 3.32.

    dp1_um: parent size (um); d_lib_um: liberation size (um); delta0, x: texture constants (-).
    """
    _check_positive(dp1_um, "Parent size dp1")
    _check_positive(d_lib_um, "Liberation size Dlib")
    _check_positive(delta0, "Constant delta0")
    if not (math.isfinite(x) and x >= 0.0):
        raise ValueError(f"Power x must be 0 or more; got {x}.")
    return min(delta0 * (d_lib_um / dp1_um) ** x, DELTA_MAX)


def am_boundaries(dp_um: float, dp1_um: float, g1: float, d_lib_um: float, delta0: float = 2.0,
                  x: float = 0.5, s: float = 1.0, delta: float | None = None) -> tuple[float, float]:
    """Upper and lower grade (gu, gl) that progeny of size dp can have from a parent of size dp1
    and grade g1. King (2012) Eq. 3.33-3.36:

    dp1 <= Dlib:       gu = g1 (dp1/dp)^delta_u, 1 - gl = (1 - g1)(dp1/dp)^delta_l
    Dlib < dp <= dp1:  gu = g1 (dp1/dp)^0.2,     1 - gl = (1 - g1)(dp1/dp)^0.2
    dp <= Dlib < dp1:  the larger of the two forms, with Dlib/dp in the delta form,
    with delta_u = delta sqrt(s) and delta_l = delta/sqrt(s) (Eq. 3.33). gu above 1 or gl below
    0 means that liberated progeny appear.

    dp_um, dp1_um, d_lib_um: progeny, parent and liberation size (um); g1: parent grade (-);
    delta0, x: constants of Eq. 3.32; s: asymmetry (-); delta: used in place of Eq. 3.32 when
    given (e.g. the book's printed 0.243).
    """
    _check_positive(dp_um, "Progeny size dp")
    _check_open(g1, "Parent grade g1")
    _check_positive(s, "Asymmetry s")
    if dp_um > dp1_um:
        raise ValueError(f"Progeny size dp must not exceed the parent size dp1 = {dp1_um:g} um; got {dp_um:g} um.")
    power = am_delta(dp1_um, d_lib_um, delta0, x) if delta is None else delta
    _check_positive(power, "Power delta")
    delta_u, delta_l = power * math.sqrt(s), power / math.sqrt(s)
    small = (dp1_um / dp_um) ** SMALL_POWER
    if dp1_um <= d_lib_um:
        ratio = dp1_um / dp_um
        upper, gangue = g1 * ratio**delta_u, (1.0 - g1) * ratio**delta_l
    elif dp_um > d_lib_um:
        upper, gangue = g1 * small, (1.0 - g1) * small
    else:
        ratio = d_lib_um / dp_um
        upper = max(g1 * small, g1 * ratio**delta_u)
        gangue = max((1.0 - g1) * small, (1.0 - g1) * ratio**delta_l)
    return upper, 1.0 - gangue


@dataclass(frozen=True)
class Progeny:
    """The grade distribution of the progeny of size dp_um (um) from one parent particle.

    gu, gl: Andrews-Mika boundaries; f, gam: Eq. 3.38-3.40; a, b: beta parameters of
    chi = (g - gl)/(gu - gl) (Eq. 3.37); l0, l1: liberated gangue and mineral; g_mean: mean grade
    of the locked progeny; a_m, b_m: beta parameters of the locked progeny on g when liberated
    progeny appear (Eq. 3.41), else None.
    """

    dp_um: float
    gu: float
    gl: float
    delta: float
    f: float
    gam: float
    a: float
    b: float
    l0: float
    l1: float
    g_mean: float
    a_m: float | None
    b_m: float | None

    @property
    def liberated(self) -> bool:
        """True when gu > 1 or gl < 0, so liberated progeny appear."""
        return self.gu > 1.0 or self.gl < 0.0

    @property
    def mean_grade(self) -> float:
        """Mean grade of all the progeny, L1 + (1 - L0 - L1) gM (-)."""
        return self.l1 + (1.0 - self.l0 - self.l1) * self.g_mean

    def classes(self) -> np.ndarray:
        """The 12-class grade distribution of the progeny (mass fractions, sum 1)."""
        if self.a_m is not None and self.b_m is not None:
            interior = (1.0 - self.l0 - self.l1) * np.diff(betainc(self.a_m, self.b_m, GRADE_EDGES))
            return np.array([self.l0, *interior, self.l1])
        chi = np.clip((GRADE_EDGES - self.gl) / (self.gu - self.gl), 0.0, 1.0)
        return np.array([0.0, *np.diff(betainc(self.a, self.b, chi)), 0.0])


def progeny(dp_um: float, dp1_um: float, g1: float, d_lib_um: float, delta0: float = 2.0, x: float = 0.5,
            s: float = 1.0, lam: float = 1.0, as_in_example: bool = False,
            delta: float | None = None) -> Progeny:
    """Grade distribution of progeny of size dp from a parent of size dp1 and grade g1.
    King (2012) Eq. 3.37-3.41.

    chi = (g - gl)/(gu - gl) has a beta distribution (Eq. 3.37) with f = 1/(1 + (dp/Dlib)^lam)
    and gam = (dp/Dlib)^lam (Eq. 3.38-3.40). Default: a = chi1 gam, b = (1 - chi1) gam with
    chi1 = (g1 - gl)/(gu - gl), so that the mean progeny grade equals g1; as_in_example=True
    uses a = g1 gam, b = (1 - g1) gam as King Example 3.2 does (the same when g1 = 0.5). When
    gu > 1 or gl < 0: L0 = I(chi(0); a, b), L1 = 1 - I(chi(1); a, b), gM = (g1 - L1)/(1 - L0 - L1),
    and the locked progeny have a beta distribution on g with aM = gM gam, bM = (1 - gM) gam
    (Eq. 3.41).

    dp_um, dp1_um, d_lib_um: progeny (below dp1), parent and liberation size (um); g1: parent
    grade (-); delta0, x, s, delta: as in am_boundaries; lam: power of Eq. 3.38-3.40 (-).
    """
    if dp_um >= dp1_um:
        raise ValueError(f"Progeny size dp must be below the parent size dp1 = {dp1_um:g} um; got {dp_um:g} um.")
    _check_positive(lam, "Power lambda")
    gu, gl = am_boundaries(dp_um, dp1_um, g1, d_lib_um, delta0, x, s, delta)
    power = am_delta(dp1_um, d_lib_um, delta0, x) if delta is None else delta
    gam = (dp_um / d_lib_um) ** lam
    chi1 = g1 if as_in_example else (g1 - gl) / (gu - gl)
    a, b = chi1 * gam, (1.0 - chi1) * gam
    common = {"dp_um": dp_um, "gu": gu, "gl": gl, "delta": power, "f": 1.0 / (1.0 + gam), "gam": gam,
              "a": a, "b": b}
    if gu <= 1.0 and gl >= 0.0:
        return Progeny(**common, l0=0.0, l1=0.0, g_mean=gl + (gu - gl) * a / (a + b), a_m=None, b_m=None)
    l0 = float(betainc(a, b, max(-gl / (gu - gl), 0.0)))
    l1 = 1.0 - float(betainc(a, b, min((1.0 - gl) / (gu - gl), 1.0)))
    locked = 1.0 - l0 - l1
    g_mean = (g1 - l1) / locked if locked > 0.0 else math.nan
    if not 0.0 < g_mean < 1.0:
        raise ValueError(f"The locked progeny at {dp_um:g} um would have a mean grade of {g_mean:.4g}, outside "
                         "0 to 1: this parent grade and these settings give no valid distribution.")
    return Progeny(**common, l0=l0, l1=l1, g_mean=g_mean, a_m=g_mean * gam, b_m=(1.0 - g_mean) * gam)


def progeny_classes(dp_um: float, dp1_um: float, g1: float, d_lib_um: float, delta0: float = 2.0,
                    x: float = 0.5, s: float = 1.0, lam: float = 1.0, as_in_example: bool = False,
                    delta: float | None = None) -> np.ndarray:
    """The 12-class grade distribution of progeny of size dp (mass fractions, sum 1).
    King (2012) Eq. 3.37-3.41; the arguments are those of progeny()."""
    return progeny(dp_um, dp1_um, g1, d_lib_um, delta0, x, s, lam, as_in_example, delta).classes()


# ---- C: a feed of grade classes ----------------------------------------------------------------


def grade_class_types(rho_m: float, rho_g: float, mineral: str) -> list[ParticleType]:
    """The 12 grade classes as particle types: grades 0, 0.05, 0.15, ..., 0.95, 1, density
    g rho_M + (1 - g) rho_G, props {"grade": g, "<mineral>_pct": 100 g rho_M / density}.

    rho_m, rho_g: mineral and gangue density (t/m3); mineral: the mineral's name, e.g. "galena".
    """
    name = str(mineral).strip()
    if not name:
        raise ValueError("Give the mineral a name, e.g. 'galena'.")
    _check_positive(rho_m, "Mineral density (t/m3)")
    _check_positive(rho_g, "Gangue density (t/m3)")
    names = ["Liberated gangue", *[f"Grade {label}" for label in class_labels()[1:-1]], f"Liberated {name}"]
    types = []
    for type_name, g in zip(names, CLASS_GRADES):
        density = float(g * rho_m + (1.0 - g) * rho_g)
        types.append(ParticleType(type_name, density, {"grade": float(g),
                                                       f"{name}_pct": 100.0 * g * rho_m / density}))
    return types


def liberated_feed(grid: SizeGrid, size_fractions: ArrayLike, distribution: Sequence[float], rho_m: float,
                   rho_g: float, mineral: str, solids_tph: float, percent_solids: float) -> Stream:
    """A Stream of the 12 grade classes with the same grade distribution in every size class.

    size_fractions: mass fraction of the solids in each size class of `grid` (sum 1);
    distribution: the 12 grade-class fractions (sum 1), taken as mass fractions; rho_m, rho_g:
    mineral and gangue density (t/m3); solids_tph in t/h; percent_solids: solids % by mass.
    """
    fractions = _check_classes(distribution)
    return Stream.from_types(grid, grade_class_types(rho_m, rho_g, mineral), size_fractions,
                             fractions / fractions.sum(), solids_tph, percent_solids)
