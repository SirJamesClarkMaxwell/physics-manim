"""Local axes (SPEC D26): a named origin with a right-handed orthonormal triad.

Ported from Defect-Studio's defect axes (``DefectFrame``, an "empty" in Blender's words), e.g.
z along the N–V axis of NV⁻. Stored as positions, not bound to atoms, so the axes do not follow
a relaxation. Scenes and orbital code read their orientation; the studio looks along them.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.spatial.transform import Rotation

from physics_manim.core.structure import Structure, Vec3

TOLERANCE = 1e-6  # orthonormality of a stored triad


def _vector(value, where: str) -> Vec3:
    try:
        out = tuple(float(x) for x in value)
    except TypeError:
        raise ValueError(f"{where} must be three numbers, got {value!r}") from None
    if len(out) != 3 or not all(math.isfinite(x) for x in out):
        raise ValueError(f"{where} must be three finite numbers, got {value!r}")
    return out


@dataclass(frozen=True)
class LocalAxes:
    name: str
    origin: Vec3 = (0.0, 0.0, 0.0)  # Å, Cartesian
    x: Vec3 = (1.0, 0.0, 0.0)
    y: Vec3 = (0.0, 1.0, 0.0)
    z: Vec3 = (0.0, 0.0, 1.0)

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name:
            raise ValueError(f"axes name must be a non-empty string, got {self.name!r}")
        for field_name in ("origin", "x", "y", "z"):
            where = f"axes.{self.name}.{field_name}"
            object.__setattr__(self, field_name, _vector(getattr(self, field_name), where))
        rows = self.matrix()
        gap = np.abs(rows @ rows.T - np.eye(3)).max()
        if not gap <= TOLERANCE or np.linalg.det(rows) < 0:
            raise ValueError(f"axes.{self.name}: x, y, z must be right-handed and orthonormal")

    def matrix(self) -> np.ndarray:
        """Rows x, y, z."""
        return np.array([self.x, self.y, self.z])

    def euler(self) -> Vec3:
        """XYZ Euler angles in degrees of the rotation taking the global axes to these (the
        convention of hide volumes and of Defect-Studio's panel)."""
        return tuple(Rotation.from_matrix(self.matrix().T).as_euler("xyz", degrees=True))

    def rotated_to(self, euler_degrees) -> LocalAxes:
        """The same origin with the orientation given as XYZ Euler angles in degrees."""
        columns = Rotation.from_euler("xyz", euler_degrees, degrees=True).as_matrix()
        return from_rows(self.name, self.origin, columns.T)


def from_rows(name: str, origin, rows) -> LocalAxes:
    """Axes from a rotation's rows, re-orthonormalised (float noise only)."""
    u, _, vt = np.linalg.svd(np.asarray(rows, dtype=float))
    rows = u @ vt
    return LocalAxes(name, tuple(origin), tuple(rows[0]), tuple(rows[1]), tuple(rows[2]))


def make_axes(name: str, origin, z_target, x_target=None) -> LocalAxes:
    """Defect-Studio's ``MakeDefectFrame``: z from ``origin`` toward ``z_target``; x toward
    ``x_target`` made perpendicular to z (none given, or along z: the global axis least
    parallel to z); y = z × x."""
    origin = np.asarray(origin, dtype=float)
    z = np.asarray(z_target, dtype=float) - origin
    if np.linalg.norm(z) < 1e-4:
        raise ValueError("the z axis needs two different points")
    z /= np.linalg.norm(z)

    def perpendicular(v):
        return v - np.dot(v, z) * z

    x = perpendicular(np.asarray(x_target, dtype=float) - origin) if x_target is not None else 0
    if np.linalg.norm(x) < 1e-3:
        x = perpendicular(np.eye(3)[int(np.argmin(np.abs(z)))])
    x = x / np.linalg.norm(x)
    return LocalAxes(name, tuple(origin), tuple(x), tuple(np.cross(z, x)), tuple(z))


def crystal_axes(structure: Structure) -> np.ndarray:
    """Rows a, b, c (Å). A structure without a cell (a molecule) gets the Cartesian x, y, z;
    a cell vector a structure lacks (a slab's c = 0) stays a zero row, not replaced."""
    if structure.cell is None:
        return np.eye(3)
    return np.array(structure.cell, dtype=float)


def reciprocal_axes(structure: Structure) -> np.ndarray | None:
    """Rows a*, b*, c* (without 2π): columns of L⁻¹ for L with a, b, c in its rows, so that
    a*·a = 1 and a* ⟂ b, c. Cartesian x, y, z without a cell; None for a cell without full
    rank (no reciprocal lattice)."""
    cell = crystal_axes(structure)
    if abs(np.linalg.det(cell)) < 1e-9 * max(1.0, float(np.abs(cell).max()) ** 3):
        return None
    return np.linalg.inv(cell).T


def axes_to_dict(axes: LocalAxes) -> dict:
    return {
        "name": axes.name,
        "origin": list(axes.origin),
        "x": list(axes.x),
        "y": list(axes.y),
        "z": list(axes.z),
    }


def axes_from_dict(data: dict) -> LocalAxes:
    unknown = set(data) - {"name", "origin", "x", "y", "z"}
    if unknown:
        raise ValueError(f"axes: unknown keys {sorted(unknown)}")
    if "name" not in data:
        raise ValueError("axes: an entry has no name")
    defaults = LocalAxes("_")
    return LocalAxes(
        data["name"],
        data.get("origin", defaults.origin),
        data.get("x", defaults.x),
        data.get("y", defaults.y),
        data.get("z", defaults.z),
    )
