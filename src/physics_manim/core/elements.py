"""Element data.

Covalent radii come from ASE (Cordero et al., Dalton Trans. 2008, 2832), the same values
Defect-Studio uses. Display colours and radii live in the style layers (``core.style``).
"""

from __future__ import annotations

from ase.data import atomic_numbers, covalent_radii


def covalent_radius(symbol: str) -> float:
    """Covalent radius, Å."""
    return float(covalent_radii[atomic_numbers[symbol]])


def table_position(z: int) -> tuple[int, int]:
    """(row, column) of element ``z`` in the 18-column periodic table; lanthanides and
    actinides (La–Lu, Ac–Lr) sit in rows 8 and 9, below a spare row 7."""
    if z == 1:
        return 0, 0
    if z == 2:
        return 0, 17
    for start, row, length in ((3, 1, 8), (11, 2, 8), (19, 3, 18), (37, 4, 18)):
        if start <= z < start + length:
            i = z - start
            return row, (i + 10 if length == 8 and i >= 2 else i)
    for start, row in ((55, 5), (87, 6)):
        if start <= z < start + 32:
            i = z - start
            if i < 2:
                return row, i
            if i < 17:
                return row + 3, i + 1
            return row, i - 14
    raise ValueError(f"no element with atomic number {z}")
