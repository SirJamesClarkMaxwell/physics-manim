"""Defect-Studio viewport toolbars and Add menu."""

from __future__ import annotations

import numpy as np
from imgui_bundle import hello_imgui, imgui
from imgui_bundle import icons_fontawesome_6 as fa

from physics_manim.core.volumes import KINDS
from physics_manim.studio import document as edits

# name, asset suffix, atoms, bonds, labels (orbitals share the label mask in DS).
SELECTION_MODES = (
    ("Atoms", "atoms", True, False, False),
    ("Atoms + bonds", "atoms-bonds", True, True, False),
    ("Bonds + labels", "bonds-labels", False, True, True),
    ("All", "all", True, True, True),
    ("Labels", "labels", False, False, True),
)


def toolbar_scale() -> float:
    """Logical icon pixels scaled once by the user preference and monitor DPI."""
    style = imgui.get_style()
    return style.font_scale_main * style.font_scale_dpi


def _tooltip(text: str) -> None:
    if imgui.is_item_hovered(
        imgui.HoveredFlags_.allow_when_disabled | imgui.HoveredFlags_.delay_short
    ):
        imgui.set_tooltip(text)


def _icon(name: str, asset: str, tip: str, size: float, *, active=False, enabled=True) -> bool:
    imgui.begin_disabled(not enabled)
    if active:
        imgui.push_style_color(
            imgui.Col_.button, imgui.get_style_color_vec4(imgui.Col_.button_active)
        )
    texture = hello_imgui.im_texture_id_from_asset(f"icons/{asset}.png")
    pressed = imgui.image_button(name, imgui.ImTextureRef(texture), imgui.ImVec2(size, size))
    if active:
        imgui.pop_style_color()
    imgui.end_disabled()
    _tooltip(tip)
    return pressed


def _bounds() -> tuple[float, float, float, float]:
    low, high = imgui.get_item_rect_min(), imgui.get_item_rect_max()
    return low.x, low.y, high.x, high.y


class ToolbarMixin:
    def can_select(self, kind: str) -> bool:
        """Shared viewport mask for click, box and circle; guides are always pickable."""
        mode = SELECTION_MODES[self.selection_mode]
        return {
            "site": mode[2],
            "bond": mode[3],
            "label": mode[4],
            "orbital": mode[4],
            "axes": True,
            "volume": True,
        }.get(kind, False)

    def toolbar(self, corner) -> None:
        """DS horizontal row, then the left strip below it, each owning its mouse input."""
        view, style = self.view, imgui.get_style()
        scale = toolbar_scale()
        icon, axis = self.preferences.icon_size * scale, self.preferences.axis_size * scale
        button_height = max(axis + 4 * scale, imgui.get_font_size())
        # the scrollbar takes room only while the row is wider than the view (last frame)
        overflow = getattr(self, "toolbar_overflow", False)
        row_height = button_height + (style.scrollbar_size if overflow else 0) + 2 * scale
        _, _, width, height = self.view_box
        imgui.set_cursor_screen_pos(corner)
        imgui.push_style_var(imgui.StyleVar_.item_spacing, imgui.ImVec2(4 * scale, 4 * scale))
        imgui.push_style_var(imgui.StyleVar_.frame_padding, imgui.ImVec2(2 * scale, 2 * scale))
        imgui.begin_child(
            "tools",
            imgui.ImVec2(width, row_height),
            0,
            imgui.WindowFlags_.horizontal_scrollbar | imgui.WindowFlags_.no_scroll_with_mouse,
        )

        def same():
            imgui.same_line(0, 4 * scale * 0.70)

        def gap():
            imgui.same_line(0, 6 * scale)
            pos = imgui.get_cursor_screen_pos()
            imgui.get_window_draw_list().add_line(
                imgui.ImVec2(pos.x, pos.y + button_height * 0.2),
                imgui.ImVec2(pos.x, pos.y + button_height * 0.8),
                imgui.get_color_u32(imgui.Col_.separator),
                max(1, scale),
            )
            imgui.dummy(imgui.ImVec2(1, button_height))
            imgui.same_line(0, 6 * scale)

        def step_field(name, value, maximum, fmt, tip):
            imgui.push_style_var(
                imgui.StyleVar_.frame_padding,
                imgui.ImVec2(4 * scale, max(0, (button_height - imgui.get_font_size()) / 2)),
            )
            imgui.set_next_item_width(imgui.calc_text_size("0000.0").x + 8 * scale)
            _, value = imgui.input_float(name, value, 0, 0, fmt)
            imgui.pop_style_var()
            _tooltip(tip)
            if imgui.is_item_hovered():
                value += imgui.get_io().mouse_wheel
            return float(np.clip(value, 0.1 if maximum == 180 else 1, maximum))

        def glyph(name, glyph, tip):
            imgui.push_style_var(
                imgui.StyleVar_.frame_padding,
                imgui.ImVec2(5 * scale, max(0, (button_height - imgui.get_font_size()) / 2)),
            )
            pressed = imgui.button(f"{glyph}##{name}")
            imgui.pop_style_var()
            _tooltip(tip)
            return pressed

        for n, which in enumerate(("a", "b", "c", "a*", "b*", "c*")):
            asset = f"tool-axis-{which[0]}" + ("-star" if n > 2 else "")
            keys = f"Shift+{n + 1}, or {n + 1} without local axes" if n < 3 else f"Alt+{n - 2}"
            if _icon(
                which,
                asset,
                f"Look along {which} ({keys})",
                axis,
                enabled=self.crystal_direction(which) is not None,
            ):
                self.look_along(which)
            if n < 5:
                same()
        gap()
        step = self.rotation_step
        for name, asset, tip, action in (
            (
                "OrbitUp",
                "rotate-arrow-z-in",
                "Orbit up (Up; Alt held: continuous)",
                lambda: view.orbit_by(0, step),
            ),
            (
                "OrbitDown",
                "rotate-arrow-z-out",
                "Orbit down (Down)",
                lambda: view.orbit_by(0, -step),
            ),
            (
                "OrbitLeft",
                "rotate-arrow-z-left",
                "Orbit left (Left)",
                lambda: view.orbit_by(-step, 0),
            ),
            (
                "OrbitRight",
                "rotate-arrow-z-right",
                "Orbit right (Right)",
                lambda: view.orbit_by(step, 0),
            ),
            (
                "RollLeft",
                "rotate-left",
                "Roll left (Q; Alt held: continuous)",
                lambda: view.roll_by(step),
            ),
            ("RollRight", "rotate-right", "Roll right (E)", lambda: view.roll_by(-step)),
        ):
            if _icon(name, asset, tip, icon):
                action()
            same()
        self.rotation_step = step_field(
            "##step", self.rotation_step, 180, "%.1f", "Rotation step, degrees (wheel to change)"
        )
        gap()
        pan = self.pan_step
        for name, asset, tip, delta in (
            ("PanUp", "up-arrow", "Pan up (Shift+Up)", (0, pan / height)),
            ("PanDown", "down-arrow", "Pan down (Shift+Down)", (0, -pan / height)),
            ("PanLeft", "left-arrow", "Pan left (Shift+Left)", (pan / width, 0)),
            ("PanRight", "right-arrow", "Pan right (Shift+Right)", (-pan / width, 0)),
        ):
            if _icon(name, asset, tip, icon):
                view.pan_by(*delta)
            same()
        self.pan_step = step_field("##pan", self.pan_step, 512, "%.0f", "Pan step, pixels")
        if not imgui.is_any_item_active() and (self.rotation_step, self.pan_step) != (
            self.preferences.rotation_step,
            self.preferences.pan_step,
        ):
            self.set_preference(rotation_step=self.rotation_step, pan_step=self.pan_step)
        gap()
        if _icon("ZoomOut", "minus", "Zoom out (-)", icon):
            view.zoom_by(-1)
        same()
        if _icon("ZoomIn", "plus", "Zoom in (=)", icon):
            view.zoom_by(1)
        same()
        if glyph("Home", fa.ICON_FA_HOUSE, "Reset the view: default angle, fit the drawn sites"):
            view.home()
        same()
        if glyph("Projection", fa.ICON_FA_CUBE, "Toggle orthographic / perspective projection"):
            self.set_preference(
                projection="perspective" if view.projection == "orthographic" else "orthographic"
            )
        gap()
        on = view.periodic_images
        if on:
            imgui.push_style_color(
                imgui.Col_.button, imgui.get_style_color_vec4(imgui.Col_.button_active)
            )
        if glyph("Images", fa.ICON_FA_CUBES, "Periodic images: atoms on the far faces of the cell"):
            view.periodic_images = not on
            self.shown, self.hover_key = None, None
        if on:
            imgui.pop_style_color()
        same()
        if glyph("Overlays", fa.ICON_FA_EYE, "Viewport Overlays"):
            imgui.open_popup("overlays")
        if imgui.begin_popup("overlays"):
            self.overlays_popup()
            imgui.end_popup()
        same()
        if glyph("Elements", fa.ICON_FA_TABLE_CELLS, "Periodic Table"):
            hello_imgui.get_runner_params().docking_params.focus_dockable_window("Elements")
        same()
        if glyph("Export", fa.ICON_FA_CAMERA, "Export viewport as PNG (F12)"):
            self.export_png()
        self.transform_options()
        self.toolbar_overflow = imgui.get_scroll_max_x() > 0
        imgui.end_child()
        self.toolbar_box = _bounds()
        imgui.pop_style_var(2)
        self.vertical_toolbar(corner, row_height, height, icon, scale)

    def overlays_popup(self) -> None:
        changed, periodic = imgui.checkbox("Periodic bonds", self.view.periodic_bonds)
        _tooltip("Bonds that cross the cell boundary into a periodic image.")
        if changed:
            self.view.periodic_bonds = periodic
            self.view.show(self.document.config, start=self.show_start)
            self.hover_key = None
        changed, images = imgui.checkbox("Periodic images", self.view.periodic_images)
        _tooltip(
            "Image atoms on the cell's far faces and at the far end of bonds across it "
            "(not saved; clicking one selects its atom)."
        )
        if changed:
            self.view.periodic_images = images
            self.shown = None
            self.hover_key = None
        self.show_lengths = imgui.checkbox("Bond lengths", self.show_lengths)[1]
        self.show_cell = imgui.checkbox("Cell", self.show_cell)[1]
        self.show_axes = imgui.checkbox("Local axes", self.show_axes)[1]
        self.show_film_frame = imgui.checkbox("Film frame (16:9)", self.show_film_frame)[1]

    def vertical_toolbar(self, corner, row_height, height, icon, scale) -> None:
        style = imgui.get_style()
        top = corner.y + row_height + 2 * style.window_padding.y
        remaining = height - (top - corner.y)
        self.vertical_toolbar_box = (0, 0, 0, 0)
        if remaining <= 0:
            return
        column_width = icon + 2 * style.window_padding.x
        imgui.set_cursor_screen_pos(imgui.ImVec2(corner.x, top))
        imgui.push_style_var(
            imgui.StyleVar_.item_spacing,
            imgui.ImVec2(style.item_spacing.x * scale, style.item_spacing.y * scale),
        )
        imgui.push_style_var(imgui.StyleVar_.frame_padding, imgui.ImVec2(0, 0))
        # as tall as its buttons, but never below the view (then it scrolls with the wheel)
        imgui.set_next_window_size_constraints(
            imgui.ImVec2(column_width, 0), imgui.ImVec2(column_width, remaining)
        )
        imgui.begin_child(
            "vertical tools",
            imgui.ImVec2(column_width, 0),
            imgui.ChildFlags_.auto_resize_y,
            imgui.WindowFlags_.no_scrollbar,
        )
        indent = max(0, (imgui.get_content_region_avail().x - icon) / 2)

        def tool(name, asset, tip):
            imgui.set_cursor_pos_x(imgui.get_cursor_pos_x() + indent)
            callback = self.tool_callbacks.get(name)
            enabled = name in ("select", "box", "circle", "mode") or callback is not None
            if _icon(
                name,
                asset,
                tip if enabled else "coming in F6e",
                icon,
                active=self.tool == name,
                enabled=enabled,
            ):
                if name in ("select", "box", "circle"):
                    self.tool, self.box_start = name, None
                elif name == "mode":
                    imgui.open_popup("selection mode")
                else:
                    callback()

        tool("select", "tool-select", "Select (T) - click an object")
        imgui.spacing()
        tool("measure_distance", "tool-measure-bond", "Measure distance (M) - click two atoms")
        tool("measure_angle", "tool-measure-angle", "Measure angle (Shift+M) - click three atoms")
        imgui.spacing()
        tool("move", "tool-move", "Move (G)")
        tool("rotate", "tool-rotate", "Rotate (R)")
        tool("scale", "tool-scale", "Scale (S)")
        imgui.spacing()
        tool("box", "tool-box-select", "Box select (B); Shift adds, Ctrl subtracts")
        tool("circle", "tool-circle-select", "Circle select (C); Shift subtracts, wheel sizes it")
        imgui.spacing()
        mode = SELECTION_MODES[self.selection_mode]
        tool(
            "mode",
            f"tool-mode-{mode[1]}",
            f"Selection mode: {mode[0]} (Ctrl+{self.selection_mode + 1})",
        )
        pos = imgui.get_item_rect_max()
        imgui.set_next_window_pos(
            imgui.ImVec2(pos.x + 4 * scale, imgui.get_item_rect_min().y), imgui.Cond_.appearing
        )
        if imgui.begin_popup("selection mode"):
            for index, (name, suffix, *_) in enumerate(SELECTION_MODES):
                texture = hello_imgui.im_texture_id_from_asset(f"icons/tool-mode-{suffix}.png")
                imgui.image(imgui.ImTextureRef(texture), imgui.ImVec2(icon * 0.70, icon * 0.70))
                imgui.same_line()
                if imgui.menu_item(name, f"Ctrl+{index + 1}", self.selection_mode == index)[0]:
                    self.selection_mode, self.hover_key = index, None
            imgui.end_popup()
        imgui.spacing()
        tool("add_orbital", "tool-add-orbital", "Add orbital (full menu: Shift+A)")
        imgui.end_child()
        self.vertical_toolbar_box = _bounds()
        imgui.pop_style_var(2)

    def add_menu(self) -> None:
        """Defect-Studio's Add menu (Shift+A or a right click in the view): local axes and
        hide volumes."""
        if self.want_context:
            imgui.open_popup("Viewport context")
            self.want_context = False
        if imgui.begin_popup("Viewport context"):
            self.defect_axes_menu()
            if imgui.begin_menu("Add"):
                self.add_items()
                imgui.end_menu()
            imgui.end_popup()
        if self.want_add:
            imgui.open_popup("Add")
            self.want_add = False
        if not imgui.begin_popup("Add"):
            return
        self.add_items()
        imgui.end_popup()

    def axes_object(self):
        from physics_manim.core.config import PresetOrbital

        return next(
            (
                o.id
                for o in self.document.config.orbitals
                if o.id in self.orbital_selection
                and isinstance(o, PresetOrbital)
                and len(o.centers) == 1
            ),
            None,
        )

    def defect_axes_menu(self):
        axes = self.local_axes()
        if not imgui.begin_menu("Defect axes" if axes else "Defect axes (empty)"):
            return
        if axes is None:
            self.axes_add_items()
        else:
            if imgui.menu_item_simple("Select axes"):
                self.select_hit(("axes", axes.name))
            chosen = self.ordered_selection()
            for axis in ("z", "x"):
                if imgui.menu_item_simple(f"{axis} toward selection", enabled=bool(chosen)):
                    self.act(edits.aim_axes, axes.name, axis, chosen)
                _tooltip("The origin stays; aim at the selected atoms' centre.")
            if imgui.menu_item_simple("Global axes"):
                self.act(edits.orient_axes, axes.name, "global")
            cell = self.document.config.structure().cell
            crystal = bool(cell is not None and np.linalg.norm(cell[2]) > 1e-4)
            if imgui.menu_item_simple("Crystal axes (z = c)", enabled=crystal):
                self.act(edits.orient_axes, axes.name, "crystal")
            self.axes_from_object_item(axes.name)
        imgui.end_menu()

    def axes_from_object_item(self, name=None):
        orbital = self.axes_object()
        if imgui.menu_item_simple("From selected object's axes", enabled=orbital is not None):
            if name is None:
                self.act(edits.add_axes, "orbital", [orbital])
            else:
                self.act(
                    edits.set_axes, name, edits.orbital_axes(self.document.config, orbital, name)
                )
        if orbital is None:
            _tooltip("Select an orbital with its own axes.")

    def axes_add_items(self):
        config, chosen = self.document.config, self.ordered_selection()
        structure = self.model()[0]
        imgui.separator_text("Local axes (empty)")
        added = len(config.axes)
        if imgui.menu_item_simple("At the selection, global axes"):
            self.act(edits.add_axes, "global", chosen)
        imgui.set_item_tooltip("At the selected sites' centre, or the structure's centre.")
        changed, point = imgui.drag_float3("3D cursor (Å)", self.cursor_3d, 0.01)
        if changed:
            self.cursor_3d = tuple(point)
        if imgui.menu_item_simple("Here, global axes"):
            self.act(edits.add_axes, "global", point=self.cursor_3d)
        vacancy = any(s.is_vacancy for s in structure.sites)
        if imgui.menu_item_simple("z: vacancy -> selection", enabled=bool(chosen) and vacancy):
            self.act(edits.add_axes, "vacancy", chosen)
        _tooltip(
            "Origin on the nearest vacancy, z toward the selected atoms."
            if vacancy
            else "The structure has no vacancy."
        )
        if imgui.menu_item_simple("z: site 1 -> site 2", enabled=len(chosen) == 2):
            self.act(edits.add_axes, "pair", chosen)
        _tooltip("Select exactly two atoms; z points from the first clicked to the second.")
        if imgui.menu_item_simple("z: 3D cursor -> selection", enabled=bool(chosen)):
            self.act(edits.add_axes, "point", chosen, self.cursor_3d)
        if not chosen:
            _tooltip("Select at least one atom.")
        self.axes_from_object_item()
        if len(self.document.config.axes) > added:
            self.select_hit(("axes", self.document.config.axes[-1].name))

    def add_items(self):
        self.axes_add_items()
        if imgui.begin_menu("Orbital"):
            self.orbital_add_menu()
            imgui.end_menu()
        imgui.separator_text("Hide volume")
        for kind in KINDS:
            if imgui.menu_item_simple(kind.capitalize()):
                self.act(edits.add_volume, kind, sorted(self.selection))
                self.volume = self.document.config.hide_volumes[-1].name
