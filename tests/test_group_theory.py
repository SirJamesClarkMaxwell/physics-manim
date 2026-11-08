"""F3 acceptance: empty-site stabilizers, orbital group actions, SALCs and mixing."""

import runpy
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from ase.build import bulk
from scipy.spatial.transform import Rotation

from physics_manim.core.group_theory import (
    CharacterTable,
    ConjugacyClass,
    Irrep,
    PointGroup,
    character_table,
    mix_salcs,
    orbital_representation,
    site_group,
)
from physics_manim.core.quantum_chem import AtomicOrbital, Grid, evaluate, hybrid, z_eff
from physics_manim.core.structure import Structure


@pytest.fixture(scope="module")
def nv():
    example = Path(__file__).resolve().parents[1] / "examples" / "nv_symmetry.py"
    return runpy.run_path(str(example))["nv_symmetry"](0.3)


@pytest.fixture(scope="module")
def pure_vacancy():
    structure = Structure.from_ase(bulk("C", "diamond", a=3.567, cubic=True)).repeat((2, 2, 2))
    vacancy = structure.nearest(structure.centre())
    return structure.with_vacancy(vacancy), vacancy


@pytest.fixture(scope="module")
def td(pure_vacancy):
    structure, vacancy = pure_vacancy
    q = np.array(structure.site(vacancy).position)
    vectors = [
        structure.bond_vector(vacancy, n.id, n.shift)
        for n in structure.neighbor_shells(vacancy, 1)[0].neighbors
    ]
    orbitals = tuple(
        hybrid(q + v, 2, -v, z_s=z_eff("C", 2, 0), z_p=z_eff("C", 2, 1)) for v in vectors
    )
    grid = Grid.around([q + v for v in vectors], 3.0, 0.12)
    rep = orbital_representation(site_group(structure, vacancy), orbitals, q, grid)
    return rep, orbitals, q


def assert_subspace(rep, coefficients, irrep, copies=1):
    """Check whole irrep spaces, including both E partners (review rounds 1/2)."""
    np.testing.assert_allclose(
        coefficients.conj().T @ rep.metric @ coefficients, np.eye(coefficients.shape[1]), atol=1e-10
    )
    actions = coefficients.conj().T @ rep.metric @ rep.matrices @ coefficients
    residual = rep.matrices @ coefficients - coefficients @ actions
    assert np.max(abs(residual)) < 1e-3
    np.testing.assert_allclose(
        np.trace(actions, axis1=1, axis2=2), copies * rep.group.characters(irrep), atol=1e-3
    )
    np.testing.assert_allclose(
        actions[:, None] @ actions[None, :], actions[rep.group.multiplication], atol=1e-3
    )


def assert_grid_subspace(rep, orbitals, q, coefficients):
    # A small grid checks the actual pullback functions independently of the exact matcher.
    points = Grid.around([q], 2.4, 0.6).points()
    fields = np.stack([evaluate(o, points) for o in orbitals], axis=-1)
    for rotation, matrix in zip(rep.group.operations, rep.matrices):
        transformed = np.stack(
            [evaluate(o, (points - q) @ rotation + q) for o in orbitals], axis=-1
        )
        action = coefficients.conj().T @ rep.metric @ matrix @ coefficients
        assert np.max(abs(transformed @ coefficients - fields @ coefficients @ action)) < 1e-3


def test_nv_site_group_and_decomposition(nv):
    rep = nv.representation
    assert nv.structure.site(nv.vacancy).is_vacancy
    assert len(nv.structure.atoms) == 63
    assert nv.structure.site(nv.neighbour_ids[0]).species == "N"
    assert rep.group.symbol == "3m" and rep.group.table.name == "C3v"
    assert len(rep.group.operations) == 6 and rep.exact
    assert rep.decomposition() == {"A1": 2, "E": 1}
    assert not np.allclose(rep.metric, np.eye(4), atol=1e-3)
    g = np.flatnonzero(rep.group.class_indices == 1)[0]
    points = nv.grid.points()
    q = np.array(nv.structure.site(nv.vacancy).position)
    fields = [evaluate(o, points) for o in nv.orbitals]
    transformed = [evaluate(o, (points - q) @ rep.group.operations[g] + q) for o in nv.orbitals]
    integrals = [[nv.grid.integrate(a.conj() * b) for b in transformed] for a in fields]
    np.testing.assert_allclose(rep.matrix_elements[g], integrals, atol=1e-10)
    assert not np.allclose(rep.matrix_elements[g], rep.matrices[g], atol=1e-3)
    np.testing.assert_allclose(
        rep.matrices[:, None] @ rep.matrices[None, :],
        rep.matrices[rep.group.multiplication],
        atol=1e-10,
    )


def test_nv_subspaces_and_final_mos(nv):
    rep = nv.representation
    c = nv.coefficients
    np.testing.assert_allclose(c.conj().T @ rep.metric @ c, np.eye(4), atol=1e-3)
    for column in (c[:, :1], c[:, 1:2]):
        assert_subspace(rep, column, "A1")
    assert_subspace(rep, c[:, 2:], "E")
    assert_subspace(rep, rep.salcs("A1"), "A1", copies=2)
    assert rep.salcs("A2").shape == (4, 0)
    assert_grid_subspace(rep, nv.orbitals, np.array(nv.structure.site(nv.vacancy).position), c)
    a1 = rep.salcs("A1")
    np.testing.assert_allclose(mix_salcs(a1[:, 0], a1[:, 1], 0), a1, atol=1e-12)
    np.testing.assert_allclose(
        c[:, :2], a1 @ [[np.cos(0.3), -np.sin(0.3)], [np.sin(0.3), np.cos(0.3)]]
    )
    ex = np.array([0, 2, -1, -1])
    ey = np.array([0, 0, 1, -1])
    np.testing.assert_allclose(c[:, 2] / c[1, 2], ex / 2, atol=1e-10)
    np.testing.assert_allclose(c[:, 3] / c[2, 3], ey, atol=1e-10)


def test_td_generality_and_subspaces(td):
    rep, orbitals, q = td
    assert rep.group.symbol == "-43m" and rep.group.table.name == "Td"
    assert len(rep.group.operations) == 24 and rep.exact
    assert rep.decomposition() == {"A1": 1, "T2": 1}
    for irrep in ("A1", "T2"):
        c = rep.salcs(irrep)
        assert_subspace(rep, c, irrep)
        assert_grid_subspace(rep, orbitals, q, c)


def test_cartesian_conversion_with_oblique_rotated_cell(pure_vacancy):
    structure, vacancy = pure_vacancy
    original = site_group(structure, vacancy)
    # Unimodular rebasing leaves the physical crystal unchanged but makes fractional R nonorthogonal.
    basis = np.array([[1, 1, 0], [0, 1, 0], [0, 0, 1]])
    rotation = Rotation.from_rotvec([0.17, -0.24, 0.36]).as_matrix()
    moved = replace(
        structure,
        cell=tuple(map(tuple, basis @ structure.cell @ rotation.T)),
        sites=tuple(replace(s, position=tuple(rotation @ s.position)) for s in structure.sites),
    )
    group = site_group(moved, vacancy)
    assert group.symbol == "-43m"
    expected = rotation @ original.operations @ rotation.T
    for operation in group.operations:
        assert np.min(np.max(abs(expected - operation), axis=(1, 2))) < 1e-7


def test_class_matching_independent_of_orientation_and_order(td):
    group = td[0].group
    rotation = Rotation.from_rotvec([0.31, 0.12, -0.28]).as_matrix()
    shuffled = PointGroup(rotation @ group.operations[::-1] @ rotation.T, character_table("Td"))
    np.testing.assert_array_equal(shuffled.class_indices, group.class_indices[::-1])
    np.testing.assert_array_equal(np.bincount(shuffled.class_indices), [1, 8, 3, 6, 6])
    with pytest.raises(ValueError, match="closed group"):
        PointGroup(group.operations[:-1], group.table)
    with pytest.raises(ValueError, match="orthogonal"):
        PointGroup(group.operations * 2, group.table)
    with pytest.raises(ValueError, match="closed group"):
        PointGroup(np.concatenate([group.operations, group.operations[:1]]), group.table)


def test_grid_action_for_nonpermutation_orbitals(nv):
    # The C3v axis [111] mixes the complete l=2 basis, requiring numerical integration.
    orbitals = tuple(AtomicOrbital((0, 0, 0), 3, 2, m, 4) for m in range(-2, 3))
    grid = Grid.around([[0, 0, 0]], 4, 0.2)
    rep = orbital_representation(nv.representation.group, orbitals, [0, 0, 0], grid)
    assert not rep.exact
    assert rep.decomposition() == {"A1": 1, "E": 2}
    for irrep, copies in rep.decomposition().items():
        assert_subspace(rep, rep.salcs(irrep), irrep, copies)
    with pytest.raises(ValueError, match="not invariant"):
        orbital_representation(rep.group, orbitals[:1], [0, 0, 0], grid)
    with pytest.raises(ValueError, match="positive definite"):
        orbital_representation(rep.group, orbitals[:1] * 2, [0, 0, 0], grid)


def test_table_data_and_errors(nv, pure_vacancy):
    assert character_table("3m") == character_table("C3v")
    assert character_table("-43m") == character_table("Td")
    with pytest.raises(ValueError, match="no bundled"):
        character_table("C2v")
    with pytest.raises(ValueError, match="unknown irrep"):
        nv.representation.projector("missing")
    with pytest.raises(ValueError, match="angle"):
        mix_salcs([1, 0], [0, 1], np.nan)
    structure, vacancy = pure_vacancy
    with pytest.raises(ValueError, match="periodic"):
        site_group(replace(structure, pbc=(True, False, True)), vacancy)
    with pytest.raises(ValueError, match="positive"):
        site_group(structure, vacancy, tol_angstrom=0)
    with pytest.raises(ValueError, match="finite Cartesian"):
        site_group(
            replace(
                structure,
                sites=tuple(
                    replace(s, position=(np.nan, 0, 0)) if s.id == vacancy else s
                    for s in structure.sites
                ),
            ),
            vacancy,
        )
    table = character_table("C3v")
    with pytest.raises(ValueError, match="invalid character table"):
        replace(
            table,
            irreps=(
                replace(table.irreps[0], dimension=2),
                table.irreps[1],
                replace(table.irreps[2], dimension=1),
            ),
        )


def test_ambiguous_class_fingerprints_are_rejected():
    # C2 x C2 has three singleton half-turns with identical fingerprints.
    classes = (ConjugacyClass("E", 1, 1, 3, 1),) + tuple(
        ConjugacyClass(name, 2, 1, -1, 1) for name in ("C2x", "C2y", "C2z")
    )
    irreps = tuple(
        Irrep(str(i), 1, chars)
        for i, chars in enumerate(((1, 1, 1, 1), (1, 1, -1, -1), (1, -1, 1, -1), (1, -1, -1, 1)))
    )
    table = CharacterTable("D2", "222", classes, irreps)
    operations = np.array([np.diag(v) for v in [(1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)]])
    with pytest.raises(ValueError, match="ambiguous"):
        PointGroup(operations, table)


# --- review round 17 ------------------------------------------------------------------------------


def test_e_partners_transform_as_x_and_y_in_the_nv_axes(nv):
    """With the example's local axes (D26), e_x and e_y carry exactly the xy block of each
    operation: O_g e_a = sum_b e_b R_ba, R in those axes; phases C1 > 0 in e_x, C2 > 0 in e_y."""
    rep, c = nv.representation, nv.coefficients
    axes = nv.axes.matrix()
    e = c[:, 2:]
    for operation, action in zip(rep.group.operations, rep.matrices):
        local = axes @ operation @ axes.T
        assert local[2, 2] == pytest.approx(1.0)  # the N-V axis stays
        np.testing.assert_allclose(e.conj().T @ rep.metric @ action @ e, local[:2, :2], atol=1e-9)
    assert c[1, 2] > 0 and c[2, 3] > 0


def test_salcs_do_not_depend_on_the_scale_of_the_basis(nv):
    from physics_manim.core.quantum_chem import Orbital

    scaled = tuple(Orbital(tuple((a, 1e-7 * k) for a, k in o.terms)) for o in nv.orbitals)
    centre = np.array(nv.structure.site(nv.vacancy).position)
    rep = orbital_representation(nv.representation.group, scaled, centre, nv.grid)
    assert rep.salcs("A1").shape == (4, 2) and rep.salcs("E").shape == (4, 2)


def test_ambiguous_classes_can_be_named():
    """C2v: the two mirror classes share every fingerprint; named, the group is accepted."""
    classes = (
        ConjugacyClass("E", 1, 1, 3, 1),
        ConjugacyClass("C2", 2, 1, -1, 1),
        ConjugacyClass("sigma_xz", 2, -1, 1, 1),
        ConjugacyClass("sigma_yz", 2, -1, 1, 1),
    )
    irreps = tuple(
        Irrep(name, 1, chars)
        for name, chars in (
            ("A1", (1, 1, 1, 1)),
            ("A2", (1, 1, -1, -1)),
            ("B1", (1, -1, 1, -1)),
            ("B2", (1, -1, -1, 1)),
        )
    )
    table = CharacterTable("C2v", "mm2", classes, irreps)
    operations = np.array([np.diag(v) for v in [(1, 1, 1), (-1, -1, 1), (1, -1, 1), (-1, 1, 1)]])
    with pytest.raises(ValueError, match="class_names"):
        PointGroup(operations, table)
    group = PointGroup(operations, table, class_names=("E", "C2", "sigma_xz", "sigma_yz"))
    np.testing.assert_array_equal(group.characters("B1"), [1, -1, 1, -1])
    with pytest.raises(ValueError, match="do not fit"):
        PointGroup(operations, table, class_names=("E", "sigma_xz", "C2", "sigma_yz"))
