"""Semantic animations for :class:`physics_manim.gl.Structure` (SPEC D16).

Each physical operation has its own choreography. Animations that change the structure update
its model when created (like Manim's ``.animate``) and swap the mobjects when they finish.
"""

from __future__ import annotations

import numpy as np
from manimlib import (
    YELLOW,
    AnimationGroup,
    FadeIn,
    FadeOut,
    GrowFromPoint,
    LaggedStart,
    Sphere,
    Succession,
    Torus,
    Transform,
)

from physics_manim.core.structure import Neighbor
from physics_manim.gl.structure import Structure


def _far_end(structure: Structure, key, site_id: int) -> np.ndarray:
    """Scene point of the end of bond ``key`` that is not ``site_id`` (image included)."""
    a = key[0]
    if a == site_id:
        return structure.site_point(a) + structure.model.bond_vector(*key) * structure.scale_factor
    return structure.site_point(a)


class ShowNeighbors(AnimationGroup):
    """Shells of neighbours light up one by one, each announced by a wave from the centre.

    The centre pulses, a translucent sphere grows to each shell radius and fades, and the
    shell's atoms swell and take ``colors[k]``. The highlight stays; ``keep=False`` returns the
    atoms to their style at the end.
    """

    def __init__(
        self,
        structure: Structure,
        site_id: int,
        shells: int = 1,
        colors=(YELLOW, "#ff9f43", "#ee5a24"),
        keep: bool = True,
        run_time: float = 3.0,
        **kwargs,
    ):
        centre = structure.site_point(site_id)
        found = structure.model.neighbor_shells(site_id, shells)
        steps = []
        centre_atom = structure.atom(site_id)
        if len(centre_atom.get_family()) > 1 or centre_atom.has_points():
            steps.append(centre_atom.animate(rate_func=_there_and_back_soft).scale(1.35))
        for k, shell in enumerate(found):
            color = colors[min(k, len(colors) - 1)]
            radius = shell.distance * structure.scale_factor
            wave = Sphere(radius=radius, resolution=(32, 16), color=color).set_opacity(0.12)
            wave.move_to(centre)
            atoms = [structure.atom(n.id) for n in shell.neighbors if _is_drawn(structure, n)]
            lights = [
                atom.animate(rate_func=_there_and_back_soft if not keep else _smooth)
                .scale(1.25)
                .set_color(color)
                for atom in atoms
            ]
            steps.append(
                AnimationGroup(
                    Succession(GrowFromPoint(wave, centre), FadeOut(wave, scale=1.15)),
                    LaggedStart(*lights, lag_ratio=0.15),
                    lag_ratio=0.45,
                )
            )
        super().__init__(Succession(*steps), run_time=run_time, **kwargs)


def _is_drawn(structure: Structure, neighbor: Neighbor) -> bool:
    # Images of a site in a small cell share its mobject; animate it once.
    return neighbor.shift == (0, 0, 0) or structure.atom(neighbor.id).has_points()


def _smooth(t: float) -> float:
    return t * t * (3 - 2 * t)


def _there_and_back_soft(t: float) -> float:
    return _smooth(1 - abs(2 * t - 1))


class _Change(AnimationGroup):
    """Animation that swaps a structure's mobjects for a new model when it ends."""

    def __init__(self, structure: Structure, change: dict, *animations, **kwargs):
        self.structure = structure
        self.change = change
        super().__init__(*animations, **kwargs)

    def begin(self) -> None:
        # New mobjects join the structure first, so the scene does not add them separately.
        self.structure.add(*self.change["new_sites"].values(), *self.change["new_bonds"].values())
        super().begin()

    def clean_up_from_scene(self, scene) -> None:
        super().clean_up_from_scene(scene)
        self.structure.commit(self.change)


class CreateVacancy(_Change):
    """The atom's bonds retract to its neighbours, the atom lifts out and fades, and the empty
    site appears as a ghost with its dangling bonds growing back from the neighbours."""

    def __init__(self, structure: Structure, site_id: int, run_time: float = 3.0, **kwargs):
        change = structure.replace_model(structure.model.with_vacancy(site_id))
        old_atom = change["old_sites"][site_id]
        retract = [
            mob.animate.scale(1e-3, about_point=_far_end(structure, key, site_id))
            for key, mob in change["old_bonds"].items()
        ]
        lift = old_atom.animate.shift(1.2 * structure.scale_factor * np.array([0, 0, 1]))
        lift = lift.scale(0.3).set_opacity(0)
        ghost = change["new_sites"][site_id]
        grow = [
            GrowFromPoint(mob, _far_end(structure, key, site_id))
            for key, mob in change["new_bonds"].items()
        ]
        super().__init__(
            structure,
            change,
            Succession(
                *([LaggedStart(*retract, lag_ratio=0.1)] if retract else []),
                lift,
                AnimationGroup(FadeIn(ghost, scale=0.6), *grow, lag_ratio=0.15),
            ),
            run_time=run_time,
            **kwargs,
        )


class Substitute(_Change):
    """A ring sweeps over the atom while it morphs into the new element; its bonds recolour.

    Bonds that the new element no longer forms fade out, new ones fade in.
    """

    def __init__(
        self, structure: Structure, site_id: int, species: str, run_time: float = 2.5, **kwargs
    ):
        change = structure.replace_model(structure.model.with_substitution(site_id, species))
        centre = structure.site_point(site_id)
        old_atom = change["old_sites"].pop(site_id)
        new_atom = change["new_sites"].pop(site_id)
        radius = max(new_atom.get_width(), old_atom.get_width(), 0.1)
        ring = Torus(r1=radius * 0.9, r2=radius * 0.06, resolution=(48, 8))
        ring.set_color(new_atom.get_color() if new_atom.has_points() else YELLOW)
        ring.move_to(centre)
        # Kept bonds morph in place (the old mobjects stay in the structure); others fade.
        kept = [key for key in change["old_bonds"] if key in change["new_bonds"]]
        morphs = [Transform(old_atom, new_atom)] + [
            Transform(change["old_bonds"].pop(key), change["new_bonds"].pop(key)) for key in kept
        ]
        fades = [FadeOut(mob) for mob in change["old_bonds"].values()]
        fades += [FadeIn(mob) for mob in change["new_bonds"].values()]
        super().__init__(
            structure,
            change,
            AnimationGroup(
                Succession(FadeIn(ring, scale=0.3), FadeOut(ring, scale=1.8)),
                AnimationGroup(*morphs, *fades),
                lag_ratio=0.25,
            ),
            run_time=run_time,
            **kwargs,
        )


__all__ = ["CreateVacancy", "ShowNeighbors", "Substitute"]
