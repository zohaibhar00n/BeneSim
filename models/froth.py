"""Froth transmission, King Sec. 9.7: the gas streamlines in the froth of a flotation cell,
their residence times, and the share of the attached particles and of the lamellar water
that the froth carries over the weir.

All lengths are divided by the cell depth b (the distance from the back wall to the weir
wall) and velocities by the gas velocity through the pulp-froth interface: x' runs from the
back wall (0) to the weir wall (1), y' from the pulp-froth interface (0) to the top of the
froth (H'); the weir lip is at y' = Wh'. 1 - alpha is the froth stability coefficient: the
share of the gas that leaves over the weir. The Plateau-border drainage terms (King
Eq. 9.91-9.107) are not built.
"""

import math
from dataclasses import dataclass

import numpy as np
from scipy.integrate import simpson, solve_ivp
from scipy.interpolate import RectBivariateSpline
from scipy.sparse import dia_matrix, diags, identity, kron
from scipy.sparse.linalg import spsolve

N_X = 160  # grid cells across the cell depth
N_LINES = 41  # weir streamlines, from Psi = alpha to 1 (odd, for Simpson's rule)
PATH_POINTS = 41  # points kept on each streamline for the charts
SLOWEST = 1e-9  # smallest upward gas velocity used on a streamline
# The froth reference case of Prompt 21 (assumed values).
REFERENCE: dict[str, float] = {"height": 0.6, "weir": 0.3, "alpha": 0.3, "delta": 0.01}


@dataclass(frozen=True)
class FrothField:
    """The stream function Psi[j, i] at x'[i] and y'[j] of a froth of height H' (`height`) and
    weir height Wh' (`weir`) with stability 1 - alpha, and its bicubic spline."""

    x: np.ndarray
    y: np.ndarray
    psi: np.ndarray
    height: float
    weir: float
    alpha: float
    spline: RectBivariateSpline

    def velocity(self, x: float, y: float) -> tuple[float, float]:
        """Gas velocity (u'x, u'y) at (x', y'): u'x = -dPsi/dy', u'y = dPsi/dx' (King Sec. 9.7)."""
        x = min(max(x, 0.0), 1.0)
        return -float(self.spline.ev(x, y, dy=1)), float(self.spline.ev(x, y, dx=1))


@dataclass(frozen=True)
class Streamlines:
    """The streamlines that leave over the weir: Psi from alpha to 1, the normalised residence
    time tau' of each and its path (x' and y' arrays, from the interface to the weir wall)."""

    psi: np.ndarray
    tau: np.ndarray
    paths: tuple[tuple[np.ndarray, np.ndarray], ...]


def check_geometry(height: float, weir: float, alpha: float) -> None:
    """ValueError unless 0 < Wh' < H' and 0 <= alpha < 1."""
    if not (math.isfinite(height) and math.isfinite(weir) and 0.0 < weir < height):
        raise ValueError(f"The weir height Wh' must lie above 0 and below the froth height H' ({height:g}); "
                         f"got {weir}.")
    if not (math.isfinite(alpha) and 0.0 <= alpha < 1.0):
        raise ValueError(f"alpha (1 minus the froth stability coefficient) must lie from 0 to below 1; got {alpha}.")


def front_wall(y: float | np.ndarray, height: float, weir: float, alpha: float) -> np.ndarray:
    """Psi on the weir wall x' = 1, King (2012) Eq. 9.70-9.71: 1 for y' <= Wh',
    1 - (1 - alpha)(y' - Wh')/(H' - Wh') above.

    y: heights y' (-); height, weir: H' and Wh' (-); alpha: 1 - froth stability (-).
    """
    y = np.asarray(y, dtype=float)
    return np.where(y <= weir, 1.0, 1.0 - (1.0 - alpha) * (y - weir) / (height - weir))


def exit_height(psi: float, height: float, weir: float, alpha: float) -> float:
    """Height y' at which the streamline Psi (alpha to 1) leaves over the weir: Eq. 9.71 solved
    for y'."""
    return weir + (1.0 - psi) * (height - weir) / (1.0 - alpha)


def _boundary(x: np.ndarray, y: np.ndarray, height: float, weir: float, alpha: float) -> np.ndarray:
    """The grid with the boundary values of King Eq. 9.69-9.71 and zeros inside."""
    psi = np.zeros((y.size, x.size))
    psi[0, :] = x  # pulp-froth interface: the gas rises at 1
    psi[-1, :] = alpha * x  # top surface (Eq. 9.69)
    psi[:, 0] = 0.0  # back wall
    psi[:, -1] = front_wall(y, height, weir, alpha)  # weir wall (Eq. 9.70-9.71)
    return psi


def _second(m: int, c: float) -> dia_matrix:
    """The m x m matrix of the second difference c (f[i-1] - 2 f[i] + f[i+1])."""
    return diags([c, -2.0 * c, c], [-1, 0, 1], shape=(m, m), dtype=float)


def stream_function(height: float, weir: float, alpha: float, n_x: int = N_X) -> FrothField:
    """Stream function of the gas in the froth, King (2012) Eq. 9.66-9.71: Laplace's equation
    solved by finite differences (5-point stencil, scipy.sparse) with Psi = x' on the interface,
    0 on the back wall, alpha x' on the top surface (Eq. 9.69) and Eq. 9.70-9.71 on the weir
    wall.

    height, weir: froth height H' and weir height Wh', both divided by the cell depth (-);
    alpha: 1 - froth stability coefficient (0 to below 1); n_x: grid cells across the depth.
    """
    check_geometry(height, weir, alpha)
    if n_x < 10:
        raise ValueError(f"The grid needs at least 10 cells across the cell depth; got {n_x}.")
    n_y = max(math.ceil(height * n_x), 10)
    x, y = np.linspace(0.0, 1.0, n_x + 1), np.linspace(0.0, height, n_y + 1)
    psi = _boundary(x, y, height, weir, alpha)
    cx, cy = n_x ** 2, (n_y / height) ** 2  # 1/dx^2 and 1/dy^2
    a = (kron(identity(n_y - 1), _second(n_x - 1, cx)) + kron(_second(n_y - 1, cy), identity(n_x - 1))).tocsc()
    b = np.zeros((n_y - 1, n_x - 1))
    b[0, :] -= cy * psi[0, 1:-1]
    b[-1, :] -= cy * psi[-1, 1:-1]
    b[:, 0] -= cx * psi[1:-1, 0]
    b[:, -1] -= cx * psi[1:-1, -1]
    psi[1:-1, 1:-1] = spsolve(a, b.ravel()).reshape(n_y - 1, n_x - 1)
    return FrothField(x, y, psi, height, weir, alpha, RectBivariateSpline(x, y, psi.T))


def trace(field: FrothField, psi: float) -> tuple[float, np.ndarray, np.ndarray]:
    """Normalised residence time tau' and path (x', y') of the streamline Psi that leaves over the
    weir, King (2012) Eq. 9.87-9.88: traced with scipy solve_ivp from (Psi, 0) on the interface
    to its exit on the weir wall, with y' as the variable (dx'/dy' = u'x/u'y, dtau'/dy' = 1/u'y).

    field: the stream function; psi: the streamline (alpha to 1).
    """
    if not field.alpha <= psi <= 1.0:
        raise ValueError(f"A streamline over the weir has Psi from alpha ({field.alpha:g}) to 1; got {psi}.")

    def slope(y: float, state: np.ndarray) -> list[float]:
        """dx'/dy' and dtau'/dy' along the streamline at height y'."""
        ux, uy = field.velocity(state[0], y)
        uy = max(uy, SLOWEST)
        return [ux / uy, 1.0 / uy]

    top = exit_height(psi, field.height, field.weir, field.alpha)
    heights = np.linspace(0.0, top, PATH_POINTS)
    run = solve_ivp(slope, (0.0, top), [psi, 0.0], t_eval=heights, rtol=1e-8, atol=1e-10)
    return float(run.y[1, -1]), np.clip(run.y[0], 0.0, 1.0), heights


def weir_streamlines(field: FrothField, n_lines: int = N_LINES) -> Streamlines:
    """Every streamline that leaves over the weir (n_lines values of Psi from alpha to 1) with its
    residence time tau' and path (King Eq. 9.87-9.88)."""
    psi = np.linspace(field.alpha, 1.0, n_lines)
    traced = [trace(field, float(p)) for p in psi]
    return Streamlines(psi, np.array([t[0] for t in traced]), tuple((t[1], t[2]) for t in traced))


def _check_film(rb: float, sigma: float) -> None:
    """ValueError unless R'B >= 0 and 0 <= sigma <= 1."""
    if not (math.isfinite(rb) and rb >= 0.0):
        raise ValueError(f"The normalised film breakage rate R'B must be 0 or more; got {rb}.")
    if not (math.isfinite(sigma) and 0.0 <= sigma <= 1.0):
        raise ValueError(f"sigma (the share of attached particles that stay attached) must lie from 0 to 1; "
                         f"got {sigma}.")


def surviving_films(tau: float | np.ndarray, rb: float) -> np.ndarray:
    """Share of the bubble surface that survives along a streamline, King (2012) Eq. 9.89:
    S'F = 1 - R'B tau'.

    tau: normalised residence time tau' (-); rb: normalised film breakage rate R'B (-).
    """
    _check_film(rb, 0.0)
    return 1.0 - rb * np.asarray(tau, dtype=float)


def carried(tau: float | np.ndarray, rb: float, sigma: float) -> np.ndarray:
    """Attached solids that a streamline carries over the weir per unit of gas: S'F Gamma' with
    Gamma' = S'F^(-sigma), King (2012) Eq. 9.89-9.90; 0 when S'F <= 0.

    tau: tau' (-); rb: R'B (-); sigma: share of the attached particles that stay attached when a
    film breaks (0-1).
    """
    _check_film(rb, sigma)
    s = surviving_films(tau, rb)
    return np.where(s > 0.0, np.maximum(s, 1e-300) ** (1.0 - sigma), 0.0)


def transmission(lines: Streamlines, rb: float, sigma: float) -> float:
    """Froth transmission of the attached solids, the first term of King (2012) Eq. 9.108:
    gamma = integral from alpha to 1 of S'F Gamma' dPsi, by Simpson's rule over the streamlines.

    lines: the weir streamlines; rb: R'B (-); sigma: 0-1.
    """
    return float(simpson(carried(lines.tau, rb, sigma), x=lines.psi))


def lamellar_water(lines: Streamlines, rb: float, delta: float) -> float:
    """Water carried over the weir by the lamellae per unit of gas, the first term of King (2012)
    Eq. 9.109: Qw/G = 3 delta' integral from alpha to 1 of S'F dPsi (S'F <= 0 carries nothing).

    lines: the weir streamlines; rb: R'B (-); delta: film thickness divided by the bubble
    diameter (-, 0 or more).
    """
    if not (math.isfinite(delta) and delta >= 0.0):
        raise ValueError(f"The film thickness delta' (film thickness / bubble diameter) must be 0 or more; "
                         f"got {delta}.")
    s = np.maximum(surviving_films(lines.tau, rb), 0.0)
    return float(3.0 * delta * simpson(s, x=lines.psi))
