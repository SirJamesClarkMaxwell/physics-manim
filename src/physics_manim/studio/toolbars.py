"""Viewport toolbar and Add menu for Physics Studio."""

from __future__ import annotations

import numpy as np
from imgui_bundle import imgui

from physics_manim.core.volumes import KINDS
from physics_manim.studio import document as edits


class ToolbarMixin:
    def toolbar(self, corner) -> None:
        """Defect-Studio's view toolbar over the picture's top-left corner, in a child window
        (it lies above the picture, so the view does not take its clicks): look along a, b, c,
        a*, b*, c*; orbit and roll by the step; pan by the step; zoom; reset; the selection
        tools; overlays."""
        view = self.view
        imgui.set_cursor_screen_pos(imgui.ImVec2(corner.x + 8, corner.y + 8))
        imgui.push_style_color(imgui.Col_.child_bg, imgui.ImVec4(0.07, 0.063, 0.055, 0.85))
        imgui.push_style_var(imgui.StyleVar_.item_spacing, imgui.ImVec2(3, 4))
        imgui.begin_child(
            "tools",
            imgui.ImVec2(0, 0),
            imgui.ChildFlags_.auto_resize_x
            | imgui.ChildFlags_.auto_resize_y
            | imgui.ChildFlags_.always_use_window_padding,
            imgui.WindowFlags_.no_scrollbar,
        )

        def button(label, tip, width=26.0) -> bool:
            pressed = imgui.button(label, imgui.ImVec2(width, 0))
            imgui.set_item_tooltip(tip)
            imgui.same_line()
            return pressed

        def gap():
            imgui.same_line(0, 10)

        for n, which in enumerate(("a", "b", "c", "a*", "b*", "c*")):
            keys = f"Shift+{n + 1}, or {n + 1} without local axes" if n < 3 else f"Alt+{n - 2}"
            imgui.begin_disabled(self.crystal_direction(which) is None)
            if button(which, f"Look along {which} ({keys})"):
                self.look_along(which)
            imgui.end_disabled()
        gap()
        step = self.rotation_step
        if button("^", "Orbit up (Up; Alt held: continuous)"):
            view.orbit_by(0, step)
        if button("v", "Orbit down (Down)"):
            view.orbit_by(0, -step)
        if button("<", "Orbit left (Left)"):
            view.orbit_by(-step, 0)
        if button(">", "Orbit right (Right)"):
            view.orbit_by(step, 0)
        if button("Rl-", "Roll left (Q; Alt held: continuous)", 34):
            view.roll_by(step)
        if button("Rl+", "Roll right (E)", 34):
            view.roll_by(-step)
        imgui.set_next_item_width(48)
        changed, value = imgui.input_float("##step", self.rotation_step, 0, 0, "%.1f°")
        if changed:
            self.rotation_step = float(np.clip(value, 0.0, 180.0))
        imgui.set_item_tooltip("Rotation step, degrees (wheel over the field changes it)")
        if imgui.is_item_hovered() and imgui.get_io().mouse_wheel:
            wheel = imgui.get_io().mouse_wheel
            self.rotation_step = float(np.clip(self.rotation_step + wheel, 0.0, 180.0))
        imgui.new_line()
        _, _, width, height = self.view_box
        pan = self.pan_step
        if button("P^", "Pan up (Shift+Up)"):
            view.pan_by(0, pan / height)
        if button("Pv", "Pan down (Shift+Down)"):
            view.pan_by(0, -pan / height)
        if button("P<", "Pan left (Shift+Left)"):
            view.pan_by(pan / width, 0)
        if button("P>", "Pan right (Shift+Right)"):
            view.pan_by(-pan / width, 0)
        imgui.set_next_item_width(40)
        changed, value = imgui.input_float("##pan", self.pan_step, 0, 0, "%.0f px")
        if changed:
            self.pan_step = float(np.clip(value, 1.0, 512.0))
        imgui.set_item_tooltip("Pan step, pixels")
        gap()
        if button("-", "Zoom out (-)"):
            view.zoom_by(-1)
        if button("+", "Zoom in (=)"):
            view.zoom_by(1)
        if button("Home", "Reset the view: default angle, fit the drawn sites", 44):
            view.home()
        gap()
        for tool, label, tip in (
            ("select", "Select", "Click selects atoms, bonds, volume edges, local axes (T)"),
            ("box", "Box", "Drag a rectangle; Shift adds, Ctrl subtracts (B)"),
            ("circle", "Circle", "Paint with the brush; Shift subtracts, wheel sizes it (C)"),
        ):
            on = self.tool == tool
            if on:
                imgui.push_style_color(
                    imgui.Col_.button, imgui.get_style_color_vec4(imgui.Col_.button_active)
                )
            if button(label, tip, 52):
                self.tool, self.box_start = tool, None
            if on:
                imgui.pop_style_color()
        gap()
        if button("Overlays", "What is drawn over the picture (not in the film)", 70):
            imgui.open_popup("overlays")
        if imgui.begin_popup("overlays"):
            self.show_lengths = imgui.checkbox("Bond lengths", self.show_lengths)[1]
            self.show_cell = imgui.checkbox("Cell", self.show_cell)[1]
            self.show_axes = imgui.checkbox("Local axes", self.show_axes)[1]
            self.show_film_frame = imgui.checkbox("Film frame (16:9)", self.show_film_frame)[1]
            imgui.end_popup()
        imgui.new_line()
        imgui.end_child()
        low, high = imgui.get_item_rect_min(), imgui.get_item_rect_max()
        self.toolbar_box = (low.x, low.y, high.x, high.y)  # window points, for tools and tests
        imgui.pop_style_var()
        imgui.pop_style_color()

    def add_menu(self) -> None:
        """Defect-Studio's Add menu (Shift+A or a right click in the view): local axes and
        hide volumes."""
        if self.want_add:
            imgui.open_popup("Add")
            self.want_add = False
        if not imgui.begin_popup("Add"):
            return
        config, chosen = self.document.config, self.ordered_selection()
        structure = self.model()[0]
        imgui.separator_text("Local axes (empty)")
        added = len(config.axes)
        if imgui.menu_item_simple("At the selection, global axes"):
            self.act(edits.add_axes, "global", chosen)
        imgui.set_item_tooltip("At the selected sites' centre, or the structure's centre.")
        vacancy = any(s.is_vacancy for s in structure.sites)
        if imgui.menu_item_simple("z: vacancy -> selection", enabled=bool(chosen) and vacancy):
            self.act(edits.add_axes, "vacancy", chosen)
        imgui.set_item_tooltip("Origin on the nearest vacancy, z toward the selection (NV: N).")
        if imgui.menu_item_simple("z: site 1 -> site 2", enabled=len(chosen) == 2):
            self.act(edits.add_axes, "pair", chosen)
        imgui.set_item_tooltip("Select two sites; z points from the first clicked to the second.")
        if len(self.document.config.axes) > added:
            self.select_hit(("axes", self.document.config.axes[-1].name))
        imgui.separator_text("Hide volume")
        for kind in KINDS:
            if imgui.menu_item_simple(kind.capitalize()):
                self.act(edits.add_volume, kind, sorted(self.selection))
                self.volume = self.document.config.hide_volumes[-1].name
        imgui.end_popup()
