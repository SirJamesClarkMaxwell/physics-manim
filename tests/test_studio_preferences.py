"""F6f preferences stay outside scene YAML and never read the real user directory."""

from dataclasses import replace

import numpy as np
import pytest
from manimlib import Camera

from physics_manim.studio.preferences import Preferences
from physics_manim.studio.viewport import Viewport


def test_preferences_defaults_round_trip_and_atomic_save(tmp_path):
    assert Preferences.load().projection == "orthographic"
    assert not Preferences.path().exists()
    preferences = replace(Preferences(), ui_scale=1.5, outline_width=5, projection="perspective")
    preferences.save()
    assert Preferences.load() == preferences
    assert Preferences.path().is_relative_to(tmp_path)
    assert not Preferences.path().with_suffix(".tmp").exists()


@pytest.mark.parametrize(
    "fields",
    [
        {"ui_scale": float("nan")},
        {"icon_size": -1},
        {"outline_width": True},
        {"projection": "invalid"},
    ],
)
def test_preferences_validate(fields):
    with pytest.raises((ValueError, TypeError)):
        replace(Preferences(), **fields)


def test_help_marker_is_visible_and_explains_the_field(monkeypatch):
    from physics_manim.studio.preferences import help_marker, imgui

    calls = []
    monkeypatch.setattr(imgui, "same_line", lambda: calls.append("same line"))
    monkeypatch.setattr(imgui, "text_disabled", calls.append)
    monkeypatch.setattr(imgui, "set_item_tooltip", calls.append)
    help_marker("Larger Z pulls the orbital in.")
    assert calls == ["same line", "(?)", "Larger Z pulls the orbital in."]


def test_toolbar_scale_includes_user_scale_and_dpi():
    from imgui_bundle import imgui

    from physics_manim.studio.toolbars import toolbar_scale

    context = imgui.create_context()
    try:
        imgui.get_style().font_scale_main = 1.5
        imgui.get_style().font_scale_dpi = 1.25
        assert toolbar_scale() == pytest.approx(1.875)
    finally:
        imgui.destroy_context(context)


def test_navigation_gizmo_stays_below_the_toolbar(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    from scipy.spatial.transform import Rotation

    from physics_manim.studio import overlays

    host = SimpleNamespace(
        view_box=(0, 0, 800, 600),
        toolbar_box=(0, 0, 800, 80),
        nav_drag=False,
        view=SimpleNamespace(frame=SimpleNamespace(get_orientation=Rotation.identity)),
    )
    monkeypatch.setattr(
        overlays.imgui, "get_io", lambda: SimpleNamespace(mouse_pos=SimpleNamespace(x=-1, y=-1))
    )
    monkeypatch.setattr(overlays.imgui, "calc_text_size", lambda text: SimpleNamespace(x=10, y=16))
    draw = MagicMock()
    assert not overlays.OverlaysMixin.navigation_gizmo(host, draw, False)
    center, radius, _ = draw.add_circle_filled.call_args_list[0].args
    assert center.y - radius > host.toolbar_box[3]


@pytest.mark.parametrize("projection", ["orthographic", "perspective"])
def test_projection_rays_round_trip_with_rotated_camera(projection):
    view = Viewport(Camera(resolution=(320, 180)))
    view.projection = projection
    view.frame.reorient(32, 67).move_to((1, 2, 3))
    points = np.array([(0, 0, 0), (1, 1, 2), (-2, 3, -1)])
    for point, screen in zip(points, view.project_all(points)):
        origin, direction = view.ray(*screen[:2])
        np.testing.assert_allclose(np.cross(point - origin, direction), 0, atol=1e-6)
    a, b = view.ray(-0.5, -0.3), view.ray(0.5, 0.3)
    parallel = np.linalg.norm(np.cross(a[1], b[1])) < 1e-8
    assert parallel == (projection == "orthographic")
