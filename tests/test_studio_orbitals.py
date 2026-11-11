"""F6e E1: Defect-Studio orbital presets in the studio (menu edits, drawing, picking)."""

from dataclasses import replace
from pathlib import Path

import ase.io
import numpy as np
import pytest
from ase.build import molecule
from manimlib import Camera

from physics_manim.core.config import PresetOrbital, SceneConfig, Source
from physics_manim.core.quantum_chem import AtomicOrbital, Orbital, orbitals_from_config
from physics_manim.core.style import Iso
from physics_manim.gl import orbitals as gl_orbitals
from physics_manim.gl.structure import Structure
from physics_manim.studio import document as doc
from physics_manim.studio.viewport import Viewport, _ray_mesh, film_camera

NACL = Path(__file__).parents[1] / "examples/data/nacl.vasp"
ORIGIN = (0, 0, 0)


@pytest.fixture
def nacl():
    return SceneConfig(source=Source.from_file(NACL))


@pytest.fixture
def gui():
    """An ImGui context for studio methods that read the keyboard's modifiers."""
    from imgui_bundle import imgui

    context = imgui.create_context()
    yield
    imgui.destroy_context(context)


@pytest.fixture
def water(tmp_path):
    path = tmp_path / "water.xyz"
    ase.io.write(path, molecule("H2O"))
    return SceneConfig(source=Source.from_file(path))


def test_one_centre_presets_go_on_every_selected_atom(nacl):
    chlorines = [[(i, ORIGIN)] for i in (1, 3, 5)]
    config = doc.add_presets(nacl, "p", [0], chlorines)
    added = config.orbitals
    assert [o.centers[0].site for o in added] == [1, 3, 5]
    assert {o.member for o in added} == {0}
    config = doc.add_presets(config, "p", [0, 1, 2], chlorines)  # "All lobes" on three atoms
    assert len(config.orbitals) == 3 + 9
    assert len({o.id for o in config.orbitals}) == 12  # names stay unique


def test_two_centre_presets_need_two_atoms_and_report_missing_charges(nacl):
    with pytest.raises(ValueError, match="2 atom"):
        doc.add_presets(nacl, "sigma", [0], [[(3, ORIGIN)]])
    assert doc.missing_charges(nacl, "sigma", [3, 34]) == ["Na 3p"]
    assert doc.missing_charges(nacl, "pi", [3, 1]) == []
    with pytest.raises(ValueError, match="Na 3p"):
        doc.add_presets(nacl, "sigma", [0], [[(3, ORIGIN), (34, ORIGIN)]])
    config = doc.add_presets(nacl, "sigma", [0], [[(3, ORIGIN), (34, ORIGIN)]], z=2.5)
    chlorine, sodium = config.orbitals[0].centers
    assert chlorine.z is None and sodium.z == 2.5  # explicit Z only where the table has none
    orbitals_from_config(config)  # resolves (normalised on a capped grid)


def test_free_preset_needs_n_and_z(water):
    config = doc.add_free_preset(water, "d", [1], (0.5, 0, 0), n=3, z=2.0)
    center = config.orbitals[0].centers[0]
    assert center.site is None and center.n == 3 and center.z == 2.0
    with pytest.raises(ValueError):
        doc.add_free_preset(water, "sigma", [0], (0, 0, 0), n=2, z=1.0)


def test_record_edits_keep_the_id_and_detach_in_place(water):
    config = doc.add_presets(water, "p", [1], [[(0, ORIGIN)]])
    key = config.orbitals[0].id
    record = config.orbitals[0]
    config = doc.set_orbital_record(config, key, replace(record, member=2, phase_flipped=True))
    assert config.orbitals[0].member == 2 and config.orbitals[0].phase_flipped
    with pytest.raises(ValueError, match="ID"):
        doc.set_orbital_record(config, key, replace(record, id="other"))
    before = orbitals_from_config(config)[key]
    config = doc.detach_orbital(config, key)
    center = config.orbitals[0].centers[0]
    assert center.site is None and center.z is not None
    after = orbitals_from_config(config)[key]
    points = np.random.default_rng(0).normal(size=(50, 3))
    from physics_manim.core.quantum_chem import evaluate

    assert np.allclose(evaluate(before, points), evaluate(after, points))


def _structure(config, **kwargs):
    return Structure.from_config(config, **kwargs)


def test_opacity_repaints_and_isovalue_reuses_the_samples(water, monkeypatch):
    config = doc.add_presets(water, "p", [0], [[(0, ORIGIN)]])
    key = config.orbitals[0].id
    first = _structure(config)
    mesh = first.orbitals[key]
    assert isinstance(mesh, gl_orbitals.MeshSurface)
    calls = []
    original = gl_orbitals.evaluate
    monkeypatch.setattr(gl_orbitals, "evaluate", lambda *a: calls.append(1) or original(*a))
    lighter = doc.set_orbital_style(config, key, opacity=0.4)
    second = _structure(lighter, reuse=first)
    assert second.orbitals[key] is mesh  # the same mesh, painted again
    assert np.allclose(mesh.data["rgba"][:, 3], 0.4)
    tighter = doc.set_orbital_style(lighter, key, iso=Iso("enclosed", 0.5))
    third = _structure(tighter, reuse=second)
    assert third.orbitals[key] is not mesh  # remeshed ...
    assert calls == []  # ... from the samples already taken


@pytest.mark.parametrize("n", [2, 3])
@pytest.mark.parametrize("radial, signs", [("hydrogenic", {-1, 1}), ("slater", {1})])
def test_enclosed_s_phases_follow_radial_model(water, n, radial, signs):
    config = doc.add_free_preset(water, "s", [0], (0, 0, 0), n=n, z=1.0)
    record = replace(config.orbitals[0], radial=radial)
    config = doc.set_orbital_record(config, record.id, record)
    mob = _structure(config).orbitals[record.id]
    assert set(np.unique(mob.signs)) == signs


def test_the_survey_sigma_3p_shows_its_negative_phase(nacl):
    config = doc.add_presets(nacl, "sigma", [0], [[(3, ORIGIN), (34, ORIGIN)]], z=2.5)
    mob = _structure(config).orbitals[config.orbitals[0].id]
    assert (mob.signs < 0).sum() > 0.1 * len(mob.signs)


def test_orbital_rays_hit_lobes_and_miss_the_node():
    pz = Orbital(((AtomicOrbital((0, 0, 0), 2, 1, 0, 1.0), 1.0),))
    samples = gl_orbitals.sample_orbital(pz, 48, None)
    mesh, _ = gl_orbitals.signed_mesh(
        samples, gl_orbitals.orbital_level(samples, None, Iso("enclosed", 0.9))
    )
    surface = gl_orbitals.MeshSurface(mesh)
    along_x = np.array([-1.0, 0, 0])
    assert _ray_mesh(surface, np.array([20.0, 0, 2.0]), along_x) is not None  # upper lobe
    assert _ray_mesh(surface, np.array([20.0, 0, 0.0]), along_x) is None  # nodal plane z = 0
    near = _ray_mesh(surface, np.array([0, 0, 20.0]), np.array([0, 0, -1.0]))
    far = _ray_mesh(surface, np.array([0, 0, 20.0]), np.array([0, 0, -2.0]))
    assert near == pytest.approx(2 * far)  # t counts in units of the ray, nearest crossing


def test_editing_an_orbital_keeps_the_structure_and_draws_it_apart(water):
    view = Viewport(Camera(**film_camera(resolution=(320, 180))))
    config = doc.add_presets(water, "p", [0], [[(0, ORIGIN)]])
    key = config.orbitals[0].id
    view.show(config)
    structure, mob = view.structure, view.structure.orbitals[key]
    assert mob not in structure.get_family()  # its own render batch
    view.show(doc.set_orbital_style(config, key, opacity=0.3))
    assert view.structure is structure  # atoms and bonds are not read again
    view.orbital_preview = {key}
    view.show(doc.set_orbital_style(config, key, iso=Iso("enclosed", 0.6)))
    assert view.structure is structure
    coarse = len(view.structure.orbitals[key].get_points())
    view.orbital_preview = set()
    view.show(doc.set_orbital_style(config, key, iso=Iso("enclosed", 0.6)))
    assert len(view.structure.orbitals[key].get_points()) > coarse  # full resolution again
    view.show(doc.set_style(config, "species", ["O"], radius=0.4))
    assert view.structure is not structure  # anything else rebuilds as before
    view.render()


def test_z_drag_samples_coarse_then_restores_quality_and_one_undo(water, monkeypatch):
    from physics_manim.studio.app import Studio
    from physics_manim.studio.document import Document

    studio = Studio()
    config = doc.add_free_preset(water, "p", [0], (0, 0, 0), n=2, z=2)
    key = config.orbitals[0].id
    studio.document = Document(config)
    studio.view = Viewport(Camera(resolution=(320, 180)))
    studio.view.show(config)
    calls = []
    evaluate = gl_orbitals.evaluate

    def record(orbital, points):
        calls.append((*points.shape, 3) if isinstance(points, gl_orbitals.Grid) else np.asarray(points).shape)
        return evaluate(orbital, points)

    monkeypatch.setattr(gl_orbitals, "evaluate", record)
    studio.preview_orbital(key, True)
    for z in (20, 30, 40):
        orbital = replace(
            config.orbitals[0], centers=(replace(config.orbitals[0].centers[0], z=z),)
        )
        studio.act(doc.set_orbital_record, key, orbital, preview=f"{key} Z 0")
        studio.view.show(studio.document.config)
    assert max(np.prod(shape[:-1]) for shape in calls) < 30**3
    calls.clear()
    studio.preview_orbital(key, False)
    studio.view.show(studio.document.config)
    assert max(np.prod(shape[:-1]) for shape in calls) >= 48**3
    studio.document.commit()
    assert studio.document.index == 1
    assert studio.document.undo()
    assert studio.document.config is config


def test_compact_high_z_grid_scales_without_growing():
    grids = [
        gl_orbitals.sample_orbital(
            Orbital(((AtomicOrbital((0, 0, 0), 2, 1, 0, z), 1),)), 48, None
        ).grid
        for z in (2, 20, 100)
    ]
    assert all(max(grid.shape) <= 49 for grid in grids)  # endpoint rounding can add one sample
    np.testing.assert_allclose(np.array(grids[1].step) / 5, grids[2].step)


def test_preset_records_round_trip_through_the_studio_document(water, tmp_path):
    config = doc.add_presets(water, "sp3", [0, 1, 2, 3], [[(0, ORIGIN)]])
    config = doc.set_orbital_style(config, config.orbitals[0].id, opacity=0.5, resolution=32)
    from physics_manim.core import config as configs

    path = tmp_path / "scene.yaml"
    configs.save(config, path)
    loaded = configs.load(path)
    assert loaded.orbitals == config.orbitals
    assert all(isinstance(o, PresetOrbital) for o in loaded.orbitals)
    assert loaded.style.orbitals == config.style.orbitals


# --- F6e E2: periodic images -----------------------------------------------------------------


def test_periodic_images_close_the_cell_with_every_bond(nacl):
    plain = Structure.from_config(nacl)
    closed = Structure.from_config(nacl, periodic_images=True)
    assert not plain.images
    assert len(closed.atoms) + len(closed.images) == 125  # 5 x 5 x 5 ions
    assert len(closed.bonds) + len(closed.image_bonds) == 3 * 5 * 5 * 4
    cell = np.array(nacl.structure().cell)
    for (site, shift), mob in closed.images.items():
        assert any(shift) and set(shift) <= {0, 1}
        expected = closed.point(np.add(nacl.structure().site(site).position, np.dot(shift, cell)))
        assert np.allclose(mob.get_center(), expected, atol=1e-6)


def test_images_follow_pbc_axes_and_skewed_cells(tmp_path):
    from ase import Atoms

    slab = Atoms("C", positions=[(0, 0, 0)], cell=[(2, 0, 0), (1, 2, 0), (0, 0, 10)])
    slab.pbc = (True, True, False)
    path = tmp_path / "slab.xyz"  # extended XYZ keeps the PBC flags
    ase.io.write(path, slab, format="extxyz")
    config = SceneConfig(source=Source.from_file(path))
    images = Structure.from_config(config, periodic_images=True).images
    assert set(images) == {(0, (1, 0, 0)), (0, (0, 1, 0)), (0, (1, 1, 0))}  # not along z


def test_an_image_is_picked_as_its_site_with_its_shift(nacl):
    view = Viewport(Camera(**film_camera(resolution=(480, 270))))
    view.periodic_images = True
    view.show(nacl)
    view.frame.reorient(0, 0)
    structure = view.structure
    cell = np.array(nacl.structure().cell)
    picked = 0
    for site, shift in structure.images:
        point = structure.point(np.add(nacl.structure().site(site).position, np.dot(shift, cell)))
        x, y = view.project_all([point])[0][:2]
        hit = view.hit(x, y)
        picked += hit == ("site", site, shift)
    assert picked > 0  # images on top are hit as (site, shift); the rest lie behind atoms


# --- F6e E4: distance and angle pins -------------------------------------------------------


def test_pins_are_added_once_whichever_way_round(nacl):
    config = doc.add_measurements(nacl, "distance", [((3, ORIGIN), (34, ORIGIN))])
    same = doc.add_measurements(config, "distance", [((34, ORIGIN), (3, ORIGIN))])
    assert same.measurements == config.measurements  # DS: M is add-only, idempotent
    image = doc.add_measurements(config, "distance", [((0, ORIGIN), (0, (1, 0, 0)))])
    pin = image.measurements[-1]
    from physics_manim.core.config import measurement_value

    assert measurement_value(pin, nacl.structure())[0] == pytest.approx(11.28)  # not zero
    angle = doc.add_measurements(image, "angle", [((20, ORIGIN), (3, ORIGIN), (34, ORIGIN))])
    again = doc.add_measurements(angle, "angle", [((34, ORIGIN), (3, ORIGIN), (20, ORIGIN))])
    assert len(again.measurements) == len(angle.measurements) == 3
    assert measurement_value(angle.measurements[-1], nacl.structure())[0] == pytest.approx(90)
    gone = doc.remove_measurements(again, [pin.id])
    assert pin.id not in {m.id for m in gone.measurements}
    flipped = doc.set_measurements(again, [pin.id], flipped=True, scale=1.5)
    record = next(m for m in flipped.measurements if m.id == pin.id)
    assert record.flipped and record.style.scale == 1.5


def test_bond_angles_pair_every_two_bonds_at_a_site():
    bonds = [(0, 1, (0, 0, 0)), (0, 2, (0, 0, 0)), (3, 0, (1, 0, 0))]
    angles = doc.bond_angles(None, bonds)
    at_zero = [a for a in angles if a[1] == (0, ORIGIN)]
    assert len(at_zero) == 3  # three bonds at site 0 -> three angles
    assert ((3, (-1, 0, 0))) in {arm for a in at_zero for arm in (a[0], a[2])}


def test_m_chords_measure_the_selection_and_everything(nacl, gui, tmp_path):
    from imgui_bundle import imgui

    from physics_manim.studio.app import Studio

    path = tmp_path / "nacl.vasp"
    path.write_bytes(NACL.read_bytes())
    studio = Studio()
    studio.open(str(path))
    studio.view = Viewport(Camera(**film_camera(resolution=(320, 180))))
    studio.view.show(studio.document.config)
    pressed = set()
    io = imgui.get_io()

    def chord(ctrl=False, shift=False, alt=False, key=imgui.Key.m):
        io.key_ctrl, io.key_shift, io.key_alt = ctrl, shift, alt
        pressed.clear()
        pressed.add(key)
        return studio.measure_keys(io, lambda k: k in pressed)

    studio.selection, studio.order, studio.hits = {3, 34}, [3, 34], [(3, ORIGIN), (34, ORIGIN)]
    assert chord()
    assert [m.kind for m in studio.document.config.measurements] == ["distance"]
    studio.selection, studio.order = {2, 3, 34}, [2, 3, 34]
    studio.hits = [(2, ORIGIN), (3, ORIGIN), (34, ORIGIN)]
    chord(shift=True)
    angle = studio.document.config.measurements[-1]
    assert angle.kind == "angle" and angle.points[1].site == 3  # the vertex has both bonds
    chord(ctrl=True)
    drawn = len(studio.drawn_bond_keys())
    assert sum(m.kind == "distance" for m in studio.document.config.measurements) == drawn
    chord(ctrl=True, alt=True)
    assert all(m.kind == "angle" for m in studio.document.config.measurements)
    studio.selection, studio.hits, studio.order, studio.bond_selection = set(), [], [], set()
    chord()  # nothing selected: the two-click tool
    assert studio.tool == "measure_distance"
    studio.measure_click(("site", 0, ORIGIN))
    studio.measure_click(("site", 0, (1, 0, 0)))
    assert studio.document.config.measurements[-1].kind == "distance"
    io.key_ctrl = io.key_shift = io.key_alt = False
