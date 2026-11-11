"""Defect-Studio modal transforms and pixel-sized viewport handles (F6e E3).

A session owns an immutable start config: every preview is absolute, and committing the
whole config gives mixed atom/object selections a single undo step.
"""

from __future__ import annotations

import re
import warnings
from dataclasses import dataclass, replace

import numpy as np
from imgui_bundle import imgui
from scipy.spatial.transform import Rotation

from physics_manim.core.axes import from_rows
from physics_manim.core.config import PresetOrbital, detach_center, measurement_value
from physics_manim.studio import document as edits
from physics_manim.studio.overlays import AXIS_RGB, _polyline_distance


def numeric_value(text: str) -> float | None:
    """DS numeric input: a finite decimal, optionally divided by another decimal."""
    decimal = r"-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)"
    if re.fullmatch(decimal + "(?:/" + decimal + ")?", text) is None:
        return None
    try:
        parts = [float(part) for part in text.split("/")]
        value = parts[0] if len(parts) == 1 else parts[0] / parts[1]
        return value if np.isfinite(value) else None
    except ZeroDivisionError:
        return None


def snapped(value, step):
    """Round halves away from zero, as DS's std::round does."""
    value = np.asarray(value)
    return (
        value
        if not step
        else np.sign(value) * np.floor(np.nextafter(np.abs(value) / step, np.inf) + 0.5) * step
    )


def _unit(vector):
    vector = np.asarray(vector, dtype=float)
    return vector / max(np.linalg.norm(vector), 1e-12)


def _euler(matrix):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)  # XYZ at gimbal lock still represents R
        return tuple(Rotation.from_matrix(matrix).as_euler("xyz", degrees=True).tolist())


def _orthogonal(matrix):
    """DS fractional volume rotation keeps the cylinder's z axis exact."""
    z = _unit(matrix[:, 2])
    x = matrix[:, 0] - z * (matrix[:, 0] @ z)
    if np.linalg.norm(x) < 1e-6:
        x = np.cross((0, 0, 1) if abs(z[2]) < 0.9 else (0, 1, 0), z)
    x = _unit(x)
    return np.column_stack((x, np.cross(z, x), z))


def _label_anchor(record, model):
    _, points = measurement_value(record, model)
    if record.kind == "distance":
        return np.mean(points, axis=0)
    arms = [_unit(np.subtract(points[i], points[1])) for i in (0, 2)]
    return np.asarray(points[1]) + 0.6 * _unit(sum(arms))


@dataclass
class ModalTransform:
    start: object
    operation: str
    targets: dict
    pivot: np.ndarray
    mouse: np.ndarray
    bases: dict
    orientation: str
    individual: bool
    handle: bool = False
    constraint: tuple | None = None  # axis, plane, orientation
    text: str = ""
    last_mouse: np.ndarray | None = None
    angle: float = 0.0
    delta: tuple | None = None  # translation, rotation, linear, angle degrees, scale factor
    valid: bool = True
    preview_delta: tuple | None = None

    def cycle(self, axis: int, plane=False):
        primary = self.orientation if self.orientation in self.bases else "Global"
        secondary = "Global" if primary != "Global" else "Local" if "Local" in self.bases else None
        if self.constraint is None or self.constraint[:2] != (axis, plane):
            self.constraint = (axis, plane, primary)
        elif self.constraint[2] == primary and secondary is not None:
            self.constraint = (axis, plane, secondary)
        else:
            self.constraint = None

    def append_numeric(self, char):
        """DS toggles the sign and allows one decimal point on each side of a fraction."""
        if char == "-":
            self.text = self.text[1:] if self.text.startswith("-") else "-" + self.text
        elif char == ".":
            if "." not in self.text.rsplit("/", 1)[-1]:
                self.text += char
        elif char == "/":
            if self.text and self.text[-1].isdigit() and "/" not in self.text:
                self.text += char
        else:
            self.text += char

    def basis(self):
        space = self.constraint[2] if self.constraint else self.orientation
        return self.bases.get(space, np.eye(3))

    def allowed(self):
        if self.constraint is None:
            return [0, 1, 2]
        axis, plane, _ = self.constraint
        return [i for i in range(3) if i != axis] if plane else [axis]


def transformed(session: ModalTransform, delta):
    """Apply DS's per-object rules to the start config, without intermediate history states."""
    config, targets = session.start, session.targets
    model = config.structure()
    translation, rotation, linear, degrees, factor = delta
    operation = session.operation

    def point(position, origin):
        pivot = origin if session.individual else session.pivot
        return tuple(
            (pivot + rotation @ linear @ (np.asarray(position) - pivot) + translation).tolist()
        )

    if targets["sites"]:
        moved = {}
        for i, shift in targets.get("site_images", [(i, (0, 0, 0)) for i in targets["sites"]]):
            offset = np.zeros(3) if model.cell is None else np.asarray(shift) @ model.cell
            position = np.asarray(model.site(i).position) + offset
            destination = np.asarray(point(position, position)) - offset
            if i in moved and not np.allclose(moved[i], destination, atol=1e-9, rtol=0):
                raise ValueError("Conflicting transforms of periodic images of one site")
            moved[i] = tuple(destination.tolist())
        config = edits.move_sites(config, moved)
        # The start model plus the same moves the edits apply: no re-parse of the source
        # per preview frame (Move positions are absolute, so the order does not matter).
        cached = model
        for i, position in moved.items():
            cached = cached.with_position(i, position)
        object.__setattr__(config, "_structure", cached)
    axes = []
    for record in config.axes:
        if record.name in targets["axes"]:
            origin = point(record.origin, np.asarray(record.origin))
            record = from_rows(record.name, origin, record.matrix() @ rotation.T)
        axes.append(record)
    volumes = []
    for record in config.hide_volumes:
        if record.name in targets["volumes"]:
            space = record._space(model)
            space = np.eye(3) if space is None else space.T
            inverse = np.linalg.inv(space)
            origin = space @ record.centre(model)
            if operation == "scale":
                axis_scale = np.linalg.norm(inverse @ linear @ space @ record.axes(), axis=0)
                sizes = {}
                if record.kind == "sphere":
                    sizes["radius"] = float(np.clip(record.radius * factor, 0.01, 1000))
                elif record.kind == "cylinder":
                    radial = max(axis_scale[:2], key=lambda s: abs(s - 1))
                    sizes = {
                        "radius": float(np.clip(record.radius * radial, 0.01, 1000)),
                        "half_height": float(
                            np.clip(record.half_height * axis_scale[2], 0.01, 1000)
                        ),
                    }
                else:
                    sizes["half_sides"] = tuple(
                        np.clip(record.scale() * axis_scale, 0.01, 1000).tolist()
                    )
                record = replace(record, **sizes)
            else:
                world = np.asarray(point(origin, origin))
                fields = {}
                if np.linalg.norm(world - origin) > 1e-9:
                    fields.update(center=tuple((inverse @ world).tolist()), anchor=())
                    if record.start and record.anchor:
                        fields["start"] = {
                            k: v for k, v in record.start.items() if k != "center"
                        } or None
                if operation == "rotate":
                    # shortcut: fractional space cannot store shear; add an affine frame if needed.
                    fields["rotation"] = _euler(
                        _orthogonal(inverse @ rotation @ space @ record.axes())
                    )
                record = replace(record, **fields)
        volumes.append(record)
    orbitals = []
    for record in config.orbitals:
        if record.id in targets["orbitals"]:
            centers = record.centers
            positions = [c.resolve_position(model) for c in centers]
            origin = np.mean(positions, axis=0)
            moved = [point(p, origin) for p in positions]
            detach = (
                operation == "move"
                or len(centers) == 2
                or not np.allclose(moved, positions, atol=1e-9, rtol=0)
            )
            if detach:
                centers = tuple(
                    replace(detach_center(c, model, record.preset), position=p)
                    for c, p in zip(centers, moved)
                )
            fields = {"centers": centers}
            if operation == "rotate" and len(centers) == 1:
                old = Rotation.from_euler("xyz", record.rotation, degrees=True).as_matrix()
                fields["rotation"] = _euler(rotation @ old)
            record = replace(record, **fields)
        orbitals.append(record)
    measurements = []
    for record in config.measurements:
        if record.id in targets["labels"]:
            if operation == "move":
                # Anchors may themselves have moved in this same mixed selection.
                desired = _label_anchor(record, model) + record.offset + translation
                record = replace(
                    record,
                    offset=tuple((desired - _label_anchor(record, config.structure())).tolist()),
                )
            elif operation == "rotate":
                record = replace(record, rotation_degrees=record.rotation_degrees + degrees)
            else:
                record = replace(
                    record,
                    style=replace(
                        record.style, scale=float(np.clip(record.style.scale * factor, 0.1, 8))
                    ),
                )
        measurements.append(record)
    result = replace(
        config,
        axes=tuple(axes),
        hide_volumes=tuple(volumes),
        orbitals=tuple(orbitals),
        measurements=tuple(measurements),
    )
    object.__setattr__(result, "_structure", config.structure())
    return result


class GizmoMixin:
    def init_gizmo(self):
        self.modal = None
        self.last_transform = None
        self.transform_orientation = "Global"
        self.transform_pivot = "Selection centre"
        for name in ("move", "rotate", "scale"):
            self.tool_callbacks[name] = lambda name=name: setattr(self, "tool", name)

    def transform_targets(self, operation):
        config = self.document.config
        model = config.structure()
        targets = {
            "sites": sorted(self.selection),
            "axes": [a.name for a in config.axes if a.name == self.axes and operation != "scale"],
            "volumes": [v.name for v in config.hide_volumes if v.name == self.volume],
            "orbitals": [
                o.id
                for o in config.orbitals
                if isinstance(o, PresetOrbital)
                and o.id in self.orbital_selection
                and operation != "scale"
            ],
            "labels": [m.id for m in config.measurements if m.id in self.label_selection],
        }
        targets["site_images"] = self.ordered_hits()
        points = [
            np.asarray(model.site(i).position)
            + (np.zeros(3) if model.cell is None else np.asarray(shift) @ model.cell)
            for i, shift in targets["site_images"]
        ]
        points += [a.origin for a in config.axes if a.name in targets["axes"]]
        for v in config.hide_volumes:
            if v.name in targets["volumes"]:
                space = v._space(model)
                points.append(v.centre(model) if space is None else v.centre(model) @ space)
        for o in config.orbitals:
            if o.id in targets["orbitals"]:
                points.extend(c.resolve_position(model) for c in o.centers)
        for m in config.measurements:
            if m.id in targets["labels"]:
                points.append(_label_anchor(m, model) + m.offset)
        return targets, points

    def transform_bases(self):
        bases = {"Global": np.eye(3)}
        local = self.local_axes()
        if local is not None:
            bases["Local"] = local.matrix().T
        cell = self.document.config.structure().cell
        if cell is not None and abs(np.linalg.det(cell)) > 1e-9:
            bases["Lattice"] = np.asarray(cell).T
        return bases

    def begin_transform(self, operation, mouse=None, axis=None, plane=False, handle=False):
        if self.modal is not None:
            return False
        self.document.commit()
        self.dragging = None
        self.tool = operation
        targets, points = self.transform_targets(operation)
        if not points:
            return False
        if mouse is None:
            p = imgui.get_io().mouse_pos
            mouse = (p.x, p.y)
        self.modal = ModalTransform(
            self.document.config,
            operation,
            targets,
            np.mean(points, axis=0),
            np.asarray(mouse, dtype=float),
            self.transform_bases(),
            self.transform_orientation,
            self.transform_pivot == "Individual origins",
            handle,
        )
        self.modal.last_mouse = self.modal.mouse.copy()
        if axis is not None:
            self.modal.cycle(axis, plane)
        return True

    def transform_screen(self, points):
        return self.to_screen(self.view.project_all(self.view.structure.point(points)))

    def transform_ray(self, mouse):
        x0, y0, width, height = self.view_box
        origin, ray = self.view.ray(
            2 * (mouse[0] - x0) / width - 1, 1 - 2 * (mouse[1] - y0) / height
        )
        structure = self.view.structure
        return origin / structure.scale_factor + structure.origin, _unit(ray)

    def evaluate_transform(self, mouse, ctrl=False, shift=False):
        """DS ray/axis and ray/plane drags; numeric input overrides snapping."""
        s = self.modal
        mouse = np.asarray(mouse, dtype=float)
        basis = s.basis()
        normalized = basis / np.linalg.norm(basis, axis=0)
        allowed = s.allowed()
        translation, rotation, linear = np.zeros(3), np.eye(3), np.eye(3)
        degrees, factor = 0.0, 1.0
        step = (
            {"move": 0.1, "rotate": 5.0, "scale": 0.1}[s.operation] / (10 if shift else 1)
            if ctrl
            else 0
        )
        numeric = numeric_value(s.text)
        s.valid = not s.text or numeric is not None
        viewer = self.view.frame.get_orientation().as_matrix()[:, 2]
        if s.operation == "move":
            if s.text:
                space = s.constraint[2] if s.constraint else s.orientation
                direction = basis if space == "Lattice" else normalized
                translation = direction[:, allowed[0]] * (numeric or 0)
            else:

                def hit(position):
                    origin, ray = self.transform_ray(position)
                    if s.constraint and not s.constraint[1]:
                        axis = normalized[:, s.constraint[0]]
                        cross = ray @ axis
                        denominator = 1 - cross * cross
                        if denominator < 1e-8:
                            return None
                        distance = (
                            axis @ (origin - s.pivot) - cross * (ray @ (origin - s.pivot))
                        ) / denominator
                        return s.pivot + axis * distance
                    normal = (
                        viewer
                        if s.constraint is None
                        else _unit(np.cross(basis[:, allowed[0]], basis[:, allowed[1]]))
                    )
                    denominator = normal @ ray
                    return (
                        None
                        if abs(denominator) < 1e-8
                        else origin + ray * (normal @ (s.pivot - origin) / denominator)
                    )

                start, end = hit(s.mouse), hit(mouse)
                if start is not None and end is not None:
                    translation = end - start
                    if step:
                        coords = np.linalg.solve(normalized, translation)
                        coords = snapped(coords, step)
                        if s.constraint:
                            coords[[i for i in range(3) if i not in allowed]] = 0
                        translation = normalized @ coords
        elif s.operation == "rotate":
            pivot = self.transform_screen(s.pivot)[0]
            previous, current = s.last_mouse - pivot, mouse - pivot
            if not s.text and np.linalg.norm(previous) > 1 and np.linalg.norm(current) > 1:
                change = np.arctan2(-current[1], current[0]) - np.arctan2(-previous[1], previous[0])
                s.angle += (change + np.pi) % (2 * np.pi) - np.pi
            axis = viewer if s.constraint is None else normalized[:, s.constraint[0]]
            degrees = (numeric or 0) if s.text else float(snapped(np.degrees(s.angle), step))
            world_degrees = -degrees if not s.text and axis @ viewer < 0 else degrees
            rotation = Rotation.from_rotvec(axis * np.radians(world_degrees)).as_matrix()
        else:
            pivot = self.transform_screen(s.pivot)[0]
            radius = np.linalg.norm(s.mouse - pivot)
            factor = (
                (numeric if numeric is not None else 1)
                if s.text
                else float(
                    snapped(np.linalg.norm(mouse - pivot) / radius if radius > 1e-8 else 1, step)
                )
            )
            scale = np.ones(3)
            scale[allowed] = factor
            linear = normalized @ np.diag(scale) @ np.linalg.inv(normalized)
        s.last_mouse = mouse.copy()
        s.delta = (translation, rotation, linear, degrees, factor)
        return s.delta

    def preview_transform(self, mouse, ctrl=False, shift=False):
        try:
            previous = self.modal.preview_delta
            delta = self.evaluate_transform(mouse, ctrl, shift)
            if previous is not None and all(np.array_equal(a, b) for a, b in zip(previous, delta)):
                return
            result = transformed(self.modal, delta)
            self.document.show(result)
            self.modal.preview_delta = delta
            self.message = ""
        except (ValueError, KeyError) as error:
            self.modal.valid = False
            self.message = str(error)

    def finish_transform(self, confirm=True):
        s = self.modal
        if s is None or (confirm and not s.valid):
            return False
        if confirm:
            self.document.commit()
            if s.delta is not None:
                self.last_transform = (s.operation, s.delta, s.individual)
        else:
            self.document.preview = None
        self.modal = None
        return True

    def repeat_transform(self):
        if self.last_transform is None:
            return False
        operation, delta, individual = self.last_transform
        if not self.begin_transform(operation):
            return False
        self.modal.individual, self.modal.delta = individual, delta
        try:
            self.document.show(transformed(self.modal, delta))
        except (ValueError, KeyError) as error:
            self.message = str(error)
            self.finish_transform(False)
            return False
        return self.finish_transform()

    def transform_keys(self, io, key):
        K = imgui.Key
        if self.modal is not None:
            return True  # modal input is consumed once, by transform_gizmo
        if not io.key_ctrl and not io.key_alt:
            if io.key_shift and key(K.r):
                self.repeat_transform()
                return True
            if not io.key_shift:
                for button, operation in ((K.g, "move"), (K.r, "rotate"), (K.s, "scale")):
                    if key(button):
                        self.begin_transform(operation)
                        return True
        return False

    def transform_options(self):
        """DS orientation and pivot selectors, alongside the viewport tools."""
        for label, field, choices in (
            ("Orientation", "transform_orientation", ("Global", "Local", "Lattice")),
            ("Pivot", "transform_pivot", ("Selection centre", "Individual origins")),
        ):
            imgui.same_line()
            imgui.set_next_item_width(
                imgui.calc_text_size("Individual origins").x + 2 * imgui.get_frame_height()
            )
            if imgui.begin_combo(label, getattr(self, field)):
                for choice in choices:
                    if imgui.selectable(choice, getattr(self, field) == choice)[0]:
                        setattr(self, field, choice)
                imgui.end_combo()

    def modal_input(self, draw):
        io, K = imgui.get_io(), imgui.Key
        key = lambda name: imgui.is_key_pressed(name, False)
        if key(K.escape) or imgui.is_mouse_clicked(1):
            self.cancelled_right_click = imgui.is_mouse_clicked(1)
            self.finish_transform(False)
            return
        s = self.modal
        if not io.key_ctrl and not io.key_alt:
            for i, button in enumerate((K.x, K.y, K.z)):
                if key(button):
                    s.cycle(i, io.key_shift)
        for digit in range(10):
            if key(getattr(K, f"_{digit}")) or key(getattr(K, f"keypad{digit}")):
                s.append_numeric(str(digit))
        for char, buttons in (
            ("-", (K.minus, K.keypad_subtract)),
            (".", (K.period, K.keypad_decimal)),
            ("/", (K.slash, K.keypad_divide)),
        ):
            if any(key(button) for button in buttons):
                s.append_numeric(char)
        if key(K.backspace):
            s.text = s.text[:-1]
        self.preview_transform((io.mouse_pos.x, io.mouse_pos.y), io.key_ctrl, io.key_shift)
        constraint = (
            "Free"
            if s.constraint is None
            else f"{'Plane ' if s.constraint[1] else ''}{'XYZ'[s.constraint[0]]} {s.constraint[2]}"
        )
        x, y, _, _ = self.view_box
        draw.add_text(
            imgui.ImVec2(x + 80, y + 65),
            imgui.IM_COL32(255, 240, 150, 255),
            f"{s.operation.title()} | {constraint} | {s.text or 'mouse'}{' (invalid)' if not s.valid else ''}",
        )
        if s.constraint:
            pivot = self.transform_screen(s.pivot)[0]
            probes = self.transform_screen(s.pivot + s.basis().T) - pivot
            for axis in s.allowed():
                direction = _unit(probes[axis])
                draw.add_line(
                    imgui.ImVec2(*(pivot - 10000 * direction)),
                    imgui.ImVec2(*(pivot + 10000 * direction)),
                    imgui.IM_COL32(*AXIS_RGB[axis], 220),
                    3,
                )
        confirmed = (
            key(K.enter)
            or key(K.keypad_enter)
            or (imgui.is_mouse_released(0) if s.handle else imgui.is_mouse_clicked(0))
        )
        if confirmed:
            self.finish_transform()

    def gizmo_geometry(self, pivot, basis, operation):
        """Pixel dimensions and front-facing ring segments from DS Viewport*Gizmo."""
        center = self.transform_screen(pivot)[0]
        axes = basis / np.linalg.norm(basis, axis=0)
        probes = self.transform_screen(pivot + axes.T) - center
        directions = np.array([_unit(p) if np.linalg.norm(p) > 1 else np.zeros(2) for p in probes])
        planes, rings = {}, {}
        if operation == "move":
            for i in range(3):
                a, b = directions[(i + 1) % 3], directions[(i + 2) % 3]
                if abs(np.linalg.det(np.array([a, b]))) < 1e-8:
                    continue
                c = center + _unit(a + b) * 34
                planes[i] = np.array(
                    [c - a * 7 - b * 7, c + a * 7 - b * 7, c + a * 7 + b * 7, c - a * 7 + b * 7]
                )
        if operation == "rotate":
            right = self.view.frame.get_orientation().as_matrix()[:, 0]
            radius = 72 / max(
                np.linalg.norm(self.transform_screen(pivot + right)[0] - center), 1e-8
            )
            camera, _ = self.transform_ray(center)
            angles = np.linspace(0, 2 * np.pi, 65)
            for i in range(3):
                normal = axes[:, i]
                first = _unit(np.cross(normal, (0, 0, 1) if abs(normal[2]) < 0.9 else (0, 1, 0)))
                second = _unit(np.cross(normal, first))
                offsets = radius * (
                    np.cos(angles)[:, None] * first + np.sin(angles)[:, None] * second
                )
                visible = offsets @ (camera - pivot) >= 0
                points = self.transform_screen(pivot + offsets)
                rings[i] = (points, visible[:-1] & visible[1:])
        return center, directions, planes, rings

    def gizmo_hit(self, mouse, geometry, operation):
        center, directions, planes, rings = geometry
        radial = np.linalg.norm(mouse - center)
        if operation == "rotate":
            best = (10.0, None)
            for i, (points, visible) in rings.items():
                segments = np.stack((points[:-1][visible], points[1:][visible]), axis=1)
                for segment in segments:
                    distance = _polyline_distance(mouse, segment)
                    if distance < best[0]:
                        best = distance, (i, False)
            return (
                best[1]
                if best[1] is not None
                else (None, False)
                if abs(radial - 100) <= 7
                else None
            )
        if operation == "scale" and radial <= 12:
            return None, False
        if 20 <= radial <= 114:
            best = (16.0, None)
            for i, direction in enumerate(directions):
                along = (mouse - center) @ direction
                distance = np.linalg.norm(mouse - center - direction * along)
                if along > 0 and distance < best[0]:
                    best = distance, (i, False)
            if best[1] is not None:
                return best[1]
        for i, corners in planes.items():
            matrix = np.column_stack((corners[1] - corners[0], corners[3] - corners[0]))
            coords = np.linalg.solve(matrix, mouse - corners[0])
            if np.all((coords >= 0) & (coords <= 1)):
                return i, True
        return None

    def transform_gizmo(self, draw, hovered):
        if self.modal is not None:
            self.modal_input(draw)
            return True
        if self.tool not in ("move", "rotate", "scale"):
            return False
        _, points = self.transform_targets(self.tool)
        if not points:
            return False
        pivot = np.mean(points, axis=0)
        basis = self.transform_bases().get(self.transform_orientation, np.eye(3))
        geometry = self.gizmo_geometry(pivot, basis, self.tool)
        center, directions, planes, rings = geometry
        io = imgui.get_io()
        mouse = np.array([io.mouse_pos.x, io.mouse_pos.y])
        hit = self.gizmo_hit(mouse, geometry, self.tool) if hovered else None
        gold = imgui.IM_COL32(255, 200, 60, 240)
        white = imgui.IM_COL32(235, 235, 235, 255)
        for i, (points, visible) in rings.items():
            color = gold if hit == (i, False) else imgui.IM_COL32(*AXIS_RGB[i], 200)
            for a, b in zip(points[:-1][visible], points[1:][visible]):
                draw.add_line(imgui.ImVec2(*a), imgui.ImVec2(*b), color, 3)
        if self.tool == "rotate":
            draw.add_circle(
                imgui.ImVec2(*center), 100, gold if hit == (None, False) else white, 64, 2.5
            )
        else:
            for i, direction in enumerate(directions):
                if not np.any(direction):
                    continue
                color = (
                    gold
                    if self.tool == "scale" and hit == (i, False)
                    else imgui.IM_COL32(*AXIS_RGB[i], 200)
                )
                tip = center + direction * 100
                perpendicular = np.array([-direction[1], direction[0]])
                base = tip - direction * (9 if self.tool == "scale" else 16)
                draw.add_line(imgui.ImVec2(*center), imgui.ImVec2(*base), color, 3.5)
                if self.tool == "scale":
                    a, b = direction * 7, perpendicular * 7
                    corners = [tip - a - b, tip + a - b, tip + a + b, tip - a + b]
                    draw.add_quad_filled(*[imgui.ImVec2(*c) for c in corners], color)
                    draw.add_quad(
                        *[imgui.ImVec2(*c) for c in corners], imgui.IM_COL32(30, 30, 30, 220), 1
                    )
                else:
                    draw.add_triangle_filled(
                        imgui.ImVec2(*tip),
                        imgui.ImVec2(*(base + perpendicular * 6)),
                        imgui.ImVec2(*(base - perpendicular * 6)),
                        color,
                    )
            for i, corners in planes.items():
                color = gold if hit == (i, True) else imgui.IM_COL32(*AXIS_RGB[i], 200)
                draw.add_quad_filled(*[imgui.ImVec2(*c) for c in corners], color)
                draw.add_quad(
                    *[imgui.ImVec2(*c) for c in corners], imgui.IM_COL32(30, 30, 30, 220), 1.5
                )
        draw.add_circle_filled(
            imgui.ImVec2(*center),
            12 if self.tool == "scale" else 5,
            gold if self.tool == "scale" and hit == (None, False) else white,
        )
        if hit is not None and imgui.is_mouse_clicked(0):
            self.begin_transform(self.tool, mouse, hit[0], hit[1], handle=True)
        return hit is not None
