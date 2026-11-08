"""The studio's look, ported from Defect-Studio (``App/UiConfig.hpp`` ``AppearanceConfig`` and
``Presentation/ImGuiLayer.cpp`` ``applyAppearanceToImGui``): warm dark surfaces, an orange
accent, rounded frames, Segoe UI at 16 px where the system has it."""

from __future__ import annotations

import os
from pathlib import Path

import imgui_bundle
from imgui_bundle import hello_imgui, imgui

# Toolbar icons copied from Defect-Studio (install/app/assets/icons), stored as DS draws them:
# black-only glyphs turned white (DS RendererLayer::getToolbarIcon), padded square, 64 px.
ASSETS = Path(__file__).parent / "assets"
# Defect-Studio's AppearanceConfig defaults (RGBA)
BACKGROUND = (0.067, 0.063, 0.055, 1.0)
SURFACE = (0.098, 0.090, 0.082, 1.0)
RAISED = (0.141, 0.125, 0.106, 1.0)
BORDER = (0.227, 0.188, 0.157, 1.0)
COLLAPSIBLE = (0.941, 0.541, 0.141, 1.0)
TEXT = (0.949, 0.906, 0.847, 1.0)
MUTED_TEXT = (0.663, 0.604, 0.545, 1.0)
ACCENT = (0.941, 0.541, 0.141, 1.0)
# AppearanceStateRules
NEUTRAL_HOVER_LIGHTEN, NEUTRAL_ACTIVE_LIGHTEN = 0.08, 0.04
ACCENT_HOVER_LIGHTEN, ACCENT_HOVER_SATURATION = 0.12, 0.04
ACCENT_ACTIVE_DARKEN, ACCENT_ACTIVE_SATURATION = 0.08, 0.06
SELECTED_ALPHA, SELECTED_HOVER_ALPHA, SELECTED_ACTIVE_ALPHA = 0.28, 0.36, 0.44
DISABLED_ALPHA = 0.45
FONT_PIXELS = 16.0
WHITE, BLACK = (1.0, 1.0, 1.0, 1.0), (0.0, 0.0, 0.0, 1.0)


def _mix(a, b, t: float):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def _alpha(color, alpha: float):
    return (*color[:3], alpha)


def _saturate(color, amount: float):
    multiplier = 1.0 + max(amount, -0.95)
    grey = sum(color[:3]) / 3
    return (*(min(1.0, max(0.0, grey + (c - grey) * multiplier)) for c in color[:3]), color[3])


def colors() -> dict[int, tuple[float, float, float, float]]:
    """ImGui colour slots as Defect-Studio fills them."""
    neutral_hover = _mix(SURFACE, WHITE, NEUTRAL_HOVER_LIGHTEN)
    neutral_active = _mix(SURFACE, WHITE, NEUTRAL_ACTIVE_LIGHTEN)
    fold_hover = _saturate(_mix(COLLAPSIBLE, WHITE, ACCENT_HOVER_LIGHTEN), ACCENT_HOVER_SATURATION)
    fold_active = _saturate(
        _mix(COLLAPSIBLE, BLACK, ACCENT_ACTIVE_DARKEN), ACCENT_ACTIVE_SATURATION
    )
    accent_hover = _saturate(_mix(ACCENT, WHITE, ACCENT_HOVER_LIGHTEN), ACCENT_HOVER_SATURATION)
    accent_active = _saturate(_mix(ACCENT, BLACK, ACCENT_ACTIVE_DARKEN), ACCENT_ACTIVE_SATURATION)
    c = imgui.Col_
    return {
        c.text: TEXT,
        c.text_disabled: MUTED_TEXT,
        c.window_bg: BACKGROUND,
        c.child_bg: BACKGROUND,
        c.popup_bg: SURFACE,
        c.border: BORDER,
        c.border_shadow: _alpha(BLACK, 0.0),
        c.frame_bg: SURFACE,
        c.frame_bg_hovered: neutral_hover,
        c.frame_bg_active: neutral_active,
        c.title_bg: SURFACE,
        c.title_bg_active: RAISED,
        c.title_bg_collapsed: BACKGROUND,
        c.menu_bar_bg: SURFACE,
        c.scrollbar_bg: BACKGROUND,
        c.scrollbar_grab: RAISED,
        c.scrollbar_grab_hovered: neutral_hover,
        c.scrollbar_grab_active: neutral_active,
        c.check_mark: ACCENT,
        c.slider_grab: ACCENT,
        c.slider_grab_active: accent_active,
        c.button: RAISED,
        c.button_hovered: accent_hover,
        c.button_active: accent_active,
        c.header: _alpha(COLLAPSIBLE, SELECTED_ALPHA),
        c.header_hovered: _alpha(fold_hover, SELECTED_HOVER_ALPHA),
        c.header_active: _alpha(fold_active, SELECTED_ACTIVE_ALPHA),
        c.separator: BORDER,
        c.separator_hovered: accent_hover,
        c.separator_active: accent_active,
        c.resize_grip: _alpha(ACCENT, 0.22),
        c.resize_grip_hovered: _alpha(accent_hover, 0.45),
        c.resize_grip_active: _alpha(accent_active, 0.70),
        c.tab: SURFACE,
        c.tab_hovered: _alpha(accent_hover, 0.48),
        c.tab_selected: RAISED,
        c.tab_selected_overline: _alpha(ACCENT, 0.90),
        c.tab_dimmed: _alpha(SURFACE, 0.96),
        c.tab_dimmed_selected: _alpha(RAISED, 0.96),
        c.tab_dimmed_selected_overline: _alpha(ACCENT, 0.55),
        c.docking_preview: _alpha(ACCENT, 0.45),
        c.docking_empty_bg: BACKGROUND,
        c.plot_lines: ACCENT,
        c.plot_lines_hovered: accent_hover,
        c.plot_histogram: ACCENT,
        c.plot_histogram_hovered: accent_hover,
        c.table_header_bg: RAISED,
        c.table_border_strong: BORDER,
        c.table_border_light: _mix(BORDER, BACKGROUND, 0.35),
        c.table_row_bg: _alpha(BACKGROUND, 0.0),
        c.table_row_bg_alt: _alpha(RAISED, 0.18),
        c.text_selected_bg: _alpha(ACCENT, 0.30),
        c.drag_drop_target: accent_hover,
        c.nav_cursor: ACCENT,
        c.nav_windowing_highlight: _alpha(WHITE, 0.65),
        c.nav_windowing_dim_bg: _alpha(BLACK, 0.20),
        c.modal_window_dim_bg: _alpha(BLACK, 0.45),
    }


def apply() -> None:
    """Defect-Studio's rounding, padding, spacing and colours on the current ImGui style."""
    style = imgui.get_style()
    style.window_rounding = style.child_rounding = 8.0
    style.popup_rounding = style.scrollbar_rounding = 8.0
    style.frame_rounding = style.grab_rounding = style.tab_rounding = 6.0
    style.window_padding = imgui.ImVec2(12.0, 10.0)
    style.frame_padding = imgui.ImVec2(9.0, 5.0)
    style.item_spacing = imgui.ImVec2(8.0, 7.0)
    style.disabled_alpha = DISABLED_ALPHA
    for slot, color in colors().items():
        style.set_color_(slot, imgui.ImVec4(*color))


def ui_font() -> Path | None:
    """Defect-Studio's UI font (Segoe UI), if the system has it."""
    path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "segoeui.ttf"
    return path if path.exists() else None


def load_fonts() -> None:
    """UI font plus DS's Font Awesome 6 merge at two thirds of the text size."""
    path = ui_font()
    if path is None:
        imgui.get_io().fonts.add_font_default()
    else:
        hello_imgui.load_font(
            str(path), FONT_PIXELS, hello_imgui.FontLoadingParams(inside_assets=False)
        )
    icons = Path(imgui_bundle.__file__).parent / "assets/fonts/Font_Awesome_6_Free-Solid-900.otf"
    config = imgui.ImFontConfig()
    config.pixel_snap_h = True
    hello_imgui.load_font(
        str(icons),
        FONT_PIXELS * 2 / 3,
        hello_imgui.FontLoadingParams(
            merge_to_last_font=True, inside_assets=False, font_config=config
        ),
    )
