"""Semantic animations for :class:`physics_manim.gl.Structure` (SPEC D16).

Each physical operation has its own choreography, with parameters for its pace and variants.
Animations that change the structure update its model when created (like Manim's ``.animate``)
and swap the mobjects when they finish.
"""

from __future__ import annotations

import itertools
from dataclasses import replace

import numpy as np
from manimlib import (
    BLUE,
    GREEN,
    ORIGIN,
    OUT,
    RED,
    RIGHT,
    UP,
    WHITE,
    YELLOW,
    Animation,
    AnimationGroup,
    Arrow,
    FadeIn,
    FadeOut,
    Group,
    GrowFromCenter,
    GrowFromPoint,
    LaggedStart,
    Mobject,
    Sphere,
    Succession,
    Torus,
    Transform,
    UpdateFromAlphaFunc,
    VMobject,
)
from manimlib.utils.space_ops import rotation_between_vectors

from physics_manim.core.lattice import basis_origins, primitive_vectors
from physics_manim.core.volumes import covered
from physics_manim.gl.structure import Structure, _draw_rank, _face_camera, _hex


def _far_end(structure: Structure, key, site_id: int) -> np.ndarray:
    """Scene point of the end of bond ``key`` that is not ``site_id`` (image included)."""
    a = key[0]
    if a == site_id:
        return structure.site_point(a) + structure.model.bond_vector(*key) * structure.scale_factor
    return structure.site_point(a)


def _vanish(mob: Mobject, **kwargs) -> FadeOut:
    """FadeOut for a part of a structure: the part stays (invisible) until the structure drops
    it. A removing FadeOut would make the scene split the structure group apart."""
    return FadeOut(mob, remover=False, **kwargs)


def _own(animation, structure: Structure) -> None:
    """Make ``structure`` the animation's mobject. manimgl adds an animation's mobject to the
    scene when it is not there yet; for a group built from parts of the structure that would
    split the structure apart in the scene's list."""
    animation.mobject = animation.group = structure


def _morph_site(old: Mobject, new: Mobject) -> tuple[list, list]:
    """Animations turning a drawn site into another, and temporary mobjects they need.

    Bodies morph into each other; outlines and labels cannot (a surface does not morph into a
    curve), so old ones fade out and copies of new ones fade in. The copies keep facing the
    camera around the morphing body, at its current size.
    """
    old_body, new_body = getattr(old, "body", old), getattr(new, "body", new)
    animations = [Transform(old_body, new_body.copy())]
    animations += [
        _vanish(m) for m in old.submobjects if hasattr(old, "body") and m is not old_body
    ]
    extras = [m.copy() for m in new.submobjects if hasattr(new, "body") and m is not new_body]
    if not extras:
        return animations, []
    animations += [FadeIn(m) for m in extras]
    billboards = Group(*extras)
    billboards.body, billboards.body_width, billboards.frame = old_body, new.body_width, new.frame
    billboards.add_updater(_face_camera)
    return animations, [billboards]


def _nothing(run_time: float = 1.0) -> UpdateFromAlphaFunc:
    """An animation that changes nothing (a pause, or the result of an empty operation)."""
    return UpdateFromAlphaFunc(Mobject(), lambda mob, alpha: None, run_time=run_time)


def _together(*animations, **kwargs):
    """``AnimationGroup`` that also accepts no animations (manimgl 1.7.2 does not)."""
    return AnimationGroup(*animations, **kwargs) if animations else _nothing()


def _lagged(*animations, **kwargs):
    return LaggedStart(*animations, **kwargs) if animations else _nothing()


def _wave(sphere: Mobject, centre) -> UpdateFromAlphaFunc:
    """A translucent sphere that grows to its full size, then fades; invisible before and after."""
    full = sphere.copy()
    opacity = full.get_opacity()
    sphere.set_opacity(0)

    def update(mob, alpha):
        grow, fade = min(alpha / 0.6, 1.0), 1.0 - max(0.0, (alpha - 0.6) / 0.4)
        mob.become(full)
        mob.scale(max(grow, 1e-3), about_point=centre)
        mob.set_opacity(opacity * fade if alpha > 0 else 0)

    return UpdateFromAlphaFunc(sphere, update)


def _drawn(mob: Mobject) -> bool:
    return any(part.has_points() for part in mob.get_family())


def _flat_arrow(start, vector, color, frame=None) -> Arrow:
    """A flat arrow from ``start`` along ``vector`` (scene units) that keeps turning about its
    own axis to face the camera. ``arrow.fraction`` (0–1) is the drawn part of its length."""
    length = float(np.linalg.norm(vector))
    arrow = Arrow(ORIGIN, length * RIGHT, buff=0, fill_color=color, thickness=4.5)
    arrow.flat_points = arrow.get_points().copy()
    arrow.start, arrow.vector = np.asarray(start, dtype=float), np.asarray(vector, dtype=float)
    arrow.fraction, arrow.frame = 1.0, frame
    _face_arrow(arrow)
    arrow.add_updater(_face_arrow)
    return arrow


def _face_arrow(arrow: Arrow) -> None:
    unit = arrow.vector / np.linalg.norm(arrow.vector)
    view = OUT if arrow.frame is None else arrow.frame.get_orientation().as_matrix() @ OUT
    side = np.cross(view, unit)
    if np.linalg.norm(side) < 1e-6:  # looking straight along the arrow
        side = np.cross(unit, RIGHT if abs(unit[0]) < 0.9 else UP)
    side /= np.linalg.norm(side)
    axes = np.array([unit, side, np.cross(unit, side)])
    arrow.set_points(arrow.start + max(arrow.fraction, 1e-3) * (arrow.flat_points @ axes))


def _segment_map(before, after) -> np.ndarray:
    """Matrix taking the segment ``before`` onto ``after``: stretched along its own direction
    only (a bond keeps its thickness), then turned."""
    l0, l1 = np.linalg.norm(before), max(np.linalg.norm(after), 1e-6)
    u0 = before / l0
    stretch = np.identity(3) + (l1 / l0 - 1) * np.outer(u0, u0)
    return rotation_between_vectors(u0, after / l1) @ stretch


class _Follow(Animation):
    """A bond's own animation (``animation``, e.g. ``GrowFromCenter(bond)``) played between two
    atoms that move: each frame the animated shape, drawn where the bond ends up (``anchors``,
    the final centres of its atoms), is stretched and turned onto the segment between their
    current centres. Play it after the atoms' animations (in the same group) so it sees where
    they are."""

    def __init__(self, animation: Animation, ends, anchors, **kwargs):
        self.inner = animation
        self.ends = ends
        self.anchors = [np.asarray(p, dtype=float) for p in anchors]
        super().__init__(animation.mobject, **kwargs)

    # The inner animation may leave points alone (manimgl locks data its start and target
    # share), so each frame starts from the shape it drew, saved before it was moved.

    def begin(self) -> None:
        self.inner.begin()
        self._save()
        self._place()

    def interpolate_mobject(self, alpha: float) -> None:
        self._restore()
        self.inner.interpolate(alpha)
        self._save()
        self._place()

    def update_mobjects(self, dt: float) -> None:
        self.inner.update_mobjects(dt)

    def finish(self) -> None:
        self._restore()
        self.inner.finish()
        self._save()
        self._place()

    def _save(self) -> None:
        self.drawn = [
            {key: part.data[key].copy() for key in part.pointlike_data_keys}
            for part in self.mobject.get_family()
            if part.has_points()
        ]

    def _restore(self) -> None:
        parts = [part for part in self.mobject.get_family() if part.has_points()]
        for part, saved in zip(parts, self.drawn, strict=True):
            for key, points in saved.items():
                part.data[key][:] = points
            part.note_changed_data()

    def clean_up_from_scene(self, scene) -> None:
        self.inner.clean_up_from_scene(scene)

    def _place(self) -> None:
        a0, b0 = self.anchors
        a1, b1 = (getattr(m, "body", m).get_center() for m in self.ends)
        before, after = b0 - a0, b1 - a1
        if after @ before <= 0:  # the ends still cross: keep the bond collapsed on its first end
            after = 1e-6 * before
        matrix = _segment_map(before, after)
        self.mobject.apply_points_function(lambda p: (p - a0) @ matrix.T + a1, about_point=ORIGIN)


def _smooth(t: float) -> float:
    return t * t * (3 - 2 * t)


def _there_and_back(t: float) -> float:
    return _smooth(1 - abs(2 * t - 1))


class ShowNeighbors(Succession):
    """Neighbour shells light up one after another, slowly, atom by atom.

    Only neighbours drawn in the picture take part: periodic images and hidden sites are
    skipped. The centre pulses first. ``keep=False`` adds a last phase returning the atoms to
    their style. ``wave=True`` adds a translucent sphere growing to each shell radius.
    """

    def __init__(
        self,
        structure: Structure,
        site_id: int,
        shells: int = 1,
        colors=(YELLOW, "#ff9f43", "#ee5a24"),
        keep: bool = True,
        time_per_shell: float = 1.5,
        lag_ratio: float = 0.35,
        scale: float = 1.25,
        wave: bool = False,
        **kwargs,
    ):
        centre_atom = structure.atom(site_id)
        centre = structure.site_point(site_id)
        phases = []
        restore = []
        waves = []
        for k, shell in enumerate(structure.model.neighbor_shells(site_id, shells)):
            color = colors[min(k, len(colors) - 1)]
            ids = dict.fromkeys(n.id for n in shell.neighbors if n.shift == (0, 0, 0))
            atoms = [structure.atom(i) for i in ids if _drawn(structure.atom(i))]
            restore += [(atom, atom.copy()) for atom in atoms]
            lights = [atom.animate.scale(scale).set_color(color) for atom in atoms]
            parts = [_lagged(*lights, lag_ratio=lag_ratio)] if lights else []
            if k == 0 and _drawn(centre_atom):
                pulse = centre_atom.animate(rate_func=_there_and_back).scale(1.3)
                parts.insert(0, pulse)
            if wave:
                radius = shell.distance * structure.scale_factor
                sphere = Sphere(radius=radius, resolution=(32, 16), color=color).set_opacity(0.1)
                waves.append(sphere.move_to(centre))
                parts.append(_wave(sphere, centre))
            if parts:
                phases.append(AnimationGroup(*parts, lag_ratio=0.3, run_time=time_per_shell))
        if not keep and restore:
            back = [Transform(atom, original) for atom, original in restore]
            phases.append(AnimationGroup(*back, run_time=time_per_shell))
        super().__init__(*(phases or [_nothing(time_per_shell)]), **kwargs)
        _own(self, structure)
        self.structure, self.waves = structure, waves

    def begin(self) -> None:
        self.structure.add(*self.waves)
        super().begin()

    def clean_up_from_scene(self, scene) -> None:
        super().clean_up_from_scene(scene)
        self.structure.remove(*self.waves)


class _Change(AnimationGroup):
    """Animation that swaps a structure's mobjects for a new model when it ends.

    ``preadd`` mobjects join the structure at the start (their own animation hides them until
    it runs); the rest of ``change["new_..."]`` joins at the end. ``temporary`` helpers (rings,
    arrows) are drawn after the structure, ``behind`` helpers (lattice points) before it;
    ``leaving`` are the old parts that fade out completely.

    manimgl does not sort by depth, and a see-through part (even at zero opacity) hides what is
    drawn after it behind it. So the parts that stay are drawn in the order
    :meth:`Structure.see_through_last` gives them after the change (each changing part ranked
    by what it turns into), helpers after them and the parts on their way out last: once
    invisible those hide nothing, and dropping them at the end changes no pixel.
    """

    def __init__(
        self,
        structure: Structure,
        change: dict,
        *animations,
        preadd=(),
        temporary=(),
        behind=(),
        leaving=(),
        **kwargs,
    ):
        self.structure = structure
        self.change = change
        image_animations = []
        image_preadd, image_leaving = [], []
        for kind in ("images", "image_bonds"):
            old, new = change.get(f"old_{kind}", {}), change.get(f"new_{kind}", {})
            image_animations += [
                Transform(mob, new[key].copy()) if key in new else FadeOut(mob)
                for key, mob in old.items()
            ]
            fresh = [mob for key, mob in new.items() if key not in old]
            image_animations += [FadeIn(mob) for mob in fresh]
            image_preadd += fresh
            image_leaving += [mob for key, mob in old.items() if key not in new]
        self.preadd = [*preadd, *image_preadd]
        self.temporary = list(temporary)  # helpers dropped at the end
        self.behind = list(behind)
        self.leaving = {id(m) for m in [*leaving, *image_leaving]}
        super().__init__(*animations, *image_animations, **kwargs)
        _own(self, structure)

    def begin(self) -> None:
        change = self.change
        becomes = {}  # changing part -> the mobject it turns into
        for kind in ("sites", "bonds", "images", "image_bonds"):
            for key, mob in change.get(f"old_{kind}", {}).items():
                becomes[id(mob)] = change[f"new_{kind}"].get(key, mob)
        old = [
            m
            for kind in ("bonds", "sites", "images", "image_bonds")
            for m in change.get(f"old_{kind}", {}).values()
        ]
        sites = {id(m) for m in [*self.structure.atoms.values(), *change["new_sites"].values()]}
        sites |= {id(m) for m in change["old_sites"].values()}
        sites |= {id(m) for m in self.structure.images.values()}
        sites |= {id(m) for m in change.get("new_images", {}).values()}
        static = [m for m in self.structure.submobjects if id(m) not in becomes]
        staying = [*static, *self.preadd, *[m for m in old if id(m) not in self.leaving]]
        staying.sort(key=lambda m: _draw_rank(becomes.get(id(m), m), id(m) in sites))
        leaving = [m for m in old if id(m) in self.leaving]
        self.structure.set_submobjects([*self.behind, *staying, *self.temporary, *leaving])
        super().begin()

    def clean_up_from_scene(self, scene) -> None:
        super().clean_up_from_scene(scene)
        self.structure.remove(*self.preadd, *self.temporary, *self.behind)
        self.structure.commit(self.change)


VACANCY_MODES = ("lift", "together", "morph")
VACANCY_BOND_MODES = ("regrow", "together", "morph")


class CreateVacancy(_Change):
    """Turn a site into a vacancy, drawn in the vacancy style (by default see-through, in the
    atom's colour, with a dashed border and an optional label).

    ``how`` picks the atom's choreography:

    - ``"morph"`` (default): the atom turns into the empty site in place;
    - ``"lift"``: the atom lifts out along ``lift`` and fades, then the empty site appears (an
      atom inside a crystal is hidden until it rises past its neighbours);
    - ``"together"``: the atom lifts out while the empty site appears.

    ``bonds`` picks what the site's bonds do, over the whole animation: ``"morph"`` (default)
    turns each bond into its vacancy bond in place, ``"together"`` fades one set out while the
    other fades in, ``"regrow"`` retracts them to the neighbours and grows the vacancy bonds
    back from there.
    """

    def __init__(
        self,
        structure: Structure,
        site_id: int,
        how: str = "morph",
        bonds: str = "morph",
        lift=OUT,
        run_time: float | None = None,
        **kwargs,
    ):
        if how not in VACANCY_MODES:
            raise ValueError(f"how must be one of {VACANCY_MODES}, not {how!r}")
        if bonds not in VACANCY_BOND_MODES:
            raise ValueError(f"bonds must be one of {VACANCY_BOND_MODES}, not {bonds!r}")
        change = structure.replace_model(structure.model.with_vacancy(site_id))
        old_atom, ghost = change["old_sites"][site_id], change["new_sites"][site_id]
        old_bonds, new_bonds = change["old_bonds"], change["new_bonds"]

        def far(key):
            return _far_end(structure, key, site_id)

        preadd, temporary, leaving = [], [], []
        if bonds == "regrow":
            bonds_out = [m.animate.scale(1e-3, about_point=far(k)) for k, m in old_bonds.items()]
            bonds_in = [GrowFromPoint(m, far(k)) for k, m in new_bonds.items()]
            preadd += new_bonds.values()
        elif bonds == "together":
            bonds_out = [_vanish(m) for m in old_bonds.values()]
            bonds_in = [FadeIn(m) for m in new_bonds.values()]
            preadd += new_bonds.values()
            leaving += old_bonds.values()
        else:
            bonds_out = [
                Transform(m, new_bonds[k].copy()) if k in new_bonds else _vanish(m)
                for k, m in old_bonds.items()
            ]
            fresh = [m for k, m in new_bonds.items() if k not in old_bonds]
            bonds_in = [FadeIn(m) for m in fresh]
            preadd += fresh
            leaving += [m for k, m in old_bonds.items() if k not in new_bonds]
        if how == "morph":
            atom_out, extras = _morph_site(old_atom, ghost)
            atom_in = []
            temporary += extras
        else:
            rise = np.asarray(lift, dtype=float) * 1.2 * structure.scale_factor
            atom_out = [_vanish(old_atom, shift=rise, scale=0.4)]
            atom_in = [FadeIn(ghost, scale=0.6)]
            preadd.append(ghost)
            leaving.append(old_atom)
        # The atom and the bonds each take the whole animation, side by side.
        atom_lag = 0.6 if how == "lift" else 0.0  # lift: out first, then the empty site
        bond_lag = 1.0 if bonds == "regrow" else 0.0  # regrow: retract first, then grow back
        timeline = AnimationGroup(
            AnimationGroup(
                _together(*atom_out), _together(*atom_in), lag_ratio=atom_lag, run_time=1.0
            ),
            AnimationGroup(
                _together(*bonds_out), _together(*bonds_in), lag_ratio=bond_lag, run_time=1.0
            ),
        )
        if run_time is None:
            run_time = 3.0 if how == "lift" else 2.0
        super().__init__(
            structure,
            change,
            timeline,
            preadd=preadd,
            temporary=temporary,
            leaving=leaving,
            run_time=run_time,
            **kwargs,
        )


SUBSTITUTIONS = ("ring", "morph", "fade")


class Substitute(_Change):
    """Replace the element on a site. Three choreographies:

    - ``"ring"``: while the atom morphs, a ring in the new element's colour spreads from it and
      fades, like a ripple;
    - ``"morph"``: colour and size change smoothly, nothing else;
    - ``"fade"``: the old atom leaves along ``direction`` (default +z) and the new one arrives
      along it from the opposite side; ``lag_ratio`` delays the arrival (0: both at once,
      1: one after the other).

    Bonds that stay recolour in place; bonds the new element no longer forms fade out, new
    ones fade in. ``run_time`` defaults to 2.5 s for ``"ring"``, 2 s for ``"morph"`` and 1.2 s
    for ``"fade"``.
    """

    def __init__(
        self,
        structure: Structure,
        site_id: int,
        species: str,
        how: str = "morph",
        direction=OUT,
        lag_ratio: float = 0.25,
        run_time: float | None = None,
        **kwargs,
    ):
        if how not in SUBSTITUTIONS:
            raise ValueError(f"how must be one of {SUBSTITUTIONS}, not {how!r}")
        change = structure.replace_model(structure.model.with_substitution(site_id, species))
        old_atom, new_atom = change["old_sites"][site_id], change["new_sites"][site_id]
        bonds = [
            Transform(change["old_bonds"][key], change["new_bonds"][key].copy())
            for key in change["old_bonds"]
            if key in change["new_bonds"]
        ]
        leaving = [m for k, m in change["old_bonds"].items() if k not in change["new_bonds"]]
        gone = [_vanish(m) for m in leaving]
        added = [m for k, m in change["new_bonds"].items() if k not in change["old_bonds"]]
        preadd = list(added)
        if how == "fade":
            step = np.asarray(direction, dtype=float) * 1.2 * structure.scale_factor
            atom = AnimationGroup(
                _vanish(old_atom, shift=step), FadeIn(new_atom, shift=step), lag_ratio=lag_ratio
            )
            preadd.append(new_atom)
            leaving.append(old_atom)
            atom, extras = [atom], []
        else:
            atom, extras = _morph_site(old_atom, new_atom)
        parts = [*atom, *bonds, *gone, *[FadeIn(m) for m in added]]
        if how == "ring":
            radius = max(new_atom.get_width(), old_atom.get_width(), 0.1) / 2
            ring = Torus(r1=radius * 1.15, r2=radius * 0.06, resolution=(48, 8))
            color = structure.sheet.site(change["model"].site(site_id)).color
            centre = structure.site_point(site_id)
            ring.set_color(_hex(color)).move_to(centre)
            start = ring.copy()

            def ripple(mob, alpha):
                mob.become(start)
                mob.scale(1 + 1.3 * _smooth(alpha), about_point=centre)
                mob.set_opacity(0.9 * (1 - alpha) ** 2)

            parts.insert(0, UpdateFromAlphaFunc(ring, ripple))
            temporary = [ring, *extras]
        else:
            temporary = list(extras)
        if run_time is None:
            run_time = {"ring": 2.5, "morph": 2.0, "fade": 1.2}[how]
        super().__init__(
            structure,
            change,
            AnimationGroup(*parts),
            preadd=preadd,
            temporary=temporary,
            leaving=leaving,
            run_time=run_time,
            **kwargs,
        )


def _unchanged(structure: Structure) -> dict:
    return {"model": structure.model, **{k: {} for k in _CHANGE_KEYS}}


_CHANGE_KEYS = ("old_sites", "new_sites", "old_bonds", "new_bonds")


class GrowSupercell(_Change):
    """Grow a periodic structure to a ``reps`` supercell: copies of the cell slide out of the
    cell on screen along the lattice vectors, image after image. Their bonds go with them; a
    bond to the atoms already there stays attached to both and stretches out of the atom left
    behind as the copy moves away (it is not drawn while its ends would still cross).

    Every new bond plays ``bond_animation`` (a callable taking the bond, e.g. an animation
    class; default ``FadeIn``); ``lag_ratio`` spaces the images. Bonds through the supercell
    boundary (``periodic_bonds``) come last. Site IDs of the original cell stay (image ``k``
    gets ``k * m + id``, ``m`` = largest ID + 1, as :meth:`Structure.repeat`), so later
    animations can still address them.
    """

    def __init__(
        self,
        structure: Structure,
        reps=(2, 2, 2),
        lag_ratio: float = 0.25,
        bond_animation=FadeIn,
        run_time: float = 4.0,
        **kwargs,
    ):
        model = structure.model
        if model.cell is None:
            raise ValueError("GrowSupercell needs a structure with a lattice cell")
        stride = max(site.id for site in model.sites) + 1  # Structure.repeat's ID rule
        cell = np.array(model.cell)
        change = structure.replace_model(model.repeat(tuple(reps)))
        new_model = change["model"]

        def atom(site_id):
            new = change["new_sites"]
            return new[site_id] if site_id in new else structure.atoms[site_id]

        # Each new bond comes with the later of its two images; through the boundary: last.
        arrival: dict = {}
        for key, mob in change["new_bonds"].items():
            if _drawn(mob):
                k = None if any(key[2]) else max(key[0] // stride, key[1] // stride)
                arrival.setdefault(k, []).append((key, mob))
        images = []
        for k, image in enumerate(itertools.product(*(range(r) for r in reps))):
            if k == 0:
                continue
            offset = np.asarray(image, dtype=float) @ cell * structure.scale_factor
            atoms = [change["new_sites"][k * stride + site.id] for site in model.sites]
            slide = [FadeIn(a, shift=offset) for a in atoms if _drawn(a)]
            follow = [
                _Follow(
                    bond_animation(mob),
                    (atom(key[0]), atom(key[1])),
                    [structure.point(new_model.site(i).position) for i in key[:2]],
                )
                for key, mob in arrival.get(k, [])
            ]
            if slide or follow:
                images.append(AnimationGroup(*slide, *follow))  # atoms first: bonds follow them
        kept = set(change["new_sites"]) & set(change["old_sites"])  # redrawn originals, if any
        swap, extras = [], []
        for i in kept:
            animations, more = _morph_site(change["old_sites"][i], change["new_sites"][i])
            swap += animations
            extras += more
        gone = [_vanish(m) for m in change["old_bonds"].values()]  # through the old boundary
        swap += [bond_animation(m) for _, m in arrival.get(0, [])]
        phases = [AnimationGroup(*gone, *swap)] if gone or swap else []
        phases.append(_lagged(*images, lag_ratio=lag_ratio))
        if None in arrival:
            phases.append(AnimationGroup(*[bond_animation(m) for _, m in arrival[None]]))
        added = [m for i, m in change["new_sites"].items() if i not in kept]
        super().__init__(
            structure,
            change,
            AnimationGroup(*phases, lag_ratio=1.0),
            preadd=[*added, *change["new_bonds"].values()],
            temporary=extras,
            leaving=change["old_bonds"].values(),
            run_time=run_time,
            **kwargs,
        )


class BuildFromBasis(_Change):
    """Build a crystal on screen from its Bravais lattice and atomic basis: the basis atoms
    appear lattice point after lattice point, then the bonds.

    ``structure`` is the finished crystal, not yet in the scene. The lattice and the basis are
    found from it (:func:`physics_manim.core.lattice.basis_origins`); ``origins`` (site ID →
    lattice point in Å, e.g. from :func:`~physics_manim.core.lattice.from_lattice`) overrides
    that. ``atom_animation`` and ``bond_animation`` take a mobject
    and return its animation, so an animation class (``FadeIn``, ``GrowFromCenter``, ...) works.
    By default the atoms grow out of their own centre, or out of their lattice point when the
    points are drawn.

    ``points=True`` draws the lattice points first (``point_color`` dots) and fades them at the
    end unless ``keep_points``. Drawn points are those inside the box spanned by the drawn atoms
    and by the points that kept their whole basis; in a cut cluster, atoms whose point lies
    outside it grow in place. Lattice vectors are a separate animation,
    :class:`ShowLatticeVectors`.
    """

    def __init__(
        self,
        structure: Structure,
        origins: dict | None = None,
        points: bool = False,
        point_color=WHITE,
        keep_points: bool = False,
        atom_animation=None,
        bond_animation=GrowFromCenter,
        lag_ratio: float = 0.15,
        run_time: float | None = None,
        **kwargs,
    ):
        if origins is None:
            origins = basis_origins(structure.model)
        drawn = [s.id for s in structure.model.sites if _drawn(structure.atom(s.id))]
        by_point: dict = {}
        for site_id, origin in origins.items():
            by_point.setdefault(tuple(np.round(origin, 6)), []).append(site_id)
        shown = _points_inside(structure, drawn, by_point) if points else []
        dots = Group(
            *[
                Sphere(radius=0.08, resolution=(16, 8), color=point_color)
                .set_shading(0, 0, 0)
                .move_to(structure.point(np.array(point)))
                for point in shown
            ]
        )
        grow = []
        for point, ids in sorted(by_point.items()):
            atoms = [i for i in ids if i in drawn]
            if not atoms:
                continue
            if atom_animation is not None:
                parts = [atom_animation(structure.atom(i)) for i in atoms]
            else:
                anchor = structure.point(np.array(point)) if point in shown else None
                parts = [
                    GrowFromPoint(
                        structure.atom(i), structure.site_point(i) if anchor is None else anchor
                    )
                    for i in atoms
                ]
            grow.append(AnimationGroup(*parts))
        bonds = [bond_animation(m) for m in structure.bonds.values() if _drawn(m)]
        build = [_lagged(*grow, lag_ratio=lag_ratio), _together(*bonds)]
        animations = []
        if points:
            # One animation drives the dots for the whole run (in, hold, out): two animations on
            # the same mobjects inside one group would overwrite each other every frame.
            fade_in, fade_out = 0.15, (None if keep_points else 0.88)
            build.insert(0, _nothing(run_time=fade_in * 6))
            if not keep_points:
                build.append(_nothing())

            def opacity(mob, alpha):
                level = min(alpha / fade_in, 1.0)
                if fade_out is not None and alpha > fade_out:
                    level = max(0.0, (1 - alpha) / (1 - fade_out))
                    if structure.submobjects[-1] is not dots:
                        # Fading over the finished crystal: draw the dots last (see _Change).
                        structure.remove(dots).add(dots)
                mob.set_opacity(level)

            timeline = AnimationGroup(*build, lag_ratio=1.0)
            animations.append(UpdateFromAlphaFunc(dots, opacity, run_time=timeline.run_time))
        else:
            timeline = AnimationGroup(*build, lag_ratio=1.0)
        self.dots, self.keep_points = dots, keep_points
        super().__init__(
            structure,
            _unchanged(structure),
            *animations,
            timeline,
            behind=[dots],
            run_time=run_time or (6.0 if points else 4.0),
            **kwargs,
        )

    def clean_up_from_scene(self, scene) -> None:
        super().clean_up_from_scene(scene)
        if self.keep_points:
            scene.bring_to_back(self.dots)  # drawn before the crystal, as during the animation


def _points_inside(structure: Structure, drawn, by_point) -> list:
    """Lattice points inside the box of the drawn atoms and of the points with a whole basis."""
    basis = max((len(ids) for ids in by_point.values()), default=0)
    corners = [structure.model.site(i).position for i in drawn]
    corners += [point for point, ids in by_point.items() if len(ids) == basis]
    corners = np.array(corners, dtype=float).reshape(-1, 3)
    # ponytail: an axis-aligned box; take a point filter if a lattice needs a finer cut.
    low = corners.min(axis=0, initial=np.inf) - 1e-6
    high = corners.max(axis=0, initial=-np.inf) + 1e-6
    return [p for p in sorted(by_point) if np.all(low <= p) and np.all(np.array(p) <= high)]


def _corner(points) -> np.ndarray:
    """The point with the smallest x, then y, then z."""
    return min((np.asarray(p, dtype=float) for p in points), key=lambda p: tuple(np.round(p, 6)))


class ShowLatticeVectors(_Change):
    """Lattice vectors as flat arrows from the lattice point ``origin`` (Å), each turning about
    its own axis to face the camera. They grow out of their start, stay, and shrink back into
    it; ``keep=True`` leaves them in the scene (``animation.arrows``) once grown.

    By default the vectors are the crystal's primitive ones
    (:func:`physics_manim.core.lattice.primitive_vectors`) and they start on the occupied
    lattice point with the smallest x, then y, then z — a corner of a textbook cell. With
    ``lattice`` given they start on the site with the smallest x, y, z unless ``origin`` says.
    """

    def __init__(
        self,
        structure: Structure,
        lattice=None,
        origin=None,
        colors=(RED, GREEN, BLUE),
        keep: bool = False,
        run_time: float = 3.0,
        **kwargs,
    ):
        model = structure.model
        if lattice is None:
            lattice = primitive_vectors(model)
            if origin is None:  # an occupied lattice point: an atom on its own point
                origins = basis_origins(model)
                origin = _corner(
                    s.position for s in model.sites if np.allclose(s.position, origins[s.id])
                )
        if origin is None:
            origin = _corner(s.position for s in model.sites)
        start = structure.point(np.asarray(origin, dtype=float))
        scale = structure.scale_factor
        arrows = Group(
            *[
                _flat_arrow(start, np.asarray(v, dtype=float) * scale, c, structure.frame)
                for v, c in zip(lattice, colors, strict=False)
            ]
        )
        arrows.apply_depth_test()

        def grow(mob, alpha):
            if keep:
                fraction = min(alpha / 0.5, 1.0)
            else:
                fraction = min(alpha / 0.3, 1.0, (1 - alpha) / 0.3)
            for arrow in mob.submobjects:
                arrow.fraction = _smooth(max(fraction, 0.0))
                _face_arrow(arrow)

        self.arrows, self.keep = arrows, keep
        super().__init__(
            structure,
            _unchanged(structure),
            UpdateFromAlphaFunc(arrows, grow),
            temporary=[arrows],
            run_time=run_time,
            **kwargs,
        )

    def clean_up_from_scene(self, scene) -> None:
        super().clean_up_from_scene(scene)
        if self.keep:
            scene.add(self.arrows)


SAMPLES = 1000  # MoveHideVolume finds boundary crossings to 1/SAMPLES of its run time


class _Timeline(Animation):
    """Animations of one mobject at given fractions of the time, one after another.

    manimgl's ``Succession`` gives each child an equal share of the time whatever its run time,
    so a site that disappears and comes back needs its own schedule. ``steps`` are
    ``(start, end, animation, shows)`` in time order. Before its first step the mobject is as
    that step begins (a ``FadeIn`` hides it); a later step that shows the mobject first puts its
    drawn state back, so there is something to show; between steps it stays as the last left it.
    """

    def __init__(self, mobject: Mobject, steps, **kwargs):
        self.steps = steps
        self.drawn = mobject.copy()
        self.current = -1
        super().__init__(mobject, rate_func=lambda a: a, **kwargs)

    def begin(self) -> None:
        self.current = -1
        self._enter(0)

    def _enter(self, index: int) -> None:
        while self.current < index:
            if self.current >= 0:
                self.steps[self.current][2].finish()
            self.current += 1
            _, _, animation, shows = self.steps[self.current]
            if shows and self.current > 0:
                self.mobject.become(self.drawn)
            animation.begin()

    def interpolate(self, alpha: float) -> None:
        index = max((i for i, step in enumerate(self.steps) if step[0] <= alpha), default=0)
        self._enter(index)
        start, end, animation, _ = self.steps[index]
        animation.interpolate(min(max((alpha - start) / (end - start), 0.0), 1.0))

    def update_mobjects(self, dt: float) -> None:
        self.steps[max(self.current, 0)][2].update_mobjects(dt)

    def finish(self) -> None:
        self._enter(len(self.steps) - 1)
        self.steps[-1][2].finish()

    def clean_up_from_scene(self, scene) -> None:
        pass  # the parts belong to the structure; a FadeOut step must not remove them


def _events(shown: np.ndarray, times: np.ndarray) -> list[tuple[float, bool]]:
    """``(time, shows)`` wherever ``shown`` (one value per time) changes."""
    flips = np.flatnonzero(shown[1:] != shown[:-1]) + 1
    return [(float(times[k - 1] + times[k]) / 2, bool(shown[k])) for k in flips]


def _schedule(events, fade: float, make) -> list:
    """Steps for :class:`_Timeline`: each event's animation lasts ``fade``, centred on its
    time, cut short so it ends before the next event's begins."""
    steps = []
    for j, (time, shows) in enumerate(events):
        start = max(time - fade / 2, 0.0, steps[-1][1] if steps else 0.0)
        end = min(time + fade / 2, 1.0)
        if j + 1 < len(events):
            end = min(end, (time + events[j + 1][0]) / 2)
        end = max(end, start + 1e-6)
        steps.append((start, end, make(shows), shows))
    return steps


class MoveHideVolume(_Change):
    """Move a hide volume (SPEC D24) from its start values to its saved state: each site
    disappears or appears when the boundary passes it, every crossing separately, bonds with
    their ends.

    The structure must show the volume in its start state
    (``Structure.from_config(config, start=True)``); ``start`` overrides the stored start values
    (e.g. ``{"radius": 12.0}``). The volume's centre, rotation and sizes run linearly between
    the two states as ``rate_func`` of the animation's time (it may turn back; the volume ends
    where ``rate_func(1)`` leaves it, the saved state for the usual ones). ``rate_func`` given
    to ``Scene.play`` counts too: the schedule is made when the animation begins. A site's
    visibility is its style, and no active volume (this one or another) covering it; a bond
    shows when both ends do and its style lets it. Crossings are found from samples every
    1/1000 of the run time, so a pass shorter than that is missed. Each crossing plays
    ``appear`` or ``disappear`` (an animation class, or any ``mobject -> Animation``) for
    ``fade`` of the run time, centred on the crossing and cut short before the next crossing of
    the same site. ``show_outline`` draws the volume's edges while it moves.
    """

    def __init__(
        self,
        structure: Structure,
        name: str,
        start: dict | None = None,
        appear=FadeIn,
        disappear=FadeOut,
        fade: float = 0.15,
        show_outline: bool = False,
        outline_color: str = "#00FFFF",
        rate_func=None,
        run_time: float = 3.0,
        **kwargs,
    ):
        definition = structure.volume(name)
        moving = definition if start is None else replace(definition, start=start)
        if not moving.start:
            raise ValueError(f"hide volume {name!r} has no start values to move from")
        if structure.volume_states[name] != moving.started():
            raise ValueError(
                f"the structure does not show hide volume {name!r} in its start state; build it "
                "with Structure.from_config(config, start=True) or start_volumes=True"
            )
        self.moving, self.volume_name = moving, name  # Animation keeps its own .name
        self.appear, self.disappear, self.fade = appear, disappear, fade
        self.show_outline, self.outline_color = show_outline, outline_color
        self.animated: list[Mobject] = []
        super().__init__(
            structure,
            _unchanged(structure),
            _nothing(),
            run_time=run_time,
            rate_func=rate_func or _smooth,
            **kwargs,
        )

    def begin(self) -> None:
        self._plan(self.rate_func)  # as Scene.play left it
        super().begin()

    def _plan(self, rate) -> None:
        structure, moving, name = self.structure, self.moving, self.volume_name
        model, sheet = structure.model, structure.sheet
        sites = model.sites
        positions = np.array([s.position for s in sites], dtype=float)
        others = [s for n, s in structure.volume_states.items() if n != name]
        styled = np.array([sheet.site(s).visible is not False for s in sites])
        free = styled & ~np.isin([s.id for s in sites], list(covered(model, others)))
        times = np.linspace(0.0, 1.0, SAMPLES + 1)
        shown = np.array([free & ~moving.at(rate(a)).contains(model, positions) for a in times])
        column = {s.id: k for k, s in enumerate(sites)}
        # where the rate function leaves the volume: the saved state, unless it turns back
        end_state = replace(moving, start=None) if rate(1.0) == 1.0 else moving.at(rate(1.0))
        change = structure.replace_model(model, [end_state])

        def drawn(build):
            """A drawn part even where the volumes hide it now and at the end."""
            masked, structure.masked = structure.masked, set()
            try:
                return build()
            finally:
                structure.masked = masked

        preadd, temporary, leaving, timelines = [], [], [], []

        def animate(key, now, later, events, build) -> None:
            first, last = events[0][1] is False, events[-1][1]  # shown at the start, at the end
            if first:
                mob = now[key]  # drawn now
                if not last:
                    leaving.append(mob)
            elif last:
                mob = later[key]
                preadd.append(mob)
            else:
                mob = drawn(build)
                temporary.append(mob)
            make = self.appear, self.disappear
            steps = _schedule(events, self.fade, lambda shows: make[0 if shows else 1](mob))
            timelines.append(_Timeline(mob, steps))
            self.animated.append(mob)

        for site in sites:
            events = _events(shown[:, column[site.id]], times)
            if events:
                later = change["new_sites"] if site.id in change["new_sites"] else structure.atoms
                animate(
                    site.id,
                    structure.atoms,
                    later,
                    events,
                    lambda site=site: structure.make_site(site),
                )
        for bond in structure.all_bonds(model):
            if bond.key not in structure.bonds or sheet.bond(model, bond).visible is False:
                continue
            both = shown[:, column[bond.a]] & shown[:, column[bond.b]]
            events = _events(both, times)
            if events:
                later = change["new_bonds"] if bond.key in change["new_bonds"] else structure.bonds
                animate(
                    bond.key,
                    structure.bonds,
                    later,
                    events,
                    lambda bond=bond: structure.make_bond(model, bond),
                )
        if structure.images:
            images, image_bonds = drawn(
                lambda: structure.make_images(
                    model, structure.all_bonds(model), list(structure.images)
                )
            )
            for key in structure.images:
                events = _events(shown[:, column[key[0]]], times)
                if events:
                    animate(
                        key,
                        structure.images,
                        change["new_images"],
                        events,
                        lambda key=key: images[key],
                    )
            for key in structure.image_bonds:
                a, b, _ = key[0]
                events = _events(shown[:, column[a]] & shown[:, column[b]], times)
                if events:
                    animate(
                        key,
                        structure.image_bonds,
                        change["new_image_bonds"],
                        events,
                        lambda key=key: image_bonds[key],
                    )
        if self.show_outline:
            color = self.outline_color
            outline = structure.match_scene(structure.volume_outline(moving.started(), color))

            def follow(mob, alpha):
                mob.become(structure.volume_outline(moving.at(rate(alpha)), color))
                mob.set_stroke(opacity=min(1.0, 10 * alpha, 10 * (1 - alpha)))

            timelines.append(UpdateFromAlphaFunc(outline, follow))
            temporary.append(outline)
        self.change = change
        self.preadd, self.temporary = preadd, temporary
        self.leaving = {id(m) for m in leaving}
        self.animations = [_together(*timelines, run_time=1.0)]
        self.build_animations_with_timings(0.0)
        self.calculate_max_end_time()

    def interpolate(self, alpha: float) -> None:
        super().interpolate(alpha)
        # A part faded out still writes depth (see _Change): draw it after everything else, so
        # it hides nothing while it is invisible.
        hidden = {id(m) for m in self.animated if _invisible(m)}
        if hidden:
            parts = self.structure.submobjects
            self.structure.set_submobjects(
                [m for m in parts if id(m) not in hidden] + [m for m in parts if id(m) in hidden]
            )


def _invisible(mob: Mobject) -> bool:
    """No drawn part of ``mob`` shows (all opacities zero)."""
    for part in mob.get_family():
        if not part.has_points():
            continue
        opacity = part.get_opacity()
        if isinstance(part, VMobject):
            opacity = max(opacity, part.get_stroke_opacity())
        if opacity > 0:
            return False
    return True


__all__ = [
    "SUBSTITUTIONS",
    "VACANCY_BOND_MODES",
    "VACANCY_MODES",
    "BuildFromBasis",
    "CreateVacancy",
    "GrowSupercell",
    "MoveHideVolume",
    "ShowLatticeVectors",
    "ShowNeighbors",
    "Substitute",
]
