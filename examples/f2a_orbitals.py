"""F2a: 2s + 2p → sp3, then two directed carbon hybrids → sigma / sigma*.

Render: ``manimgl examples/f2a_orbitals.py OrbitalDemo -w -l``.
Lengths are in Å. The diamond C–C separation 1.545 Å is sqrt(3)/4 times
the conventional lattice parameter 3.567 Å, rounded to three decimals
(Ashcroft & Mermin, Solid State Physics, diamond structure).
"""

import numpy as np
from manimlib import FadeOut, Group, Sphere, ThreeDScene

from physics_manim.core.quantum_chem import AtomicOrbital, Grid, Orbital, hybrid, overlap, z_eff
from physics_manim.gl import CombineOrbitals, Hybridize, OrbitalSurface, ShowOrbital

CC_ANGSTROM = 1.545


class OrbitalDemo(ThreeDScene):
    def construct(self):
        self.frame.reorient(-25, 65)
        grid = Grid((-2.5,) * 3, (5 / 47,) * 3, (48,) * 3)
        directions = [(1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)]
        atoms = [
            AtomicOrbital((0, 0, 0), 2, l, m, z_eff("C", 2, l))
            for l, m in ((0, 0), (1, 1), (1, -1), (1, 0))
        ]
        targets = [
            hybrid((0, 0, 0), 2, u, z_s=z_eff("C", 2, 0), z_p=z_eff("C", 2, 1)) for u in directions
        ]
        # Each start takes the sign of its overlap with its target: Hybridize keeps the start's
        # phase, so every hybrid then ends with its large lobe positive.
        starts = [Orbital(((a, np.sign(overlap(a, t))),)) for a, t in zip(atoms, targets)]
        orbitals = [OrbitalSurface(start, grid, 0.12, scale=1.5) for start in starts]
        nucleus = Sphere(radius=0.12, color="#AAAAAA")
        self.add(nucleus)
        for mob in orbitals:
            mob.always_sort_to_camera(self.camera)
        self.play(*(ShowOrbital(mob) for mob in orbitals), run_time=1)
        self.wait(0.5)
        self.play(*(Hybridize(mob, target) for mob, target in zip(orbitals, targets)), run_time=2)
        self.wait(1)
        self.remove(nucleus, *orbitals)

        centres = [(-CC_ANGSTROM / 2, 0, 0), (CC_ANGSTROM / 2, 0, 0)]
        grid = Grid.around(centres, 2.5, 0.11)
        hybrids = [
            hybrid(p, 2, u, z_s=z_eff("C", 2, 0), z_p=z_eff("C", 2, 1))
            for p, u in zip(centres, ((1, 0, 0), (-1, 0, 0)))
        ]
        nuclei = Group(
            *(Sphere(radius=0.12, color="#AAAAAA").move_to(1.5 * np.array(p)) for p in centres)
        )
        pair = [OrbitalSurface(h, grid, 0.1, scale=1.5) for h in hybrids]
        self.add(nuclei)
        for mob in pair:
            mob.always_sort_to_camera(self.camera)
        self.play(*(ShowOrbital(mob) for mob in pair))
        self.play(CombineOrbitals(pair[0], hybrids[1]), FadeOut(pair[1]), run_time=2)
        self.wait(1)
        antibonding = Orbital(hybrids[0].terms + tuple((a, -c) for a, c in hybrids[1].terms))
        self.play(Hybridize(pair[0], antibonding), run_time=2)
        self.wait(1)
