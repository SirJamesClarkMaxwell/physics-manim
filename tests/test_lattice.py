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


# --- the lattice of a given crystal (F1e) ------------------------------------------------------

from physics_manim.core.lattice import basis_origins, closed_cell, primitive_vectors


def nacl_cell():
    return Structure.from_ase(bulk("NaCl", "rocksalt", a=A, cubic=True))


def test_closed_cell_is_the_textbook_cube():
    cube = closed_cell(nacl_cell())
    species = [s.species for s in cube.sites]
    assert species.count("Na") == 14 and species.count("Cl") == 13
    assert cube.pbc == (False, False, False) and cube.cell == nacl_cell().cell  # cell kept
    assert len(cube.bonds()) == 54
    assert [s.id for s in cube.sites[:8]] == list(range(8))  # the cell's own IDs stay
    diamond = closed_cell(Structure.from_ase(bulk("C", "diamond", a=3.567, cubic=True)))
    assert len(diamond.sites) == 18  # 8 corners + 6 faces + 4 inside


def test_closed_cell_repeats_only_along_periodic_axes():
    slab = nacl_cell()
    slab = Structure(slab.sites, slab.cell, (True, True, False))
    assert len(closed_cell(slab).sites) < len(closed_cell(nacl_cell()).sites)
    assert all(s.position[2] < A - 1e-6 for s in closed_cell(slab).sites)


def test_primitive_vectors():
    fcc = primitive_vectors(nacl_cell())
    assert np.allclose(np.linalg.norm(fcc, axis=1), A / np.sqrt(2))
    assert np.isclose(abs(np.linalg.det(fcc)), A**3 / 4)
    assert (fcc >= -1e-9).all()  # from a corner into the cube
    bcc = primitive_vectors(Structure.from_ase(bulk("Fe", "bcc", a=2.87, cubic=True)))
    assert np.isclose(abs(np.linalg.det(bcc)), 2.87**3 / 2)
    hcp = Structure.from_ase(bulk("Mg", "hcp", a=3.21, c=5.21))
    assert np.isclose(abs(np.linalg.det(primitive_vectors(hcp))), abs(np.linalg.det(hcp.cell)))


def test_basis_origins_found_from_the_crystal():
    cube = closed_cell(nacl_cell())
    origins = basis_origins(cube)
    offsets = {tuple(np.round(np.subtract(s.position, origins[s.id]), 6)) for s in cube.sites}
    assert offsets == {(0.0, 0.0, 0.0), (A / 2, 0.0, 0.0)}  # Na on the points, Cl beside them
    a = 3.567
    diamond = closed_cell(Structure.from_ase(bulk("C", "diamond", a=a, cubic=True)))
    origins = basis_origins(diamond)
    offsets = {tuple(np.round(np.subtract(s.position, origins[s.id]), 6)) for s in diamond.sites}
    assert offsets == {(0.0, 0.0, 0.0), (a / 4, a / 4, a / 4)}


def test_a_vacancy_keeps_its_lattice_point():
    cube = closed_cell(nacl_cell())
    before = basis_origins(cube)
    after = basis_origins(cube.with_vacancy(1))
    assert all(np.allclose(before[i], after[i]) for i in before)


def test_nearest_and_centre():
    cube = closed_cell(nacl_cell())
    centre = cube.nearest(cube.centre(), "Cl")
    assert np.allclose(cube.site(centre).position, (A / 2,) * 3)
    with pytest.raises(ValueError, match="species"):
        cube.nearest((0, 0, 0), "Br")


# --- review round 8 ------------------------------------------------------------------------------

from physics_manim.core.lattice import lattice_translations
from physics_manim.core.structure import Site


def layers(cell, pbc):
    return Structure((Site(0, "C", (0.0, 0.0, 0.0)), Site(1, "C", (0.0, 0.0, 2.0))), cell, pbc)


def test_a_slab_repeats_only_in_its_plane():
    slab = layers(((2, 0, 0), (0, 2, 0), (0, 0, 4)), (True, True, False))
    assert all(abs(t[2]) < 1e-9 for t in lattice_translations(slab))  # no translation across
    vectors = primitive_vectors(slab)
    assert vectors.shape == (2, 3) and np.allclose(vectors[:, 2], 0)
    assert np.isclose(np.linalg.norm(np.cross(*vectors)), 4.0)


def test_a_slab_without_a_third_cell_vector():
    slab = layers(((2, 0, 0), (0, 2, 0), (0, 0, 0)), (True, True, False))
    assert len(closed_cell(slab).sites) == 8  # each layer on the four corners of its square
    assert primitive_vectors(slab).shape == (2, 3)


def test_closed_cell_does_not_double_a_site():
    cell = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    both = Structure(
        (Site(0, "C", (0.0, 0.0, 0.0)), Site(1, "C", (1.0, 0.0, 0.0))), cell, (True,) * 3
    )
    positions = [np.round(s.position, 6).tolist() for s in closed_cell(both).sites]
    assert len(positions) == len({tuple(p) for p in positions}) == 8
    clash = Structure(
        (Site(0, "C", (0.0, 0.0, 0.0)), Site(1, "N", (1.0, 0.0, 0.0))), cell, (True,) * 3
    )
    with pytest.raises(ValueError, match="different occupant"):
        closed_cell(clash)


@pytest.mark.parametrize("x", [0.999949, 0.999951])
def test_one_atom_just_inside_the_cell_edge(x):
    cell = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    pair = Structure(
        (Site(0, "C", (0.0, 0.0, 0.0)), Site(1, "C", (x, 0.0, 0.0))), cell, (True,) * 3
    )
    assert len(lattice_translations(pair)) == 1  # the same atom twice: still a lattice


def test_shortest_vectors_and_offsets_in_a_skewed_or_unwrapped_cell():
    skew = Structure(
        (Site(0, "C", (0.0, 0.0, 0.0)),), ((1, 0, 0), (10, 1, 0), (0, 0, 1)), (True,) * 3
    )
    assert np.allclose(np.linalg.norm(primitive_vectors(skew), axis=1), 1.0)
    cubic = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    salt = Structure(
        (Site(0, "Na", (0.0, 0.0, 0.0)), Site(1, "Cl", (10.2, 0.0, 0.0))), cubic, (True,) * 3
    )
    origins = basis_origins(salt)
    assert np.allclose(np.subtract(salt.site(1).position, origins[1]), (0.2, 0.0, 0.0))
