"""Layered display style (SPEC D23).

Layers, weakest first: package defaults, the user's global style file, the project (the
``style`` section of a scene config). Layer beats specificity: a project ``default`` entry
overrides a global entry for one element. Within a layer the category's ``default`` entry
applies first, then the specific entry, then (project only) the site's own entry. A field left
``None`` keeps the value from below.

Site overrides belong to the site, whatever occupies it: a colour or ``visible: false`` set on an
atom stays when the atom becomes a vacancy.
"""

from __future__ import annotations

import itertools
import math
import os
from dataclasses import dataclass, field, fields
from functools import cache
from importlib.resources import files
from pathlib import Path

import yaml
from ase.data import atomic_numbers

from physics_manim.core.structure import Bond, Site, Structure, pair_key

Rgb = tuple[float, float, float]

ATOM_SHAPES = ("sphere", "cube", "octahedron", "tetrahedron")
BOND_SHAPES = ("cylinder", "line")
PATTERNS = ("solid", "dashed", "dotted", "dashdot")  # bonds only
MODES = ("solid", "ghost", "wireframe")  # atoms and vacancies only
OUTLINES = ("none", *PATTERNS)  # atoms and vacancies only: a border facing the camera
AUTO = "auto"  # label: the element symbol, or V with the removed element for a vacancy
DEFAULT = "default"  # category-wide entry in species, vacancies, bonds, vacancy_bonds
ENDS = "ends"  # bond colour: each half takes the colour of its end, split in the middle
GRADIENT = "gradient"  # bond colour: smooth blend from one end colour to the other
GLOBAL_STYLE_ENV = "PHYSICS_MANIM_STYLE"
SCHEMA_VERSION = 1


@dataclass(frozen=True)
class Style:
    """Display fields; ``None`` keeps the value of the layer below.

    ``radius`` is in Å for every shape: an atom's display radius, half the thickness of a bond.
    A bond's ``color`` is an RGB triple, :data:`ENDS`, :data:`GRADIENT` or a tuple of two or more
    RGB stops spread evenly along the bond (see :meth:`StyleSheet.bond_paint` for direction).
    """

    color: Rgb | str | tuple[Rgb, ...] | None = None  # RGB channels in [0, 1]
    radius: float | None = None
    shape: str | None = None
    mode: str | None = None  # atoms and vacancies only
    opacity: float | None = None  # 0 transparent, 1 opaque
    visible: bool | None = None
    pattern: str | None = None  # bonds only
    outline: str | None = None  # atoms and vacancies only, one of OUTLINES
    label: str | None = None  # atoms and vacancies only: LaTeX, or AUTO

    def over(self, below: Style) -> Style:
        """This style on top of ``below``: set fields win."""
        values = {}
        for f in fields(Style):
            mine = getattr(self, f.name)
            values[f.name] = mine if mine is not None else getattr(below, f.name)
        return Style(**values)


@dataclass(frozen=True)
class OrbitalStyle:
    isovalue: float | None = None
    colors: tuple[Rgb, Rgb] | None = None  # (positive lobe, negative lobe)
    visible: bool = True
    opacity: float | None = None
    iso: Iso | None = None
    resolution: int | None = None
    smooth: bool | None = None

    def __post_init__(self) -> None:
        if self.isovalue is not None:
            _check_number(self.isovalue, "orbital isovalue", 0)
        if self.colors is not None:
            if len(self.colors) != 2:
                raise ValueError("orbital colors: give (positive lobe, negative lobe)")
            for color in self.colors:
                _check_rgb(color, "orbital colors")
        _check_bool(self.visible, "orbital visible")
        if self.opacity is not None:
            _check_number(self.opacity, "orbital opacity", 0, 1)
        if self.iso is not None and not isinstance(self.iso, Iso):
            raise ValueError("orbital iso must be Iso(mode, value)")
        if self.resolution is not None and (
            isinstance(self.resolution, bool)
            or not isinstance(self.resolution, int)
            or self.resolution < 2
        ):
            raise ValueError("orbital resolution must be an integer >= 2")
        if self.smooth is not None:
            _check_bool(self.smooth, "orbital smooth")


@dataclass(frozen=True)
class Iso:
    mode: str
    value: float

    def __post_init__(self) -> None:
        if self.mode not in ("enclosed", "fraction"):
            raise ValueError("iso mode must be enclosed or fraction")
        _check_number(self.value, "iso value", 0, 1)
        if not 0 < self.value < 1:
            raise ValueError("iso value must be in (0, 1)")


@dataclass(frozen=True)
class OrbitalDrawing:
    """Effective sampling and appearance; absolute isovalue takes precedence over iso."""

    isovalue: float | None
    iso: Iso | None
    opacity: float
    resolution: int | None
    step: float | None  # Å; legacy spacing instead of points per axis
    smooth: bool


def orbital_drawing(kind: str, style: OrbitalStyle | None = None) -> OrbitalDrawing:
    """Preset defaults: enclosed 0.9, opacity .75, 48 points/axis, smooth.

    Older kinds retain absolute .1, opacity .55 and spacing .12 Å. Explicit iso replaces
    that legacy threshold; explicit isovalue always wins, even when iso is also stored.
    """
    style = style if style is not None else OrbitalStyle()
    preset = kind == "preset"
    iso = style.iso if style.iso is not None else Iso("enclosed", 0.9) if preset else None
    level = style.isovalue if style.isovalue is not None else None if iso is not None else 0.1
    resolution = style.resolution if style.resolution is not None else 48 if preset else None
    return OrbitalDrawing(
        level,
        iso if level is None else None,
        style.opacity if style.opacity is not None else 0.75 if preset else 0.55,
        resolution,
        None if resolution is not None else 0.12,
        style.smooth if style.smooth is not None else True,
    )


def _check_rgb(value, path: str) -> None:
    if not (
        isinstance(value, tuple)
        and len(value) == 3
        and all(isinstance(c, int | float) and not isinstance(c, bool) for c in value)
        and all(math.isfinite(c) and 0 <= c <= 1 for c in value)
    ):
        raise ValueError(f"{path}: {value!r} is not an RGB triple in [0, 1]")


def _check_number(value, path: str, low: float, high: float = math.inf) -> None:
    if (
        isinstance(value, bool)
        or not isinstance(value, int | float)
        or not math.isfinite(value)
        or not low <= value <= high
    ):
        raise ValueError(f"{path}: {value!r} is not a finite number in [{low}, {high}]")


def _check_bool(value, path: str) -> None:
    if not isinstance(value, bool):
        raise ValueError(f"{path}: {value!r} is not true or false")  # noqa: TRY004 - config error


def _is_stops(color) -> bool:
    return isinstance(color, tuple) and len(color) > 0 and isinstance(color[0], tuple)


def _check_style(style: Style, path: str, bond: bool) -> None:
    shapes = BOND_SHAPES if bond else ATOM_SHAPES
    if bond and _is_stops(style.color):
        if len(style.color) < 2:
            raise ValueError(f"{path}.color: a gradient needs at least two RGB stops")
        for stop in style.color:
            _check_rgb(stop, f"{path}.color")
    elif style.color is not None and not (bond and style.color in (ENDS, GRADIENT)):
        _check_rgb(style.color, f"{path}.color")
    if style.pattern is not None and (not bond or style.pattern not in PATTERNS):
        allowed = f"one of {PATTERNS}" if bond else "atoms and vacancies take no pattern"
        raise ValueError(f"{path}.pattern: {style.pattern!r} is not allowed ({allowed})")
    if style.outline is not None and (bond or style.outline not in OUTLINES):
        allowed = "bonds take no outline" if bond else f"one of {OUTLINES}"
        raise ValueError(f"{path}.outline: {style.outline!r} is not allowed ({allowed})")
    if style.label is not None and (bond or not isinstance(style.label, str)):
        allowed = "bonds take no label" if bond else "a LaTeX string or 'auto'"
        raise ValueError(f"{path}.label: {style.label!r} is not allowed ({allowed})")
    if style.radius is not None:
        _check_number(style.radius, f"{path}.radius", 0)
    if style.shape is not None and style.shape not in shapes:
        raise ValueError(f"{path}.shape: {style.shape!r} is not one of {shapes}")
    if style.mode is not None and (bond or style.mode not in MODES):
        allowed = "bonds take no mode" if bond else f"one of {MODES}"
        raise ValueError(f"{path}.mode: {style.mode!r} is not allowed ({allowed})")
    if style.opacity is not None:
        _check_number(style.opacity, f"{path}.opacity", 0, 1)
    if style.visible is not None:
        _check_bool(style.visible, f"{path}.visible")


@dataclass(frozen=True)
class StyleLayer:
    """One layer of overrides, validated on construction.

    ``species``, ``vacancies`` and ``vacancy_bonds`` are keyed by element symbol (for vacancies
    the removed element, for vacancy bonds the atom's element), ``bonds`` by a sorted pair such
    as ``"C-N"``; each of these four also takes a ``"default"`` entry. ``sites`` (site ID) and
    ``orbitals`` (orbital ID) take exact IDs only and exist only in a project layer.
    """

    species: dict[str, Style] = field(default_factory=dict)
    vacancies: dict[str, Style] = field(default_factory=dict)
    bonds: dict[str, Style] = field(default_factory=dict)
    vacancy_bonds: dict[str, Style] = field(default_factory=dict)
    sites: dict[int, Style] = field(default_factory=dict)
    orbitals: dict[str, OrbitalStyle] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.validate()

    def validate(self, where: str = "style") -> None:
        def element(key: str, path: str, allow_default: bool = True) -> None:
            if not (key in atomic_numbers or (allow_default and key == DEFAULT)):
                raise ValueError(f"{path}: unknown chemical symbol {key!r}")

        for name in ("species", "vacancies", "vacancy_bonds"):
            for key, style in getattr(self, name).items():
                element(key, f"{where}.{name}")
                _check_style(style, f"{where}.{name}.{key}", bond=name == "vacancy_bonds")
        for key, style in self.bonds.items():
            if key != DEFAULT:
                parts = key.split("-")
                if len(parts) != 2 or pair_key(*parts) != key:
                    raise ValueError(f"{where}.bonds: {key!r} is not a sorted pair like 'C-N'")
                for part in parts:
                    element(part, f"{where}.bonds", allow_default=False)
            _check_style(style, f"{where}.bonds.{key}", bond=True)
        for key, style in self.sites.items():
            _check_style(style, f"{where}.sites.{key}", bond=False)
        for key, style in self.orbitals.items():
            path = f"{where}.orbitals.{key}"
            if style.isovalue is not None:
                _check_number(style.isovalue, f"{path}.isovalue", 0)
            if style.colors is not None:
                if len(style.colors) != 2:
                    raise ValueError(f"{path}.colors: give (positive lobe, negative lobe)")
                for color in style.colors:
                    _check_rgb(color, f"{path}.colors")
            _check_bool(style.visible, f"{path}.visible")


_TABLES = ("species", "vacancies", "bonds", "vacancy_bonds", "sites", "orbitals")


@dataclass(frozen=True)
class StyleSheet:
    """Layers, weakest first; resolves the final style of a site or a bond."""

    layers: tuple[StyleLayer, ...]

    def __post_init__(self) -> None:
        # The sheet reads its layers as they are now: copies of their tables (a layer's dicts
        # could still be changed in place), so every style it gives agrees with every other
        # and each is resolved once.
        tables = tuple(
            {name: dict(getattr(layer, name)) for name in _TABLES} for layer in self.layers
        )
        object.__setattr__(self, "_tables", tables)
        object.__setattr__(self, "_picked", {})

    def _pick(self, category: str, key: str | None, *more: tuple[str, str | None]) -> Style:
        """Walk the layers weakest first; in each, every ``(category, key)`` in order, its
        ``default`` entry before the specific one. Layer beats category and specificity."""
        memo = (category, key, more)
        picked = self._picked.get(memo)
        if picked is None:
            picked = Style()
            for tables in self._tables:
                for name, entry in ((category, key), *more):
                    table = tables[name]
                    for k in (DEFAULT, entry):
                        if k in table:
                            picked = table[k].over(picked)
            self._picked[memo] = picked
        return picked

    def site(self, site: Site) -> Style:
        """Final site style. A vacancy starts from its removed element's style (so it keeps that
        element's colour and size) with the ``vacancies`` category on top."""
        if site.is_vacancy:
            result = self._pick("species", site.source_species, ("vacancies", site.source_species))
        else:
            result = self._pick("species", site.species)
        for tables in self._tables:
            if site.id in tables["sites"]:
                result = tables["sites"][site.id].over(result)
        return result

    def bond(self, structure: Structure, bond: Bond) -> Style:
        """Final bond style; a bond is visible only when both end sites are visible."""
        a, b = structure.site(bond.a), structure.site(bond.b)
        if a.is_vacancy or b.is_vacancy:
            atom = b if a.is_vacancy else a
            result = self._pick("vacancy_bonds", atom.species)
        else:
            result = self._pick("bonds", pair_key(a.species, b.species))
        ends_visible = self.site(a).visible is not False and self.site(b).visible is not False
        if not ends_visible:
            result = Style(visible=False).over(result)
        return result

    def bond_paint(self, structure: Structure, bond: Bond) -> tuple[tuple[float, Rgb], ...]:
        """Colour stops ``(t, rgb)`` along the bond, ``t = 0`` at ``bond.a``, ``t = 1`` at ``bond.b``.

        ``t`` runs over the whole bond, also when ``b`` is a periodic image. Between stops RGB is
        interpolated linearly (:func:`paint_at`); a repeated ``t`` is a colour jump. Opacity is
        the bond's own, never taken from its ends. End colours come from the final styles of both
        end sites (vacancies too). Explicit stops run from the atom to the vacancy on a vacancy
        bond, otherwise from the element first in the pair key (``C`` in ``C-N``), and from the
        lower site ID between equal elements, so a bond's paint does not depend on which end it
        lists first.
        """
        color = self.bond(structure, bond).color
        a, b = structure.site(bond.a), structure.site(bond.b)
        start, end = self.site(a).color, self.site(b).color
        if color == ENDS:
            return ((0.0, start), (0.5, start), (0.5, end), (1.0, end))
        if color == GRADIENT:
            return ((0.0, start), (1.0, end))
        if _is_stops(color):
            if a.is_vacancy:
                flip = True
            elif b.is_vacancy:
                flip = False
            elif a.species != b.species:
                flip = a.species > b.species
            else:
                flip = a.id > b.id
            if flip:
                color = tuple(reversed(color))
            last = len(color) - 1
            return tuple((i / last, stop) for i, stop in enumerate(color))
        return ((0.0, color), (1.0, color))

    def label_tex(self, site: Site) -> str | None:
        """LaTeX of the site's label, with ``auto`` expanded; ``None`` for no label."""
        label = self.site(site).label
        if label != AUTO:
            return label
        if site.is_vacancy:
            return rf"V_{{\mathrm{{{site.source_species}}}}}" if site.source_species else "V"
        return rf"\mathrm{{{site.species}}}"

    def orbital(self, orbital_id: str) -> OrbitalStyle:
        for tables in reversed(self._tables):
            if orbital_id in tables["orbitals"]:
                return tables["orbitals"][orbital_id]
        return OrbitalStyle()


def paint_at(stops: tuple[tuple[float, Rgb], ...], t: float) -> Rgb:
    """Colour at ``t`` in [0, 1]; at a jump (repeated ``t``) the colour after the jump."""
    for (t0, c0), (t1, c1) in itertools.pairwise(stops):
        if t0 <= t < t1:
            w = (t - t0) / (t1 - t0)
            return tuple(a + (b - a) * w for a, b in zip(c0, c1, strict=True))
    return stops[-1][1]


# Pattern geometry along a bond, in Å (SPEC D23). A dot is a ball as wide as the bond.
DASH = 0.30
GAP = 0.20
DOT_GAP = 0.12


def pattern_segments(pattern: str, length: float, radius: float) -> list[tuple[float, float, str]]:
    """Drawn pieces ``(t0, t1, kind)`` of a bond of ``length`` Å and half-thickness ``radius`` Å.

    The pattern is centred on the bond midpoint so both ends look alike, and a bond too short
    for one period is drawn whole: a pattern never makes a bond disappear. Dots are pieces of
    length ``2 * radius``; ``kind`` is ``"dash"`` or ``"dot"``.
    """
    if pattern == "solid" or length <= 0:
        return [(0.0, 1.0, "dash")]
    dot = 2 * radius
    pieces = {
        "dashed": [(DASH, GAP, "dash")],
        "dotted": [(dot, DOT_GAP, "dot")],
        "dashdot": [(DASH, GAP, "dash"), (dot, GAP, "dot")],
    }[pattern]
    period = sum(on + off for on, off, _ in pieces)
    if length < period:
        return [(0.0, 1.0, "dash")]
    count = int((length + pieces[-1][1]) // period)
    used = count * period - pieces[-1][1]
    position = (length - used) / 2
    segments = []
    for _ in range(count):
        for on, off, kind in pieces:
            segments.append((position / length, (position + on) / length, kind))
            position += on + off
    return segments


# --- YAML ------------------------------------------------------------------------------------

_STYLE_KEYS = {f.name for f in fields(Style)}
_CATEGORIES = ("species", "vacancies", "bonds", "vacancy_bonds")


def _check_keys(mapping: dict, allowed: set[str], where: str) -> None:
    unknown = set(mapping) - allowed
    if unknown:
        raise ValueError(f"{where}: unknown keys {sorted(unknown)}")


def _style_out(style: Style) -> dict:
    out = {f.name: getattr(style, f.name) for f in fields(Style)}
    if _is_stops(style.color):
        out["color"] = [list(stop) for stop in style.color]
    elif isinstance(style.color, tuple):
        out["color"] = list(style.color)
    return {key: value for key, value in out.items() if value is not None}


def _style_in(data: dict, where: str) -> Style:
    _check_keys(data, _STYLE_KEYS, where)
    color = data.get("color")
    if isinstance(color, list):
        color = tuple(tuple(c) if isinstance(c, list) else c for c in color)
    return Style(**{**data, "color": color})


def _orbital_style_out(style: OrbitalStyle) -> dict:
    out = {f.name: getattr(style, f.name) for f in fields(OrbitalStyle)}
    if style.iso is not None:
        out["iso"] = {"mode": style.iso.mode, "value": style.iso.value}
    if style.colors is not None:
        out["colors"] = [list(c) for c in style.colors]
    return {key: value for key, value in out.items() if value is not None}


def _orbital_style_in(data: dict, where: str) -> OrbitalStyle:
    _check_keys(data, {f.name for f in fields(OrbitalStyle)}, where)
    colors = data.get("colors")
    iso = data.get("iso")
    if iso is not None:
        _check_keys(iso, {"mode", "value"}, f"{where}.iso")
    try:
        return OrbitalStyle(
            data.get("isovalue"),
            tuple(tuple(c) for c in colors) if colors is not None else None,
            data.get("visible", True),
            data.get("opacity"),
            Iso(**iso) if iso is not None else None,
            data.get("resolution"),
            data.get("smooth"),
        )
    except ValueError as error:
        raise ValueError(str(error).replace("orbital ", f"{where}.")) from None


def layer_to_dict(layer: StyleLayer) -> dict:
    out = {
        name: {key: _style_out(style) for key, style in getattr(layer, name).items()}
        for name in (*_CATEGORIES, "sites")
    }
    out["orbitals"] = {key: _orbital_style_out(s) for key, s in layer.orbitals.items()}
    return {name: table for name, table in out.items() if table}


def layer_from_dict(data: dict | None, where: str = "style", project: bool = True) -> StyleLayer:
    data = data or {}
    allowed = {*_CATEGORIES, "sites", "orbitals"} if project else set(_CATEGORIES)
    _check_keys(data, allowed, where)
    tables = {
        name: {str(k): _style_in(v, f"{where}.{name}.{k}") for k, v in data.get(name, {}).items()}
        for name in _CATEGORIES
    }
    try:
        return StyleLayer(
            **tables,
            sites={
                int(k): _style_in(v, f"{where}.sites.{k}") for k, v in data.get("sites", {}).items()
            },
            orbitals={
                str(k): _orbital_style_in(v, f"{where}.orbitals.{k}")
                for k, v in data.get("orbitals", {}).items()
            },
        )
    except ValueError as error:
        raise ValueError(f"{where}: {error}") from None


def _read_style_file(text: str, where: str) -> StyleLayer:
    data = yaml.safe_load(text) or {}
    _check_keys(data, {"schema_version", "style"}, where)
    if data.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"{where}: unsupported schema_version {data.get('schema_version')!r}")
    return layer_from_dict(data.get("style"), f"{where}: style", project=False)


@cache
def package_layer() -> StyleLayer:
    text = files("physics_manim.core").joinpath("data/style.yaml").read_text("utf-8")
    return _read_style_file(text, "package style")


def global_style_path() -> tuple[Path, bool]:
    """The global style file and whether it was named explicitly.

    ``$PHYSICS_MANIM_STYLE`` if set; otherwise ``$XDG_CONFIG_HOME/physics-manim/style.yaml`` with
    ``XDG_CONFIG_HOME`` defaulting to ``~/.config`` — the same rule on every system.
    """
    explicit = os.environ.get(GLOBAL_STYLE_ENV)
    if explicit:
        return Path(explicit).expanduser(), True
    config_home = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(config_home).expanduser() / "physics-manim" / "style.yaml", False


def global_layer() -> StyleLayer:
    """The user's global style; empty when the default file does not exist.

    A file named by ``$PHYSICS_MANIM_STYLE`` must exist.
    """
    path, explicit = global_style_path()
    if not path.is_file():
        if explicit:
            raise FileNotFoundError(f"{GLOBAL_STYLE_ENV} names {path}, which does not exist")
        return StyleLayer()
    return _read_style_file(path.read_text(encoding="utf-8"), str(path))
