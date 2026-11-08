"""NV- configuration states from Doherty et al., NJP 13, 025019 (2011).

https://arxiv.org/abs/1008.5224, section 2, Eq. (4) and Table 1 (electron,
not hole, configuration states Phi^c). The table uses |a1 a1bar ex exbar ey
eybar>, exactly our interleaved creation order. All coefficients and relative
phases below are those of Table 1. These are unmixed configuration states;
Coulomb mixing of 1E and 1E' in Eq. (9), spin-orbit and spin-spin corrections
are not included. A frozen doubly occupied a1' precedes the active space.
"""

from dataclasses import dataclass

import numpy as np

from physics_manim.core.many_body import DeterminantBasis, SlaterDeterminant

ACTIVE_ORBITALS = ("a1", "ex", "ey")
FROZEN_ORBITALS = ("a1'",)


@dataclass(frozen=True)
class NVState:
    """One Table 1 component, with spin quantum numbers in hbar = 1 units."""

    term: str
    component: str
    spin: int
    ms: int
    vector: np.ndarray


def nv_states() -> tuple[DeterminantBasis, tuple[NVState, ...]]:
    """Return all 14 Table 1 configuration states in a four-electron basis.

    The unused fifteenth determinant is a1^0 e^4 (a higher configuration).
    Bitstrings below run left to right through a1 up/down, ex up/down, ey up/down.
    """
    basis = DeterminantBasis(4, 3)
    states = []

    def add(term, component, spin, ms, *terms):
        coefficients = {
            SlaterDeterminant(tuple(i for i, bit in enumerate(bits) if bit == "1")): sign
            / np.sqrt(len(terms))
            for bits, sign in terms
        }
        states.append(NVState(term, component, spin, ms, basis.vector(coefficients)))

    add("3A2", "", 1, 1, ("111010", 1))
    add("3A2", "", 1, 0, ("111001", 1), ("110110", 1))
    add("3A2", "", 1, -1, ("110101", 1))
    add("1E", "x", 0, 0, ("111100", 1), ("110011", -1))
    add("1E", "y", 0, 0, ("110110", 1), ("111001", -1))
    add("1A1", "", 0, 0, ("111100", 1), ("110011", 1))
    add("3E", "x", 1, 1, ("101011", 1))
    add("3E", "y", 1, 1, ("101110", 1))
    add("3E", "x", 1, 0, ("100111", 1), ("011011", 1))
    add("3E", "y", 1, 0, ("101101", 1), ("011110", 1))
    add("3E", "x", 1, -1, ("010111", 1))
    add("3E", "y", 1, -1, ("011101", 1))
    add("1E'", "x", 0, 0, ("100111", 1), ("011011", -1))
    add("1E'", "y", 0, 0, ("101101", 1), ("011110", -1))
    return basis, tuple(states)
