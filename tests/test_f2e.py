"""F2e: Slater radial models, persistence, editor defaults and legacy rendering."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from scipy.integrate import quad

from physics_manim.core import config as cfg
from physics_manim.core.quantum_chem import (
    AtomicOrbital,
    Orbital,
    bond_orbitals,
    evaluate,
    orbitals_from_config,
    overlap,
    radial,
    z_eff,
)
from physics_manim.studio import document as doc

NACL = Path(__file__).parents[1] / "examples/data/nacl.vasp"


@pytest.mark.parametrize("n", range(1, 7))
@pytest.mark.parametrize("z", [1.0, 2.5, 6.116])
def test_slater_normalization(n, z):
    for l in range(n):
        norm = quad(lambda r, l=l: radial(n, l, z, r, "slater") ** 2 * r * r, 0, np.inf)[0]
        assert norm == pytest.approx(1, abs=1e-6)


def test_slater_2s_has_no_radial_sign_node():
    # r**(n-1) vanishes at the origin for n>1, but has no radial nodal shell.
    r = np.geomspace(1e-9, 20, 1000)
    assert radial(2, 0, 1, 0, "slater") == 0
    assert np.all(radial(2, 0, 1, r, "slater") > 0)


def test_chlorine_sigma_star_nodes_slater_vs_hydrogenic():
    """Along the bond axis a pp sigma* changes sign at each p's own angular node (near its
    nucleus) and at the midplane: 3 times with Slater; hydrogenic 3p adds its radial nodes."""
    z = z_eff("Cl", 3, 1)
    axis = np.zeros((6001, 3))
    axis[:, 2] = np.linspace(-6.0, 6.0, len(axis))

    def changes(model):
        atoms = [AtomicOrbital((0, 0, x), 3, 1, 0, z, model) for x in (-1.4, 1.4)]
        values = evaluate(bond_orbitals(*atoms).antibonding, axis)
        signs = np.sign(values[np.abs(values) > 1e-12])
        return np.count_nonzero(np.diff(signs))

    assert changes("slater") == 3
    assert changes("hydrogenic") > 3
    pair = bond_orbitals(*[AtomicOrbital((0, 0, x), 3, 1, 0, z, "slater") for x in (-1.4, 1.4)])
    plane = np.random.default_rng(2).normal(size=(100, 3))
    plane[:, 2] = 0
    assert np.max(np.abs(evaluate(pair.antibonding, plane))) < 1e-12
    assert np.all(radial(3, 1, z, np.geomspace(1e-9, 15, 1000), "slater") > 0)


def records(model):
    return (
        cfg.Hydrogenic("p", 1, 3, 1, 0, radial=model),
        cfg.Hybrid("h", 1, 3, "sp3", (0, 0, 1), radial=model),
        cfg.BondOrbital("b", 1, cfg.Towards(3), 3, 1, 0, radial=model),
        cfg.PresetOrbital("s", "s", (cfg.OrbitalCenter(site=1),), radial=model),
        cfg.Combination("sum", (("p", 1.0), ("h", 1.0))),
    )


@pytest.mark.parametrize("model", ["slater", "hydrogenic"])
def test_yaml_roundtrip_and_all_record_centres(tmp_path, model):
    config = cfg.SceneConfig(source=cfg.Source.from_file(NACL), orbitals=records(model))
    path = tmp_path / "orbitals.yaml"
    cfg.save(config, path)
    loaded = cfg.load(path)
    assert loaded.orbitals == config.orbitals
    for orbital in orbitals_from_config(loaded).values():
        assert {a.radial for a, _ in orbital.terms} == {model}


@pytest.mark.parametrize("record", records("hydrogenic")[:-1])
def test_legacy_default_and_invalid_models(record):
    assert type(record)(**{k: v for k, v in vars(record).items() if k != "radial"}) == record
    data = cfg._orbital_out(record)
    data.pop("radial", None)
    assert cfg._orbital_in(data) == record
    with pytest.raises(ValueError, match="radial"):
        replace(record, radial="unknown")
    data["radial"] = None
    with pytest.raises(ValueError, match="radial"):
        cfg._orbital_in(data)


def test_editor_defaults_and_single_undo(monkeypatch):
    config = cfg.SceneConfig(source=cfg.Source.from_file(NACL))
    anchored = doc.add_presets(config, "p", [0], [[(1, (0, 0, 0))]])
    free = doc.add_free_preset(config, "s", [0], (0, 0, 0), 2, 1.0)
    assert anchored.orbitals[0].radial == free.orbitals[0].radial == "slater"
    from physics_manim.studio.preferences import Preferences

    Preferences(orbital_radial="hydrogenic").save()
    assert doc.add_presets(config, "p", [0], [[(1, (0, 0, 0))]]).orbitals[0].radial == "hydrogenic"
    document = doc.Document(anchored)
    record = anchored.orbitals[0]
    document.apply(
        doc.set_orbital_record(anchored, record.id, replace(record, radial="hydrogenic"))
    )
    assert document.undo()
    assert document.config == anchored


def test_radial_participates_in_atomic_and_sample_cache():
    from physics_manim.gl.orbitals import sample_orbital

    a = AtomicOrbital((0, 0, 0), 3, 1, 0)
    b = replace(a, radial="slater")
    assert a != b
    first = sample_orbital(Orbital(((a, 1.0),)), 32, None)
    second = sample_orbital(Orbital(((b, 1.0),)), 32, None)
    assert first is not second
    assert sample_orbital(Orbital(((a, 1.0),)), 32, None) is first
    # Slater shells of different n are not hydrogenic orthogonal eigenstates.
    assert overlap(b, replace(b, n=2)) > 0.5


def test_slater_atomic_shells_and_midplane():
    z = z_eff("Cl", 3, 1)
    assert np.all(radial(3, 1, z, np.geomspace(1e-9, 15, 1000), "slater") > 0)
    pair = bond_orbitals(*(AtomicOrbital((0, 0, x), 3, 1, 0, z, "slater") for x in (-1.4, 1.4)))
    plane = np.random.default_rng(2).normal(size=(100, 3))
    plane[:, 2] = 0
    assert np.max(np.abs(evaluate(pair.antibonding, plane))) < 1e-12


@pytest.mark.parametrize("preset", cfg.PRESET_MEMBERS)
def test_all_presets_thread_slater(preset):
    from physics_manim.core.quantum_chem import preset_orbital
    from physics_manim.core.structure import Structure

    centers = [cfg.OrbitalCenter(position=(0, 0, -1), n=4, z=4)]
    if preset not in cfg.SINGLE_CENTER_PRESETS:
        centers.append(cfg.OrbitalCenter(position=(0, 0, 1), n=4, z=4))
    orbital = preset_orbital(
        cfg.PresetOrbital("p", preset, tuple(centers), radial="slater"), Structure(())
    )
    assert {a.radial for a, _ in orbital.terms} == {"slater"}
    assert {a.centre for a, _ in orbital.terms} == {c.position for c in centers}


def test_actual_menu_adds_slater():
    from types import SimpleNamespace

    from physics_manim.studio.orbital_panel import OrbitalPanelMixin
    from physics_manim.studio.preferences import Preferences

    config = cfg.SceneConfig(source=cfg.Source.from_file(NACL))
    studio = SimpleNamespace(document=doc.Document(config), preferences=Preferences())
    studio.act = lambda edit, *args, **kwargs: studio.document.apply(
        edit(studio.document.config, *args, **kwargs)
    )
    OrbitalPanelMixin.add_orbitals(studio, "p", [0], [(1, (0, 0, 0))], True, None)
    assert studio.document.config.orbitals[0].radial == "slater"
    assert studio.document.index == 1


def test_legacy_default_pixels_match_explicit_hydrogenic():
    from manimlib import Camera

    from physics_manim.core.isosurface import enclosed_level
    from physics_manim.gl.orbitals import OrbitalSurface, sample_orbital

    atom = AtomicOrbital((0, 0, 0), 3, 1, 1, 3.0)
    camera = Camera(resolution=(320, 240), samples=0)
    images = []
    for a in (atom, replace(atom, radial="hydrogenic")):
        orbital = Orbital(((a, 1.0),))
        samples = sample_orbital(orbital, 48, None)
        surface = OrbitalSurface(orbital, samples.grid, enclosed_level(samples.values, 0.9))
        camera.clear()
        camera.capture(surface)
        images.append(np.asarray(camera.get_image()).copy())
    assert np.array_equal(*images)
