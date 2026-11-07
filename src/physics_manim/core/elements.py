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


# Defect-Studio's PeriodicTableGrid: textbook grouping from Z alone (approximate for a few
# contested and superheavy elements; At sits with the metalloids), for colouring a table only.
_GROUPS = {
    "alkali metal": {3, 11, 19, 37, 55, 87},
    "alkaline earth metal": {4, 12, 20, 38, 56, 88},
    "noble gas": {2, 10, 18, 36, 54, 86, 118},
    "halogen": {9, 17, 35, 53, 117},
    "metalloid": {5, 14, 32, 33, 51, 52, 85},
    "nonmetal": {1, 6, 7, 8, 15, 16, 34},
    "post-transition metal": {13, 31, 49, 50, 81, 82, 83, 84, 113, 114, 115, 116},
}
CATEGORY_COLORS = {  # Defect-Studio's CategoryColor, RGB
    "alkali metal": (1.00, 0.60, 0.60),
    "alkaline earth metal": (1.00, 0.80, 0.45),
    "transition metal": (1.00, 0.90, 0.55),
    "post-transition metal": (0.55, 0.70, 0.55),
    "metalloid": (0.55, 0.75, 0.75),
    "nonmetal": (0.55, 0.85, 0.55),
    "halogen": (0.85, 0.90, 0.45),
    "noble gas": (0.70, 0.55, 0.90),
    "lanthanide": (0.70, 0.85, 0.95),
    "actinide": (0.95, 0.65, 0.85),
    "unknown": (0.55, 0.55, 0.55),
}


def category(z: int) -> str:
    """Textbook category of element ``z`` (a key of :data:`CATEGORY_COLORS`)."""
    if 57 <= z <= 71:
        return "lanthanide"
    if 89 <= z <= 103:
        return "actinide"
    for name, members in _GROUPS.items():
        if z in members:
            return name
    if any(lo <= z <= hi for lo, hi in ((21, 30), (39, 48), (72, 80), (104, 112))):
        return "transition metal"
    return "unknown"
