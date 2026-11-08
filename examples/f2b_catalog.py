"""F2b: sp and sp2 hybrids, then sigma, pi and delta bonding / antibonding pairs.

Render: ``manimgl examples/f2b_catalog.py CatalogDemo -w -l``.
Lengths are in Å. The diamond C–C separation 1.545 Å is sqrt(3)/4 times
the conventional lattice parameter 3.567 Å, rounded to three decimals
(Ashcroft & Mermin, Solid State Physics, diamond structure).
Carbon 2s/2p charges come from the bundled Clementi–Raimondi table via z_eff.
The 3d pair uses illustrative Z = 6 at the same separation, not a carbon shell.
Quantum numbers specify 2s, 2p and 3d; Cartesian vectors specify centres and axes.
All grid bounds and resolutions, camera angles, display scale, nucleus radius,
font size and timings are explicit illustrative choices. The illustrative
isovalue 0.12 Å**(-3/2) matches f2a. Scripted duration is 27.5 s.
"""

import numpy as np
from manimlib import UL, FadeOut, Group, Sphere, Text, ThreeDScene

from physics_manim.core.quantum_chem import (
    AtomicOrbital,
    Grid,
    Orbital,
    bond_orbitals,
    hybrids,
    overlap,
    z_eff,
)
from physics_manim.gl import CombineOrbitals, Hybridize, OrbitalSurface, ShowOrbital

CC_ANGSTROM = 1.545
D_Z = 6.0  # Illustrative choice: compact 3d lobes at a carbon-like separation, not tabulated Z_eff.


class CatalogDemo(ThreeDScene):
    def construct(self):
        self.frame.reorient(-25, 65)
        grid = Grid((-2.5,) * 3, (5 / 47,) * 3, (48,) * 3)
        z_s, z_p = z_eff("C", 2, 0), z_eff("C", 2, 1)
        for kind, title, shells in (
            ("sp", "sp", ((0, 0), (1, 0))),
            ("sp2", "sp²", ((0, 0), (1, 1), (1, -1))),
        ):
            label = Text(title, font_size=30).to_corner(UL).fix_in_frame()
            atoms = [AtomicOrbital((0, 0, 0), 2, l, m, z_s if l == 0 else z_p) for l, m in shells]
            targets = hybrids((0, 0, 0), 2, kind, None, z_s, z_p)
            # Each start takes the sign of its overlap with its target: Hybridize keeps the
            # start's phase, so every hybrid then ends with its large lobe positive.
            starts = [Orbital(((a, np.sign(overlap(a, t))),)) for a, t in zip(atoms, targets)]
            orbitals = [OrbitalSurface(start, grid, 0.12, scale=1.5) for start in starts]
            nucleus = Sphere(radius=0.12, color="#AAAAAA")
            self.add(nucleus, label)
            for mob in orbitals:
                mob.always_sort_to_camera(self.camera)
            self.play(*(ShowOrbital(mob) for mob in orbitals), run_time=1)
            self.wait(0.5)
            self.play(
                *(Hybridize(mob, target) for mob, target in zip(orbitals, targets)), run_time=2
            )
            self.wait(0.5)
            self.remove(nucleus, label, *orbitals)

        centres = [(-CC_ANGSTROM / 2, 0, 0), (CC_ANGSTROM / 2, 0, 0)]
        grid = Grid(
            (-CC_ANGSTROM / 2 - 2.5, -2.5, -2.5),
            ((CC_ANGSTROM + 5) / 47, 5 / 47, 5 / 47),
            (48,) * 3,
        )
        for title, n, l, m, z in (
            ("σ / σ*", 2, 1, 0, z_p),
            ("π / π*", 2, 1, 1, z_p),
            ("δ / δ*", 3, 2, -2, D_Z),
        ):
            bond = bond_orbitals(
                AtomicOrbital(centres[0], n, l, m, z),
                AtomicOrbital(centres[1], n, l, m, z),
                normal=(0, 0, 1),
                grid=grid,
            )
            label = Text(title, font_size=30).to_corner(UL).fix_in_frame()
            nuclei = Group(
                *(Sphere(radius=0.12, color="#AAAAAA").move_to(1.5 * np.array(p)) for p in centres)
            )
            pair = [OrbitalSurface(h, grid, 0.12, scale=1.5) for h in (bond.first, bond.second)]
            self.add(nuclei, label)
            for mob in pair:
                mob.always_sort_to_camera(self.camera)
            self.play(*(ShowOrbital(mob) for mob in pair), run_time=1)
            self.wait(0.5)
            self.play(CombineOrbitals(pair[0], bond.second), FadeOut(pair[1]), run_time=2)
            self.wait(0.5)
            # bonding -> antibonding: the second orbital's share passes through zero and returns
            # with the opposite sign, so the mid-plane node appears without a jump.
            self.play(Hybridize(pair[0], bond.antibonding), run_time=2)
            self.wait(0.5)
            self.remove(nuclei, label, *pair)
