"""NV dangling-bond symmetry without a renderer.

Run: uv run python examples/nv_symmetry.py --mixing-angle-rad 0.3

Convention: Doherty et al., New J. Phys. 13, 025019 (2011), section 2,
Eq. (3), https://arxiv.org/abs/1008.5224: nitrogen-first orthogonalization,
e_x proportional to 2c1-c2-c3 and e_y to c2-c3. The local axes (SPEC D26) fix the
orientation: origin on the vacancy, z from N toward the vacancy, x toward C1 (the
carbon with the lowest stable ID), y = z x x; C2 is the carbon with y > 0, so e_x and
e_y transform as x and y in these axes. Phases: C1 positive in e_x, C2 in e_y.
The subsequent A1 mixing is parameterized here by an explicit angle:
a1'=cos(theta) a1(N)+sin(theta) a1(C),
a1=-sin(theta) a1(N)+cos(theta) a1(C). The paper motivates mixing and the
lower/gap labels, but supplies no universal mixing angle. No energies are fitted.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass

import numpy as np
from ase.build import bulk

from physics_manim.core.axes import LocalAxes, make_axes
from physics_manim.core.group_theory import (
    OrbitalRepresentation,
    mix_salcs,
    orbital_representation,
    site_group,
)
from physics_manim.core.quantum_chem import Grid, Orbital, hybrid, lowdin, z_eff
from physics_manim.core.structure import Structure


@dataclass(frozen=True)
class NVSymmetry:
    """Coefficients have rows sigma_N, sigma_C1..C3; columns a1', a1, ex, ey."""

    structure: Structure
    vacancy: int
    neighbour_ids: tuple[int, ...]
    orbitals: tuple[Orbital, ...]
    grid: Grid
    representation: OrbitalRepresentation
    coefficients: np.ndarray
    axes: LocalAxes


def nv_symmetry(mixing_angle_rad: float) -> NVSymmetry:
    """Ideal, unrelaxed 64-site diamond supercell, a=3.567 Å (PLAN F3)."""
    base = Structure.from_ase(bulk("C", "diamond", a=3.567, cubic=True)).repeat((2, 2, 2))
    vacancy = base.nearest(base.centre())
    neighbours = sorted(base.neighbor_shells(vacancy, 1)[0].neighbors)
    nitrogen = neighbours[0].id
    structure = base.with_vacancy(vacancy).with_substitution(nitrogen, "N")
    centre = np.array(structure.site(vacancy).position)

    def toward(neighbour) -> np.ndarray:
        return structure.bond_vector(vacancy, neighbour.id, neighbour.shift)

    carbon = neighbours[1]  # C1: the lowest stable ID among the carbons
    axes = make_axes("nv", centre, centre - toward(neighbours[0]), centre + toward(carbon))
    c2, c3 = sorted(neighbours[2:], key=lambda n: -float(toward(n) @ np.array(axes.y)))
    neighbours = [neighbours[0], carbon, c2, c3]
    orbitals = []
    for neighbour in neighbours:
        vector = structure.bond_vector(vacancy, neighbour.id, neighbour.shift)
        species = structure.site(neighbour.id).species
        orbitals.append(
            hybrid(centre + vector, 2, -vector, "sp3", z_eff(species, 2, 0), z_eff(species, 2, 1))
        )
    orbitals = tuple(orbitals)
    grid = Grid.around([o.terms[0][0].centre for o in orbitals], 3.0, 0.12)
    representation = orbital_representation(site_group(structure, vacancy), orbitals, centre, grid)
    a1 = representation.salcs("A1")
    e_seeds = np.array([[0, 0], [2, 0], [-1, 1], [-1, -1]])
    e = representation.projector("E") @ e_seeds
    e = e @ lowdin(e.conj().T @ representation.metric @ e)
    coefficients = np.column_stack((mix_salcs(a1[:, 0], a1[:, 1], mixing_angle_rad), e))
    return NVSymmetry(
        structure,
        vacancy,
        tuple(n.id for n in neighbours),
        orbitals,
        grid,
        representation,
        coefficients,
        axes,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mixing-angle-rad",
        type=float,
        required=True,
        help="explicit model angle, in radians (no empirical default)",
    )
    result = nv_symmetry(parser.parse_args().mixing_angle_rad)
    rep = result.representation
    print(f"Vacancy site group: {rep.group.symbol} ({rep.group.table.name})")
    print(f"Gamma_sigma: {rep.decomposition()}")
    print(f"Neighbour IDs (N, C1, C2, C3): {result.neighbour_ids}")
    print("MO coefficients (rows N,C1,C2,C3; columns a1',a1,ex,ey):")
    print(np.array2string(np.real_if_close(result.coefficients), precision=6))
    error = np.max(abs(result.coefficients.conj().T @ rep.metric @ result.coefficients - np.eye(4)))
    print(f"Max |C† S C - I|: {error:.3g}")


if __name__ == "__main__":
    main()
