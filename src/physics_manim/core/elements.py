"""Element data.

Covalent radii come from ASE (Cordero et al., Dalton Trans. 2008, 2832), the same values
Defect-Studio uses. Display colours and radii live in the style layers (``core.style``).
"""

from __future__ import annotations

from ase.data import atomic_numbers, covalent_radii


def covalent_radius(symbol: str) -> float:
    """Covalent radius, Å."""
    return float(covalent_radii[atomic_numbers[symbol]])
