"""Crystals from a Bravais lattice and a basis (F1b)."""

import numpy as np
import pytest
from ase.build import bulk

from physics_manim.core.lattice import from_lattice
from physics_manim.core.structure import Structure

A = 5.64  # Å, NaCl
FCC = [(0, A / 2, A / 2), (A / 2, 0, A / 2), (A / 2, A / 2, 0)]
NACL_BASIS = [("Na", (0, 0, 0)), ("Cl", (A / 2, 0, 0))]


def in_cube(p):
    return bool(np.all(p >= -1e-6) and np.all(p <= A + 1e-6))


def test_textbook_nacl_cube():
    model, origin_of = from_lattice(FCC, NACL_BASIS, points=[(-2, 3)] * 3, keep=in_cube)
    species = [s.species for s in model.sites]
    assert len(species) == 27 and species.count("Na") == 14 and species.count("Cl") == 13
    assert model.cell is None
    assert len(model.bonds()) == 54
    for site in model.sites:  # every ion hangs on its lattice point plus a basis offset
        offset = np.subtract(site.position, origin_of[site.id])
        assert any(np.allclose(offset, b) for _, b in NACL_BASIS)


def test_periodic_diamond_matches_ase():
    a = 3.567
    fcc = [(0, a / 2, a / 2), (a / 2, 0, a / 2), (a / 2, a / 2, 0)]
    model, _ = from_lattice(fcc, [("C", (0, 0, 0)), ("C", (a / 4, a / 4, a / 4))], (2, 2, 2))
    assert len(model.sites) == 16 and model.pbc == (True, True, True)
    reference = Structure.from_ase(bulk("C", "diamond", a=a)).repeat((2, 2, 2))
    assert len(model.bonds()) == len(reference.bonds()) == 32
    assert model.neighbor_shells(0, 1)[0].distance == pytest.approx(1.545, abs=1e-3)


def test_shifted_range_stays_periodic():
    model, origins = from_lattice(FCC, NACL_BASIS, points=((1, 3), 2, 2))
    assert model.pbc == (True, True, True) and len(model.sites) == 16
    assert np.allclose(model.cell[0], np.multiply(FCC[0], 2))
    first = np.array(next(iter(origins.values())))
    assert np.allclose(first, FCC[0])  # the range starts at n1 = 1
