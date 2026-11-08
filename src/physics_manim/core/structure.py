"""Atomic structures with stable site IDs.

Crystals and molecules share one model (SPEC D22): a molecule is a structure without a lattice
cell. Lengths are in ångström. Edits return a new structure; site IDs never change, so a vacancy
is a site without an atom rather than a removed entry.
"""

from __future__ import annotations

import itertools
import math
import numbers
from dataclasses import dataclass, field, replace
from functools import cached_property
from typing import NamedTuple

import numpy as np
from ase import Atoms
from ase.data import atomic_numbers
from ase.neighborlist import neighbor_list

from physics_manim.core.elements import covalent_radius

Vec3 = tuple[float, float, float]
Shift = tuple[int, int, int]
BondKey = tuple[int, int, Shift]

# Defect-Studio BondGenerator: kMinimumBondDistanceSquared = 1e-5 Å².
_MIN_BOND_LENGTH = 1e-5**0.5


@dataclass(frozen=True)
class Site:
    """A position in a structure. ``species is None`` marks a vacancy."""

    id: int
    species: str | None
    position: Vec3  # Cartesian, Å
    source_species: str | None = None  # species removed by a vacancy
    label: str | None = None

    @property
    def is_vacancy(self) -> bool:
        return self.species is None

    @property
    def display_label(self) -> str:
        if self.label:
            return self.label
        if self.is_vacancy:
            return f"V_{self.source_species}" if self.source_species else "V"
        return self.species


class Neighbor(NamedTuple):
    id: int
    shift: Shift  # lattice vectors added to the neighbour's position


class Shell(NamedTuple):
    distance: float  # Å, mean over the shell
    neighbors: tuple[Neighbor, ...]


class Bond(NamedTuple):
    """Bond between sites ``a`` and ``b``; ``shift`` lattice vectors are added to ``b``."""

    a: int
    b: int
    shift: Shift
    length: float  # Å
    manual: bool = False

    @property
    def key(self) -> BondKey:
        return (self.a, self.b, self.shift)


def pair_key(first: str, second: str) -> str:
    """Order-independent key of a species pair, e.g. ``"C-N"`` (Defect-Studio ``BondPairKey``)."""
    return "-".join(sorted((first, second)))


def canonical_bond_key(a: int, b: int, shift: Shift) -> BondKey:
    """``(a, b, s)`` and ``(b, a, -s)`` are the same bond; return the one with ``a <= b``."""
    shift = tuple(int(x) for x in shift)
    if a > b or (a == b and shift < (0, 0, 0)):
        return (b, a, tuple(-x for x in shift))
    return (a, b, shift)


@dataclass(frozen=True)
class BondRules:
    """Geometric (distance-based, not chemical) bonds, ported from Defect-Studio ``BondGenerator``.

    Two atoms bond when their distance is at most ``scale * (r_A + r_B)`` with covalent radii
    ``r``. ``pair_scale`` overrides ``scale`` per species pair (keys from :func:`pair_key`).
    ``manual`` bonds are always added, ``hidden`` ones are never returned.
    """

    scale: float = 1.18  # Defect-Studio BondGenerationSettings::globalCutoffScale
    pair_scale: dict[str, float] = field(default_factory=dict)
    manual: tuple[BondKey, ...] = ()
    hidden: tuple[BondKey, ...] = ()

    def __post_init__(self) -> None:
        scales = [("scale", self.scale)] + [
            (f"pair_scale[{k}]", v) for k, v in self.pair_scale.items()
        ]
        for name, value in scales:
            number = isinstance(value, numbers.Real) and not isinstance(value, bool)
            if not (number and math.isfinite(value) and value > 0):
                raise ValueError(f"bond {name} must be a positive finite number, got {value!r}")

    def cutoff(self, first: str, second: str) -> float:
        """Bond cutoff for a species pair, Å."""
        scale = self.pair_scale.get(pair_key(first, second), self.scale)
        return scale * (covalent_radius(first) + covalent_radius(second))


@dataclass(frozen=True)
class Structure:
    """Sites with stable IDs, an optional cell and per-axis periodicity.

    Cell and periodicity are independent: a molecule (no periodic axis) may keep its box, and
    a periodic axis needs a non-zero cell vector.
    """

    sites: tuple[Site, ...]
    cell: tuple[Vec3, Vec3, Vec3] | None = None  # rows are lattice vectors, Å
    pbc: tuple[bool, bool, bool] = (False, False, False)

    def __post_init__(self) -> None:
        for axis, periodic in enumerate(self.pbc):
            if periodic and (self.cell is None or not np.any(self.cell[axis])):
                raise ValueError(f"axis {axis} is periodic but has no cell vector")
        if len(self._index) != len(self.sites):
            raise ValueError("site IDs must be unique")

    @classmethod
    def from_ase(cls, atoms: Atoms) -> Structure:
        """Site IDs follow the atom order of ``atoms``; an all-zero cell means no cell."""
        sites = tuple(
            Site(i, symbol, tuple(position))
            for i, (symbol, position) in enumerate(
                zip(atoms.get_chemical_symbols(), atoms.positions.tolist(), strict=True)
            )
        )
        cell = None
        if atoms.cell.any():
            cell = tuple(tuple(row) for row in atoms.cell.array.tolist())
        return cls(sites, cell, tuple(bool(p) for p in atoms.pbc))

    @cached_property
    def _index(self) -> dict[int, int]:
        return {site.id: i for i, site in enumerate(self.sites)}

    def site(self, site_id: int) -> Site:
        try:
            return self.sites[self._index[site_id]]
        except KeyError:
            raise KeyError(f"no site with id {site_id}") from None

    @property
    def atoms(self) -> tuple[Site, ...]:
        """Sites occupied by an atom (no vacancies)."""
        return tuple(site for site in self.sites if not site.is_vacancy)

    def centre(self) -> np.ndarray:
        """The cell's centre, or without a cell the centroid of the sites (Å)."""
        if self.cell is not None:
            return np.array(self.cell).sum(axis=0) / 2
        return np.mean([site.position for site in self.sites], axis=0)

    def nearest(self, position, species: str | None = None) -> int:
        """ID of the site nearest to ``position`` (Å), of ``species`` if given."""
        sites = [s for s in self.sites if species is None or s.species == species]
        if not sites:
            raise ValueError(f"no site of species {species!r}")
        target = np.asarray(position, dtype=float)
        return min(sites, key=lambda s: np.linalg.norm(np.subtract(s.position, target))).id

    def _replace_site(self, site: Site) -> Structure:
        sites = list(self.sites)
        sites[self._index[site.id]] = site
        return replace(self, sites=tuple(sites))

    def with_vacancy(self, site_id: int, label: str | None = None) -> Structure:
        site = self.site(site_id)
        if site.is_vacancy:
            raise ValueError(f"site {site_id} is already a vacancy")
        return self._replace_site(
            replace(site, species=None, source_species=site.species, label=label)
        )

    def with_position(self, site_id: int, position: Vec3) -> Structure:
        """Move a site without changing its identity or occupancy."""
        return self._replace_site(replace(self.site(site_id), position=tuple(position)))

    def with_substitution(self, site_id: int, species: str, label: str | None = None) -> Structure:
        site = self.site(site_id)
        if site.is_vacancy:
            raise ValueError(f"site {site_id} is a vacancy; substitution needs an atom")
        if species not in atomic_numbers:
            raise ValueError(f"unknown chemical symbol {species!r}")
        return self._replace_site(
            replace(site, species=species, label=site.label if label is None else label)
        )

    def repeat(self, reps: Shift) -> Structure:
        """Supercell. Site ``k * m + id`` is parent site ``id`` in the ``k``-th image (images in C
        order over ``reps``, ``m`` = largest parent ID + 1), so image 0 keeps the parent's IDs;
        for IDs ``0 … n-1`` this is ``k * n + i``."""
        if self.cell is None:
            raise ValueError("a structure without a lattice cell cannot be repeated")
        cell = np.array(self.cell)
        stride = max(site.id for site in self.sites) + 1
        sites = []
        for k, image in enumerate(itertools.product(*(range(r) for r in reps))):
            offset = np.array(image) @ cell
            for site in self.sites:
                position = tuple((np.array(site.position) + offset).tolist())
                sites.append(replace(site, id=k * stride + site.id, position=position))
        new_cell = tuple(tuple((cell[axis] * reps[axis]).tolist()) for axis in range(3))
        return Structure(tuple(sites), new_cell, self.pbc)

    def _ase(self, sites: tuple[Site, ...]) -> Atoms:
        return Atoms(
            symbols=[site.species or "X" for site in sites],
            positions=[site.position for site in sites],
            cell=self.cell if self.cell is not None else np.zeros((3, 3)),
            pbc=self.pbc,
        )

    def neighbor_shells(self, site_id: int, count: int, tol_angstrom: float = 1e-3) -> list[Shell]:
        """First ``count`` shells of atoms around a site (an atom or a vacancy).

        Periodic images are included, so in a small cell a shell may hold images of one site.
        """
        center = self._index[site_id]
        atoms = self._ase(self.sites)
        is_atom = np.array([not site.is_vacancy for site in self.sites])
        positions = atoms.positions
        limit = np.inf if any(self.pbc) else np.linalg.norm(np.ptp(positions, axis=0)) + 1.0
        cutoff = 3.0
        while True:
            i, j, d, s = neighbor_list("ijdS", atoms, cutoff)
            mask = (i == center) & is_atom[j]
            order = np.argsort(d[mask], kind="stable")
            found = [
                (float(dist), Neighbor(self.sites[jj].id, tuple(int(x) for x in shift)))
                for dist, jj, shift in zip(
                    d[mask][order], j[mask][order], s[mask][order], strict=True
                )
            ]
            shells: list[list[tuple[float, Neighbor]]] = []
            for item in found:
                if shells and item[0] - shells[-1][0][0] <= tol_angstrom:
                    shells[-1].append(item)
                else:
                    shells.append([item])
            if len(shells) > count or cutoff > limit:
                return [
                    Shell(float(np.mean([dist for dist, _ in shell])), tuple(n for _, n in shell))
                    for shell in shells[:count]
                ]
            cutoff *= 1.5

    def bond_vector(self, a: int, b: int, shift: Shift) -> np.ndarray:
        """Vector from site ``a`` to site ``b`` moved by ``shift`` lattice vectors, Å."""
        delta = np.array(self.site(b).position) - np.array(self.site(a).position)
        if any(shift):
            delta = delta + np.array(shift) @ np.array(self.cell)
        return delta

    def _bonds(self, rules: BondRules | None, vacancy_ends: int) -> tuple[Bond, ...]:
        """Geometric and manual bonds whose number of vacancy ends equals ``vacancy_ends``.

        A vacancy takes the covalent radius of its ``source_species``; a vacancy without one
        never bonds.
        """
        rules = rules or BondRules()
        sites = tuple(s for s in self.sites if s.species or s.source_species)
        symbols = [s.species or s.source_species for s in sites]
        hidden = {canonical_bond_key(*key) for key in rules.hidden}
        found: dict[BondKey, Bond] = {}
        if sites:
            species = set(symbols)
            max_cutoff = max(rules.cutoff(x, y) for x in species for y in species)
            pairs = neighbor_list("ijdS", self._ase_with_symbols(sites, symbols), max_cutoff)
            for i, j, dist, shift in zip(*pairs, strict=True):
                if sites[i].is_vacancy + sites[j].is_vacancy != vacancy_ends:
                    continue
                if not _MIN_BOND_LENGTH <= dist <= rules.cutoff(symbols[i], symbols[j]):
                    continue
                key = canonical_bond_key(sites[i].id, sites[j].id, shift)
                if key not in hidden:
                    found[key] = Bond(*key, float(dist))
        for key in rules.manual:
            key = canonical_bond_key(*key)
            if key in hidden:  # hidden wins over manual
                continue
            if self.site(key[0]).is_vacancy + self.site(key[1]).is_vacancy != vacancy_ends:
                continue
            length = float(np.linalg.norm(self.bond_vector(*key)))
            found[key] = Bond(*key, length, manual=True)
        return tuple(found[key] for key in sorted(found))

    def _ase_with_symbols(self, sites: tuple[Site, ...], symbols: list[str]) -> Atoms:
        atoms = self._ase(sites)
        atoms.set_chemical_symbols(symbols)
        return atoms

    def bonds(self, rules: BondRules | None = None) -> tuple[Bond, ...]:
        """Bonds between atoms, sorted by key."""
        return self._bonds(rules, vacancy_ends=0)

    def vacancy_bonds(self, rules: BondRules | None = None) -> tuple[Bond, ...]:
        """Bonds between a vacancy and an atom, as if the removed atom were still there.

        Same rules as :meth:`bonds` (cutoffs, ``hidden`` over ``manual``, every periodic image).
        Pairs of vacancies never bond, not even manually; a vacancy without ``source_species``
        gets no automatic bonds but may take manual ones.
        """
        return self._bonds(rules, vacancy_ends=1)
