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
    change = crystal.replace_model(model, [big])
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


# --- MoveHideVolume -------------------------------------------------------------------------------


@pytest.fixture
def scene():
    from manimlib import Scene

    return Scene(skip_animations=True)


def _picture(scene):
    for mob in scene.mobjects:
        mob.update(0)
    scene.camera.capture(*scene.render_groups)
    return np.asarray(scene.camera.get_image(), dtype=int)


def _differ(a, b) -> int:
    return int((np.abs(a - b).max(axis=-1) > 5).sum())


def _cluster(salt_config):
    from dataclasses import replace

    centre = salt_config.structure().nearest(salt_config.structure().centre(), "Cl")
    ball = HideVolume(
        "cluster", "sphere", anchor=(centre,), radius=3.0, invert=True, start={"radius": 20.0}
    )
    return replace(salt_config, hide_volumes=(ball,))


def test_move_needs_the_start_state(salt_config):
    from physics_manim.gl import Structure
    from physics_manim.gl.animations import MoveHideVolume

    config = _cluster(salt_config)
    with pytest.raises(ValueError, match="start state"):
        MoveHideVolume(Structure.from_config(config), "cluster")
    with pytest.raises(ValueError, match="no hide volume"):
        MoveHideVolume(Structure.from_config(config, start=True), "other")


def test_move_starts_and_ends_on_the_configured_states(scene, salt_config):
    from physics_manim.gl import Structure
    from physics_manim.gl.animations import MoveHideVolume

    config = _cluster(salt_config)
    scene.frame.reorient(-28, 72)
    crystal = Structure.from_config(config, start=True, frame=scene.frame)
    scene.add(crystal)
    before = _picture(scene)
    move = MoveHideVolume(crystal, "cluster", show_outline=True)
    move.begin()
    move.interpolate(0.0)
    assert _differ(_picture(scene), before) == 0  # the first frame is the start state
    move.interpolate(1.0)
    last = _picture(scene)
    move.finish()
    move.clean_up_from_scene(scene)
    after = _picture(scene)
    assert _differ(after, last) == 0  # no jump at the end
    scene.remove(crystal)
    scene.add(Structure.from_config(config, frame=scene.frame))
    assert _differ(_picture(scene), after) == 0  # the end is the saved state
    assert crystal.masked == covered(config.structure(), config.hide_volumes)


def _opacity(mob) -> float:
    parts = [m for m in mob.get_family() if m.has_points()]
    return max((float(m.get_opacity()) for m in parts), default=0.0)


def test_sites_vanish_in_the_order_the_boundary_passes(scene):
    from physics_manim.gl import Structure
    from physics_manim.gl.animations import MoveHideVolume

    grow = HideVolume("grow", "sphere", center=(0.0, 0, 0), radius=10.5, start={"radius": 0.0})
    crystal = Structure(line(), volumes=(grow,), start_volumes=True)
    scene.add(crystal)
    atoms = dict(crystal.atoms)  # drawn now; they fade out in place
    move = MoveHideVolume(crystal, "grow", rate_func=lambda a: a, fade=0.02)
    move.begin()
    gone = {}
    for alpha in np.linspace(0, 1, 401):
        move.interpolate(alpha)
        for i, mob in atoms.items():
            if i not in gone and _opacity(mob) < 0.5:
                gone[i] = alpha
    assert sorted(gone, key=gone.get) == list(range(11))  # nearest first
    assert gone[5] == pytest.approx(5 / 10.5, abs=0.02)  # when the radius reaches 5 Å


def test_a_pass_through_hides_and_shows_again(scene):
    from physics_manim.gl import Structure
    from physics_manim.gl.animations import MoveHideVolume

    one = Model((Site(0, "C", (0.0, 0.0, 0.0)),))
    sweep = HideVolume(
        "sweep", "box", center=(4.0, 0, 0), half_sides=(1, 1, 1), start={"center": (-4.0, 0, 0)}
    )
    crystal = Structure(one, volumes=(sweep,), start_volumes=True)
    scene.add(crystal)
    atom = crystal.atom(0)
    move = MoveHideVolume(crystal, "sweep", rate_func=lambda a: a, fade=0.05)
    move.begin()
    seen = []
    for alpha in np.linspace(0, 1, 201):
        move.interpolate(alpha)
        seen.append(_opacity(atom))
    seen = np.array(seen)
    assert seen[0] == 1 and seen[-1] == 1 and seen[100] < 0.05  # hidden while the box is on it
    move.finish()
    move.clean_up_from_scene(scene)
    assert crystal.atom(0) is atom and _opacity(atom) == 1


def test_turning_back_ends_where_the_rate_function_leaves_it(scene):
    from manimlib import there_and_back

    from physics_manim.gl import Structure
    from physics_manim.gl.animations import MoveHideVolume

    grow = HideVolume("grow", "sphere", center=(0.0, 0, 0), radius=10.5, start={"radius": 0.0})
    crystal = Structure(line(), volumes=(grow,), start_volumes=True)
    scene.add(crystal)
    move = MoveHideVolume(crystal, "grow", rate_func=there_and_back)
    move.begin()
    move.interpolate(0.5)
    assert _opacity(crystal.atom(3)) < 0.05  # the ball is at its largest
    move.interpolate(1.0)
    move.finish()
    move.clean_up_from_scene(scene)
    assert crystal.masked == set() and _opacity(crystal.atom(3)) == 1  # back at the start


def test_only_the_resulting_visibility_counts(scene):
    from physics_manim.core.style import Style, StyleLayer
    from physics_manim.gl import Structure
    from physics_manim.gl.animations import MoveHideVolume

    model = line()
    shrink = HideVolume("shrink", "sphere", center=(5.0, 0, 0), radius=0.0, start={"radius": 9.0})
    keep = HideVolume("keep", "box", center=(8.0, 0, 0), half_sides=(1.5, 1, 1))  # 7, 8, 9
    style = StyleLayer(sites={2: Style(visible=False)})
    crystal = Structure(model, style=style, volumes=(shrink, keep), start_volumes=True)
    scene.add(crystal)
    move = MoveHideVolume(crystal, "shrink")
    move.begin()  # the schedule is made when the animation begins
    appearing = {i for i, m in crystal.atoms.items() if any(p is m for p in move.preadd)}
    new = {i for i, m in move.change["new_sites"].items() if any(p is m for p in move.preadd)}
    assert appearing == set() and new == {0, 1, 3, 4, 5, 6, 10}  # not 2 (style), 7-9 (box)
    bonds = {k for k, m in move.change["new_bonds"].items() if any(p is m for p in move.preadd)}
    assert all(not ({k[0], k[1]} & {2, 7, 8, 9}) for k in bonds) and bonds


# --- round 11 -------------------------------------------------------------------------------------


def test_an_atom_hidden_mid_pass_hides_nothing_behind_it(scene):
    """A part faded out still writes depth; it must not cut a hole in the atom behind."""
    from physics_manim.gl import Structure
    from physics_manim.gl.animations import MoveHideVolume

    pair = Model((Site(0, "C", (0.0, 0.0, 1.0)), Site(1, "C", (0.0, 0.0, -1.0))))
    sweep = HideVolume(
        "sweep", "sphere", center=(4.0, 0, 1.0), radius=0.8, start={"center": (-4.0, 0, 1.0)}
    )
    scene.frame.reorient(0, 0)  # the camera on +z: site 0 in front of site 1
    crystal = Structure(pair, volumes=(sweep,), start_volumes=True, frame=scene.frame)
    scene.add(crystal)
    move = MoveHideVolume(crystal, "sweep", rate_func=lambda a: a, fade=0.05)
    move.begin()
    move.interpolate(0.5)  # the sphere is on site 0
    during = _picture(scene)
    scene.remove(crystal)
    mid = Structure(pair, volumes=(sweep.at(0.5),), frame=scene.frame)
    assert mid.masked == {0}
    scene.add(mid)
    assert _differ(during, _picture(scene)) == 0


def test_parts_shown_later_take_the_scenes_depth_test(salt_config):
    from manimlib import ThreeDScene

    from physics_manim.core.style import Style, StyleLayer
    from physics_manim.gl import Structure
    from physics_manim.gl.animations import MoveHideVolume

    config = _cluster(salt_config)
    config = type(config)(
        **{**config.__dict__, "style": StyleLayer(species={"default": Style(outline="solid")})}
    )
    scene = ThreeDScene(skip_animations=True, camera_config={"resolution": (480, 270)})
    crystal = Structure.from_config(config, start=True, frame=scene.frame)
    scene.add(crystal)
    shrink = HideVolume(
        "cluster",
        "sphere",
        anchor=crystal.volume("cluster").anchor,
        radius=3.0,
        invert=True,
        start={"radius": 0.5},
    )  # grows: parts appear
    crystal.volumes = (shrink,)
    crystal.volume_states = {"cluster": crystal.volume_states["cluster"]}
    scene.play(MoveHideVolume(crystal, "cluster", start={"radius": 20.0}))
    assert all(part.depth_test for part in crystal.get_family())


def test_play_rate_func_moves_the_volume():
    from manimlib import linear

    from physics_manim.gl import Structure
    from physics_manim.gl.animations import MoveHideVolume

    one = Model((Site(0, "C", (1.0, 0.0, 0.0)),))
    grow = HideVolume("grow", "sphere", radius=4.0, start={"radius": 0.0})
    for given in ("init", "play"):
        crystal = Structure(one, volumes=(grow,), start_volumes=True)
        if given == "init":
            move = MoveHideVolume(crystal, "grow", rate_func=linear, fade=0.02)
        else:
            move = MoveHideVolume(crystal, "grow", fade=0.02)
            move.update_rate_info(rate_func=linear)  # what Scene.play(rate_func=...) does
        move.begin()
        move.interpolate(0.28)  # linear: the radius passed 1 Å at 0.25
        assert _opacity(crystal.atom(0)) == 0, given


def test_lists_interpolate_like_tuples():
    volume = HideVolume("v", "sphere", center=[0, 0, 0], radius=1, start={"radius": 0})
    assert volume.center == (0, 0, 0) and volume.at(0.5).radius == 0.5
    box = HideVolume("b", "box", half_sides=[1, 1, 1], start={"half_sides": [2, 2, 2]})
    assert box.at(0.5).half_sides == (1.5, 1.5, 1.5)
