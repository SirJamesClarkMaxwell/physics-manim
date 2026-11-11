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
from ase.geometry import find_mic

from physics_manim.core import config as configs
from physics_manim.core.axes import LocalAxes, crystal_axes, from_rows, make_axes
from physics_manim.core.config import (
    BondOrbital,
    Combination,
    Hybrid,
    Hydrogenic,
    Move,
    SceneConfig,
    Source,
    Substitution,
    Towards,
    Vacancy,
)
from physics_manim.core.quantum_chem import AtomicOrbital, hybrid_directions, z_eff
from physics_manim.core.structure import BondKey, canonical_bond_key, pair_key
from physics_manim.core.style import OrbitalStyle, Style, StyleLayer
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
    """Restore original occupancy, keeping position edits (D29)."""
    ids = set(ids)
    return replace(
        config, edits=tuple(e for e in config.edits if e.site not in ids or isinstance(e, Move))
    )


def move_sites(config: SceneConfig, positions) -> SceneConfig:
    """Set absolute positions in Å, replacing previous moves for those site IDs."""
    for site_id in positions:
        config.structure().site(site_id)
    edits = tuple(e for e in config.edits if not isinstance(e, Move) or e.site not in positions)
    return replace(config, edits=edits + tuple(Move(i, p) for i, p in positions.items()))


def reset_positions(config: SceneConfig, ids) -> SceneConfig:
    """Drop only moves, leaving vacancies and substitutions in place."""
    ids = set(ids)
    return replace(
        config, edits=tuple(e for e in config.edits if not (isinstance(e, Move) and e.site in ids))
    )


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
        or bool(config.measurements)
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


# --- local axes (SPEC D26) --------------------------------------------------------------------


def _axes_index(config: SceneConfig, name: str) -> int:
    for i, axes in enumerate(config.axes):
        if axes.name == name:
            return i
    raise ValueError(f"no axes {name!r}")


def _centroid(config: SceneConfig, ids) -> np.ndarray:
    ids = list(ids)
    if not ids:
        raise ValueError("select at least one site")
    structure = config.structure()
    return np.mean([structure.site(i).position for i in ids], axis=0)


def add_axes(config: SceneConfig, how: str = "global", ids=(), point=None) -> SceneConfig:
    """New local axes, as Defect-Studio's Add > Defect axes menu makes them:
    ``"global"`` — global orientation at ``point`` (or the selection's centre, or the
    structure's); ``"vacancy"`` — origin on the vacancy nearest the selection, z toward the
    selection's centre (NV⁻: select N); ``"pair"`` — origin on the first of two sites, z toward
    the second (``ids`` in that order); ``"point"`` — z from ``point`` toward the selection;
    ``"orbital"`` — the first orbital ID in ``ids``, with its own origin and axes."""
    ids = list(ids)
    structure = config.structure()
    taken = {a.name for a in config.axes}
    names = itertools.chain(["axes"], (f"axes {k}" for k in itertools.count(2)))
    name = next(n for n in names if n not in taken)
    if how == "global":
        if point is None:
            point = _centroid(config, ids) if ids else structure.centre()
        axes = LocalAxes(name, tuple(float(x) for x in point))
    elif how == "vacancy":
        centre = _centroid(config, ids)
        vacancies = [s for s in structure.sites if s.is_vacancy]
        if not vacancies:
            raise ValueError("the structure has no vacancy")
        nearest = min(vacancies, key=lambda s: np.linalg.norm(np.subtract(s.position, centre)))
        axes = make_axes(name, nearest.position, centre)
    elif how == "pair":
        if len(ids) != 2:
            raise ValueError("select exactly two sites")
        axes = make_axes(name, structure.site(ids[0]).position, structure.site(ids[1]).position)
    elif how == "point":
        axes = make_axes(name, point, _centroid(config, ids))
    elif how == "orbital":
        axes = orbital_axes(config, ids[0], name)
    else:
        raise ValueError(f"unknown way to add axes: {how!r}")
    return replace(config, axes=config.axes + (axes,))


def orbital_axes(config: SceneConfig, orbital_id: str, name: str) -> LocalAxes:
    """The selected object's own frame, as in DS (single-centre presets only)."""
    from scipy.spatial.transform import Rotation

    from physics_manim.core.config import PresetOrbital

    record = next(o for o in config.orbitals if o.id == orbital_id)
    if not isinstance(record, PresetOrbital) or len(record.centers) != 1:
        raise ValueError("select an orbital with its own axes")
    origin = record.centers[0].resolve_position(config.structure())
    return from_rows(
        name, origin, Rotation.from_euler("xyz", record.rotation, degrees=True).as_matrix().T
    )


def set_axes(config: SceneConfig, name: str, axes: LocalAxes) -> SceneConfig:
    """Replace the axes ``name`` (the name stays)."""
    found = list(config.axes)
    found[_axes_index(config, name)] = replace(axes, name=name)
    return replace(config, axes=tuple(found))


def remove_axes(config: SceneConfig, name: str) -> SceneConfig:
    i = _axes_index(config, name)
    return replace(config, axes=config.axes[:i] + config.axes[i + 1 :])


def aim_axes(config: SceneConfig, name: str, axis: str, ids) -> SceneConfig:
    """Defect-Studio's "z (or x) toward the selection": the origin stays, the axis turns to the
    selection's centre, the other one is kept as near as it can be."""
    axes = config.axes[_axes_index(config, name)]
    origin, target = np.array(axes.origin), _centroid(config, ids)
    if axis == "z":
        aimed = make_axes(name, origin, target, origin + np.array(axes.x))
    else:
        aimed = make_axes(name, origin, origin + np.array(axes.z), target)
    return set_axes(config, name, aimed)


def orient_axes(config: SceneConfig, name: str, how: str) -> SceneConfig:
    """``"global"``: the global orientation; ``"crystal"``: z along c, x toward a; ``"flip"``:
    z and x reversed (Defect-Studio's "flip z", which keeps the triad right-handed)."""
    axes = config.axes[_axes_index(config, name)]
    origin = np.array(axes.origin)
    if how == "global":
        turned = LocalAxes(name, axes.origin)
    elif how == "crystal":
        a, _, c = crystal_axes(config.structure())
        if np.linalg.norm(c) < 1e-9 or np.linalg.norm(a) < 1e-9:
            raise ValueError("the cell has no a or no c vector")
        turned = make_axes(name, origin, origin + c, origin + a)
    elif how == "flip":
        turned = from_rows(name, axes.origin, [-np.array(axes.x), axes.y, -np.array(axes.z)])
    else:
        raise ValueError(f"unknown orientation {how!r}")
    return set_axes(config, name, turned)


# --- orbitals (F2a; records of SPEC D17 in the config) --------------------------------------------

ORBITAL_LETTERS = "spdfgh"


def _orbital_name(config: SceneConfig, stem: str) -> str:
    taken = {o.id for o in config.orbitals}
    names = itertools.chain([stem], (f"{stem} {k}" for k in itertools.count(2)))
    return next(n for n in names if n not in taken)


def nearest_shift(config: SceneConfig, a: int, b: int) -> tuple[int, int, int]:
    """Lattice vectors to add to site ``b`` so it is the image nearest site ``a`` (a hybrid
    pointing across the cell boundary)."""
    structure = config.structure()
    if structure.cell is None or not any(structure.pbc):
        return (0, 0, 0)
    cell = np.array(structure.cell, dtype=float)
    offset = np.subtract(structure.site(b).position, structure.site(a).position)
    # ASE's minimum image is exact in skewed cells, where trying the 27 shifts around the
    # rounded fractions can miss the nearest image.
    image = find_mic(offset[None], cell, structure.pbc)[0][0]
    return tuple(int(x) for x in np.rint(np.linalg.solve(cell.T, image - offset)))


def add_hydrogenic(
    config: SceneConfig, site: int, n: int, l: int, m: int, z: float | None = None
) -> SceneConfig:
    """A hydrogen-like orbital on an atom: Z_eff from the table, or an explicit ``z``."""
    species = config.structure().site(site).species
    if species is None:
        raise ValueError(f"site {site} is a vacancy")
    if z is None:
        z_eff(species, n, l)  # a tabulated charge, or the error that says to supply one
    elif not z > 0:
        raise ValueError("Z must be positive")
    AtomicOrbital((0, 0, 0), n, l, m, z or 1.0)  # the quantum numbers, before the record
    name = _orbital_name(config, f"{n}{ORBITAL_LETTERS[l] if l < 6 else l}{m:+d} @{site}")
    record = Hydrogenic(name, site, n, l, m, z)
    return replace(config, orbitals=config.orbitals + (record,))


def add_hybrid(config: SceneConfig, site: int, n: int, hybrid: str, target: int) -> SceneConfig:
    """A directed hybrid on an atom pointing at another site (an atom or a vacancy), through
    the nearest periodic image."""
    if site == target:
        raise ValueError("a hybrid points at another site")
    if n < 2:
        raise ValueError("a hybrid needs a shell with s and p (n >= 2)")
    species = config.structure().site(site).species
    if species is None:
        raise ValueError(f"site {site} is a vacancy")
    z_eff(species, n, 0), z_eff(species, n, 1)
    name = _orbital_name(config, f"{hybrid} @{site}->{target}")
    record = Hybrid(name, site, n, hybrid, Towards(target, nearest_shift(config, site, target)))
    return replace(config, orbitals=config.orbitals + (record,))


def add_hybrid_set(
    config: SceneConfig, site: int, n: int, hybrid: str, axes: str | None = None
) -> SceneConfig:
    """Append a full hybrid set as Cartesian directions in the named local frame."""
    if n < 2:
        raise ValueError("a hybrid needs a shell with s and p (n >= 2)")
    species = config.structure().site(site).species
    if species is None:
        raise ValueError(f"site {site} is a vacancy")
    z_eff(species, n, 0), z_eff(species, n, 1)
    frame = next((a for a in config.axes if a.name == axes), None)
    if axes is not None and frame is None:
        raise ValueError(f"unknown axes {axes!r}")
    records = tuple(
        Hybrid(_orbital_name(config, f"{hybrid} @{site} #{i}"), site, n, hybrid, tuple(u.tolist()))
        for i, u in enumerate(hybrid_directions(hybrid, frame), 1)
    )
    return replace(config, orbitals=config.orbitals + records)


def add_bond_pair(
    config: SceneConfig, site: int, partner: int, n: int, l: int, m: int, z: float | None = None
) -> SceneConfig:
    """Append bonding then antibonding records, with quantum numbers in the bond frame."""
    AtomicOrbital((0, 0, 0), n, l, m, 1.0 if z is None else z)
    order = abs(m)
    symbol = ("σ", "π", "δ", "φ")[order] if order < 4 else f"|m|={order}"
    shell = f"{n}{ORBITAL_LETTERS[l] if 0 <= l < 6 else l}"
    target = Towards(partner, nearest_shift(config, site, partner))
    records = tuple(
        BondOrbital(
            _orbital_name(config, f"{symbol}{star} {shell} @{site}-{partner}"),
            site,
            target,
            n,
            l,
            m,
            z,
            antibonding=bool(star),
        )
        for star in ("", "*")
    )
    result = replace(config, orbitals=config.orbitals + records)
    structure = result.validate()
    for atom in (site, partner):
        charge = z_eff(structure.site(atom).species, n, l) if z is None else z
        AtomicOrbital(structure.site(atom).position, n, l, m, charge)
    return result


def add_combination(config: SceneConfig, terms) -> SceneConfig:
    """A linear combination of earlier orbitals, ``terms`` as (orbital ID, coefficient);
    normalised when it is drawn (the overlaps decide the norm)."""
    terms = tuple((str(i), float(c)) for i, c in terms)
    if len(terms) < 2:
        raise ValueError("combine at least two orbitals")
    name = _orbital_name(config, "combination")
    return replace(config, orbitals=config.orbitals + (Combination(name, terms),))


def remove_orbital(config: SceneConfig, orbital_id: str) -> SceneConfig:
    """Remove an orbital record and its style; not one a combination is made of."""
    users = [
        o.id
        for o in config.orbitals
        if isinstance(o, Combination) and any(ref == orbital_id for ref, _ in o.terms)
    ]
    if users:
        raise ValueError(f"{orbital_id!r} is part of {', '.join(users)}; remove those first")
    orbitals = tuple(o for o in config.orbitals if o.id != orbital_id)
    if len(orbitals) == len(config.orbitals):
        raise ValueError(f"no orbital {orbital_id!r}")
    styles = {k: v for k, v in config.style.orbitals.items() if k != orbital_id}
    return replace(config, orbitals=orbitals, style=replace(config.style, orbitals=styles))


def set_orbital_style(config: SceneConfig, orbital_id: str, **fields) -> SceneConfig:
    """Isovalue, lobe colours or visibility of an orbital; None goes back to the default and
    an entry left with no fields is dropped."""
    if orbital_id not in {o.id for o in config.orbitals}:
        raise ValueError(f"no orbital {orbital_id!r}")
    styles = dict(config.style.orbitals)
    if fields.get("iso") is not None:
        fields.setdefault("isovalue", None)
    entry = replace(styles.get(orbital_id, OrbitalStyle()), **fields)
    if entry == OrbitalStyle():
        styles.pop(orbital_id, None)
    else:
        styles[orbital_id] = entry
    return replace(config, style=replace(config.style, orbitals=styles))


# --- Defect-Studio orbital presets (F6e E1) --------------------------------------------------

# Defect-Studio's catalogue (OrbitalPresets.cpp): groups in menu order, and each preset's
# label and its members' labels (OrbitalPresetMemberDisplayName).
PRESET_GROUPS = (
    ("Atomic", ("s", "p", "d", "f")),
    ("Hybrids", ("sp", "sp2", "sp3")),
    ("Bonding", ("sigma", "pi", "delta")),
    ("Antibonding", ("sigma*", "pi*", "delta*")),
    (
        "Hybrid bonds",
        ("sp-sigma", "sp-sigma*", "sp2-sigma", "sp2-sigma*", "sp3-sigma", "sp3-sigma*"),
    ),
)
PRESET_LABELS = {
    "s": "s", "p": "p", "d": "d", "f": "f", "sp": "sp", "sp2": "sp²", "sp3": "sp³",
    "sigma": "σ", "sigma*": "σ*", "pi": "π", "pi*": "π*", "delta": "δ", "delta*": "δ*",
    "sp-sigma": "sp-σ", "sp-sigma*": "sp-σ*", "sp2-sigma": "sp²-σ", "sp2-sigma*": "sp²-σ*",
    "sp3-sigma": "sp³-σ", "sp3-sigma*": "sp³-σ*",
}  # fmt: skip
MEMBER_LABELS = {
    "s": ("s",),
    "p": ("p_z", "p_x", "p_y"),
    "d": ("d_z²", "d_xz", "d_yz", "d_x²-y²", "d_xy"),
    "f": ("f_z³", "f_xz²", "f_yz²", "f_z(x²-y²)", "f_xyz", "f_x(x²-3y²)", "f_y(3x²-y²)"),
    "sp": ("sp #1 (+z)", "sp #2 (-z)"),
    "sp2": ("sp² #1 (+z)", "sp² #2 (120°)", "sp² #3 (240°)"),
    "sp3": ("sp³ #1 (+z)", "sp³ #2", "sp³ #3", "sp³ #4"),
    "pi": ("π_x", "π_y"),
    "pi*": ("π*_x", "π*_y"),
    "delta": ("δ_x²-y²", "δ_xy"),
    "delta*": ("δ*_x²-y²", "δ*_xy"),
}


def preset_member_label(preset: str, member: int) -> str:
    labels = MEMBER_LABELS.get(preset)
    return labels[member] if labels else PRESET_LABELS[preset]


def missing_charges(config: SceneConfig, preset: str, sites) -> list[str]:
    """Subshells (e.g. ``"C 3d"``) of the anchored ``sites`` the Clementi-Raimondi table does
    not cover for ``preset``: they need an explicit Z (D17)."""
    from physics_manim.core.config import OrbitalCenter

    structure = config.structure()
    missing = []
    for site in sites:
        species = structure.site(site).species
        n = OrbitalCenter(site=site).shell(structure, preset)
        for l in configs.preset_subshells(preset, n):
            try:
                z_eff(species, n, l)
            except ValueError:
                missing.append(f"{species} {n}{'spdf'[l]}")
    return sorted(set(missing))


def _anchored_center(config: SceneConfig, preset: str, site: int, shift, z: float | None):
    from physics_manim.core.config import OrbitalCenter

    center = OrbitalCenter(site=site, shift=tuple(shift))
    if z is not None and missing_charges(config, preset, [site]):
        center = replace(center, z=float(z))  # only where the table has no value (D17)
    return center


def add_presets(
    config: SceneConfig, preset: str, members, groups, z: float | None = None, *, radial=None
) -> SceneConfig:
    """Defect-Studio's Add > Orbital on the selection: one orbital per anchor group and
    member. ``groups`` lists (site, shift) pairs: one per group for a one-centre preset, two
    for a two-centre one. ``z`` is used only on centres whose subshell is not in the table."""
    from physics_manim.core.config import PRESET_MEMBERS, SINGLE_CENTER_PRESETS, PresetOrbital
    from physics_manim.studio.preferences import Preferences

    if radial is None:
        radial = Preferences.load().orbital_radial

    if preset not in PRESET_MEMBERS:
        raise ValueError(f"unknown preset {preset!r}")
    count = 1 if preset in SINGLE_CENTER_PRESETS else 2
    records = list(config.orbitals)
    for group in groups:
        group = [(int(site), tuple(shift)) for site, shift in group]
        if len(group) != count:
            raise ValueError(f"{PRESET_LABELS[preset]} needs {count} atom(s) per orbital")
        if count == 2 and group[0][0] == group[1][0] and group[0][1] == group[1][1]:
            raise ValueError("pick two different atoms")
        missing = missing_charges(config, preset, [s for s, _ in group])
        if missing and z is None:
            raise ValueError(f"no tabulated Z_eff for {', '.join(missing)}; give Z")
        centers = tuple(_anchored_center(config, preset, s, shift, z) for s, shift in group)
        where = "-".join(str(s) for s, _ in group)
        for member in members:
            stem = f"{preset_member_label(preset, member)} @{where}"
            taken = replace(config, orbitals=tuple(records))
            records.append(
                PresetOrbital(_orbital_name(taken, stem), preset, centers, member, radial=radial)
            )
    result = replace(config, orbitals=tuple(records))
    result.validate()
    return result


def add_free_preset(
    config: SceneConfig, preset: str, members, position, n: int, z: float, *, radial=None
) -> SceneConfig:
    """A one-centre preset at a free position (nothing selected): n and Z are explicit."""
    from physics_manim.core.config import SINGLE_CENTER_PRESETS, OrbitalCenter, PresetOrbital
    from physics_manim.studio.preferences import Preferences

    if radial is None:
        radial = Preferences.load().orbital_radial

    if preset not in SINGLE_CENTER_PRESETS:
        raise ValueError("select two atoms for a two-centre orbital")
    center = OrbitalCenter(position=tuple(float(x) for x in position), n=int(n), z=float(z))
    records = list(config.orbitals)
    for member in members:
        taken = replace(config, orbitals=tuple(records))
        stem = preset_member_label(preset, member)
        records.append(
            PresetOrbital(_orbital_name(taken, stem), preset, (center,), member, radial=radial)
        )
    result = replace(config, orbitals=tuple(records))
    result.validate()
    return result


def set_orbital_record(config: SceneConfig, orbital_id: str, record) -> SceneConfig:
    """Replace the record ``orbital_id`` by ``record`` (same ID): the properties panel."""
    if record.id != orbital_id:
        raise ValueError("the record keeps its ID")
    index = next((i for i, o in enumerate(config.orbitals) if o.id == orbital_id), None)
    if index is None:
        raise ValueError(f"no orbital {orbital_id!r}")
    orbitals = list(config.orbitals)
    orbitals[index] = record
    result = replace(config, orbitals=tuple(orbitals))
    result.validate()
    return result


def detach_orbital(config: SceneConfig, orbital_id: str, index: int | None = None) -> SceneConfig:
    """Free one centre (or every centre) of a preset where it is now (DS: G detaches)."""
    from physics_manim.core.config import detach_center

    record = next(o for o in config.orbitals if o.id == orbital_id)
    structure = config.structure()
    centers = tuple(
        detach_center(c, structure, record.preset) if index in (None, i) else c
        for i, c in enumerate(record.centers)
    )
    return set_orbital_record(config, orbital_id, replace(record, centers=centers))


# --- measurements: Defect-Studio's distance and angle pins (F6e E4, D28) ---------------------


def _relative(points) -> tuple:
    """The points as (site, shift) with the first point in the cell, so the same pin
    reached from another image compares equal."""
    base = np.array(points[0][1])
    return tuple((int(s), tuple(int(x) for x in np.subtract(shift, base))) for s, shift in points)


def _pin_key(kind: str, points) -> tuple:
    """Canonical identity: a distance either way round, an angle with its arms either way."""
    points = [(int(s), tuple(shift)) for s, shift in points]
    return (kind, min(_relative(p) for p in (points, points[::-1])))


def _pins(config: SceneConfig) -> dict:
    return {
        _pin_key(m.kind, [(p.site, p.shift) for p in m.points]): m.id for m in config.measurements
    }


def add_measurements(config: SceneConfig, kind: str, groups) -> SceneConfig:
    """Pins on ``groups`` of (site, shift): two per distance, (arm, vertex, arm) per angle.
    Adding a pin that is already there changes nothing (DS: M is add-only)."""
    from physics_manim.core.config import Measurement

    taken = _pins(config)
    names = {m.id for m in config.measurements}
    records = list(config.measurements)
    for group in groups:
        key = _pin_key(kind, group)
        if key in taken:
            continue
        points = tuple(Towards(site, shift) for site, shift in group)
        stem = ("d " if kind == "distance" else "∠ ") + "-".join(str(s) for s, _ in key[1])
        name = next(
            n
            for n in itertools.chain([stem], (f"{stem} {k}" for k in itertools.count(2)))
            if n not in names
        )
        names.add(name)
        taken[key] = name
        records.append(Measurement(name, kind, points))
    result = replace(config, measurements=tuple(records))
    result.validate()
    return result


def remove_measurements(config: SceneConfig, ids) -> SceneConfig:
    ids = set(ids)
    return replace(config, measurements=tuple(m for m in config.measurements if m.id not in ids))


def set_measurements(config: SceneConfig, ids, **fields) -> SceneConfig:
    """``fields`` on the pins ``ids``; ``scale`` and ``color`` go to their label style."""
    return update_measurements(config, {key: fields for key in ids})


def update_measurements(config: SceneConfig, updates) -> SceneConfig:
    """Apply a whole label gesture as one document transaction."""
    records = []
    for record in config.measurements:
        fields = dict(updates.get(record.id, {}))
        style = {k: fields.pop(k) for k in ("scale", "color") if k in fields}
        if fields:
            record = replace(record, **fields)
        if style:
            record = replace(record, style=replace(record.style, **style))
        records.append(record)
    result = replace(config, measurements=tuple(records))
    result.validate()
    return result


def bond_angles(config: SceneConfig, bonds, centres=None) -> list[tuple]:
    """(arm, vertex, arm) of every angle between two bonds at one site, as (site, shift)
    with the vertex in the cell; only at ``centres`` (site IDs) when given."""
    arms: dict[int, list] = {}
    for a, b, shift in bonds:
        arms.setdefault(a, []).append((b, tuple(shift)))
        arms.setdefault(b, []).append((a, tuple(-np.asarray(shift))))
    angles = []
    for vertex, ends in arms.items():
        if centres is not None and vertex not in centres:
            continue
        for first, second in itertools.combinations(sorted(set(ends)), 2):
            angles.append((first, (vertex, (0, 0, 0)), second))
    return angles
