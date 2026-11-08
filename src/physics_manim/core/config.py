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
import yaml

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


Edit = Vacancy | Substitution


@dataclass(frozen=True)
class Towards:
    """Direction from an orbital's site to another site, moved by ``shift`` lattice vectors."""

    site: int
    shift: Shift = (0, 0, 0)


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


HYBRIDS = ("sp", "sp2", "sp3")


@dataclass(frozen=True)
class Hybrid:
    """Directed hybrid of the valence shell ``n``; ``direction`` is a Cartesian vector or a site."""

    id: str
    site: int
    n: int
    hybrid: str  # one of HYBRIDS
    direction: Vec3 | Towards


@dataclass(frozen=True)
class Combination:
    """Linear combination of earlier orbital records."""

    id: str
    terms: tuple[tuple[str, float], ...]  # (orbital id, coefficient)


Orbital = Hydrogenic | Hybrid | BondOrbital | Combination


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

    def validate(self) -> Structure:
        """Check every reference against the materialised structure; return that structure."""
        reps = self.supercell
        if len(reps) != 3 or any(
            isinstance(n, bool) or not isinstance(n, int) or n < 1 for n in reps
        ):
            raise ValueError(f"supercell must be three positive integers, got {reps!r}")
        structure = self.structure()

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
            if isinstance(orbital, BondOrbital):
                if not isinstance(orbital.partner, Towards):
                    raise TypeError(f"{where}: partner must be Towards(site, shift)")
                site(orbital.partner.site, where, atom=True)
                if orbital.partner.site == orbital.site:
                    raise ValueError(f"{where}: a bond needs two different sites")
                image(orbital.partner.shift, f"{where}: partner shift")
                z = orbital.z_eff
                if z is not None and (
                    isinstance(z, bool)
                    or not isinstance(z, Real)
                    or not (math.isfinite(z) and z > 0)
                ):
                    raise ValueError(f"{where}: Z must be positive and finite")
                if not isinstance(orbital.antibonding, bool):
                    raise TypeError(f"{where}: antibonding must be a bool")
                if orbital.normal is not None and (
                    len(orbital.normal) != 3
                    or not all(math.isfinite(v) for v in orbital.normal)
                    or math.hypot(*orbital.normal) == 0
                ):
                    raise ValueError(f"{where}: normal must be three finite, nonzero components")
            if isinstance(orbital, Hybrid):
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
    if kind == "hydrogenic":
        _check_keys(data, {"id", "kind", "site", "n", "l", "m", "z_eff"}, where)
        return Hydrogenic(
            str(data["id"]), data["site"], data["n"], data["l"], data["m"], data.get("z_eff")
        )
    if kind == "bond":
        _check_keys(
            data,
            {"id", "kind", "site", "partner", "n", "l", "m", "z_eff", "antibonding", "normal"},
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
        )
    if kind == "hybrid":
        _check_keys(data, {"id", "kind", "site", "n", "hybrid", "towards", "direction"}, where)
        if ("towards" in data) == ("direction" in data):
            raise ValueError(f"{where}: give exactly one of 'towards' and 'direction'")
        if "towards" in data:
            towards = data["towards"]
            _check_keys(towards, {"site", "shift"}, f"{where}.towards")
            direction = Towards(towards["site"], tuple(towards.get("shift", (0, 0, 0))))
        else:
            direction = tuple(float(x) for x in data["direction"])
        return Hybrid(str(data["id"]), data["site"], data["n"], data["hybrid"], direction)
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
        if isinstance(edit, Vacancy):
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
    }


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
        if op == "vacancy":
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
