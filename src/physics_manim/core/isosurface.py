"""Indexed marching tetrahedra, ported from Defect-Studio's IsosurfaceMesher.

Grids include both endpoints, use Cartesian coordinates in angstroms, and store
values as ``values[ix, iy, iz]``. Surfaces reaching the grid boundary remain open.
"""

from collections.abc import Callable
from dataclasses import dataclass
from numbers import Integral

import numpy as np
from scipy.ndimage import map_coordinates, zoom

_CORNERS = np.array(
    [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]
)
# Adjacent cubes agree on every shared face's diagonal.
_TETRAHEDRA = ((0, 1, 2, 6), (0, 2, 3, 6), (0, 3, 7, 6), (0, 7, 4, 6), (0, 4, 5, 6), (0, 5, 1, 6))


@dataclass(frozen=True)
class Mesh:
    """One signed lobe, with outward unit normals and indexed triangles."""

    vertices: np.ndarray
    normals: np.ndarray
    triangles: np.ndarray
    sign: int

    def area(self) -> float:
        """Return the triangle area in square angstroms."""
        points = self.vertices[self.triangles]
        return float(
            np.linalg.norm(
                np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0]), axis=1
            ).sum()
            * 0.5
        )


def _values(values) -> np.ndarray:
    values = np.asarray(values, dtype=float)
    if values.ndim != 3 or not np.isfinite(values).all():
        raise ValueError("values must be a finite three-dimensional grid")
    return values


def _empty(sign: int) -> Mesh:
    return Mesh(np.empty((0, 3)), np.empty((0, 3)), np.empty((0, 3), dtype=int), sign)


def mesh(
    values,
    origin,
    step,
    level: float,
    sign: int = +1,
    gradient: Callable[[np.ndarray], np.ndarray] | None = None,
) -> Mesh:
    """Extract ``sign * values == level``, with ``sign * values > level`` inside.

    ``origin`` and positive per-axis ``step`` are three-vectors in angstroms.
    ``level`` must be finite and positive, and ``sign`` must be +1 or -1.
    The optional callable receives world positions of shape (n, 3) and returns
    the gradient of the original, unsigned field with the same shape. Otherwise
    grid finite differences are trilinearly interpolated. At a zero gradient,
    where the smooth normal is undefined, an incident outward face is used.
    Empty grids or grids without crossings return arrays of shape (0, 3).
    """
    values = _values(values)
    origin, step = np.asarray(origin, dtype=float), np.asarray(step, dtype=float)
    if origin.shape != (3,) or not np.isfinite(origin).all():
        raise ValueError("origin must have three finite coordinates")
    if step.shape != (3,) or not np.isfinite(step).all() or np.any(step <= 0):
        raise ValueError("step must have three finite positive coordinates")
    if not np.isfinite(level) or level <= 0:
        raise ValueError("level must be finite and positive")
    if isinstance(sign, (bool, np.bool_)) or sign not in (-1, 1):
        raise ValueError("sign must be +1 or -1")
    if min(values.shape) < 2:
        return _empty(sign)

    field = sign * values.ravel()
    if field.max() <= level or field.min() > level:
        return _empty(sign)
    strides = np.array((values.shape[1] * values.shape[2], values.shape[2], 1))
    inside = field.reshape(values.shape) > level
    any_inside = np.zeros(np.subtract(values.shape, 1), dtype=bool)
    all_inside = np.ones_like(any_inside)
    for x, y, z in _CORNERS:
        corner = inside[
            x : x + any_inside.shape[0], y : y + any_inside.shape[1], z : z + any_inside.shape[2]
        ]
        any_inside |= corner
        all_inside &= corner
    active = np.column_stack(np.nonzero(any_inside & ~all_inside))
    cube_ids = (active @ strides)[:, None] + _CORNERS @ strides

    crossings = []
    for tetrahedron in _TETRAHEDRA:
        ids = cube_ids[:, tetrahedron]
        masks = ((field[ids] > level) * (1 << np.arange(4))).sum(axis=1)
        positions = _CORNERS[list(tetrahedron)] * step
        for mask in range(1, 15):
            selected = ids[masks == mask]
            if not len(selected):
                continue
            inner = [i for i in range(4) if mask & (1 << i)]
            outer = [i for i in range(4) if not mask & (1 << i)]
            if len(inner) in (1, 3):
                singleton, others = (inner[0], outer) if len(inner) == 1 else (outer[0], inner)
                edges = np.array([[(singleton, other) for other in others]])
            else:
                a, b = inner
                c, d = outer
                edges = np.array([[(a, c), (a, d), (b, d)], [(a, c), (b, d), (b, c)]])
            # Orient by the tetrahedron's interior, independently of smooth normals.
            midpoints = positions[edges].mean(axis=2)
            faces = np.cross(midpoints[:, 1] - midpoints[:, 0], midpoints[:, 2] - midpoints[:, 0])
            outward = positions[outer].mean(axis=0) - positions[inner].mean(axis=0)
            flip = faces @ outward < 0
            edges[flip] = edges[flip, ::-1]
            crossings.append(selected[:, edges].reshape(-1, 3, 2))

    if not crossings:
        return _empty(sign)
    edges = np.concatenate(crossings).reshape(-1, 2)
    # Crossings exactly at a sample share one ID, even on different grid edges.
    at_a, at_b = field[edges[:, 0]] == level, field[edges[:, 1]] == level
    edges[at_a, 1] = edges[at_a, 0]
    edges[at_b, 0] = edges[at_b, 1]
    edges.sort(axis=1)
    # Encode endpoint pairs as integers: NumPy's row-wise structured sort is much slower.
    keys, inverse = np.unique(edges[:, 0] * values.size + edges[:, 1], return_inverse=True)
    edges = np.column_stack((keys // values.size, keys % values.size))
    triangles = inverse.reshape(-1, 3)
    a, b = edges.T
    t = np.divide(level - field[a], field[b] - field[a], out=np.zeros(len(a)), where=a != b)
    grid_a = np.array(np.unravel_index(a, values.shape)).T
    grid_b = np.array(np.unravel_index(b, values.shape)).T
    grid_positions = grid_a + t[:, None] * (grid_b - grid_a)
    vertices = origin + grid_positions * step
    points = vertices[triangles]
    faces = np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0])
    keep = np.any(faces != 0, axis=1)
    triangles, faces = triangles[keep], faces[keep]
    if not len(triangles):
        return _empty(sign)
    used, inverse = np.unique(triangles, return_inverse=True)
    vertices, grid_positions = vertices[used], grid_positions[used]
    triangles = inverse.reshape(-1, 3)

    if gradient is None:
        normals = np.column_stack(
            [
                map_coordinates(
                    component, grid_positions.T, order=1, mode="nearest", prefilter=False
                )
                for component in np.gradient(values, *step)
            ]
        )
    else:
        normals = np.asarray(gradient(vertices), dtype=float)
        if normals.shape != vertices.shape or not np.isfinite(normals).all():
            raise ValueError("gradient must return finite vectors with shape (n, 3)")
    normals = -sign * normals
    lengths = np.linalg.norm(normals, axis=1)
    zero = lengths == 0
    if zero.any():
        fallback = np.zeros_like(normals)
        fallback[triangles.ravel()] = np.repeat(faces, 3, axis=0)
        normals[zero] = fallback[zero]
        lengths = np.linalg.norm(normals, axis=1)
    normals /= lengths[:, None]
    return Mesh(vertices, normals, triangles, sign)


def upsample(values, factor: int) -> np.ndarray:
    """Trilinearly refine to (n-1)*factor+1 samples, preserving grid points.

    ``factor`` is a positive integer. The caller's origin stays unchanged and
    its per-axis step becomes ``step / factor``.
    """
    values = _values(values)
    if isinstance(factor, (bool, np.bool_)) or not isinstance(factor, Integral) or factor < 1:
        raise ValueError("factor must be a positive integer")
    if factor == 1 or not values.size:
        return values.copy()
    shape = (np.array(values.shape) - 1) * factor + 1
    result = zoom(values, shape / values.shape, order=1, prefilter=False, grid_mode=False)
    result[::factor, ::factor, ::factor] = values
    return result


def enclosed_level(values, fraction: float) -> float:
    """Isovalue c whose region ``|values| >= c`` holds ``fraction`` of ``sum(values**2)``.

    Every sample of a uniform grid has the same volume, so for a sampled orbital this is the
    boundary surface enclosing that share of the sampled probability (boundary samples get
    full rather than trapezoidal weight; their density should be negligible). One c serves
    both signs, ``enclosed_level(k * values) == abs(k) * enclosed_level(values)``, so fields
    of different amplitude or extent are compared by enclosed probability, not by one number.
    """
    values = _values(values)
    if isinstance(fraction, bool) or not 0 < fraction < 1:
        raise ValueError("fraction must lie strictly between 0 and 1")
    peak = np.abs(values).max(initial=0.0)
    if peak == 0:
        raise ValueError("values must not vanish everywhere")
    density = np.sort((values.ravel() / peak) ** 2)[::-1]  # scaled: no overflow or underflow
    cumulative = np.cumsum(density)
    index = min(np.searchsorted(cumulative, fraction * cumulative[-1]), len(density) - 1)
    return float(np.sqrt(density[index]) * peak)


def lobes(values, origin, step, level: float, gradient=None) -> tuple[Mesh, Mesh]:
    """Return positive and negative lobe meshes, in that order."""
    return (
        mesh(values, origin, step, level, +1, gradient),
        mesh(values, origin, step, level, -1, gradient),
    )
