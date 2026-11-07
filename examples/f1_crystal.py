"""F1 demo: a diamond crystal, its neighbour shells, a vacancy and a nitrogen substitution.

Render: ``manimgl examples/f1_crystal.py DiamondDefect -w`` (add ``--hd`` for 1080p).
"""

import numpy as np
from ase.build import bulk
from manimlib import ThreeDScene

from physics_manim.core.structure import Structure as Model
from physics_manim.gl import Structure
from physics_manim.gl.animations import CreateVacancy, ShowNeighbors, Substitute


def central_site(model: Model) -> int:
    positions = np.array([site.position for site in model.sites])
    centre = np.array(model.cell).sum(axis=0) / 2
    return model.sites[int(np.argmin(np.linalg.norm(positions - centre, axis=1)))].id


class DiamondDefect(ThreeDScene):
    def construct(self):
        model = Model.from_ase(bulk("C", "diamond", a=3.567, cubic=True)).repeat((2, 2, 2))
        crystal = Structure(model, scale=0.65, periodic_bonds=False)
        centre = central_site(model)
        nitrogen = model.neighbor_shells(centre, 1)[0].neighbors[0].id

        self.frame.reorient(-35, 65)
        self.frame.add_updater(lambda frame, dt: frame.increment_theta(0.08 * dt))
        self.add(crystal)
        self.wait(1)
        self.play(ShowNeighbors(crystal, centre, shells=2, keep=False))
        self.wait(0.5)
        self.play(CreateVacancy(crystal, centre))
        self.wait(0.5)
        self.play(Substitute(crystal, nitrogen, "N"))
        self.wait(2)
