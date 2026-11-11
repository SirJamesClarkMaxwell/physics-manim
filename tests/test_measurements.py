"""E4 pins: keyboard matrix, persistence and the rendered film's screen positions."""

import itertools
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from ase import Atoms
from ase.io import write
from imgui_bundle import imgui
from manimlib import Camera
from PIL import ImageFont

from physics_manim.core.config import (
    Measurement,
    MeasurementStyle,
    SceneConfig,
    Source,
    Towards,
    measurement_value,
)
from physics_manim.gl.structure import Structure
from physics_manim.studio import document as edits
from physics_manim.studio.measure import MeasureMixin
from physics_manim.studio.theme import ui_font
from physics_manim.studio.viewport import Viewport, film_camera


@pytest.fixture(params=[False, True], ids=["xyz", "skew-cell"])
def config(tmp_path, request):
    atoms = Atoms("CNO", positions=[(-1, 0, 0), (0, 0, 0), (0, 1, 0)])
    if request.param:
        atoms.set_cell([(4, 1, 0), (0, 5, 1), (0, 0, 6)])
        atoms.pbc = True
    path = tmp_path / ("atoms.extxyz" if request.param else "atoms.xyz")
    write(path, atoms)
    return SceneConfig(Source.from_file(path))


class Harness(MeasureMixin):
    def __init__(self, config):
        self.document = edits.Document(config)
        self.selection = {0, 1, 2}
        self.label_selection = set()
        self.bond_selection = set()
        self.hits = [(i, (0, 0, 0)) for i in range(3)]

    def ordered_hits(self):
        return self.hits

    def drawn_bond_keys(self, among=None):
        return [(0, 1, (0, 0, 0)), (1, 2, (0, 0, 0))]

    def act(self, operation, *args, **kwargs):
        self.document.apply(operation(self.document.config, *args, **kwargs))

    def to_screen(self, points):
        return np.column_stack([(points[:, 0] + 1) * 240, (1 - points[:, 1]) * 135])


@pytest.fixture(scope="module")
def camera():
    return Camera(**film_camera(resolution=(480, 270)))


@pytest.mark.parametrize("ctrl,shift,alt", list(itertools.product([False, True], repeat=3)))
def test_modifier_matrix(config, ctrl, shift, alt, tmp_path):
    studio = Harness(config)
    kind = "angle" if shift else "distance"
    groups = (
        edits.bond_angles(config, studio.drawn_bond_keys()) if shift else [tuple(studio.hits[:2])]
    )
    initial = edits.add_measurements(config, kind, groups)
    studio.document.apply(initial)
    io = SimpleNamespace(key_ctrl=ctrl, key_shift=shift, key_alt=alt)
    studio.measure_keys(io, lambda k: k == imgui.Key.m)
    pins = studio.document.config.measurements
    assert bool(pins) == (not alt)
    if ctrl and not alt and not shift:
        assert len(pins) == 2
    result = studio.document.config
    studio.measure_keys(io, lambda k: k == imgui.Key.m)
    assert studio.document.config == result
    path = tmp_path / "pins.yaml"
    studio.document.save(path)
    assert edits.Document.load(path).config.measurements == pins
    if result != initial:
        assert studio.document.undo()
        assert studio.document.config == initial
        assert studio.document.redo()
        assert studio.document.config == result


def test_values_zero_arm_and_images(config):
    angle = Measurement("angle", "angle", tuple(Towards(i) for i in range(3)))
    assert measurement_value(angle, config.structure())[0] == pytest.approx(90)
    bad = replace(angle, points=(Towards(1), Towards(1), Towards(2)))
    with pytest.raises(ValueError, match="zero arm"):
        replace(config, measurements=(bad,)).validate()
    if config.structure().cell is not None:
        pin = Measurement("image", "distance", (Towards(0), Towards(0, (1, 0, 0))))
        assert measurement_value(pin, config.structure())[0] == pytest.approx(np.sqrt(17))


@pytest.mark.parametrize("orientation", [(0, 0), (120, 65)])
@pytest.mark.parametrize("kind", ["distance", "angle"])
@pytest.mark.parametrize(
    "aligned,flipped,scale", [(True, True, 1.4), (True, False, 1), (False, True, 0.7)]
)
def test_rendered_film_matches_studio(config, camera, orientation, kind, aligned, flipped, scale):
    points = tuple(Towards(i) for i in range(2 if kind == "distance" else 3))
    pin = Measurement(
        "pin",
        kind,
        points,
        offset=(0.2, 0.3, 0.1),
        rotation_degrees=27,
        align_to_bond=aligned,
        flipped=flipped,
        style=MeasurementStyle((1, 0, 1), scale),
    )
    config = replace(config, measurements=(pin, replace(pin, id="hidden", visible=False)))
    camera.frame.reorient(*orientation)
    camera.frame.move_to((0.3, -0.2, 0.1))
    camera.frame.set_height(5)
    studio = Harness(config)
    studio.view = Viewport(camera)
    studio.view.projection = "perspective"  # Match the unchanged film camera in this parity test.
    studio.view.show(config)
    assert not studio.view.structure.measurement_labels.submobjects
    expected = studio.measurement_labels()[0]
    film = Structure.from_config(config, frame=camera.frame, measurement_resolution=(480, 270))
    film.apply_depth_test()
    film.update(0)
    assert len(film.measurement_labels) == 1
    film.see_through_last()
    assert film.submobjects[-1] is film.measurement_labels
    label = film.measurement_labels[0]
    assert label.text == expected[1]
    flat = np.concatenate([p.flat_points for p in label.get_family() if p.has_points()])
    bounds = np.ptp(flat, axis=0) * 270 / 8
    assert bounds[1] == pytest.approx(16 * scale, abs=0.1)
    font_path = ui_font()
    font = ImageFont.truetype(str(font_path), 16) if font_path else ImageFont.load_default(size=16)
    left, top, right, bottom = font.getbbox(expected[1])
    assert bounds[1] == pytest.approx((bottom - top) * scale, abs=5.5 * scale)
    assert bounds[0] == pytest.approx((right - left) * scale, rel=0.5)
    assert all(not m.depth_test for m in label.get_family())
    centre = label.anchor
    actual = np.array([(centre[0] / (16 / 9 * 8) + 0.5) * 480, (0.5 - centre[1] / 8) * 270])
    assert np.allclose(actual, expected[2], atol=0.1)
    # Render the actual glyphs, then compare their ink bounds with the studio anchor.
    camera.clear()
    camera.capture(film)
    image = np.asarray(camera.get_image())
    mask = (image[:, :, 0] > 180) & (image[:, :, 2] > 180) & (image[:, :, 1] < 80)
    y, x = np.where(mask)
    assert len(x) > 5
    assert np.allclose([(x.min() + x.max()) / 2, (y.min() + y.max()) / 2], expected[2], atol=5)
    # Camera changes update the billboard, including its in-plane rotation.
    camera.frame.reorient(20, 30)
    film.update(0)
    expected = studio.measurement_labels()[0]
    flat = np.concatenate([p.flat_points for p in label.get_family() if p.has_points()])
    drawn = label.get_all_points()
    c, s = np.cos(expected[3]), np.sin(expected[3])
    rotation = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
    assert np.allclose(drawn - label.anchor, flat @ rotation.T, atol=1e-6)


def test_degenerate_pin_after_position_change_is_skipped(config):
    pin = Measurement("angle", "angle", tuple(Towards(i) for i in range(3)))
    config = replace(config, measurements=(pin,))
    film = Structure.from_config(config)
    model = film.model
    model = replace(
        model,
        sites=tuple(
            replace(s, position=model.site(1).position) if s.id == 0 else s for s in model.sites
        ),
    )
    with pytest.raises(ValueError, match="zero arm"):
        film.commit(film.replace_model(model))
    film.model = model  # Exercise the drawing guard independently of config validation.
    film.update(0)
    assert not film.measurement_labels.submobjects
    studio = Harness(config)
    studio.view = SimpleNamespace(structure=film)
    assert studio.measurement_labels() == []


def test_click_tools_and_label_controls(config, tmp_path):
    studio = Harness(config)
    studio.selection, studio.hits = set(), []

    def press(key, ctrl=False, shift=False, alt=False):
        io = SimpleNamespace(key_ctrl=ctrl, key_shift=shift, key_alt=alt)
        assert studio.measure_keys(io, lambda candidate: candidate == key)

    press(imgui.Key.m)
    assert studio.tool == "measure_distance"
    studio.measure_click(("site", 0))
    studio.measure_click(("site", 0))  # Repeated click does not create a zero length.
    studio.measure_click(("site", 2))  # The pair need not have a drawn bond.
    distance = studio.document.config.measurements[0]
    assert [p.site for p in distance.points] == [0, 2]
    press(imgui.Key.m, shift=True)
    assert studio.tool == "measure_angle"
    for site in (0, 1, 2):
        studio.measure_click(("site", site))
    assert studio.document.config.measurements[-1].points[1].site == 1
    studio.label_selection = {distance.id}
    press(imgui.Key.f)
    assert studio.document.config.measurements[0].flipped
    assert studio.document.undo()
    assert not studio.document.config.measurements[0].flipped
    press(imgui.Key.a)
    assert not studio.document.config.measurements[0].align_to_bond
    press(imgui.Key.period, ctrl=True, shift=True)
    assert studio.document.config.measurements[0].style.scale == pytest.approx(1.1)
    press(imgui.Key.comma, ctrl=True, shift=True)
    assert studio.document.config.measurements[0].style.scale == pytest.approx(1)
    transformed = edits.set_measurements(
        studio.document.config,
        [distance.id],
        offset=(0.2, -0.3, 1),
        rotation_degrees=38,
        scale=1.7,
        color=(0.1, 0.2, 0.3),
    )
    studio.document.apply(transformed)
    path = tmp_path / "styled.yaml"
    studio.document.save(path)
    assert edits.Document.load(path).config.measurements == transformed.measurements


def test_image_selection_and_pin_storage(config):
    studio = Harness(config)
    studio.hits = [(0, (0, 0, 0)), (0, (1, 0, 0)), (1, (0, 0, 0))]
    studio.drawn_bond_keys = lambda among=None: [(0, 1, (0, 0, 0)), (1, 0, (1, 0, 0))]
    group = studio.selected_groups("angle")[0]
    assert group[1] == (1, (0, 0, 0))
    assert set(group) == set(studio.hits)
    if config.structure().cell is not None:
        points = [(1, (0, 0, 0)), (0, (1, 0, 0))]
        result = edits.add_measurements(config, "distance", [points])
        assert [(p.site, p.shift) for p in result.measurements[0].points] == points
        assert edits.add_measurements(result, "distance", [points[::-1]]) == result


def test_remove_requires_all_endpoints_and_exact_bond(config):
    studio = Harness(
        edits.add_measurements(
            config,
            "distance",
            [
                [(0, (0, 0, 0)), (1, (0, 0, 0))],
                [(1, (0, 0, 0)), (2, (0, 0, 0))],
            ],
        )
    )
    studio.selection, studio.hits = {1}, [(1, (0, 0, 0))]
    assert studio.measurements_touching("distance") == []
    studio.bond_selection = {(0, 1, (1, 0, 0))}
    assert studio.measurements_touching("distance") == []
    studio.bond_selection = {(0, 1, (0, 0, 0))}
    assert studio.measurements_touching("distance") == [studio.document.config.measurements[0].id]
    studio.label_selection = {studio.document.config.measurements[1].id}
    assert len(studio.measurements_touching("distance")) == 2


@pytest.mark.parametrize("button", [imgui.Key.f, imgui.Key.period, imgui.Key.comma])
def test_label_gesture_is_one_undo(config, button):
    config = edits.add_measurements(
        config,
        "distance",
        [
            [(0, (0, 0, 0)), (1, (0, 0, 0))],
            [(1, (0, 0, 0)), (2, (0, 0, 0))],
        ],
    )
    config = edits.set_measurements(config, [config.measurements[1].id], flipped=True, scale=2)
    studio = Harness(config)
    studio.label_selection = {m.id for m in config.measurements}
    modified = button != imgui.Key.f
    studio.measure_keys(
        SimpleNamespace(key_ctrl=modified, key_shift=modified, key_alt=False), lambda k: k == button
    )
    assert studio.document.index == 1
    assert studio.document.undo()
    assert studio.document.config == config


def test_label_click_clears_other_objects(config, monkeypatch):
    studio = Harness(config)
    studio.axes, studio.volume = "axes", "volume"
    monkeypatch.setattr(imgui, "get_io", lambda: SimpleNamespace(key_ctrl=False, key_shift=False))
    studio.select_label("pin")
    assert studio.axes is None and studio.volume is None
    assert studio.label_selection == {"pin"}
