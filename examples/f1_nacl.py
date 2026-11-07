"""F1 demo on rock salt: the cubic NaCl cell with ions on every face (27 ions), its neighbour
shells, a chlorine vacancy (F centre) and a bromine substitution.

Render: ``manimgl examples/f1_nacl.py NaClDefect -w --hd``.
"""

import numpy as np
from ase.build import bulk
from manimlib import ThreeDScene

from physics_manim.core.structure import Structure as Model
from physics_manim.core.style import Style, StyleLayer, StyleSheet, package_layer
from physics_manim.gl import Structure
from physics_manim.gl.animations import CreateVacancy, ShowNeighbors, Substitute

A = 5.64  # Å, NaCl lattice constant


def cubic_cell() -> Model:
    """The conventional cell drawn the textbook way: ions at 0, a/2 and a on every axis."""
    crystal = bulk("NaCl", "rocksalt", a=A, cubic=True).repeat((2, 2, 2))
    cell = crystal[[i for i, p in enumerate(crystal.positions) if np.all(p <= A + 1e-6)]]
    cell.set_cell(np.zeros((3, 3)))  # a finite cluster: no cell, no periodic bonds
    cell.pbc = False
    return Model.from_ase(cell)


class NaClDefect(ThreeDScene):
    def construct(self):
        model = cubic_cell()
        centre = model.sites[
            int(np.argmin([np.linalg.norm(np.subtract(s.position, A / 2)) for s in model.sites]))
        ].id
        bromine = model.neighbor_shells(centre, 2)[1].neighbors[0].id  # a Cl of the 2nd shell
        # Smaller ions keep the centre visible (Cl- larger than Na+, as their ionic radii), and the
        # default vacancy violet is close to sodium's purple, so the ghost is white here.
        project = StyleLayer(
            species={"Na": Style(radius=0.38), "Cl": Style(radius=0.5)},
            vacancies={"default": Style(color=(1.0, 1.0, 1.0))},
        )
        sheet = StyleSheet((package_layer(), project))
        crystal = Structure(model, sheet=sheet, scale=0.6)

        self.frame.reorient(-28, 72)
        self.frame.add_updater(lambda frame, dt: frame.increment_theta(0.015 * dt))
        self.add(crystal)
        self.wait(1)
        self.play(ShowNeighbors(crystal, centre, shells=2, keep=False))
        self.wait(0.5)
        self.play(CreateVacancy(crystal, centre))
        self.wait(0.5)
        self.play(Substitute(crystal, bromine, "Br"))
        self.wait(2)
