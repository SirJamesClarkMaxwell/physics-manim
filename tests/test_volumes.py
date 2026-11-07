"""F6b: hide volumes (SPEC D24) in the core, without Manim."""

import numpy as np
import pytest
from ase.build import bulk, molecule

from physics_manim.core.structure import Site
from physics_manim.core.structure import Structure as Model
from physics_manim.core.volumes import HideVolume, covered, volume_from_dict, volume_to_dict


def line(n=11, step=1.0) -> Model:
    """Atoms on the x axis at 0, 1, ..., n-1 Å, no cell."""
    return Model(tuple(Site(i, "C", (i * step, 0.0, 0.0)) for i in range(n)))


def test_sphere_hides_inside_and_keeps_its_boundary():
    ball = HideVolume("ball", "sphere", center=(5.0, 0, 0), radius=2.0)
    assert covered(line(), [ball]) == {3, 4, 5, 6, 7}
    assert covered(
        line(), [HideVolume("out", "sphere", center=(5.0, 0, 0), radius=2.0, invert=True)]
    ) == {0, 1, 2, 8, 9, 10}
    assert covered(line(), [HideVolume("off", "sphere", radius=100.0, active=False)]) == set()


def test_box_and_cylinder_turn_with_rotation():
    grid = Model(
        tuple(
            Site(10 * i + j, "C", (float(i), float(j), 0.0))
            for i in range(-3, 4)
            for j in range(-3, 4)
        )
    )
    box = HideVolume("slab", "box", half_sides=(3.5, 0.5, 1.0))
    assert {grid.site(i).position[1] for i in covered(grid, [box])} == {0.0}
    turned = HideVolume("slab", "box", half_sides=(3.5, 0.5, 1.0), rotation=(0, 0, 90))
    assert {grid.site(i).position[0] for i in covered(grid, [turned])} == {0.0}
    # a cylinder's axis is its own z: rotated onto x it hides the x axis row
    rod = HideVolume("rod", "cylinder", radius=0.5, half_height=2.0, rotation=(0, 90, 0))
    assert sorted(grid.site(i).position for i in covered(grid, [rod])) == [
        (float(x), 0.0, 0.0) for x in range(-2, 3)
    ]


def test_fractional_volume_follows_a_skewed_cell():
    crystal = Model.from_ase(bulk("Cu", "fcc", a=3.6)).repeat((4, 4, 4))  # skewed primitive cell
    middle = HideVolume(
        "middle", "box", frame="fractional", center=(0.5, 0.5, 0.5), half_sides=(0.5, 0.5, 0.13)
    )
    hidden = covered(crystal, [middle])
    cell = np.array(crystal.cell)
    for site in crystal.sites:
        frac = np.asarray(site.position) @ np.linalg.inv(cell)
        assert (site.id in hidden) == (abs(frac[2] - 0.5) <= 0.13 + 1e-9)
    assert 0 < len(hidden) < len(crystal.sites)


def test_anchor_follows_its_sites():
    model = line()
    around = HideVolume("around", "sphere", anchor=(4, 6), radius=1.0)
    assert covered(model, [around]) == {4, 5, 6}
    assert covered(model.with_vacancy(5), [around]) == {4, 5, 6}  # a vacancy is a site too


def test_molecule_has_no_fractional_frame():
    water = Model.from_ase(molecule("H2O"))
    assert covered(water, [HideVolume("all", "sphere", radius=5.0)]) == {0, 1, 2}
    with pytest.raises(ValueError, match="fractional"):
        covered(water, [HideVolume("cell", "sphere", frame="fractional", radius=0.5)])


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"kind": "cone", "radius": 1.0}, "kind"),
        ({"kind": "sphere", "radius": -1.0}, "not negative"),
        ({"kind": "sphere", "radius": float("nan")}, "finite"),
        ({"kind": "sphere"}, "radius"),
        ({"kind": "sphere", "radius": 1.0, "half_height": 1.0}, "no half_height"),
        ({"kind": "box", "half_sides": (1.0, 1.0)}, "three"),
        ({"kind": "sphere", "radius": 1.0, "frame": "fractional", "anchor": (1,)}, "anchor"),
        ({"kind": "sphere", "radius": 1.0, "start": {"colour": 1}}, "start"),
        ({"kind": "sphere", "radius": 1.0, "start": {"radius": -1}}, "not negative"),
        ({"kind": "sphere", "radius": 1.0, "anchor": (1,), "center": (1, 0, 0)}, "no center"),
        (
            {"kind": "sphere", "radius": 1.0, "anchor": (1,), "start": {"center": (0, 0, 0)}},
            "anchor",
        ),
        ({"kind": "sphere", "radius": 1.0, "invert": 1}, "invert"),
    ],
)
def test_invalid_volumes(fields, message):
    with pytest.raises(ValueError, match=message):
        HideVolume("v", **fields)


def test_animation_runs_from_start_to_the_saved_state():
    ball = HideVolume("ball", "sphere", center=(5.0, 0, 0), radius=1.0, start={"radius": 5.0})
    assert ball.started().radius == 5.0 and ball.at(1).radius == 1.0
    assert ball.at(0.5).radius == 3.0 and ball.at(0.5).start is None
    assert len(covered(line(), [ball.at(0)])) == 11 and len(covered(line(), [ball])) == 3


def test_round_trip_through_plain_data():
    volumes = [
        HideVolume("ball", "sphere", anchor=(3,), radius=6.0, invert=True, start={"radius": 20.0}),
        HideVolume(
            "slab", "box", frame="fractional", center=(0.5, 0.5, 0.5), half_sides=(1, 1, 0.1)
        ),
        HideVolume(
            "rod", "cylinder", rotation=(0, 90, 0), radius=1.0, half_height=3.0, active=False
        ),
    ]
    for volume in volumes:
        data = volume_to_dict(volume)
        assert volume_from_dict(data) == volume
    assert volume_to_dict(volumes[0]) == {
        "name": "ball",
        "kind": "sphere",
        "anchor": [3],
        "radius": 6.0,
        "invert": True,
        "start": {"radius": 20.0},
    }


def test_outline_lies_on_the_surface():
    crystal = Model.from_ase(bulk("Cu", "fcc", a=3.6))
    for volume in [
        HideVolume("ball", "sphere", center=(1, 2, 3), radius=2.0, rotation=(10, 20, 30)),
        HideVolume("box", "box", half_sides=(1, 2, 3), rotation=(0, 45, 0)),
        HideVolume("rod", "cylinder", radius=1.5, half_height=2.0, rotation=(30, 0, 0)),
        HideVolume(
            "frac", "box", frame="fractional", center=(0.5, 0.5, 0.5), half_sides=(0.2, 0.3, 0.4)
        ),
    ]:
        for polyline in volume.outline(crystal):
            unit = volume.to_unit(crystal, polyline)
            norm = {
                "sphere": np.linalg.norm(unit, axis=1),
                "box": np.abs(unit).max(axis=1),
                "cylinder": np.maximum(np.hypot(unit[:, 0], unit[:, 1]), np.abs(unit[:, 2])),
            }[volume.kind]
            assert np.allclose(norm, 1.0)


# --- config -------------------------------------------------------------------------------------


@pytest.fixture
def salt_config(tmp_path):
    import ase.io

    from physics_manim.core.config import SceneConfig, Source

    path = tmp_path / "POSCAR"
    ase.io.write(path, bulk("NaCl", "rocksalt", a=5.64, cubic=True), format="vasp")
    return SceneConfig(Source.from_file(path))


def test_volumes_round_trip_through_yaml(salt_config, tmp_path):
    from dataclasses import replace

    from physics_manim.core import config as configs

    volumes = (
        HideVolume(
            "cluster", "sphere", anchor=(4,), radius=3.0, invert=True, start={"radius": 9.0}
        ),
        HideVolume(
            "layer", "box", frame="fractional", center=(0.5, 0.5, 0.5), half_sides=(1, 1, 0.1)
        ),
    )
    config = replace(salt_config, hide_volumes=volumes)
    configs.save(config, tmp_path / "scene.yaml")
    assert configs.load(tmp_path / "scene.yaml") == config
    assert "hide_volumes" not in configs.to_dict(salt_config, tmp_path)  # absent when empty


@pytest.mark.parametrize(
    ("volumes", "message"),
    [
        ((HideVolume("a", "sphere", radius=1.0), HideVolume("a", "sphere", radius=2.0)), "unique"),
        ((HideVolume("a", "sphere", anchor=(99,), radius=1.0),), "99"),
    ],
)
def test_config_checks_volumes(salt_config, volumes, message):
    from dataclasses import replace

    with pytest.raises(ValueError, match=message):
        replace(salt_config, hide_volumes=volumes).validate()


def test_fractional_volume_needs_a_cell_in_the_config(tmp_path):
    import ase.io

    from physics_manim.core.config import SceneConfig, Source

    path = tmp_path / "water.xyz"
    ase.io.write(path, molecule("H2O"))
    config = SceneConfig(
        Source.from_file(path),
        hide_volumes=(HideVolume("c", "sphere", frame="fractional", radius=0.5),),
    )
    with pytest.raises(ValueError, match="fractional"):
        config.validate()


# --- the manimgl mobject ------------------------------------------------------------------------


def _salt():
    from physics_manim.core.lattice import closed_cell

    return closed_cell(Model.from_ase(bulk("NaCl", "rocksalt", a=5.64, cubic=True)))


def test_masked_sites_and_their_bonds_are_not_drawn():
    from physics_manim.core.style import Style, StyleLayer
    from physics_manim.gl import Structure

    model = _salt()
    centre = model.nearest(model.centre())
    keep = HideVolume("cluster", "sphere", anchor=(centre,), radius=2.9, invert=True)
    shown_all = StyleLayer(species={"default": Style(visible=True)})  # "show all" is a style
    crystal = Structure(model, style=shown_all, volumes=(keep,))
    drawn = {i for i, m in crystal.atoms.items() if m.get_all_points().size}
    assert drawn == {centre} | {n.id for n in model.neighbor_shells(centre, 1)[0].neighbors}
    for key, bond in crystal.bonds.items():
        assert bool(bond.get_all_points().size) == (key[0] in drawn and key[1] in drawn)
    off = Structure(model, volumes=(HideVolume("cluster", "sphere", radius=2.9, active=False),))
    assert all(m.get_all_points().size for m in off.atoms.values())


def test_changing_volumes_swaps_only_the_crossed_sites():
    from physics_manim.gl import Structure

    model = _salt()
    small = HideVolume("ball", "sphere", center=tuple(model.centre()), radius=1.0)
    crystal = Structure(model, volumes=(small,))
    big = HideVolume("ball", "sphere", center=tuple(model.centre()), radius=3.0)
    change = crystal.replace_model(model, (big,))
    newly = covered(model, [big]) - covered(model, [small])
    assert set(change["new_sites"]) == newly and newly
    crystal.commit(change)
    assert crystal.masked == covered(model, [big])
    assert all(not crystal.atom(i).get_all_points().size for i in newly)


def test_from_config_can_start_where_the_animation_starts(salt_config):
    from dataclasses import replace

    from physics_manim.gl import Structure

    ball = HideVolume(
        "ball", "sphere", center=(2.82, 2.82, 2.82), radius=1.0, start={"radius": 9.0}
    )
    config = replace(salt_config, hide_volumes=(ball,))
    assert len(Structure.from_config(config).masked) == 1
    assert len(Structure.from_config(config, start=True).masked) == len(config.structure().sites)


def test_outline_in_scene_coordinates():
    from physics_manim.gl import Structure

    model = _salt()
    crystal = Structure(model, scale=0.5)
    ball = HideVolume("ball", "sphere", center=tuple(model.centre()), radius=2.0)
    outline = crystal.volume_outline(ball)
    assert len(outline.submobjects) == 3
    norms = np.linalg.norm(outline.get_all_points(), axis=1)  # radius 2 Å * 0.5; chords inside
    assert norms.max() <= 1 + 1e-6 and norms.min() >= np.cos(np.pi / 48) - 1e-6


# --- round 10 -------------------------------------------------------------------------------------


def test_zero_size_is_an_empty_volume():
    nothing = HideVolume("seed", "sphere", center=(5.0, 0, 0), radius=0.0)
    assert covered(line(), [nothing]) == set()  # not even the atom at its centre
    assert len(covered(line(), [HideVolume("all", "box", half_sides=(0, 9, 9), invert=True)])) == 11
    grow = HideVolume("grow", "sphere", center=(5.0, 0, 0), radius=2.0, start={"radius": 0.0})
    assert covered(line(), [grow.at(0)]) == set() and covered(line(), [grow]) == {3, 4, 5, 6, 7}


def test_fractional_frame_needs_a_cell_of_full_rank():
    slab = Model(
        (Site(0, "C", (0.0, 0.0, 0.0)), Site(1, "C", (1.0, 1.0, 0.0))),
        cell=((2.0, 0.0, 0.0), (0.0, 2.0, 0.0), (0.0, 0.0, 0.0)),
        pbc=(True, True, False),
    )
    with pytest.raises(ValueError, match="full cell"):
        covered(slab, [HideVolume("f", "sphere", frame="fractional", radius=0.3)])
    with pytest.raises(ValueError, match="full cell"):  # switched off, still not meaningful
        covered(slab, [HideVolume("f", "sphere", frame="fractional", radius=0.3, active=False)])
    assert covered(slab, [HideVolume("a", "sphere", radius=0.5)]) == {0}
