"""Crystals from a Bravais lattice and an atomic basis."""

from __future__ import annotations

import itertools
from collections.abc import Callable, Sequence

import numpy as np

from physics_manim.core.structure import Site, Structure, Vec3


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
