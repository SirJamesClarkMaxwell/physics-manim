"""F6f follow-up: retained shaders, DS axes commands and user preferences."""

from dataclasses import replace
from unittest.mock import MagicMock

import numpy as np
import pytest
from manimlib import Camera

from physics_manim.core import config as cfg
from physics_manim.gl import Structure
from physics_manim.studio import document as edits
from physics_manim.studio.app import Studio
from physics_manim.studio.preferences import Preferences
from physics_manim.studio.viewport import Viewport


@pytest.mark.parametrize("source", ["diamond.vasp", "water.xyz"])
def test_rebuilding_structure_keeps_reused_shader_wrappers(source):
    config = cfg.SceneConfig(cfg.Source.from_file(f"examples/data/{source}"))
    view = Viewport(Camera(resolution=(160, 90)))
    view.show(config)
    view.render()
    body = view.structure.atoms[0]
    wrappers = [(m, m.shader_wrapper) for m in body.family_members_with_points()]
    view.show(edits.add_axes(config))
    view.render()
    assert view.structure.atoms[0] is body
    assert all(m.shader_wrapper is wrapper for m, wrapper in wrappers)
    assert all(wrapper is not None for _, wrapper in wrappers)


@pytest.mark.parametrize("source", ["diamond.vasp", "water.xyz"])
@pytest.mark.parametrize(
    "command",
    [
        "z toward selection",
        "x toward selection",
        "Global axes",
        "Crystal axes (z = c)",
        "From selected object's axes",
    ],
)
def test_context_axes_commands_one_undo(source, command, monkeypatch):
    from physics_manim.studio import toolbars

    config = cfg.SceneConfig(cfg.Source.from_file(f"examples/data/{source}"))
    config = edits.add_axes(config, point=(2.0, 3.0, 4.0))
    config = edits.set_axes(config, "axes", config.axes[0].rotated_to((12, 23, 34)))
    config = edits.add_free_preset(config, "p", [0], (1, 2, 3), 2, 1)
    config = replace(config, orbitals=(replace(config.orbitals[0], rotation=(20, 30, 40)),))
    studio = Studio()
    studio.document = edits.Document(config)
    studio.selection = {0, 1}
    studio.orbital_selection = [config.orbitals[0].id]
    monkeypatch.setattr(toolbars.imgui, "begin_menu", lambda *a: True)
    monkeypatch.setattr(toolbars.imgui, "end_menu", lambda: None)
    monkeypatch.setattr(toolbars, "_tooltip", lambda *a: None)
    enabled = {}

    def item(label, *, enabled=True):
        assert type(enabled) is bool, f"{label}: imgui rejects {type(enabled).__name__}"
        enabled_items[label] = enabled
        return label == command and enabled

    enabled_items = enabled
    monkeypatch.setattr(toolbars.imgui, "menu_item_simple", item)
    studio.defect_axes_menu()
    if command == "Crystal axes (z = c)" and source == "water.xyz":
        assert not enabled[command]
        assert studio.document.config == config
        return
    result = studio.document.config.axes[0]
    if command == "From selected object's axes":
        assert result == edits.orbital_axes(config, config.orbitals[0].id, result.name)
    else:
        assert result.origin == config.axes[0].origin
        if command == "z toward selection":
            target = np.mean([config.structure().site(i).position for i in (0, 1)], axis=0)
            direction = target - result.origin
            np.testing.assert_allclose(result.z, direction / np.linalg.norm(direction))
    assert len(studio.document.history) == 2
    assert studio.document.undo()
    assert studio.document.config == config


@pytest.mark.parametrize("source", ["diamond.vasp", "water.xyz"])
def test_add_axes_from_point_and_orbital(source):
    config = cfg.SceneConfig(cfg.Source.from_file(f"examples/data/{source}"))
    config = edits.add_free_preset(config, "p", [0], (1, 2, 3), 2, 1)
    for how, ids, point in [
        ("point", [0, 1], (4, 3, 2)),
        ("orbital", [config.orbitals[0].id], None),
    ]:
        document = edits.Document(config)
        document.apply(edits.add_axes(config, how, ids, point))
        assert len(document.config.axes) == 1
        assert document.undo()
        assert document.config == config


def test_preferences_restart_and_new_orbitals_only(tmp_path):
    preferences = Preferences(ui_scale=1.5, label_size=32, orbital_radial="hydrogenic")
    preferences.save()
    assert Preferences.path().is_relative_to(tmp_path)
    assert Preferences.load() == preferences
    config = cfg.SceneConfig(cfg.Source.from_file("examples/data/water.xyz"))
    config = edits.add_free_preset(config, "p", [0], (0, 0, 0), 2, 1)
    Preferences(orbital_radial="slater").save()
    config = edits.add_presets(config, "p", [0], [[(0, (0, 0, 0))]])
    path = tmp_path / "scene.yaml"
    cfg.save(config, path)
    Preferences(orbital_radial="hydrogenic").save()
    assert [o.radial for o in cfg.load(path).orbitals] == ["hydrogenic", "slater"]


def test_label_preference_changes_studio_only(monkeypatch):
    from physics_manim.studio import measure

    pin = cfg.Measurement(
        "d", "distance", (cfg.Towards(0), cfg.Towards(1)), style=cfg.MeasurementStyle(scale=2)
    )
    config = cfg.SceneConfig(cfg.Source.from_file("examples/data/water.xyz"), measurements=(pin,))
    sizes, films = [], []
    studio = Studio()
    studio.document = edits.Document(config)
    studio.measurement_labels = lambda: [("d", "distance", (10, 20), 0, 2, (1, 1, 1), False)]
    monkeypatch.setattr(measure.imgui, "get_font_size", lambda: 16)
    monkeypatch.setattr(measure.imgui, "get_font", lambda: None)
    monkeypatch.setattr(measure.imgui, "get_color_u32", lambda c: 0)
    monkeypatch.setattr(
        measure.imgui, "calc_text_size", lambda t: type("Size", (), {"x": 20, "y": 16})()
    )
    for size in (16, 32):
        studio.preferences = Preferences(label_size=size)
        studio.preferences.save()
        draw = MagicMock()
        draw.vtx_buffer.size.return_value = 0
        studio.draw_measurements(draw)
        sizes.append(draw.add_text.call_args.args[1])
        film = Structure.from_config(config)
        film.update(0)
        films.append(film.measurement_labels[0].get_height())
    assert sizes == [32, 64]
    assert films[0] == pytest.approx(films[1])
    assert studio.document.config.measurements[0].style.scale == 2
