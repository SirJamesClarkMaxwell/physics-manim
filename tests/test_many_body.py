"""F4 acceptance: spin, coherent densities, and whole C3v E subspaces."""

import runpy
from pathlib import Path

import numpy as np
import pytest

from physics_manim.core.many_body import DeterminantBasis, SlaterDeterminant
from physics_manim.core.quantum_chem import Grid, Orbital, evaluate

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
NV_BASIS, NV_STATES = runpy.run_path(str(EXAMPLES / "nv_states.py"))["nv_states"]()


@pytest.fixture(scope="module")
def nv():
    return runpy.run_path(str(EXAMPLES / "nv_symmetry.py"))["nv_symmetry"](0.3)


@pytest.fixture(scope="module")
def mos(nv):
    return tuple(
        Orbital(
            tuple(
                (atom, coefficient * weight)
                for orbital, weight in zip(nv.orbitals, column)
                for atom, coefficient in orbital.terms
            )
        )
        for column in nv.coefficients.T
    )


def test_two_electrons_two_orbitals_and_spin_algebra():
    basis = DeterminantBasis(2, 2)
    assert len(basis.determinants) == 6
    np.testing.assert_allclose(np.linalg.eigvalsh(basis.s2), [0, 0, 0, 2, 2, 2], atol=1e-10)
    np.testing.assert_allclose(
        basis.s_plus @ basis.s_minus - basis.s_minus @ basis.s_plus, 2 * basis.sz, atol=1e-10
    )
    np.testing.assert_allclose(basis.s2, basis.s2.conj().T, atol=1e-10)
    np.testing.assert_allclose(basis.one_body(np.eye(4)), 2 * np.eye(6), atol=1e-10)


def test_creation_order_and_pauli_exclusion():
    det = SlaterDeterminant((0, 2))
    assert det.create(2) is None
    assert det.annihilate(1) is None
    assert det.create(1) == (-1, SlaterDeterminant((0, 1, 2)))
    assert det.annihilate(2) == (-1, SlaterDeterminant((0,)))
    # a_2^dagger a_0 |0,1> = -|1,2>, fixing an off-diagonal exchange sign.
    basis = DeterminantBasis(2, 2)
    matrix = np.zeros((4, 4))
    matrix[2, 0] = 1
    assert (
        basis.one_body(matrix)[
            basis.index[SlaterDeterminant((1, 2))], basis.index[SlaterDeterminant((0, 1))]
        ]
        == -1
    )


@pytest.mark.parametrize(
    "state", NV_STATES, ids=[f"{s.term}-{s.component}-ms{s.ms}" for s in NV_STATES]
)
def test_every_doherty_configuration_is_a_spin_eigenstate(state):
    psi = state.vector
    assert np.linalg.norm(NV_BASIS.s2 @ psi - state.spin * (state.spin + 1) * psi) <= 1e-10
    assert np.linalg.norm(NV_BASIS.sz @ psi - state.ms * psi) <= 1e-10
    assert abs(np.vdot(psi, psi) - 1) <= 1e-10
    for coefficient, determinant in zip(psi, NV_BASIS.determinants):
        if coefficient:
            expected_a1 = 1 if state.term in ("3E", "1E'") else 2
            assert sum(p < 2 for p in determinant.occupied) == expected_a1


def test_nv_states_orthonormal_and_table_one_phases():
    states = np.column_stack([s.vector for s in NV_STATES])
    np.testing.assert_allclose(states.conj().T @ states, np.eye(14), atol=1e-10)
    # Table 1's negative y component of 1E, independently of spin eigenvalues.
    y = next(s.vector for s in NV_STATES if s.term == "1E" and s.component == "y")
    assert y[NV_BASIS.index[SlaterDeterminant((0, 1, 3, 4))]] == 1 / np.sqrt(2)
    assert y[NV_BASIS.index[SlaterDeterminant((0, 1, 2, 5))]] == -1 / np.sqrt(2)


def test_nv_active_full_and_spin_densities(nv, mos):
    points = nv.grid.points()
    fields = [evaluate(orbital, points) for orbital in mos]
    cached = tuple((lambda points, values=f: values) for f in fields)
    for state in NV_STATES:
        density = NV_BASIS.densities(state.vector, cached[1:], nv.grid, frozen_core=cached[:1])
        assert abs(nv.grid.integrate(density.active) - 4) <= 1e-3
        assert abs(nv.grid.integrate(density.full) - 6) <= 1e-3
        assert abs(nv.grid.integrate(density.spin) - 2 * state.ms) <= 1e-3
    ground = next(s for s in NV_STATES if s.term == "3A2" and s.ms == 1)
    density = NV_BASIS.densities(ground.vector, mos[1:], nv.grid, frozen_core=mos[:1])
    np.testing.assert_allclose(density.spin, abs(fields[2]) ** 2 + abs(fields[3]) ** 2, atol=1e-3)
    np.testing.assert_allclose(density.full - density.active, 2 * abs(fields[0]) ** 2, atol=1e-12)


def test_density_retains_complex_interference():
    basis = DeterminantBasis(1, 2)
    grid = Grid.around([[0, 0, 0]], 5, 0.2)

    def s(points):
        return np.exp(-np.sum(points**2, axis=-1) / 2) / np.pi**0.75

    def ip(points):
        return 1j * np.sqrt(2) * points[..., 0] * s(points)

    psi = basis.vector(
        {SlaterDeterminant((0,)): 1 / np.sqrt(2), SlaterDeterminant((2,)): 1j / np.sqrt(2)}
    )
    density = basis.densities(psi, (s, ip), grid)
    expected = abs((s(grid.points()) + 1j * ip(grid.points())) / np.sqrt(2)) ** 2
    np.testing.assert_allclose(density.active, expected, atol=1e-12)
    np.testing.assert_allclose(density.spin, expected, atol=1e-12)
    assert abs(grid.integrate(density.active) - 1) < 1e-8
    gamma = basis.one_rdm(psi)
    np.testing.assert_allclose(gamma, gamma.conj().T, atol=1e-12)
    assert abs(np.trace(gamma) - 1) < 1e-12


@pytest.mark.parametrize("term,ms", [("1E", 0), ("3E", -1), ("3E", 0), ("3E", 1), ("1E'", 0)])
def test_c3v_many_electron_subspaces(nv, term, ms):
    rep = nv.representation
    c = nv.coefficients[:, 1:]
    spatial_actions = c.conj().T @ rep.metric @ rep.matrices @ c
    lifted = np.array([NV_BASIS.representation(matrix) for matrix in spatial_actions])
    partners = np.column_stack([s.vector for s in NV_STATES if s.term == term and s.ms == ms])
    assert partners.shape == (15, 2)
    actions = partners.conj().T @ lifted @ partners
    assert np.max(abs(lifted @ partners - partners @ actions)) <= 1e-3
    np.testing.assert_allclose(
        actions[:, None] @ actions[None, :], actions[rep.group.multiplication], atol=1e-3
    )
    np.testing.assert_allclose(
        np.trace(actions, axis1=1, axis2=2), rep.group.characters("E"), atol=1e-3
    )
    np.testing.assert_allclose(
        lifted[:, None] @ lifted[None, :], lifted[rep.group.multiplication], atol=1e-3
    )


def test_vacuum_and_fully_occupied_limits():
    for n, m in [(0, 0), (0, 2), (4, 2)]:
        basis = DeterminantBasis(n, m)
        np.testing.assert_allclose(basis.s2, [[0]], atol=1e-12)
        np.testing.assert_allclose(basis.representation(np.eye(m)), [[1]], atol=1e-12)
    grid = Grid((0, 0, 0), (1, 1, 1), (2, 2, 2))
    density = DeterminantBasis(0, 0).densities([1], (), grid)
    np.testing.assert_array_equal(density.full, np.zeros(grid.shape))


@pytest.mark.parametrize("occupied", [(1, 0), (0, 0), (-1,), (True,), (1.5,)])
def test_invalid_determinants(occupied):
    with pytest.raises(ValueError):
        SlaterDeterminant(occupied)


@pytest.mark.parametrize("n,m", [(3, 1), (-1, 1), (True, 2), (1, 1.5)])
def test_invalid_basis(n, m):
    with pytest.raises(ValueError):
        DeterminantBasis(n, m)


def test_invalid_operators_states_and_fields():
    basis = DeterminantBasis(1, 1)
    grid = Grid((0, 0, 0), (1, 1, 1), (2, 2, 2))
    with pytest.raises(ValueError, match="outside"):
        basis.vector({SlaterDeterminant((2,)): 1})
    for psi in ([1], [np.nan, 0], [1, 1]):
        with pytest.raises(ValueError, match="state"):
            basis.one_rdm(psi)
    for matrix in ([[1]], [[np.inf]]):
        with pytest.raises(ValueError, match="matrix"):
            basis.one_body(matrix)
    with pytest.raises(ValueError, match="matrix"):
        basis.representation([[np.nan]])
    with pytest.raises(ValueError, match="one spatial orbital"):
        basis.densities([1, 0], (), grid)
    for field in (lambda p: 1, lambda p: np.full(grid.shape, np.nan)):
        with pytest.raises(ValueError, match="finite samples"):
            basis.densities([1, 0], (field,), grid)


# --- review round 17 ------------------------------------------------------------------------------

# Doherty et al. 2011, Table 1, written out again as signed occupations (a = a1, x = e_x,
# y = e_y; + up, - down) in the order |a1 a1bar ex exbar ey eybar>: a guard on every phase.
TABLE_ONE = {
    ("3A2", "", 1): [(+1, "a+ a- x+ y+")],
    ("3A2", "", 0): [(+1, "a+ a- x+ y-"), (+1, "a+ a- x- y+")],
    ("3A2", "", -1): [(+1, "a+ a- x- y-")],
    ("1E", "x", 0): [(+1, "a+ a- x+ x-"), (-1, "a+ a- y+ y-")],
    ("1E", "y", 0): [(+1, "a+ a- x- y+"), (-1, "a+ a- x+ y-")],
    ("1A1", "", 0): [(+1, "a+ a- x+ x-"), (+1, "a+ a- y+ y-")],
    ("3E", "x", 1): [(+1, "a+ x+ y+ y-")],
    ("3E", "y", 1): [(+1, "a+ x+ x- y+")],
    ("3E", "x", 0): [(+1, "a+ x- y+ y-"), (+1, "a- x+ y+ y-")],
    ("3E", "y", 0): [(+1, "a+ x+ x- y-"), (+1, "a- x+ x- y+")],
    ("3E", "x", -1): [(+1, "a- x- y+ y-")],
    ("3E", "y", -1): [(+1, "a- x+ x- y-")],
    ("1E'", "x", 0): [(+1, "a+ x- y+ y-"), (-1, "a- x+ y+ y-")],
    ("1E'", "y", 0): [(+1, "a+ x+ x- y-"), (-1, "a- x+ x- y+")],
}


def test_every_state_has_table_one_signs():
    index = {"a+": 0, "a-": 1, "x+": 2, "x-": 3, "y+": 4, "y-": 5}
    assert len(NV_STATES) == len(TABLE_ONE)
    for state in NV_STATES:
        terms = TABLE_ONE[(state.term, state.component, state.ms)]
        expected = NV_BASIS.vector(
            {
                SlaterDeterminant(tuple(sorted(index[p] for p in occupied.split()))): sign
                / np.sqrt(len(terms))
                for sign, occupied in terms
            }
        )
        np.testing.assert_allclose(state.vector, expected, atol=1e-12)


def test_densities_need_orthonormal_orbitals():
    grid = Grid.around([(0, 0, 0)], 5, 0.1)  # fine enough for 1s at Z = 1.5 (0.4 %)
    from physics_manim.core.quantum_chem import AtomicOrbital

    s, p = AtomicOrbital((0, 0, 0), 1, 0, 0, 1.5), AtomicOrbital((0, 0, 0), 2, 1, 1, 1.5)
    twice = Orbital(((s, 2.0),))
    one = DeterminantBasis(1, 1)
    with pytest.raises(ValueError, match="orthonormal"):  # a norm of 4
        one.densities([1, 0], (twice,), grid)
    two = DeterminantBasis(2, 2)
    up_up = two.vector({SlaterDeterminant((0, 2)): 1})
    with pytest.raises(ValueError, match="orthonormal"):  # the same orbital twice
        two.densities(up_up, (s, s), grid)
    with pytest.raises(ValueError, match="orthonormal"):  # a core inside the active space
        two.densities(up_up, (s, p), grid, frozen_core=(s,))
    density = two.densities(up_up, (s, p), grid)
    assert grid.integrate(density.active) == pytest.approx(2, abs=1e-2)
