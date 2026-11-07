"""ManimGL mobject for a structure (SPEC D13, D19): atoms, vacancies and bonds styled by D23."""

from __future__ import annotations

import itertools

import numpy as np
from manimlib import Group, Line, Line3D, Mobject, SGroup, Sphere, Surface, SurfaceMesh, VGroup
from manimlib.utils.color import rgb_to_hex

from physics_manim.core import structure as core
from physics_manim.core.config import SceneConfig
from physics_manim.core.style import (
    StyleSheet,
    package_layer,
    paint_at,
    pattern_segments,
)

# ponytail: one Surface per atom and per bond piece; measured fast enough for 1000 atoms with a
# moving camera (reports/B1.md). Merge into one mesh only if larger scenes need it.
SPHERE_RESOLUTION = (24, 12)
BOND_RESOLUTION = (12, 2)
LINE_WIDTH_PER_UNIT = 100  # manimgl stroke width per scene unit of line thickness


def _hex(rgb) -> str:
    return rgb_to_hex(np.clip(np.asarray(rgb, dtype=float), 0, 1))


class _Triangle(Surface):
    """Flat triangle as a manimgl surface (polyhedron faces)."""

    def __init__(self, p0, p1, p2, **kwargs):
        self.corners = [np.asarray(p, dtype=float) for p in (p0, p1, p2)]
        super().__init__(u_range=(1e-3, 1.0), v_range=(0.0, 1.0), resolution=(2, 2), **kwargs)

    def uv_func(self, u, v):
        p0, p1, p2 = self.corners
        return p0 + u * ((1 - v) * p1 + v * p2 - p0)


_CUBE = np.array(list(itertools.product((-1, 1), repeat=3)), dtype=float) / np.sqrt(3)
_CUBE_FACES = []
for axis, sign in itertools.product(range(3), (-1, 1)):
    face = [i for i, corner in enumerate(_CUBE) if np.sign(corner[axis]) == sign]
    a, b, c, d = face  # corners of one face in product order: a-b-d-c around the square
    _CUBE_FACES += [(a, b, d), (a, d, c)]
_OCTAHEDRON = np.vstack([np.eye(3), -np.eye(3)])
_OCTAHEDRON_FACES = [
    (i, j, k) for i in (0, 3) for j in (1, 4) for k in (2, 5)
]  # one vertex from each axis pair
_TETRAHEDRON = np.array([(1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)], dtype=float) / np.sqrt(
    3
)
_TETRAHEDRON_FACES = list(itertools.combinations(range(4), 3))
_POLYHEDRA = {
    "cube": (_CUBE, _CUBE_FACES),
    "octahedron": (_OCTAHEDRON, _OCTAHEDRON_FACES),
    "tetrahedron": (_TETRAHEDRON, _TETRAHEDRON_FACES),
}


def _polyhedron(shape: str, radius: float, color: str) -> SGroup:
    """Polyhedron with circumradius ``radius``, centred at the origin."""
    vertices, faces = _POLYHEDRA[shape]
    vertices = vertices * radius
    return SGroup(*[_Triangle(*vertices[list(f)], color=color) for f in faces])


def _polyhedron_edges(shape: str, radius: float, color: str) -> VGroup:
    vertices, faces = _POLYHEDRA[shape]
    vertices = vertices * radius
    edges = {tuple(sorted(e)) for f in faces for e in itertools.combinations(f, 2)}
    if shape == "cube":  # drop the face diagonals of the triangulation
        edges = {e for e in edges if np.isclose(np.ptp(_CUBE[list(e)], axis=0).sum() * 3**0.5, 2)}
    return VGroup(*[Line(vertices[i], vertices[j], stroke_color=color) for i, j in edges])


class Structure(Group):
    """A structure as a ManimGL mobject: one submobject per site and per bond.

    ``scale`` is scene units per Å; the cell centre (or, without a cell, the centroid) sits at
    the scene origin. Bonds that cross the cell boundary reach the image position without
    drawing the image atom; ``periodic_bonds=False`` leaves them out of the picture (the model
    keeps them). ``atom(id)`` and ``bond(key)`` return the submobjects; animations in
    :mod:`physics_manim.gl.animations` change the model and the mobjects together.
    """

    def __init__(
        self,
        model: core.Structure,
        sheet: StyleSheet | None = None,
        rules: core.BondRules | None = None,
        scale: float = 0.5,
        origin=None,
        periodic_bonds: bool = True,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.model = model
        self.periodic_bonds = periodic_bonds
        self.sheet = sheet or StyleSheet((package_layer(),))
        self.rules = rules or core.BondRules()
        self.scale_factor = scale
        if origin is None:
            if model.cell is not None:
                origin = np.array(model.cell).sum(axis=0) / 2
            else:
                origin = np.mean([site.position for site in model.sites], axis=0)
        self.origin = np.asarray(origin, dtype=float)
        self.atoms: dict[int, Mobject] = {}
        self.bonds: dict[core.BondKey, Mobject] = {}
        for site in model.sites:
            self.atoms[site.id] = self.make_site(site)
        for bond in self.all_bonds(model):
            self.bonds[bond.key] = self.make_bond(model, bond)
        self.add(*self.atoms.values(), *self.bonds.values())

    @classmethod
    def from_config(cls, config: SceneConfig, base: bool = False, **kwargs) -> Structure:
        """Mobject for ``config.structure()`` (or ``config.base()``) with the config's style."""
        model = config.base() if base else config.structure()
        return cls(model, sheet=config.style_sheet(), rules=config.bonds, **kwargs)

    # --- model ↔ scene ---------------------------------------------------------------------

    def point(self, position) -> np.ndarray:
        """Scene point of a Cartesian position in Å."""
        return (np.asarray(position, dtype=float) - self.origin) * self.scale_factor

    def site_point(self, site_id: int) -> np.ndarray:
        return self.point(self.model.site(site_id).position)

    def atom(self, site_id: int) -> Mobject:
        return self.atoms[site_id]

    def bond(self, key: core.BondKey) -> Mobject:
        return self.bonds[core.canonical_bond_key(*key)]

    def bonds_of(self, site_id: int) -> list[core.BondKey]:
        return [key for key in self.bonds if site_id in key[:2]]

    def all_bonds(self, model: core.Structure) -> tuple[core.Bond, ...]:
        bonds = model.bonds(self.rules) + model.vacancy_bonds(self.rules)
        if not self.periodic_bonds:
            bonds = tuple(b for b in bonds if not any(b.shift))
        return bonds

    # --- builders ------------------------------------------------------------------------------

    def make_site(self, site: core.Site) -> Mobject:
        style = self.sheet.site(site)
        if style.visible is False:
            return Group()
        radius = style.radius * self.scale_factor
        color = _hex(style.color)
        opacity = style.opacity if style.opacity is not None else 1.0
        if style.mode == "wireframe":
            if style.shape == "sphere":
                body = Sphere(radius=radius, resolution=SPHERE_RESOLUTION)
                mob = SurfaceMesh(body, resolution=(9, 7), stroke_color=color, stroke_width=1.5)
            else:
                mob = _polyhedron_edges(style.shape, radius, color)
            mob.set_stroke(opacity=opacity)
        else:
            if style.shape == "sphere":
                mob = Sphere(radius=radius, resolution=SPHERE_RESOLUTION, color=color)
            else:
                mob = _polyhedron(style.shape, radius, color)
            mob.set_opacity(opacity)
        mob.move_to(self.point(site.position))
        return mob

    def make_bond(self, model: core.Structure, bond: core.Bond) -> Mobject:
        style = self.sheet.bond(model, bond)
        if style.visible is False:
            return Group()
        start = self.point(model.site(bond.a).position)
        vector = model.bond_vector(*bond.key) * self.scale_factor
        paint = self.sheet.bond_paint(model, bond)
        breaks = sorted({t for t, _ in paint})
        opacity = style.opacity if style.opacity is not None else 1.0
        radius = style.radius * self.scale_factor
        pieces = []
        for t0, t1, kind in pattern_segments(style.pattern or "solid", bond.length, style.radius):
            if kind == "dot":
                mid = (t0 + t1) / 2
                dot = Sphere(radius=radius, resolution=(12, 6), color=_hex(paint_at(paint, mid)))
                pieces.append(dot.move_to(start + mid * vector).set_opacity(opacity))
                continue
            # Cut the dash at colour stops so each piece blends linearly between its ends.
            cuts = [t0, *[t for t in breaks if t0 < t < t1], t1]
            for s0, s1 in itertools.pairwise(cuts):
                c0 = paint_at(paint, s0)
                c1 = paint_at(paint, s1 - 1e-9) if s1 > s0 else c0
                pieces.append(
                    self._piece(
                        style.shape,
                        start + s0 * vector,
                        start + s1 * vector,
                        radius,
                        c0,
                        c1,
                        opacity,
                    )
                )
        return Group(*pieces)

    @staticmethod
    def _piece(shape, p0, p1, radius, c0, c1, opacity) -> Mobject:
        if shape == "line":
            line = Line(p0, p1)
            line.set_stroke([_hex(c0), _hex(c1)], width=2 * radius * LINE_WIDTH_PER_UNIT)
            return line.set_stroke(opacity=opacity)
        cylinder = Line3D(p0, p1, width=2 * radius, resolution=BOND_RESOLUTION)
        if np.allclose(c0, c1):
            cylinder.set_color(_hex(c0))
        else:
            axis = p1 - p0
            s = np.clip((cylinder.get_points() - p0) @ axis / (axis @ axis), 0, 1)[:, None]
            rgb = np.asarray(c0) * (1 - s) + np.asarray(c1) * s
            cylinder.set_rgba_array(np.hstack([rgb, np.ones((len(rgb), 1))]))
        return cylinder.set_opacity(opacity)

    # --- state changes used by animations ---------------------------------------------------

    def replace_model(self, model: core.Structure) -> dict:
        """Switch to ``model``; build mobjects for changed sites and bonds without adding them.

        Returns old and new mobjects keyed by site ID and bond key so an animation can move
        between them; call :meth:`commit` with the result when the animation ends.
        """
        old_bonds = {b.key for b in self.all_bonds(self.model)}
        new_bonds = {b.key: b for b in self.all_bonds(model)}
        changed_sites = [s.id for s in model.sites if s != self.model.site(s.id)]
        touched = {k for k in old_bonds | set(new_bonds) if set(k[:2]) & set(changed_sites)}
        change = {
            "model": model,
            "old_sites": {i: self.atoms[i] for i in changed_sites},
            "new_sites": {i: self.make_site(model.site(i)) for i in changed_sites},
            "old_bonds": {k: self.bonds[k] for k in touched if k in old_bonds},
            "new_bonds": {
                k: self.make_bond(model, new_bonds[k]) for k in touched if k in new_bonds
            },
        }
        return change

    def commit(self, change: dict) -> None:
        self.model = change["model"]
        self.remove(*change["old_sites"].values(), *change["old_bonds"].values())
        for key in change["old_bonds"]:
            self.bonds.pop(key, None)
        self.atoms.update(change["new_sites"])
        self.bonds.update(change["new_bonds"])
        self.add(*change["new_sites"].values(), *change["new_bonds"].values())
