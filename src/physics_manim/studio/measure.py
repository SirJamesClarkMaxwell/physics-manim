"""Distance and angle pins as in Defect-Studio (F6e E4, D28): the M chords, the click
measuring tools, A and F, and the labels drawn over the view.

DS (``RendererLayer.cpp`` and ``keybindings.yaml``): M adds pins on the selection, Alt+M
removes them, Ctrl+M adds one on every bond, Ctrl+Alt+M removes every one; with Shift the
same for angles. M with nothing selected starts the click tool. A toggles the alignment of the
labels along their bonds, F turns the selected labels by 180 degrees, Ctrl+Shift+. and , scale
them. Lengths have two decimals, angles one.
"""

from __future__ import annotations

import math

import numpy as np
from imgui_bundle import imgui

from physics_manim.core.config import measurement_value
from physics_manim.studio import document as edits
from physics_manim.studio.selection import SELECTION_RGB

SELECTED_LABEL = (*SELECTION_RGB, 1.0)
# shortcut: the ImGui bitmap atlas needs sampled dilation; use MSDF for exact DS glyph edges.
LABEL_OUTLINE = tuple(
    (2 * math.cos(i * math.tau / 16), 2 * math.sin(i * math.tau / 16)) for i in range(16)
)


class MeasureMixin:
    # --- what the selection measures --------------------------------------------------------

    def drawn_bond_keys(self, among=None) -> list:
        """Keys of the bonds drawn now; only those between ``among`` site IDs when given."""
        structure = self.view.structure
        keys = [k for k, m in structure.bonds.items() if m.submobjects]
        if among is not None:
            keys = [k for k in keys if k[0] in among and k[1] in among]
        return keys

    def selected_groups(self, kind: str) -> list:
        """The pins M adds: selected bonds, two atoms (bonded or not), the bonds among more
        atoms; for angles three atoms (vertex from the bonds, else the middle one clicked)
        or every bond angle among more."""
        hits = self.ordered_hits()
        sites = [i for i, _ in hits]
        if kind == "distance":
            groups = [((a, (0, 0, 0)), (b, shift)) for a, b, shift in self.bond_selection]
            if len(hits) == 2:
                groups.append(tuple(hits))
            elif len(hits) > 2:
                keys = self.drawn_bond_keys(set(sites))
                groups += [((a, (0, 0, 0)), (b, shift)) for a, b, shift in keys]
            return groups
        if len(hits) >= 3:
            keys = self.drawn_bond_keys(set(sites))
            edges = set(keys)
            edges.update((b, a, tuple(-np.asarray(shift))) for a, b, shift in keys)

            def connected(a, b):
                return (a[0], b[0], tuple(np.subtract(b[1], a[1]))) in edges

            if len(hits) == 3:
                vertex = max(hits, key=lambda h: (sum(connected(h, p) for p in hits), h == hits[1]))
                arms = [h for h in hits if h != vertex]
                return [(arms[0], vertex, arms[1])]
            return [
                (a, vertex, b)
                for vertex in hits
                for i, a in enumerate(hits)
                for b in hits[i + 1 :]
                if a != vertex and b != vertex and connected(vertex, a) and connected(vertex, b)
            ]
        return []

    def measurements_touching(self, kind: str) -> list[str]:
        """Pins of ``kind`` on the selected atoms, bonds or labels (Alt+M)."""
        bonds = {frozenset(((a, (0, 0, 0)), (b, shift))) for a, b, shift in self.bond_selection}
        selected = set(self.ordered_hits())
        found = []
        for m in self.document.config.measurements:
            points = frozenset((p.site, p.shift) for p in m.points)
            if m.kind != kind:
                continue
            if (
                m.id in self.label_selection
                or points <= selected
                or (kind == "distance" and points in bonds)
            ):
                found.append(m.id)
        return found

    # --- keys (DS keybindings.yaml) ---------------------------------------------------------

    def measure_keys(self, io, key) -> bool:
        """M chords, A, F and the label scale; True when one of them was pressed."""
        K = imgui.Key
        kind = "angle" if io.key_shift else "distance"
        if key(K.m):
            config = self.document.config
            if io.key_ctrl and io.key_alt:
                self.act(
                    edits.remove_measurements, [m.id for m in config.measurements if m.kind == kind]
                )
            elif io.key_ctrl:
                keys = self.drawn_bond_keys()
                if kind == "distance":
                    groups = [((a, (0, 0, 0)), (b, s)) for a, b, s in keys]
                else:
                    groups = edits.bond_angles(config, keys)
                self.act(edits.add_measurements, kind, groups)
            elif io.key_alt:
                self.act(edits.remove_measurements, self.measurements_touching(kind))
            else:
                groups = self.selected_groups(kind)
                if groups:
                    self.act(edits.add_measurements, kind, groups)
                else:  # nothing to measure: the click tool, as in DS
                    self.start_measuring(kind)
            return True
        plain = not (io.key_ctrl or io.key_shift or io.key_alt)
        if plain and key(K.a):
            distances = [m for m in self.document.config.measurements if m.kind == "distance"]
            if distances:
                aligned = not all(m.align_to_bond for m in distances)
                self.act(edits.set_measurements, [m.id for m in distances], align_to_bond=aligned)
            return True
        if plain and key(K.f) and self.label_selection:
            updates = {}
            for m in self.document.config.measurements:
                if m.id in self.label_selection and m.kind == "distance" and m.align_to_bond:
                    updates[m.id] = {"flipped": not m.flipped}
            self.act(edits.update_measurements, updates)
            return True
        if (
            io.key_ctrl
            and io.key_shift
            and (key(K.period) or key(K.comma))
            and self.label_selection
        ):
            updates = {}
            step = 0.1 if key(K.period) else -0.1
            for m in self.document.config.measurements:
                if m.id in self.label_selection:
                    scale = float(np.clip(round(m.style.scale + step, 2), 0.2, 5.0))
                    updates[m.id] = {"scale": scale}
            self.act(edits.update_measurements, updates)
            return True
        return False

    # --- the click tools --------------------------------------------------------------------

    def start_measuring(self, kind: str) -> None:
        self.tool = "measure_distance" if kind == "distance" else "measure_angle"
        self.measure_points = []
        self.box_start = None

    def measure_click(self, hit) -> None:
        """A click with a measuring tool: collect atoms (with their image), add the pin once
        there are two (three for an angle; the middle click is the vertex)."""
        if hit is None or hit[0] != "site":
            return
        point = (hit[1], hit[2] if len(hit) == 3 else (0, 0, 0))
        if self.measure_points and self.measure_points[-1] == point:
            return
        self.measure_points.append(point)
        need = 2 if self.tool == "measure_distance" else 3
        if len(self.measure_points) == need:
            kind = "distance" if need == 2 else "angle"
            self.act(edits.add_measurements, kind, [tuple(self.measure_points)])
            self.measure_points = []

    # --- labels -----------------------------------------------------------------------------

    def measurement_labels(self) -> list:
        """(id, text, centre on the window, angle in radians, scale, selected) of every
        visible pin; the angle aligns a distance with its bond on the picture, upright."""
        view, structure = self.view, self.view.structure
        model = structure.model
        labels = []
        for m in self.document.config.measurements:
            if not m.visible:
                continue
            try:
                value, points = measurement_value(m, model)
            except (ValueError, KeyError):
                continue
            if m.kind == "distance":
                anchor = np.mean(points, axis=0)
                text = f"{value:.2f} Å"
            else:
                arms = [np.subtract(points[i], points[1]) for i in (0, 2)]
                bisector = sum(a / np.linalg.norm(a) for a in arms)
                norm = np.linalg.norm(bisector)
                anchor = np.add(points[1], 0.6 * bisector / norm if norm > 1e-9 else 0)
                text = f"{value:.1f}°"
            anchor = np.add(anchor, m.offset)
            ends = [structure.point(p) for p in (points[0], points[-1])]
            screen = self.to_screen(view.project_all([structure.point(anchor), *ends]))
            angle = 0.0
            if m.kind == "distance" and m.align_to_bond:
                dx, dy = screen[2] - screen[1]
                angle = math.atan2(dy, dx)
                if angle > math.pi / 2 or angle < -math.pi / 2:  # keep the text upright
                    angle -= math.copysign(math.pi, angle)
                if m.flipped:
                    angle += math.pi
            angle += math.radians(m.rotation_degrees)
            labels.append(
                (
                    m.id,
                    text,
                    screen[0],
                    angle,
                    m.style.scale,
                    m.style.color,
                    m.id in self.label_selection,
                )
            )
        return labels

    def draw_measurements(self, draw) -> None:
        """The pins' labels, last and over everything, as DS draws them (no background)."""
        self.label_boxes = {}
        for key, text, (x, y), angle, scale, color, selected in self.measurement_labels():
            scale *= self.preferences.label_size / 16.0
            size = imgui.get_font_size() * scale
            natural = imgui.calc_text_size(text)
            extent = imgui.ImVec2(natural.x * scale, natural.y * scale)
            corner = imgui.ImVec2(x - extent.x / 2, y - extent.y / 2)
            start = draw.vtx_buffer.size()  # the outline and the text turn together
            rgba = (*color, 1.0)
            if selected:
                rgba = (*(0.55 * c + 0.45 * s for c, s in zip(color, SELECTION_RGB)), 1.0)
                for dx, dy in LABEL_OUTLINE:
                    draw.add_text(
                        imgui.get_font(),
                        size,
                        imgui.ImVec2(corner.x + dx, corner.y + dy),
                        imgui.get_color_u32(imgui.ImVec4(*SELECTED_LABEL)),
                        text,
                    )
            draw.add_text(
                imgui.get_font(), size, corner, imgui.get_color_u32(imgui.ImVec4(*rgba)), text
            )
            if angle:
                c, s = math.cos(angle), math.sin(angle)
                for i in range(start, draw.vtx_buffer.size()):
                    vertex = draw.vtx_buffer[i]
                    dx, dy = vertex.pos.x - x, vertex.pos.y - y
                    vertex.pos = imgui.ImVec2(x + c * dx - s * dy, y + s * dx + c * dy)
            reach = max(extent.x, extent.y) / 2 + 3
            self.label_boxes[key] = (x, y, reach)

    def select_label(self, key: str) -> None:
        """A click on a label: Ctrl toggles, Shift adds, else only it (as atoms)."""
        io = imgui.get_io()
        if not (io.key_ctrl or io.key_shift):
            self.selection, self.bond_selection, self.hits, self.order = set(), set(), [], []
            self.orbital_selection, self.label_selection = [], set()
            self.volume, self.axes = None, None
        if io.key_ctrl and key in self.label_selection:
            self.label_selection.discard(key)
        else:
            self.label_selection.add(key)

    def label_at(self, mouse) -> str | None:
        """The pin whose label is under the mouse (the nearest one)."""
        best = None
        for key, (x, y, reach) in getattr(self, "label_boxes", {}).items():
            gap = math.hypot(mouse.x - x, mouse.y - y)
            if gap <= reach and (best is None or gap < best[0]):
                best = (gap, key)
        return None if best is None else best[1]
