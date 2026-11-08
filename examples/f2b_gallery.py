"""F2b lecture orbitals as explicit real wavefunctions psi: R**3 -> R, without Manim.

Shared by the F2b scenes, the signed cross sections and tests/test_orbital_validation.py.
Atomic functions are the package's normalized real hydrogenic orbitals (Å**(-3/2)).

Hybrids sit at the origin. With phi_s = -2s (outer lobe positive; hydrogenic 2s, like the
Hartree–Fock carbon 2s, keeps a radial node near the nucleus) ``hybrids`` gives
sp: h(±z) = (phi_s ± p_z)/sqrt(2); sp2: h_k = phi_s/sqrt(3) + sqrt(2/3)(p_x cos t_k + p_y sin t_k),
t_k = 0°, 120°, 240°. The p_z left over by sp2 is ``SP2_LEFTOVER``.

Every diatomic orbital has centres (0, 0, -R/2) and (0, 0, +R/2), the bond along z and the
bond frame's x along global x, so m = 1 is p_x and m = -2 is d_xy. ``bond_orbitals`` returns
(phi_A ± phi_B)/sqrt(2(1 ± S)) with the bonding sign of phi_B: sigma_pp = p_z^A - p_z^B,
pi = p_x^A + p_x^B, delta = d_xy^A + d_xy^B, and the antibonding partner the other sign.

Separations: the diamond C–C 1.545 Å (Ashcroft & Mermin, sqrt(3)/4 of 3.567 Å) for 2p, and
the H2 equilibrium 0.741 Å (Huber & Herzberg, 0.7414 Å rounded) for 1s. Carbon and hydrogen
charges come from the bundled Clementi–Raimondi table. The 3d pair uses illustrative Z = 6
at 1.545 Å, not a carbon shell. Grid padding and step are explicit illustrative choices;
surfaces enclose ENCLOSED of each orbital's sampled probability.
"""

from dataclasses import dataclass, field
from functools import cached_property

import numpy as np

from physics_manim.core.isosurface import enclosed_level
from physics_manim.core.quantum_chem import (
    AtomicOrbital,
    Grid,
    Orbital,
    bond_orbitals,
    evaluate,
    hybrids,
    oriented,
    z_eff,
)

CC_ANGSTROM = 1.545
HH_ANGSTROM = 0.741
D_Z = 6.0  # Illustrative choice: compact 3d lobes at a carbon-like separation.
ENCLOSED = 0.9  # The textbook boundary surface: 90 % of the probability inside.
PADDING_ANGSTROM = 2.8
STEP_ANGSTROM = 0.07
Z_S, Z_P = z_eff("C", 2, 0), z_eff("C", 2, 1)
SP2_LEFTOVER = oriented((0, 0, 0), 2, 1, 0, Z_P)


@dataclass(frozen=True)
class Case:
    """One orbital to draw: its function, nuclei, sampling grid and the two atomic parts."""

    label: str
    orbital: Orbital
    centres: tuple
    grid: Grid
    parts: tuple = field(default=())  # (phi_A, signed phi_B) of a diatomic orbital

    @cached_property
    def values(self) -> np.ndarray:
        return evaluate(self.orbital, self.grid.points()).real

    @cached_property
    def level(self) -> float:
        return enclosed_level(self.values, ENCLOSED)


def hybrid_cases() -> dict[str, Case]:
    """sp(+z), sp(−z) and sp² 0°, 120°, 240° on carbon 2s/2p, keyed by label."""
    centre = (0.0, 0.0, 0.0)
    grid = Grid.around([centre], PADDING_ANGSTROM, STEP_ANGSTROM)
    labels = ("sp(+z)", "sp(−z)", "sp² 0°", "sp² 120°", "sp² 240°")
    orbitals = hybrids(centre, 2, "sp", None, Z_S, Z_P) + hybrids(centre, 2, "sp2", None, Z_S, Z_P)
    return {label: Case(label, h, (centre,), grid) for label, h in zip(labels, orbitals)}


HYBRID_SETS = {"sp": ("sp(+z)", "sp(−z)"), "sp²": ("sp² 0°", "sp² 120°", "sp² 240°")}


def molecular_cases() -> dict[str, Case]:
    """σss, σss*, σpp, σpp*, π, π*, δ, δ* with the bond along z, keyed by label."""
    shells = (
        ("σss", 1, 0, 0, z_eff("H", 1, 0), HH_ANGSTROM),
        ("σpp", 2, 1, 0, Z_P, CC_ANGSTROM),
        ("π", 2, 1, 1, Z_P, CC_ANGSTROM),
        ("δ", 3, 2, -2, D_Z, CC_ANGSTROM),
    )
    cases = {}
    for label, n, l, m, z, separation in shells:
        centres = ((0.0, 0.0, -separation / 2), (0.0, 0.0, separation / 2))
        grid = Grid.around(centres, PADDING_ANGSTROM, STEP_ANGSTROM)
        bond = bond_orbitals(
            *(AtomicOrbital(c, n, l, m, z) for c in centres), normal=(1, 0, 0), grid=grid
        )
        parts = (bond.first, bond.second)
        cases[label] = Case(label, bond.bonding, centres, grid, parts)
        cases[label + "*"] = Case(label + "*", bond.antibonding, centres, grid, parts)
    return cases
