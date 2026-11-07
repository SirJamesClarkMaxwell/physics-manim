"""F1 demos on rock salt.

``NaClDefect``: the textbook NaCl cube is built from the fcc lattice and its two-ion basis, then
the neighbour shells of the central Cl, a chlorine vacancy (F centre) and three bromine
substitutions, one per choreography. ``NaClSupercell``: the conventional cell grows into a
2×2×2 supercell.

Render: ``manimgl examples/f1_nacl.py NaClDefect -w --hd`` (and ``NaClSupercell``).
"""

import numpy as np
from ase.build import bulk
from manimlib import IN, OUT, ThreeDScene

from physics_manim.core.lattice import from_lattice
from physics_manim.core.structure import Structure as Model
from physics_manim.core.style import Style, StyleLayer, StyleSheet, package_layer
from physics_manim.gl import Structure
from physics_manim.gl.animations import (
    BuildFromBasis,
    CreateVacancy,
    GrowSupercell,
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


class NaClDefect(ThreeDScene):
    def construct(self):
        model, origins = from_lattice(FCC, BASIS, points=[(-2, 3)] * 3, keep=in_cube)
        crystal = Structure(model, sheet=STYLE, scale=0.6, origin=(A / 2,) * 3, frame=self.frame)
        centre = min(model.sites, key=lambda s: np.linalg.norm(np.subtract(s.position, A / 2))).id
        second_shell = [n.id for n in model.neighbor_shells(centre, 2)[1].neighbors]

        self.frame.reorient(-28, 72)
        self.frame.add_updater(lambda frame, dt: frame.increment_theta(0.015 * dt))
        self.play(BuildFromBasis(crystal, origins, lattice=FCC))
        self.wait(1)
        self.play(ShowNeighbors(crystal, centre, shells=2, keep=False))
        self.wait(0.5)
        self.play(CreateVacancy(crystal, centre))
        self.wait(1)
        for site, how, direction in zip(
            second_shell[:3], ("ring", "morph", "fade"), (OUT, OUT, IN)
        ):
            self.play(Substitute(crystal, site, "Br", how=how, direction=direction))
            self.wait(0.7)
        self.wait(1.5)


class NaClSupercell(ThreeDScene):
    def construct(self):
        cell = Model.from_ase(bulk("NaCl", "rocksalt", a=A, cubic=True))
        crystal = Structure(
            cell, sheet=STYLE, scale=0.45, origin=(A,) * 3, periodic_bonds=False, frame=self.frame
        )
        self.frame.reorient(-28, 72)
        self.add(crystal)
        self.wait(1)
        self.play(GrowSupercell(crystal, (2, 2, 2)))
        self.wait(2)
