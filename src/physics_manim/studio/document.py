"""The edited scene config and its history; no GUI, no rendering (SPEC D15).

Every edit is a function from one :class:`SceneConfig` to the next. The document keeps the
configs in a list, so undo and redo are moves along it (a stack of states, as in
Defect-Studio's ``UndoStack``). A continuous edit (dragging a slider or a colour) is shown with
:meth:`Document.show` and becomes one undo step with :meth:`Document.commit`.
"""

from __future__ import annotations

import itertools
from dataclasses import replace
from pathlib import Path

import numpy as np

from physics_manim.core import config as configs
from physics_manim.core.config import Combination, SceneConfig, Source, Substitution, Vacancy
from physics_manim.core.structure import BondKey, canonical_bond_key, pair_key
from physics_manim.core.style import Style, StyleLayer
from physics_manim.core.volumes import MOVING, HideVolume

STYLE_TABLES = ("species", "vacancies", "bonds", "vacancy_bonds", "sites")


class Document:
    """A scene config with undo history and the file it is saved to."""

    def __init__(self, config: SceneConfig, path: Path | None = None):
        config.validate()
        self.history = [config]
        self.index = 0
        self.saved = 0  # history index written to ``path``; None after the saved one is dropped
        self.path = path
        self.preview: SceneConfig | None = None

    @classmethod
    def open(cls, path: str | Path, format: str | None = None, frame: int | None = None):
        """A new document for any structure file ASE reads (POSCAR, CIF, XYZ, ...)."""
        document = cls(SceneConfig(Source.from_file(path, format, frame)))
        document.saved = None
        return document

    @classmethod
    def load(cls, path: str | Path) -> Document:
        """A document for a saved scene config (YAML)."""
        return cls(configs.load(path), Path(path))

    @property
    def config(self) -> SceneConfig:
        """What is shown: the preview while a continuous edit runs, else the current state."""
        return self.preview if self.preview is not None else self.history[self.index]

    @property
    def dirty(self) -> bool:
        return self.saved != self.index or self.preview is not None

    def apply(self, config: SceneConfig) -> None:
        """Make ``config`` the next state; drops the redo branch."""
        config.validate()
        self.preview = None
        if config == self.history[self.index]:
            return
        del self.history[self.index + 1 :]
        if self.saved is not None and self.saved > self.index:
            self.saved = None
        self.history.append(config)
        self.index += 1

    def show(self, config: SceneConfig) -> None:
        """Show ``config`` without a history step (a slider being dragged)."""
        config.validate()
        self.preview = None if config == self.history[self.index] else config

    def commit(self) -> None:
        """Turn the shown preview into one history step."""
        if self.preview is not None:
            self.apply(self.preview)

    def undo(self) -> bool:
        self.preview = None
        if self.index == 0:
            return False
        self.index -= 1
        return True

    def redo(self) -> bool:
        self.preview = None
        if self.index + 1 >= len(self.history):
            return False
        self.index += 1
        return True

    def save(self, path: str | Path | None = None) -> None:
        self.commit()
        path = Path(path) if path is not None else self.path
        if path is None:
            raise ValueError("no file to save to")
        configs.save(self.config, path)
        self.path, self.saved = path, self.index


# --- edits: SceneConfig -> SceneConfig -----------------------------------------------------


def _atoms(config: SceneConfig, ids) -> list[int]:
    structure = config.structure()
    chosen = [i for i in ids if not structure.site(i).is_vacancy]
    if not chosen:
        raise ValueError("select at least one atom (not a vacancy)")
    return chosen


def make_vacancies(config: SceneConfig, ids) -> SceneConfig:
    """Remove the atoms on ``ids`` (vacancies among them are left as they are)."""
    edits = tuple(Vacancy(i) for i in _atoms(config, ids))
    return replace(config, edits=config.edits + edits)


def substitute(config: SceneConfig, ids, species: str) -> SceneConfig:
    """Put ``species`` on the atoms ``ids`` (vacancies among them are left as they are)."""
    edits = tuple(Substitution(i, species) for i in _atoms(config, ids))
    return replace(config, edits=config.edits + edits)


def restore(config: SceneConfig, ids) -> SceneConfig:
    """Drop every edit of the sites ``ids``: they hold their original atoms again."""
    ids = set(ids)
    return replace(config, edits=tuple(e for e in config.edits if e.site not in ids))


def _styled(layer: StyleLayer, table: str, key, **fields) -> StyleLayer:
    """``layer`` with ``fields`` set on one entry; a field set to None goes back to the layer
    below, and an entry left with no fields is removed."""
    entries = dict(getattr(layer, table))
    entry = replace(entries.get(key, Style()), **fields)
    if entry == Style():
        entries.pop(key, None)
    else:
        entries[key] = entry
    return replace(layer, **{table: entries})


def set_style(config: SceneConfig, table: str, keys, **fields) -> SceneConfig:
    """Set style ``fields`` (colour, radius, visible, ...) in the project layer for each key of
    ``table``: site IDs for ``"sites"``, element symbols or ``"C-N"`` pairs for the others."""
    if table not in STYLE_TABLES:
        raise ValueError(f"style table must be one of {STYLE_TABLES}")
    layer = config.style
    for key in keys:
        layer = _styled(layer, table, key, **fields)
    return replace(config, style=layer)


def set_visible(config: SceneConfig, ids, visible: bool) -> SceneConfig:
    """Show or hide sites. The site override is dropped first and set only where the layers
    below disagree, so showing a site again leaves no ``visible: true`` behind."""
    ids = list(ids)
    structure = config.structure()
    config = set_style(config, "sites", ids, visible=None)
    sheet = config.style_sheet()
    differ = [i for i in ids if (sheet.site(structure.site(i)).visible is not False) != visible]
    return set_style(config, "sites", differ, visible=visible)


def set_bond_scale(config: SceneConfig, scale: float, pair: str | None = None) -> SceneConfig:
    """Bond cutoff scale, for all pairs or for one ``"C-N"`` pair (None drops the override)."""
    rules = config.bonds
    if pair is None:
        return replace(config, bonds=replace(rules, scale=scale))
    pair = pair_key(*pair.split("-"))
    scales = dict(rules.pair_scale)
    if scale is None:
        scales.pop(pair, None)
    else:
        scales[pair] = scale
    return replace(config, bonds=replace(rules, pair_scale=scales))


def bonds_within(config: SceneConfig, ids) -> list[BondKey]:
    """Keys of the bonds the rules give between sites ``ids`` (vacancy bonds too), whether
    drawn or not (a hidden end or a hidden bond style does not remove them)."""
    ids = set(ids)
    structure = config.structure()
    found = structure.bonds(config.bonds) + structure.vacancy_bonds(config.bonds)
    return [b.key for b in found if b.a in ids and b.b in ids]


def hide_bonds(config: SceneConfig, keys) -> SceneConfig:
    """Hide bonds ``(a, b, shift)``; a manual one is removed. Keys match in either direction."""
    keys = {canonical_bond_key(*k) for k in keys}
    rules = config.bonds
    manual = tuple(k for k in rules.manual if canonical_bond_key(*k) not in keys)
    already = {canonical_bond_key(*k) for k in rules.hidden}
    hidden = rules.hidden + tuple(sorted(keys - already))
    return replace(config, bonds=replace(rules, manual=manual, hidden=hidden))


def show_bonds(config: SceneConfig, ids) -> SceneConfig:
    """Un-hide the hidden bonds between sites ``ids``."""
    ids = set(ids)
    rules = config.bonds
    hidden = tuple(k for k in rules.hidden if not (k[0] in ids and k[1] in ids))
    return replace(config, bonds=replace(rules, hidden=hidden))


def add_bond(config: SceneConfig, a: int, b: int) -> SceneConfig:
    """A manual bond between sites ``a`` and ``b`` in the same cell."""
    key = canonical_bond_key(a, b, (0, 0, 0))
    rules = config.bonds
    hidden = tuple(k for k in rules.hidden if canonical_bond_key(*k) != key)
    known = {canonical_bond_key(*k) for k in rules.manual}
    manual = rules.manual if key in known else rules.manual + (key,)
    return replace(config, bonds=replace(rules, manual=manual, hidden=hidden))


def _refers_to_sites(config: SceneConfig) -> bool:
    rules = config.bonds
    return (
        any((config.edits, config.style.sites, config.selections, rules.manual, rules.hidden))
        or any(not isinstance(o, Combination) for o in config.orbitals)
        or any(volume.anchor for volume in config.hide_volumes)
    )


def set_source(config: SceneConfig, format: str | None, frame: int | None) -> SceneConfig:
    """Read the same file with another ASE format or frame. Site IDs are atom indices of the
    frame read, so when the config refers to sites, the new frame must hold the same elements
    under the same IDs."""
    new = replace(config, source=Source.from_file(config.source.path, format or None, frame))
    before = {s.id: s.species for s in config.base().sites}
    if _refers_to_sites(config) and {s.id: s.species for s in new.base().sites} != before:
        raise ValueError(
            "that frame has other atoms under the IDs this config refers to "
            "(edits, site styles, bonds, selections, volume anchors); start a new config from it instead"
        )
    return new


# --- hide volumes (SPEC D24) ------------------------------------------------------------------


def _volume_index(config: SceneConfig, name: str) -> int:
    for i, volume in enumerate(config.hide_volumes):
        if volume.name == name:
            return i
    raise ValueError(f"no hide volume {name!r}")


def add_volume(config: SceneConfig, kind: str, ids=()) -> SceneConfig:
    """A new hide volume: anchored on sites ``ids`` (or at the structure's centre), as large as
    Defect-Studio makes it (4 Å, or the sites' spread from their centre + 1 Å)."""
    structure = config.structure()
    ids = [i for i in ids]
    points = np.array([structure.site(i).position for i in ids], dtype=float).reshape(-1, 3)
    centre = points.mean(axis=0) if len(points) else structure.centre()
    reach = float(np.linalg.norm(points - centre, axis=1).max()) + 1.0 if len(points) else 0.0
    size = max(4.0, reach)
    taken = {v.name for v in config.hide_volumes}
    name = next(f"{kind} {n}" for n in itertools.count(1) if f"{kind} {n}" not in taken)
    sizes = {
        "sphere": {"radius": size},
        "box": {"half_sides": (size, size, size)},
        "cylinder": {"radius": size, "half_height": size},
    }[kind]
    place = {"anchor": tuple(ids)} if ids else {"center": tuple(float(x) for x in centre)}
    volume = HideVolume(name, kind, **place, **sizes)
    return replace(config, hide_volumes=config.hide_volumes + (volume,))


def set_volume(config: SceneConfig, name: str, **fields) -> SceneConfig:
    """Change fields of the hide volume ``name`` (sizes, centre, rotation, invert, active)."""
    volumes = list(config.hide_volumes)
    i = _volume_index(config, name)
    volumes[i] = replace(volumes[i], **fields)
    return replace(config, hide_volumes=tuple(volumes))


def remove_volume(config: SceneConfig, name: str) -> SceneConfig:
    i = _volume_index(config, name)
    return replace(config, hide_volumes=config.hide_volumes[:i] + config.hide_volumes[i + 1 :])


def set_volume_start(config: SceneConfig, name: str) -> SceneConfig:
    """Keep the volume's current centre, rotation and sizes as the values its animation starts
    from; the volume is then edited to where the animation ends."""
    volume = config.hide_volumes[_volume_index(config, name)]
    moving = [m for m in MOVING if getattr(volume, m) is not None]
    if volume.anchor:
        moving.remove("center")
    start = {m: getattr(volume, m) for m in moving}
    return set_volume(config, name, start=start)


def clear_volume_start(config: SceneConfig, name: str) -> SceneConfig:
    return set_volume(config, name, start=None)


def place_volume(config: SceneConfig, name: str, point) -> SceneConfig:
    """Put the centre of the hide volume ``name`` at ``point`` (Cartesian, Å): written in the
    volume's own frame (fractions of the cell for ``fractional``). An anchored volume follows
    its sites and cannot be placed (anchor it elsewhere, or centre it, instead)."""
    volume = config.hide_volumes[_volume_index(config, name)]
    if volume.anchor:
        raise ValueError(f"hide volume {name!r} follows its anchor sites; centre it instead")
    point = np.asarray(point, dtype=float)
    if volume.frame == "fractional":
        point = point @ np.linalg.inv(volume._space(config.structure()))
    return set_volume(config, name, center=tuple(round(float(x), 6) for x in point))


def centre_volume(config: SceneConfig, name: str, ids) -> SceneConfig:
    """Centre the hide volume ``name`` on the mean position of sites ``ids`` once (the volume
    stays there when the sites change; an anchor is dropped)."""
    structure = config.structure()
    ids = list(ids)
    if not ids:
        raise ValueError("select the sites to centre the volume on")
    point = np.mean([structure.site(i).position for i in ids], axis=0)
    volume = config.hide_volumes[_volume_index(config, name)]
    if volume.anchor:
        config = set_volume(config, name, anchor=())
    return place_volume(config, name, point)


def anchor_volume(config: SceneConfig, name: str, ids) -> SceneConfig:
    """Anchor the hide volume ``name`` on sites ``ids``: its centre is their mean position from
    now on (an ``angstrom`` volume only; a start centre is dropped, the anchor decides)."""
    ids = tuple(sorted(ids))
    if not ids:
        raise ValueError("select the sites to anchor the volume on")
    volume = config.hide_volumes[_volume_index(config, name)]
    if volume.frame != "angstrom":
        raise ValueError(f"hide volume {name!r} is in cell fractions; only Å volumes anchor")
    start = {k: v for k, v in (volume.start or {}).items() if k != "center"} or None
    return set_volume(config, name, anchor=ids, center=(0.0, 0.0, 0.0), start=start)
