"""Per-user Studio preferences, separate from reproducible scene configuration."""

import math
from dataclasses import asdict, dataclass, replace

import yaml
from imgui_bundle import imgui

from physics_manim.core.config import validate_radial
from physics_manim.core.style import global_style_path


@dataclass(frozen=True)
class Preferences:
    ui_scale: float = 1.0
    icon_size: float = 18.0
    axis_size: float = 20.0
    label_size: float = 20.0
    outline_width: float = 3.0
    projection: str = "orthographic"
    orbital_radial: str = "slater"
    rotation_step: float = 1.0
    pan_step: float = 10.0

    def __post_init__(self):
        for name, low, high in (
            ("ui_scale", 0.7, 4),
            ("icon_size", 12, 48),
            ("axis_size", 12, 48),
            ("label_size", 10, 64),
            ("outline_width", 0, 8),
            ("rotation_step", 0.1, 180),
            ("pan_step", 1, 512),
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise TypeError(f"{name} must be a number")
            if not math.isfinite(value) or not low <= value <= high:
                raise ValueError(f"{name} must be between {low} and {high}")
        validate_radial(self.orbital_radial)
        if self.projection not in ("orthographic", "perspective"):
            raise ValueError("Unknown camera projection")

    @staticmethod
    def path():
        return global_style_path()[0].with_name("studio.yaml")

    @classmethod
    def load(cls):
        path = cls.path()
        if not path.exists():
            return cls()
        values = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(values, dict):
            raise TypeError("Studio preferences must be a mapping")
        try:
            return cls(**values)
        except TypeError as error:
            raise ValueError(str(error)) from error

    def save(self):
        path = self.path()
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(yaml.safe_dump(asdict(self)), encoding="utf-8")
        temporary.replace(path)


def help_marker(text):
    imgui.same_line()
    imgui.text_disabled("(?)")
    imgui.set_item_tooltip(text)


class PreferencesMixin:
    def apply_preferences(self):
        preferences = self.preferences
        imgui.get_style().font_scale_main = preferences.ui_scale
        self.rotation_step, self.pan_step = preferences.rotation_step, preferences.pan_step
        if self.view is not None:
            self.view.projection = preferences.projection
            self.view.outline_width = preferences.outline_width * imgui.get_style().font_scale_dpi

    def set_preference(self, **fields):
        self.preferences = replace(self.preferences, **fields)
        self.apply_preferences()
        try:
            self.preferences.save()
        except OSError as error:
            self.message = f"Cannot save Studio preferences: {error}"

    def settings_window(self):
        if not self.show_settings:
            return
        imgui.set_next_window_size(imgui.ImVec2(620, 460), imgui.Cond_.first_use_ever)
        visible, self.show_settings = imgui.begin("Preferences", self.show_settings)
        if visible:
            imgui.separator_text("Interface")
            for field, label, low, high, tip in (
                ("ui_scale", "UI scale", 0.7, 4, "Scale the interface and viewport controls."),
                (
                    "icon_size",
                    "Icon size (px)",
                    12,
                    48,
                    "Viewport toolbar icons before UI and DPI scaling.",
                ),
                (
                    "axis_size",
                    "Axis icon size (px)",
                    12,
                    48,
                    "The a/b/c toolbar icons before UI and DPI scaling.",
                ),
                (
                    "label_size",
                    "Label font size (px)",
                    10,
                    64,
                    "Bond and measurement text before UI and DPI scaling.",
                ),
                (
                    "outline_width",
                    "Selection outline (px)",
                    0,
                    8,
                    "Selection rim width in display pixels, scaled with DPI.",
                ),
                (
                    "rotation_step",
                    "Rotation step (deg)",
                    0.1,
                    180,
                    "Camera turn per arrow key or toolbar click.",
                ),
                ("pan_step", "Pan step (px)", 1, 512, "Camera pan per Shift and arrow key."),
            ):
                changed, value = imgui.slider_float(
                    label, getattr(self.preferences, field), low, high
                )
                help_marker(tip)
                if changed:
                    self.set_preference(**{field: value})
            modes = ["orthographic", "perspective"]
            changed, index = imgui.combo(
                "Projection", modes.index(self.preferences.projection), modes
            )
            help_marker(
                "Orthographic keeps parallel lines parallel; perspective shows depth foreshortening."
            )
            if changed:
                self.set_preference(projection=modes[index])
            models = ["slater", "hydrogenic"]
            changed, index = imgui.combo(
                "New orbital radial model", models.index(self.preferences.orbital_radial), models
            )
            help_marker(
                "Applies only to new orbitals. Slater has no radial nodes; hydrogenic uses Laguerre functions."
            )
            if changed:
                self.set_preference(orbital_radial=models[index])
            if imgui.button("Restore defaults"):
                self.set_preference(**asdict(Preferences()))
        imgui.end()
