"""Scene configuration files, YAML schema version 1 (SPEC D15, D18).

A config is a specification: a structure source, edits by stable site ID, bond rules, display
style, named selections and orbital records. ``base()`` and ``structure()`` materialise it, so
a scene can start from ``base()`` and animate the edits one by one. Orbital records are only
stored and validated here; evaluating them is the job of the orbital code.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

import ase.io
import yaml
from ase.data import atomic_numbers

from physics_manim.core.elements import Rgb
from physics_manim.core.structure import BondKey, BondRules, Shift, Structure, Vec3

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

    def read(self) -> Structure:
        actual = _sha256(self.path)
        if actual != self.sha256:
            raise ValueError(
                f"{self.path} changed since the config was written "
                f"(sha256 {actual}, expected {self.sha256}); site IDs may no longer match"
            )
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
class Style:
    """Display overrides; ``None`` keeps the value of the layer below (site, species, default)."""

    color: Rgb | None = None  # channels in [0, 1]
    radius: float | None = None  # display radius, Å
    visible: bool | None = None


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


Orbital = Hydrogenic | Hybrid | Combination


@dataclass(frozen=True)
class OrbitalStyle:
    isovalue: float | None = None
    colors: tuple[Rgb, Rgb] | None = None  # (positive lobe, negative lobe)
    visible: bool = True


@dataclass(frozen=True)
class SceneConfig:
    source: Source
    supercell: Shift = (1, 1, 1)
    edits: tuple[Edit, ...] = ()
    bonds: BondRules = field(default_factory=BondRules)
    species_style: dict[str, Style] = field(default_factory=dict)
    site_style: dict[int, Style] = field(default_factory=dict)
    selections: dict[str, tuple[int, ...]] = field(default_factory=dict)
    orbitals: tuple[Orbital, ...] = ()
    orbital_style: dict[str, OrbitalStyle] = field(default_factory=dict)

    def base(self) -> Structure:
        """Source structure in the configured supercell, before any edit."""
        structure = self.source.read()
        if self.supercell != (1, 1, 1):
            structure = structure.repeat(self.supercell)
        return structure

    def structure(self) -> Structure:
        """Base structure with all edits applied in order."""
        structure = self.base()
        for edit in self.edits:
            structure = edit.apply(structure)
        return structure

    def validate(self) -> Structure:
        """Check every reference against the materialised structure; return that structure."""
        structure = self.structure()

        def site(site_id: int, where: str, atom: bool = False) -> None:
            try:
                found = structure.site(site_id)
            except KeyError:
                raise ValueError(f"{where}: no site with id {site_id}") from None
            if atom and found.is_vacancy:
                raise ValueError(f"{where}: site {site_id} is a vacancy")

        for species in self.species_style:
            if species not in atomic_numbers:
                raise ValueError(f"style.species: unknown chemical symbol {species!r}")
        for site_id in self.site_style:
            site(site_id, "style.sites")
        for name, ids in self.selections.items():
            for site_id in ids:
                site(site_id, f"selections.{name}")
        for key in (*self.bonds.manual, *self.bonds.hidden):
            site(key[0], "bonds")
            site(key[1], "bonds")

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
            if isinstance(orbital, Hydrogenic) and not (
                orbital.n >= 1 and 0 <= orbital.l < orbital.n and abs(orbital.m) <= orbital.l
            ):
                raise ValueError(
                    f"{where}: invalid quantum numbers {orbital.n, orbital.l, orbital.m}"
                )
            if isinstance(orbital, Hybrid):
                if orbital.hybrid not in HYBRIDS:
                    raise ValueError(f"{where}: hybrid must be one of {HYBRIDS}")
                if isinstance(orbital.direction, Towards):
                    site(orbital.direction.site, where)
            seen.add(orbital.id)
        for orbital_id in self.orbital_style:
            if orbital_id not in seen:
                raise ValueError(f"style.orbitals: no orbital {orbital_id!r}")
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


def _style_out(style: Style) -> dict:
    return _drop_none(
        {
            "color": list(style.color) if style.color is not None else None,
            "radius": style.radius,
            "visible": style.visible,
        }
    )


def _style_in(data: dict, where: str) -> Style:
    _check_keys(data, {"color", "radius", "visible"}, where)
    color = data.get("color")
    return Style(
        tuple(color) if color is not None else None, data.get("radius"), data.get("visible")
    )


def _orbital_out(orbital: Orbital) -> dict:
    if isinstance(orbital, Hydrogenic):
        return _drop_none(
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


def _orbital_style_out(style: OrbitalStyle) -> dict:
    colors = [list(c) for c in style.colors] if style.colors is not None else None
    return _drop_none({"isovalue": style.isovalue, "colors": colors, "visible": style.visible})


def _orbital_style_in(data: dict, where: str) -> OrbitalStyle:
    _check_keys(data, {"isovalue", "colors", "visible"}, where)
    colors = data.get("colors")
    return OrbitalStyle(
        data.get("isovalue"),
        tuple(tuple(c) for c in colors) if colors is not None else None,
        data.get("visible", True),
    )


def to_dict(config: SceneConfig, base_dir: Path) -> dict:
    """Plain YAML-ready data; the source path is written relative to ``base_dir``."""
    source = config.source
    try:
        path = source.path.relative_to(base_dir.resolve()).as_posix()
    except ValueError:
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
        "style": {
            "species": {k: _style_out(v) for k, v in config.species_style.items()},
            "sites": {k: _style_out(v) for k, v in config.site_style.items()},
            "orbitals": {k: _orbital_style_out(v) for k, v in config.orbital_style.items()},
        },
        "selections": {k: list(v) for k, v in config.selections.items()},
        "orbitals": [_orbital_out(o) for o in config.orbitals],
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

    style = data.get("style", {})
    _check_keys(style, {"species", "sites", "orbitals"}, "style")
    return SceneConfig(
        source=source,
        supercell=tuple(data.get("supercell", (1, 1, 1))),
        edits=tuple(edits),
        bonds=bonds,
        species_style={
            k: _style_in(v, f"style.species.{k}") for k, v in style.get("species", {}).items()
        },
        site_style={
            int(k): _style_in(v, f"style.sites.{k}") for k, v in style.get("sites", {}).items()
        },
        selections={k: tuple(v) for k, v in data.get("selections", {}).items()},
        orbitals=tuple(_orbital_in(o) for o in data.get("orbitals", [])),
        orbital_style={
            str(k): _orbital_style_in(v, f"style.orbitals.{k}")
            for k, v in style.get("orbitals", {}).items()
        },
    )


def save(config: SceneConfig, path: str | Path) -> None:
    config.validate()
    path = Path(path)
    text = yaml.safe_dump(to_dict(config, path.parent), sort_keys=False, allow_unicode=True)
    path.write_text(text, encoding="utf-8")


def load(path: str | Path) -> SceneConfig:
    path = Path(path)
    config = from_dict(yaml.safe_load(path.read_text(encoding="utf-8")), path.parent)
    config.validate()
    return config
