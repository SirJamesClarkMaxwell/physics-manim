"""Crystals from a Bravais lattice and an atomic basis, and the lattice of a given crystal."""

from __future__ import annotations

import itertools
import warnings
from collections.abc import Callable, Sequence
from contextlib import contextmanager
from dataclasses import replace

import numpy as np
import spglib

from physics_manim.core.structure import Site, Structure, Vec3

DISTANCE = 1e-3  # Å: closer positions are the same place; also spglib's symprec


def from_lattice(
    lattice: Sequence[Vec3],
    basis: Sequence[tuple[str, Vec3]],
    points: Sequence[int | tuple[int, int]] = (1, 1, 1),
    keep: Callable[[np.ndarray], bool] | None = None,
) -> tuple[Structure, dict[int, np.ndarray]]:
    """Place ``basis`` at every lattice point ``n1 a1 + n2 a2 + n3 a3``.

    ``lattice``: three vectors in Å (rows). ``basis``: ``(species, Cartesian offset in Å)``.
    ``points``: per axis a count ``n`` (``0 … n-1``) or a ``(start, stop)`` range. Without
    ``keep`` the result is periodic with the cell ``n_i a_i``. With ``keep`` (a predicate on the
    Cartesian position) only the atoms it accepts stay and the result is a finite cluster
    without a cell, e.g. the conventional cube drawn with ions on every face.

    Site IDs run over lattice points (C order) and then over the basis; the second result maps
    each site ID to the lattice point (Å) its atom hangs on.
    """
    vectors = np.asarray(lattice, dtype=float)
    ranges = [range(p) if isinstance(p, int) else range(*p) for p in points]
    sites, origin_of = [], {}
    for n in itertools.product(*ranges):
        point = np.asarray(n, dtype=float) @ vectors
        for species, offset in basis:
            position = point + np.asarray(offset, dtype=float)
            if keep is not None and not keep(position):
                continue
            site_id = len(sites)
            sites.append(Site(site_id, species, tuple(position.tolist())))
            origin_of[site_id] = point
    if keep is not None:
        return Structure(tuple(sites)), origin_of
    cell = tuple(tuple((vectors[i] * len(ranges[i])).tolist()) for i in range(3))
    return Structure(tuple(sites), cell, (True, True, True)), origin_of


@contextmanager
def _quiet_spglib():
    """spglib 2.x warns on every call that its error handling will change; the flag that
    silences it is global and other libraries (pymatgen) read it, so only our calls are muted.
    ponytail: drop once spglib raises errors by default."""
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", "Set OLD_ERROR_HANDLING", DeprecationWarning)
        yield


def _lattice_axes(model: Structure) -> np.ndarray:
    """Axes the crystal's lattice runs along: the periodic ones; for a cluster cut from a
    crystal (no periodic axis, e.g. from :func:`closed_cell`) the axes its cell spans."""
    if model.cell is None:
        raise ValueError("the lattice of a structure needs its cell")
    if any(model.pbc):
        return np.array(model.pbc)
    return np.array([bool(np.any(vector)) for vector in model.cell])


def _full_cell(model: Structure) -> np.ndarray:
    """A full 3×3 cell for periodic analysis: the cell vectors of the periodic axes and, for
    each other axis, a vacuum vector perpendicular to them, 20 Å longer than the structure is
    deep in that direction, so nothing repeats across it (a slab, a chain)."""
    periodic = _lattice_axes(model)
    if not periodic.any():
        raise ValueError("the lattice of a structure needs a periodic axis or a cell")
    cell = np.array(model.cell, dtype=float)
    positions = np.array([site.position for site in model.sites], dtype=float).reshape(-1, 3)
    across = np.linalg.svd(cell[periodic])[2][periodic.sum() :]  # unit rows ⟂ periodic vectors
    for axis, direction in zip(np.flatnonzero(~periodic), across, strict=True):
        depth = np.ptp(positions @ direction) if len(positions) else 0.0
        cell[axis] = direction * (depth + 20.0)
    if np.linalg.det(cell) < 0 and not periodic.all():
        cell[np.flatnonzero(~periodic)[0]] *= -1
    return cell


def _kind(site: Site) -> str:
    """What occupies a site for the lattice: a vacancy counts as the atom it replaced."""
    return site.species or site.source_species or "vacancy"


def _same_place(a, b, cell: np.ndarray, periodic: np.ndarray) -> bool:
    """Whether Cartesian points ``a`` and ``b`` coincide, up to the periodic cell vectors."""
    d = (np.asarray(a) - np.asarray(b)) @ np.linalg.inv(cell)
    d[periodic] -= np.round(d[periodic])
    return bool(np.linalg.norm(d @ cell) < DISTANCE)


def closed_cell(model: Structure) -> Structure:
    """The cell as textbooks draw it: an atom on a face, edge or corner of the cell is also drawn
    on the opposite ones (only along periodic axes). The result is a cluster that keeps the
    cell; added sites get IDs after the largest one, in site order. A copy that lands on a
    site already there is not added; one that lands on a different occupant is an error.
    """
    cell = _full_cell(model)
    inverse = np.linalg.inv(cell)
    volume = abs(np.linalg.det(cell))
    # Distance from a face to the opposite one, per axis: fractional tolerance = DISTANCE / it.
    height = [
        volume / np.linalg.norm(np.cross(cell[(i + 1) % 3], cell[(i + 2) % 3])) for i in range(3)
    ]
    sites = list(model.sites)
    next_id = max(site.id for site in model.sites) + 1
    for site in model.sites:
        frac = np.asarray(site.position) @ inverse
        steps = []
        for axis in range(3):
            near = DISTANCE / height[axis]
            if not model.pbc[axis]:
                steps.append((0,))
            elif abs(frac[axis]) < near:
                steps.append((0, 1))
            elif abs(frac[axis] - 1) < near:
                steps.append((0, -1))
            else:
                steps.append((0,))
        for step in itertools.product(*steps):
            if not any(step):
                continue
            position = np.asarray(site.position) + np.asarray(step, dtype=float) @ cell
            # ponytail: a scan over all sites per copy; a k-d tree if cells grow to thousands
            there = [
                s for s in sites if np.linalg.norm(np.subtract(s.position, position)) < DISTANCE
            ]
            if there:
                if any(_kind(s) != _kind(site) or s.species != site.species for s in there):
                    raise ValueError(f"site {site.id} repeated onto a different occupant")
                continue
            sites.append(replace(site, id=next_id, position=tuple(position.tolist())))
            next_id += 1
    return Structure(tuple(sites), model.cell, (False, False, False))


def _symmetry(model: Structure):
    """spglib's dataset for the structure, sites that coincide (up to the cell) taken once."""
    cell = _full_cell(model)
    periodic = _lattice_axes(model)
    inverse = np.linalg.inv(cell)
    kept: list[Site] = []
    for site in model.sites:
        if not any(_same_place(site.position, k.position, cell, periodic) for k in kept):
            kept.append(site)
    frac = np.array([np.asarray(s.position) @ inverse for s in kept])
    frac[:, periodic] %= 1.0
    for axis in np.flatnonzero(~periodic):  # inside the vacuum vector, 10 Å from its start
        frac[:, axis] += 10.0 / np.linalg.norm(cell[axis]) - frac[:, axis].min()
    kinds = sorted({_kind(s) for s in kept})
    numbers = [kinds.index(_kind(s)) + 1 for s in kept]
    with _quiet_spglib():
        data = spglib.get_symmetry_dataset((cell, frac, numbers), symprec=DISTANCE)
    if data is None:
        raise ValueError(f"spglib found no symmetry: {spglib.get_error_message()}")
    return data, cell


def lattice_translations(model: Structure) -> np.ndarray:
    """Translations of the crystal's lattice inside its cell (fractional rows, the zero first):
    the centring vectors of a conventional cell, only the zero for a primitive one."""
    data, _ = _symmetry(model)
    identity = np.identity(3, dtype=int)
    shifts = {
        tuple(np.round(t % 1.0, 6) % 1.0)
        for r, t in zip(data.rotations, data.translations, strict=True)
        if (r == identity).all()
    }
    return np.array(sorted(shifts))


def _preference(v: np.ndarray):
    """Shortest first; among equals, fewest negative components, then most along +x, +y, +z."""
    v = np.round(v, 6)
    return round(float(np.linalg.norm(v)), 6), int((v < 0).sum()), tuple(-v)


def _measure(vectors) -> float:
    """Length, area or volume spanned by the rows."""
    vectors = np.asarray(vectors)
    return float(np.sqrt(max(np.linalg.det(vectors @ vectors.T), 0.0)))


def primitive_vectors(model: Structure) -> np.ndarray:
    """The shortest vectors that generate the crystal's lattice (rows, Å; one per periodic
    axis), preferring ones that point along +x, +y and +z; for a conventional fcc cell, the
    vectors to three face centres."""
    data, cell = _symmetry(model)
    periodic = _lattice_axes(model)
    with _quiet_spglib():
        reduced = spglib.niggli_reduce(data.primitive_lattice, eps=DISTANCE)
    across = [cell[axis] / np.linalg.norm(cell[axis]) for axis in np.flatnonzero(~periodic)]
    target = abs(np.linalg.det(reduced)) / np.prod(
        [np.linalg.norm(cell[a]) for a in np.flatnonzero(~periodic)]
    )
    candidates = [
        np.asarray(n, dtype=float) @ reduced for n in itertools.product((-2, -1, 0, 1, 2), repeat=3)
    ]
    candidates = sorted(
        (
            v
            for v in candidates
            if np.linalg.norm(v) > DISTANCE and all(abs(v @ u) < DISTANCE for u in across)
        ),
        key=_preference,
    )
    chosen: list[np.ndarray] = []
    for v in candidates:
        if _measure([*chosen, v]) > DISTANCE:
            chosen.append(v)
        if len(chosen) == periodic.sum():
            break
    if abs(_measure(chosen) - target) > 1e-6 * max(target, 1.0):
        raise ValueError("could not find primitive vectors for this lattice")
    return np.array(chosen)


def basis_origins(model: Structure) -> dict[int, np.ndarray]:
    """The lattice point (Å) each site hangs on, found from the structure alone.

    Sites that differ by a lattice translation are the same basis atom; the first site's basis
    atom sits on its lattice points, every other basis atom at its shortest offset from them.
    A vacancy counts as the atom it replaced.
    """
    cell = _full_cell(model)
    periodic = _lattice_axes(model)
    inverse = np.linalg.inv(cell)
    shifts = lattice_translations(model)

    def same_point(a, b) -> bool:
        d = (np.asarray(a) - np.asarray(b)) @ inverse
        for s in shifts:
            x = d - s
            x[periodic] -= np.round(x[periodic])
            if np.linalg.norm(x @ cell) < DISTANCE:
                return True
        return False

    basis: list[Site] = []  # one representative site per basis atom
    which = {}
    for site in model.sites:
        for k, ref in enumerate(basis):
            if _kind(ref) == _kind(site) and same_point(site.position, ref.position):
                which[site.id] = k
                break
        else:
            which[site.id] = len(basis)
            basis.append(site)
    vectors = primitive_vectors(model)
    offsets = []
    for ref in basis:
        raw = np.subtract(ref.position, basis[0].position)
        n = np.round(np.linalg.lstsq(vectors.T, raw, rcond=None)[0])  # nearest lattice image
        near = [
            raw - (n + np.asarray(step, dtype=float)) @ vectors
            for step in itertools.product((-1, 0, 1), repeat=len(vectors))
        ]
        offsets.append(min(near, key=_preference))
    return {site.id: np.asarray(site.position) - offsets[which[site.id]] for site in model.sites}
