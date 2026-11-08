"""Finite determinant spaces over orthonormal spatial orbitals (hbar = 1).

Spin-orbitals are interleaved: 2*p = (p, up), 2*p+1 = (p, down).
|i,j,...> = a_i^dagger a_j^dagger ... |vac>, with i < j < ... .
States are complex vectors in the lexicographic full determinant basis. Spatial
orbitals, including any frozen core, must be mutually orthonormal; use the
quantum_chem overlap/Lowdin tools before constructing a determinant model.
"""

from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass
from functools import cached_property
from itertools import combinations

import numpy as np

from physics_manim.core.quantum_chem import Grid, _integer, evaluate


@dataclass(frozen=True)
class SlaterDeterminant:
    """Sorted occupied spin-orbital indices in ascending creation order."""

    occupied: tuple[int, ...]

    def __post_init__(self):
        occupied = tuple(self.occupied)
        for index in occupied:
            _integer(index, "spin-orbital index")
        if occupied != tuple(sorted(set(occupied))):
            raise ValueError("occupied spin-orbitals must be sorted and unique")
        object.__setattr__(self, "occupied", occupied)

    def create(self, index: int) -> tuple[int, SlaterDeterminant] | None:
        """Apply a_index^dagger, returning (fermionic sign, determinant) or zero."""
        _integer(index, "spin-orbital index")
        position = bisect_left(self.occupied, index)
        if index in self.occupied:
            return None
        return (-1) ** position, SlaterDeterminant(
            self.occupied[:position] + (index,) + self.occupied[position:]
        )

    def annihilate(self, index: int) -> tuple[int, SlaterDeterminant] | None:
        """Apply a_index, returning (fermionic sign, determinant) or zero."""
        _integer(index, "spin-orbital index")
        if index not in self.occupied:
            return None
        position = self.occupied.index(index)
        return (-1) ** position, SlaterDeterminant(
            self.occupied[:position] + self.occupied[position + 1 :]
        )


@dataclass(frozen=True)
class Densities:
    """Grid samples in electrons/angstrom**3; spin = n_up - n_down = 2*s_z.

    ``active`` excludes frozen orbitals, ``full`` adds their double occupation.
    The frozen core contributes no spin density.
    """

    active: np.ndarray
    full: np.ndarray
    spin: np.ndarray


class DeterminantBasis:
    """All C(2*M, N) determinants; dense operators intended for small spaces."""

    def __init__(self, n_electrons: int, n_orbitals: int):
        _integer(n_electrons, "n_electrons")
        _integer(n_orbitals, "n_orbitals")
        if n_electrons > 2 * n_orbitals:
            raise ValueError("n_electrons cannot exceed 2*n_orbitals")
        self.n_electrons = n_electrons
        self.n_orbitals = n_orbitals
        self.determinants = tuple(
            SlaterDeterminant(indices)
            for indices in combinations(range(2 * n_orbitals), n_electrons)
        )
        self.index = {det: i for i, det in enumerate(self.determinants)}

    def vector(self, coefficients: dict[SlaterDeterminant, complex]) -> np.ndarray:
        """Expand determinant coefficients, without silently normalizing them."""
        result = np.zeros(len(self.determinants), dtype=complex)
        for determinant, coefficient in coefficients.items():
            if determinant not in self.index:
                raise ValueError("determinant is outside this basis")
            result[self.index[determinant]] = coefficient
        return self._state(result)

    def _state(self, state):
        state = np.asarray(state, dtype=complex)
        if state.shape != (len(self.determinants),) or not np.all(np.isfinite(state)):
            raise ValueError("state must be a finite vector of the determinant basis size")
        return state

    def _matrix(self, matrix, size):
        matrix = np.asarray(matrix, dtype=complex)
        if matrix.shape != (size, size) or not np.all(np.isfinite(matrix)):
            raise ValueError(f"operator must be a finite matrix of shape {(size, size)}")
        return matrix

    def _excitations(self):
        """Nonzero a_p^dagger a_q matrix elements, shared by operators and RDMs."""
        for j, determinant in enumerate(self.determinants):
            for q in determinant.occupied:
                sign_q, removed = determinant.annihilate(q)
                for p in range(2 * self.n_orbitals):
                    created = removed.create(p)
                    if created is not None:
                        sign_p, target = created
                        yield self.index[target], j, p, q, sign_q * sign_p

    def one_body(self, matrix) -> np.ndarray:
        """Lift h[p,q] to sum_pq h[p,q] a_p^dagger a_q in this N-electron basis."""
        matrix = self._matrix(matrix, 2 * self.n_orbitals)
        result = np.zeros((len(self.determinants),) * 2, dtype=complex)
        for i, j, p, q, sign in self._excitations():
            result[i, j] += sign * matrix[p, q]
        return result

    @cached_property
    def sz(self) -> np.ndarray:
        """S_z with hbar = 1."""
        return np.diag(
            [sum(0.5 if p % 2 == 0 else -0.5 for p in d.occupied) for d in self.determinants]
        )

    @cached_property
    def s_plus(self) -> np.ndarray:
        """S_+ = sum_p a_(p,up)^dagger a_(p,down)."""
        matrix = np.zeros((2 * self.n_orbitals,) * 2)
        indices = 2 * np.arange(self.n_orbitals)
        matrix[indices, indices + 1] = 1
        return self.one_body(matrix)

    @cached_property
    def s_minus(self) -> np.ndarray:
        """S_- = S_+^dagger."""
        return self.s_plus.conj().T

    @cached_property
    def s2(self) -> np.ndarray:
        """S^2 = S_- S_+ + S_z^2 + S_z, with hbar = 1."""
        return self.s_minus @ self.s_plus + self.sz @ self.sz + self.sz

    def representation(self, spatial_matrix) -> np.ndarray:
        """Exterior power of an orbital action D: U[I,J] = det((D x I_spin)[I,J]).

        Columns of D describe transformed spatial orbitals. Spin is unchanged.
        This includes all exchange signs and coherent determinant mixing.
        """
        spatial_matrix = self._matrix(spatial_matrix, self.n_orbitals)
        spin_matrix = np.kron(spatial_matrix, np.eye(2))
        return np.array(
            [
                [
                    np.linalg.det(spin_matrix[np.ix_(a.occupied, b.occupied)])
                    for b in self.determinants
                ]
                for a in self.determinants
            ]
        )

    def one_rdm(self, state) -> np.ndarray:
        """Return gamma[p,q] = <a_p^dagger a_q> for a normalized pure state."""
        state = self._state(state)
        if not np.isclose(np.vdot(state, state), 1, atol=1e-10, rtol=0):
            raise ValueError("density requires a normalized state")
        gamma = np.zeros((2 * self.n_orbitals,) * 2, dtype=complex)
        for i, j, p, q, sign in self._excitations():
            gamma[p, q] += sign * state[i].conjugate() * state[j]
        return gamma

    def densities(
        self, state, orbitals, grid: Grid, *, frozen_core=(), tolerance: float = 1e-2
    ) -> Densities:
        """Evaluate coherent total/spin densities on an endpoint-inclusive grid.

        Orbitals are callables accepting points (...,3), or quantum_chem
        AtomicOrbital/Orbital records. No grid renormalization or orthogonalization
        is performed. Active and frozen orbitals together must be orthonormal on the
        grid: their Gram matrix within ``tolerance`` of the identity (a determinant of
        non-orthonormal orbitals has neither the electron count nor Pauli's principle).
        """
        orbitals = tuple(orbitals)
        if len(orbitals) != self.n_orbitals:
            raise ValueError("one spatial orbital is required for each basis orbital")
        gamma = self.one_rdm(state)
        points = grid.points()

        def field(orbital):
            values = np.asarray(orbital(points) if callable(orbital) else evaluate(orbital, points))
            if values.shape != grid.shape or not np.all(np.isfinite(values)):
                raise ValueError("orbital must return finite samples of the grid shape")
            return values

        fields = np.array([field(orbital) for orbital in orbitals]).reshape(
            (self.n_orbitals, *grid.shape)
        )

        def contract(matrix):
            return np.einsum("pq,p...,q...->...", matrix, fields.conj(), fields).real

        core = [field(orbital) for orbital in frozen_core]
        every = np.array([*fields, *core]).reshape(-1, *grid.shape)
        gram = np.array([[grid.integrate(a.conj() * b) for b in every] for a in every])
        if len(every) and np.abs(gram - np.eye(len(every))).max() > tolerance:
            raise ValueError("active and frozen orbitals must be orthonormal on the grid")
        up, down = gamma[::2, ::2], gamma[1::2, 1::2]
        active = contract(up + down)
        full = active.copy()
        for values in core:
            full += 2 * abs(values) ** 2
        return Densities(active, full, contract(up - down))
