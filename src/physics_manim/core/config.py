"""Scene configuration files, YAML schema version 1 (SPEC D15, D18).

A config is a specification: a structure source, edits by stable site ID, bond rules, display
style, named selections and orbital records. ``base()`` and ``structure()`` materialise it, so
a scene can start from ``base()`` and animate the edits one by one. Orbital records are only
stored and validated here; evaluating them is the job of the orbital code.
"""

from __future__ import annotations

import hashlib
import math
import os
from dataclasses import dataclass, field, replace
from numbers import Integral, Real
from pathlib import Path

import ase.io
import numpy as np
import yaml
from ase.data import atomic_numbers

from physics_manim.core.axes import LocalAxes, axes_from_dict, axes_to_dict
from physics_manim.core.structure import BondKey, BondRules, Shift, Structure, Vec3
from physics_manim.core.style import (
    StyleLayer,
    StyleSheet,
    global_layer,
    layer_from_dict,
    layer_to_dict,
    package_layer,
)
from physics_manim.core.volumes import HideVolume, covered, volume_from_dict, volume_to_dict

SCHEMA_VERSION = 1


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@dataclass(frozen=True)
class Source:
    """A structure file read by ASE, pinned by its hash."""

    path: Path  # absolute in memory, relative to the config file on disk
    sha256: str
    format: str | None = None  # ASE format name; None lets ASE guess
    frame: int | None = None  # ASE index; None keeps ASE's default (the last frame)

    @classmethod
    def from_file(cls, path: str | Path, format: str | None = None, frame: int | None = None):
        path = Path(path).resolve()
        return cls(path, _sha256(path), format, frame)

    def check(self) -> None:
        """Raise if the file is no longer the one the config was written for."""
        actual = _sha256(self.path)
        if actual != self.sha256:
            raise ValueError(
                f"{self.path} changed since the config was written "
                f"(sha256 {actual}, expected {self.sha256}); site IDs may no longer match"
            )

    def read(self) -> Structure:
        self.check()
        kwargs = {}
        if self.format is not None:
            kwargs["format"] = self.format
        if self.frame is not None:
            kwargs["index"] = self.frame
        return Structure.from_ase(ase.io.read(self.path, **kwargs))


@dataclass(frozen=True)
class Vacancy:
    site: int
    label: str | None = None

    def apply(self, structure: Structure) -> Structure:
        return structure.with_vacancy(self.site, self.label)


@dataclass(frozen=True)
class Substitution:
    site: int
    species: str
    label: str | None = None

    def apply(self, structure: Structure) -> Structure:
        return structure.with_substitution(self.site, self.species, self.label)


def _real(value, where: str) -> None:
    if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
        raise ValueError(f"{where} must be a finite number")


def _vec(value, where: str) -> None:
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        raise ValueError(f"{where} must contain three finite numbers")
    for v in value:
        _real(v, where)


@dataclass(frozen=True)
class Move:
    site: int
    position: Vec3

    def __post_init__(self) -> None:
        if isinstance(self.site, bool) or not isinstance(self.site, Integral):
            raise TypeError("move site must be an integer")
        _vec(self.position, "move position")
        object.__setattr__(self, "position", tuple(self.position))

    def apply(self, structure: Structure) -> Structure:
        return structure.with_position(self.site, self.position)


Edit = Vacancy | Substitution | Move


@dataclass(frozen=True)
class Towards:
    """Direction from an orbital's site to another site, moved by ``shift`` lattice vectors."""

    site: int
    shift: Shift = (0, 0, 0)


def anchor_position(structure: Structure, point: Towards) -> Vec3:
    """Position of a site image, using the structure after edits."""
    if isinstance(point.site, bool) or not isinstance(point.site, Integral):
        raise TypeError("anchor site must be an integer")
    if len(point.shift) != 3 or any(
        isinstance(v, bool) or not isinstance(v, Integral) for v in point.shift
    ):
        raise ValueError("anchor shift must be three integers")
    position = np.array(structure.site(point.site).position)
    if any(k and not p for k, p in zip(point.shift, structure.pbc)) or (
        any(point.shift) and structure.cell is None
    ):
        raise ValueError("anchor shift crosses an axis without PBC")
    if any(point.shift):
        position = position + np.array(point.shift) @ np.array(structure.cell)
    return tuple(float(x) for x in position)


PRESET_MEMBERS = {
    "s": (0,),
    "p": (0, 1, -1),
    "d": (0, 1, -1, 2, -2),
    "f": (0, 1, -1, 2, -2, 3, -3),
    "sp": (0, 1),
    "sp2": (0, 1, 2),
    "sp3": (0, 1, 2, 3),
    "sigma": (0,),
    "sigma*": (0,),
    "pi": (1, -1),
    "pi*": (1, -1),
    "delta": (2, -2),
    "delta*": (2, -2),
    "sp-sigma": (0,),
    "sp-sigma*": (0,),
    "sp2-sigma": (0,),
    "sp2-sigma*": (0,),
    "sp3-sigma": (0,),
    "sp3-sigma*": (0,),
}
SINGLE_CENTER_PRESETS = ("s", "p", "d", "f", "sp", "sp2", "sp3")


def preset_subshells(preset: str, n: int) -> tuple[int, ...]:
    """The l values a preset needs a charge for on one centre."""
    kind = preset.rstrip("*")
    if kind.startswith("sp"):
        return (0, 1)
    if kind == "sigma":
        return (0,) if n == 1 else (1,)
    return ({"s": 0, "p": 1, "d": 2, "f": 3, "pi": 1, "delta": 2}[kind],)


def preset_minimum(preset: str) -> int:
    if preset not in PRESET_MEMBERS:
        raise ValueError(f"unknown preset {preset!r}")
    if preset == "f":
        return 4
    if preset == "d" or preset.startswith("delta"):
        return 3
    return 1 if preset in ("s", "sigma", "sigma*") else 2


@dataclass(frozen=True)
class OrbitalCenter:
    """Site image or free position; n=None uses valence n (preset minimum when free).

    Z is a scalar or explicit per-subshell charges (YAML mapping). The latter preserves
    a hybrid's different s/p charges when detaching; stored as pairs for immutable hashing.
    """

    site: int | None = None
    shift: Shift = (0, 0, 0)
    position: Vec3 | None = None
    n: int | None = None
    z: float | dict[str, float] | tuple[tuple[str, float], ...] | None = None

    def __post_init__(self) -> None:
        if (self.site is None) == (self.position is None):
            raise ValueError("centre needs exactly one of site and position")
        if self.site is not None and (
            isinstance(self.site, bool) or not isinstance(self.site, Integral)
        ):
            raise ValueError("centre site must be an integer")
        if len(self.shift) != 3 or any(
            isinstance(x, bool) or not isinstance(x, Integral) for x in self.shift
        ):
            raise ValueError("centre shift must be three integers")
        object.__setattr__(self, "shift", tuple(self.shift))
        if self.position is not None:
            _vec(self.position, "centre position")
            object.__setattr__(self, "position", tuple(self.position))
            if any(self.shift) or self.z is None:
                raise ValueError("free centre needs explicit Z and no shift")
        if self.n is not None and (
            isinstance(self.n, bool) or not isinstance(self.n, Integral) or self.n < 1
        ):
            raise ValueError("centre n must be a positive integer")
        if self.z is not None:
            z = tuple(sorted(self.z.items())) if isinstance(self.z, dict) else self.z
            if isinstance(z, tuple):
                if (
                    not z
                    or any(len(item) != 2 or item[0] not in "spdf" for item in z)
                    or len({k for k, _ in z}) != len(z)
                ):
                    raise ValueError("centre Z mapping needs distinct s/p/d/f subshells")
                values = [v for _, v in z]
            else:
                values = [z]
            for value in values:
                _real(value, "centre Z")
                if value <= 0:
                    raise ValueError("centre Z must be positive")
            object.__setattr__(self, "z", z)

    def charge(self, structure: Structure, preset: str, l: int) -> float:
        """Explicit per-subshell Z, or the anchored element's tabulated charge."""
        from physics_manim.core.quantum_chem import z_eff

        if isinstance(self.z, tuple):
            try:
                return dict(self.z)["spdf"[l]]
            except KeyError:
                raise ValueError(f"centre needs explicit Z for {'spdf'[l]}") from None
        if self.z is not None:
            return self.z
        return z_eff(structure.site(self.site).species, self.shell(structure, preset), l)

    def resolve_position(self, structure: Structure) -> Vec3:
        return (
            self.position
            if self.site is None
            else anchor_position(structure, Towards(self.site, self.shift))
        )

    def shell(self, structure: Structure, preset: str) -> int:
        if self.n is not None:
            return self.n
        from physics_manim.core.quantum_chem import _charges

        if self.site is not None:
            table = _charges().get(structure.site(self.site).species)
            if table:
                return max(max(int(shell[:-1]) for shell in table), preset_minimum(preset))
        # Beyond the occupied-shell table use the period; Z must still be explicit.
        number = 1 if self.site is None else atomic_numbers[structure.site(self.site).species]
        valence = next(i for i, end in enumerate((2, 10, 18, 36, 54, 86, 118), 1) if number <= end)
        return max(valence, preset_minimum(preset))


def validate_radial(value: str) -> None:
    if value not in ("slater", "hydrogenic"):
        raise ValueError("radial must be slater or hydrogenic")


@dataclass(frozen=True)
class PresetOrbital:
    id: str
    preset: str
    centers: tuple[OrbitalCenter, ...]
    member: int = 0
    rotation: Vec3 = (0.0, 0.0, 0.0)
    phase_flipped: bool = False
    radial: str = "hydrogenic"

    def __post_init__(self) -> None:
        validate_radial(self.radial)
        minimum = preset_minimum(self.preset)
        count = 1 if self.preset in SINGLE_CENTER_PRESETS else 2
        if len(self.centers) != count or not all(
            isinstance(c, OrbitalCenter) for c in self.centers
        ):
            raise ValueError(f"preset {self.preset} needs {count} centres")
        object.__setattr__(self, "centers", tuple(self.centers))
        if (
            isinstance(self.member, bool)
            or not isinstance(self.member, Integral)
            or not 0 <= self.member < len(PRESET_MEMBERS[self.preset])
        ):
            raise ValueError(f"member out of range for {self.preset}")
        if any(c.n is not None and c.n < minimum for c in self.centers):
            raise ValueError(f"preset {self.preset} needs n >= {minimum}")
        _vec(self.rotation, "rotation")
        object.__setattr__(self, "rotation", tuple(self.rotation))
        if count == 2 and any(self.rotation):
            raise ValueError("rotation is only supported for single-centre presets")
        if not isinstance(self.phase_flipped, bool):
            raise TypeError("phase_flipped must be a bool")


def detach_center(center: OrbitalCenter, structure: Structure, preset: str) -> OrbitalCenter:
    """Freeze an anchor at its current position, shell and per-subshell charges."""
    if center.site is None:
        return center
    from physics_manim.core.quantum_chem import z_eff

    n = center.shell(structure, preset)
    kind = preset.rstrip("*")
    l = {"s": 0, "p": 1, "d": 2, "f": 3, "pi": 1, "delta": 2}.get(kind, 1 if n > 1 else 0)
    z = center.z
    if z is None:
        symbol = structure.site(center.site).species
        z = (
            {"s": z_eff(symbol, n, 0), "p": z_eff(symbol, n, 1)}
            if preset.startswith("sp")
            else z_eff(symbol, n, l)
        )
    return OrbitalCenter(position=center.resolve_position(structure), n=n, z=z)


def change_preset(record: PresetOrbital, preset: str, structure: Structure) -> PresetOrbital:
    minimum = preset_minimum(preset)
    centers = record.centers[:1] if preset in SINGLE_CENTER_PRESETS else record.centers
    centers = tuple(replace(c, n=max(c.n, minimum)) if c.n is not None else c for c in centers)
    if preset not in SINGLE_CENTER_PRESETS and len(centers) == 1:
        first = centers[0]
        free = detach_center(first, structure, preset)
        centers += (replace(free, position=tuple(np.array(free.position) + (1.5, 0, 0))),)
    return replace(
        record,
        preset=preset,
        centers=centers,
        member=min(record.member, len(PRESET_MEMBERS[preset]) - 1),
        rotation=record.rotation if preset in SINGLE_CENTER_PRESETS else (0, 0, 0),
    )


@dataclass(frozen=True)
class MeasurementStyle:
    color: tuple[float, float, float] = (0.92, 0.92, 0.85)
    scale: float = 1.0

    def __post_init__(self) -> None:
        _vec(self.color, "measurement color")
        if any(not 0 <= x <= 1 for x in self.color):
            raise ValueError("measurement color must be in [0, 1]")
        _real(self.scale, "measurement scale")
        if self.scale <= 0:
            raise ValueError("measurement scale must be positive")
        object.__setattr__(self, "color", tuple(self.color))


@dataclass(frozen=True)
class Measurement:
    id: str
    kind: str
    points: tuple[Towards, ...]
    offset: Vec3 = (0.0, 0.0, 0.0)
    rotation_degrees: float = 0.0
    align_to_bond: bool = True
    flipped: bool = False
    visible: bool = True
    style: MeasurementStyle = field(default_factory=MeasurementStyle)

    def __post_init__(self) -> None:
        if self.kind not in ("distance", "angle"):
            raise ValueError("measurement kind must be distance or angle")
        if len(self.points) != (2 if self.kind == "distance" else 3) or not all(
            isinstance(p, Towards) for p in self.points
        ):
            raise ValueError("measurement needs two or three site images")
        object.__setattr__(self, "points", tuple(self.points))
        _vec(self.offset, "measurement offset")
        object.__setattr__(self, "offset", tuple(self.offset))
        _real(self.rotation_degrees, "measurement rotation_degrees")
        for name in ("align_to_bond", "flipped", "visible"):
            if not isinstance(getattr(self, name), bool):
                raise TypeError(f"measurement {name} must be a bool")
        if not isinstance(self.style, MeasurementStyle):
            raise TypeError("measurement style must be MeasurementStyle")


def measurement_value(
    measurement: Measurement, structure: Structure
) -> tuple[float, tuple[Vec3, ...]]:
    """Value (Å or degrees) and anchor points, independent of label placement."""
    points = tuple(anchor_position(structure, p) for p in measurement.points)
    a = np.subtract(points[0], points[1])
    if np.linalg.norm(a) == 0:
        raise ValueError("measurement has a zero arm or distance to itself")
    if measurement.kind == "distance":
        return float(np.linalg.norm(a)), points
    b = np.subtract(points[2], points[1])
    if np.linalg.norm(b) == 0:
        raise ValueError("measurement has a zero arm")
    angle = np.degrees(
        np.arccos(np.clip(np.dot(a / np.linalg.norm(a), b / np.linalg.norm(b)), -1, 1))
    )
    return float(angle), points


@dataclass(frozen=True)
class Hydrogenic:
    """Hydrogen-like orbital with real spherical harmonic ``(l, m)``.

    ``z_eff = None`` means the tabulated Clementi–Raimondi value for the site's element.
    """

    id: str
    site: int
    n: int
    l: int
    m: int
    z_eff: float | None = None
    radial: str = "hydrogenic"

    def __post_init__(self) -> None:
        validate_radial(self.radial)


@dataclass(frozen=True)
class BondOrbital:
    """Bond-frame orbital on two atoms; ``normal`` fixes the frame's transverse x axis.

    Both centres use (n, l, m), with z along the bond to the partner image. None for
    ``z_eff`` uses each element's tabulated charge; an explicit value applies to both.
    """

    id: str
    site: int
    partner: Towards
    n: int
    l: int
    m: int
    z_eff: float | None = None
    antibonding: bool = False
    normal: Vec3 | None = None
    radial: str = "hydrogenic"

    def __post_init__(self) -> None:
        validate_radial(self.radial)


HYBRIDS = ("sp", "sp2", "sp3")


@dataclass(frozen=True)
class Hybrid:
    """Directed hybrid of the valence shell ``n``; ``direction`` is a Cartesian vector or a site."""

    id: str
    site: int
    n: int
    hybrid: str  # one of HYBRIDS
    direction: Vec3 | Towards
    radial: str = "hydrogenic"

    def __post_init__(self) -> None:
        validate_radial(self.radial)


@dataclass(frozen=True)
class Combination:
    """Linear combination of earlier orbital records."""

    id: str
    terms: tuple[tuple[str, float], ...]  # (orbital id, coefficient)


Orbital = Hydrogenic | Hybrid | BondOrbital | Combination | PresetOrbital


@dataclass(frozen=True)
class SceneConfig:
    source: Source
    supercell: Shift = (1, 1, 1)
    edits: tuple[Edit, ...] = ()
    bonds: BondRules = field(default_factory=BondRules)
    style: StyleLayer = field(default_factory=StyleLayer)  # the project layer (SPEC D23)
    # None reads the user's global style file at render time; a layer (possibly empty) is a
    # frozen copy that makes the project self-contained and its render reproducible.
    global_style: StyleLayer | None = None
    selections: dict[str, tuple[int, ...]] = field(default_factory=dict)
    orbitals: tuple[Orbital, ...] = ()
    hide_volumes: tuple[HideVolume, ...] = ()  # SPEC D24: a mask over the style
    axes: tuple[LocalAxes, ...] = ()  # SPEC D26: named local axes ("empties")
    measurements: tuple[Measurement, ...] = ()

    def base(self) -> Structure:
        """Source structure in the configured supercell, before any edit."""
        structure = self.source.read()
        if self.supercell != (1, 1, 1):
            structure = structure.repeat(self.supercell)
        return structure

    def structure(self) -> Structure:
        """Base structure with all edits applied in order (worked out once per config: a
        config does not change, and editors ask often)."""
        cached = self.__dict__.get("_structure")
        if cached is None:
            cached = self.base()
            for edit in self.edits:
                cached = edit.apply(cached)
            object.__setattr__(self, "_structure", cached)
        return cached

    def style_sheet(self) -> StyleSheet:
        """Package defaults, the user's global style, then this project's style."""
        user = global_layer() if self.global_style is None else self.global_style
        return StyleSheet((package_layer(), user, self.style))

    def freeze_global_style(self) -> SceneConfig:
        """Copy of this config with the current global style stored in it."""
        return replace(self, global_style=global_layer())

    def validate(self, structure: Structure | None = None) -> Structure:
        """Check every reference against the materialised structure; return that structure."""
        reps = self.supercell
        if len(reps) != 3 or any(
            isinstance(n, bool) or not isinstance(n, int) or n < 1 for n in reps
        ):
            raise ValueError(f"supercell must be three positive integers, got {reps!r}")
        structure = self.structure() if structure is None else structure

        def site(site_id: int, where: str, atom: bool = False) -> None:
            if isinstance(site_id, bool) or not isinstance(site_id, Integral):
                raise TypeError(f"{where}: site id must be an integer, got {site_id!r}")
            try:
                found = structure.site(site_id)
            except KeyError:
                raise ValueError(f"{where}: no site with id {site_id}") from None
            if atom and found.is_vacancy:
                raise ValueError(f"{where}: site {site_id} is a vacancy")

        def image(shift, where: str) -> None:
            """Lattice translations: three integers, zero along axes without PBC."""
            if len(shift) != 3 or any(
                isinstance(v, bool) or not isinstance(v, Integral) for v in shift
            ):
                raise ValueError(f"{where} must be three integers")
            pbc = structure.pbc if structure.cell is not None else (False, False, False)
            if any(k and not p for k, p in zip(shift, pbc)):
                raise ValueError(f"{where} {tuple(shift)} crosses an axis without PBC")

        self.style.validate()
        for site_id in self.style.sites:
            site(site_id, "style.sites")
        for name, ids in self.selections.items():
            for site_id in ids:
                site(site_id, f"selections.{name}")
        for key in (*self.bonds.manual, *self.bonds.hidden):
            site(key[0], "bonds")
            site(key[1], "bonds")
        for key in self.bonds.manual:
            if structure.site(key[0]).is_vacancy and structure.site(key[1]).is_vacancy:
                raise ValueError(f"bonds.manual: {list(key)} joins two vacancies")

        seen: set[str] = set()
        for orbital in self.orbitals:
            where = f"orbitals.{orbital.id}"
            if orbital.id in seen:
                raise ValueError(f"{where}: duplicate orbital id")
            if isinstance(orbital, Combination):
                for ref, _ in orbital.terms:
                    if ref not in seen:
                        raise ValueError(f"{where}: {ref!r} is not an earlier orbital record")
            elif isinstance(orbital, PresetOrbital):
                for center in orbital.centers:
                    if center.site is not None:
                        site(center.site, where, atom=True)
                        image(center.shift, f"{where}: centre shift")
                    try:
                        for l in preset_subshells(
                            orbital.preset, center.shell(structure, orbital.preset)
                        ):
                            center.charge(structure, orbital.preset, l)
                    except ValueError as error:
                        raise ValueError(f"{where}: {error}") from error
                if len(orbital.centers) == 2 and np.allclose(
                    *(c.resolve_position(structure) for c in orbital.centers), atol=1e-12, rtol=0
                ):
                    raise ValueError(f"{where}: bond centres must differ")
            else:
                site(orbital.site, where, atom=True)
            if isinstance(orbital, (Hydrogenic, BondOrbital)) and not (
                all(
                    isinstance(v, Integral) and not isinstance(v, bool)
                    for v in (orbital.n, orbital.l, orbital.m)
                )
                and orbital.n >= 1
                and 0 <= orbital.l < orbital.n
                and abs(orbital.m) <= orbital.l
            ):
                raise ValueError(
                    f"{where}: invalid quantum numbers {orbital.n, orbital.l, orbital.m}"
                )
            if isinstance(orbital, (Hydrogenic, BondOrbital)):
                z = orbital.z_eff
                if z is not None and (
                    isinstance(z, bool)
                    or not isinstance(z, Real)
                    or not (math.isfinite(z) and z > 0)
                ):
                    raise ValueError(f"{where}: Z must be positive and finite")
            if isinstance(orbital, BondOrbital):
                if not isinstance(orbital.partner, Towards):
                    raise TypeError(f"{where}: partner must be Towards(site, shift)")
                site(orbital.partner.site, where, atom=True)
                if orbital.partner.site == orbital.site:
                    raise ValueError(f"{where}: a bond needs two different sites")
                image(orbital.partner.shift, f"{where}: partner shift")
                if not isinstance(orbital.antibonding, bool):
                    raise TypeError(f"{where}: antibonding must be a bool")
                if orbital.normal is not None and (
                    len(orbital.normal) != 3
                    or not all(math.isfinite(v) for v in orbital.normal)
                    or math.hypot(*orbital.normal) == 0
                ):
                    raise ValueError(f"{where}: normal must be three finite, nonzero components")
            if isinstance(orbital, Hybrid):
                if (
                    isinstance(orbital.n, bool)
                    or not isinstance(orbital.n, Integral)
                    or orbital.n < 2
                ):
                    raise ValueError(f"{where}: a hybrid needs integer n >= 2")
                if orbital.hybrid not in HYBRIDS:
                    raise ValueError(f"{where}: hybrid must be one of {HYBRIDS}")
                if isinstance(orbital.direction, Towards):
                    site(orbital.direction.site, where)
                    image(orbital.direction.shift, f"{where}: towards shift")
            seen.add(orbital.id)
        for orbital_id in self.style.orbitals:
            if orbital_id not in seen:
                raise ValueError(f"style.orbitals: no orbital {orbital_id!r}")

        names = [volume.name for volume in self.hide_volumes]
        if len(set(names)) != len(names):
            raise ValueError(f"hide_volumes: names must be unique, got {names}")
        for volume in self.hide_volumes:
            for site_id in volume.anchor:
                site(site_id, f"hide_volumes.{volume.name}.anchor")
        for volume in self.hide_volumes:
            covered(structure, [volume.started(), volume])  # a fractional frame needs a cell
        names = [axes.name for axes in self.axes]
        if len(set(names)) != len(names):
            raise ValueError(f"axes: names must be unique, got {names}")
        ids = [m.id for m in self.measurements]
        if len(set(ids)) != len(ids):
            raise ValueError("measurements: duplicate id")
        for measurement in self.measurements:
            for point in measurement.points:
                site(point.site, "measurement")
                image(point.shift, "measurement shift")
            measurement_value(measurement, structure)
        return structure


# --- YAML ------------------------------------------------------------------------------------


def _check_keys(mapping: dict, allowed: set[str], where: str) -> None:
    unknown = set(mapping) - allowed
    if unknown:
        raise ValueError(f"{where}: unknown keys {sorted(unknown)}")


def _drop_none(mapping: dict) -> dict:
    return {key: value for key, value in mapping.items() if value is not None}


def _key_out(key: BondKey) -> list:
    return [key[0], key[1], list(key[2])]


def _key_in(item: list) -> BondKey:
    return (int(item[0]), int(item[1]), tuple(int(x) for x in item[2]))


def _orbital_out(orbital: Orbital) -> dict:
    if isinstance(orbital, PresetOrbital):
        centers = []
        for c in orbital.centers:
            data = {"position": list(c.position)} if c.site is None else {"site": c.site}
            if any(c.shift):
                data["shift"] = list(c.shift)
            data.update(_drop_none({"n": c.n, "z": dict(c.z) if isinstance(c.z, tuple) else c.z}))
            centers.append(data)
        out = {
            "id": orbital.id,
            "kind": "preset",
            "preset": orbital.preset,
            "centers": centers,
        }
        if orbital.radial != "hydrogenic":
            out["radial"] = orbital.radial
        if orbital.member:
            out["member"] = orbital.member
        if any(orbital.rotation):
            out["rotation"] = list(orbital.rotation)
        if orbital.phase_flipped:
            out["phase_flipped"] = True
        return out
    if isinstance(orbital, (Hydrogenic, BondOrbital)):
        out = _drop_none(
            {
                "id": orbital.id,
                "kind": "hydrogenic",
                "site": orbital.site,
                "n": orbital.n,
                "l": orbital.l,
                "m": orbital.m,
                "z_eff": orbital.z_eff,
                "radial": orbital.radial if orbital.radial != "hydrogenic" else None,
            }
        )
        if isinstance(orbital, BondOrbital):
            out.update(
                kind="bond",
                partner={"site": orbital.partner.site, "shift": list(orbital.partner.shift)},
                antibonding=orbital.antibonding,
            )
            if orbital.normal is not None:
                out["normal"] = list(orbital.normal)
        return out
    if isinstance(orbital, Hybrid):
        direction = orbital.direction
        out = {"id": orbital.id, "kind": "hybrid", "site": orbital.site, "n": orbital.n}
        if orbital.radial != "hydrogenic":
            out["radial"] = orbital.radial
        out["hybrid"] = orbital.hybrid
        if isinstance(direction, Towards):
            out["towards"] = {"site": direction.site, "shift": list(direction.shift)}
        else:
            out["direction"] = list(direction)
        return out
    terms = [{"orbital": ref, "coefficient": coefficient} for ref, coefficient in orbital.terms]
    return {"id": orbital.id, "kind": "combination", "terms": terms}


def _orbital_in(data: dict) -> Orbital:
    kind = data.get("kind")
    where = f"orbitals.{data.get('id')}"
    if kind == "preset":
        _check_keys(
            data,
            {"id", "kind", "preset", "centers", "member", "rotation", "phase_flipped", "radial"},
            where,
        )
        centers = []
        for c in data["centers"]:
            _check_keys(c, {"site", "shift", "position", "n", "z"}, f"{where}.centers")
            centers.append(OrbitalCenter(**c))
        return PresetOrbital(
            str(data["id"]),
            data["preset"],
            tuple(centers),
            data.get("member", 0),
            tuple(data.get("rotation", (0, 0, 0))),
            data.get("phase_flipped", False),
            data.get("radial", "hydrogenic"),
        )
    if kind == "hydrogenic":
        _check_keys(data, {"id", "kind", "site", "n", "l", "m", "z_eff", "radial"}, where)
        return Hydrogenic(
            str(data["id"]),
            data["site"],
            data["n"],
            data["l"],
            data["m"],
            data.get("z_eff"),
            data.get("radial", "hydrogenic"),
        )
    if kind == "bond":
        _check_keys(
            data,
            {
                "id",
                "kind",
                "site",
                "partner",
                "n",
                "l",
                "m",
                "z_eff",
                "antibonding",
                "normal",
                "radial",
            },
            where,
        )
        partner = data["partner"]
        _check_keys(partner, {"site", "shift"}, f"{where}.partner")
        return BondOrbital(
            str(data["id"]),
            data["site"],
            Towards(partner["site"], tuple(partner.get("shift", (0, 0, 0)))),
            data["n"],
            data["l"],
            data["m"],
            data.get("z_eff"),
            data.get("antibonding", False),
            tuple(data["normal"]) if data.get("normal") is not None else None,
            data.get("radial", "hydrogenic"),
        )
    if kind == "hybrid":
        _check_keys(
            data, {"id", "kind", "site", "n", "hybrid", "towards", "direction", "radial"}, where
        )
        if ("towards" in data) == ("direction" in data):
            raise ValueError(f"{where}: give exactly one of 'towards' and 'direction'")
        if "towards" in data:
            towards = data["towards"]
            _check_keys(towards, {"site", "shift"}, f"{where}.towards")
            direction = Towards(towards["site"], tuple(towards.get("shift", (0, 0, 0))))
        else:
            direction = tuple(float(x) for x in data["direction"])
        return Hybrid(
            str(data["id"]),
            data["site"],
            data["n"],
            data["hybrid"],
            direction,
            data.get("radial", "hydrogenic"),
        )
    if kind == "combination":
        _check_keys(data, {"id", "kind", "terms"}, where)
        terms = tuple((str(t["orbital"]), float(t["coefficient"])) for t in data["terms"])
        return Combination(str(data["id"]), terms)
    raise ValueError(f"{where}: unknown orbital kind {kind!r}")


def to_dict(config: SceneConfig, base_dir: Path) -> dict:
    """Plain YAML-ready data; the source path is written relative to ``base_dir``."""
    source = config.source
    try:  # relative, also through '..', so a project folder can move as a whole
        path = Path(os.path.relpath(source.path, base_dir.resolve())).as_posix()
    except ValueError:  # another drive on Windows
        path = source.path.as_posix()
    rules = config.bonds
    edits = []
    for edit in config.edits:
        if isinstance(edit, Move):
            edits.append({"op": "move", "site": edit.site, "position": list(edit.position)})
        elif isinstance(edit, Vacancy):
            edits.append(_drop_none({"op": "vacancy", "site": edit.site, "label": edit.label}))
        else:
            edits.append(
                _drop_none(
                    {
                        "op": "substitution",
                        "site": edit.site,
                        "species": edit.species,
                        "label": edit.label,
                    }
                )
            )
    return {
        "schema_version": SCHEMA_VERSION,
        "source": _drop_none(
            {"path": path, "sha256": source.sha256, "format": source.format, "frame": source.frame}
        ),
        "supercell": list(config.supercell),
        "edits": edits,
        "bonds": {
            "scale": rules.scale,
            "pair_scale": dict(rules.pair_scale),
            "manual": [_key_out(k) for k in rules.manual],
            "hidden": [_key_out(k) for k in rules.hidden],
        },
        "style": layer_to_dict(config.style),
        **(
            {"global_style": layer_to_dict(config.global_style)}
            if config.global_style is not None
            else {}
        ),
        "selections": {k: list(v) for k, v in config.selections.items()},
        "orbitals": [_orbital_out(o) for o in config.orbitals],
        **(
            {"hide_volumes": [volume_to_dict(v) for v in config.hide_volumes]}
            if config.hide_volumes
            else {}
        ),
        **({"axes": [axes_to_dict(a) for a in config.axes]} if config.axes else {}),
        **(
            {"measurements": [_measurement_out(m) for m in config.measurements]}
            if config.measurements
            else {}
        ),
    }


def _measurement_out(m: Measurement) -> dict:
    out = {
        "id": m.id,
        "kind": m.kind,
        "points": [
            {"site": p.site, **({"shift": list(p.shift)} if any(p.shift) else {})} for p in m.points
        ],
    }
    default = Measurement(m.id, m.kind, m.points)
    for name in ("offset", "rotation_degrees", "align_to_bond", "flipped", "visible"):
        value = getattr(m, name)
        if value != getattr(default, name):
            out[name] = list(value) if name == "offset" else value
    style = {}
    if m.style.color != MeasurementStyle.color:
        style["color"] = list(m.style.color)
    if m.style.scale != MeasurementStyle.scale:
        style["scale"] = m.style.scale
    if style:
        out["style"] = style
    return out


def _measurement_in(data: dict) -> Measurement:
    _check_keys(
        data,
        {
            "id",
            "kind",
            "points",
            "offset",
            "rotation_degrees",
            "align_to_bond",
            "flipped",
            "visible",
            "style",
        },
        "measurement",
    )
    points = []
    for p in data["points"]:
        _check_keys(p, {"site", "shift"}, "measurement point")
        points.append(Towards(p["site"], tuple(p.get("shift", (0, 0, 0)))))
    style = data.get("style", {})
    _check_keys(style, {"color", "scale"}, "measurement style")
    return Measurement(**{**data, "points": tuple(points), "style": MeasurementStyle(**style)})


def from_dict(data: dict, base_dir: Path) -> SceneConfig:
    """Inverse of :func:`to_dict`; unknown keys and other schema versions are errors."""
    version = data.get("schema_version")
    if version != SCHEMA_VERSION:
        raise ValueError(f"unsupported schema_version {version!r} (expected {SCHEMA_VERSION})")
    _check_keys(
        data,
        {
            "schema_version",
            "source",
            "supercell",
            "edits",
            "bonds",
            "style",
            "selections",
            "orbitals",
            "global_style",
            "hide_volumes",
            "axes",
            "measurements",
        },
        "config",
    )
    src = data["source"]
    _check_keys(src, {"path", "sha256", "format", "frame"}, "source")
    source = Source(
        (base_dir / src["path"]).resolve(), src["sha256"], src.get("format"), src.get("frame")
    )

    edits: list[Edit] = []
    for item in data.get("edits", []):
        op = item.get("op")
        if op == "move":
            _check_keys(item, {"op", "site", "position"}, "edits")
            edits.append(Move(item["site"], tuple(item["position"])))
        elif op == "vacancy":
            _check_keys(item, {"op", "site", "label"}, "edits")
            edits.append(Vacancy(item["site"], item.get("label")))
        elif op == "substitution":
            _check_keys(item, {"op", "site", "species", "label"}, "edits")
            edits.append(Substitution(item["site"], item["species"], item.get("label")))
        else:
            raise ValueError(f"edits: unknown op {op!r}")

    b = data.get("bonds", {})
    _check_keys(b, {"scale", "pair_scale", "manual", "hidden"}, "bonds")
    bonds = BondRules(
        b.get("scale", BondRules.scale),
        dict(b.get("pair_scale", {})),
        tuple(_key_in(k) for k in b.get("manual", [])),
        tuple(_key_in(k) for k in b.get("hidden", [])),
    )

    return SceneConfig(
        source=source,
        supercell=tuple(data.get("supercell", (1, 1, 1))),
        edits=tuple(edits),
        bonds=bonds,
        style=layer_from_dict(data.get("style")),
        global_style=(
            layer_from_dict(data["global_style"], "global_style", project=False)
            if "global_style" in data
            else None
        ),
        selections={k: tuple(v) for k, v in data.get("selections", {}).items()},
        orbitals=tuple(_orbital_in(o) for o in data.get("orbitals", [])),
        hide_volumes=tuple(volume_from_dict(v) for v in data.get("hide_volumes", [])),
        axes=tuple(axes_from_dict(a) for a in data.get("axes", [])),
        measurements=tuple(_measurement_in(m) for m in data.get("measurements", [])),
    )


def save(config: SceneConfig, path: str | Path) -> None:
    config.source.check()  # the structure may be cached from an earlier read
    config.validate()
    path = Path(path)
    text = yaml.safe_dump(to_dict(config, path.parent), sort_keys=False, allow_unicode=True)
    path.write_text(text, encoding="utf-8")


def load(path: str | Path) -> SceneConfig:
    path = Path(path)
    config = from_dict(yaml.safe_load(path.read_text(encoding="utf-8")), path.parent)
    config.validate()
    return config
