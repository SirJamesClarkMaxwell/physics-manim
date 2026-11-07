"""Hide volumes (SPEC D24): a sphere, box or cylinder that hides the sites inside it.

Ported from Defect-Studio's ``SceneHideVolume``. A volume is a mask, not a style: a site is
drawn when its style shows it and no active volume covers it, so showing everything again
leaves the volumes' cut in place; a volume is switched off with ``active``.

``frame="angstrom"``: the centre is in Å, or the mean position of the ``anchor`` sites, so "6 Å
around the vacancy" is the same ball in any supercell. ``frame="fractional"``: the centre and
the shape are in fractions of the cell vectors, so the volume grows with the cell (a sphere is
an ellipsoid in a skewed cell; it needs a cell of full rank). The boundary belongs to the
inside of a volume; a volume with a zero size is empty (a sphere growing from nothing).

``start`` holds the values a volume animates from (centre, rotation, sizes); the volume itself
is the state it ends in. The config keeps states, the scene decides when to animate (D5).
"""

from __future__ import annotations

import math
import numbers
from dataclasses import dataclass, fields, replace

import numpy as np
from scipy.spatial.transform import Rotation

from physics_manim.core.structure import Structure, Vec3

KINDS = ("sphere", "box", "cylinder")
FRAMES = ("angstrom", "fractional")
# The sizes each kind uses: sphere a radius; box three half-sides; cylinder a radius and the
# half-height along its own z axis.
SIZES = {"sphere": ("radius",), "box": ("half_sides",), "cylinder": ("radius", "half_height")}
MOVING = ("center", "rotation", "radius", "half_sides", "half_height")  # what ``start`` may set


def _number(value, where: str, size: bool = False) -> None:
    good = isinstance(value, numbers.Real) and not isinstance(value, bool) and math.isfinite(value)
    if not good or (size and value < 0):
        kind = "a finite number, not negative" if size else "a finite number"
        raise ValueError(f"{where} must be {kind}, got {value!r}")


def _triple(value, where: str, size: bool = False) -> None:
    if not isinstance(value, tuple | list) or len(value) != 3:
        raise ValueError(f"{where} must be three numbers, got {value!r}")
    for x in value:
        _number(x, where, size)


@dataclass(frozen=True)
class HideVolume:
    name: str
    kind: str  # one of KINDS
    frame: str = "angstrom"  # one of FRAMES
    center: Vec3 = (0.0, 0.0, 0.0)
    anchor: tuple[int, ...] = ()  # site IDs; their mean position is the centre (angstrom only)
    rotation: Vec3 = (0.0, 0.0, 0.0)  # degrees about x, then y, then z (fixed axes)
    radius: float | None = None
    half_sides: Vec3 | None = None
    half_height: float | None = None
    invert: bool = False  # hide what is outside instead
    active: bool = True
    start: dict | None = None  # values to animate from: some of MOVING

    def __post_init__(self) -> None:
        # vectors as tuples whatever came in (lists from YAML or code), so states compare and
        # interpolate alike
        for name in ("center", "rotation", "half_sides", "anchor"):
            value = getattr(self, name)
            if isinstance(value, list):
                object.__setattr__(self, name, tuple(value))
        if self.start is not None:
            start = {k: tuple(v) if isinstance(v, list) else v for k, v in self.start.items()}
            object.__setattr__(self, "start", start)
        where = f"hide volume {self.name!r}"
        if not isinstance(self.name, str) or not self.name:
            raise ValueError("a hide volume needs a name")
        if self.kind not in KINDS:
            raise ValueError(f"{where}: kind must be one of {KINDS}, got {self.kind!r}")
        if self.frame not in FRAMES:
            raise ValueError(f"{where}: frame must be one of {FRAMES}, got {self.frame!r}")
        if self.anchor and self.frame != "angstrom":
            raise ValueError(f"{where}: an anchor needs frame 'angstrom'")
        if self.anchor and tuple(self.center) != (0.0, 0.0, 0.0):
            raise ValueError(f"{where}: an anchored volume's centre follows its sites, no center")
        flags = [f for f in ("invert", "active") if not isinstance(getattr(self, f), bool)]
        if flags:
            raise ValueError(f"{where}: {', '.join(flags)} must be true or false")
        self._check_state(self, where)
        if self.start is not None:
            unknown = set(self.start) - set(MOVING)
            if unknown:
                raise ValueError(f"{where}: start may set {MOVING}, not {sorted(unknown)}")
            if "center" in self.start and self.anchor:
                raise ValueError(f"{where}: an anchored volume's centre follows its sites")
            self._check_state(self.started(), f"{where} start")

    def _check_state(self, volume: HideVolume, where: str) -> None:
        _triple(volume.center, f"{where}: center")
        _triple(volume.rotation, f"{where}: rotation")
        for name in ("radius", "half_sides", "half_height"):
            value = getattr(volume, name)
            if name not in SIZES[volume.kind]:
                if value is not None:
                    raise ValueError(f"{where}: a {volume.kind} has no {name}")
            elif name == "half_sides":
                _triple(value, f"{where}: half_sides", size=True)
            else:
                _number(value, f"{where}: {name}", size=True)

    def started(self) -> HideVolume:
        """The state the volume animates from (itself when it has no ``start``)."""
        values = {k: tuple(v) if isinstance(v, list) else v for k, v in (self.start or {}).items()}
        return replace(self, start=None, **values)

    def at(self, t: float) -> HideVolume:
        """The volume a fraction ``t`` of the way from its start (0) to itself (1)."""
        begin = self.started()
        values = {}
        for name in MOVING:
            a, b = getattr(begin, name), getattr(self, name)
            if a is None or b is None:
                continue
            values[name] = (
                tuple((1 - t) * np.asarray(a, float) + t * np.asarray(b, float))
                if isinstance(a, tuple)
                else (1 - t) * a + t * b
            )
        return replace(self, start=None, **values)

    # --- geometry -------------------------------------------------------------------------------

    def _space(self, structure: Structure) -> np.ndarray | None:
        """Rows mapping the volume's space to Å: the cell for ``fractional``, else None."""
        if self.frame == "angstrom":
            return None
        cell = None if structure.cell is None else np.array(structure.cell, dtype=float)
        if cell is None or abs(np.linalg.det(cell)) < 1e-9:
            raise ValueError(f"hide volume {self.name!r}: frame 'fractional' needs a full cell")
        return cell

    def centre(self, structure: Structure) -> np.ndarray:
        """Centre in the volume's own space (Å, or fractions of the cell)."""
        if self.anchor:
            ids = {site.id for site in structure.sites}
            points = [structure.site(i).position for i in self.anchor if i in ids]
            if points:
                return np.mean(np.array(points, dtype=float), axis=0)
        return np.asarray(self.center, dtype=float)

    def axes(self) -> np.ndarray:
        """The volume's own axes as columns (the cylinder's axis is the third)."""
        return Rotation.from_euler("xyz", self.rotation, degrees=True).as_matrix()

    def scale(self) -> np.ndarray:
        """Half-lengths along the volume's own axes."""
        if self.kind == "sphere":
            return np.full(3, self.radius)
        if self.kind == "box":
            return np.asarray(self.half_sides, dtype=float)
        return np.array([self.radius, self.radius, self.half_height])

    def to_unit(self, structure: Structure, points) -> np.ndarray:
        """``points`` (Å, rows) in the unit shape's space: the sphere becomes ``|p| <= 1``, the box
        ``max |p_i| <= 1``, the cylinder ``|p_xy| <= 1`` and ``|p_z| <= 1``."""
        points = np.atleast_2d(np.asarray(points, dtype=float))
        cell = self._space(structure)
        if cell is not None:
            points = points @ np.linalg.inv(cell)
        local = (points - self.centre(structure)) @ self.axes()
        return local / self.scale()

    def contains(self, structure: Structure, points) -> np.ndarray:
        """Whether each point is hidden by this volume (``invert`` applied; inactive: never).
        A volume with a zero size is empty: it hides nothing, or everything when inverted."""
        points = np.atleast_2d(np.asarray(points, dtype=float))
        self._space(structure)  # a fractional frame needs a full cell, active or not
        if not self.active:
            return np.zeros(len(points), dtype=bool)
        if not self.scale().all():
            return np.full(len(points), self.invert)
        unit = self.to_unit(structure, points)
        tolerance = 1e-9
        if self.kind == "sphere":
            inside = np.einsum("ij,ij->i", unit, unit) <= 1 + tolerance
        elif self.kind == "box":
            inside = np.abs(unit).max(axis=1) <= 1 + tolerance
        else:
            inside = (np.hypot(unit[:, 0], unit[:, 1]) <= 1 + tolerance) & (
                np.abs(unit[:, 2]) <= 1 + tolerance
            )
        return inside != self.invert

    def outline(self, structure: Structure, segments: int = 48) -> list[np.ndarray]:
        """The volume's edges in Å as polylines (rows of points): a box's 12 edges, a cylinder's
        two rims and four lines along it, a sphere's three great circles in its own planes."""
        cell = self._space(structure)
        centre, axes, scale = self.centre(structure), self.axes(), self.scale()

        def world(unit) -> np.ndarray:
            p = centre + (np.asarray(unit, dtype=float) * scale) @ axes.T
            return p @ cell if cell is not None else p

        angle = np.linspace(0, 2 * np.pi, segments + 1)
        ring = np.stack([np.cos(angle), np.sin(angle), np.zeros_like(angle)], axis=1)
        if self.kind == "sphere":
            return [world(ring), world(ring[:, [0, 2, 1]]), world(ring[:, [2, 0, 1]])]
        if self.kind == "cylinder":
            rims = [world(ring + (0, 0, z)) for z in (-1, 1)]
            sides = [world([(x, y, -1), (x, y, 1)]) for x, y in ((1, 0), (0, 1), (-1, 0), (0, -1))]
            return rims + sides
        corners = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)])
        edges = [
            (i, j)
            for i in range(8)
            for j in range(i + 1, 8)
            if np.abs(corners[i] - corners[j]).sum() == 2
        ]
        return [world(corners[[i, j]]) for i, j in edges]


def covered(structure: Structure, volumes) -> set[int]:
    """IDs of the sites any active volume hides."""
    sites = structure.sites
    if not sites:
        return set()
    points = np.array([site.position for site in sites], dtype=float)
    hidden = np.zeros(len(sites), dtype=bool)
    for volume in volumes:
        hidden |= volume.contains(structure, points)
    return {site.id for site, h in zip(sites, hidden, strict=True) if h}


def volume_to_dict(volume: HideVolume) -> dict:
    out = {}
    for f in fields(HideVolume):
        value = getattr(volume, f.name)
        default = f.default
        if value is None or (value == default and f.name not in ("name", "kind")):
            continue
        out[f.name] = list(value) if isinstance(value, tuple) else value
    if volume.start:
        out["start"] = {
            k: list(v) if isinstance(v, tuple | list) else v for k, v in volume.start.items()
        }
    return out


def volume_from_dict(data: dict) -> HideVolume:
    known = {f.name for f in fields(HideVolume)}
    unknown = set(data) - known
    if unknown:
        raise ValueError(f"hide volume {data.get('name')!r}: unknown keys {sorted(unknown)}")
    values = dict(data)
    for name in ("center", "rotation", "half_sides"):
        if isinstance(values.get(name), list):
            values[name] = tuple(values[name])
    if "anchor" in values:
        values["anchor"] = tuple(values["anchor"])
    if values.get("start") is not None:
        values["start"] = {
            k: tuple(v) if isinstance(v, list) else v for k, v in values["start"].items()
        }
    return HideVolume(**values)
