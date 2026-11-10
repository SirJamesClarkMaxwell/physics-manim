"""Drawing helpers and gizmos over Physics Studio's viewport picture."""

from __future__ import annotations

import itertools

import numpy as np
from imgui_bundle import imgui
from manimlib.constants import FRAME_HEIGHT, FRAME_WIDTH

from physics_manim.studio import document as edits

AXIS_RGB = ((230, 70, 70), (90, 210, 90), (90, 150, 240))  # Defect-Studio's x, y, z
OUTLINE_PICK = 5.0  # pixels: a click this near a volume's edge selects the volume
SELECTED = imgui.ImVec4(1.0, 0.65, 0.1, 1.0)
HOVERED = imgui.ImVec4(1.0, 1.0, 1.0, 0.6)


def _u32(color: imgui.ImVec4) -> int:
    return imgui.color_convert_float4_to_u32(color)


def _polyline_distance(point: np.ndarray, line: np.ndarray) -> float:
    """Distance from a point to a polyline (rows), both in window pixels."""
    a, b = line[:-1], line[1:]
    ab = b - a
    t = np.clip(np.einsum("ij,ij->i", point - a, ab) / np.maximum((ab * ab).sum(1), 1e-12), 0, 1)
    return float(np.min(np.linalg.norm(point - (a + t[:, None] * ab), axis=1)))


class OverlaysMixin:
    def to_screen(self, projected) -> np.ndarray:
        """Rows ``(x, y, ...)`` of :meth:`Viewport.project_all` to window points (rows)."""
        x0, y0, width, height = self.view_box
        projected = np.asarray(projected).reshape(-1, 4)
        return np.column_stack(
            [x0 + (projected[:, 0] + 1) * width / 2, y0 + (1 - projected[:, 1]) * height / 2]
        )

    def screen_point(self, site_id: int) -> imgui.ImVec2:
        """Where the view draws a site's centre, in window coordinates."""
        x, y = self.to_screen(self.view.project_all(self.view.structure.site_point(site_id)))[0]
        return imgui.ImVec2(float(x), float(y))

    def film_frame(self, draw) -> None:
        """The film's 16:9 frame on the wider (or taller) editor picture."""
        across, up = self.view.extent
        x0, y0, width, height = self.view_box
        cx, cy = x0 + width / 2, y0 + height / 2
        half = (width / 2 * FRAME_WIDTH / across, height / 2 * FRAME_HEIGHT / up)
        if half[0] >= width / 2 - 1 and half[1] >= height / 2 - 1:
            return  # the picture is the film's frame
        color = _u32(imgui.ImVec4(1, 1, 1, 0.35))
        draw.add_rect(
            imgui.ImVec2(cx - half[0], cy - half[1]),
            imgui.ImVec2(cx + half[0], cy + half[1]),
            color,
        )
        corner = imgui.ImVec2(cx - half[0] + 4, cy + half[1] - imgui.get_font_size() - 2)
        draw.add_text(corner, color, "film")  # bottom left: the toolbar covers the top

    def outlines(self) -> list[tuple[str, list[np.ndarray]]]:
        """Each hide volume's edges as window-point polylines (scene points kept per drawn
        structure and volume state)."""
        structure = self.view.structure
        cache = structure.__dict__.setdefault("outline_cache", {})
        result = []
        for volume in self.document.config.hide_volumes:
            state = volume.started() if self.show_start else volume
            key = repr(state)  # a volume holds a dict (start): not hashable
            if key not in cache:
                cache[key] = [structure.point(line) for line in state.outline(structure.model)]
            lines = cache[key]
            screen = []
            if lines:
                points = self.to_screen(self.view.project_all(np.vstack(lines)))
                screen = np.split(points, np.cumsum([len(line) for line in lines])[:-1])
            result.append((volume.name, screen))
        return result

    def hit_at(self, mouse) -> tuple[str, object] | None:
        """What a click at a window point selects: a hide volume's edge (drawn over the
        picture, within a few pixels), else the site or bond nearest the camera."""
        point = np.array([mouse.x, mouse.y])
        for name, screen in self.axes_lines():
            if np.linalg.norm(point - screen[0]) <= 8.0 or any(
                _polyline_distance(point, screen[[0, k]]) <= OUTLINE_PICK for k in range(1, 7)
            ):
                return ("axes", name)
        for name, polylines in self.outlines():
            for line in polylines:
                if len(line) > 1 and _polyline_distance(point, line) <= OUTLINE_PICK:
                    return ("volume", name)
        return self.view.hit(
            *self.to_view(mouse),
            atoms=self.can_select("site"),
            bonds=self.can_select("bond"),
            orbitals=self.can_select("orbital"),
        )

    def overlays(self, draw, hovered: bool) -> None:
        """Hover and selection marks, volume edges, bond lengths and the selection tools'
        shapes, drawn over the picture (none of it is in the film)."""
        view, structure = self.view, self.view.structure
        model = structure.model
        marks = [(self.hover, HOVERED)] if hovered and self.tool == "select" else []
        marks += [(("site", i), SELECTED) for i in self.selection]
        marks += [(("bond", k), SELECTED) for k in self.bond_selection]
        sites = [(hit[1], c) for hit, c in marks if hit and hit[0] == "site"]
        sites = [(i, c) for i, c in sites if i in structure.atoms]
        if sites:
            projected = view.project_all([structure.site_point(i) for i, _ in sites])
            screen = self.to_screen(projected)
            _, _, width, _ = self.view_box
            for (i, color), (x, y), row in zip(sites, screen, projected):
                radius = structure.sheet.site(model.site(i)).radius * structure.scale_factor
                draw.add_circle(
                    imgui.ImVec2(x, y), radius * row[3] * width / 2 + 3, _u32(color), 0, 2
                )
        for hit, color in (m for m in marks if m[0]):
            kind, key = hit[:2]
            if kind == "bond" and key in structure.bonds:
                for piece in structure.bonds[key].submobjects:
                    if hasattr(piece, "ends"):
                        a, b = self.to_screen(view.project_all(np.array(piece.ends)))
                        draw.add_line(imgui.ImVec2(*a), imgui.ImVec2(*b), _u32(color), 4.0)
        for name, polylines in self.outlines():
            volume = next(v for v in self.document.config.hide_volumes if v.name == name)
            hovered_edge = self.hover == ("volume", name)
            bright = 1.0 if name == self.volume or hovered_edge else 0.45
            color = _u32(imgui.ImVec4(0.0, 1.0, 1.0, bright if volume.active else 0.2))
            for line in polylines:
                draw.add_polyline([imgui.ImVec2(*p) for p in line], color, 1.5, 0)
        if self.show_lengths or self.bond_selection:
            self.bond_lengths(draw)
        if self.show_cell:
            self.cell_edges(draw)
        for name, screen in self.axes_lines():
            self.draw_axes(draw, name, screen)
        io = imgui.get_io()
        brush = _u32(imgui.ImVec4(1.0, 0.78, 0.24, 1.0))
        fill = _u32(imgui.ImVec4(1.0, 0.78, 0.24, 0.16))
        if self.tool == "box" and self.box_start is not None:
            a = imgui.ImVec2(*self.box_start)
            b = io.mouse_pos
            low = imgui.ImVec2(min(a.x, b.x), min(a.y, b.y))
            high = imgui.ImVec2(max(a.x, b.x), max(a.y, b.y))
            draw.add_rect_filled(low, high, fill)
            draw.add_rect(low, high, brush)
        elif self.tool == "circle" and hovered:
            draw.add_circle_filled(io.mouse_pos, self.brush, fill)
            draw.add_circle(io.mouse_pos, self.brush, brush)
        self.draw_measurements(draw)  # last: DS draws labels over everything

    def axes_lines(self) -> list[tuple[str, np.ndarray]]:
        """Drawn local axes in window points: rows origin, +x, +y, +z, -x, -y, -z tips."""
        if not self.show_axes:
            return []
        structure, result = self.view.structure, []
        for axes in self.document.config.axes:
            if axes.name in self.hidden_axes:
                continue
            origin, rows = np.array(axes.origin), self.axes_length * axes.matrix()
            points = np.vstack([origin, origin + rows, origin - rows])
            result.append(
                (axes.name, self.to_screen(self.view.project_all(structure.point(points))))
            )
        return result

    def draw_axes(self, draw, name: str, screen: np.ndarray) -> None:
        """Defect-Studio's defect axes overlay: x, y, z in their colours, the negative halves
        dimmed, a ring on the origin of the selected axes."""
        width = max(self.axes_width, 0.5)
        hovered = self.hover == ("axes", name)
        origin = imgui.ImVec2(*screen[0])
        for k, (r, g, b) in enumerate(((235, 80, 80), (90, 200, 90), (80, 140, 245))):
            draw.add_line(origin, imgui.ImVec2(*screen[4 + k]), imgui.IM_COL32(r, g, b, 140), width)
            tip = imgui.ImVec2(*screen[1 + k])
            draw.add_line(origin, tip, imgui.IM_COL32(r, g, b, 255), width)
            text_at = imgui.ImVec2(tip.x + 4, tip.y - imgui.get_font_size() / 2)
            draw.add_text(text_at, imgui.IM_COL32(r, g, b, 255), "xyz"[k])
        draw.add_circle_filled(origin, width * 1.4, imgui.IM_COL32(230, 230, 230, 255))
        if name == self.axes or hovered:
            ring = _u32(SELECTED if name == self.axes else HOVERED)
            draw.add_circle(origin, width * 4.0, ring, 32, 2.5)

    def cell_edges(self, draw) -> None:
        """The cell's twelve edges (the configured supercell) over the picture."""
        cell = self.model()[0].cell
        if cell is None:
            return
        cell = np.array(cell, dtype=float)
        corners = [np.array(c) @ cell for c in itertools.product((0, 1), repeat=3)]
        edges = [(a, b) for a, b in itertools.combinations(range(8), 2) if (a ^ b) in (1, 2, 4)]
        structure = self.view.structure
        screen = self.to_screen(self.view.project_all(structure.point(np.array(corners))))
        color = _u32(imgui.ImVec4(1, 1, 1, 0.4))
        for a, b in edges:
            draw.add_line(imgui.ImVec2(*screen[a]), imgui.ImVec2(*screen[b]), color, 1.2)

    def bond_lengths(self, draw) -> None:
        """Bond lengths in Å at the bonds' middles: every drawn bond with the toggle on, else
        the selected ones (Defect-Studio's bond labels)."""
        structure = self.view.structure
        keys = structure.bonds if self.show_lengths else self.bond_selection
        keys = [k for k in keys if k in structure.bonds and structure.bonds[k].submobjects]
        if not keys:
            return
        lengths = {b.key: b.length for b in structure.found_bonds[1]}
        middles = self.to_screen(
            self.view.project_all([structure.bonds[k].get_center() for k in keys])
        )
        color = _u32(imgui.ImVec4(0.92, 0.92, 0.85, 1.0))
        shade = _u32(imgui.ImVec4(0.0, 0.0, 0.0, 0.55))
        for key, (x, y) in zip(keys, middles):
            text = f"{lengths.get(key, 0.0):.2f} Å"
            size = imgui.calc_text_size(text)
            low = imgui.ImVec2(x - size.x / 2 - 2, y - size.y / 2)
            draw.add_rect_filled(low, imgui.ImVec2(x + size.x / 2 + 2, y + size.y / 2), shade, 3.0)
            draw.add_text(imgui.ImVec2(x - size.x / 2, y - size.y / 2), color, text)

    def navigation_gizmo(self, draw, hovered: bool) -> bool:
        """Axes in the top-right corner (Defect-Studio, Blender style): click an axis to look
        along it, drag the disc to orbit. True while it owns the mouse."""
        x0, y0, width, _ = self.view_box
        radius, reach = 60.0, 41.0
        centre = np.array([x0 + width - radius - 14.0, y0 + radius + 14.0])
        rotation = self.view.frame.get_orientation().as_matrix()  # columns: screen axes
        markers = []  # (depth, axis, sign, screen point)
        for axis in range(3):
            for sign in (1, -1):
                v = sign * rotation[axis]  # the world axis in screen coordinates (row of R)
                markers.append((v[2], axis, sign, centre + reach * np.array([v[0], -v[1]])))
        io = imgui.get_io()
        mouse = np.array([io.mouse_pos.x, io.mouse_pos.y])
        inside = hovered and np.linalg.norm(mouse - centre) <= radius
        pointed = None
        if inside:
            for depth, axis, sign, point in sorted(markers, key=lambda m: -m[0]):
                if np.linalg.norm(mouse - point) <= (14.0 if sign > 0 else 10.0):
                    pointed = (axis, sign)
                    break
        draw.add_circle_filled(imgui.ImVec2(*centre), radius, imgui.IM_COL32(18, 18, 22, 90))
        for depth, axis, sign, point in sorted(markers, key=lambda m: m[0]):
            front = depth >= 0
            r, g, b = AXIS_RGB[axis]
            line = imgui.IM_COL32(r, g, b, 255 if front else 115)
            if sign > 0:
                draw.add_line(imgui.ImVec2(*centre), imgui.ImVec2(*point), line, 2.0)
            mark = pointed == (axis, sign)
            disc = (
                imgui.IM_COL32(255, 255, 255, 255)
                if mark
                else line
                if sign > 0
                else imgui.IM_COL32(r, g, b, 110 if front else 60)
            )
            draw.add_circle_filled(imgui.ImVec2(*point), 14.0 if sign > 0 else 10.0, disc)
            if sign > 0 or mark:
                text = ("" if sign > 0 else "-") + "XYZ"[axis]
                size = imgui.calc_text_size(text)
                draw.add_text(
                    imgui.ImVec2(point[0] - size.x / 2, point[1] - size.y / 2),
                    imgui.IM_COL32(20, 20, 24, 255),
                    text,
                )
        if inside and imgui.is_mouse_clicked(0):
            if pointed is not None:
                self.view.look_along(*pointed)
            else:
                self.nav_drag = True
        if self.nav_drag:
            if imgui.is_mouse_down(0):
                _, _, w, h = self.view_box
                self.view.orbit(io.mouse_delta.x / w, io.mouse_delta.y / h)
            else:
                self.nav_drag = False
        return bool(inside or self.nav_drag)

    def volume_gizmo(self, draw, hovered: bool) -> bool:
        """Arrows on the selected hide volume's centre (Defect-Studio's translate gizmo): drag
        one to move the volume along that axis, one undo step per drag. An anchored volume
        follows its sites and gets no arrows. True while it owns the mouse."""
        config = self.document.config
        volume = next((v for v in config.hide_volumes if v.name == self.volume), None)
        if volume is None or volume.anchor:
            self.gizmo_drag = None
            return False
        structure = self.view.structure
        model = structure.model
        try:
            space = volume._space(model)
        except ValueError:
            return False
        if self.show_start:  # the arrows move the saved state, not the start
            return False
        centre = volume.centre(model) if space is None else volume.centre(model) @ space
        ends = [structure.point(centre)] + [
            structure.point(centre + np.eye(3)[a]) for a in range(3)
        ]
        screen = self.to_screen(self.view.project_all(np.array(ends)))
        pivot, per_angstrom = screen[0], screen[1:] - screen[0]
        io = imgui.get_io()
        mouse = np.array([io.mouse_pos.x, io.mouse_pos.y])
        tips = []
        for a in range(3):
            length = np.linalg.norm(per_angstrom[a])
            tips.append(None if length < 1.0 else pivot + per_angstrom[a] / length * 100.0)
        pointed = None
        if self.gizmo_drag is None and hovered:
            near = [
                (_polyline_distance(mouse, np.array([pivot, tip])), a)
                for a, tip in enumerate(tips)
                if tip is not None
            ]
            near = [n for n in near if n[0] <= 8.0]
            pointed = min(near)[1] if near else None
            if pointed is not None and imgui.is_mouse_clicked(0):
                self.gizmo_drag = (volume.name, pointed, mouse, centre)
        for a, tip in enumerate(tips):
            if tip is None:
                continue
            r, g, b = AXIS_RGB[a]
            busy = pointed == a or (self.gizmo_drag is not None and self.gizmo_drag[1] == a)
            color = imgui.IM_COL32(255, 255, 255, 255) if busy else imgui.IM_COL32(r, g, b, 200)
            direction = (tip - pivot) / 100.0
            across = np.array([-direction[1], direction[0]])
            base = tip - 16.0 * direction
            draw.add_line(imgui.ImVec2(*pivot), imgui.ImVec2(*base), color, 3.5)
            draw.add_triangle_filled(
                imgui.ImVec2(*tip),
                imgui.ImVec2(*(base + 6.0 * across)),
                imgui.ImVec2(*(base - 6.0 * across)),
                color,
            )
        draw.add_circle_filled(imgui.ImVec2(*pivot), 5.0, imgui.IM_COL32(235, 235, 235, 255))
        if self.gizmo_drag is not None:
            name, axis, start, origin = self.gizmo_drag
            if imgui.is_mouse_down(0):
                step = per_angstrom[axis]
                moved = (mouse - start) @ step / max(step @ step, 1e-9)  # Å along the axis
                point = origin + round(float(moved), 3) * np.eye(3)[axis]
                self.act(edits.place_volume, name, point, preview=f"{name} gizmo")
            else:
                self.gizmo_drag = None
            return True
        return pointed is not None
