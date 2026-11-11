"""Studio (F6): document edits with undo, and the view built from the same config."""

import itertools
import shutil
from dataclasses import replace

import ase.io
import numpy as np
import pytest
from ase.build import bulk, molecule
from ase.data import chemical_symbols
from manimlib import Camera

from physics_manim.core import config as configs
from physics_manim.core.axes import LocalAxes
from physics_manim.core.elements import table_position
from physics_manim.gl import Structure
from physics_manim.studio import document as doc
from physics_manim.studio.document import Document
from physics_manim.studio.viewport import Viewport, as_in_3d_scene, film_camera


@pytest.fixture
def poscar(tmp_path):
    path = tmp_path / "POSCAR"
    ase.io.write(path, bulk("C", "diamond", a=3.567, cubic=True), format="vasp")
    return path


@pytest.fixture
def xyz(tmp_path):
    path = tmp_path / "water.xyz"
    ase.io.write(path, molecule("H2O"))
    return path


def _every_edit(config):
    """The acceptance list (PLAN F6 #1) as edits: each a function of the current config."""
    return [
        lambda c: doc.set_visible(c, [0, 1], False),
        lambda c: doc.make_vacancies(c, [2]),
        lambda c: doc.substitute(c, [3], "N"),
        lambda c: doc.set_bond_scale(c, 1.3),
        lambda c: doc.set_bond_scale(c, 1.1, "N-C"),
        lambda c: doc.hide_bonds(c, doc.bonds_within(c, [4, 5, 6, 7])[:1]),
        lambda c: doc.set_style(c, "species", ["C"], color=(0.2, 0.4, 0.9), radius=0.4),
        lambda c: doc.set_style(c, "sites", [5], color=(1.0, 0.5, 0.0)),
    ]


@pytest.mark.parametrize("fixture", ["poscar", "xyz"])
def test_edits_saved_to_yaml_give_the_same_scene(fixture, request, tmp_path):
    path = request.getfixturevalue(fixture)
    document = Document.open(path)
    edits = _every_edit(document.config)
    if fixture == "xyz":  # three atoms: keep the edits that fit, on IDs that exist
        edits = [
            lambda c: doc.set_visible(c, [1], False),
            lambda c: doc.make_vacancies(c, [2]),
            lambda c: doc.substitute(c, [0], "S"),
            lambda c: doc.set_bond_scale(c, 1.3),
            lambda c: doc.set_style(c, "species", ["S"], color=(0.9, 0.9, 0.2), radius=0.5),
        ]
    for edit in edits:
        document.apply(edit(document.config))
    document.save(tmp_path / "scene.yaml")
    loaded = configs.load(tmp_path / "scene.yaml")
    assert loaded == document.config
    model = loaded.structure()
    assert model == document.config.structure()  # species, vacancies, IDs
    sheet = loaded.style_sheet()
    for site in model.sites:  # visibility and style per site
        assert sheet.site(site) == document.config.style_sheet().site(site)
    assert not document.dirty


def test_every_edit_undoes_and_redoes(poscar):
    document = Document.open(poscar)
    states = [document.config]
    for edit in _every_edit(document.config):
        document.apply(edit(document.config))
        states.append(document.config)
    assert len(set(map(id, states))) == len(states)  # each edit made a new state
    for state in reversed(states[:-1]):
        assert document.undo()
        assert document.config == state
    assert not document.undo()
    for state in states[1:]:
        assert document.redo()
        assert document.config == state
    assert not document.redo()


def test_new_edit_after_undo_drops_the_redo_branch(poscar):
    document = Document.open(poscar)
    document.apply(doc.make_vacancies(document.config, [0]))
    document.undo()
    document.apply(doc.make_vacancies(document.config, [1]))
    assert not document.redo()
    assert [e.site for e in document.config.edits] == [1]


def test_dragged_value_is_one_undo_step(poscar):
    document = Document.open(poscar)
    start = document.config
    for scale in (1.2, 1.25, 1.3):
        document.show(doc.set_bond_scale(document.config, scale))
    assert document.config.bonds.scale == 1.3 and len(document.history) == 1
    document.commit()
    assert len(document.history) == 2
    document.undo()
    assert document.config == start


def test_showing_a_site_again_leaves_no_override(poscar):
    document = Document.open(poscar)
    hidden = doc.set_visible(document.config, [0], False)
    assert hidden.style.sites[0].visible is False
    assert 0 not in doc.set_visible(hidden, [0], True).style.sites
    # hidden for the whole element: showing one site needs its own override
    all_hidden = doc.set_style(document.config, "species", ["C"], visible=False)
    assert doc.set_visible(all_hidden, [0], True).style.sites[0].visible is True


def test_bond_edits(poscar):
    config = Document.open(poscar).config
    key = doc.bonds_within(config, range(8))[0]
    hidden = doc.hide_bonds(config, [key])
    assert key not in [b.key for b in hidden.structure().bonds(hidden.bonds)]
    assert doc.show_bonds(hidden, key[:2]).bonds.hidden == ()
    manual = doc.add_bond(config, 0, 7)
    assert (0, 7, (0, 0, 0)) in [b.key for b in manual.structure().bonds(manual.bonds)]
    assert doc.hide_bonds(manual, [(7, 0, (0, 0, 0))]).bonds.manual == ()


def test_vacancy_needs_an_atom(poscar):
    config = doc.make_vacancies(Document.open(poscar).config, [0])
    with pytest.raises(ValueError, match="atom"):
        doc.make_vacancies(config, [0])
    assert doc.restore(config, [0]).edits == ()


def test_another_frame_of_the_file(tmp_path):
    path = tmp_path / "steps.xyz"
    first, second = molecule("H2O"), molecule("H2O")
    second.positions[0] += (0, 0, 0.5)
    ase.io.write(path, [first, second])
    document = Document.open(path, frame=0)
    document.apply(doc.set_source(document.config, "xyz", 1))
    assert document.config.source.format == "xyz" and document.config.source.frame == 1
    assert np.allclose(document.config.structure().site(0).position, second.positions[0])


def test_periodic_table_positions():
    places = {table_position(z) for z in range(1, 119)}
    assert len(places) == 118
    named = {s: table_position(z) for z, s in enumerate(chemical_symbols) if z}
    assert named["C"] == (1, 13) and named["Fe"] == (3, 7) and named["Hf"] == (5, 3)
    assert named["La"] == (8, 3) and named["Lu"] == (8, 17) and named["Lr"] == (9, 17)
    assert named["Og"] == (6, 17)


# --- view -------------------------------------------------------------------------------------


def _same(a, b) -> bool:
    """The same picture: multisampled edges may round a level apart between renders."""
    return int(np.abs(a.astype(int) - b.astype(int)).max()) <= 2


@pytest.fixture
def view():
    return Viewport(Camera(**film_camera(resolution=(480, 270))))


def test_click_picks_the_atom_in_front(view, tmp_path):
    path = tmp_path / "pair.xyz"
    ase.io.write(path, molecule("H2"))  # along z
    view.show(Document.open(path).config)
    view.frame.reorient(0, 0)  # camera on +z, looking down
    front = max(view.structure.model.sites, key=lambda s: s.position[2]).id
    assert view.pick(0.0, 0.0) == front
    assert view.pick(0.9, 0.9) is None


def test_click_on_a_site_hits_it(view, poscar):
    config = Document.open(poscar).config
    view.show(config)
    view.home()
    for site in view.structure.model.sites:
        x, y, _, _ = view.project(view.structure.site_point(site.id))
        hit = view.pick(x, y)
        # the site itself, or one drawn in front of it
        depth = view.project(view.structure.site_point(hit))[2]
        assert hit == site.id or depth > view.project(view.structure.site_point(site.id))[2]
    hidden = doc.set_visible(config, [0], False)
    view.show(hidden)
    x, y, _, _ = view.project(view.structure.site_point(0))
    assert view.pick(x, y) != 0


@pytest.mark.parametrize("site", [0, 5])
def test_click_matches_the_picture(view, poscar, site):
    """Paint one atom red, find it in the rendered picture, click there (bonds hidden: their
    halves take the colours of their ends)."""
    config = doc.set_style(Document.open(poscar).config, "sites", [site], color=(1.0, 0.0, 0.0))
    config = doc.set_style(config, "bonds", ["default"], visible=False)
    view.show(config)
    view.home()
    image = view.image().astype(int)
    red = (image[..., 0] > 120) & (image[..., 1] < 60) & (image[..., 2] < 60)
    rows, cols = np.nonzero(red)
    assert len(rows) > 20
    height, width = red.shape
    x, y = 2 * (cols.mean() + 0.5) / width - 1, 1 - 2 * (rows.mean() + 0.5) / height
    assert view.pick(x, y) == site


def test_saved_yaml_renders_as_the_editor(view, poscar, tmp_path):
    document = Document.open(poscar)
    for edit in _every_edit(document.config):
        document.apply(edit(document.config))
    view.show(document.config)
    view.home()
    editor = view.image()
    document.save(tmp_path / "scene.yaml")
    crystal = Structure.from_config(configs.load(tmp_path / "scene.yaml"), frame=view.frame)
    as_in_3d_scene(crystal)
    view.structure = crystal
    assert _same(view.image(), editor)
    assert (editor != editor[0, 0]).any()  # something was drawn


def test_render_shows_edits(view, poscar):
    config = Document.open(poscar).config
    view.show(config)
    view.home()
    before = view.image()
    view.show(replace(config, style=doc.set_visible(config, range(8), False).style))
    assert not np.array_equal(view.image(), before)


# --- round 9 ----------------------------------------------------------------------------------


def test_render_leaves_the_bound_framebuffer(view, poscar):
    """The GUI sharing the context must keep drawing into its own framebuffer."""
    import OpenGL.GL as gl

    view.show(Document.open(poscar).config)
    ctx = view.camera.ctx
    gui = ctx.framebuffer(color_attachments=ctx.texture((8, 8), 4))
    gui.use()
    before = gl.glGetIntegerv(gl.GL_DRAW_FRAMEBUFFER_BINDING)
    for draw in (view.render, view.image):  # reading the picture back too
        draw()
        assert gl.glGetIntegerv(gl.GL_DRAW_FRAMEBUFFER_BINDING) == before == gui.glo
        assert gl.glGetIntegerv(gl.GL_READ_FRAMEBUFFER_BINDING) == gui.glo
        assert tuple(gl.glGetIntegerv(gl.GL_VIEWPORT)) == (0, 0, 8, 8)


def test_click_beside_a_cube_corner_misses(view, tmp_path):
    path = tmp_path / "one.xyz"
    ase.io.write(path, molecule("CH4")[:1])
    config = doc.set_style(Document.open(path).config, "species", ["C"], shape="cube", radius=1.0)
    view.show(config)
    view.frame.reorient(0, 0)
    assert view.pick(0.0, 0.0) == 0
    image = view.image()
    height, width = image.shape[:2]
    x, y = 0.05625, 0.0
    pixel = image[int((1 - y) / 2 * height), int((x + 1) / 2 * width)]
    assert (pixel == image[0, 0]).all()  # background there (as in a corner) ...
    assert view.pick(x, y) is None  # ... and no pick


def test_frame_with_other_atoms_keeps_no_references(tmp_path):
    path = tmp_path / "steps.xyz"
    first, second = molecule("H2O"), molecule("H2O")
    second.numbers[[0, 1]] = second.numbers[[1, 0]]  # O and H swap places in the list
    ase.io.write(path, [first, second])
    config = Document.open(path, frame=0).config
    edited = doc.substitute(config, [0], "S")
    with pytest.raises(ValueError, match="other atoms"):
        doc.set_source(edited, "xyz", 1)
    assert doc.set_source(config, "xyz", 1).source.frame == 1  # nothing refers to a site


@pytest.mark.parametrize("reps", [(-1, 1, 1), (0, 1, 1), (1.9, 1, 1), (1, 1)])
def test_supercell_must_be_three_positive_integers(poscar, reps):
    config = replace(Document.open(poscar).config, supercell=reps)
    with pytest.raises(ValueError, match="supercell"):
        config.validate()


@pytest.mark.parametrize("scale", [-1.0, 0.0, float("nan"), float("inf"), True])
def test_bond_scale_must_be_positive_and_finite(poscar, scale, tmp_path):
    document = Document.open(poscar)
    with pytest.raises(ValueError, match="bond"):
        doc.set_bond_scale(document.config, scale)
    with pytest.raises(ValueError, match="bond"):
        doc.set_bond_scale(document.config, scale, "C-C")
    document.save(tmp_path / "scene.yaml")
    text = (tmp_path / "scene.yaml").read_text(encoding="utf-8")
    (tmp_path / "bad.yaml").write_text(text.replace("scale: 1.18", f"scale: {scale}"))
    with pytest.raises(ValueError, match="bond"):
        configs.load(tmp_path / "bad.yaml")


def test_reversed_manual_bond_is_removed(poscar):
    config = Document.open(poscar).config
    rules = replace(config.bonds, manual=((7, 0, (0, 0, 0)), (3, 1, (1, 0, 0))))
    config = replace(config, bonds=rules)
    hidden = doc.hide_bonds(config, [(0, 7, (0, 0, 0)), (1, 3, (-1, 0, 0))])
    assert hidden.bonds.manual == ()
    shown = doc.show_bonds(hidden, range(8))
    assert shown.bonds.manual == () and shown.bonds.hidden == ()
    assert doc.add_bond(config, 0, 7).bonds.manual == config.bonds.manual


def test_preview_of_the_current_state_is_not_a_change(poscar):
    document = Document.open(poscar)
    document.save(poscar.with_suffix(".yaml"))
    document.show(document.config)
    assert not document.dirty
    document.show(doc.set_bond_scale(document.config, 1.3))
    document.show(doc.set_bond_scale(document.config, 1.18))  # dragged back
    assert not document.dirty


def test_view_matches_a_three_d_scene(poscar):
    """The view and a film scene (manimgl ThreeDScene.add) draw the same picture."""
    from manimlib import ThreeDScene

    config = doc.make_vacancies(Document.open(poscar).config, [0])
    scene = ThreeDScene(skip_animations=True, camera_config={"resolution": (480, 270)})
    scene.add(Structure.from_config(config, frame=scene.frame))
    view = Viewport(Camera(**film_camera(resolution=(480, 270))))
    view.projection = "perspective"  # The film camera remains ManimGL's perspective camera.
    view.show(config)
    view.frame.become(scene.frame)
    with scene.camera.ctx:  # each camera renders and reads in its own context
        scene.update_frame(0, force_draw=True)
        film = np.asarray(scene.camera.get_image())
    assert (film != film[0, 0]).any()  # the crystal is in the picture
    assert _same(view.image(), film)


# --- round 10 ---------------------------------------------------------------------------------


def test_source_beside_the_config_folder_is_relative(tmp_path):
    data, scenes = tmp_path / "data", tmp_path / "scenes"
    data.mkdir()
    scenes.mkdir()
    ase.io.write(data / "POSCAR", bulk("C", "diamond", a=3.567, cubic=True), format="vasp")
    document = Document.open(data / "POSCAR")
    document.save(scenes / "scene.yaml")
    assert "path: ../data/POSCAR" in (scenes / "scene.yaml").read_text(encoding="utf-8")
    moved = tmp_path / "moved"  # the project folder, elsewhere
    for folder in ("data", "scenes"):
        shutil.copytree(tmp_path / folder, moved / folder)
    assert configs.load(moved / "scenes" / "scene.yaml").source.path == moved / "data" / "POSCAR"


def test_volume_anchor_keeps_the_frame(tmp_path):
    from physics_manim.core.volumes import HideVolume

    path = tmp_path / "steps.xyz"
    first, second = molecule("H2O"), molecule("H2O")
    second.numbers[[0, 1]] = second.numbers[[1, 0]]
    ase.io.write(path, [first, second])
    config = Document.open(path, frame=0).config
    anchored = replace(config, hide_volumes=(HideVolume("v", "sphere", anchor=(0,), radius=1.0),))
    with pytest.raises(ValueError, match="volume anchors"):
        doc.set_source(anchored, "xyz", 1)


def test_shared_camera_leaves_the_gui_framebuffer_bound():
    """Made inside a GUI's context (here a standalone one standing in for it), the camera must
    not leave its own framebuffer bound: the GUI would draw its window into the camera."""
    import moderngl
    import OpenGL.GL as gl

    from physics_manim.studio.viewport import SharedCamera

    gui = moderngl.create_standalone_context()
    with gui:
        window = gui.framebuffer(color_attachments=gui.texture((8, 8), 4))
        window.use()
        camera = SharedCamera(**film_camera(resolution=(64, 36)))
        assert gl.glGetIntegerv(gl.GL_FRAMEBUFFER_BINDING) == window.glo
        assert camera.ctx.fbo is not None


# --- hide volumes (F6b) -----------------------------------------------------------------------


def test_volume_edits_undo_and_save(poscar, tmp_path):
    from physics_manim.core.volumes import covered

    document = Document.open(poscar)
    model = document.config.structure()
    document.apply(doc.add_volume(document.config, "sphere", [0, 1]))
    ball = document.config.hide_volumes[0]
    spread = np.linalg.norm(np.subtract(model.site(0).position, model.site(1).position)) / 2
    assert ball.name == "sphere 1" and ball.anchor == (0, 1)
    assert ball.radius == pytest.approx(max(4.0, spread + 1.0))
    document.apply(doc.add_volume(document.config, "box"))  # no selection: at the centre
    box = document.config.hide_volumes[1]
    assert box.anchor == () and np.allclose(box.center, model.centre())
    document.apply(doc.set_volume(document.config, "sphere 1", radius=6.0))
    document.apply(doc.set_volume_start(document.config, "sphere 1"))
    document.apply(doc.set_volume(document.config, "sphere 1", radius=1.6, invert=True))
    ball = document.config.hide_volumes[0]
    assert ball.start == {"radius": 6.0, "rotation": (0.0, 0.0, 0.0)}  # no centre: anchored
    document.apply(doc.remove_volume(document.config, "box 1"))
    assert [v.name for v in document.config.hide_volumes] == ["sphere 1"]
    document.save(tmp_path / "scene.yaml")
    loaded = configs.load(tmp_path / "scene.yaml")
    assert loaded == document.config
    assert covered(loaded.structure(), loaded.hide_volumes)  # the cut is there
    steps = 0
    while document.undo():
        steps += 1
    assert steps == 6 and document.config.hide_volumes == ()


def test_editor_start_view_matches_the_animation_start(view, poscar):
    config = doc.add_volume(Document.open(poscar).config, "sphere", [0])
    config = doc.set_volume_start(doc.set_volume(config, "sphere 1", radius=9.0), "sphere 1")
    config = doc.set_volume(config, "sphere 1", radius=1.0, invert=True)
    view.show(config, start=True)
    assert view.structure.masked == set()  # 9 Å around site 0, inverted: nothing outside
    view.show(config)
    assert view.structure.masked and 0 not in view.structure.masked


# --- F6c: speed, the picture filling the panel, selecting bonds and volumes -------------------


def test_template_surfaces_are_manimgl_ones():
    """Spheres and bond cylinders are copies of a unit surface: the same points (to float32),
    the same triangles, and a copy does not change the template."""
    from manimlib import Line3D, Sphere

    from physics_manim.gl.structure import _cylinder, _sphere, _unit

    for radius, centre in [(0.37, (1.0, -2.0, 0.5)), (1.3, (0.0, 0.0, 0.0))]:
        made = Sphere(radius=radius, resolution=(24, 12), color="#FF0000").move_to(centre)
        copied = _sphere(radius, centre, "#FF0000")
        for key in ("point", "du_point", "dv_point", "rgba"):
            assert np.abs(made.data[key] - copied.data[key]).max() < 1e-6
        assert (made.triangle_indices == copied.triangle_indices).all()
    for p0, p1 in [((0.3, 1.0, -0.2), (1.5, -0.7, 0.9)), ((0, 0, 0), (0, 0, -2.0))]:
        p0, p1 = np.array(p0, dtype=float), np.array(p1, dtype=float)
        made = Line3D(p0, p1, width=0.16, resolution=(12, 2))
        copied = _cylinder(p0, p1, 0.08)
        for key in ("point", "du_point", "dv_point"):
            assert np.abs(made.data[key] - copied.data[key]).max() < 1e-6
    template = _unit("sphere", (24, 12)).data["point"].copy()
    _sphere(5.0, (9.0, 9.0, 9.0), "#00FF00").shift((1.0, 0.0, 0.0))
    assert (_unit("sphere", (24, 12)).data["point"] == template).all()


def _changes():
    """Edits a drag makes, one after another: each view takes over the parts it can."""
    gradient = ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0))
    return [
        lambda c: doc.set_style(c, "species", ["C"], color=(0.2, 0.4, 0.9)),  # repaint
        lambda c: doc.set_style(c, "species", ["C"], radius=0.42),  # new sites
        lambda c: doc.set_bond_scale(c, 1.3),  # more bonds
        lambda c: doc.set_style(c, "bonds", ["C-C"], color=gradient),  # stops: new pieces
        lambda c: doc.set_style(c, "bonds", ["C-C"], color=((0.0, 1.0, 0.0), (1.0, 1.0, 0.0))),
        lambda c: doc.make_vacancies(c, [2]),
        lambda c: doc.add_volume(c, "sphere", [0]),
        lambda c: doc.set_volume(c, "sphere 1", radius=1.0),
        lambda c: doc.set_style(c, "species", ["C"], opacity=0.5),  # see-through: draw order
        lambda c: doc.set_visible(c, [1], False),
    ]


def test_view_taking_over_parts_draws_what_a_new_build_draws(view, poscar):
    config = Document.open(poscar).config
    view.show(config)
    view.home()
    for change in _changes():
        config = change(config)
        before = view.structure
        view.show(config)
        assert not before.submobjects  # the old structure let go of its parts
        assert all(part.parents == [view.structure] for part in view.structure.submobjects)
        fresh = Viewport(Camera(**film_camera(resolution=(480, 270))))
        fresh.show(config)
        fresh.frame.become(view.frame)
        assert _same(view.image(), fresh.image()), change
        assert len(view.structure.get_family()) == len(fresh.structure.get_family())


def test_a_mask_change_rebuilds_only_the_sites_it_flips(poscar):
    config = Document.open(poscar).config
    config = doc.add_volume(config, "sphere", [0])
    config = doc.set_volume(config, "sphere 1", radius=0.1)  # only site 0 inside
    first = Structure.from_config(config)
    kept = dict(first.atoms)
    smaller = doc.set_volume(config, "sphere 1", radius=0.0)  # site 0 back, nothing else
    second = Structure.from_config(smaller, reuse=first)
    assert [i for i in second.atoms if second.atoms[i] is not kept[i]] == [0]


def test_volume_placed_centred_and_anchored(poscar):
    config = Document.open(poscar).config
    model = config.structure()
    config = doc.add_volume(config, "box")  # at the structure's centre
    config = doc.place_volume(config, "box 1", (1.0, 2.0, 3.0))
    assert config.hide_volumes[0].center == (1.0, 2.0, 3.0)
    config = doc.centre_volume(config, "box 1", [0, 1])
    mean = np.mean([model.site(i).position for i in (0, 1)], axis=0)
    assert np.allclose(config.hide_volumes[0].center, mean)
    config = doc.set_volume(config, "box 1", start={"center": (0.0, 0.0, 0.0)})
    config = doc.anchor_volume(config, "box 1", [3, 1])
    volume = config.hide_volumes[0]
    assert volume.anchor == (1, 3) and volume.start is None  # the anchor decides the centre
    with pytest.raises(ValueError, match="anchor"):
        doc.place_volume(config, "box 1", (0.0, 0.0, 0.0))
    config = doc.centre_volume(config, "box 1", [0])  # drops the anchor
    volume = config.hide_volumes[0]
    assert volume.anchor == () and np.allclose(volume.center, model.site(0).position)
    # in cell fractions: the same point, written as fractions; no anchor
    config = doc.set_volume(config, "box 1", frame="fractional", center=(0.5, 0.5, 0.5))
    config = doc.place_volume(config, "box 1", model.site(1).position)
    cell = np.array(model.cell)
    assert np.allclose(np.array(config.hide_volumes[0].center) @ cell, model.site(1).position)
    with pytest.raises(ValueError, match="Å"):
        doc.anchor_volume(config, "box 1", [0])


def test_click_on_a_bond_selects_it(view, tmp_path):
    path = tmp_path / "pair.xyz"
    ase.io.write(path, molecule("N2"))
    config = Document.open(path).config
    view.show(config)
    view.home()
    view.look_along(0, 1)  # the molecule lies along z: across the picture
    key = (0, 1, (0, 0, 0))
    x, y, _, _ = view.project(view.structure.bonds[key].get_center())
    assert view.hit(x, y) == ("bond", key)
    assert view.pick(x, y) is None  # sites only
    x, y, _, _ = view.project(view.structure.site_point(0))
    assert view.hit(x, y) == ("site", 0, (0, 0, 0))


def test_unchanged_view_is_not_drawn_again(view, poscar):
    view.show(Document.open(poscar).config)
    view.render()
    drawn = view.revision
    view.render()
    assert view.revision == drawn
    view.orbit(0.1, 0.0)
    view.render()
    assert view.revision == drawn + 1


@pytest.mark.parametrize(
    ("size", "middle"), [((960, 270), np.s_[:, 240:720]), ((480, 540), np.s_[135:405])]
)
def test_picture_of_any_shape_keeps_the_film_frame(poscar, size, middle):
    """A wider or taller editor picture shows the film's frame, pixel for pixel, in its
    middle (and more around it)."""
    import moderngl

    from physics_manim.studio.viewport import SharedCamera

    config = Document.open(poscar).config
    film = Viewport(Camera(**film_camera(resolution=(480, 270))))
    film.show(config)
    film.home()
    expected = film.image()
    gui = moderngl.create_standalone_context()
    with gui:
        camera = SharedCamera(**film_camera(resolution=(480, 270)))
        assert camera.resize(*size)
        assert not camera.resize(*size)
        wide = Viewport(camera)
        wide.show(config)
        wide.home()
        picture = wide.image()
        assert picture.shape[:2] == size[::-1]
        assert _same(picture[middle], expected)
        assert _same(wide.image((480, 270)), expected)  # drawn at the film's size on request
        assert tuple(camera.default_pixel_shape) == size


def test_profile_judges_the_median_and_the_slow_frames():
    import importlib.util
    import sys
    from pathlib import Path

    tool = Path(__file__).parents[1] / "tools" / "studio_profile.py"
    spec = importlib.util.spec_from_file_location("studio_profile", tool)
    module = importlib.util.module_from_spec(spec)
    argv = sys.argv[:]
    try:
        spec.loader.exec_module(module)
    finally:
        sys.argv = argv
    steady = [5.0] * 100
    assert module.judge(steady, (16.7, 33.3))["ok"]
    stutter = [5.0] * 90 + [200.0] * 10  # the median is fine, one frame in ten is not
    assert not module.judge(stutter, (16.7, 33.3))["ok"]
    assert module.judge([300.0, *steady], (16.7, 33.3))["first"] == 300.0


# --- round 13 ------------------------------------------------------------------------------


def test_a_failed_rebuild_leaves_the_shown_structure_as_it_was(poscar, monkeypatch):
    config = Document.open(poscar).config
    shown = Structure.from_config(config)
    rgba = shown.atoms[0].data["rgba"].copy()
    inputs = shown.atoms[0].inputs
    recoloured = doc.set_style(config, "sites", [0], color=(0.0, 1.0, 0.0))
    recoloured = doc.set_style(recoloured, "sites", [1], radius=0.9)  # site 1 is built anew

    def broken(self, site, *rest):
        raise RuntimeError("no label")

    monkeypatch.setattr(Structure, "_make_site", broken)
    with pytest.raises(RuntimeError):
        Structure.from_config(recoloured, reuse=shown)
    assert (shown.atoms[0].data["rgba"] == rgba).all() and shown.atoms[0].inputs == inputs
    assert shown.submobjects  # it still has its parts


def test_a_line_in_front_wins_over_a_line_behind(view):
    from manimlib import Line

    view.look_along(2, 1)  # camera above, looking down z
    front = Line((-3.0, 0.0, 1.0), (1.0, 0.0, 1.0))
    back = Line((-1.0, 0.0, 0.0), (1.0, 0.0, 0.0))
    front.ends, back.ends = ((-3.0, 0.0, 1.0), (1.0, 0.0, 1.0)), ((-1.0, 0.0, 0.0), (1.0, 0.0, 0.0))
    origin = view.frame.get_implied_camera_location()
    ray = view.frame.from_fixed_frame_point((0.0, 0.0, 0.0)) - origin
    near, far = (view._near_line(0.0, 0.0, line, origin, ray) for line in (front, back))
    assert near is not None and far is not None and near < far


def test_an_outline_moved_by_an_animation_faces_the_camera_again(poscar):
    config = doc.make_vacancies(Document.open(poscar).config, [2])
    structure = Structure.from_config(config)
    group = structure.atoms[2]
    outline = next(part for part in group.submobjects if part is not group.body)
    where = outline.get_center().copy()
    outline.shift((0.0, 2.0, 0.0))  # as a Transform to a moved target would leave it
    group.update(0)
    assert np.allclose(outline.get_center(), where)


def test_opening_another_document_selects_nothing(poscar, xyz):
    from physics_manim.studio.app import Studio

    studio = Studio()
    studio.open(str(poscar))
    studio.selection, studio.bond_selection, studio.volume = {1}, {(0, 1, (0, 0, 0))}, "box 1"
    studio.open(str(xyz))
    assert not studio.selection and not studio.bond_selection and studio.volume is None
    studio.selection, studio.volume = {0, 99}, "gone"
    studio.prune_selection()
    assert studio.selection == {0} and studio.volume is None


def test_save_checks_the_source_even_when_its_structure_is_known(poscar, tmp_path):
    config = Document.open(poscar).config
    config.structure()  # kept by the config from now on
    ase.io.write(poscar, bulk("Si", "diamond", a=5.43, cubic=True), format="vasp")
    with pytest.raises(ValueError, match="changed"):
        configs.save(config, tmp_path / "scene.yaml")


def test_style_sheet_reads_its_layers_as_they_were_made():
    """A layer changed in place after the sheet was made changes none of the sheet's answers:
    element and site styles stay consistent with each other."""
    from physics_manim.core.structure import Site
    from physics_manim.core.style import Style, StyleLayer, StyleSheet

    layer = StyleLayer(species={"C": Style(radius=0.5)}, sites={1: Style(color=(1.0, 0.0, 0.0))})
    sheet = StyleSheet((layer,))
    carbon = Site(id=0, species="C", position=(0.0, 0.0, 0.0))
    other = Site(id=1, species="C", position=(1.0, 0.0, 0.0))
    layer.species["C"] = Style(radius=1.0)
    layer.sites[1] = Style(color=(0.0, 1.0, 0.0))
    assert sheet.site(carbon).radius == 0.5 and sheet.site(other).radius == 0.5
    assert sheet.site(other).color == (1.0, 0.0, 0.0)
    assert StyleSheet((layer,)).site(carbon).radius == 1.0  # a new sheet reads the change


def test_moving_the_light_draws_again(view, poscar):
    view.show(Document.open(poscar).config)
    view.render()
    drawn = view.revision
    view.camera.light_source.move_to((5.0, -3.0, 2.0))
    view.render()
    assert view.revision == drawn + 1


# --- F6d: Defect-Studio navigation, crystal axes and local axes (SPEC D26) ----------------------


def _out(view) -> np.ndarray:
    """Where the camera is, seen from the centre: the frame's out axis in world space."""
    return view.frame.get_orientation().as_matrix()[:, 2]


def _up(view) -> np.ndarray:
    return view.frame.get_orientation().as_matrix()[:, 1]


def _angle(before: np.ndarray, after: np.ndarray) -> float:
    turn = after @ before.T
    return float(np.degrees(np.arccos(np.clip((np.trace(turn) - 1) / 2, -1, 1))))


def test_make_axes_follows_defect_studio():
    from physics_manim.core.axes import make_axes

    axes = make_axes("nv", (1.0, 1.0, 1.0), (2.0, 2.0, 2.0), (5.0, 1.0, 1.0))
    rows = axes.matrix()
    assert np.allclose(rows @ rows.T, np.eye(3), atol=1e-12) and np.linalg.det(rows) > 0
    assert np.allclose(axes.z, np.ones(3) / np.sqrt(3))  # toward the target
    x_target = np.array([4.0, 0.0, 0.0])  # x: the x target made perpendicular to z
    expected = x_target - x_target @ rows[2] * rows[2]
    assert np.allclose(axes.x, expected / np.linalg.norm(expected))
    bare = make_axes("z", (0, 0, 0), (0, 0, 3))  # no x target: least parallel global axis
    assert np.allclose(bare.x, (1, 0, 0)) and np.allclose(bare.y, (0, 1, 0))
    with pytest.raises(ValueError, match="two different points"):
        make_axes("bad", (0, 0, 0), (0, 0, 0))
    with pytest.raises(ValueError, match="right-handed"):
        LocalAxes("left", x=(0, 1, 0), y=(1, 0, 0))


def test_axes_angles_round_trip():
    from physics_manim.core.axes import make_axes

    axes = make_axes("a", (0, 0, 0), (1, 2, 3), (0, 1, 0))
    again = axes.rotated_to(axes.euler())
    assert np.allclose(again.matrix(), axes.matrix(), atol=1e-12)


def test_reciprocal_axes_are_perpendicular_to_the_other_two(tmp_path):
    from physics_manim.core.axes import crystal_axes, reciprocal_axes

    path = tmp_path / "hcp.vasp"
    ase.io.write(path, bulk("Mg", "hcp", a=3.21, c=5.21), format="vasp")  # hexagonal cell
    structure = configs.Source.from_file(path).read()
    real, reciprocal = crystal_axes(structure), reciprocal_axes(structure)
    assert np.allclose(real @ reciprocal.T, np.eye(3), atol=1e-12)  # a*.b = a*.c = 0, a*.a = 1
    cosine = real[0] @ reciprocal[0] / np.linalg.norm(real[0]) / np.linalg.norm(reciprocal[0])
    assert np.degrees(np.arccos(cosine)) == pytest.approx(30.0, abs=1e-6)  # a* is not along a


def test_molecule_axes_are_cartesian(xyz):
    from physics_manim.core.axes import crystal_axes, reciprocal_axes

    structure = configs.Source.from_file(xyz).read()
    assert np.allclose(crystal_axes(structure), np.eye(3))
    assert np.allclose(reciprocal_axes(structure), np.eye(3))


def test_local_axes_edits_undo_and_save(poscar, tmp_path):
    document = Document.open(poscar)
    document.apply(doc.make_vacancies(document.config, [0]))
    states = [document.config]
    for edit in (
        lambda c: doc.add_axes(c, "vacancy", [1]),
        lambda c: doc.add_axes(c, "pair", [2, 3]),
        lambda c: doc.add_axes(c, "global", [], point=(1.0, 2.0, 3.0)),
        lambda c: doc.aim_axes(c, "axes 2", "x", [5]),
        lambda c: doc.orient_axes(c, "axes", "flip"),
        lambda c: doc.orient_axes(c, "axes 2", "crystal"),
        lambda c: doc.remove_axes(c, "axes 3"),
    ):
        document.apply(edit(document.config))
        states.append(document.config)
    model = document.config.structure()
    nv = states[1].axes[0]
    nearest = min(
        (s for s in model.sites if s.is_vacancy),
        key=lambda s: np.linalg.norm(np.subtract(s.position, model.site(1).position)),
    )
    assert nearest.id == 0 and np.allclose(nv.origin, model.site(0).position)
    toward = np.subtract(model.site(1).position, model.site(0).position)
    assert np.allclose(nv.z, toward / np.linalg.norm(toward))
    pair = states[2].axes[1]
    toward = np.subtract(model.site(3).position, model.site(2).position)
    assert np.allclose(pair.origin, model.site(2).position)
    assert np.allclose(pair.z, toward / np.linalg.norm(toward))
    flipped = document.config.axes[0]
    assert np.allclose(flipped.z, -np.array(nv.z)) and np.allclose(flipped.x, -np.array(nv.x))
    crystal = document.config.axes[1]
    assert crystal.name == "axes 2" and np.allclose(crystal.z, (0, 0, 1))
    assert np.allclose(crystal.x, (1, 0, 0)) and np.allclose(crystal.origin, pair.origin)
    assert [a.name for a in document.config.axes] == ["axes", "axes 2"]
    document.save(tmp_path / "scene.yaml")
    assert configs.load(tmp_path / "scene.yaml") == document.config
    for expected in reversed(states[:-1]):
        document.undo()
        assert document.config == expected
    with pytest.raises(ValueError, match="exactly two"):
        doc.add_axes(document.config, "pair", [1])
    with pytest.raises(ValueError, match="no vacancy"):
        doc.add_axes(Document.open(poscar).config, "vacancy", [1])


def test_config_without_axes_writes_no_axes_section(poscar, tmp_path):
    configs.save(Document.open(poscar).config, tmp_path / "scene.yaml")
    assert "axes" not in (tmp_path / "scene.yaml").read_text(encoding="utf-8")


def test_duplicate_axes_names_are_rejected(poscar):
    config = Document.open(poscar).config
    axes = LocalAxes("same")
    with pytest.raises(ValueError, match="unique"):
        replace(config, axes=(axes, axes)).validate()


@pytest.mark.parametrize(
    "direction", [(1.0, 0.0, 0.0), (0.3, -0.5, 0.8), (0.0, 0.0, 1.0), (0.0, 0.0, -2.0)]
)
def test_looking_along_an_axis_as_defect_studio(view, direction):
    """SetAlignToAxis: the camera looks along the axis (it stands on the minus side), z up."""
    view.look_toward(direction, animate=False)
    forward = np.array(direction) / np.linalg.norm(direction)
    assert np.allclose(_out(view), -forward, atol=1e-6)
    up = _up(view)
    if abs(forward[2]) < 0.999:  # screen up: z made perpendicular to the view
        z = np.array([0.0, 0.0, 1.0]) - forward[2] * forward
        assert np.allclose(up, z / np.linalg.norm(z), atol=1e-6)
    else:  # along z: Defect-Studio's fallback, up = (forward x y) x forward
        right = np.cross(forward, (0.0, 1.0, 0.0))
        assert np.allclose(up, np.cross(right / np.linalg.norm(right), forward), atol=1e-6)


def test_steps_turn_about_the_screen_axes(view):
    """Defect-Studio's Orbit and Roll: about the screen's own axes, from any camera (rolled and
    tilted too), across the pole, keeping the centre."""
    view.frame.reorient(-30, 70, 40)
    centre = view.frame.get_center().copy()
    steps = [(15, 0, 0, 1), (-15, 0, 0, 1), (0, 15, 0, 0), (0, -15, 0, 0), (0, 0, 10, 2)]
    for right, up, roll, axis in steps + [(0, 0, -10, 2)]:
        before = view.frame.get_orientation().as_matrix()
        screen_axis = before[:, axis]
        if roll:
            view.roll_by(roll)
        else:
            view.orbit_by(right, up)
        view.settle()
        after = view.frame.get_orientation().as_matrix()
        assert np.allclose(after @ before.T @ screen_axis, screen_axis, atol=1e-9)
        assert _angle(before, after) == pytest.approx(abs(right + up + roll), abs=1e-6)
    # signs: right moves the camera toward the screen's right, up toward its top
    before = view.frame.get_orientation().as_matrix()
    view.orbit_by(10, 0)
    view.settle()
    assert _out(view) @ before[:, 0] > 0
    before = view.frame.get_orientation().as_matrix()
    view.orbit_by(0, 10)
    view.settle()
    assert _out(view) @ before[:, 1] > 0
    view.look_toward((1.0, 0.0, 0.0), animate=False)  # over the pole: no stop at the top
    for _ in range(3):
        view.orbit_by(0, 90)
    view.settle()
    assert np.allclose(_out(view), (0, 0, -1), atol=1e-9)
    assert np.allclose(view.frame.get_center(), centre)


def test_a_transition_glides_and_ends_where_it_was_going(view, poscar, monkeypatch):
    from physics_manim.studio import viewport as module

    clock = [100.0]
    monkeypatch.setattr(module.time, "perf_counter", lambda: clock[0])
    view.show(Document.open(poscar).config)
    view.look_toward((1.0, 0.0, 0.0), animate=False)
    view.render()
    drawn = view.revision
    view.look_toward((0.0, 1.0, 0.0))
    assert view.moving and np.allclose(_out(view), (-1, 0, 0))  # nothing moved yet
    clock[0] += module.TRANSITION / 2
    view.render()  # each picture moves the camera on
    assert view.revision == drawn + 1
    assert np.allclose(_out(view), -np.array([1, 1, 0]) / np.sqrt(2), atol=1e-6)
    view.orbit_by(90.0, 0.0)  # pressed again mid-way: from where the first was going
    clock[0] += module.TRANSITION
    view.render()
    assert not view.moving
    assert np.allclose(np.abs(_out(view)), (1, 0, 0), atol=1e-6)
    view.render()
    assert view.revision == drawn + 2  # it ended: no more pictures
    view.look_toward((0.0, 0.0, 1.0))
    clock[0] += module.TRANSITION / 2
    view.advance()
    halfway = view.frame.get_orientation().as_matrix()
    view.orbit(0.0, 0.0)  # the mouse takes over: the camera stays where it was
    assert not view.moving
    assert np.allclose(view.frame.get_orientation().as_matrix(), halfway)
    zoom = view.frame.get_height()
    view.zoom_by(1)  # Defect-Studio zooms at once
    assert not view.moving and view.frame.get_height() == pytest.approx(zoom * 0.9)


def test_make_axes_with_an_x_target_along_z_falls_back():
    from physics_manim.core.axes import make_axes

    axes = make_axes("a", (0, 0, 0), (0, 0, 2), (0, 0, 5))  # x target on the z axis
    assert np.allclose(axes.x, (1, 0, 0)) and np.allclose(axes.z, (0, 0, 1))
    tie = make_axes("b", (0, 0, 0), (1, 1, 1))  # x, y, z equally least parallel: x wins
    assert np.allclose(tie.x, np.array([2, -1, -1]) / np.sqrt(6))


@pytest.mark.parametrize(
    "entry, message",
    [
        ({"name": "m", "x": [0, 1, 0], "y": [1, 0, 0]}, "right-handed"),
        ({"name": "s", "x": [2, 0, 0]}, "orthonormal"),
        ({"name": "n", "origin": [0, float("nan"), 0]}, "finite"),
        ({"name": "", "origin": [0, 0, 0]}, "name"),
        ({"name": "k", "w": [0, 0, 1]}, "unknown"),
        ({"origin": [0, 0, 0]}, "no name"),
    ],
)
def test_bad_axes_in_yaml_are_rejected(poscar, tmp_path, entry, message):
    import yaml

    configs.save(Document.open(poscar).config, tmp_path / "scene.yaml")
    data = yaml.safe_load((tmp_path / "scene.yaml").read_text(encoding="utf-8"))
    data["axes"] = [entry]
    (tmp_path / "bad.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        configs.load(tmp_path / "bad.yaml")


def test_axes_stay_where_they_were_put(poscar):
    """Positions, not bindings (D26): a supercell or an edit leaves the axes as they are."""
    config = doc.add_axes(Document.open(poscar).config, "pair", [0, 1])
    axes = config.axes[0]
    for changed in (replace(config, supercell=(2, 2, 2)), doc.make_vacancies(config, [0])):
        assert changed.axes[0] == axes


def test_a_slab_has_no_c_and_no_reciprocal_axes(tmp_path):
    from physics_manim.core.axes import crystal_axes, reciprocal_axes
    from physics_manim.core.structure import Structure as Model

    atoms = bulk("C", "diamond", a=3.567, cubic=True)
    atoms.cell[2] = 0.0
    atoms.pbc = (True, True, False)
    slab = Model.from_ase(atoms)
    assert np.allclose(crystal_axes(slab)[2], 0) and reciprocal_axes(slab) is None
    path = tmp_path / "slab.xyz"
    ase.io.write(path, atoms, format="extxyz")
    config = doc.add_axes(Document.open(path).config, "global", [])
    with pytest.raises(ValueError, match="no a or no c"):
        doc.orient_axes(config, "axes", "crystal")


def test_png_export_is_the_film_frame(poscar):
    from PIL import Image

    from physics_manim.studio.app import FILM_SIZE, Studio

    studio = Studio()
    studio.open(str(poscar))
    studio.view = Viewport(Camera(**film_camera()))
    studio.view.show(studio.document.config)
    studio.view.home()
    orientation = studio.view.frame.get_orientation().as_quat()
    studio.export_png()
    saved = sorted(poscar.parent.glob("POSCAR-view-*.png"))
    assert [p.name for p in saved] == ["POSCAR-view-1.png"]
    picture = np.asarray(Image.open(saved[0]))
    assert picture.shape[:2] == FILM_SIZE[::-1] and picture.std() > 1  # not blank
    assert np.allclose(studio.view.frame.get_orientation().as_quat(), orientation)
    studio.export_png()
    assert len(list(poscar.parent.glob("POSCAR-view-*.png"))) == 2  # a new name, no overwrite


@pytest.fixture
def gui():
    """An ImGui context for studio methods that read the keyboard's modifiers."""
    from imgui_bundle import imgui

    context = imgui.create_context()
    yield
    imgui.destroy_context(context)


def test_two_local_axes_1_2_3_use_the_selected_or_the_first(poscar, gui):
    from physics_manim.studio.app import Studio

    studio = Studio()
    studio.open(str(poscar))
    studio.act(doc.add_axes, "pair", [0, 1])
    studio.act(doc.add_axes, "pair", [2, 3])
    assert studio.local_axes().name == "axes"  # nothing selected: the first
    studio.select_hit(("axes", "axes 2"))
    assert studio.local_axes().name == "axes 2"
    studio.hide_selected()  # hidden axes still steer 1/2/3 (Defect-Studio)
    assert studio.local_axes().name == "axes 2"
    studio.document.undo()  # the second axes gone: the selection drops, the first steers
    studio.prune_selection()
    assert studio.axes is None and studio.local_axes().name == "axes"


def test_studio_hides_deletes_and_orders_the_selection(poscar, gui):
    from physics_manim.studio.app import Studio

    studio = Studio()
    studio.open(str(poscar))
    studio.act(doc.add_axes, "global", [])
    studio.select_hit(("axes", "axes"))
    assert studio.axes == "axes" and studio.local_axes().name == "axes"
    studio.hide_selected()
    assert studio.hidden_axes == {"axes"}
    studio.delete_selected()
    assert not studio.document.config.axes and studio.axes is None
    studio.select_hit(("site", 2))
    studio.selection.add(1)  # as Shift + click would
    studio.order.append(1)
    assert studio.ordered_selection() == [2, 1]
    steps = len(studio.document.history)
    studio.bond_selection = {doc.bonds_within(studio.document.config, [0, 1, 2, 3])[0]}
    studio.hide_selected()  # sites and a bond: one undo step
    assert len(studio.document.history) == steps + 1
    sheet, model = studio.document.config.style_sheet(), studio.document.config.structure()
    assert sheet.site(model.site(1)).visible is False and sheet.site(model.site(2)).visible is False
    studio.act(doc.add_axes, "global", [])
    studio.axes, studio.hidden_axes = "gone", {"gone", "axes"}
    studio.prune_selection()
    assert studio.axes is None and studio.hidden_axes == {"axes"}


# --- F2a #11-12: orbitals set in the studio, saved, drawn as the film draws them -------------------


def _orbital_edits(config):
    """Vacancy, a hybrid toward it, a substitution, an orbital on the new N, a combination."""
    vacancy, host, other = 0, 1, 2  # sites 1 and 2 are neighbours of site 0 in diamond
    return [
        lambda c: doc.make_vacancies(c, [vacancy]),
        lambda c: doc.add_hybrid(c, host, 2, "sp3", vacancy),
        lambda c: doc.substitute(c, [other], "N"),
        lambda c: doc.add_hybrid(c, other, 2, "sp3", vacancy),
        lambda c: doc.add_hydrogenic(c, host, 2, 1, 0),
        lambda c: doc.add_combination(c, [(c.orbitals[0].id, 1.0), (c.orbitals[1].id, 1.0)]),
        lambda c: doc.set_orbital_style(c, c.orbitals[-1].id, isovalue=0.08),
        lambda c: doc.set_orbital_style(c, c.orbitals[1].id, colors=((1, 0, 0), (0, 0, 1))),
        lambda c: doc.set_orbital_style(c, c.orbitals[2].id, visible=False),
        lambda c: doc.remove_orbital(c, c.orbitals[2].id),
    ]


def test_orbital_edits_undo_redo_and_yaml(poscar, tmp_path):
    document = Document.open(poscar)
    states = [document.config]
    for edit in _orbital_edits(document.config):
        document.apply(edit(document.config))
        states.append(document.config)
    config = document.config
    hybrid = config.orbitals[0]
    assert isinstance(hybrid, configs.Hybrid) and hybrid.direction.site == 0
    assert [o.id for o in config.orbitals] == [
        "sp3 @1->0",
        "sp3 @2->0",
        "combination",
    ]
    assert config.style.orbitals[config.orbitals[-1].id].isovalue == 0.08
    document.save(tmp_path / "scene.yaml")
    assert configs.load(tmp_path / "scene.yaml") == config
    for expected in reversed(states[:-1]):
        document.undo()
        assert document.config == expected
    for expected in states[1:]:
        document.redo()
        assert document.config == expected
    with pytest.raises(ValueError, match="part of combination"):
        doc.remove_orbital(config, "sp3 @1->0")
    with pytest.raises(ValueError, match="at least two"):
        doc.add_combination(config, [("sp3 @1->0", 1.0)])


def test_studio_orbital_draws_as_the_saved_config(poscar, tmp_path):
    """PLAN F2a #11: an orbital set in the editor, saved and loaded, is drawn by
    Structure.from_config with the same records and the same field at control points."""
    from physics_manim.core.quantum_chem import evaluate

    document = Document.open(poscar)
    for edit in _orbital_edits(document.config)[:6]:
        document.apply(edit(document.config))
    document.save(tmp_path / "scene.yaml")
    loaded = configs.load(tmp_path / "scene.yaml")
    assert loaded.orbitals == document.config.orbitals
    editor = Structure.from_config(document.config)
    film = Structure.from_config(loaded)
    assert set(editor.orbitals) == set(film.orbitals) == {o.id for o in loaded.orbitals}
    points = np.random.default_rng(0).uniform(-1.0, 2.5, (50, 3))
    for key, mob in film.orbitals.items():
        mine = editor.orbitals[key]
        assert np.allclose(evaluate(mine.orbital, points), evaluate(mob.orbital, points), atol=1e-6)
        assert mob.positive.has_points() and mob.negative.has_points()
        assert np.allclose(mob.positive.get_points(), mine.positive.get_points())


def test_orbital_parts_are_taken_over_and_repainted(poscar):
    config = Document.open(poscar).config
    for edit in _orbital_edits(config)[:2]:
        config = edit(config)
    first = Structure.from_config(config)
    part = first.orbitals["sp3 @1->0"]
    points = part.positive.get_points().copy()
    recoloured = doc.set_orbital_style(config, "sp3 @1->0", colors=((1, 0, 0), (0, 1, 0)))
    second = Structure.from_config(recoloured, reuse=first)
    assert second.orbitals["sp3 @1->0"] is part  # same surfaces, new colour
    assert np.allclose(part.positive.get_points(), points)
    assert np.allclose(part.positive.data["rgba"][0, :3], (1, 0, 0), atol=1 / 255)
    hidden = doc.set_orbital_style(recoloured, "sp3 @1->0", visible=False)
    third = Structure.from_config(hidden, reuse=second)
    assert not third.orbitals["sp3 @1->0"].get_family()[1:]  # an empty group
    other = doc.set_style(recoloured, "species", ["C"], radius=0.4)
    fourth = Structure.from_config(other, reuse=Structure.from_config(recoloured))
    assert fourth.orbitals["sp3 @1->0"].positive.has_points()  # a site edit keeps the orbital


# --- F6d, review round 15 -------------------------------------------------------------------------


def test_q_rolls_as_defect_studio(view):
    """DS Roll(+): about the forward direction; looking along +y with z up, screen up leans
    toward screen right (+x)."""
    view.look_toward((0.0, 1.0, 0.0), animate=False)
    assert np.allclose(view.frame.get_orientation().as_matrix()[:, 0], (1, 0, 0))
    view.roll_by(10.0)
    view.settle()
    turned = np.radians(10.0)
    assert np.allclose(_up(view), (np.sin(turned), 0, np.cos(turned)), atol=1e-9)
    view.roll_by(-10.0)
    view.settle()
    assert np.allclose(_up(view), (0, 0, 1), atol=1e-9)


def test_axes_from_a_selection_holding_the_vacancy(xyz):
    document = Document.open(xyz)  # water: O 0, H 1, H 2
    config = doc.make_vacancies(document.config, [1, 2])
    model = config.structure()
    axes = doc.add_axes(config, "vacancy", [1, 0]).axes[0]  # the selection holds vacancy 1
    centre = np.mean([model.site(i).position for i in (1, 0)], axis=0)
    nearest = min((1, 2), key=lambda i: np.linalg.norm(np.subtract(model.site(i).position, centre)))
    assert np.allclose(axes.origin, model.site(nearest).position)
    with pytest.raises(ValueError, match="two different points"):
        doc.add_axes(config, "vacancy", [1])  # the vacancy itself: no direction


def test_axes_tolerance_is_absolute_and_names_are_strings():
    LocalAxes("ok", x=(1.0 + 4e-7, 0, 0))
    with pytest.raises(ValueError, match="orthonormal"):
        LocalAxes("off", x=(1.000003, 0, 0))  # R R^T - I = 6e-6
    from physics_manim.core.axes import axes_from_dict

    for name in (None, False, 42):
        with pytest.raises(ValueError, match="name"):
            axes_from_dict({"name": name})


def test_edited_drag_keeps_the_untouched_fields():
    from physics_manim.studio.app import _edited

    old = (0.123456789, 1.234567891, 2.345678912)
    dragged = np.float32([0.2, 1.234567891, 2.345678912])  # ImGui's float copies
    assert _edited(old, dragged) == (0.2, old[1], old[2])


def test_png_export_ends_the_transition_and_restores_the_camera(poscar, tmp_path, monkeypatch):
    from PIL import Image

    from physics_manim.studio import viewport as module
    from physics_manim.studio.app import FILM_SIZE, Studio

    clock = [10.0]
    monkeypatch.setattr(module.time, "perf_counter", lambda: clock[0])
    studio = Studio()
    studio.open(str(poscar))
    folder = tmp_path / "project"
    folder.mkdir()
    studio.document.path = folder / "scene.yaml"  # the config elsewhere than its source
    camera = Camera(**film_camera())
    sizes = []
    camera.resize = lambda w, h: sizes.append((w, h))  # SharedCamera's: the FBO's size
    studio.view = Viewport(camera)
    studio.view.show(studio.document.config)
    studio.view.look_toward((1.0, 0.0, 0.0), animate=False)
    studio.view.look_toward((0.0, 1.0, 0.0))  # mid-way when F12 comes
    clock[0] += module.TRANSITION / 2
    studio.view.advance()
    centre, height = studio.view.frame.get_center().copy(), studio.view.frame.get_height()
    studio.export_png()
    assert not studio.view.moving and np.allclose(_out(studio.view), (0, -1, 0))  # the target
    assert sizes == [FILM_SIZE, tuple(camera.default_pixel_shape)]  # film size, then back
    assert np.allclose(studio.view.frame.get_center(), centre)
    assert studio.view.frame.get_height() == pytest.approx(height)
    saved = list(folder.glob("*.png"))
    assert [p.name for p in saved] == ["scene-view-1.png"] and not list(poscar.parent.glob("*.png"))
    assert np.asarray(Image.open(saved[0])).shape[:2] == FILM_SIZE[::-1]


def test_a_click_on_a_negative_half_axis_selects_the_axes(view, poscar):
    from imgui_bundle import imgui

    from physics_manim.studio.app import Studio

    studio = Studio()
    studio.open(str(poscar))
    studio.act(doc.add_axes, "global", [0])
    studio.view = view
    view.show(studio.document.config)
    view.home()
    width, height = view.camera.get_pixel_shape()
    studio.view_box = (0.0, 0.0, float(width), float(height))
    name, screen = studio.axes_lines()[0]
    middle = (screen[0] + screen[4]) / 2  # half-way along -x
    assert studio.hit_at(imgui.ImVec2(*middle)) == ("axes", name)


# --- F2a, review round 16 -------------------------------------------------------------------------


def _closed(mesh) -> bool:
    """Every edge of the mesh is shared by exactly two triangles (no lobe cut open)."""
    from collections import Counter

    edges = Counter()
    for a, b, c in mesh.triangles:
        for edge in ((a, b), (b, c), (c, a)):
            edges[tuple(sorted(edge))] += 1
    return bool(edges) and set(edges.values()) == {2}


def test_split_terms_are_merged_and_a_zero_combination_is_refused():
    from physics_manim.core.quantum_chem import (
        AtomicOrbital,
        Orbital,
        hybrid,
        normalize,
        overlap,
        z_eff,
    )

    s = AtomicOrbital((0, 0, 0), 2, 0, 0, z_eff("C", 2, 0))
    split = Orbital(((s, 1e8), (s, -99999999)))  # one 2s written as two cancelling parts
    assert split.terms == ((s, 1),) and overlap(split, split) == pytest.approx(1.0)
    charges = (z_eff("C", 2, 0), z_eff("C", 2, 1))
    plus, minus = (hybrid((0, 0, 0), 2, (u, 0, 0), "sp3", *charges) for u in (1, -1))
    basis = [plus, minus, Orbital(((s, 1.0),))]
    S = np.array([[overlap(a, b) for b in basis] for a in basis])
    a = abs(plus.terms[0][1])
    with pytest.raises(ValueError, match="zero"):  # h(+x) + h(-x) = 2a s: minus that is 0
        normalize([1, 1, -2 * a * np.sign(plus.terms[0][1])], S)


def test_combination_of_one_centre_orbitals_is_normalised_exactly(poscar):
    from physics_manim.core.quantum_chem import orbitals_from_config, overlap

    config = Document.open(poscar).config
    config = doc.add_hydrogenic(config, 1, 2, 0, 0)
    config = doc.add_hydrogenic(config, 1, 2, 0, 0)
    config = doc.add_combination(config, [(o.id, 1.0) for o in config.orbitals])
    total = orbitals_from_config(config)["combination"]
    assert overlap(total, total) == pytest.approx(1.0, abs=1e-12)


def test_hydrogenic_orbitals_outside_the_table_take_an_explicit_z(poscar):
    from physics_manim.core.quantum_chem import orbitals_from_config, overlap

    config = Document.open(poscar).config
    with pytest.raises(ValueError, match="supply Z explicitly"):
        doc.add_hydrogenic(config, 1, 3, 2, -2)
    for z in (0.0, -1.0):
        with pytest.raises(ValueError, match="positive"):
            doc.add_hydrogenic(config, 1, 3, 2, -2, z)
    with pytest.raises(ValueError, match="l must be smaller"):
        doc.add_hydrogenic(config, 1, 2, 2, 0, 4.0)
    config = doc.add_hydrogenic(config, 1, 3, 2, -2, 4.0)
    assert config.orbitals[-1].z_eff == 4.0
    orbital = orbitals_from_config(config)[config.orbitals[-1].id]
    assert orbital.terms[0][0].z == 4.0 and overlap(orbital, orbital) == pytest.approx(1)


def test_a_structural_change_drops_the_orbitals_of_changed_sites(poscar):
    config = doc.add_hydrogenic(Document.open(poscar).config, 1, 2, 0, 0)
    config = doc.add_hydrogenic(config, 5, 2, 0, 0)
    structure = Structure.from_config(config)
    change = structure.replace_model(structure.model.with_substitution(1, "N"))
    assert set(change["old_orbitals"]) == {config.orbitals[0].id}
    structure.commit(change)
    assert set(structure.orbitals) == {config.orbitals[1].id}
    assert structure.orbitals[config.orbitals[1].id] in structure.submobjects


def test_nearest_image_beyond_the_rounded_neighbours(tmp_path):
    """Round 20: a very skewed cell whose nearest image is two cells from the rounded one."""
    from ase import Atoms
    from ase.geometry import find_mic

    cell = np.array([(2.0, 0, 0), (9.0, 2.0, 0), (0, 0, 5.0)])
    atoms = Atoms("C2", positions=[(0, 0, 0), (3.25, 0.7, 0)], cell=cell, pbc=True)
    path = tmp_path / "skewed.vasp"
    ase.io.write(path, atoms, format="vasp")
    config = Document.open(path).config
    shift = doc.nearest_shift(config, 0, 1)
    model = config.structure()
    offset = np.subtract(model.site(1).position, model.site(0).position)
    best = find_mic(offset[None], cell, True)[1][0]
    assert np.linalg.norm(offset + np.array(shift) @ cell) == pytest.approx(best)
    assert best == pytest.approx(1.0259, abs=1e-4)


def test_a_change_of_a_bond_partner_drops_the_pair_across_the_boundary(poscar):
    """Round 20: a bond pair whose partner is an image still counts as on that partner."""
    config = Document.open(poscar).config
    model = config.structure()
    host = 0
    partner = next(
        s.id
        for s in model.sites
        if s.id != host and doc.nearest_shift(config, host, s.id) != (0, 0, 0)
    )
    config = doc.add_bond_pair(config, host, partner, 2, 0, 0)
    assert config.orbitals[0].partner.shift != (0, 0, 0)
    structure = Structure.from_config(config)
    change = structure.replace_model(structure.model.with_substitution(partner, "N"))
    assert set(change["old_orbitals"]) == {o.id for o in config.orbitals}


def test_nearest_image_in_a_skewed_cell(tmp_path):
    from ase import Atoms

    a, b = np.array([2.0, 0, 0]), np.array([1.0, 3**0.5, 0])
    atoms = Atoms("C2", positions=[(0, 0, 0), 0.49 * a + 0.49 * b], cell=[a, b, (0, 0, 5)])
    atoms.pbc = True
    path = tmp_path / "skew.vasp"
    ase.io.write(path, atoms, format="vasp")
    config = Document.open(path).config
    shift = doc.nearest_shift(config, 0, 1)
    cell = np.array([a, b, (0, 0, 5)])
    offset = 0.49 * a + 0.49 * b
    best = min(
        np.linalg.norm(offset + np.array(k) @ cell)
        for k in itertools.product(range(-2, 3), repeat=3)
    )
    assert np.linalg.norm(offset + np.array(shift) @ cell) == pytest.approx(best)
    assert best == pytest.approx(1.0006, abs=1e-3)


def test_a_wide_orbital_is_drawn_closed(poscar):
    config = Document.open(poscar).config
    record = configs.Hydrogenic("wide", 1, 2, 1, 1, z_eff=1.0)  # explicit Z: a big 2p_x
    config = replace(config, orbitals=(record,))
    config = doc.set_orbital_style(config, "wide", isovalue=0.005)
    structure = Structure.from_config(config)
    lobes = structure.orbitals["wide"]
    assert _closed(lobes.positive.mesh) and _closed(lobes.negative.mesh)


def test_mesh_surfaces_refuse_a_transform_of_topology_and_reveal_by_triangles():
    from physics_manim.core.isosurface import Mesh
    from physics_manim.gl.orbitals import MeshSurface

    square = np.array([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], dtype=float)
    up = np.tile((0.0, 0.0, 1.0), (4, 1))
    one = MeshSurface(Mesh(square[:3], up[:3], np.array([[0, 1, 2]]), 1))
    two = MeshSurface(Mesh(square, up, np.array([[0, 1, 2], [0, 2, 3]]), 1))
    with pytest.raises(NotImplementedError, match="topology"):
        one.align_data_and_family(two)
    one.become(two)
    assert np.array_equal(one.triangle_indices, two.triangle_indices)
    half = two.copy()
    half.pointwise_become_partial(two, 0, 0.5)
    assert np.array_equal(half.triangle_indices, [0, 1, 2])


def test_drawn_orbital_lobes_are_sorted_to_the_camera(poscar):
    from manimlib import ThreeDScene

    config = doc.add_hybrid(Document.open(poscar).config, 1, 2, "sp3", 0)
    scene = ThreeDScene(skip_animations=True)
    structure = Structure.from_config(config, frame=scene.frame)
    lobe = structure.orbitals[config.orbitals[0].id].positive
    structure.update(0)
    first = lobe.triangle_indices.copy()
    scene.frame.reorient(150, 40)
    structure.update(0)
    assert not np.array_equal(first, lobe.triangle_indices)  # re-sorted for the new eye
    assert sorted(first) == sorted(lobe.triangle_indices)  # the same triangles


def test_studio_refuses_orbitals_it_cannot_draw(xyz):
    config = Document.open(xyz).config  # water: O 0, H 1, H 2
    with pytest.raises(ValueError, match="Z_eff for H 2p"):
        doc.add_hydrogenic(config, 1, 2, 1, 0)
    with pytest.raises(ValueError, match="n >= 2"):
        doc.add_hybrid(config, 0, 1, "sp3", 1)
    doc.add_hybrid(config, 0, 2, "sp3", 1)  # O 2s, 2p are tabulated


@pytest.mark.parametrize("kind,count", [("sp", 2), ("sp2", 3), ("sp3", 4)])
@pytest.mark.parametrize("local", [False, True], ids=["global", "local"])
def test_hybrid_sets_resolve_in_the_selected_frame(poscar, tmp_path, kind, count, local):
    from physics_manim.core.quantum_chem import (
        evaluate,
        hybrid_directions,
        hybrids,
        orbitals_from_config,
        overlap,
        z_eff,
    )

    frame = LocalAxes("tilted", (7, 8, 9)).rotated_to((23, 41, 67))
    original = replace(Document.open(poscar).config, axes=(frame,))
    config = doc.add_hybrid_set(original, 5, 2, kind, frame.name if local else None)
    assert original.orbitals == () and config is not original
    assert [o.id for o in config.orbitals] == [f"{kind} @5 #{i}" for i in range(1, count + 1)]
    assert all(
        isinstance(o, configs.Hybrid) and isinstance(o.direction, tuple) for o in config.orbitals
    )
    configs.save(config, tmp_path / "set.yaml")
    assert configs.load(tmp_path / "set.yaml").orbitals == config.orbitals
    np.testing.assert_allclose(
        [o.direction for o in config.orbitals], hybrid_directions(kind, frame if local else None)
    )
    resolved = list(orbitals_from_config(config).values())
    gram = [[overlap(a, b) for b in resolved] for a in resolved]
    np.testing.assert_allclose(gram, np.eye(count), atol=1e-12)
    expected = hybrids(
        config.structure().site(5).position,
        2,
        kind,
        frame if local else None,
        z_eff("C", 2, 0),
        z_eff("C", 2, 1),
    )
    points = np.random.default_rng(2).normal(size=(40, 3))
    for actual, wanted in zip(resolved, expected):
        np.testing.assert_allclose(evaluate(actual, points), evaluate(wanted, points), atol=1e-12)
    again = doc.add_hybrid_set(config, 5, 2, kind, frame.name if local else None)
    assert len({o.id for o in again.orbitals}) == 2 * count
    document = Document(original)
    document.apply(config)
    assert document.undo() and document.config is original
    assert document.redo() and document.config is config


def test_hybrid_set_rejects_invalid_inputs(poscar, xyz):
    config = Document.open(poscar).config
    with pytest.raises(ValueError, match="vacancy"):
        doc.add_hybrid_set(doc.make_vacancies(config, [0]), 0, 2, "sp")
    with pytest.raises(ValueError, match="n >= 2"):
        doc.add_hybrid_set(config, 0, 1, "sp2")
    with pytest.raises(ValueError, match="unknown axes"):
        doc.add_hybrid_set(config, 0, 2, "sp3", "missing")
    with pytest.raises(ValueError, match="unknown hybrid"):
        doc.add_hybrid_set(config, 0, 2, "sp4")
    with pytest.raises(ValueError, match="Z_eff"):
        doc.add_hybrid_set(config, 0, 3, "sp")
    # A molecule uses the same edit, and its hydrogen needs unavailable 2s/2p charges.
    water = Document.open(xyz).config
    assert len(doc.add_hybrid_set(water, 0, 2, "sp2").orbitals) == 3
    with pytest.raises(ValueError, match="Z_eff"):
        doc.add_hybrid_set(water, 1, 2, "sp")


@pytest.mark.parametrize(
    "n,l,m,z,symbol",
    [
        (2, 1, 0, None, "σ"),
        (2, 1, -1, None, "π"),
        (3, 2, 2, 6, "δ"),
        (4, 3, -3, 6, "φ"),
        (5, 4, 4, 6, "|m|=4"),
    ],
)
def test_bond_pair_edit_names_images_and_undo(poscar, tmp_path, n, l, m, z, symbol):
    original = Document.open(poscar).config
    config = doc.add_bond_pair(original, 0, 7, n, l, m, z)
    assert original.orbitals == () and config is not original
    shell = f"{n}{doc.ORBITAL_LETTERS[l]}"
    assert [o.id for o in config.orbitals] == [f"{symbol}{s} {shell} @0-7" for s in ("", "*")]
    assert [o.antibonding for o in config.orbitals] == [False, True]
    assert all(
        o.partner == configs.Towards(7, doc.nearest_shift(config, 0, 7)) for o in config.orbitals
    )
    assert any(config.orbitals[0].partner.shift)
    again = doc.add_bond_pair(config, 0, 7, n, l, m, z)
    assert len({o.id for o in again.orbitals}) == 4
    document = Document(original)
    document.apply(config)
    assert document.undo() and document.config is original
    assert document.redo() and document.config is config
    document.save(tmp_path / "pair.yaml")
    assert configs.load(tmp_path / "pair.yaml").orbitals == config.orbitals
    removed = doc.remove_orbital(config, config.orbitals[0].id)
    assert removed.orbitals == config.orbitals[1:] and len(config.orbitals) == 2


def test_bond_pair_edit_checks_both_atoms_and_shells(xyz):
    config = Document.open(xyz).config
    with pytest.raises(ValueError, match="Z_eff for H 2p"):
        doc.add_bond_pair(config, 0, 1, 2, 1, 0)
    explicit = doc.add_bond_pair(config, 0, 1, 2, 1, 0, 3)
    assert all(o.z_eff == 3 for o in explicit.orbitals)
    with pytest.raises(ValueError, match="vacancy"):
        doc.add_bond_pair(doc.make_vacancies(config, [1]), 0, 1, 2, 1, 0, 3)
    with pytest.raises(ValueError, match="different sites"):
        doc.add_bond_pair(config, 0, 0, 2, 1, 0)
    with pytest.raises(ValueError):
        doc.add_bond_pair(config, 0, 1, 2, 1, 2, 3)


def test_every_imgui_name_the_studio_calls_exists():
    """Every imgui.X and imgui.internal.X the studio names exists: imgui_bundle keeps some
    ImGui functions (IsMouseDragPastThreshold) in imgui.internal, and a wrong path fails only
    when its control is used (a right click in the view crashed the studio)."""
    import ast
    from pathlib import Path

    from imgui_bundle import imgui

    from physics_manim import studio

    missing = []
    for path in Path(studio.__file__).parent.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            chain = []
            while isinstance(node, ast.Attribute):
                chain.append(node.attr)
                node = node.value
            if not (isinstance(node, ast.Name) and node.id == "imgui" and chain):
                continue
            target = imgui
            for name in reversed(chain):
                if not hasattr(target, name):
                    if target is imgui or target is imgui.internal:
                        missing.append(f"{path.name}: imgui.{'.'.join(reversed(chain))}")
                    break
                target = getattr(target, name)
    assert not missing, missing


@pytest.mark.parametrize(
    "mode,atoms,bonds", [(0, 1, 0), (1, 1, 1), (2, 0, 1), (3, 1, 1), (4, 0, 0)]
)
def test_viewport_selection_mode_matrix(mode, atoms, bonds, xyz, view, gui):
    from imgui_bundle import imgui

    from physics_manim.studio.app import Studio

    studio = Studio()
    studio.open(str(xyz))
    studio.view = view
    view.show(studio.document.config)
    view.home()
    studio.selection_mode = mode
    studio.view_box = (0, 0, 800, 600)
    site = next(iter(view.structure.atoms))
    bond = next(iter(view.structure.bonds))
    for hit, allowed in ((("site", site), atoms), (("bond", bond), bonds)):
        studio.select_hit(hit)
        assert bool(studio.selection or studio.bond_selection) == bool(allowed)
    # Both box and circle enter select_region with their geometry predicate.
    for tool in ("box", "circle"):
        studio.tool = tool
        for operation in ("replace", "add", "subtract"):
            studio.selection, studio.bond_selection = set(), set()
            studio.select_region(lambda p: np.ones(len(p), dtype=bool), "replace")
            assert bool(studio.selection) == bool(atoms)
            assert bool(studio.bond_selection) == bool(bonds)
            studio.select_region(lambda p: np.ones(len(p), dtype=bool), operation)
            assert bool(studio.selection) == bool(atoms and operation != "subtract")
            assert bool(studio.bond_selection) == bool(bonds and operation != "subtract")
    # The picking mask is applied before nearest-hit resolution, including occlusion.
    point = studio.screen_point(site)
    expected = view.hit(*studio.to_view(point), atoms=bool(atoms), bonds=bool(bonds))
    assert studio.hit_at(point) == expected
    for kind in ("axes", "volume"):
        studio.select_hit((kind, "guide"))
        assert getattr(studio, kind) == "guide"
    assert studio.can_select("label") == (mode in (2, 3, 4))
    assert studio.can_select("orbital") == (mode in (2, 3, 4))
    imgui.get_io().key_ctrl = True
    studio.select_hit(("site", site))
    assert bool(studio.selection) == bool(atoms)


@pytest.mark.parametrize("mode", range(5))
def test_selection_mode_shortcuts(mode, gui, monkeypatch):
    from imgui_bundle import imgui

    from physics_manim.studio.app import Studio

    studio = Studio()
    imgui.get_io().key_ctrl = True
    key = (imgui.Key._1, imgui.Key._2, imgui.Key._3, imgui.Key._4, imgui.Key._5)[mode]
    monkeypatch.setattr(imgui, "is_key_pressed", lambda pressed, repeat=False: pressed == key)
    studio.scene_keys(in_view=True)
    assert studio.selection_mode == mode
    imgui.get_io().key_shift = True
    studio.selection_mode = 3
    studio.scene_keys(in_view=True)
    assert studio.selection_mode == 3


def test_studio_defaults_and_packaged_icons(xyz):
    from importlib.resources import files

    from imgui_bundle import hello_imgui

    from physics_manim.studio.app import Studio
    from physics_manim.studio.theme import ASSETS
    from physics_manim.studio.toolbars import SELECTION_MODES

    studio = Studio()
    studio.open(str(xyz))
    before = studio.document.config.style_sheet()
    assert studio.category_colors
    studio.category_colors = False
    assert studio.document.config.style_sheet() == before
    icons = files("physics_manim.studio").joinpath("assets", "icons")
    hello_imgui.add_assets_search_path(str(ASSETS))
    assert len(list(icons.iterdir())) == 37
    for asset in icons.iterdir():
        assert asset.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
        assert hello_imgui.asset_exists(f"icons/{asset.name}")
    for _, suffix, *_ in SELECTION_MODES:
        assert icons.joinpath(f"tool-mode-{suffix}.png").is_file()


def test_periodic_bonds_are_editor_view_state(view, poscar):
    config = Document.open(poscar).config
    assert view.periodic_bonds
    view.show(config)
    assert any(any(key[2]) for key in view.structure.bonds)
    view.periodic_bonds = False
    view.show(config)
    assert not view.structure.periodic_bonds
    assert all(not any(key[2]) for key in view.structure.bonds)
    view.show(doc.set_style(config, "species", ["C"], radius=0.4))
    assert not view.structure.periodic_bonds
    view.periodic_bonds = True
    view.show(config)
    assert any(any(key[2]) for key in view.structure.bonds)


@pytest.mark.parametrize("width,scale", [(900, 1), (240, 1), (900, 1.5)])
def test_toolbar_bounds_scroll_and_tool_hooks(gui, monkeypatch, width, scale):
    from types import SimpleNamespace

    from imgui_bundle import hello_imgui, imgui

    from physics_manim.studio import theme, toolbars
    from physics_manim.studio.app import Studio

    studio = Studio()
    studio.view = SimpleNamespace(periodic_images=False)
    studio.view_box = (0, 0, width, 600)
    monkeypatch.setattr(studio, "crystal_direction", lambda which: (1, 0, 0))
    monkeypatch.setattr(hello_imgui, "im_texture_id_from_asset", lambda path: 1)
    calls, fired, scroll = [], [], []
    studio.tool_callbacks["move"] = lambda: fired.append("move")
    original = toolbars._icon

    def icon(name, asset, tip, size, **kwargs):
        calls.append((name, tip, kwargs.get("enabled", True), size))
        pressed = original(name, asset, tip, size, **kwargs)
        return pressed or name == "move"

    monkeypatch.setattr(toolbars, "_icon", icon)
    end_child = imgui.end_child
    child = imgui.begin_child
    children = []

    def begin_child(name, *args):
        children.append(name)
        return child(name, *args)

    def finish_child():
        if children.pop() == "tools":
            scroll.append(imgui.get_scroll_max_x())
        end_child()

    monkeypatch.setattr(imgui, "begin_child", begin_child)
    monkeypatch.setattr(imgui, "end_child", finish_child)
    io = imgui.get_io()
    io.display_size = imgui.ImVec2(1200, 800)
    io.delta_time = 1 / 60
    io.backend_flags |= imgui.BackendFlags_.renderer_has_textures
    io.set_ini_filename("")
    theme.apply()
    imgui.get_style().font_scale_main = scale
    for _ in range(3):
        imgui.new_frame()
        imgui.set_next_window_pos(imgui.ImVec2(0, 0))
        imgui.set_next_window_size(imgui.ImVec2(1200, 800))
        imgui.begin("host")
        corner = imgui.get_cursor_screen_pos()
        studio.toolbar(corner)
        imgui.end()
        imgui.render()
    left, top, right, bottom = studio.toolbar_box
    assert (left, top, right) == pytest.approx((corner.x, corner.y, corner.x + width))
    vx, vy, vr, vb = studio.vertical_toolbar_box
    assert vx == pytest.approx(left)
    assert vy == pytest.approx(bottom + 2 * imgui.get_style().window_padding.y)
    assert vb <= corner.y + 600 and vr < right
    assert fired == ["move"] * 3
    disabled = [name for name, tip, enabled, _ in calls if not enabled and tip == "coming in F6e"]
    assert set(disabled) == set()
    assert next(size for name, _, _, size in calls if name == "a") == pytest.approx(20 * scale)
    if width == 240:
        assert scroll[-1] > 0


def test_font_awesome_is_merged_at_ds_size(gui, monkeypatch):
    from imgui_bundle import hello_imgui

    from physics_manim.studio import theme

    loaded = []
    monkeypatch.setattr(hello_imgui, "load_font", lambda *args: loaded.append(args))
    theme.load_fonts()
    path, size, params = loaded[-1]
    assert path.endswith("Font_Awesome_6_Free-Solid-900.otf")
    assert size == pytest.approx(theme.FONT_PIXELS * 2 / 3)
    assert params.merge_to_last_font and not params.inside_assets
