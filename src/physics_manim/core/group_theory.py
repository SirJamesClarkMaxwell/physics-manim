"""Minimal finite point groups and orbital SALCs, independent of rendering engines.

Operations act on column vectors in Cartesian coordinates. Coefficient matrices T
satisfy O_g phi_j = sum_i phi_i T(g)[i,j]. In a nonorthogonal basis the integral
matrix D(g)[i,j] = <phi_i|O_g phi_j> is S T(g), *not* T(g). Characters and
projectors must use T (or its similarity transform to an orthonormal basis).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import spglib
import yaml
from ase.data import atomic_numbers

from physics_manim.core.quantum_chem import (
    AtomicOrbital,
    Grid,
    Orbital,
    evaluate,
    lowdin,
    overlap_matrix,
)
from physics_manim.core.structure import Structure


def _readonly(value):
    array = np.array(value, copy=True)
    array.setflags(write=False)
    return array


@dataclass(frozen=True)
class ConjugacyClass:
    """Character-table class and its Cartesian matrix fingerprint."""

    name: str
    order: int
    det: int
    trace: float
    size: int


@dataclass(frozen=True)
class Irrep:
    """Characters in the same order as CharacterTable.classes."""

    name: str
    dimension: int
    characters: tuple[complex, ...]


@dataclass(frozen=True)
class CharacterTable:
    """A finite group's character data; may also be supplied directly by callers."""

    name: str
    crystallographic_symbol: str
    classes: tuple[ConjugacyClass, ...]
    irreps: tuple[Irrep, ...]

    def __post_init__(self):
        sizes = np.array([c.size for c in self.classes])
        characters = np.array([ir.characters for ir in self.irreps])
        identity = [i for i, c in enumerate(self.classes) if c.order == 1]
        if (
            not len(sizes)
            or len(self.irreps) != len(sizes)
            or characters.shape != (len(sizes), len(sizes))
            or not np.all(np.isfinite(characters))
            or np.any(sizes <= 0)
            or any(c.order <= 0 for c in self.classes)
            or any(ir.dimension <= 0 for ir in self.irreps)
            or len(identity) != 1
            or not np.allclose(characters[:, identity[0]], [ir.dimension for ir in self.irreps])
            or len({ir.name for ir in self.irreps}) != len(self.irreps)
            or sum(ir.dimension**2 for ir in self.irreps) != sizes.sum()
            or not np.allclose(
                (characters.conj() * sizes) @ characters.T,
                sizes.sum() * np.eye(len(sizes)),
            )
        ):
            raise ValueError("invalid character table")

    def irrep(self, name: str) -> Irrep:
        for irrep in self.irreps:
            if irrep.name == name:
                return irrep
        raise ValueError(f"unknown irrep {name!r} in {self.name}")


def character_table(name: str) -> CharacterTable:
    """Load bundled C3v/Td data, accepting either naming convention."""
    path = Path(__file__).with_name("data") / "character_tables.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    for key, record in data.items():
        if name in (key, record["crystallographic_symbol"]):
            return CharacterTable(
                key,
                record["crystallographic_symbol"],
                tuple(ConjugacyClass(**c) for c in record["classes"]),
                tuple(
                    Irrep(ir["name"], ir["dimension"], tuple(ir["characters"]))
                    for ir in record["irreps"]
                ),
            )
    raise ValueError(f"no bundled character table for {name!r}; supply one explicitly")


@dataclass(frozen=True)
class PointGroup:
    """Finite Cartesian operations, with computed conjugacy classes and products.

    Class matching uses (element order, det, trace, class size). These invariants
    uniquely distinguish the bundled C3v/Td classes. They need not distinguish
    classes of other groups: ambiguous or missing matches are rejected, never
    assigned by operation order or a preferred coordinate orientation.
    """

    operations: np.ndarray
    table: CharacterTable
    symbol: str = ""
    # the table class of each operation, for groups whose classes the fingerprint cannot tell
    # apart (C2v's two mirror classes); checked against conjugacy, sizes, det and trace
    class_names: tuple[str, ...] | None = None
    multiplication: np.ndarray = field(init=False, repr=False)
    class_indices: np.ndarray = field(init=False, repr=False)

    def __post_init__(self):
        ops = np.asarray(self.operations, dtype=float)
        if (
            ops.ndim != 3
            or ops.shape[1:] != (3, 3)
            or not len(ops)
            or not np.all(np.isfinite(ops))
            or not np.allclose(ops @ ops.transpose(0, 2, 1), np.eye(3), atol=1e-7, rtol=0)
        ):
            raise ValueError("operations must be finite orthogonal 3x3 matrices")

        def index(matrix):
            matches = np.flatnonzero(np.max(np.abs(ops - matrix), axis=(1, 2)) < 1e-7)
            if len(matches) != 1:
                raise ValueError("operations must be distinct and form a closed group")
            return int(matches[0])

        identity = index(np.eye(3))
        products = np.array([[index(a @ b) for b in ops] for a in ops])
        inverses = [index(a.T) for a in ops]
        classes = np.full(len(ops), -1, dtype=int)
        used = set()
        for g in range(len(ops)):
            if classes[g] >= 0:
                continue
            conjugates = {products[products[h, g], inverses[h]] for h in range(len(ops))}
            power, order = g, 1
            while power != identity and order <= len(ops):
                power = products[power, g]
                order += 1
            matches = [
                i
                for i, c in enumerate(self.table.classes)
                if c.size == len(conjugates)
                and c.order == order
                and np.isclose(c.det, np.linalg.det(ops[g]), atol=1e-7)
                and np.isclose(c.trace, np.trace(ops[g]), atol=1e-7)
            ]
            if self.class_names is not None:
                if len(self.class_names) != len(ops):
                    raise ValueError("class_names needs one table class per operation")
                named = {self.class_names[h] for h in conjugates}
                matches = [
                    i for i in matches if len(named) == 1 and self.table.classes[i].name in named
                ]
                if len(matches) != 1 or matches[0] in used:
                    raise ValueError(f"class_names {sorted(named)} do not fit a class")
            if len(matches) != 1 or matches[0] in used:
                raise ValueError(
                    "conjugacy class fingerprint is missing or ambiguous (give class_names)"
                )
            used.add(matches[0])
            classes[list(conjugates)] = matches[0]
        if len(used) != len(self.table.classes):
            raise ValueError("operations do not cover the character table")
        object.__setattr__(self, "operations", _readonly(ops))
        object.__setattr__(self, "multiplication", _readonly(products))
        object.__setattr__(self, "class_indices", _readonly(classes))
        object.__setattr__(self, "symbol", self.symbol or self.table.crystallographic_symbol)

    def characters(self, irrep: str) -> np.ndarray:
        """Expand class characters to the supplied operation order."""
        return np.asarray(self.table.irrep(irrep).characters)[self.class_indices]


def site_group(
    structure: Structure,
    site_id: int,
    *,
    tol_angstrom: float = 1e-3,
    table: CharacterTable | None = None,
) -> PointGroup:
    """Stabilizer of an occupied or empty site in a fully periodic structure.

    spglib receives occupied sites only, with the current substituted species.
    Fractional R q + t - q is reduced by its nearest integer, then converted to Å
    before applying the tolerance. For row lattice vectors L, R_c=L.T R L**(-T).
    Molecules/slabs require a different symmetry finder and are rejected here.
    """
    lattice = np.asarray(structure.cell, dtype=float)
    if (
        not all(structure.pbc)
        or lattice.shape != (3, 3)
        or not np.all(np.isfinite(lattice))
        or abs(np.linalg.det(lattice)) < 1e-12
    ):
        raise ValueError("site_group requires a full-rank cell and three periodic axes")
    if not np.isfinite(tol_angstrom) or tol_angstrom <= 0:
        raise ValueError("tol_angstrom must be positive and finite")
    if not structure.atoms:
        raise ValueError("spglib requires at least one occupied site")
    positions = np.array([s.position for s in structure.atoms], dtype=float)
    point = np.asarray(structure.site(site_id).position, dtype=float)
    if (
        positions.shape != (len(structure.atoms), 3)
        or point.shape != (3,)
        or not np.all(np.isfinite(positions))
        or not np.all(np.isfinite(point))
    ):
        raise ValueError("site positions must be finite Cartesian vectors")
    inverse = np.linalg.inv(lattice)
    q = point @ inverse
    symmetry = spglib.get_symmetry(
        (
            lattice,
            positions @ inverse,
            [atomic_numbers[s.species] for s in structure.atoms],
        ),
        symprec=tol_angstrom,
    )
    if symmetry is None:
        raise ValueError("spglib could not find structure symmetry")
    rotations = []
    for rotation, translation in zip(symmetry["rotations"], symmetry["translations"]):
        delta = rotation @ q + translation - q
        if np.linalg.norm((delta - np.rint(delta)) @ lattice) <= tol_angstrom and not any(
            np.array_equal(rotation, old) for old in rotations
        ):
            rotations.append(rotation)
    result = spglib.get_pointgroup(rotations)
    if result is None:
        raise ValueError("spglib could not identify the site point group")
    symbol = result[0].strip()
    return PointGroup(
        np.array([lattice.T @ r @ inverse.T for r in rotations]),
        character_table(symbol) if table is None else table,
        symbol,
    )


def _sp_signature(orbital):
    """Single-centre s/p radial channels and their Cartesian coefficients."""
    terms = ((orbital, 1),) if isinstance(orbital, AtomicOrbital) else orbital.terms
    terms = [(a, c) for a, c in terms if c != 0]
    if not terms or any(a.l > 1 or a.centre != terms[0][0].centre for a, _ in terms):
        return None
    channels = {}
    for atom, coefficient in terms:
        key = atom.n, atom.l, atom.z
        vector = channels.setdefault(key, np.zeros(1 if atom.l == 0 else 3, dtype=complex))
        vector[0 if atom.l == 0 else {1: 0, -1: 1, 0: 2}[atom.m]] += coefficient
    return np.asarray(terms[0][0].centre), channels


def _permutation(orbitals, rotation, centre):
    signatures = [_sp_signature(o) for o in orbitals]
    if any(s is None for s in signatures):
        return None
    matrix = np.zeros((len(orbitals), len(orbitals)))
    for j, (position, channels) in enumerate(signatures):
        target = rotation @ (position - centre) + centre
        rotated = {key: rotation @ v if key[1] == 1 else v for key, v in channels.items()}
        matches = [
            i
            for i, (p, channel) in enumerate(signatures)
            if np.allclose(p, target, atol=1e-7, rtol=0)
            and channel.keys() == rotated.keys()
            and all(np.allclose(channel[k], v, atol=1e-9, rtol=0) for k, v in rotated.items())
        ]
        if len(matches) != 1:
            return None
        matrix[matches[0], j] = 1
    return matrix


@dataclass(frozen=True)
class OrbitalRepresentation:
    """Coefficient action, sampled metric, and whether all actions were exact maps."""

    group: PointGroup
    matrices: np.ndarray
    metric: np.ndarray
    exact: bool

    def __post_init__(self):
        object.__setattr__(self, "matrices", _readonly(self.matrices))
        object.__setattr__(self, "metric", _readonly(self.metric))

    @property
    def matrix_elements(self) -> np.ndarray:
        """D(g) = <phi_i|O_g phi_j> = S T(g)."""
        return self.metric @ self.matrices

    @property
    def characters(self) -> np.ndarray:
        return np.trace(self.matrices, axis1=1, axis2=2)

    def decomposition(self, tol: float = 1e-3) -> dict[str, int]:
        """Reduction formula; omit absent irreps and reject noninteger multiplicities."""
        result = {}
        for irrep in self.group.table.irreps:
            count = np.vdot(self.group.characters(irrep.name), self.characters) / len(self.matrices)
            integer = round(count.real)
            if integer < 0 or abs(count - integer) > tol:
                raise ValueError("characters do not reduce to nonnegative integer multiplicities")
            if integer:
                result[irrep.name] = integer
        return result

    def projector(self, irrep: str) -> np.ndarray:
        """Character projector onto the complete isotypic subspace (all copies)."""
        weights = self.group.characters(irrep).conj()
        dimension = self.group.table.irrep(irrep).dimension
        return dimension / len(weights) * np.einsum("g,gij->ij", weights, self.matrices)

    def salcs(self, irrep: str) -> np.ndarray:
        """Deterministic projected-column Gram-Schmidt; C† S C = I.

        Multiple copies are returned together, not split into individual irreps.
        Column order follows the input orbitals; phases follow the projected seeds.
        """
        projector = self.projector(irrep)
        columns = []
        for j, seed in enumerate(projector.T):
            vector = seed.copy()
            for _ in range(2):
                for column in columns:
                    vector -= column * np.vdot(column, self.metric @ vector)
            norm = np.vdot(vector, self.metric @ vector).real
            if norm > 1e-10 * abs(self.metric[j, j]):  # relative: any scale of the basis
                columns.append(vector / np.sqrt(norm))
        return np.column_stack(columns) if columns else np.empty((len(self.metric), 0))


def orbital_representation(
    group: PointGroup, orbitals: tuple[AtomicOrbital | Orbital, ...], centre_angstrom, grid: Grid
) -> OrbitalRepresentation:
    """Act about q by (O_g f)(r)=f(R_g**(-1)(r-q)+q).

    Single-centre s/p orbitals (including directed hybrids) are matched exactly by
    positions, radial channels and rotated directions when the set is permuted.
    Otherwise integrate D on the supplied grid and solve S T=D. The grid must
    cover the orbital tails and resolve their radial scales. A sampled closure
    residual above 1e-3 rejects a basis not invariant under the group; this is not
    an automatic grid-convergence test. S is always integrated, never set to I.
    """
    orbitals = tuple(orbitals)
    centre = np.asarray(centre_angstrom, dtype=float)
    if not orbitals or centre.shape != (3,) or not np.all(np.isfinite(centre)):
        raise ValueError("supply nonempty orbitals and a finite Cartesian centre")
    metric = overlap_matrix(orbitals, grid)
    lowdin(metric)  # Reject dependent/zero orbitals before solving or projecting.
    matrices = [_permutation(orbitals, rotation, centre) for rotation in group.operations]
    exact = all(matrix is not None for matrix in matrices)
    if not exact:
        points = grid.points()
        fields = np.stack([evaluate(o, points) for o in orbitals], axis=-1)
        for g, rotation in enumerate(group.operations):
            if matrices[g] is not None:
                continue
            transformed = np.stack(
                [evaluate(o, (points - centre) @ rotation + centre) for o in orbitals], axis=-1
            )
            integrals = np.array(
                [
                    [grid.integrate(a.conj() * b) for b in np.moveaxis(transformed, -1, 0)]
                    for a in np.moveaxis(fields, -1, 0)
                ]
            )
            matrices[g] = np.linalg.solve(metric, integrals)
            error = transformed - fields @ matrices[g]
            for j in range(len(orbitals)):
                residual = grid.integrate(abs(error[..., j]) ** 2)
                norm = grid.integrate(abs(transformed[..., j]) ** 2)
                if residual > 1e-6 * norm:
                    raise ValueError("orbital basis is not invariant on the supplied grid")
    return OrbitalRepresentation(group, np.array(matrices), metric, exact)


def mix_salcs(first, second, mixing_angle_rad: float) -> np.ndarray:
    """Rotate two orthonormal copies of a 1D irrep; columns are lower, upper.

    Return cos(theta)*first + sin(theta)*second, and
    -sin(theta)*first + cos(theta)*second. The caller supplies orthonormal SALCs
    and an explicit model angle; symmetry supplies neither angle nor energies.
    """
    first, second = np.asarray(first), np.asarray(second)
    if (
        first.ndim != 1
        or first.shape != second.shape
        or not np.all(np.isfinite([first, second]))
        or not np.isfinite(mixing_angle_rad)
    ):
        raise ValueError("SALCs must be finite equal-length vectors and angle must be finite")
    c, s = np.cos(mixing_angle_rad), np.sin(mixing_angle_rad)
    return np.column_stack((c * first + s * second, -s * first + c * second))
