"""F1 demos on rock salt.

``NaClDefect``: the textbook NaCl cube is built from the fcc lattice and its two-ion basis,
the fcc primitive vectors are shown, then the neighbour shells of the central Cl, a chlorine
vacancy (F centre) and bromine substitutions, one per choreography (``fade`` twice: with a short
delay and at once). ``NaClVacancies``: the three vacancy choreographies one after another.
``NaClSupercell``: copies of the conventional cell dock into a 2×2×2 supercell.

Render: ``manimgl examples/f1_nacl.py NaClDefect -w --hd`` (and the other scenes).
"""

import numpy as np
from ase.build import bulk
from manimlib import IN, OUT, ThreeDScene

from physics_manim.core.lattice import from_lattice
from physics_manim.core.structure import Structure as Model
from physics_manim.core.style import Style, StyleLayer, StyleSheet, package_layer
from physics_manim.gl import Structure
from physics_manim.gl.animations import (
    VACANCY_MODES,
    BuildFromBasis,
    CreateVacancy,
    GrowSupercell,
    ShowLatticeVectors,
    ShowNeighbors,
    Substitute,
)

A = 5.64  # Å, NaCl lattice constant
FCC = [(0, A / 2, A / 2), (A / 2, 0, A / 2), (A / 2, A / 2, 0)]
BASIS = [("Na", (0, 0, 0)), ("Cl", (A / 2, 0, 0))]
# Smaller ions keep the centre visible (Cl- larger than Na+, as their ionic radii); vacancies
# and bromine carry LaTeX labels.
STYLE = StyleSheet(
    (
        package_layer(),
        StyleLayer(
            species={
                "Na": Style(radius=0.38),
                "Cl": Style(radius=0.5),
                "Br": Style(radius=0.55, label="auto"),
            },
            vacancies={"default": Style(label="auto")},
        ),
    )
)


def in_cube(position) -> bool:
    return bool(np.all(position >= -1e-6) and np.all(position <= A + 1e-6))


def nacl_cube(scene):
    """The textbook cube, its lattice points and its central Cl."""
    model, origins = from_lattice(FCC, BASIS, points=[(-2, 3)] * 3, keep=in_cube)
    crystal = Structure(model, sheet=STYLE, scale=0.6, origin=(A / 2,) * 3, frame=scene.frame)
    centre = min(model.sites, key=lambda s: np.linalg.norm(np.subtract(s.position, A / 2))).id
    scene.frame.reorient(-28, 72)
    scene.frame.add_updater(lambda frame, dt: frame.increment_theta(0.015 * dt))
    return model, origins, crystal, centre


class NaClDefect(ThreeDScene):
    def construct(self):
        model, origins, crystal, centre = nacl_cube(self)
        second_shell = [n.id for n in model.neighbor_shells(centre, 2)[1].neighbors]

        self.play(BuildFromBasis(crystal, origins))
        self.play(ShowLatticeVectors(crystal, FCC))
        self.wait(0.5)
        self.play(ShowNeighbors(crystal, centre, shells=2, keep=False))
        self.wait(0.5)
        self.play(CreateVacancy(crystal, centre))
        self.wait(1)
        for site, how, direction, lag in zip(
            second_shell[:4],
            ("ring", "morph", "fade", "fade"),
            (OUT, OUT, OUT, IN),
            (0.25, 0.25, 0.25, 0.0),
            strict=True,
        ):
            self.play(Substitute(crystal, site, "Br", how=how, direction=direction, lag_ratio=lag))
            self.wait(0.7)
        self.wait(1.5)


class NaClVacancies(ThreeDScene):
    """``lift`` on the central Cl, then ``together`` and ``morph`` on two edge-centre Cl."""

    def construct(self):
        model, _, crystal, centre = nacl_cube(self)
        edges = [n.id for n in model.neighbor_shells(centre, 2)[1].neighbors]
        self.add(crystal)
        self.wait(0.5)
        for site, how in zip((centre, edges[0], edges[2]), VACANCY_MODES, strict=True):
            self.play(CreateVacancy(crystal, site, how=how))
            self.wait(1)
        self.wait(1)


class NaClSupercell(ThreeDScene):
    def construct(self):
        cell = Model.from_ase(bulk("NaCl", "rocksalt", a=A, cubic=True))
        crystal = Structure(
            cell, sheet=STYLE, scale=0.34, origin=(A,) * 3, periodic_bonds=False, frame=self.frame
        )
        self.frame.reorient(-28, 72)
        self.add(crystal)
        self.wait(1)
        self.play(GrowSupercell(crystal, (2, 2, 2)))
        self.wait(2)
