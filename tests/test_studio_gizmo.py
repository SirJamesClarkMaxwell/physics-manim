"""E3 modal transforms: DS constraints, document transactions and viewport handles."""

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import ase.io
import numpy as np
import pytest
from ase import Atoms
from ase.build import molecule
from imgui_bundle import imgui
from manimlib import Camera
from scipy.spatial.transform import Rotation

from physics_manim.core.axes import LocalAxes
from physics_manim.core.config import SceneConfig, Source
from physics_manim.studio import document as edits
from physics_manim.studio.app import Studio
from physics_manim.studio.document import Document
from physics_manim.studio.gizmo import numeric_value, snapped
from physics_manim.studio.viewport import Viewport, film_camera

NACL = Path(__file__).parents[1] / "examples/data/nacl.vasp"


@pytest.fixture
def gui():
    context = imgui.create_context()
    yield
    imgui.destroy_context(context)


@pytest.fixture(params=["nacl", "water", "skew"])
def config(request, tmp_path):
    if request.param == "nacl":
        result = SceneConfig(Source.from_file(NACL))
    else:
        atoms = (
            molecule("H2O")
            if request.param == "water"
            else Atoms(
                "CH",
                positions=[(0, 0, 0), (1, 1, 1)],
                cell=[(4, 0, 0), (1, 3, 0), (1, 1, 5)],
                pbc=True,
            )
        )
        path = tmp_path / "structure.extxyz"
        ase.io.write(path, atoms)
        result = SceneConfig(Source.from_file(path))
    return replace(result, axes=(LocalAxes("local").rotated_to((20, 30, 40)),))


@pytest.fixture
def studio(config, gui):
    studio = Studio()
    studio.document = Document(config)
    studio.selection = {0, 1}
    studio.view = Viewport(Camera(**film_camera(resolution=(320, 180))))
    studio.view.show(config)
    studio.view_box = (20, 30, 800, 450)
    return studio


def typed(studio, operation, text, axis=None, plane=False, confirm=True):
    assert studio.begin_transform(operation, (500, 300), axis, plane)
    studio.modal.text = text
    studio.preview_transform((500, 300))
    if confirm:
        assert studio.finish_transform()


@pytest.mark.parametrize(
    "text,expected",
    [
        ("1/8", 0.125),
        ("-.5", -0.5),
        ("1.", 1),
        ("-2/-4", 0.5),
        ("1/0", None),
        ("1/", None),
        ("--1", None),
        ("1.2.3", None),
        ("nan", None),
        ("1/2/3", None),
        ("", None),
    ],
)
def test_numeric_parser(text, expected):
    assert numeric_value(text) == expected


@pytest.mark.parametrize("orientation", ["Global", "Local", "Lattice"])
@pytest.mark.parametrize("axis", range(3))
@pytest.mark.parametrize("plane", [False, True])
def test_constraint_orientation_matrix(studio, orientation, axis, plane):
    studio.transform_orientation = orientation
    assert studio.begin_transform("move", (500, 300), axis, plane)
    s = studio.modal
    primary = orientation if orientation in s.bases else "Global"
    assert s.constraint == (axis, plane, primary)
    assert s.allowed() == ([i for i in range(3) if i != axis] if plane else [axis])
    studio.modal.text = "2"
    delta = studio.evaluate_transform((500, 300))[0]
    direction = s.basis()[:, s.allowed()[0]]
    expected = direction if primary == "Lattice" else direction / np.linalg.norm(direction)
    assert np.allclose(delta, 2 * expected)
    secondary = "Global" if primary != "Global" else "Local"
    s.cycle(axis, plane)
    assert s.constraint == (axis, plane, secondary)
    s.cycle(axis, plane)
    assert s.constraint is None


def test_numbers_preview_cancel_repeat_and_one_undo(studio):
    start = studio.document.config
    typed(studio, "move", "1/2", 0, confirm=False)
    studio.modal.text = "3/"
    studio.preview_transform((500, 300))
    assert not studio.finish_transform()
    studio.modal.text = "1/2"
    studio.preview_transform((500, 300))
    assert studio.document.index == 0
    assert studio.finish_transform(False)
    assert studio.document.config is start
    typed(studio, "move", "1/2", 0)
    assert studio.document.index == 1
    assert np.allclose(
        studio.document.config.structure().site(0).position,
        np.add(start.structure().site(0).position, (0.5, 0, 0)),
    )
    assert studio.repeat_transform()
    assert studio.document.index == 2
    assert np.allclose(
        studio.document.config.structure().site(0).position,
        np.add(start.structure().site(0).position, (1, 0, 0)),
    )
    assert studio.document.undo()
    assert studio.document.undo()
    assert studio.document.config is start


@pytest.mark.parametrize("rotation", [(0, 0, 0), (35, -40, 20)])
@pytest.mark.parametrize("focal", [4, 20])
@pytest.mark.parametrize("projection", ["orthographic", "perspective"])
def test_ray_drags_rotated_perspective_and_skew_planes(studio, rotation, focal, projection):
    studio.view.projection = projection
    studio.view.frame.set_orientation(Rotation.from_euler("xyz", rotation, degrees=True))
    studio.view.frame.set_focal_distance(focal)
    studio.transform_orientation = "Lattice"
    for plane in (False, True):
        assert studio.begin_transform("move", (400, 260), 2 if plane else 0, plane)
        s = studio.modal
        basis = s.basis()
        expected = 0.37 * basis[:, 0] / np.linalg.norm(basis[:, 0])
        if plane:
            expected += 0.23 * basis[:, 1] / np.linalg.norm(basis[:, 1])
        # Place the pointer on the same axis/plane before and after a known world displacement.
        start, end = studio.transform_screen([s.pivot, s.pivot + expected])
        s.mouse = start
        delta = studio.evaluate_transform(end)[0]
        assert np.allclose(delta, expected, atol=1e-6)
        snapped_delta = studio.evaluate_transform(end, ctrl=True)[0]
        coordinates = np.linalg.solve(basis / np.linalg.norm(basis, axis=0), snapped_delta)
        assert np.allclose(coordinates * 10, np.round(coordinates * 10), atol=1e-6)
        studio.finish_transform(False)


@pytest.mark.parametrize("fine,step", [(False, 0.1), (True, 0.01)])
def test_snapping_and_numeric_override(studio, fine, step):
    assert float(snapped(-0.15, 0.1)) == pytest.approx(-0.2)
    assert studio.begin_transform("move", (400, 260), 0)
    s = studio.modal
    start, end = studio.transform_screen([s.pivot, s.pivot + (0.267, 0, 0)])
    s.mouse = start
    delta = studio.evaluate_transform(end, True, fine)[0]
    assert delta[0] == pytest.approx(float(snapped(0.267, step)))
    s.text = ".267"
    assert studio.evaluate_transform(end, True, fine)[0][0] == pytest.approx(0.267)


def mixed(studio):
    config = edits.add_volume(studio.document.config, "box", [0])
    config = edits.add_presets(config, "p", [0], [[(0, (0, 0, 0))]], z=2)
    config = edits.add_measurements(config, "distance", [[(0, (0, 0, 0)), (1, (0, 0, 0))]])
    studio.document = Document(config)
    studio.axes = config.axes[0].name
    studio.volume = config.hide_volumes[0].name
    studio.orbital_selection = [config.orbitals[0].id]
    studio.label_selection = {config.measurements[0].id}
    studio.view.show(config)
    return config


def test_mixed_move_detaches_and_keeps_label_world_displacement(studio):
    start = mixed(studio)
    typed(studio, "move", "2", 0)
    result = studio.document.config
    assert studio.document.index == 1
    assert result.edits
    assert np.allclose(result.axes[0].origin, np.add(start.axes[0].origin, (2, 0, 0)))
    assert result.hide_volumes[0].anchor == ()
    assert result.orbitals[0].centers[0].site is None
    assert np.allclose(
        result.orbitals[0].centers[0].position,
        np.add(start.orbitals[0].centers[0].resolve_position(start.structure()), (2, 0, 0)),
    )
    assert np.allclose(result.measurements[0].offset, (0, 0, 0))
    assert studio.document.undo()
    assert studio.document.config is start


@pytest.mark.parametrize("individual", [False, True])
def test_rotation_and_scale_capabilities(studio, individual):
    start = mixed(studio)
    studio.transform_pivot = "Individual origins" if individual else "Selection centre"
    typed(studio, "rotate", "45", 2)
    result = studio.document.config
    positions = [result.structure().site(i).position for i in (0, 1)]
    original = [start.structure().site(i).position for i in (0, 1)]
    assert np.allclose(positions, original) == individual
    assert result.measurements[0].rotation_degrees == 45
    assert np.allclose(
        result.axes[0].matrix(),
        start.axes[0].matrix() @ Rotation.from_euler("z", 45, degrees=True).as_matrix().T,
    )
    assert bool(result.orbitals[0].centers[0].site is not None) == individual
    before_scale = result
    typed(studio, "scale", "2")
    result = studio.document.config
    assert result.axes == before_scale.axes
    assert result.orbitals == before_scale.orbitals
    assert result.hide_volumes[0].half_sides == tuple(
        2 * np.array(before_scale.hide_volumes[0].half_sides)
    )
    assert result.measurements[0].style.scale == 2
    assert studio.document.index == 2


@pytest.mark.parametrize("operation,value", [("rotate", "90"), ("scale", "2")])
def test_atoms_transform_about_selection_pivot(studio, operation, value):
    start = studio.document.config
    positions = np.array([start.structure().site(i).position for i in (0, 1)])
    pivot = positions.mean(axis=0)
    typed(studio, operation, value, 2 if operation == "rotate" else None)
    result = np.array([studio.document.config.structure().site(i).position for i in (0, 1)])
    expected = (
        Rotation.from_euler("z", 90, degrees=True).apply(positions - pivot)
        if operation == "rotate"
        else 2 * (positions - pivot)
    ) + pivot
    np.testing.assert_allclose(result, expected, atol=1e-8)
    assert studio.document.index == 1
    assert studio.document.undo()
    assert studio.document.config is start


def test_atom_rotation_mouse_snap_and_cancel(studio):
    start = studio.document.config
    assert studio.begin_transform("rotate", (500, 300), 2)
    session = studio.modal
    center = studio.transform_screen(session.pivot)[0]
    session.last_mouse = center + (100, 0)
    end = center + 100 * np.array([np.cos(np.radians(13)), -np.sin(np.radians(13))])
    delta = studio.evaluate_transform(end, ctrl=True)
    assert delta[3] == pytest.approx(15)
    studio.preview_transform(end, ctrl=True)
    assert studio.document.config.edits
    assert studio.finish_transform(False)
    assert studio.document.config is start


def test_two_centre_rotates_about_individual_midpoint(studio):
    config = edits.add_presets(
        studio.document.config, "sigma", [0], [[(0, (0, 0, 0)), (1, (0, 0, 0))]], z=2
    )
    studio.document = Document(config)
    studio.selection.clear()
    studio.orbital_selection = [config.orbitals[0].id]
    studio.transform_pivot = "Individual origins"
    positions = np.array(
        [c.resolve_position(config.structure()) for c in config.orbitals[0].centers]
    )
    _, pivot_positions = studio.transform_targets("rotate")
    assert np.allclose(pivot_positions, positions)
    typed(studio, "rotate", "90", 2)
    centers = studio.document.config.orbitals[0].centers
    assert all(c.site is None for c in centers)
    new = np.array([c.position for c in centers])
    assert np.allclose(new.mean(0), positions.mean(0))
    assert np.allclose(
        new[1] - new[0],
        Rotation.from_euler("z", 90, degrees=True).apply(positions[1] - positions[0]),
    )


def test_handles_and_dimensions(studio):
    for operation in ("move", "rotate", "scale"):
        _, points = studio.transform_targets(operation)
        if not points:
            studio.axes = studio.document.config.axes[0].name
            _, points = studio.transform_targets(operation)
        if not points:
            continue
        pivot = np.mean(points, axis=0)
        geometry = studio.gizmo_geometry(pivot, np.eye(3), operation)
        center, directions, planes, rings = geometry
        if operation != "rotate":
            for axis, direction in enumerate(directions):
                if np.any(direction):
                    assert studio.gizmo_hit(center + direction * 100, geometry, operation) == (
                        axis,
                        False,
                    )
            for corners in planes.values():
                assert np.linalg.norm(corners.mean(0) - center) == pytest.approx(34)
                assert np.linalg.norm(corners[1] - corners[0]) == pytest.approx(14)
        else:
            assert studio.gizmo_hit(center + (100, 0), geometry, operation) == (None, False)
            assert len(rings) == 3


def test_shift_r_and_modal_keyboard_and_mouse_finish(studio, monkeypatch):
    typed(studio, "move", "1", 0)
    io = SimpleNamespace(key_ctrl=False, key_alt=False, key_shift=True)
    assert studio.transform_keys(io, lambda key: key == imgui.Key.r)
    assert studio.document.index == 2
    assert studio.begin_transform("move", (500, 300))
    monkeypatch.setattr(imgui, "is_key_pressed", lambda key, repeat=False: key == imgui.Key.escape)
    studio.modal_input(None)
    assert studio.modal is None and studio.document.index == 2


class Draw:
    """Record overlay primitives without a window or a font atlas."""

    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        return lambda *args: self.calls.append((name, args))


@pytest.mark.parametrize("operation", ["move", "rotate", "scale"])
def test_draw_handles_and_handle_release(studio, monkeypatch, operation):
    mixed(studio)
    studio.tool = operation
    draw = Draw()
    targets, points = studio.transform_targets(operation)
    geometry = studio.gizmo_geometry(np.mean(points, axis=0), np.eye(3), operation)
    center, directions, _, _ = geometry
    mouse = center + (100, 0) if operation == "rotate" else center + directions[0] * 100
    io = imgui.get_io()
    io.mouse_pos = imgui.ImVec2(*mouse)
    monkeypatch.setattr(imgui, "is_mouse_clicked", lambda button: button == 0)
    assert studio.transform_gizmo(draw, True)
    assert studio.modal.handle and studio.modal.targets == targets
    assert draw.calls
    monkeypatch.setattr(imgui, "is_mouse_clicked", lambda button: False)
    monkeypatch.setattr(imgui, "is_mouse_released", lambda button: button == 0)
    studio.modal.text = "1.5"
    studio.modal_input(draw)
    assert studio.modal is None and studio.document.index == 1


def test_numeric_keyboard_backspace_invalid_enter_and_right_cancel(studio, monkeypatch):
    assert studio.begin_transform("move", (500, 300), 0)
    draw = Draw()
    pressed = set()
    monkeypatch.setattr(imgui, "is_key_pressed", lambda key, repeat=False: key in pressed)
    monkeypatch.setattr(imgui, "is_mouse_clicked", lambda button: False)
    monkeypatch.setattr(imgui, "is_mouse_released", lambda button: False)
    for key in (imgui.Key._1, imgui.Key.slash, imgui.Key._0, imgui.Key.enter):
        pressed.clear()
        pressed.add(key)
        studio.modal_input(draw)
    assert studio.modal.text == "1/0" and studio.document.index == 0
    pressed.clear()
    pressed.add(imgui.Key.backspace)
    studio.modal_input(draw)
    pressed.clear()
    pressed.add(imgui.Key._2)
    studio.modal_input(draw)
    assert studio.modal.text == "1/2" and studio.modal.valid
    pressed.clear()
    monkeypatch.setattr(imgui, "is_mouse_clicked", lambda button: button == 1)
    studio.modal_input(draw)
    assert studio.modal is None and studio.document.index == 0
    assert studio.cancelled_right_click


@pytest.mark.parametrize("fine", [False, True])
def test_rotation_and_scale_mouse_snapping(studio, fine):
    mixed(studio)
    pivot = np.mean(studio.transform_targets("rotate")[1], axis=0)
    center = studio.transform_screen(pivot)[0]
    assert studio.begin_transform("rotate", center + (100, 0), 2)
    angle = np.radians(17.3)
    mouse = center + 100 * np.array([np.cos(angle), -np.sin(angle)])
    delta = studio.evaluate_transform(mouse, True, fine)
    step = 0.5 if fine else 5
    assert abs(delta[3]) == pytest.approx(float(snapped(17.3, step)))
    accumulated = studio.modal.angle
    studio.modal.text = "45"
    studio.evaluate_transform(center + (0, 100))
    assert studio.modal.angle == accumulated
    studio.finish_transform(False)
    pivot = np.mean(studio.transform_targets("scale")[1], axis=0)
    center = studio.transform_screen(pivot)[0]
    assert studio.begin_transform("scale", center + (100, 0), 1)
    delta = studio.evaluate_transform(center + (126.7, 0), True, fine)
    factor = float(snapped(1.267, 0.01 if fine else 0.1))
    assert delta[4] == pytest.approx(factor)
    assert np.allclose(delta[2], np.diag([1, factor, 1]))


def test_modal_preview_survives_idle_frame(studio, monkeypatch):
    typed(studio, "move", "1", 0, confirm=False)
    monkeypatch.setattr(studio, "ask_about_changes", lambda: None)
    monkeypatch.setattr(imgui, "is_any_mouse_down", lambda: False)
    monkeypatch.setattr(imgui, "is_any_item_active", lambda: False)
    studio.frame()
    assert studio.modal is not None
    assert studio.document.preview is not None and studio.document.index == 0


def test_fractional_volume_and_cylinder_scaling(studio):
    model = studio.document.config.structure()
    if model.cell is None or abs(np.linalg.det(model.cell)) < 1e-9:
        return  # fractional volumes require a full-rank cell, unlike molecules
    config = edits.add_volume(studio.document.config, "cylinder")
    name = config.hide_volumes[-1].name
    config = edits.set_volume(
        config, name, frame="fractional", center=(0.2, 0.3, 0.4), rotation=(20, 30, 40)
    )
    studio.document = Document(config)
    studio.selection.clear()
    studio.volume = name
    old = config.hide_volumes[-1]
    typed(studio, "move", "1", 0)
    moved = studio.document.config.hide_volumes[-1]
    assert np.allclose(
        np.array(moved.center) @ model.cell, np.array(old.center) @ model.cell + (1, 0, 0)
    )
    typed(studio, "rotate", "35", 1)
    rotated = studio.document.config.hide_volumes[-1]
    expected_z = np.linalg.inv(np.array(model.cell).T) @ Rotation.from_euler(
        "y", 35, degrees=True
    ).apply(np.array(model.cell).T @ moved.axes()[:, 2])
    assert np.allclose(rotated.axes()[:, 2], expected_z / np.linalg.norm(expected_z))
    typed(studio, "scale", "2", 0)
    scaled = studio.document.config.hide_volumes[-1]
    cell = np.array(model.cell).T
    axis_scale = np.linalg.norm(
        np.linalg.inv(cell) @ np.diag([2, 1, 1]) @ cell @ rotated.axes(), axis=0
    )
    radial = max(axis_scale[:2], key=lambda value: abs(value - 1))
    assert scaled.radius == pytest.approx(rotated.radius * radial)
    assert scaled.half_height == pytest.approx(rotated.half_height * axis_scale[2])


def test_transforms_save_and_reload(studio, tmp_path):
    mixed(studio)
    typed(studio, "move", ".37", 1)
    typed(studio, "rotate", "23.4", 2)
    typed(studio, "scale", "1.27", 0)
    path = tmp_path / "transformed.yaml"
    studio.document.save(path)
    loaded = Document.load(path)
    assert loaded.config == studio.document.config


def test_preview_stays_absolute_when_view_rebuilds(studio):
    studio.selection = {site.id for site in studio.document.config.structure().sites}
    original = studio.document.config
    assert studio.begin_transform("move", (500, 300), 0)
    s = studio.modal
    start = studio.transform_screen(s.pivot)[0]
    s.mouse = start
    origin = studio.view.structure.origin.copy()
    for distance in (0.3, 0.7, 0.4):
        mouse = studio.transform_screen(s.pivot + (distance, 0, 0))[0]
        studio.preview_transform(mouse)
        studio.view.show(studio.document.config)
        assert np.allclose(studio.view.structure.origin, origin)
        assert np.allclose(
            studio.document.config.structure().site(0).position,
            np.add(original.structure().site(0).position, (distance, 0, 0)),
        )
    studio.finish_transform(False)
    studio.view.show(studio.document.config)
    assert np.allclose(studio.view.structure.origin, origin)


def test_ds_numeric_editing_toggles_sign_and_limits_punctuation(studio):
    assert studio.begin_transform("move", (500, 300))
    session = studio.modal
    for char in "12-":
        session.append_numeric(char)
    assert session.text == "-12"
    session.append_numeric("-")
    assert session.text == "12"
    for char in "..5//.25..":
        session.append_numeric(char)
    assert session.text == "12.5/.25"
    assert numeric_value(session.text) == 50


def test_preview_reuses_model_and_skips_unchanged_delta(studio, monkeypatch):
    assert studio.begin_transform("move", (500, 300), 0)

    def no_read(source):
        raise AssertionError("preview reparsed source")

    monkeypatch.setattr(Source, "read", no_read)
    studio.modal.text = "0.2"
    studio.preview_transform((500, 300))
    assert studio.modal.valid
    first = studio.document.preview
    assert first is not None
    studio.preview_transform((500, 300))
    assert studio.document.preview is first
    studio.modal.text = "0.4"
    studio.preview_transform((500, 300))
    assert studio.modal.valid
    assert studio.document.preview is not first
