"""ManimGL mobject for a structure (SPEC D13, D19): atoms, vacancies and bonds styled by D23."""

from __future__ import annotations

import itertools
import math
import subprocess
import tempfile
from dataclasses import replace
from functools import cache, lru_cache
from pathlib import Path

import numpy as np
from manimlib import (
    WHITE,
    Circle,
    Cylinder,
    DashedVMobject,
    Group,
    Line,
    Mobject,
    SGroup,
    Sphere,
    Surface,
    SurfaceMesh,
    Tex,
    Text,
    VGroup,
    VMobject,
)
from manimlib.constants import FRAME_HEIGHT
from manimlib.utils.color import hex_to_rgb, rgb_to_hex
from manimlib.utils.space_ops import z_to_vector
from manimlib.utils.tex_file_writing import get_full_tex, get_tex_config

from physics_manim.core import structure as core
from physics_manim.core.config import (
    BondOrbital,
    Combination,
    Hybrid,
    PresetOrbital,
    SceneConfig,
    Towards,
    measurement_value,
)
from physics_manim.core.lattice import DISTANCE as LATTICE_DISTANCE
from physics_manim.core.lattice import closed_cell
from physics_manim.core.quantum_chem import Grid, Orbital, evaluate, orbitals_from_config
from physics_manim.core.style import (
    StyleLayer,
    StyleSheet,
    global_layer,
    orbital_drawing,
    package_layer,
    paint_at,
    pattern_segments,
)
from physics_manim.core.volumes import HideVolume, covered

# ponytail: one Surface per atom and per bond piece; measured fast enough for 1000 atoms with a
# moving camera (reports/B1.md). Merge into one mesh only if larger scenes need it.
SPHERE_RESOLUTION = (24, 12)
BOND_RESOLUTION = (12, 2)
LINE_WIDTH_PER_UNIT = 100  # manimgl stroke width per scene unit of line thickness
# Outline dashes around the circumference: (number of dashes, share of each period drawn).
OUTLINE_DASHES = {"dashed": (20, 0.6), "dotted": (40, 0.18), "dashdot": (28, 0.4)}
LABEL_MIN_HEIGHT = 0.22  # scene units


LATEX_TIMEOUT = 60  # seconds per compiler run
# Orbitals of the config (F2a), as both lobes' isosurfaces. The level is |psi| in
# Å^-3/2 where a lobe is drawn; the grid covers the orbital's centres with a margin.
ORBITAL_LEVEL = 0.1
ORBITAL_COLORS = ((0.2, 0.6, 1.0), (1.0, 0.533, 0.2))  # positive, negative lobe
ORBITAL_OPACITY = 0.55
ORBITAL_MARGIN, ORBITAL_STEP = 3.0, 0.12  # Å


@lru_cache(maxsize=256)
def _latex_to_svg(full_tex: str, compiler: str = "latex") -> str:
    """LaTeX document to SVG through the template's compiler and ``dvisvgm``.

    ponytail: manimgl 1.7.2 calls ``latex -no-pdf``, an option MiKTeX's latex rejects, so labels
    are compiled here with the same preamble; ``-no-pdf`` stays for xelatex, which knows it.
    Drop this once manimgl fixes the call. Runs in a temporary directory, without shell escape
    and with a time limit; that is no sandbox for untrusted LaTeX.
    """
    if compiler == "latex":
        command, output = ["latex"], ".dvi"
    elif compiler == "xelatex":
        command, output = ["xelatex", "-no-pdf"], ".xdv"
    else:
        raise NotImplementedError(f"LaTeX compiler {compiler!r}")
    with tempfile.TemporaryDirectory() as tmp:
        tex = Path(tmp, "label.tex")
        tex.write_text(full_tex, encoding="utf-8")
        run = subprocess.run(
            [*command, "-no-shell-escape", "-interaction=batchmode", "-halt-on-error", tex.name],
            cwd=tmp,
            capture_output=True,
            text=True,
            check=False,
            timeout=LATEX_TIMEOUT,
        )
        log = tex.with_suffix(".log")
        if run.returncode:
            detail = log.read_text(errors="replace")[-600:] if log.exists() else run.stdout[-600:]
            raise RuntimeError(f"LaTeX label failed:\n{detail}")
        svg = subprocess.run(
            ["dvisvgm", tex.with_suffix(output).name, "-n", "-v", "0", "--stdout"],
            cwd=tmp,
            capture_output=True,
            check=True,
            timeout=LATEX_TIMEOUT,
        )
        return svg.stdout.decode("utf-8")


class _Label(Tex):
    """manimgl ``Tex`` compiled through :func:`_latex_to_svg`."""

    def get_svg_string_by_content(self, content: str) -> str:
        compiler, preamble = get_tex_config(self.template)
        full_tex = get_full_tex(content, f"{preamble}\n{self.additional_preamble}")
        return _latex_to_svg(full_tex, compiler)


def _flat(mob: Mobject, offset) -> Mobject:
    """Remember ``mob``'s points (drawn in the xy plane) at ``offset`` from the site centre, in
    camera-plane coordinates, for :func:`_face_camera`."""
    mob.move_to(np.asarray(offset, dtype=float))
    for part in mob.get_family():
        part.flat_points = part.get_points().copy()
    return mob


def _face_camera(group: Mobject) -> None:
    """Turn a site's outline and label to the camera, around the group's own body and at the
    body's current scale. Works on copies too: everything comes from ``group`` itself."""
    body = group.body
    frame = getattr(group, "frame", None)
    rotation = frame.get_orientation().as_matrix() if frame is not None else np.identity(3)
    scale = body.get_width() / group.body_width if group.body_width else 1.0
    centre = body.get_center()
    # Writing the same points again would still mark the whole structure as changed, and
    # manimgl would then re-read every part's data before the next frame.
    state = (rotation.tobytes(), scale, centre.tobytes(), tuple(map(id, group.submobjects)))
    if getattr(group, "faced", None) == (state, _billboard_boxes(group)):
        return  # nothing moved, and nothing else (an animation) moved the billboards
    for billboard in group.submobjects:
        if billboard is body:
            continue
        for part in billboard.get_family():
            flat = getattr(part, "flat_points", None)
            if flat is not None and len(flat) == part.get_num_points():
                part.set_points(flat * scale @ rotation.T + centre)
    group.faced = (state, _billboard_boxes(group))


def _billboard_boxes(group: Mobject) -> tuple[bytes, ...]:
    """Where a site's outline and label are (bounding boxes): changed by anything but
    :func:`_face_camera`, they are faced again."""
    return tuple(b.get_bounding_box().tobytes() for b in group.submobjects if b is not group.body)


@cache
def _unit(kind: str, resolution: tuple[int, int]) -> Surface:
    """Unit sphere, or unit cylinder along z, sampled once per resolution: manimgl samples a
    surface point by point in Python (about 1.7 ms a sphere), a copy takes microseconds."""
    if kind == "sphere":
        return Sphere(radius=1.0, resolution=resolution)
    return Cylinder(height=1.0, radius=1.0, resolution=resolution)


def _from_unit(kind: str, resolution, affine) -> Surface:
    """A copy of the unit surface with ``affine`` applied to its points (and to the nudged
    points manimgl's shader takes normals from)."""
    mob = _unit(kind, resolution).copy()
    for key in mob.pointlike_data_keys:
        mob.data[key] = affine(mob.data[key])
    mob.refresh_bounding_box()
    return mob


def _sphere(radius: float, centre, color: str, resolution=SPHERE_RESOLUTION) -> Surface:
    """``Sphere(radius=radius, resolution=resolution, color=color).move_to(centre)``, from the
    template (the same points: manimgl centres the bounding box of the samples)."""
    middle = _unit("sphere", tuple(resolution)).get_center()
    centre = np.asarray(centre, dtype=float)
    mob = _from_unit("sphere", tuple(resolution), lambda p: radius * (p - middle) + centre)
    mob.radius = radius
    return mob.set_color(color)


def _cylinder(start, end, radius: float, resolution=BOND_RESOLUTION) -> Surface:
    """``Line3D(start, end, width=2 * radius, resolution=resolution)`` from the template, with
    manimgl's steps: scale and stretch about the samples' bounding-box centre, turn the z axis
    onto the line, move to its midpoint."""
    axis = end - start
    middle = _unit("cylinder", tuple(resolution)).get_center()
    stretch = np.array([radius, radius, np.linalg.norm(axis)])
    turn = z_to_vector(axis)
    shift = (start + end) / 2

    def affine(p):
        return (stretch * (p - middle) + middle) @ turn.T + shift

    mob = _from_unit("cylinder", tuple(resolution), affine)
    mob.height, mob.radius, mob.axis = stretch[2], radius, axis
    return mob


def _set_parts(group: Mobject, parts: list[Mobject]) -> None:
    """``group.set_submobjects(parts)`` without manimgl's membership checks, which take
    quadratic time (seconds for a few thousand parts); ``parts`` are distinct."""
    for part in group.submobjects:
        part.parents.remove(group)
    group.submobjects = list(parts)
    for part in group.submobjects:
        part.parents.append(group)
    group.note_changed_family()


def _see_through(mob: Mobject) -> bool:
    return any(
        isinstance(part, Surface) and part.has_points() and part.get_opacity() < 1
        for part in mob.get_family()
    )


def _orbital_grid(orbital: Orbital, level: float) -> Grid:
    """A grid around the orbital's centres wide enough that |psi| on its faces stays below
    half the drawn level (so no lobe is cut open), with about 100 points across."""
    centres = [atom.centre for atom, _ in orbital.terms]
    margin = ORBITAL_MARGIN
    for _ in range(6):
        span = np.ptp(np.array(centres), axis=0).max() + 2 * margin
        grid = Grid.around(centres, margin, max(ORBITAL_STEP, span / 100))
        points = grid.points()
        faces = np.concatenate(
            [points[[0, -1]].reshape(-1, 3), points[:, [0, -1]].reshape(-1, 3)]
            + [points[:, :, [0, -1]].reshape(-1, 3)]
        )
        if np.abs(evaluate(orbital, faces)).max() < level / 2:
            break
        margin *= 1.5
    return grid


def _sort_to(frame):
    """An updater sorting a see-through surface's triangles back to front whenever the
    camera has moved (manimgl draws them in index order)."""
    seen = {}

    def sort(surface) -> None:
        eye = frame.get_implied_camera_location()
        key = (eye.tobytes(), id(surface.triangle_indices), len(surface.triangle_indices))
        if seen.get("key") != key and surface.has_points():
            surface.sort_faces_back_to_front(eye - surface.get_center())
            surface.note_changed_data()
            seen["key"] = key

    return sort


_RESOLVED: dict = {}  # (orbital records, structure) -> orbitals, for editors' rebuilds


def _orbital_kinds(config: SceneConfig) -> dict[str, str]:
    return {r.id: "preset" if isinstance(r, PresetOrbital) else "legacy" for r in config.orbitals}


def _config_orbitals(config: SceneConfig, preview=frozenset()) -> dict[str, Orbital]:
    """The config's orbital records resolved on its structure (a combination's norm takes a
    grid integral): kept for the last few record sets, since an editor rebuilds the view after
    every change and most changes leave the orbitals as they were."""
    if not config.orbitals:
        return {}
    key = (config.orbitals, config.structure(), frozenset(preview))
    if key not in _RESOLVED:
        if len(_RESOLVED) >= 8:
            _RESOLVED.clear()
        _RESOLVED[key] = orbitals_from_config(config, preview=preview)
    return _RESOLVED[key]


def _draw_rank(mob: Mobject, is_site: bool) -> tuple[bool, bool]:
    """Sort key of the draw order: opaque bonds, opaque sites, see-through bonds, see-through
    sites (a vacancy encloses the ends of its bonds)."""
    return _see_through(mob), is_site


def _hex(rgb) -> str:
    return rgb_to_hex(np.clip(np.asarray(rgb, dtype=float), 0, 1))


@lru_cache(maxsize=1024)
def _rgb(rgb: tuple[float, float, float]) -> np.ndarray:
    """The colour manimgl stores for ``set_color(_hex(rgb))`` (8 bits a channel)."""
    return hex_to_rgb(_hex(rgb))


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
    the scene origin. Pass the scene's ``frame`` so outlines and labels keep facing the camera.
    ``style`` is the project's style layer, over the package's and the user's global style
    (D23); ``sheet`` replaces the whole stack. ``volumes`` are hide volumes (D24): a mask over
    the style, so a site they cover is not drawn whatever its style says, nor are its bonds.
    Each volume is drawn in its saved state, or with ``start_volumes=True`` in the state it
    animates from (:class:`~physics_manim.gl.animations.MoveHideVolume` then moves it).
    Bonds that cross the cell boundary reach the image position without
    drawing the image atom; ``periodic_bonds=False`` leaves them out of the picture (the model
    keeps them). ``atom(id)`` and ``bond(key)`` return the submobjects; animations in
    :mod:`physics_manim.gl.animations` change the model and the mobjects together.
    ``measurements`` are config pins, drawn last as camera-facing text without depth testing.
    """

    def __init__(
        self,
        model: core.Structure,
        sheet: StyleSheet | None = None,
        rules: core.BondRules | None = None,
        scale: float = 0.5,
        origin=None,
        periodic_bonds: bool = True,
        frame=None,
        *,
        style: StyleLayer | None = None,
        volumes: tuple[HideVolume, ...] = (),
        start_volumes: bool = False,
        reuse: Structure | None = None,
        orbitals: dict[str, Orbital] | None = None,
        orbital_kinds: dict[str, str] | None = None,
        orbital_preview=(),
        detached_orbitals: bool = False,
        periodic_images: bool = False,
        measurements=(),
        measurement_resolution=None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.model = model
        # "preset" for the Defect-Studio orbital records (F6e); other kinds keep their F2 look
        self.orbital_kinds = dict(orbital_kinds or {})
        self.orbital_preview = set(orbital_preview)  # drawn from every second sample (drags)
        # An editor draws the orbitals as mobjects of their own: manimgl reads the data of a
        # whole family again when any part changes, so an orbital being edited would make it
        # read every atom and bond each frame (F6e: ~12 ms on 64 ions).
        self.detached_orbitals = detached_orbitals
        # Image atoms on the cell's far faces and at the far ends of bonds across them (an
        # extension of Defect-Studio, which completes the cell only in its creation previews).
        self.periodic_images = periodic_images
        self.volumes = tuple(volumes)  # definitions, with their start values
        # where each volume is now (no start values): the mask comes from these
        self.volume_states = {
            v.name: v.started() if start_volumes else replace(v, start=None) for v in volumes
        }
        self.masked = covered(model, self.volume_states.values())  # site IDs the volumes hide
        self.periodic_bonds = periodic_bonds
        self.frame = frame  # the scene's camera frame; outlines and labels turn to face it
        from manimlib.config import manim_config

        self.measurement_resolution = measurement_resolution or manim_config.camera.resolution
        self.measurements = tuple(measurements)
        self.measurement_labels = Group()
        if sheet is not None and style is not None:
            raise ValueError("pass either style (one layer) or sheet (the whole stack)")
        if sheet is None:
            sheet = StyleSheet((package_layer(), global_layer(), style or StyleLayer()))
        self.sheet = sheet
        self.rules = rules or core.BondRules()
        self.scale_factor = scale
        self.origin = np.asarray(model.centre() if origin is None else origin, dtype=float)
        self.atoms: dict[int, Mobject] = {}
        self.bonds: dict[core.BondKey, Mobject] = {}
        self._spare = self._spare_parts(reuse)
        self._settle = []  # changes to parts taken over, made once every part is built
        for site in model.sites:
            self.atoms[site.id] = self.make_site(site)
        inputs = (model, self.rules, periodic_bonds)  # all the bond search depends on
        found = getattr(reuse, "found_bonds", None)
        if found is None or found[0] != inputs:
            found = (inputs, self.all_bonds(model))
        self.found_bonds = found
        # (site ID, lattice shift) -> image atom; (bond key, shift of its first end) -> bond
        self.images: dict[tuple[int, tuple[int, int, int]], Mobject] = {}
        self.image_bonds: dict[tuple, Mobject] = {}
        shifts = []
        if periodic_images and model.cell is not None and any(model.pbc):
            shifts = self.image_shifts(model)
        drawn = {(s.id, (0, 0, 0)) for s in model.sites} | set(shifts)
        for bond in found[1]:
            # with images, a bond across the boundary is drawn where both its ends are
            if shifts and (bond.b, tuple(bond.shift)) not in drawn:
                continue
            self.bonds[bond.key] = self.make_bond(model, bond)
        if shifts:
            self.images, self.image_bonds = self.make_images(model, found[1], shifts)
        self.orbitals: dict[str, Mobject] = {
            key: self.make_orbital(key, orbital) for key, orbital in (orbitals or {}).items()
        }
        # Built: only now change parts the old structure still shows (a build that fails
        # above leaves it as it was).
        for mob, inputs, paint in self._settle:
            if paint is not None:
                paint(mob)
            mob.inputs = inputs
        self._spare, self._settle = {}, []
        if reuse is not None:  # manimgl keeps parents: the old structure lets go of its parts
            _set_parts(reuse, [])
        self._set_all_parts()
        if self.measurements:
            self.add_updater(lambda mob: mob._update_measurements())
            self._update_measurements()

    def _update_measurements(self) -> None:
        """Project pins into the camera plane; labels stay readable over all geometry."""
        frame = self.frame
        view = np.identity(4) if frame is None else frame.get_view_matrix()
        state = (
            self.model,
            self.measurements,
            view.tobytes(),
            None if frame is None else frame.get_focal_distance(),
        )
        if getattr(self, "_measurement_state", None) == state:
            return

        def project(point):
            p = self.point(point) @ view[:3, :3].T + view[:3, 3]
            w = 1 if frame is None else 1 - p[2] * frame.get_scale() / frame.get_focal_distance()
            return np.array([p[0] / w, p[1] / w, 0.0])

        labels = []
        previous = {label.pin: label for label in self.measurement_labels}
        for pin in self.measurements:
            if not pin.visible:
                continue
            try:
                value, points = measurement_value(pin, self.model)
            except (ValueError, KeyError):
                continue
            if pin.kind == "distance":
                anchor = np.mean(points, axis=0)
                text = f"{value:.2f} Å"
            else:
                arms = [np.subtract(points[i], points[1]) for i in (0, 2)]
                bisector = sum(a / np.linalg.norm(a) for a in arms)
                norm = np.linalg.norm(bisector)
                anchor = np.add(points[1], 0.6 * bisector / norm if norm > 1e-9 else 0)
                text = f"{value:.1f}°"
            centre = project(np.add(anchor, pin.offset))
            angle = 0.0
            if pin.kind == "distance" and pin.align_to_bond:
                dx, dy, _ = project(points[-1]) - project(points[0])
                angle = math.atan2(-dy, dx)
                if angle > math.pi / 2 or angle < -math.pi / 2:
                    angle -= math.copysign(math.pi, angle)
                if pin.flipped:
                    angle += math.pi
            angle += math.radians(pin.rotation_degrees)
            label = previous.get(pin.id)
            if label is None or label.text != text or label.style != pin.style:
                label = Text(text, font="Segoe UI", font_size=16).set_color(_hex(pin.style.color))
                label.set_height(
                    16 * pin.style.scale * FRAME_HEIGHT / self.measurement_resolution[1]
                )
                label.move_to(np.zeros(3))
                for part in label.get_family():
                    part.flat_points = part.get_points().copy()
                label.pin, label.style = pin.id, pin.style
                label.fix_in_frame()
            c, s = math.cos(angle), math.sin(angle)
            rotation = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
            for part in label.get_family():
                part.set_points(part.flat_points @ rotation.T + centre)
            label.anchor = centre
            label.deactivate_depth_test()
            labels.append(label)
        _set_parts(self.measurement_labels, labels)
        self.remove(self.measurement_labels)
        self.add(self.measurement_labels)
        self._measurement_state = state

    def apply_depth_test(self, recurse=True):
        super().apply_depth_test(recurse)
        if hasattr(self, "measurement_labels"):
            self.measurement_labels.deactivate_depth_test()
        return self

    def _set_all_parts(self) -> None:
        orbitals = [] if self.detached_orbitals else list(self.orbitals.values())
        _set_parts(
            self,
            [
                *self.atoms.values(),
                *self.bonds.values(),
                *self.images.values(),
                *self.image_bonds.values(),
                *orbitals,
                *([self.measurement_labels] if self.measurements else []),
            ],
        )
        self.see_through_last()

    def update_orbitals(self, config: SceneConfig) -> None:
        """Only the orbital records or their styles of ``config`` differ from what is drawn:
        rebuild the orbitals alone (unchanged ones are kept, a new colour or opacity is
        painted onto the old mesh)."""
        self.sheet = config.style_sheet()
        self.orbital_kinds = _orbital_kinds(config)
        self._spare = {("orbital", k): mob for k, mob in self.orbitals.items()}
        self._settle = []
        orbitals = {
            k: self.make_orbital(k, o)
            for k, o in _config_orbitals(config, self.orbital_preview).items()
        }
        for mob, inputs, paint in self._settle:
            if paint is not None:
                paint(mob)
            mob.inputs = inputs
        self._spare, self._settle = {}, []
        self.orbitals = orbitals
        self.orbital_config = config
        self._set_all_parts()

    def _spare_parts(self, reuse: Structure | None) -> dict:
        """Parts of ``reuse`` this structure may take over: each is taken only when everything
        it was built from is the same here (an editor rebuilds after every change). ``reuse``
        is left empty."""
        if reuse is None or (
            reuse.scale_factor != self.scale_factor
            or not np.array_equal(reuse.origin, self.origin)
            or reuse.frame is not self.frame
            or reuse.periodic_bonds != self.periodic_bonds
            or reuse.depth_test != self.depth_test
        ):
            return {}
        spare = {("site", i): mob for i, mob in reuse.atoms.items()}
        spare.update({("bond", k): mob for k, mob in reuse.bonds.items()})
        spare.update({("orbital", k): mob for k, mob in reuse.orbitals.items()})
        spare.update({("image", *k): mob for k, mob in reuse.images.items()})
        spare.update({("image bond", *k): mob for k, mob in reuse.image_bonds.items()})
        return spare

    def _part(self, key, inputs: tuple, build, paint, paintable=None) -> Mobject:
        """The part ``key`` from ``inputs = (shape, paint)``: a spare one built from the same
        inputs; one of the same shape (``paintable(mob)``, by default any) to be given the new
        paint by ``paint(mob)`` once the whole structure is built (it keeps its GPU buffers);
        or ``build()``."""
        mob = self._spare.pop(key, None)
        old = getattr(mob, "inputs", None)
        if old == inputs:
            self._settle.append((mob, inputs, None))
            return mob
        if old is not None and old[0] == inputs[0] and (paintable is None or paintable(mob)):
            self._settle.append((mob, inputs, paint))
            return mob
        mob = self.match_scene(build())
        mob.inputs = inputs
        return mob

    @classmethod
    def from_ase(cls, atoms, closed: bool = False, **kwargs) -> Structure:
        """Mobject for an ASE ``Atoms`` (e.g. from ``ase.build.bulk`` or ``ase.io.read``).
        ``closed=True`` draws the cell as textbooks do, with the atoms on its faces, edges and
        corners repeated on the opposite ones (:func:`physics_manim.core.lattice.closed_cell`).
        """
        model = core.Structure.from_ase(atoms)
        return cls(closed_cell(model) if closed else model, **kwargs)

    @classmethod
    def from_config(
        cls, config: SceneConfig, base: bool = False, start: bool = False, **kwargs
    ) -> Structure:
        """Mobject for ``config.structure()`` (or ``config.base()``) with the config's style and
        hide volumes; ``start=True`` puts each volume in the state it animates from."""
        model = config.base() if base else config.structure()
        mob = cls(
            model,
            sheet=config.style_sheet(),
            rules=config.bonds,
            volumes=config.hide_volumes,
            start_volumes=start,
            orbitals=None if base else _config_orbitals(config, kwargs.get("orbital_preview", ())),
            orbital_kinds=_orbital_kinds(config),
            measurements=kwargs.pop("measurements", config.measurements),
            **kwargs,
        )
        mob.orbital_config = config
        return mob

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

    def image_shifts(self, model: core.Structure) -> list[tuple[int, tuple]]:
        """(site, shift) of every image drawn: copies of sites on a cell face, edge or
        corner onto the opposite ones, as ``closed_cell`` and Defect-Studio's
        ``AddBoundaryImageAtoms`` do (periodic axes only)."""
        cell = np.array(model.cell, dtype=float)
        inverse = np.linalg.inv(cell)
        volume = abs(np.linalg.det(cell))
        height = [
            volume / np.linalg.norm(np.cross(cell[(i + 1) % 3], cell[(i + 2) % 3]))
            for i in range(3)
        ]
        found = {}
        for site in model.sites:
            frac = np.asarray(site.position) @ inverse
            steps = []
            for axis in range(3):
                near = LATTICE_DISTANCE / height[axis]
                if not model.pbc[axis]:
                    steps.append((0,))
                elif abs(frac[axis]) < near:
                    steps.append((0, 1))
                elif abs(frac[axis] - 1) < near:
                    steps.append((0, -1))
                else:
                    steps.append((0,))
            for step in itertools.product(*steps):
                if any(step):
                    found[(site.id, step)] = None
        return list(found)

    def make_images(self, model: core.Structure, bonds, shifts) -> tuple[dict, dict]:
        """Image atoms (style, vacancy, visibility and hide-volume mask of their site) and the
        bonds between drawn atoms that the cell's own bonds do not already draw."""
        cell = np.array(model.cell, dtype=float)
        images, image_bonds = {}, {}
        for site_id, shift in shifts:
            site = model.site(site_id)
            moved = replace(site, position=tuple(np.add(site.position, np.dot(shift, cell))))
            style, tex = self.sheet.site(site), self.sheet.label_tex(site)
            masked = site_id in self.masked
            images[(site_id, shift)] = self._part(
                ("image", site_id, shift),
                ((moved, replace(style, color=None), tex, masked), style.color),
                lambda moved=moved, style=style, tex=tex, masked=masked: self._make_site(
                    moved, style, tex, masked
                ),
                lambda mob, style=style: mob.set_color(_hex(style.color)),
                lambda mob, style=style: not hasattr(mob, "body") and style.mode != "wireframe",
            )
        drawn = {(s.id, (0, 0, 0)) for s in model.sites} | set(images)
        segments = {frozenset({(b.a, (0, 0, 0)), (b.b, tuple(b.shift))}) for b in bonds}
        for bond in bonds:
            for site_id, start in shifts:
                if site_id != bond.a:
                    continue
                end = tuple(int(x) for x in np.add(start, bond.shift))
                pair = frozenset({(bond.a, start), (bond.b, end)})
                if (bond.b, end) not in drawn or pair in segments:
                    continue
                segments.add(pair)
                image_bonds[(bond.key, start)] = self.make_image_bond(model, bond, start)
        return images, image_bonds

    def make_image_bond(self, model: core.Structure, bond: core.Bond, start) -> Mobject:
        """``bond`` drawn from the image of its first site at lattice shift ``start``."""
        style, paint = self.sheet.bond(model, bond), self.sheet.bond_paint(model, bond)
        masked = bond.a in self.masked or bond.b in self.masked
        offset = np.dot(start, np.array(model.cell, dtype=float)) * self.scale_factor
        ends = (model.site(bond.a).position, model.site(bond.b).position, model.cell, start)
        shape = (bond, style, tuple(t for t, _ in paint), masked, ends)
        opacity = style.opacity if style.opacity is not None else 1.0

        def repaint(mob) -> None:
            for piece in mob.submobjects:
                self._paint_piece(piece, paint, opacity)

        return self._part(
            ("image bond", bond.key, start),
            (shape, tuple(c for _, c in paint)),
            lambda: self._make_bond(model, bond, style, paint, masked).shift(offset),
            repaint,
        )

    def match_scene(self, mob: Mobject) -> Mobject:
        """Give a part made after the scene added the structure what the scene gave the
        structure's parts (``ThreeDScene.add`` turns on the depth test)."""
        if self.depth_test:
            mob.apply_depth_test()
        return mob

    def make_site(self, site: core.Site) -> Mobject:
        style, tex = self.sheet.site(site), self.sheet.label_tex(site)
        masked = site.id in self.masked
        shape = (site, replace(style, color=None), tex, masked)

        return self._part(
            ("site", site.id),
            (shape, style.color),
            lambda: self._make_site(site, style, tex, masked),
            lambda mob: mob.set_color(_hex(style.color)),  # opacity stays
            # a bare body only: an outline and a label take the colour too
            lambda mob: not hasattr(mob, "body") and style.mode != "wireframe",
        )

    def make_bond(self, model: core.Structure, bond: core.Bond) -> Mobject:
        style, paint = self.sheet.bond(model, bond), self.sheet.bond_paint(model, bond)
        masked = bond.a in self.masked or bond.b in self.masked
        ends = (model.site(bond.a).position, model.site(bond.b).position, model.cell)
        shape = (bond, style, tuple(t for t, _ in paint), masked, ends)
        opacity = style.opacity if style.opacity is not None else 1.0

        def repaint(mob) -> None:  # same pieces: each takes its colours from the new stops
            for piece in mob.submobjects:
                self._paint_piece(piece, paint, opacity)

        return self._part(
            ("bond", bond.key),
            (shape, tuple(c for _, c in paint)),
            lambda: self._make_bond(model, bond, style, paint, masked),
            repaint,
        )

    def make_orbital(self, key: str, orbital: Orbital) -> Mobject:
        """Both lobes of an orbital record, styled by the sheet's orbital entry (isovalue or
        iso, lobe colours, opacity, resolution, shading, visibility). Not masked by hide
        volumes: those hide sites."""
        from physics_manim.gl.orbitals import (  # imports this module's package
            MeshSurface,
            OrbitalSurface,
            orbital_level,
            paint_signed,
            sample_orbital,
            signed_mesh,
        )

        style = self.sheet.orbital(key)
        drawing = orbital_drawing(self.orbital_kinds.get(key, "legacy"), style)
        colors = style.colors or ORBITAL_COLORS
        opacity = drawing.opacity
        if drawing.step is not None and drawing.iso is None:  # records from before F6e
            level = drawing.isovalue

            def build() -> Mobject:
                if style.visible is False or not orbital.terms:
                    return Group()
                mob = OrbitalSurface(
                    orbital,
                    _orbital_grid(orbital, level),
                    level,
                    colors=tuple(_hex(c) for c in colors),
                    opacity=opacity,
                    scale=self.scale_factor,
                    origin=self.origin,
                )
                if self.frame is not None:
                    for lobe in mob.submobjects:
                        lobe.add_updater(_sort_to(self.frame))
                return mob

            def paint(mob) -> None:
                for surface, color in zip(mob.submobjects, colors):
                    surface.set_color(_hex(color), opacity)

            return self._part(
                ("orbital", key),
                ((orbital, level, style.visible), (colors, opacity)),
                build,
                paint,
                lambda mob: isinstance(mob, OrbitalSurface),
            )

        preview = key in self.orbital_preview

        def build() -> Mobject:
            if style.visible is False or not orbital.terms:
                return Group()
            resolution = min(drawing.resolution or 48, 20) if preview else drawing.resolution
            samples = sample_orbital(orbital, resolution, drawing.step)
            level = orbital_level(samples, drawing.isovalue, drawing.iso)
            mesh, signs = signed_mesh(samples, level, drawing.smooth)
            if not len(mesh.triangles):
                return Group()
            # one mesh for both lobes, so a translucent orbital sorts all its triangles
            mob = MeshSurface(mesh, scale=self.scale_factor, origin=self.origin)
            mob.signs, mob.orbital = signs, orbital
            paint_signed(mob, signs, colors, opacity)
            sort(mob)
            return mob

        def sort(mob) -> None:
            updater = getattr(mob, "transparency_sort", None)
            if updater is not None:
                mob.remove_updater(updater)
            if opacity < 1 and self.frame is not None:
                mob.transparency_sort = _sort_to(self.frame)
                mob.add_updater(mob.transparency_sort)

        def paint(mob) -> None:
            paint_signed(mob, mob.signs, colors, opacity)
            sort(mob)

        shape = (orbital, drawing.isovalue, drawing.iso, drawing.resolution, drawing.step)
        return self._part(
            ("orbital", key),
            ((*shape, drawing.smooth, preview, style.visible), (colors, opacity)),
            build,
            paint,
            lambda mob: hasattr(mob, "signs"),
        )

    def _make_site(self, site: core.Site, style, tex, masked: bool) -> Mobject:
        if style.visible is False or masked:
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
                mob = _sphere(radius, self.point(site.position), color)
            else:
                mob = _polyhedron(style.shape, radius, color)
            mob.set_opacity(opacity)
        mob.move_to(self.point(site.position))
        extras = []
        if style.outline not in (None, "none"):
            circle = Circle(radius=radius * 1.04, stroke_color=color, stroke_width=3)
            if style.outline in OUTLINE_DASHES:
                count, ratio = OUTLINE_DASHES[style.outline]
                circle = DashedVMobject(circle, num_dashes=count, positive_space_ratio=ratio)
            extras.append(_flat(circle.set_stroke(color, opacity=1.0), (0, 0, 0)))
        if tex:
            label = _Label(tex, color=WHITE)
            label.set_height(max(LABEL_MIN_HEIGHT, 0.9 * radius))
            offset = (0.9 * radius + label.get_width() / 2, 0.9 * radius, 0)
            extras.append(_flat(label, offset))
        if not extras:
            return mob
        group = Group(mob, *extras)
        group.body = mob  # the atom itself; the rest are outline and label (billboards)
        group.body_width = mob.get_width()
        group.frame = self.frame
        _face_camera(group)
        group.add_updater(_face_camera)  # also keeps outline and label at the body's scale
        return group

    def _make_bond(self, model: core.Structure, bond: core.Bond, style, paint, masked) -> Mobject:
        if style.visible is False or masked:
            return Group()
        start = self.point(model.site(bond.a).position)
        vector = model.bond_vector(*bond.key) * self.scale_factor
        breaks = sorted({t for t, _ in paint})
        opacity = style.opacity if style.opacity is not None else 1.0
        radius = style.radius * self.scale_factor
        pieces = []
        for t0, t1, kind in pattern_segments(style.pattern or "solid", bond.length, style.radius):
            if kind == "dot":
                mid = (t0 + t1) / 2
                dot = _sphere(radius, start + mid * vector, WHITE, (12, 6))
                dot.span = (mid, mid)
                pieces.append(self._paint_piece(dot, paint, opacity))
                continue
            # Cut the dash at colour stops so each piece blends linearly between its ends.
            cuts = [t0, *[t for t in breaks if t0 < t < t1], t1]
            for s0, s1 in itertools.pairwise(cuts):
                p0, p1 = start + s0 * vector, start + s1 * vector
                if style.shape == "line":
                    piece = Line(p0, p1).set_stroke(width=2 * radius * LINE_WIDTH_PER_UNIT)
                else:
                    piece = _cylinder(p0, p1, radius)
                piece.span, piece.ends = (s0, s1), (p0, p1)
                pieces.append(self._paint_piece(piece, paint, opacity))
        return Group(*pieces)

    @staticmethod
    def _paint_piece(piece: Mobject, paint, opacity: float) -> Mobject:
        """Colour a bond piece from the bond's stops: a dot one colour, a line or a cylinder
        blending linearly between the colours at its ends (``piece.span``, along the bond)."""
        s0, s1 = piece.span
        c0 = paint_at(paint, s0)
        c1 = paint_at(paint, s1 - 1e-9) if s1 > s0 else c0
        if isinstance(piece, Line):
            piece.set_stroke([_hex(c0), _hex(c1)])
            return piece.set_stroke(opacity=opacity)
        rgba = piece.data["rgba"]  # written directly: thousands of pieces repaint per frame
        if max(abs(a - b) for a, b in zip(c0, c1)) < 1e-8:
            rgba[:, :3] = _rgb(tuple(c0))  # one colour, through hex as set_color(hex) does
        else:
            p0, p1 = piece.ends
            axis = p1 - p0
            s = np.clip((piece.get_points() - p0) @ axis / (axis @ axis), 0, 1)[:, None]
            rgba[:, :3] = np.asarray(c0) * (1 - s) + np.asarray(c1) * s
        rgba[:, 3] = opacity
        piece.note_changed_data()
        return piece

    def volume_outline(self, volume: HideVolume, color: str = "#00FFFF", width: float = 2.0):
        """A hide volume's edges as lines in this structure's scene coordinates (the editor
        draws them; a film may show the cut)."""
        lines = []
        for polyline in volume.outline(self.model):
            line = VMobject().set_points_as_corners([self.point(p) for p in polyline])
            lines.append(line.set_stroke(color, width))
        return VGroup(*lines)

    # --- state changes used by animations ---------------------------------------------------

    def volume(self, name: str) -> HideVolume:
        """The hide volume called ``name`` (its definition, with start values)."""
        for volume in self.volumes:
            if volume.name == name:
                return volume
        raise ValueError(f"no hide volume {name!r} (have {[v.name for v in self.volumes]})")

    def replace_model(self, model: core.Structure, states=None) -> dict:
        """Switch to ``model`` (and the volumes to ``states``: volumes by name, where they are
        now); build mobjects for changed sites and bonds without adding them.

        Sites may be added, removed or changed; a new cell redraws every bond to a periodic
        image; a site the volumes start or stop hiding counts as changed. Returns old and new
        mobjects keyed by site ID and bond key so an animation can move between them; call
        :meth:`commit` with the result when the animation ends.
        """
        states = dict(self.volume_states, **{s.name: s for s in states or ()})
        masked = covered(model, states.values())
        old_ids = {s.id for s in self.model.sites}
        new_ids = {s.id for s in model.sites}
        changed = {s.id for s in model.sites if s.id not in old_ids or s != self.model.site(s.id)}
        changed |= (masked ^ self.masked) & new_ids
        removed = old_ids - new_ids
        old_bonds = set(self.bonds)
        all_bonds = self.all_bonds(model)
        shifts = (
            self.image_shifts(model)
            if self.periodic_images and model.cell is not None and any(model.pbc)
            else []
        )
        drawn = {(s.id, (0, 0, 0)) for s in model.sites} | set(shifts)
        new_bonds = {b.key: b for b in all_bonds if not shifts or (b.b, tuple(b.shift)) in drawn}
        every = old_bonds | set(new_bonds)
        touched = {k for k in every if set(k[:2]) & (changed | removed)}
        touched |= old_bonds ^ set(new_bonds)
        if model.cell != self.model.cell:
            touched |= {k for k in every if any(k[2])}
        before, self.masked = self.masked, masked  # build the new parts under the new mask
        try:
            images, image_bonds = self.make_images(model, all_bonds, shifts) if shifts else ({}, {})
            change = {
                "model": model,
                "volume_states": states,
                "masked": masked,
                "old_sites": {i: self.atoms[i] for i in (changed | removed) & old_ids},
                "new_sites": {i: self.make_site(model.site(i)) for i in changed},
                "old_bonds": {k: self.bonds[k] for k in touched if k in old_bonds},
                "new_bonds": {
                    k: self.make_bond(model, new_bonds[k]) for k in touched if k in new_bonds
                },
                "old_orbitals": self._orbitals_on(changed | removed),
                "old_images": self.images,
                "new_images": images,
                "old_image_bonds": self.image_bonds,
                "new_image_bonds": image_bonds,
            }
        finally:
            self.masked = before
        return change

    def _orbitals_on(self, site_ids) -> dict[str, Mobject]:
        """Orbital parts with a term centred on one of these sites (in the current model):
        a change of those sites leaves them describing atoms that are no longer there."""
        points = [np.asarray(self.model.site(i).position) for i in site_ids if self._has_site(i)]
        cell, pbc = self.model.cell, self.model.pbc
        periodic = cell is not None and any(pbc)
        if periodic:
            cell = np.asarray(cell, dtype=float)

        def same_site(centre, point) -> bool:  # also through a periodic image (bond partners)
            offset = np.subtract(centre, point)
            if periodic:
                shift = np.rint(np.linalg.solve(cell.T, offset)) * np.asarray(pbc)
                offset = offset - shift @ cell
            return bool(np.allclose(offset, 0, atol=1e-6))

        stale = {}
        for key, mob in self.orbitals.items():
            orbital = getattr(mob, "orbital", None)
            centres = [] if orbital is None else [atom.centre for atom, _ in orbital.terms]
            if any(same_site(c, p) for c in centres for p in points):
                stale[key] = mob
        return stale

    def _has_site(self, site_id: int) -> bool:
        try:
            self.model.site(site_id)
        except KeyError:
            return False
        return True

    def commit(self, change: dict) -> None:
        """End a structural change; resolve anchored records again after position edits."""
        stale = change.get("old_orbitals", {})
        config = getattr(self, "orbital_config", None)
        rebuilt = {}
        if config is not None:
            model = change["model"]
            invalid = {
                s.id
                for s in self.model.sites
                if s.id not in model._index
                or (s.species, s.source_species)
                != (model.site(s.id).species, model.site(s.id).source_species)
            }
            records, dropped = [], set()
            for record in config.orbitals:
                if record.id not in self.orbitals:
                    dropped.add(record.id)
                    continue
                if isinstance(record, Combination):
                    bad = any(ref in dropped for ref, _ in record.terms)
                else:
                    ids = (
                        {c.site for c in record.centers if c.site is not None}
                        if isinstance(record, PresetOrbital)
                        else {record.site}
                    )
                    if isinstance(record, BondOrbital):
                        ids.add(record.partner.site)
                    if isinstance(record, Hybrid) and isinstance(record.direction, Towards):
                        ids.add(record.direction.site)
                    bad = bool(ids & invalid)
                if bad:
                    dropped.add(record.id)
                else:
                    records.append(record)
            config = replace(
                config,
                orbitals=tuple(records),
                style=replace(
                    config.style,
                    orbitals={k: v for k, v in config.style.orbitals.items() if k not in dropped},
                ),
            )
            resolved = orbitals_from_config(config, model)
            self.orbital_kinds = _orbital_kinds(config)
            stale = {
                key: mob
                for key, mob in self.orbitals.items()
                if key in dropped
                or (key in resolved and getattr(mob, "orbital", None) != resolved[key])
            }
            rebuilt = {
                key: self.make_orbital(key, resolved[key]) for key in stale if key in resolved
            }
        self.remove(*stale.values())
        for key in stale:
            self.orbitals.pop(key, None)
        self.orbitals.update(rebuilt)
        if not self.detached_orbitals:
            self.add(*rebuilt.values())
        if config is not None:
            self.orbital_config = config
        self.model = change["model"]
        self.volume_states = change.get("volume_states", self.volume_states)
        self.masked = change.get("masked", self.masked)
        self.remove(*change["old_sites"].values(), *change["old_bonds"].values())
        for site_id in change["old_sites"]:
            self.atoms.pop(site_id, None)
        for key in change["old_bonds"]:
            self.bonds.pop(key, None)
        self.atoms.update(change["new_sites"])
        self.bonds.update(change["new_bonds"])
        self.add(*change["new_sites"].values(), *change["new_bonds"].values())
        for kind in ("images", "image_bonds"):
            if f"new_{kind}" not in change:
                continue
            self.remove(*change[f"old_{kind}"].values())
            setattr(self, kind, change[f"new_{kind}"])
            self.add(*change[f"new_{kind}"].values())
        self.see_through_last()

    def see_through_last(self) -> None:
        """Draw see-through parts after opaque ones, see-through sites after see-through bonds.
        manimgl draws in list order without depth sorting, so a see-through surface hides what
        is drawn after it behind it (a vacancy encloses the ends of its bonds). Pins go last."""
        sites = {id(m) for m in self.atoms.values()}
        parts = [m for m in self.submobjects if m is not self.measurement_labels]
        parts.sort(key=lambda m: _draw_rank(m, id(m) in sites))
        if self.measurements:
            parts.append(self.measurement_labels)
        _set_parts(self, parts)
