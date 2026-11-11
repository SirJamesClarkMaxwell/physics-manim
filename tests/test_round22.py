"""Concrete regressions from the F6e round 22 review."""

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from ase import Atoms
from ase.io import write
from imgui_bundle import imgui
from manimlib import Camera

from physics_manim.core.config import (
    BondOrbital,
    Combination,
    Hybrid,
    Hydrogenic,
    OrbitalCenter,
    PresetOrbital,
    SceneConfig,
    Source,
    Towards,
)
from physics_manim.gl.structure import Structure
from physics_manim.studio import document as edits
from physics_manim.studio.app import Studio
from physics_manim.studio.document import Document
from physics_manim.studio.gizmo import ModalTransform

NACL = Path(__file__).parents[1] / "examples/data/nacl.vasp"


@pytest.mark.parametrize("skew", [False, True])
@pytest.mark.parametrize("periodic_bonds", [False, True])
def test_model_transaction_updates_periodic_images(tmp_path, skew, periodic_bonds):
    config = SceneConfig(Source.from_file(NACL))
    if skew:
        path = tmp_path / "skew.extxyz"
        write(
            path,
            Atoms(
                "CH",
                positions=[(0, 0, 0), (1, 0, 0)],
                cell=[(4, 0, 0), (1, 3, 0), (1, 1, 5)],
                pbc=True,
            ),
        )
        config = SceneConfig(Source.from_file(path))
    mob = Structure.from_config(config, periodic_images=True, periodic_bonds=periodic_bonds)
    model = edits.move_sites(config, {0: (0.2, 0.3, 0.4)}).structure()
    change = mob.replace_model(model)
    assert change["old_images"] == mob.images
    fresh = Structure(
        model,
        periodic_images=True,
        periodic_bonds=periodic_bonds,
        origin=mob.origin,
        scale=mob.scale_factor,
    )
    assert change["new_images"].keys() == fresh.images.keys()
    mob.commit(change)
    for name in ("images", "image_bonds", "bonds"):
        actual, expected = getattr(mob, name), getattr(fresh, name)
        assert actual.keys() == expected.keys()
        for key in actual:
            assert np.allclose(actual[key].get_center(), expected[key].get_center())


def test_model_transaction_animates_retained_image_and_bonds():
    from physics_manim.gl.animations import _Change

    config = SceneConfig(Source.from_file(NACL))
    mob = Structure.from_config(config, periodic_images=True)
    change = mob.replace_model(edits.move_sites(config, {0: (0.2, 0, 0)}).structure())
    key = (0, (0, 0, 1))
    before = mob.images[key].get_center().copy()
    animation = _Change(mob, change)
    animation.begin()
    animation.interpolate(1)
    assert not np.allclose(mob.images[key].get_center(), before)
    assert np.allclose(mob.images[key].get_center(), change["new_images"][key].get_center())
    for key, old in change["old_image_bonds"].items():
        if key in change["new_image_bonds"]:
            assert np.allclose(old.get_center(), change["new_image_bonds"][key].get_center())
    mob.commit(change)


@pytest.mark.parametrize("plane", [False, True])
@pytest.mark.parametrize("skew", [False, True])
def test_typed_lattice_fraction_uses_raw_cell(plane, skew):
    studio = Studio()
    basis = np.array(
        [(4, 0, 0), (1 if skew else 0, 3, 0), (1 if skew else 0, 1 if skew else 0, 5)]
    ).T
    studio.modal = ModalTransform(
        None, "move", {}, np.zeros(3), np.zeros(2), {"Lattice": basis}, "Lattice", False
    )
    studio.modal.cycle(0, plane)
    studio.modal.text = "1/8"
    studio.view = SimpleNamespace(frame=Camera().frame)
    assert np.allclose(studio.evaluate_transform((0, 0))[0], basis[:, 1 if plane else 0] / 8)


@pytest.mark.parametrize("mode", range(5))
def test_region_selects_all_kinds_and_clears_empty_replace(mode):
    studio = Studio()
    studio.selection_mode = mode
    part = lambda p: SimpleNamespace(
        has_points=lambda: True, submobjects=[], get_center=lambda: np.array(p)
    )
    structure = SimpleNamespace(
        atoms={0: part((10, 0, 0))},
        bonds={},
        images={(0, (0, 0, 1)): part((0, 0, 0))},
        image_bonds={},
        orbitals={"orb": part((0, 0, 0))},
    )
    structure.site_point = lambda i: np.array((10, 0, 0))
    studio.view = SimpleNamespace(structure=structure, project_all=lambda p: np.asarray(p)[:, :2])
    studio.to_screen = lambda p: p
    studio.measurement_labels = lambda: [("pin", "", (0, 0), 0, 1, None, False)]
    studio.select_region(lambda p: np.linalg.norm(p, axis=1) < 1, "replace")
    assert studio.selection == ({0} if studio.can_select("site") else set())
    assert studio.orbital_selection == (["orb"] if studio.can_select("orbital") else [])
    assert studio.label_selection == ({"pin"} if studio.can_select("label") else set())
    if studio.selection:
        assert studio.hits == [(0, (0, 0, 1))]
    studio.orbital_selection, studio.label_selection = ["outside"], {"outside"}
    studio.select_region(lambda p: np.linalg.norm(p, axis=1) < 1, "add")
    assert ("orb" in studio.orbital_selection) == studio.can_select("orbital")
    assert ("pin" in studio.label_selection) == studio.can_select("label")
    studio.select_region(lambda p: np.linalg.norm(p, axis=1) < 1, "subtract")
    assert studio.orbital_selection == ["outside"] and studio.label_selection == {"outside"}
    assert not studio.selection and not studio.hits
    studio.select_region(lambda p: np.zeros(len(p), dtype=bool), "replace")
    assert not (
        studio.selection or studio.orbital_selection or studio.label_selection or studio.hits
    )


def test_legacy_panel_edits_hydrogenic_in_one_drag(monkeypatch):
    monkeypatch.setattr("physics_manim.studio.orbital_panel.help_marker", lambda text: None)
    monkeypatch.setattr(imgui, "is_item_active", lambda: False)
    studio = Studio()
    record = Hydrogenic("old", 0, 2, 1, 0, 2.0)
    studio.document = Document(replace(SceneConfig(Source.from_file(NACL)), orbitals=(record,)))
    monkeypatch.setattr(
        imgui,
        "input_int",
        lambda label, value, *a: (label == "n" and value != 3, 3 if label == "n" else value),
    )
    monkeypatch.setattr(imgui, "drag_float", lambda label, value, *a: (True, value + 0.5))
    monkeypatch.setattr(imgui, "checkbox", lambda label, value: (False, value))
    monkeypatch.setattr(imgui, "text_disabled", lambda *a: None)
    monkeypatch.setattr(imgui, "set_next_item_width", lambda *a: None)
    studio.legacy_fields(record)
    assert studio.document.config.orbitals[0].n == 3
    studio.document.commit()
    before = studio.document.config
    for _ in range(2):
        studio.legacy_fields(studio.document.config.orbitals[0])
    studio.document.commit()
    assert studio.document.config.orbitals[0].z_eff > before.orbitals[0].z_eff
    studio.document.undo()
    assert studio.document.config == before


@pytest.mark.parametrize("fields", [{"n": 1}, {"l": 2}, {"m": 2}, {"z_eff": 0}, {"z_eff": -1}])
def test_legacy_record_edit_rejects_invalid_quantum_numbers_and_charge(fields):
    record = Hydrogenic("old", 0, 2, 1, 0, 2.0)
    config = replace(SceneConfig(Source.from_file(NACL)), orbitals=(record,))
    with pytest.raises(ValueError):
        edits.set_orbital_record(config, record.id, replace(record, **fields))


@pytest.mark.parametrize("kind", ["bond", "hybrid", "combination"])
def test_legacy_panel_edits_each_original_kind(kind, monkeypatch):
    monkeypatch.setattr("physics_manim.studio.orbital_panel.help_marker", lambda text: None)
    monkeypatch.setattr(imgui, "is_item_active", lambda: False)
    base = Hydrogenic("base", 0, 2, 1, 0, 2.0)
    records = {
        "bond": BondOrbital("old", 0, Towards(1), 2, 1, 0, 2.0),
        "hybrid": Hybrid("old", 0, 2, "sp", (0, 0, 1)),
        "combination": Combination("old", (("base", 1.0),)),
    }
    record = records[kind]
    studio = Studio()
    studio.document = Document(
        replace(SceneConfig(Source.from_file(NACL)), orbitals=(base, record))
    )
    readonly = []
    monkeypatch.setattr(imgui, "text_disabled", readonly.append)
    monkeypatch.setattr(imgui, "input_int", lambda label, value: (False, value))
    monkeypatch.setattr(
        imgui,
        "checkbox",
        lambda label, value: (
            label == "antibonding",
            not value if label == "antibonding" else value,
        ),
    )
    monkeypatch.setattr(
        imgui,
        "combo",
        lambda label, index, items: (kind == "hybrid", 1 if kind == "hybrid" else index),
    )
    monkeypatch.setattr(
        imgui,
        "drag_float",
        lambda label, value, *a: (kind == "combination", 0.5 if kind == "combination" else value),
    )
    studio.legacy_fields(record)
    studio.document.commit()
    changed = studio.document.config.orbitals[-1]
    assert changed != record
    if kind == "bond":
        assert changed.antibonding and changed.partner == record.partner
        assert any("partner" in text for text in readonly)
    elif kind == "hybrid":
        assert changed.hybrid == "sp2" and changed.direction == record.direction
        assert any("direction" in text for text in readonly)
    else:
        assert changed.terms == (("base", 0.5),)
    studio.document.undo()
    assert studio.document.config.orbitals[-1] == record


@pytest.mark.parametrize("explicit_structure", [False, True])
def test_preset_validation_requires_available_charge(explicit_structure):
    config = replace(
        SceneConfig(Source.from_file(NACL)),
        orbitals=(PresetOrbital("d", "d", (OrbitalCenter(site=0),)),),
    )
    with pytest.raises(ValueError, match=r"orbitals.d.*Na 3d"):
        config.validate(config.structure() if explicit_structure else None)


def test_opacity_to_one_never_remeshes(monkeypatch):
    from physics_manim.gl import orbitals

    config = edits.add_presets(SceneConfig(Source.from_file(NACL)), "s", [0], [[(0, (0, 0, 0))]])
    key = config.orbitals[0].id
    config = edits.set_orbital_style(config, key, opacity=0.9)
    mob = Structure.from_config(config, frame=Camera().frame)
    mesh = mob.orbitals[key]

    def unexpected(*args):
        pytest.fail("opacity change remeshed the orbital")

    monkeypatch.setattr(orbitals, "signed_mesh", unexpected)
    for opacity in (1.0, 0.9, 1.0):
        mob.update_orbitals(edits.set_orbital_style(config, key, opacity=opacity))
        assert mob.orbitals[key] is mesh
        assert np.allclose(mesh.data["rgba"][:, 3], opacity)
        assert bool(mesh.updaters) == (opacity < 1)
