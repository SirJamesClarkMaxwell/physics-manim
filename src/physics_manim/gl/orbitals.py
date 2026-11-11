"""Orbital isosurfaces using ManimGL's existing surface shader."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from manimlib import Group, Surface, UpdateFromAlphaFunc

from physics_manim.core.isosurface import Mesh, enclosed_level, lobes
from physics_manim.core.quantum_chem import (
    Grid,
    Orbital,
    evaluate,
    interpolate_coefficients,
    normalize,
    overlap_matrix,
)


class MeshSurface(Surface):
    """Indexed mesh in Å, mapped by ``(position - origin) * scale``.

    ManimGL draws surfaces in mobject order with the depth test on and depth writes on, so a
    translucent surface drawn first hides every surface behind it instead of blending. Opaque
    surfaces are exact in any order. For several translucent lobes use ``merged_lobes``: one
    mesh sorted with ``always_sort_to_camera(camera)`` orders all triangles back to front.
    """

    def __init__(self, mesh: Mesh, *, scale=1.0, origin=(0, 0, 0), **kwargs):
        self.scale_factor = float(scale)
        self.origin = np.asarray(origin, dtype=float)
        if not np.isfinite(self.scale_factor) or self.scale_factor <= 0:
            raise ValueError("scale must be positive and finite")
        if self.origin.shape != (3,) or not np.isfinite(self.origin).all():
            raise ValueError("origin must contain three finite coordinates")
        super().__init__(resolution=(0, 0), **kwargs)
        self.set_mesh(mesh)

    def init_points(self):
        pass

    def align_data_and_family(self, mobject):
        """A Transform moves the vertices of one topology only: another triangle list cannot
        be interpolated, so it is refused before the animation starts."""
        if isinstance(mobject, MeshSurface) and not np.array_equal(
            mobject.triangle_indices, self.triangle_indices
        ):
            raise NotImplementedError(
                "Transform between meshes of different topology; remesh instead "
                "(OrbitalSurface.set_orbital, Hybridize, CombineOrbitals) or cross-fade"
            )
        return super().align_data_and_family(mobject)

    def become(self, mobject, match_updaters=False):
        super().become(mobject, match_updaters)
        if isinstance(mobject, MeshSurface):
            self.triangle_indices = mobject.triangle_indices.copy()
            self.mesh = mobject.mesh
        return self

    def get_opacity(self) -> float:
        """An empty lobe (1s has no negative one) reports the opacity ManimGL keeps for it in
        ``_data_defaults``, which its vertices take once it has some."""
        data = self.data if len(self.data) else self._data_defaults
        return float(data["rgba"][0, 3])

    @Surface.affects_data
    def pointwise_become_partial(self, smobject, a: float, b: float, axis=None):
        """The triangles from fraction ``a`` to ``b`` of the mesh's list (ShowCreation sweeps
        through the grid the mesher walked), all vertices kept."""
        triangles = smobject.triangle_indices.reshape(-1, 3)
        start, end = (round(len(triangles) * t) for t in (max(a, 0), min(b, 1)))
        self.set_data(smobject.data)
        self.triangle_indices = triangles[start:end].ravel().copy()
        return self

    @Surface.affects_data
    def set_mesh(self, mesh: Mesh):
        """Replace geometry and indices, retaining the surface's style and identity."""
        vertices, normals, triangles = mesh.vertices, mesh.normals, mesh.triangles
        if (
            vertices.ndim != 2
            or vertices.shape[1:] != (3,)
            or normals.shape != vertices.shape
            or not np.isfinite(vertices).all()
            or not np.isfinite(normals).all()
            or triangles.ndim != 2
            or triangles.shape[1:] != (3,)
            or not np.issubdtype(triangles.dtype, np.integer)
            or np.any(triangles < 0)
            or np.any(triangles >= len(vertices))
        ):
            raise ValueError("mesh must have finite vertices/normals and valid triangle indices")
        lengths = np.linalg.norm(normals, axis=1)
        if np.any(lengths == 0):
            raise ValueError("mesh normals must be nonzero")
        normals = normals / lengths[:, None]
        axes = np.eye(3)[np.argmin(np.abs(normals), axis=1)]
        u = np.cross(axes, normals)
        u /= np.linalg.norm(u, axis=1)[:, None]
        v = np.cross(normals, u)
        self.set_points((vertices - self.origin) * self.scale_factor)
        # The shader falls back below |cross(du, dv)| = 1e-10.
        self.data["du_point"] = self.data["point"] + 0.01 * u
        self.data["dv_point"] = self.data["point"] + 0.01 * v
        self.triangle_indices = triangles.ravel().copy()
        self.mesh = mesh
        return self


class OrbitalSurface(Group):
    """Positive/negative isosurfaces of a real orbital on an explicit Å grid.

    ``level`` has the field's units (Å**(-3/2) for normalized orbitals).
    ``scale`` and ``origin`` follow Structure.point. Remeshing uses this mapping,
    so supply it instead of shifting/scaling the group before an animation.
    Normals use central differences of the analytic field at mesh vertices.
    """

    def __init__(
        self,
        orbital: Orbital,
        grid: Grid,
        level: float,
        *,
        colors=("#3399FF", "#FF8833"),
        opacity=1.0,
        scale=1.0,
        origin=(0, 0, 0),
        **kwargs,
    ):
        if len(colors) != 2:
            raise ValueError("colors must contain the positive and negative lobe colors")
        if not np.isfinite(opacity) or not 0 <= opacity <= 1:
            raise ValueError("opacity must be in [0, 1]")
        if not np.isfinite(level) or level <= 0:
            raise ValueError("level must be positive and finite")
        self.grid, self.level = grid, level
        self.sample_points = grid.points()
        empty = Mesh(np.empty((0, 3)), np.empty((0, 3)), np.empty((0, 3), dtype=int), 1)
        surfaces = [
            MeshSurface(empty, color=color, opacity=opacity, scale=scale, origin=origin)
            for color in colors
        ]
        super().__init__(*surfaces, **kwargs)
        self.positive, self.negative = surfaces
        self.set_orbital(orbital)

    def set_orbital(self, orbital: Orbital):
        """Evaluate and remesh both lobes, retaining their mobject identities and styles."""
        values = evaluate(orbital, self.sample_points)
        if np.iscomplexobj(values) and np.any(values.imag != 0):
            raise ValueError("signed lobe surfaces require a real orbital")

        def gradient(points):
            h = min(self.grid.step) * 0.01
            return np.column_stack(
                [
                    (
                        evaluate(orbital, points + axis * h) - evaluate(orbital, points - axis * h)
                    ).real
                    / (2 * h)
                    for axis in np.eye(3)
                ]
            )

        meshes = lobes(values.real, self.grid.origin, self.grid.step, self.level, gradient)
        for surface, source in zip((self.positive, self.negative), meshes):
            surface.set_mesh(source)
        self.orbital = orbital
        return self

    def always_sort_to_camera(self, camera):
        """Sort triangles within each lobe. Translucent lobes still hide each other through
        the depth buffer (see MeshSurface); draw them opaque or through ``merged_lobes``."""
        for surface in (self.positive, self.negative):
            surface.always_sort_to_camera(camera)
        return self


def merged_lobes(*lobes: MeshSurface, opacity: float = 0.4) -> MeshSurface:
    """One translucent mesh holding ``lobes`` (e.g. ``surface.positive``) as displayed.

    For lobes that overlap in space, such as the major lobes of a hybrid set, which enclose the
    other hybrids' minor lobes: add opaque lobes first, then this mesh, and sort it with
    ``always_sort_to_camera`` so that every triangle of every lobe is drawn back to front.
    The result is a snapshot in scene coordinates (current points, normals from the drawn
    tangents, per-vertex colours, current triangles) with ``opacity`` everywhere.
    """
    if not np.isfinite(opacity) or not 0 <= opacity <= 1:
        raise ValueError("opacity must be in [0, 1]")
    parts = [lobe for lobe in lobes if lobe.get_num_points() and len(lobe.triangle_indices)]
    if not parts:
        raise ValueError("merged_lobes needs at least one non-empty lobe")
    offsets = np.cumsum([0] + [lobe.get_num_points() for lobe in parts])
    mesh = Mesh(
        np.concatenate([lobe.get_points() for lobe in parts]),
        np.concatenate(
            [
                np.cross(
                    lobe.data["du_point"] - lobe.data["point"],
                    lobe.data["dv_point"] - lobe.data["point"],
                )
                for lobe in parts
            ]
        ),
        np.concatenate(
            [lobe.triangle_indices.reshape(-1, 3) + o for lobe, o in zip(parts, offsets)]
        ),
        1,
    )
    result = MeshSurface(mesh)
    rgba = np.concatenate([lobe.data["rgba"] for lobe in parts])
    rgba[:, 3] = opacity
    result.set_rgba_array(rgba)
    return result


@dataclass(frozen=True)
class Samples:
    """psi of one orbital on an endpoint-inclusive grid; ``peak`` also counts the values at
    the centres, so an s orbital's cusp does not depend on where the grid points fall."""

    grid: Grid
    values: np.ndarray
    peak: float

    def coarse(self) -> Samples:
        """Every second sample (a quick preview while a slider is dragged)."""
        values = self.values[::2, ::2, ::2]
        grid = Grid(self.grid.origin, tuple(2 * s for s in self.grid.step), values.shape)
        return Samples(grid, values, self.peak)


_EXTENTS: dict = {}  # shape -> last covering margin, shared by preview and final grids
_SAMPLES: dict = {}  # (orbital, resolution, step) -> Samples; the latest few


def sample_orbital(orbital: Orbital, resolution: int | None, step: float | None) -> Samples:
    """psi on a cube around the orbital's centres: ``resolution`` points along its longest
    side (or ``step`` Å apart). As in Defect-Studio the box reaches where |psi| has fallen to
    2% of its peak (SuggestOrbitalExtent), growing until no face carries more."""
    key = (orbital, resolution, step)
    if key in _SAMPLES:
        return _SAMPLES[key]
    centres = np.array([atom.centre for atom, _ in orbital.terms])
    peak_at_centres = np.abs(evaluate(orbital, centres)).max()
    # Hydrogenic radii scale as n²/Z; keep compact high-Z orbitals resolved too.
    margin = min(3.0, max(3.0 * atom.n**2 / atom.z for atom, _ in orbital.terms))
    coefficients = np.asarray([c for _, c in orbital.terms])
    shape = (
        tuple(a for a, _ in orbital.terms),
        tuple(np.round(np.abs(coefficients) / np.linalg.norm(coefficients), 12)),
    )
    # Reuse only a starting bound: the final grid still checks every face below.
    margin = _EXTENTS.get(shape, margin)
    for _ in range(8):
        span = np.ptp(centres, axis=0).max() + 2 * margin
        spacing = span / (resolution - 1) if resolution else max(step, span / 100)
        grid = Grid.around(centres, margin, spacing)
        values = evaluate(orbital, grid).real
        peak = max(np.abs(values).max(), peak_at_centres)
        faces = np.concatenate(
            [values[[0, -1]].ravel(), values[:, [0, -1]].ravel(), values[:, :, [0, -1]].ravel()]
        )
        if np.abs(faces).max() <= 0.02 * peak:
            break
        margin *= 1.4
    if len(_EXTENTS) >= 16:
        _EXTENTS.pop(next(iter(_EXTENTS)))
    _EXTENTS[shape] = margin
    if len(_SAMPLES) >= 16:
        _SAMPLES.pop(next(iter(_SAMPLES)))
    _SAMPLES[key] = Samples(grid, values, float(peak))
    return _SAMPLES[key]


def orbital_level(samples: Samples, isovalue: float | None, iso) -> float:
    """The drawn |psi|: an absolute isovalue, the level enclosing ``iso.value`` of the sampled
    probability, or ``iso.value`` of the peak."""
    if isovalue is not None:
        return isovalue
    if iso.mode == "enclosed":
        return enclosed_level(samples.values, iso.value)
    return iso.value * samples.peak


def signed_mesh(samples: Samples, level: float, smooth: bool = True) -> tuple[Mesh, np.ndarray]:
    """Both lobes as one mesh, and each vertex's sign (+1 positive lobe, -1 negative).
    ``smooth=False`` gives every triangle its own vertices and face normal (flat shading)."""
    parts = lobes(samples.values, samples.grid.origin, samples.grid.step, level)
    offsets = np.cumsum([0] + [len(p.vertices) for p in parts])
    vertices = np.concatenate([p.vertices for p in parts])
    normals = np.concatenate([p.normals for p in parts])
    triangles = np.concatenate([p.triangles + o for p, o in zip(parts, offsets)])
    signs = np.repeat([1, -1], [len(p.vertices) for p in parts])
    if not smooth and len(triangles):
        corners = vertices[triangles]
        face = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
        face /= np.maximum(np.linalg.norm(face, axis=1), 1e-30)[:, None]
        # outward like the smooth normals: flip faces that point against them
        face *= np.sign(np.einsum("ij,ij->i", face, normals[triangles].sum(axis=1)))[:, None]
        vertices, signs = corners.reshape(-1, 3), signs[triangles].ravel()
        normals = np.repeat(face, 3, axis=0)
        triangles = np.arange(len(vertices)).reshape(-1, 3)
    return Mesh(vertices, normals, triangles.astype(int), 1), signs


def paint_signed(surface: MeshSurface, signs: np.ndarray, colors, opacity: float) -> None:
    """Per-vertex colours by lobe sign: ``colors`` = (positive, negative) RGB in [0, 1]."""
    rgba = np.empty((len(signs), 4))
    rgba[:, :3] = np.where((signs > 0)[:, None], colors[0], colors[1])
    rgba[:, 3] = opacity
    surface.set_rgba_array(rgba)


class ShowOrbital(UpdateFromAlphaFunc):
    """Reveal a normalized orbital by fading its remeshed lobes into view.

    The field keeps unit norm: appearance is controlled by opacity, since a
    normalized coefficient interpolation cannot start at the zero function.
    """

    def __init__(self, mobject: OrbitalSurface, **kwargs):
        S = overlap_matrix([mobject.orbital], mobject.grid)
        factor = normalize([1.0], S)[0]
        orbital = Orbital(tuple((a, factor * c) for a, c in mobject.orbital.terms))
        opacities = [surface.get_opacity() for surface in mobject.submobjects]

        def update(mob, alpha):
            alpha = self.rate_func(self.time_spanned_alpha(alpha))
            mob.set_orbital(orbital)
            for surface, opacity in zip(mob.submobjects, opacities):
                surface.set_opacity(alpha * opacity)

        super().__init__(mobject, update, **kwargs)


class Hybridize(UpdateFromAlphaFunc):
    """Interpolate an atomic expansion into a directed hybrid (e.g. 2s → sp3).

    Supply a target from core.quantum_chem.hybrid; both expansions share the
    union of their atomic bases. Each frame is normalized on the mobject's grid.
    """

    def __init__(self, mobject: OrbitalSurface, target: Orbital, **kwargs):
        basis = list(dict.fromkeys(a for item in (mobject.orbital, target) for a, _ in item.terms))
        coefficients = []
        for item in (mobject.orbital, target):
            coefficients.append([sum(c for a, c in item.terms if a == atom) for atom in basis])
        S = overlap_matrix([Orbital(((a, 1.0),)) for a in basis], mobject.grid)
        # Validate endpoints before the animation can change the visible object.
        interpolate_coefficients(*coefficients, 0, S)

        def update(mob, alpha):
            t = self.rate_func(self.time_spanned_alpha(alpha))
            coeffs = interpolate_coefficients(*coefficients, t, S)
            mob.set_orbital(Orbital(tuple(zip(basis, coeffs))))

        super().__init__(mobject, update, **kwargs)


class CombineOrbitals(Hybridize):
    """Grow phi_A ± phi_B from phi_A, including the sampled inter-centre overlap.

    ``antibonding=True`` chooses subtraction. Relative phases of the supplied
    orbitals define bonding/antibonding; point directed hybrids toward each other.
    For sigma, pi, delta... pairs, show ``bond.first`` and pass ``bond.second`` from
    core.quantum_chem.bond_orbitals, which carries the bonding sign.
    """

    def __init__(self, mobject: OrbitalSurface, other: Orbital, *, antibonding=False, **kwargs):
        sign = -1 if antibonding else 1
        target = Orbital(mobject.orbital.terms + tuple((a, sign * c) for a, c in other.terms))
        super().__init__(mobject, target, **kwargs)
