"""Semantic animations for :class:`physics_manim.gl.Structure` (SPEC D16).

Each physical operation has its own choreography, with parameters for its pace and variants.
Animations that change the structure update its model when created (like Manim's ``.animate``)
and swap the mobjects when they finish.
"""

from __future__ import annotations

import itertools

import numpy as np
from manimlib import (
    BLUE,
    GREEN,
    OUT,
    RED,
    WHITE,
    YELLOW,
    AnimationGroup,
    Cone,
    FadeIn,
    FadeOut,
    Group,
    GrowFromPoint,
    LaggedStart,
    Line3D,
    Mobject,
    Sphere,
    Succession,
    Torus,
    Transform,
    UpdateFromAlphaFunc,
)

from physics_manim.gl.structure import Structure, _face_camera, _hex, _see_through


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


def _arrow(start, end, color, width: float = 0.05, tip: float = 0.28) -> Group:
    """A solid 3D arrow (cylinder and cone) in scene units; reads from any camera angle."""
    start, end = np.asarray(start, dtype=float), np.asarray(end, dtype=float)
    length = np.linalg.norm(end - start)
    unit = (end - start) / length
    tip = min(tip, 0.4 * length)
    head = Cone(height=tip, radius=1.8 * width, axis=unit, resolution=(24, 2), color=color)
    apex = head.get_points()[np.argmax(head.get_points() @ unit)]
    head.shift(end - apex)
    shaft = Line3D(start, end - 0.9 * tip * unit, width=width, resolution=(12, 2), color=color)
    return Group(shaft, head)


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
    it runs); the rest of ``change["new_..."]`` joins at the end. ``temporary`` helpers (rings)
    are drawn after the structure, ``behind`` helpers (lattice) before it: manimgl does not sort
    by depth, and a see-through part (even at zero opacity) hides what is drawn after it.
    """

    def __init__(
        self,
        structure: Structure,
        change: dict,
        *animations,
        preadd=(),
        temporary=(),
        behind=(),
        **kwargs,
    ):
        self.structure = structure
        self.change = change
        self.preadd = list(preadd)
        self.temporary = list(temporary)  # helpers dropped at the end
        self.behind = list(behind)
        super().__init__(*animations, **kwargs)
        _own(self, structure)

    def begin(self) -> None:
        # Draw order: lattice, static opaque parts, parts that change, helpers, and static
        # see-through parts last, so none of them hides a moving part behind it.
        changing = [*self.change["old_sites"].values(), *self.change["old_bonds"].values()]
        moving = {id(m) for m in changing}
        static = [m for m in self.structure.submobjects if id(m) not in moving]
        self.structure.set_submobjects(
            [
                *self.behind,
                *[m for m in static if not _see_through(m)],
                *changing,
                *self.preadd,
                *self.temporary,
                *[m for m in static if _see_through(m)],
            ]
        )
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

    - ``"lift"``: the atom lifts out along ``lift`` and fades, then the empty site appears;
    - ``"together"``: the atom lifts out while the empty site appears;
    - ``"morph"``: the atom turns into the empty site in place.

    ``bonds`` picks what the site's bonds do (default: the match of ``how``, i.e. ``"regrow"``,
    ``"together"``, ``"morph"``): ``"regrow"`` retracts them to the neighbours and grows the
    vacancy bonds back from there, ``"together"`` fades one set out while the other fades in,
    ``"morph"`` turns each bond into its vacancy bond. With ``how="lift"`` the old bonds go
    before the atom leaves and the new ones come with the empty site; otherwise all is at once.
    """

    def __init__(
        self,
        structure: Structure,
        site_id: int,
        how: str = "lift",
        bonds: str | None = None,
        lift=OUT,
        run_time: float | None = None,
        **kwargs,
    ):
        if how not in VACANCY_MODES:
            raise ValueError(f"how must be one of {VACANCY_MODES}, not {how!r}")
        bonds = bonds or dict(zip(VACANCY_MODES, VACANCY_BOND_MODES, strict=True))[how]
        if bonds not in VACANCY_BOND_MODES:
            raise ValueError(f"bonds must be one of {VACANCY_BOND_MODES}, not {bonds!r}")
        change = structure.replace_model(structure.model.with_vacancy(site_id))
        old_atom, ghost = change["old_sites"][site_id], change["new_sites"][site_id]
        old_bonds, new_bonds = change["old_bonds"], change["new_bonds"]

        def far(key):
            return _far_end(structure, key, site_id)

        preadd, temporary = [], []
        if bonds == "regrow":
            bonds_out = [m.animate.scale(1e-3, about_point=far(k)) for k, m in old_bonds.items()]
            bonds_in = [GrowFromPoint(m, far(k)) for k, m in new_bonds.items()]
            preadd += new_bonds.values()
        elif bonds == "together":
            bonds_out = [_vanish(m) for m in old_bonds.values()]
            bonds_in = [FadeIn(m) for m in new_bonds.values()]
            preadd += new_bonds.values()
        else:
            bonds_out = [
                Transform(m, new_bonds[k].copy()) if k in new_bonds else _vanish(m)
                for k, m in old_bonds.items()
            ]
            fresh = [m for k, m in new_bonds.items() if k not in old_bonds]
            bonds_in = [FadeIn(m) for m in fresh]
            preadd += fresh
        if how == "morph":
            atom_out, extras = _morph_site(old_atom, ghost)
            atom_in = []
            temporary += extras
        else:
            rise = np.asarray(lift, dtype=float) * 1.2 * structure.scale_factor
            atom_out = [_vanish(old_atom, shift=rise, scale=0.4)]
            atom_in = [FadeIn(ghost, scale=0.6)]
            preadd.append(ghost)
        if how == "lift":
            phases = [_lagged(*bonds_out, lag_ratio=0.1)] if bonds_out else []
            phases += [*atom_out, AnimationGroup(*atom_in, *bonds_in, lag_ratio=0.15)]
            timeline = AnimationGroup(*phases, lag_ratio=1.0)
        else:
            # Regrowing bonds retract first, then grow back.
            lag = 1.0 if bonds == "regrow" else 0.0
            bond_change = AnimationGroup(_together(*bonds_out), _together(*bonds_in), lag_ratio=lag)
            timeline = AnimationGroup(*atom_out, *atom_in, bond_change)
        if run_time is None:
            run_time = 4.0 if how == "lift" else 2.0
        super().__init__(
            structure,
            change,
            timeline,
            preadd=preadd,
            temporary=temporary,
            run_time=run_time,
            **kwargs,
        )


SUBSTITUTIONS = ("ring", "morph", "fade")


class Substitute(_Change):
    """Replace the element on a site. Three choreographies:

    - ``"ring"``: a ring in the new element's colour sweeps over the atom while it morphs;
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
        how: str = "ring",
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
        gone = [_vanish(m) for k, m in change["old_bonds"].items() if k not in change["new_bonds"]]
        added = [m for k, m in change["new_bonds"].items() if k not in change["old_bonds"]]
        preadd = list(added)
        if how == "fade":
            step = np.asarray(direction, dtype=float) * 1.2 * structure.scale_factor
            atom = AnimationGroup(
                _vanish(old_atom, shift=step), FadeIn(new_atom, shift=step), lag_ratio=lag_ratio
            )
            preadd.append(new_atom)
            atom, extras = [atom], []
        else:
            atom, extras = _morph_site(old_atom, new_atom)
        parts = [*atom, *bonds, *gone, *[FadeIn(m) for m in added]]
        if how == "ring":
            radius = max(new_atom.get_width(), old_atom.get_width(), 0.1) / 2
            ring = Torus(r1=radius * 1.6, r2=radius * 0.08, resolution=(48, 8))
            color = structure.sheet.site(change["model"].site(site_id)).color
            ring.set_color(_hex(color)).move_to(structure.site_point(site_id))
            parts.insert(0, Succession(FadeIn(ring, scale=0.3), _vanish(ring, scale=1.8)))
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
            run_time=run_time,
            **kwargs,
        )


class GrowSupercell(_Change):
    """Grow a periodic structure to a ``reps`` supercell: copies of the cell slide out of it
    along the lattice vectors, image after image, each with its own bonds; the bonds that join
    a copy to the ones already there appear as it lands. Bonds through the supercell boundary
    (``periodic_bonds``) come last.

    ``lag_ratio`` spaces the images. Site IDs of the original cell stay (image ``k`` gets
    ``k * m + id``, ``m`` = largest ID + 1, as :meth:`Structure.repeat`), so later animations
    can still address them.
    """

    def __init__(
        self,
        structure: Structure,
        reps=(2, 2, 2),
        lag_ratio: float = 0.25,
        run_time: float = 4.0,
        **kwargs,
    ):
        model = structure.model
        if model.cell is None:
            raise ValueError("GrowSupercell needs a structure with a lattice cell")
        stride = max(site.id for site in model.sites) + 1  # Structure.repeat's ID rule
        cell = np.array(model.cell)
        change = structure.replace_model(model.repeat(tuple(reps)))
        # Each new bond arrives with the later of its two images; through the boundary: last.
        arrival: dict = {}
        for key, mob in change["new_bonds"].items():
            if _drawn(mob):
                k = None if any(key[2]) else max(key[0] // stride, key[1] // stride)
                arrival.setdefault(k, []).append((key, mob))
        images = []
        for k, image in enumerate(itertools.product(*(range(r) for r in reps))):
            if k == 0:
                continue
            shift = np.asarray(image, dtype=float) @ cell * structure.scale_factor
            atoms = [change["new_sites"][k * stride + site.id] for site in model.sites]
            slide = [FadeIn(a, shift=shift) for a in atoms if _drawn(a)]
            join = []
            for key, mob in arrival.get(k, []):
                inside = key[0] // stride == key[1] // stride
                if inside:
                    slide.append(FadeIn(mob, shift=shift))
                else:
                    join.append(FadeIn(mob))
            if slide or join:
                images.append(AnimationGroup(_together(*slide), _together(*join), lag_ratio=1.0))
        kept = set(change["new_sites"]) & set(change["old_sites"])  # redrawn originals, if any
        swap, extras = [], []
        for i in kept:
            animations, more = _morph_site(change["old_sites"][i], change["new_sites"][i])
            swap += animations
            extras += more
        gone = [_vanish(m) for m in change["old_bonds"].values()]
        swap += [FadeIn(m) for _, m in arrival.get(0, [])]
        phases = [AnimationGroup(*gone, *swap)] if gone or swap else []
        phases.append(_lagged(*images, lag_ratio=lag_ratio))
        if None in arrival:
            phases.append(AnimationGroup(*[FadeIn(m) for _, m in arrival[None]]))
        added = [m for i, m in change["new_sites"].items() if i not in kept]
        super().__init__(
            structure,
            change,
            AnimationGroup(*phases, lag_ratio=1.0),
            preadd=[*added, *change["new_bonds"].values()],
            temporary=extras,
            run_time=run_time,
            **kwargs,
        )


class BuildFromBasis(_Change):
    """Build a crystal on screen from a Bravais lattice and its atomic basis.

    The lattice points appear with the lattice vectors (``lattice``, drawn as 3D arrows), the
    basis atoms grow out of their lattice points one point after another, the bonds appear and
    (unless ``keep_lattice``) the lattice fades. ``structure`` is the finished crystal (for
    example from :func:`physics_manim.core.lattice.from_lattice`), not yet in the scene;
    ``origins`` maps each site ID to its lattice point in Å.

    Drawn lattice points are those inside the box spanned by the drawn atoms and by the points
    that kept their whole basis. In a cut cluster some atoms hang on points outside that box;
    they grow in place instead. The arrows start at the drawn point from which most of them end
    on drawn points (the first such point in sorted order); an arrow may end past the fragment.
    """

    def __init__(
        self,
        structure: Structure,
        origins: dict,
        lattice=None,
        point_color=WHITE,
        keep_lattice: bool = False,
        lag_ratio: float = 0.15,
        run_time: float = 6.0,
        **kwargs,
    ):
        drawn = [s.id for s in structure.model.sites if _drawn(structure.atom(s.id))]
        by_point: dict = {}
        for site_id, origin in origins.items():
            by_point.setdefault(tuple(np.round(origin, 6)), []).append(site_id)
        basis = max((len(ids) for ids in by_point.values()), default=0)
        corners = [structure.model.site(i).position for i in drawn]
        corners += [point for point, ids in by_point.items() if len(ids) == basis]
        corners = np.array(corners, dtype=float).reshape(-1, 3)
        # ponytail: an axis-aligned box; take a point filter if a lattice needs a finer cut.
        low, high = corners.min(axis=0, initial=np.inf), corners.max(axis=0, initial=-np.inf)

        def inside(point) -> bool:
            return bool(np.all(point >= low - 1e-6) and np.all(point <= high + 1e-6))

        shown = [point for point in sorted(by_point) if inside(np.array(point))]
        dots = Group(
            *[
                Sphere(radius=0.08, resolution=(16, 8), color=point_color)
                .set_shading(0, 0, 0)
                .move_to(structure.point(np.array(point)))
                for point in shown
            ]
        )
        arrows = Group()
        if lattice is not None:
            vectors = [np.asarray(v, dtype=float) for v in lattice]
            targets = set(shown)

            def reach(point) -> int:
                return sum(tuple(np.round(np.add(point, v), 6)) in targets for v in vectors)

            origin = np.array(max(shown, key=reach, default=(0.0, 0.0, 0.0)))
            for vector, color in zip(vectors, (RED, GREEN, BLUE), strict=True):
                ends = structure.point(origin), structure.point(origin + vector)
                arrows.add(_arrow(*ends, color))
        grow = []
        for point, ids in sorted(by_point.items()):
            atoms = [i for i in ids if i in drawn]
            if not atoms:
                continue
            anchor = structure.point(np.array(point)) if point in shown else None
            grow.append(
                AnimationGroup(
                    *[
                        GrowFromPoint(
                            structure.atom(i), structure.site_point(i) if anchor is None else anchor
                        )
                        for i in atoms
                    ]
                )
            )
        bonds = [FadeIn(m) for m in structure.bonds.values() if _drawn(m)]
        lattice_mobjects = Group(dots, arrows)
        # One animation drives the lattice for the whole run (in, hold, out): two animations on
        # the same mobjects inside one group would overwrite each other every frame.
        fade_in, fade_out = 0.15, (None if keep_lattice else 0.88)

        def lattice_opacity(mob, alpha):
            opacity = min(alpha / fade_in, 1.0)
            if fade_out is not None and alpha > fade_out:
                opacity = max(0.0, (1 - alpha) / (1 - fade_out))
                if structure.submobjects[-1] is not arrows:
                    # Fading over the finished crystal: draw it last (see _Change).
                    structure.remove(dots, arrows).add(dots, arrows)
            mob.set_opacity(opacity)

        pause = _nothing(run_time=fade_in * 6)
        phases = [pause, _lagged(*grow, lag_ratio=lag_ratio), _together(*bonds)]
        if not keep_lattice:
            phases.append(_nothing())
        build = AnimationGroup(*phases, lag_ratio=1.0)
        show_lattice = UpdateFromAlphaFunc(
            lattice_mobjects, lattice_opacity, run_time=build.run_time
        )
        nothing = {
            "model": structure.model,
            "old_sites": {},
            "new_sites": {},
            "old_bonds": {},
            "new_bonds": {},
        }
        self.lattice_mobjects = lattice_mobjects
        self.keep_lattice = keep_lattice
        super().__init__(
            structure,
            nothing,
            show_lattice,
            build,
            behind=[dots, arrows],
            run_time=run_time,
            **kwargs,
        )

    def clean_up_from_scene(self, scene) -> None:
        super().clean_up_from_scene(scene)
        if self.keep_lattice:
            scene.add(self.lattice_mobjects)


__all__ = [
    "SUBSTITUTIONS",
    "VACANCY_BOND_MODES",
    "VACANCY_MODES",
    "BuildFromBasis",
    "CreateVacancy",
    "GrowSupercell",
    "ShowNeighbors",
    "Substitute",
]
