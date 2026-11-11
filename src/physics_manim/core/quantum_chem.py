"""Hydrogenic/Slater orbitals and directed hybrids, in Cartesian angstrom coordinates.

Radial functions use the positive phase near the nucleus and have units Å**(-3/2).
Real harmonics use m = +1, -1, 0 for p_x, p_y, p_z. Linear combinations retain
their supplied phases and coefficients; only config Combination records are normalized.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from numbers import Integral, Number, Real
from pathlib import Path
from typing import NamedTuple

import numpy as np
import yaml
from scipy.integrate import quad
from scipy.spatial.transform import Rotation
from scipy.special import eval_genlaguerre, gammaln, lpmv

from physics_manim.core.axes import make_axes
from physics_manim.core.config import (
    PRESET_MEMBERS,
    BondOrbital,
    Combination,
    Hybrid,
    Hydrogenic,
    PresetOrbital,
    SceneConfig,
    Towards,
    validate_radial,
)
from physics_manim.core.structure import Structure, Vec3

A0_ANGSTROM = 0.529177210544  # CODATA 2022.
MAX_L = 80  # SciPy's associated Legendre functions overflow from about l = 86
MAX_GRID_POINTS = 10**7  # automatic integration grids; larger ones must be passed in


def _integer(value, name: str, minimum: int = 0) -> None:
    if isinstance(value, bool) or not isinstance(value, Integral) or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}, got {value!r}")


def _quantum_numbers(n: int, l: int) -> None:
    _integer(n, "n", 1)
    _integer(l, "l")
    if l >= n:
        raise ValueError(f"l must be smaller than n, got n={n}, l={l}")


def _vector(value, name: str) -> Vec3:
    array = np.asarray(value, dtype=float)
    if array.shape != (3,) or not np.all(np.isfinite(array)):
        raise ValueError(f"{name} must contain three finite Cartesian components")
    return tuple(array.tolist())


@cache
def _charges() -> dict:
    path = Path(__file__).with_name("data") / "zeff.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def z_eff(symbol: str, n: int, l: int) -> float:
    """Bundled Clementi–Raimondi charge; unavailable shells require an explicit Z."""
    _quantum_numbers(n, l)
    shell = f"{n}{'spdfghiklmnoqrtuvwxyz'[l]}" if l < 20 else f"(n={n}, l={l})"
    try:
        return _charges()[symbol][shell]
    except KeyError:
        raise ValueError(f"no tabulated Z_eff for {symbol} {shell}; supply Z explicitly") from None


def radial(n: int, l: int, z: float, r_angstrom, model: str = "hydrogenic"):
    """Normalized R_nl(r): integral R**2 r**2 dr = 1, with r in Å and Z > 0."""
    _quantum_numbers(n, l)
    validate_radial(model)
    if isinstance(z, bool) or not isinstance(z, Real) or not np.isfinite(z) or z <= 0:
        raise ValueError("Z must be positive and finite")
    radius = np.asarray(r_angstrom, dtype=float)
    if not np.all(np.isfinite(radius)) or np.any(radius < 0):
        raise ValueError("r_angstrom must be finite and nonnegative")
    scale = 2 * z / (n * A0_ANGSTROM)
    rho = scale * radius
    if model == "slater":
        # Integral rho**(2*n) exp(-rho) d rho = (2*n)!.
        norm = np.exp((3 * np.log(scale) - gammaln(2 * n + 1)) / 2)
        return norm * rho ** (n - 1) * np.exp(-rho / 2)
    log_norm = (3 * np.log(scale) + gammaln(n - l) - np.log(2 * n) - gammaln(n + l + 1)) / 2
    return np.exp(log_norm - rho / 2) * rho**l * eval_genlaguerre(n - l - 1, 2 * l + 1, rho)


def real_ylm(l: int, m: int, xyz):
    """Real, orthonormal spherical harmonic on points of shape (..., 3).

    From Condon–Shortley Y_l^|m|: sqrt(2) (-1)^m times its real (m > 0)
    or imaginary (m < 0) part. At the origin only Y_00 is nonzero.
    """
    _integer(l, "l")
    if l > MAX_L:
        raise ValueError(f"l = {l} is above the supported {MAX_L} (Legendre overflow)")
    if isinstance(m, bool) or not isinstance(m, Integral) or abs(m) > l:
        raise ValueError(f"m must be an integer in [-l, l], got l={l}, m={m}")
    xyz = np.asarray(xyz, dtype=float)
    if xyz.shape[-1:] != (3,) or not np.all(np.isfinite(xyz)):
        raise ValueError("xyz must be finite Cartesian points of shape (..., 3)")
    if l == 0:
        return np.full(xyz.shape[:-1], 1 / np.sqrt(4 * np.pi))
    radius = np.linalg.norm(xyz, axis=-1)
    unit = np.divide(xyz, radius[..., None], out=np.zeros_like(xyz), where=radius[..., None] > 0)
    if l == 1:
        return np.sqrt(3 / (4 * np.pi)) * unit[..., {1: 0, -1: 1, 0: 2}[m]]
    order = abs(m)
    norm = np.sqrt(
        (2 * l + 1) / (4 * np.pi) * np.exp(gammaln(l - order + 1) - gammaln(l + order + 1))
    )
    value = norm * lpmv(order, l, np.clip(unit[..., 2], -1, 1))
    if m:
        phi = np.arctan2(unit[..., 1], unit[..., 0])
        value = (
            value
            * np.sqrt(2)
            * (-1.0) ** m
            * (np.cos(order * phi) if m > 0 else np.sin(order * phi))
        )
    return np.where(radius > 0, value, 0.0)


@dataclass(frozen=True)
class Grid:
    """Endpoint-inclusive Cartesian grid: values[ix, iy, iz], lengths in Å.

    Integration uses the tensor product composite trapezoidal rule.
    """

    origin: Vec3
    step: Vec3
    shape: tuple[int, int, int]

    def __post_init__(self) -> None:
        object.__setattr__(self, "origin", _vector(self.origin, "origin"))
        object.__setattr__(self, "step", _vector(self.step, "step"))
        if any(s <= 0 for s in self.step):
            raise ValueError("grid steps must be positive")
        if len(self.shape) != 3:
            raise ValueError("grid shape must have three axes")
        for count in self.shape:
            _integer(count, "grid shape", 2)
        object.__setattr__(self, "shape", tuple(self.shape))

    def points(self) -> np.ndarray:
        """Cartesian points with shape (nx, ny, nz, 3)."""
        axes = [
            np.linspace(o, o + s * (n - 1), n)
            for o, s, n in zip(self.origin, self.step, self.shape)
        ]
        return np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1)

    @classmethod
    def around(cls, centres, padding_angstrom: float, step_angstrom: float) -> Grid:
        """Cover centres plus positive padding; actual steps are <= step_angstrom."""
        centres = np.atleast_2d(np.asarray(centres, dtype=float))
        if (
            centres.ndim != 2
            or centres.shape[1] != 3
            or not len(centres)
            or not np.all(np.isfinite(centres))
        ):
            raise ValueError("centres must be a nonempty finite array of shape (N, 3)")
        if not np.isfinite(padding_angstrom) or padding_angstrom <= 0:
            raise ValueError("padding_angstrom must be positive and finite")
        if not np.isfinite(step_angstrom) or step_angstrom <= 0:
            raise ValueError("step_angstrom must be positive and finite")
        origin = centres.min(axis=0) - padding_angstrom
        extent = centres.max(axis=0) + padding_angstrom - origin
        intervals = np.ceil(extent / step_angstrom).astype(int)
        return cls(tuple(origin), tuple(extent / intervals), tuple(intervals + 1))

    def integrate(self, values):
        """Integrate samples of exactly this grid's shape (also accepts complex fields)."""
        values = np.asarray(values)
        if values.shape != self.shape:
            raise ValueError(f"expected field shape {self.shape}, got {values.shape}")
        for step in self.step:
            values = np.trapezoid(values, dx=step, axis=0)
        return values


@dataclass(frozen=True)
class AtomicOrbital:
    """A normalized real atomic orbital centred at a Cartesian position in Å."""

    centre: Vec3
    n: int
    l: int
    m: int
    z: float = 1.0
    radial: str = "hydrogenic"

    def __post_init__(self) -> None:
        object.__setattr__(self, "centre", _vector(self.centre, "centre"))
        radial(self.n, self.l, self.z, 0.0, self.radial)
        real_ylm(self.l, self.m, (0.0, 0.0, 1.0))


@dataclass(frozen=True)
class Orbital:
    """Flat atomic expansion, without implicit normalization or orthogonalization.

    Terms on the same atomic orbital are merged (coefficients added, first-seen order) and
    zero coefficients dropped, so overlaps never see one function split into cancelling parts.
    """

    terms: tuple[tuple[AtomicOrbital, complex], ...]

    def __post_init__(self) -> None:
        merged: dict[AtomicOrbital, complex] = {}
        for atom, coefficient in self.terms:
            if not isinstance(atom, AtomicOrbital):
                raise TypeError("orbital terms must contain AtomicOrbital instances")
            if not isinstance(coefficient, Number) or not np.isfinite(coefficient):
                raise ValueError("orbital coefficients must be finite numbers")
            merged[atom] = merged.get(atom, 0) + coefficient
        terms = tuple((atom, c) for atom, c in merged.items() if c != 0)
        object.__setattr__(self, "terms", terms)


def _terms(orbital: AtomicOrbital | Orbital):
    return ((orbital, 1.0),) if isinstance(orbital, AtomicOrbital) else orbital.terms


def evaluate(orbital: AtomicOrbital | Orbital, points) -> np.ndarray:
    """Evaluate an orbital on Cartesian points (..., 3) or a memory-efficient Grid."""
    if isinstance(points, Grid):
        shape = points.shape
        axes = [o + np.arange(n) * step for o, step, n in zip(points.origin, points.step, shape)]
        coordinates = np.meshgrid(*axes, indexing="ij", sparse=True)
    else:
        points = np.asarray(points, dtype=float)
        if points.shape[-1:] != (3,) or not np.all(np.isfinite(points)):
            raise ValueError("points must be finite Cartesian points of shape (..., 3)")
        shape = points.shape[:-1]
        coordinates = [points[..., i] for i in range(3)]
    value = np.zeros(shape, dtype=np.result_type(float, *[c for _, c in _terms(orbital)]))
    geometry = {}
    for atom, coefficient in _terms(orbital):
        if coefficient == 0:
            continue
        if atom.centre not in geometry:
            offset = tuple(coordinates[i] - atom.centre[i] for i in range(3))
            radius = np.sqrt(sum(component * component for component in offset))
            geometry[atom.centre] = offset, radius
        offset, radius = geometry[atom.centre]
        if atom.radial == "slater" and atom.l <= 1:
            alpha = atom.z / (atom.n * A0_ANGSTROM)
            norm = np.exp((atom.n + 0.5) * np.log(2 * alpha) - 0.5 * gammaln(2 * atom.n + 1))
            field = coefficient * norm * np.exp(-alpha * radius) * radius ** (atom.n - 1 - atom.l)
            if atom.l == 1:
                field *= np.sqrt(3 / (4 * np.pi)) * offset[{1: 0, -1: 1, 0: 2}[atom.m]]
            else:
                field *= 1 / np.sqrt(4 * np.pi)
            value += field
            continue
        if atom.l == 0:
            angular = 1 / np.sqrt(4 * np.pi)
        elif atom.l == 1:
            component = offset[{1: 0, -1: 1, 0: 2}[atom.m]]
            angular = np.sqrt(3 / (4 * np.pi)) * np.divide(
                component, radius, out=np.zeros_like(radius), where=radius > 0
            )
        else:
            angular = real_ylm(atom.l, atom.m, np.stack(np.broadcast_arrays(*offset), axis=-1))
        value += coefficient * radial(atom.n, atom.l, atom.z, radius, atom.radial) * angular
    return value


def hybrid(
    centre,
    n: int,
    direction,
    kind: str = "sp3",
    z_s: float = 1.0,
    z_p: float = 1.0,
    radial: str = "hydrogenic",
) -> Orbital:
    """Directed a*s + b*p(u); separate s/p charges preserve per-shell screening.

    For sp, sp2, sp3, a**2 = 1/2, 1/3, 1/4 respectively, and b**2 = 1-a**2.
    The direction is normalized, with no change to other hybrids on this centre.
    Hydrogenic R_nl has outer-lobe sign (-1)**(n-l-1); each term takes that sign
    so its outer lobe is positive. Slater radial functions already have positive outer
    lobes. In either model the large lobe points along +u (the chemical convention);
    the Gram matrix a**2 + b**2 u_i.u_j is unchanged.
    """
    if kind not in ("sp", "sp2", "sp3"):
        raise ValueError(f"unknown hybrid {kind!r}; expected sp, sp2 or sp3")
    direction = np.array(_vector(direction, "direction"))
    length = np.linalg.norm(direction)
    if length == 0:
        raise ValueError("hybrid direction must be nonzero")
    a = (
        1
        / np.sqrt({"sp": 2, "sp2": 3, "sp3": 4}[kind])
        * ((-1) ** (n - 1) if radial == "hydrogenic" else 1)
    )
    p = np.sqrt(1 - a * a) * direction / length * ((-1) ** (n - 2) if radial == "hydrogenic" else 1)
    return Orbital(
        ((AtomicOrbital(centre, n, 0, 0, z_s, radial), a),)
        + tuple((AtomicOrbital(centre, n, 1, m, z_p, radial), c) for m, c in zip((1, -1, 0), p))
    )


def _frame(axes) -> np.ndarray:
    """Rows x, y, z of a right-handed orthonormal frame: a LocalAxes or a 3x3 array."""
    rows = np.asarray(axes.matrix() if hasattr(axes, "matrix") else axes, dtype=float)
    if (
        rows.shape != (3, 3)
        or not np.all(np.isfinite(rows))
        or np.abs(rows @ rows.T - np.eye(3)).max() > 1e-6
        or np.linalg.det(rows) < 0
    ):
        raise ValueError("axes must be a right-handed orthonormal frame, rows x, y, z")
    u, _, vt = np.linalg.svd(rows)  # the nearest exact rotation (frames carry a tolerance)
    return u @ vt


def oriented(
    centre, n: int, l: int, m: int, z: float = 1.0, axes=None, radial: str = "hydrogenic"
) -> Orbital:
    """The real orbital (n, l, m) of a local frame, written in the global real harmonics.

    ``axes`` is a LocalAxes or a 3x3 array of rows x, y, z (None: the global frame). A
    rotation mixes only the 2l+1 harmonics of one l, so the coefficients are a least-squares
    fit at sample points that the rotated harmonic matches to rounding. A frame within the
    LocalAxes tolerance is replaced by its nearest exact rotation.
    """
    atom = AtomicOrbital(centre, n, l, m, z, radial)
    if axes is None:
        return Orbital(((atom, 1.0),))
    rows = _frame(axes)
    points = np.random.default_rng(l).normal(size=(4 * l + 8, 3))
    basis = np.column_stack([real_ylm(l, k, points) for k in range(-l, l + 1)])
    target = real_ylm(l, m, points @ rows.T)  # local coordinates of each sample
    coefficients = np.linalg.lstsq(basis, target, rcond=None)[0]
    if np.abs(basis @ coefficients - target).max() > 1e-9:
        raise ArithmeticError(f"rotated harmonic l={l} does not fit its samples")
    return Orbital(
        tuple(
            (AtomicOrbital(centre, n, l, k, z, radial), c if abs(c) > 1e-12 else 0.0)
            for k, c in zip(range(-l, l + 1), coefficients)
        )
    )


_HYBRID_DIRECTIONS = {
    "sp": [(0, 0, 1), (0, 0, -1)],
    "sp2": [(np.cos(t), np.sin(t), 0) for t in np.radians((0, 120, 240))],
    "sp3": [(0, 0, 1)]
    + [
        (np.sqrt(8) / 3 * np.cos(t), np.sqrt(8) / 3 * np.sin(t), -1 / 3)
        for t in np.radians((0, 120, 240))
    ],
}


def hybrid_directions(kind: str, axes=None) -> np.ndarray:
    """Cartesian directions of a full sp, sp2 or sp3 set, rotated by ``axes`` (None: global)."""
    if kind not in _HYBRID_DIRECTIONS:
        raise ValueError(f"unknown hybrid {kind!r}; expected sp, sp2 or sp3")
    rows = np.eye(3) if axes is None else _frame(axes)
    return np.array(_HYBRID_DIRECTIONS[kind]) @ rows


def hybrids(
    centre,
    n: int,
    kind: str = "sp3",
    axes=None,
    z_s: float = 1.0,
    z_p: float = 1.0,
    radial: str = "hydrogenic",
) -> tuple[Orbital, ...]:
    """The orthonormal set of directed hybrids, in a local frame (None: global).

    sp along ±z; sp2 in the xy plane at 0°, 120°, 240° from x; sp3 along +z and three at
    arccos(-1/3) from it, at azimuths 0°, 120°, 240°. The p orbitals left over (x and y for
    sp, z for sp2) are ``oriented(centre, n, 1, m, z_p, axes)``.
    """
    return tuple(
        hybrid(centre, n, u, kind, z_s, z_p, radial) for u in hybrid_directions(kind, axes)
    )


class BondOrbitals(NamedTuple):
    """``second`` carries the sign that makes first + second the bonding combination."""

    first: Orbital
    second: Orbital
    bonding: Orbital
    antibonding: Orbital


def bond_orbitals(
    first: AtomicOrbital, second: AtomicOrbital, normal=None, grid: Grid | None = None
) -> BondOrbitals:
    """σ, π, δ, φ… (|m| = 0, 1, 2, 3…) bonding and antibonding pair of two centres.

    Each orbital's n, l, m and Z are read in the bond frame: z from the first centre to the
    second, x along ``normal`` made perpendicular to it (None: the global axis least
    parallel to the bond). Both share m; others do not overlap. Each takes the sign of its
    outer lobe, (-1)**(n-l-1), as in ``hybrid``. The sign of ``second``:

    - equal n, l and Z: the mid-plane mirror takes Y_lm to (-1)**(l+|m|) Y_lm; that sign
      makes the sum mirror-symmetric, so the antibonding difference vanishes on the plane;
    - otherwise: the sign that makes the overlap positive (the in-phase combination, the
      lower one in the Hückel or Wolfsberg–Helmholz picture). Without overlap: no bond.

    Both are normalized on ``grid`` (None: an automatic one), the grid to give
    CombineOrbitals as well so that its last frame is ``bonding`` or ``antibonding``.
    """
    if first.m != second.m:
        raise ValueError("a bond pairs orbitals of the same m in the bond frame")
    start, end = np.array(first.centre), np.array(second.centre)
    target = None
    if normal is not None:
        normal = np.array(_vector(normal, "normal"))
        axis = end - start
        if np.linalg.norm(normal) == 0 or np.linalg.norm(
            np.cross(axis, normal)
        ) <= 1e-3 * np.linalg.norm(axis) * np.linalg.norm(normal):
            raise ValueError("normal must be nonzero and not parallel to the bond")
        target = start + normal / np.linalg.norm(normal)
    frame = make_axes("bond", start, end, target)

    def outer(atom, centre, sign=1):
        orbital = oriented(centre, atom.n, atom.l, atom.m, atom.z, frame, atom.radial)
        if atom.radial == "hydrogenic":
            sign *= (-1) ** (atom.n - atom.l - 1)
        return Orbital(tuple((x, sign * c) for x, c in orbital.terms))

    a, b = outer(first, start), outer(second, end)
    grid = _integration_grid((a, b)) if grid is None else grid
    S = overlap_matrix((a, b), grid).real  # real orbitals
    if (first.n, first.l, first.z, first.radial) == (second.n, second.l, second.z, second.radial):
        sign = (-1) ** (second.l + abs(second.m))
    elif abs(S[0, 1]) > 1e-8 * np.sqrt(S[0, 0] * S[1, 1]):
        sign = np.sign(S[0, 1])
    else:
        raise ValueError("the orbitals do not overlap, so they have no bonding combination")
    b = Orbital(tuple((x, sign * c) for x, c in b.terms))
    S[0, 1] *= sign
    S[1, 0] *= sign

    def combine(weights):
        ca, cb = normalize(weights, S)
        return Orbital(
            tuple((x, ca * c) for x, c in a.terms) + tuple((x, cb * c) for x, c in b.terms)
        )

    return BondOrbitals(a, b, combine([1.0, 1.0]), combine([1.0, -1.0]))


def directions_to_neighbours(structure: Structure, site_id: int, count: int) -> np.ndarray:
    """Unit vectors to the first ``count`` neighbours in the first shell, including images.

    A vacancy is a valid central site. To place dangling hybrids on its neighbours,
    use Hybrid records there with Towards(vacancy, -neighbour.shift).
    """
    _integer(count, "count", 1)
    shells = structure.neighbor_shells(site_id, 1)
    if not shells or len(shells[0].neighbors) < count:
        raise ValueError(f"site {site_id} has fewer than {count} neighbours in its first shell")
    vectors = np.array(
        [
            structure.bond_vector(site_id, neighbour.id, neighbour.shift)
            for neighbour in shells[0].neighbors[:count]
        ]
    )
    lengths = np.linalg.norm(vectors, axis=1)
    if np.any(lengths == 0):
        raise ValueError("neighbour direction must be nonzero")
    return vectors / lengths[:, None]


def _integration_grid(orbitals) -> Grid:
    atoms = [
        atom for orbital in orbitals for atom, coefficient in _terms(orbital) if coefficient != 0
    ]
    if not atoms:
        raise ValueError("cannot build an integration grid for zero orbitals")
    # shortcut: uniform grids can be costly for very different orbital scales; supply a grid then.
    padding = max((atom.n + 12) * atom.n * A0_ANGSTROM / atom.z for atom in atoms)
    step = min(atom.n * A0_ANGSTROM / atom.z for atom in atoms) / 4
    grid = Grid.around([atom.centre for atom in atoms], padding, step)
    if (count := int(np.prod(grid.shape))) > MAX_GRID_POINTS:
        raise ValueError(f"the automatic grid would hold {count:,} points; pass a grid")
    return grid


def _preset_grid(orbitals, points: int = 2 * 10**6) -> Grid:
    """The automatic grid, its step widened until it holds about ``points`` points: a
    drawn preset (F6e) normalises well enough on it, also when its centres have very
    different Z (Cl 3p next to Na 3p at Z = 2.5 asks for 3e7 points otherwise)."""
    atoms = [a for orbital in orbitals for a, c in _terms(orbital) if c != 0]
    padding = max((a.n + 12) * a.n * A0_ANGSTROM / a.z for a in atoms)
    step = min(a.n * A0_ANGSTROM / a.z for a in atoms) / 4
    centres = np.array([a.centre for a in atoms])
    volume = np.prod(np.ptp(centres, axis=0) + 2 * padding)
    return Grid.around(centres, padding, max(step, (volume / points) ** (1 / 3)))


def overlap(a: AtomicOrbital | Orbital, b: AtomicOrbital | Orbital, grid: Grid | None = None):
    """Integral conj(a)*b; angular orthogonality and 1-D radial quadrature at one centre.

    With an explicit grid, always use sampled integration. Different centres get an
    automatically sized grid; pass a grid to control accuracy.
    """
    if grid is None:
        value = 0.0
        for first, ca in _terms(a):
            for second, cb in _terms(b):
                if first.centre != second.centre:
                    return overlap(a, b, _integration_grid((a, b)))
                if (first.l, first.m) != (second.l, second.m):
                    continue
                if first == second:
                    product = 1.0
                elif first.radial == second.radial == "hydrogenic" and first.z == second.z:
                    product = float(first.n == second.n)
                else:
                    product = quad(
                        lambda r, first=first, second=second: (
                            radial(first.n, first.l, first.z, r, first.radial)
                            * radial(second.n, second.l, second.z, r, second.radial)
                            * r
                            * r
                        ),
                        0,
                        np.inf,
                        epsabs=1e-11,
                    )[0]
                value += np.conjugate(ca) * cb * product
        return value
    return overlap_matrix((a, b), grid)[0, 1]


def overlap_matrix(orbitals, grid: Grid) -> np.ndarray:
    """Hermitian Gram matrix sampled on the supplied grid, without orthogonalization."""
    orbitals = tuple(orbitals)
    matrix = np.zeros((len(orbitals), len(orbitals)), dtype=complex)
    # Integrate in slabs to keep large normalization grids in the CPU cache.
    for start in range(0, grid.shape[0] - 1, 8):
        remaining = grid.shape[0] - start
        count = min(8, remaining) if remaining != 9 else 9
        slab = Grid(
            (grid.origin[0] + start * grid.step[0], *grid.origin[1:]),
            grid.step,
            (count, *grid.shape[1:]),
        )
        fields = [evaluate(orbital, slab) for orbital in orbitals]
        weights = np.ones(count)
        if start == 0:
            weights[0] = 0.5
        if start + count == grid.shape[0]:
            weights[-1] = 0.5
        for i, first in enumerate(fields):
            for j in range(i + 1):
                product = first.conj() * fields[j]
                plane = np.trapezoid(
                    np.trapezoid(product, dx=grid.step[2], axis=2), dx=grid.step[1], axis=1
                )
                matrix[i, j] += grid.step[0] * (weights @ plane)
    for i in range(len(orbitals)):
        for j in range(i):
            matrix[j, i] = matrix[i, j].conjugate()
    return np.real_if_close(matrix)


def _metric(S) -> np.ndarray:
    S = np.asarray(S)
    if (
        S.ndim != 2
        or S.shape[0] != S.shape[1]
        or not np.all(np.isfinite(S))
        or not np.allclose(S, S.conj().T, rtol=1e-12, atol=1e-12)
    ):
        raise ValueError("S must be a finite Hermitian square matrix")
    return S


def normalize(coeffs, S) -> np.ndarray:
    """Divide coefficients by sqrt(c† S c), rejecting zero or invalid norms."""
    S = _metric(S)
    coeffs = np.asarray(coeffs)
    if coeffs.shape != (len(S),) or not np.all(np.isfinite(coeffs)):
        raise ValueError("coefficients must be finite and match S")
    norm = np.vdot(coeffs, S @ coeffs).real
    scale = np.vdot(np.abs(coeffs), np.abs(S) @ np.abs(coeffs)).real
    if not np.isfinite(norm) or norm <= 1e-10 * scale:  # zero up to rounding of the terms
        raise ValueError("orbital has zero or negative norm")
    return coeffs / np.sqrt(norm)


def lowdin(S) -> np.ndarray:
    """Symmetric Löwdin S**(-1/2); reject non-positive or numerically singular S."""
    values, vectors = np.linalg.eigh(_metric(S))
    if not len(values) or values[0] <= np.finfo(float).eps * len(values) * values[-1]:
        raise ValueError("S must be positive definite and nonsingular")
    return (vectors * values**-0.5) @ vectors.conj().T


def orbitals_from_config(
    config: SceneConfig, structure: Structure | None = None, *, preview=frozenset()
) -> dict[str, Orbital]:
    """Resolve records on config.structure(), normalizing combinations on a covering grid."""
    structure = config.validate(structure)
    orbitals = {}
    bond_pairs = {}  # the two records of a pair share one integration
    for record in config.orbitals:
        if isinstance(record, Combination):
            basis = [orbitals[ref] for ref, _ in record.terms]
            if not basis:
                raise ValueError(f"orbital {record.id!r} has zero norm (no terms)")
            # analytic wherever overlap() knows it (one centre); a grid between centres
            S = np.array([[overlap(a, b) for b in basis] for a in basis], dtype=float)
            coefficients = normalize([c for _, c in record.terms], S)
            orbital = Orbital(
                tuple(
                    (atom, c * coefficient)
                    for item, c in zip(basis, coefficients)
                    for atom, coefficient in item.terms
                )
            )
        elif isinstance(record, PresetOrbital):
            orbital = preset_orbital(record, structure, preview=record.id in preview)
        else:
            site = structure.site(record.site)
            if isinstance(record, Hydrogenic):
                charge = (
                    z_eff(site.species, record.n, record.l)
                    if record.z_eff is None
                    else record.z_eff
                )
                orbital = Orbital(
                    (
                        (
                            AtomicOrbital(
                                site.position, record.n, record.l, record.m, charge, record.radial
                            ),
                            1.0,
                        ),
                    )
                )
            elif isinstance(record, BondOrbital):
                partner = structure.site(record.partner.site)
                end = np.array(site.position) + structure.bond_vector(
                    site.id, partner.id, record.partner.shift
                )
                atoms = tuple(
                    AtomicOrbital(
                        centre,
                        record.n,
                        record.l,
                        record.m,
                        z_eff(species, record.n, record.l)
                        if record.z_eff is None
                        else record.z_eff,
                        record.radial,
                    )
                    for centre, species in ((site.position, site.species), (end, partner.species))
                )
                key = (*atoms, record.normal)
                if key not in bond_pairs:
                    bond_pairs[key] = bond_orbitals(*atoms, normal=record.normal)
                pair = bond_pairs[key]
                orbital = pair.antibonding if record.antibonding else pair.bonding
            elif isinstance(record, Hybrid):
                direction = record.direction
                if isinstance(direction, Towards):
                    direction = structure.bond_vector(site.id, direction.site, direction.shift)
                orbital = hybrid(
                    site.position,
                    record.n,
                    direction,
                    record.hybrid,
                    z_eff(site.species, record.n, 0),
                    z_eff(site.species, record.n, 1),
                    record.radial,
                )
            else:
                raise TypeError(f"unsupported orbital record {record!r}")
        orbitals[record.id] = orbital
    return orbitals


def preset_orbital(record: PresetOrbital, structure: Structure, *, preview=False) -> Orbital:
    """DS member orientations, with our radial phases and overlap normalization."""
    centers = record.centers
    positions = [c.resolve_position(structure) for c in centers]
    shells = [c.shell(structure, record.preset) for c in centers]
    preset = record.preset.rstrip("*")

    def charge(i, l):
        return centers[i].charge(structure, record.preset, l)

    def atom(i, l, m):
        return AtomicOrbital(positions[i], shells[i], l, m, charge(i, l), record.radial)

    def directed(i, kind, direction):
        return hybrid(
            positions[i], shells[i], direction, kind, charge(i, 0), charge(i, 1), record.radial
        )

    if len(centers) == 1:
        rows = Rotation.from_euler("xyz", record.rotation, degrees=True).as_matrix().T
        if preset in ("sp", "sp2", "sp3"):
            if preset == "sp2":
                # xy -> xz, with the first hybrid along +z, exactly as in DS.
                rows = np.array([(0, 0, 1), (1, 0, 0), (0, 1, 0)]) @ rows
            orbital = hybrids(
                positions[0], shells[0], preset, rows, charge(0, 0), charge(0, 1), record.radial
            )[record.member]
        else:
            l = ("s", "p", "d", "f").index(preset)
            orbital = oriented(
                positions[0],
                shells[0],
                l,
                PRESET_MEMBERS[preset][record.member],
                charge(0, l),
                rows,
                record.radial,
            )
    else:
        direction = np.subtract(positions[1], positions[0])
        direction = direction / np.linalg.norm(direction)
        if "-" in preset:
            kind = preset.split("-")[0]
            basis = (directed(0, kind, direction), directed(1, kind, -direction))
            coefficients = normalize(
                [1.0, -1.0 if record.preset.endswith("*") else 1.0],
                overlap_matrix(basis, _preset_grid(basis, points=20**3 if preview else 2 * 10**6)),
            )
            orbital = Orbital(
                tuple(
                    (a, weight * c)
                    for item, weight in zip(basis, coefficients)
                    for a, c in item.terms
                )
            )
        else:
            helper = (0, 1, 0) if abs(direction[2]) > 0.999 else (0, 0, 1)
            normal = np.cross(helper, direction)
            normal /= np.linalg.norm(normal)
            m = PRESET_MEMBERS[record.preset][record.member]
            angular = (
                [0 if n == 1 else 1 for n in shells]
                if preset == "sigma"
                else [1 if preset == "pi" else 2] * 2
            )
            pair_atoms = [atom(i, l, m) for i, l in enumerate(angular)]
            pair = bond_orbitals(
                *pair_atoms,
                normal=normal,
                grid=_preset_grid(pair_atoms, points=20**3 if preview else 2 * 10**6),
            )
            orbital = pair.antibonding if record.preset.endswith("*") else pair.bonding
    if record.phase_flipped:
        orbital = Orbital(tuple((a, -c) for a, c in orbital.terms))
    return orbital


def align_phases(start, end, S) -> tuple[np.ndarray, np.ndarray]:
    """Normalize endpoints in a common basis and maximize their real overlap.

    The starting phase is retained. Orthogonal endpoints retain their supplied
    phases; otherwise the end is multiplied by the conjugate overlap phase.
    """
    start, end = normalize(start, S), normalize(end, S)
    product = np.vdot(start, np.asarray(S) @ end)
    if abs(product) > 0:
        end = end * (np.conjugate(product) / abs(product))
    return start, np.real_if_close(end)


def interpolate_coefficients(start, end, t: float, S) -> np.ndarray:
    """Phase-aligned linear interpolation, normalized by sqrt(c† S c).

    ``t`` is in [0, 1]. Zero-norm endpoints or frames raise ValueError.
    Opposite global phases describe the same orbital and never cancel.
    """
    if not np.isfinite(t) or not 0 <= t <= 1:
        raise ValueError("t must be finite and in [0, 1]")
    start, end = align_phases(start, end, S)
    return normalize((1 - t) * start + t * end, S)
