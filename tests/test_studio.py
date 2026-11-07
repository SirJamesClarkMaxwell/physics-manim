"""Studio (F6): document edits with undo, and the view built from the same config."""

import shutil
from dataclasses import replace

import ase.io
import numpy as np
import pytest
from ase.build import bulk, molecule
from ase.data import chemical_symbols
from manimlib import Camera

from physics_manim.core import config as configs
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
    assert view.hit(x, y) == ("site", 0)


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
