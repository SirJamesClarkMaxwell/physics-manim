"""E5: editor shells, mesh reuse and separation from film rendering (also XYZ)."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import ase.io
import numpy as np
import pytest
from ase.build import molecule
from manimlib import Camera, Group, Surface

from physics_manim.core.config import SceneConfig, Source
from physics_manim.gl.structure import Structure
from physics_manim.studio import document as doc
from physics_manim.studio.selection import SelectionShells, shell
from physics_manim.studio.viewport import Viewport


@pytest.fixture(params=["nacl", "xyz"])
def config(request, tmp_path):
    path = Path(__file__).parents[1] / "examples/data/nacl.vasp"
    if request.param == "xyz":
        path = tmp_path / "water.xyz"
        ase.io.write(path, molecule("H2O"))
    config = SceneConfig(source=Source.from_file(path))
    config = doc.add_free_preset(config, "p", [0], (0, 0, 0), n=2, z=1.0)
    return doc.set_orbital_style(config, config.orbitals[0].id, resolution=20)


def test_selection_lifecycle_reuses_mesh_and_never_enters_film(config):
    view = Viewport(Camera(resolution=(320, 180)))
    view.show(config)
    view.home()
    structure = view.structure
    site = next(iter(structure.atoms))
    bond = next(k for k, m in structure.bonds.items() if m.submobjects)
    orbital = config.orbitals[0].id
    baseline = view.image().copy()
    view.set_selection({site}, {bond}, [orbital])
    assert set(view.selection_outlines) == {("site", site), ("bond", bond), ("orbital", orbital)}
    assert all(g.submobjects for g in view.selection_outlines.values())
    old = dict(view.selection_outlines)
    for key, source in [
        (("site", site), structure.atoms[site]),
        (("bond", bond), structure.bonds[bond]),
        (("orbital", orbital), structure.orbitals[orbital]),
    ]:
        body = next(m for m in source.get_family() if isinstance(m, Surface) and m.has_points())
        assert np.shares_memory(old[key][0].data, body.data)
        assert old[key] not in structure.get_family()
    view.set_selection({site}, {bond}, [orbital])
    assert all(view.selection_outlines[k] is m for k, m in old.items())
    view.render()
    selected = np.asarray(view.camera.get_image()).copy()
    assert not np.array_equal(selected, baseline)
    np.testing.assert_array_equal(view.image(), baseline)  # PNG/film export excludes marks too
    film = Structure.from_config(config)
    assert not any(isinstance(m, SelectionShells) for m in film.get_family())
    assert not hasattr(film, "selection_outlines")
    view.set_selection()
    assert not view.selection_outlines and not view.selection_shells.submobjects
    view.render()
    np.testing.assert_array_equal(np.asarray(view.camera.get_image()), baseline)


def test_selection_follows_rebuilt_and_hidden_bodies(config):
    view = Viewport(Camera(resolution=(320, 180)))
    view.show(config)
    site = next(iter(view.structure.atoms))
    orbital = config.orbitals[0].id
    view.set_selection({site}, (), [orbital])
    atom, mesh = (
        view.selection_outlines[("site", site)],
        view.selection_outlines[("orbital", orbital)],
    )
    config = doc.set_orbital_style(config, orbital, opacity=0.4)
    view.show(config)
    view.set_selection({site}, (), [orbital])
    assert view.selection_outlines[("site", site)] is atom
    assert view.selection_outlines[("orbital", orbital)] is mesh
    config = doc.set_orbital_style(config, orbital, resolution=24)
    view.show(config)
    view.set_selection({site}, (), [orbital])
    assert view.selection_outlines[("orbital", orbital)] is not mesh
    view.show(doc.set_visible(config, [site], False))
    view.set_selection({site})
    assert not view.selection_outlines[("site", site)].submobjects


@pytest.mark.parametrize("raises", [False, True])
@pytest.mark.parametrize("initial", [False, True])
def test_depth_writes_are_disabled_and_restored_even_on_error(raises, initial):
    camera = Camera(resolution=(32, 18))
    camera.fbo.use()
    camera.fbo.depth_mask = initial

    def draw(*args):
        assert camera.ctx.fbo.depth_mask is False
        if raises:
            raise RuntimeError("render failed")

    with patch.object(Group, "render", draw):
        if raises:
            with pytest.raises(RuntimeError, match="render failed"):
                SelectionShells().render(camera.ctx, {})
        else:
            SelectionShells().render(camera.ctx, {})
    assert camera.fbo.depth_mask is initial


def test_polyhedron_shells_face_outward():
    from physics_manim.gl.structure import _polyhedron

    for shape in ("cube", "tetrahedron", "octahedron"):
        for face in _polyhedron(shape, 1, "#FFFFFF").submobjects:
            hull = shell(face, np.zeros(3))
            normals = hull.get_unit_normals()
            assert np.mean(np.sum(normals * hull.get_points(), axis=1)) > 0


@pytest.mark.parametrize("shape", ["sphere", "cube"])
def test_wireframe_sites_and_line_bonds_still_create_surface_shells(config, shape):
    config = doc.set_style(config, "sites", [0], mode="wireframe", shape=shape)
    config = doc.set_style(config, "bonds", ["default"], shape="line")
    view = Viewport(Camera(resolution=(320, 180)))
    view.show(config)
    bond = next(k for k, m in view.structure.bonds.items() if m.submobjects)
    view.set_selection({0}, {bond})
    assert view.selection_outlines[("site", 0)].family_members_with_points()
    assert view.selection_outlines[("bond", bond)].family_members_with_points()
    view.render()


def test_selected_label_outlines_glyphs_and_keeps_55_percent_of_its_colour():
    from physics_manim.studio import measure

    draw = MagicMock()
    draw.vtx_buffer.size.return_value = 0
    own = (0.2, 0.4, 0.8)
    host = SimpleNamespace(
        preferences=SimpleNamespace(label_size=24),
        measurement_labels=lambda: [("pin", "2.82 A", (10, 20), 0, 1, own, True)]
    )
    with (
        patch.object(measure.imgui, "get_font_size", return_value=16),
        patch.object(measure.imgui, "calc_text_size", return_value=SimpleNamespace(x=40, y=16)),
        patch.object(measure.imgui, "get_font"),
        patch.object(measure.imgui, "get_color_u32", side_effect=lambda rgba: tuple(rgba)),
    ):
        measure.MeasureMixin.draw_measurements(host, draw)
    assert draw.add_text.call_count == len(measure.LABEL_OUTLINE) + 1
    assert draw.add_text.call_args.args[1] == 24
    np.testing.assert_allclose(
        draw.add_text.call_args.args[3],
        (*(0.55 * np.array(own) + 0.45 * np.array(measure.SELECTION_RGB)), 1),
    )
    draw.add_rect.assert_not_called()


@pytest.mark.parametrize("pattern", ["solid", "dashed", "dotted", "dashdot"])
def test_line_bond_shells_include_every_dash_and_dot(pattern):
    from manimlib import Line

    config = SceneConfig(source=Source.from_file("examples/data/nacl.vasp"))
    config = doc.set_style(config, "bonds", ["default"], shape="line", pattern=pattern)
    view = Viewport(Camera(resolution=(320, 180)))
    view.show(config)
    bond, body = next((k, m) for k, m in view.structure.bonds.items() if m.submobjects)
    pieces = [m for m in body.get_family() if isinstance(m, (Line, Surface)) and m.has_points()]
    if pattern == "dashdot":
        assert sum(isinstance(m, Line) for m in pieces) == 3
        assert sum(isinstance(m, Surface) for m in pieces) == 3
    view.set_selection(bonds={bond})
    assert len(view.selection_outlines[("bond", bond)]) == len(pieces)


@pytest.mark.parametrize("kind", ["atom", "bond"])
@pytest.mark.parametrize("zoom", [1.0, 0.65])
def test_opaque_selection_has_three_pixel_gold_rim_outside_body(kind, zoom):
    from manimlib import Cylinder, Sphere
    from manimlib.utils.shaders import PROGRAM_UNIFORM_MIRRORS

    # Manim keys this global cache by id(program), which can be reused across test contexts.
    PROGRAM_UNIFORM_MIRRORS.clear()

    # Isolate an opaque body: translucent orbitals cannot make this assertion pass.
    body = (
        Sphere(radius=0.7, color="#55AA88")
        if kind == "atom"
        else Cylinder(radius=0.17, height=1.5, axis=(0, 1, 0), color="#AAAAAA")
    )
    camera = Camera(resolution=(1200, 675), samples=4)
    view = Viewport(camera)
    view.structure = SimpleNamespace(
        atoms={0: body} if kind == "atom" else {},
        bonds={0: body} if kind == "bond" else {},
        images={}, orbitals={},
    )
    view.frame.set_height(8 * zoom)
    view.set_selection(sites={0}, bonds={0})
    camera.capture(body)
    baseline = np.asarray(camera.get_image()).copy()[:, :, :3].astype(float)
    camera.capture(view.selection_shells, body)
    selected = np.asarray(camera.get_image())[:, :, :3].astype(float)
    gold_rgb = np.array([0.91, 0.52, 0.02]) * 255
    silhouette = baseline.max(axis=2) > 0
    gold = np.all(np.abs(selected - gold_rgb) < 5, axis=2)
    assert np.count_nonzero(gold & ~silhouette) > 100
    assert not np.any(np.all(np.abs(baseline - gold_rgb) < 5, axis=2))
    y = selected.shape[0] // 2
    pixels = np.flatnonzero(silhouette[y])
    assert len(pixels) > 10
    # Integrate MSAA coverage across both edges, including partially covered body pixels.
    coverage = ((selected[y] - baseline[y]) @ gold_rgb) / (gold_rgb @ gold_rgb)
    middle = int(np.mean(pixels))
    widths = [coverage[:middle].sum(), coverage[middle:].sum()]
    assert all(2.5 <= width <= 3.5 for width in widths), widths
    outside = np.flatnonzero(gold[y] & ~silhouette[y])
    runs = np.split(outside, np.flatnonzero(np.diff(outside) > 1) + 1)
    assert len(runs) == 2 and all(2 <= len(run) <= 4 for run in runs)
