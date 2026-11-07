"""Element data.

Covalent radii come from ASE (Cordero et al., Dalton Trans. 2008, 2832), the same values
Defect-Studio uses. Display colours and radii are ported from Defect-Studio
``assets/renderer/atom_styles.yaml`` (``data/atom_styles.yaml`` here).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from importlib.resources import files

import yaml
from ase.data import atomic_numbers, covalent_radii

Rgb = tuple[float, float, float]


def covalent_radius(symbol: str) -> float:
    """Covalent radius, Å."""
    return float(covalent_radii[atomic_numbers[symbol]])


@dataclass(frozen=True)
class AtomStyle:
    color: Rgb  # channels in [0, 1]
    radius: float  # display radius, Å
    opacity: float = 1.0


# Defect-Studio AtomRenderStyle defaults, used for elements missing from the style table.
FALLBACK_STYLE = AtomStyle((0.7, 0.7, 0.7), 0.40)


@cache
def _style_table() -> dict:
    text = files("physics_manim.core").joinpath("data/atom_styles.yaml").read_text("utf-8")
    return yaml.safe_load(text)


def atom_style(symbol: str) -> AtomStyle:
    entry = _style_table()["elements"].get(symbol)
    if entry is None:
        return FALLBACK_STYLE
    return AtomStyle(tuple(entry["color"]), float(entry["display_radius"]))


def vacancy_style() -> AtomStyle:
    entry = _style_table()["vacancy"]
    return AtomStyle(tuple(entry["color"]), float(entry["display_radius"]), float(entry["opacity"]))
