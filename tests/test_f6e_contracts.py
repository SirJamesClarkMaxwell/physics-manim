"""F6e EK data contracts; no window or drawing is needed for the core checks."""

from dataclasses import replace

import numpy as np
import pytest
from ase import Atoms
from ase.io import write
from scipy.spatial.transform import Rotation

from physics_manim.core.config import (
    Combination,
    Hydrogenic,
    Measurement,
    MeasurementStyle,
    Move,
    OrbitalCenter,
    PresetOrbital,
    SceneConfig,
    Source,
    Substitution,
    Towards,
    Vacancy,
    anchor_position,
    change_preset,
    detach_center,
    from_dict,
    load,
    measurement_value,
    save,
    to_dict,
)
from physics_manim.core.quantum_chem import (
    AtomicOrbital,
    Orbital,
    _integration_grid,
    bond_orbitals,
    evaluate,
    hybrid,
    normalize,
    orbitals_from_config,
    overlap,
    overlap_matrix,
)
from physics_manim.core.structure import BondRules
from physics_manim.core.style import Iso, OrbitalStyle, StyleLayer, orbital_drawing
from physics_manim.core.volumes import HideVolume, covered
from physics_manim.studio.document import (
    move_sites,
    reset_positions,
    restore,
    set_orbital_style,
)


@pytest.fixture(params=[False, True], ids=["xyz-molecule", "skew-cell"])
def scene(tmp_path, request):
    path = tmp_path / ("atoms.extxyz" if request.param else "atoms.xyz")
    atoms = Atoms("CNO", positions=[(0, 0, 0), (1.2, 0.3, 0.5), (0.4, 1.1, -0.2)])
    if request.param:
        atoms.set_cell([(4, 0.5, 0.2), (0.2, 5, 0.3), (0.1, 0.2, 6)])
        atoms.set_pbc((True, True, False))
    write(path, atoms)
    return SceneConfig(Source.from_file(path), global_style=StyleLayer())


# The expected order is stated here independently of the production member table.
MEMBERS = {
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
POINTS = np.random.default_rng(123).normal(size=(23, 3))


@pytest.mark.parametrize(
    "preset,member,m", [(p, i, m) for p, ms in MEMBERS.items() for i, m in enumerate(ms)]
)
def test_every_preset_member_on_points(scene, preset, member, m):
    kind = preset.rstrip("*")
    single = kind in ("s", "p", "d", "f", "sp", "sp2", "sp3")
    n = 4 if kind == "f" else 3 if kind == "d" or kind == "delta" else 2
    centers = (OrbitalCenter(site=0, n=n, z=2.0),)
    if not single:
        centers += (OrbitalCenter(site=1, n=n, z=2.0),)
    record = PresetOrbital("orb", preset, centers, member)
    actual = orbitals_from_config(replace(scene, orbitals=(record,)))["orb"]
    if single and kind in ("s", "p", "d", "f"):
        l = ("s", "p", "d", "f").index(kind)
        expected = AtomicOrbital((0, 0, 0), n, l, m, 2.0)
    elif single:
        directions = {
            "sp": [(0, 0, 1), (0, 0, -1)],
            "sp2": [(0, 0, 1), (np.sqrt(3) / 2, 0, -0.5), (-np.sqrt(3) / 2, 0, -0.5)],
            "sp3": [(0, 0, 1)]
            + [
                (np.sqrt(8) / 3 * np.cos(t), np.sqrt(8) / 3 * np.sin(t), -1 / 3)
                for t in np.radians([0, 120, 240])
            ],
        }
        expected = hybrid((0, 0, 0), n, directions[kind][member], kind, 2.0, 2.0)
    else:
        end = scene.structure().site(1).position
        z = np.array(end) / np.linalg.norm(end)
        if "-" in kind:
            a = hybrid((0, 0, 0), n, z, kind.split("-")[0], 2.0, 2.0)
            b = hybrid(end, n, -z, kind.split("-")[0], 2.0, 2.0)
            weights = normalize(
                [1, -1 if preset.endswith("*") else 1],
                overlap_matrix((a, b), _integration_grid((a, b))),
            )
            expected = Orbital(
                tuple((atom, w * c) for o, w in zip((a, b), weights) for atom, c in o.terms)
            )
        else:
            l = 2 if kind == "delta" else 1
            normal = np.cross((0, 0, 1), z)
            normal /= np.linalg.norm(normal)
            pair = bond_orbitals(
                AtomicOrbital((0, 0, 0), n, l, m, 2.0), AtomicOrbital(end, n, l, m, 2.0), normal
            )
            expected = pair.antibonding if preset.endswith("*") else pair.bonding
        assert overlap(actual, actual) == pytest.approx(1.0, abs=0.003)
    np.testing.assert_allclose(evaluate(actual, POINTS), evaluate(expected, POINTS), atol=1e-12)


def test_rotation_phase_combination_and_yaml(scene, tmp_path):
    record = PresetOrbital("p", "p", (OrbitalCenter(site=0, n=2),), 1, (23, -40, 71), True)
    config = replace(scene, orbitals=(record, Combination("sum", (("p", 2),))))
    result = orbitals_from_config(config)
    rotation = Rotation.from_euler("xyz", record.rotation, degrees=True).as_matrix()
    plain = orbitals_from_config(
        replace(scene, orbitals=(replace(record, rotation=(0, 0, 0), phase_flipped=False),))
    )["p"]
    np.testing.assert_allclose(
        evaluate(result["p"], POINTS), -evaluate(plain, POINTS @ rotation), atol=1e-12
    )
    np.testing.assert_allclose(
        evaluate(result["sum"], POINTS), evaluate(result["p"], POINTS), atol=1e-12
    )
    config = replace(
        config,
        edits=(Move(2, (0.2, 1.3, -0.1)),),
        measurements=(
            Measurement(
                "angle",
                "angle",
                (Towards(0), Towards(1), Towards(2)),
                (0.3, 0.4, 0.5),
                30,
                False,
                True,
                False,
                MeasurementStyle((0.1, 0.2, 0.3), 2),
            ),
        ),
        style=StyleLayer(
            orbitals={
                "p": OrbitalStyle(
                    opacity=0.4, iso=Iso("fraction", 0.2), resolution=32, smooth=False
                )
            }
        ),
    )
    path = tmp_path / "ek.yaml"
    save(config, path)
    assert load(path) == config
    minimal = to_dict(
        replace(scene, orbitals=(PresetOrbital("s", "s", (OrbitalCenter(site=0),)),)), tmp_path
    )
    assert minimal["orbitals"][0] == {
        "id": "s",
        "kind": "preset",
        "preset": "s",
        "centers": [{"site": 0}],
    }
    assert "measurements" not in minimal


def test_shells_detach_switch_and_independent_charges(scene):
    config = replace(
        scene,
        orbitals=(PresetOrbital("sigma", "sigma", (OrbitalCenter(site=0), OrbitalCenter(site=1))),),
    )
    result = orbitals_from_config(config)["sigma"]
    assert {a.z for a, _ in result.terms} == {3.1358, 3.834}
    free = detach_center(OrbitalCenter(site=0), scene.structure(), "p")
    assert free == OrbitalCenter(position=(0, 0, 0), n=2, z=3.1358)
    record = PresetOrbital("p", "p", (OrbitalCenter(site=0),))
    pair = change_preset(record, "sigma", scene.structure())
    assert pair.centers[1].position == (1.5, 0, 0)
    assert pair.centers[1].z == 3.1358
    assert change_preset(pair, "p", scene.structure()).centers == record.centers
    raised = change_preset(record, "f", scene.structure())
    assert raised.centers[0].shell(scene.structure(), "f") == 4
    h = OrbitalCenter(position=(0, 0, 0), n=1, z=1)
    sigma = PresetOrbital("h", "sigma", (h, replace(h, position=(0, 0, 1))))
    assert {a.l for a, _ in orbitals_from_config(replace(scene, orbitals=(sigma,)))["h"].terms} == {
        0
    }


@pytest.mark.parametrize(
    "kwargs",
    [
        {"site": True},
        {"site": 0, "position": (0, 0, 0)},
        {"position": (0, 0, 0)},
        {"site": 0, "n": True},
        {"site": 0, "n": 0},
        {"site": 0, "z": True},
        {"site": 0, "z": float("inf")},
        {"site": 0, "z": 0},
        {"site": 0, "shift": (True, 0, 0)},
        {"position": (0, 0, float("nan")), "z": 1},
    ],
)
def test_invalid_centers(kwargs):
    with pytest.raises((ValueError, TypeError)):
        OrbitalCenter(**kwargs)


@pytest.mark.parametrize(
    "changes",
    [
        {"preset": "g"},
        {"member": True},
        {"member": 3},
        {"rotation": (0, True, 0)},
        {"phase_flipped": 1},
        {"centers": (OrbitalCenter(site=0, n=1),)},
    ],
)
def test_invalid_presets(changes):
    with pytest.raises((ValueError, TypeError)):
        PresetOrbital(**{"id": "p", "preset": "p", "centers": (OrbitalCenter(site=0),), **changes})


def test_context_validation(scene, tmp_path):
    center = OrbitalCenter(site=0, shift=(0, 0, 1), n=2)
    with pytest.raises(ValueError, match="without PBC"):
        replace(scene, orbitals=(PresetOrbital("p", "p", (center,)),)).validate()
    with pytest.raises(ValueError, match="rotation"):
        PresetOrbital(
            "b", "sigma", (OrbitalCenter(site=0), OrbitalCenter(site=1)), rotation=(0, 0, 20)
        )
    with pytest.raises(ValueError, match="centres must differ"):
        replace(
            scene,
            orbitals=(PresetOrbital("b", "sigma", (OrbitalCenter(site=0), OrbitalCenter(site=0))),),
        ).validate()
    data = to_dict(scene, tmp_path)
    data["measurements"] = [
        {"id": "d", "kind": "distance", "points": [{"site": 0}, {"site": 1}], "extra": 1}
    ]
    with pytest.raises(ValueError, match="unknown keys"):
        from_dict(data, tmp_path)


def test_move_restore_reset_and_anchors(scene):
    record = PresetOrbital("p", "p", (OrbitalCenter(site=0),))
    volume = HideVolume("sphere", "sphere", anchor=(0,), radius=0.05)
    distance = Measurement("d", "distance", (Towards(0), Towards(1)))
    config = replace(
        scene,
        orbitals=(record,),
        hide_volumes=(volume,),
        measurements=(distance,),
        bonds=BondRules(manual=((0, 1, (0, 0, 0)),)),
    )
    moved = move_sites(config, {0: (2.0, 0.0, 0.0)})
    assert len(moved.edits) == len(move_sites(moved, {0: (3.0, 0.0, 0.0)}).edits) == 1
    assert moved.structure().site(0).position == (2.0, 0.0, 0.0)
    assert {a.centre for a, _ in orbitals_from_config(moved)["p"].terms} == {(2.0, 0.0, 0.0)}
    assert covered(moved.structure(), moved.hide_volumes) == {0}
    value, points = measurement_value(distance, moved.structure())
    assert points[0] == (2.0, 0.0, 0.0)
    bond = next(b for b in moved.structure().bonds(moved.bonds) if b.key == (0, 1, (0, 0, 0)))
    assert bond.length == pytest.approx(value)
    edited = replace(moved, orbitals=(), edits=moved.edits + (Substitution(0, "B"), Vacancy(0)))
    restored = restore(edited, [0])
    assert restored.edits == moved.edits and restored.structure().site(0).species == "C"
    assert reset_positions(restored, [0]).structure() == config.structure()
    reset = reset_positions(edited, [0])
    assert reset.structure().site(0).is_vacancy
    assert reset.structure().site(0).position == (0, 0, 0)


def test_measurement_values_and_validation(scene):
    model = scene.structure()
    angle = Measurement("a", "angle", (Towards(0), Towards(1), Towards(2)))
    value, points = measurement_value(angle, model)
    a, b = np.subtract(points[0], points[1]), np.subtract(points[2], points[1])
    assert value == pytest.approx(
        np.degrees(np.arccos(a @ b / np.linalg.norm(a) / np.linalg.norm(b)))
    )
    for kind, points in [
        ("distance", (Towards(0), Towards(0))),
        ("angle", (Towards(1), Towards(0), Towards(0))),
    ]:
        with pytest.raises(ValueError, match="zero arm|itself"):
            replace(scene, measurements=(Measurement("bad", kind, points),)).validate()
    image = Measurement("image", "distance", (Towards(0), Towards(0, (1, 0, 0))))
    if model.cell is None:
        with pytest.raises(ValueError, match="without PBC"):
            replace(scene, measurements=(image,)).validate()
    else:
        replace(scene, measurements=(image,)).validate()
        assert measurement_value(image, model)[0] == pytest.approx(np.linalg.norm(model.cell[0]))
        assert anchor_position(model, image.points[1]) == model.cell[0]
    assert angle.style == MeasurementStyle((0.92, 0.92, 0.85), 1)
    assert angle.align_to_bond


@pytest.mark.parametrize(
    "changes",
    [
        {"offset": (True, 0, 0)},
        {"rotation_degrees": True},
        {"visible": 1},
        {"flipped": 0},
        {"align_to_bond": "yes"},
        {"kind": "dihedral"},
        {"points": (Towards(0),)},
    ],
)
def test_invalid_measurement_fields(changes):
    with pytest.raises((ValueError, TypeError)):
        Measurement(
            **{"id": "m", "kind": "distance", "points": (Towards(0), Towards(1)), **changes}
        )


def test_drawing_defaults_and_switching(scene):
    old = orbital_drawing("hydrogenic")
    assert (old.isovalue, old.opacity, old.step, old.resolution, old.iso) == (
        0.1,
        0.55,
        0.12,
        None,
        None,
    )
    preset = orbital_drawing("preset")
    assert (preset.iso, preset.opacity, preset.resolution, preset.smooth) == (
        Iso("enclosed", 0.9),
        0.75,
        48,
        True,
    )
    style = OrbitalStyle(
        isovalue=0.2, opacity=0, iso=Iso("fraction", 0.3), resolution=24, smooth=False
    )
    assert orbital_drawing("preset", style).isovalue == 0.2
    assert orbital_drawing("preset", style).iso is None
    assert orbital_drawing("preset", style).opacity == 0
    config = replace(
        scene, orbitals=(Hydrogenic("p", 0, 2, 1, 0),), style=StyleLayer(orbitals={"p": style})
    )
    switched = set_orbital_style(config, "p", iso=Iso("enclosed", 0.8))
    assert switched.style.orbitals["p"].isovalue is None


@pytest.mark.parametrize(
    "kwargs",
    [
        {"opacity": True},
        {"opacity": 1.1},
        {"resolution": True},
        {"resolution": 1},
        {"resolution": 2.5},
        {"smooth": 1},
        {"iso": 0.9},
    ],
)
def test_invalid_orbital_style(kwargs):
    with pytest.raises(ValueError):
        OrbitalStyle(**kwargs)


@pytest.mark.parametrize(
    "mode,value",
    [
        ("absolute", 0.2),
        ("fraction", 0),
        ("enclosed", 1),
        ("enclosed", True),
        ("fraction", float("nan")),
    ],
)
def test_invalid_iso(mode, value):
    with pytest.raises(ValueError):
        Iso(mode, value)


def test_commit_recomputes_anchors_and_keeps_free_centres(scene, monkeypatch):
    monkeypatch.setattr("sys.argv", ["pytest"])
    from manimlib import Group

    from physics_manim.gl.structure import Structure

    def make_orbital(self, key, orbital):
        mob = Group()
        mob.orbital = orbital
        return mob

    monkeypatch.setattr(Structure, "make_orbital", make_orbital)
    config = replace(
        scene,
        orbitals=(
            PresetOrbital("anchored", "p", (OrbitalCenter(site=0),)),
            PresetOrbital("free", "p", (OrbitalCenter(position=(0, 0, 0), n=2, z=2.0),)),
            Combination("combo", (("anchored", 1.0),)),
        ),
    )
    mob = Structure.from_config(config)
    old = dict(mob.orbitals)
    moved = move_sites(config, {0: (2.0, 0.0, 0.0)})
    mob.commit(mob.replace_model(moved.structure()))
    assert mob.orbitals["free"] is old["free"]
    assert mob.orbitals["anchored"] is not old["anchored"]
    assert {a.centre for a, _ in mob.orbitals["combo"].orbital.terms} == {(2.0, 0.0, 0.0)}
    substituted = moved.structure().with_substitution(0, "B")
    mob.commit(mob.replace_model(substituted))
    assert set(mob.orbitals) == {"free"}


def test_selection_preserves_ordered_images(scene, monkeypatch):
    monkeypatch.setattr("sys.argv", ["pytest"])
    from imgui_bundle import imgui

    from physics_manim.studio.app import Studio

    context = imgui.create_context()
    try:
        studio = Studio()
        studio.select_hit(("site", 0, (0, 0, 0)))
        imgui.get_io().key_shift = True
        studio.select_hit(("site", 0, (1, 0, 0)))
        studio.select_hit(("site", 1, (0, 0, 0)))
        assert studio.selection == {0, 1}
        assert studio.ordered_hits() == [(0, (0, 0, 0)), (0, (1, 0, 0)), (1, (0, 0, 0))]
        imgui.get_io().key_shift = False
        studio.select_hit(("site", 2, (0, 0, 0)))
        assert studio.ordered_hits() == [(2, (0, 0, 0))]
        studio.select_hit(None)
        assert studio.ordered_hits() == []
    finally:
        imgui.destroy_context(context)


def test_detach_hybrid_preserves_subshell_charges(scene, tmp_path):
    record = PresetOrbital("sp2", "sp2", (OrbitalCenter(site=0),), member=1)
    before = orbitals_from_config(replace(scene, orbitals=(record,)))["sp2"]
    center = detach_center(record.centers[0], scene.structure(), record.preset)
    assert dict(center.z) == {"s": 3.2166, "p": 3.1358}
    detached = replace(scene, orbitals=(replace(record, centers=(center,)),))
    path = tmp_path / "detached.yaml"
    save(detached, path)
    assert load(path) == detached
    after = orbitals_from_config(load(path))["sp2"]
    np.testing.assert_allclose(evaluate(before, POINTS), evaluate(after, POINTS), atol=1e-12)
    assert hash(center)


def test_measurement_style_and_nested_yaml_validation(scene, tmp_path):
    for kwargs in (
        {"scale": True},
        {"scale": 0},
        {"color": (0.1, 0.2, True)},
        {"color": (1.1, 0, 0)},
    ):
        with pytest.raises(ValueError):
            MeasurementStyle(**kwargs)
    data = to_dict(
        replace(scene, orbitals=(PresetOrbital("p", "p", (OrbitalCenter(site=0),)),)), tmp_path
    )
    data["orbitals"][0]["centers"][0]["n"] = True
    with pytest.raises(ValueError, match="n must be"):
        from_dict(data, tmp_path)


def test_move_and_measurement_references_protect_source_identity(tmp_path):
    from physics_manim.studio.document import set_source

    path = tmp_path / "frames.xyz"
    write(
        path,
        [
            Atoms("CN", positions=[(0, 0, 0), (1, 0, 0)]),
            Atoms("NC", positions=[(0, 0, 0), (1, 0, 0)]),
        ],
    )
    base = SceneConfig(Source.from_file(path, "xyz", 0), global_style=StyleLayer())
    for config in (
        move_sites(base, {0: (0.1, 0, 0)}),
        replace(base, measurements=(Measurement("d", "distance", (Towards(0), Towards(1))),)),
    ):
        with pytest.raises(ValueError, match="other atoms"):
            set_source(config, "xyz", 1)


def test_occupied_valence_shell_and_minimum():
    from physics_manim.core.structure import Structure

    structure = Structure.from_ase(Atoms("Pd", positions=[(0, 0, 0)]))
    assert OrbitalCenter(site=0).shell(structure, "s") == 4
    assert OrbitalCenter(position=(0, 0, 0), z=1).shell(structure, "f") == 4
