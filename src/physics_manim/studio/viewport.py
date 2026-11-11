"""The editor's 3D view: the same ``gl.Structure`` a film renders, drawn by a manimgl camera.

In the studio the camera draws into the GUI's own OpenGL context (:class:`SharedCamera`), and
the GUI shows the camera's texture directly, with no copy through the CPU. Tests use a plain
manimgl ``Camera`` with its standalone context. Picking follows manimgl's projection
(``shaders/inserts/emit_gl_Position.glsl``), so a click hits what is drawn under it.
"""

from __future__ import annotations

import contextlib
import time

import moderngl
import numpy as np
import OpenGL.GL as gl
from manimlib import Camera, Group, Line, Surface, ThreeDScene, VMobject
from manimlib.config import manim_config
from manimlib.constants import FRAME_HEIGHT, FRAME_WIDTH, RIGHT, UP
from scipy.spatial import ConvexHull, QhullError
from scipy.spatial.transform import Rotation, Slerp

from physics_manim.core.config import SceneConfig
from physics_manim.gl.orbitals import MeshSurface
from physics_manim.gl.structure import Structure, _cylinder, _polyhedron, _see_through, _sphere
from physics_manim.studio.selection import SelectionShells, shell

ORIENTATION = (-30, 70)  # manimgl ThreeDScene.default_frame_orientation, degrees
ZOOM_STEP = 0.9
TRANSITION = 0.2  # seconds a stepped camera move takes (Defect-Studio animates them too)
LOOK_FROM = {  # (axis, side) -> manimgl's (theta, phi) with the camera on that side
    (0, 1): (90, 90),
    (0, -1): (-90, 90),
    (1, 1): (180, 90),
    (1, -1): (0, 90),
    (2, 1): (0, 0),
    (2, -1): (0, 180),
}
LINE_PICK = 0.012  # how near a line bond a click counts as on it, in picture half-widths


class SharedCamera(Camera):
    """A manimgl camera drawing into the OpenGL context current at creation (the GUI's).

    :meth:`resize` makes it draw a picture of any shape: the film's frame (16:9) stays in the
    middle at the same scale, and the picture shows more around it, wider or taller."""

    in_window_context = True  # always current on the GUI thread; never entered or left

    def init_context(self) -> None:
        self.ctx = moderngl.create_context()
        self.ctx.enable(moderngl.PROGRAM_POINT_SIZE)
        self.ctx.enable(moderngl.BLEND)

    def init_fbo(self) -> None:
        """manimgl binds its own framebuffer at the end; the GUI's goes back."""
        window = gl.glGetIntegerv(gl.GL_FRAMEBUFFER_BINDING)
        super().init_fbo()
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, int(window))

    def resize(self, width: int, height: int) -> bool:
        """Draw ``width`` × ``height`` pixels (new framebuffers, the old ones released); True
        when the size changed."""
        size = (max(1, int(width)), max(1, int(height)))
        if size == tuple(self.default_pixel_shape):
            return False
        for fbo in {self.fbo_for_files, self.draw_fbo}:
            for attachment in (*fbo.color_attachments, fbo.depth_attachment):
                attachment.release()
            fbo.release()
        self.default_pixel_shape = size
        self.init_fbo()
        return True

    @property
    def extent(self) -> tuple[float, float]:
        """Scene units across and up the picture at frame scale 1 (the film: 16:9 of them)."""
        width, height = self.default_pixel_shape
        aspect = width / height
        if aspect >= FRAME_WIDTH / FRAME_HEIGHT:
            return FRAME_HEIGHT * aspect, FRAME_HEIGHT
        return FRAME_WIDTH, FRAME_WIDTH / aspect

    def refresh_uniforms(self) -> None:
        """manimgl projects onto the fixed 16:9 frame; this camera onto its own extent."""
        super().refresh_uniforms()
        frame = self.frame
        across, up = self.extent
        scale = frame.get_scale()
        self.uniforms["frame_rescale_factors"] = (
            2.0 / across,
            2.0 / up,
            scale / frame.get_focal_distance(),
        )
        self.uniforms["pixel_size"] = up * scale / self.default_pixel_shape[1]


def film_camera(**overrides) -> dict:
    """Camera settings of a film scene (manimgl's config, as ``ThreeDScene`` uses them):
    resolution, background, multisampling."""
    return {**manim_config.camera, "samples": ThreeDScene.samples, **overrides}


def as_in_3d_scene(mob) -> None:
    """What manimgl's ``ThreeDScene.add`` does to a mobject, so the view matches a film."""
    mob.apply_depth_test()
    if isinstance(mob, VMobject) and mob.has_stroke():
        mob.set_flat_stroke(False)


class Viewport:
    def __init__(self, camera: Camera):
        self.camera = camera
        self.projection = "orthographic"
        self.outline_width = 3.0
        self.frame = camera.frame
        self.structure: Structure | None = None
        self.hulls: dict[int, tuple] = {}  # id of a drawn body -> (body, its convex hull)
        self.drawn = None  # what the last picture showed: structure, camera, picture size
        self.revision = 0  # counts the pictures drawn: hover results keyed by it stay valid
        self.transition = None  # (from, to, start time) of a stepped camera move
        self.periodic_bonds = True  # editor view state, independent of the saved config
        self.orbital_preview: set[str] = set()  # orbitals drawn coarse while a slider drags
        self.periodic_images = False  # image atoms on the far faces (view state, not saved)
        self.shown_config: SceneConfig | None = None  # what the structure was built from
        self.shown_start = None  # (start, periodic_bonds, periodic_images) of that build
        self.origin = None  # fixed source origin: moving a molecule must not recenter the scene
        self.selection_outlines: dict[tuple, Group] = {}
        self.selection_shells = SelectionShells()
        self.outline_sources = {}

    @property
    def extent(self) -> tuple[float, float]:
        return getattr(self.camera, "extent", (FRAME_WIDTH, FRAME_HEIGHT))

    def show(self, config: SceneConfig, start: bool = False) -> None:
        """Rebuild the drawn structure from ``config`` (the camera stays where it is);
        ``start=True`` shows the hide volumes where their animations start. Parts whose inputs
        did not change are taken over from the previous structure. When only orbitals (or
        their styles) changed, only they are rebuilt."""
        shown = self.shown_config
        if shown is None or (shown.source, shown.supercell) != (config.source, config.supercell):
            self.origin = config.base().centre()
        if (
            self.structure is not None
            and shown is not None
            and (start, self.periodic_bonds, self.periodic_images) == self.shown_start
            and _orbitals_only(shown, config)
        ):
            self.structure.orbital_preview = set(self.orbital_preview)
            self.structure.update_orbitals(config)
            self.shown_config = config
            return
        self.shown_config = config
        self.shown_start = (start, self.periodic_bonds, self.periodic_images)
        # depth_test=True: what ThreeDScene.add does (as_in_3d_scene), given to new parts only
        self.structure = Structure.from_config(
            config,
            start=start,
            origin=self.origin,
            frame=self.frame,
            reuse=self.structure,
            depth_test=True,
            periodic_bonds=self.periodic_bonds,
            orbital_preview=self.orbital_preview,
            detached_orbitals=True,
            measurements=(),  # ImGui draws the editor's pins over the complete view.
            periodic_images=self.periodic_images,
        )
        drawn = {id(m) for m in self.structure.get_family()}
        self.hulls = {k: v for k, v in self.hulls.items() if k in drawn}  # let old parts go

    def home(self) -> None:
        """Default orientation, centred on the drawn sites and zoomed to fit them (all sites
        when none is drawn)."""
        self.transition = None
        self.frame.to_default_state()
        self.frame.reorient(*ORIENTATION)
        structure = self.structure
        if structure is not None and structure.atoms:
            drawn = [i for i, m in structure.atoms.items() if m.has_points() or m.submobjects]
            points = np.array([structure.site_point(i) for i in drawn or structure.atoms])
            centre = (points.min(axis=0) + points.max(axis=0)) / 2
            reach = float(np.linalg.norm(points - centre, axis=1).max())
            self.frame.move_to(centre)
            self.frame.set_height(max(2.0, 2.8 * reach))

    def set_selection(self, sites=(), bonds=(), orbitals=()) -> None:
        """Cache editor shells on selection/geometry changes, outside the film Structure."""
        structure = self.structure
        if structure is None:
            return
        wanted = [(("site", i), m) for i, m in structure.atoms.items() if i in sites]
        wanted += [
            (("image", i, shift), m) for (i, shift), m in structure.images.items() if i in sites
        ]
        wanted += [(("bond", k), m) for k, m in structure.bonds.items() if k in bonds]
        wanted += [(("orbital", k), m) for k, m in structure.orbitals.items() if k in orbitals]
        outlines, sources = {}, {}
        for key, mob in wanted:
            body = getattr(mob, "body", mob)
            token = tuple((id(m), id(m.data)) for m in body.get_family())
            sources[key] = token
            if self.outline_sources.get(key) == token:
                outlines[key] = self.selection_outlines[key]
                continue
            surfaces = [m for m in body.get_family() if isinstance(m, Surface) and m.has_points()]
            # Wireframe sites still need a solid silhouette; bonds collect both kinds below.
            if (
                not surfaces
                and (body.has_points() or body.submobjects)
                and key[0] in ("site", "image")
            ):
                style = structure.sheet.site(structure.model.site(key[1]))
                radius = style.radius * structure.scale_factor
                solid = (
                    _sphere(radius, body.get_center(), "#FFFFFF")
                    if style.shape == "sphere"
                    else _polyhedron(style.shape, radius, "#FFFFFF").move_to(body.get_center())
                )
                surfaces = [
                    m for m in solid.get_family() if isinstance(m, Surface) and m.has_points()
                ]
            if key[0] == "bond":
                from physics_manim.gl.structure import LINE_WIDTH_PER_UNIT

                for line in body.get_family():
                    if isinstance(line, Line) and hasattr(line, "ends"):
                        radius = line.get_stroke_width() / (2 * LINE_WIDTH_PER_UNIT)
                        hull = _cylinder(*line.ends, radius)
                        if not line.get_scale_stroke_with_zoom():
                            hull.selection_stroke_radius = radius
                        surfaces.append(hull)
            centre = body.get_center() if key[0] in ("site", "image") else None
            outlines[key] = Group(*(shell(m, centre) for m in surfaces))
        if sources != self.outline_sources:
            self.selection_outlines, self.outline_sources = outlines, sources
            self.selection_shells.set_submobjects(list(outlines.values()))

    def render(self, *, editor_marks: bool = True) -> int:
        """Draw the structure, unless nothing changed since the last picture; returns the
        OpenGL name of the texture holding the picture (bottom row first, as OpenGL stores
        it)."""
        self.advance()
        camera, structure = self.camera, self.structure
        orbitals = [] if structure is None else list(structure.orbitals.values())
        if structure is not None:
            structure.update(0)
            for orbital in orbitals:
                orbital.update(0)
        frame = self.frame
        state = (
            structure,
            frame.get_points().tobytes(),
            frame.uniforms["orientation"].tobytes(),
            float(frame.uniforms["fovy"]),
            tuple(camera.default_pixel_shape),
            camera.light_source.get_location().tobytes(),
            tuple(camera.background_rgba),
            self.projection,
            self.outline_width,
        )
        state += (
            tuple(map(id, orbitals)),
            tuple(self.selection_shells.submobjects) if editor_marks else (),
        )
        changed = structure is not None and (
            structure._data_has_changed or any(m._data_has_changed for m in orbitals)
        )
        if changed or state != self.drawn:
            with self._drawing():
                if structure is not None:
                    if changed:
                        self.selection_shells.note_changed_data()
                    marks = [self.selection_shells] if editor_marks else []
                    for root in (*marks, structure, *orbitals):
                        for mob in root.get_family():
                            if not getattr(mob, "studio_projection_shader", False):
                                # replace_shader_code recurses and invalidates reused children's shaders.
                                mob.shader_code_replacements = dict(mob.shader_code_replacements)
                                mob.shader_code_replacements.update(
                                    {
                                        "uniform float is_fixed_in_frame;": "uniform float studio_orthographic;\nuniform float is_fixed_in_frame;",
                                        r"result.w = 1.0 - result.z;": "result.w = mix(1.0 - result.z, 1.0, studio_orthographic);",
                                    }
                                )
                                mob.shader_wrapper = None
                                mob.studio_projection_shader = True
                            mob.uniforms["studio_orthographic"] = float(
                                self.projection == "orthographic"
                            )
                            mob.uniforms["outline_width"] = self.outline_width
                    # Populate depth first: a later body behind the selection must not erase its rim.
                    opaque = [m for m in orbitals if not _see_through(m)]
                    translucent = [m for m in orbitals if _see_through(m)]
                    camera.capture(structure, *opaque, *marks, *translucent)
                else:
                    camera.clear()
                camera.blit(camera.fbo, camera.draw_fbo)
            self.drawn = state
            self.revision += 1
        return camera.draw_fbo.color_attachments[0].glo

    def image(self, size: tuple[int, int] | None = None) -> np.ndarray:
        """The current picture as an RGBA array, top row first; with ``size`` (pixels) drawn at
        that size first (the film's resolution gives the film's frame), the camera's own size
        back after."""
        resize = getattr(self.camera, "resize", None)
        before = tuple(self.camera.default_pixel_shape)
        if size is not None and resize is not None:
            resize(*size)
        try:
            self.render(editor_marks=False)
            with self._drawing():
                return np.asarray(self.camera.get_image())
        finally:
            if size is not None and resize is not None:
                resize(*before)

    @contextlib.contextmanager
    def _drawing(self):
        """This camera's GL context, with the framebuffers and viewport bound before bound
        again after: manimgl's capture, blit and read leave their own bound, and a GUI sharing
        the context would then draw into the camera's texture. The GUI's context is current
        already (entering it is not needed); a standalone one is entered and left."""
        shared = getattr(self.camera, "in_window_context", False)
        with contextlib.nullcontext() if shared else self.camera.ctx:
            bound = (
                gl.glGetIntegerv(gl.GL_DRAW_FRAMEBUFFER_BINDING),
                gl.glGetIntegerv(gl.GL_READ_FRAMEBUFFER_BINDING),
                gl.glGetIntegerv(gl.GL_VIEWPORT),
            )
            try:
                yield
            finally:
                gl.glBindFramebuffer(gl.GL_DRAW_FRAMEBUFFER, int(bound[0]))
                gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, int(bound[1]))
                gl.glViewport(*(int(v) for v in bound[2]))

    # --- projection and picking ---------------------------------------------------------------

    def project_all(self, points) -> np.ndarray:
        """Rows ``(x, y, depth, scale)`` for scene points (rows of ``points``): x and y in
        [-1, 1] across the picture (y up), depth larger nearer the camera, ``scale`` turning a
        scene length at that point into the same units as x."""
        points = np.asarray(points, dtype=float).reshape(-1, 3)
        frame = self.frame
        view = frame.get_view_matrix()
        v = points @ view[:3, :3].T + view[:3, 3]
        scale = frame.get_scale()
        w = (
            np.ones(len(v))
            if self.projection == "orthographic"
            else 1.0 - v[:, 2] * scale / frame.get_focal_distance()
        )
        across, up = self.extent
        sx = 2.0 / across / w
        return np.column_stack([v[:, 0] * sx, v[:, 1] * 2.0 / up / w, v[:, 2], sx / scale])

    def project(self, point) -> tuple[float, float, float, float]:
        """:meth:`project_all` of one point."""
        return tuple(float(v) for v in self.project_all(point)[0])

    def ray(self, x: float, y: float) -> tuple[np.ndarray, np.ndarray]:
        """Camera origin and scene ray through a projected picture point."""
        across, up = self.extent
        origin = self.frame.get_implied_camera_location()
        point = self.frame.from_fixed_frame_point((x * across / 2, y * up / 2, 0))
        if self.projection == "orthographic":
            direction = self.frame.get_center() - origin
            return point - direction, direction
        return origin, point - origin

    def pick(self, x: float, y: float) -> int | None:
        """ID of the drawn site under the picture point ``(x, y)`` (as in :meth:`project`),
        the nearest to the camera when several overlap; None for empty space."""
        hit = self.hit(x, y, bonds=False)
        return None if hit is None else hit[1]

    def hit(
        self,
        x: float,
        y: float,
        bonds: bool = True,
        *,
        atoms: bool = True,
        orbitals: bool = False,
    ) -> tuple | None:
        """``("site", id, shift)``, ``("bond", key)`` or ``("orbital", id)`` nearest the
        camera under the picture point ``(x, y)``; None for empty space.

        Orbitals are hit on their drawn triangles (Defect-Studio's ray against the cached
        isosurface), so a node or a gap between lobes is a miss.

        The ray from the camera through the point is clipped against the convex hull of each
        drawn body (sphere, polyhedron, bond cylinder or dot; a wireframe counts as filled), so
        a click beside a cube's corner misses it and a click in a dashed bond's gap misses the
        bond. A bond drawn as a line is hit within a few pixels of it."""
        if self.structure is None:
            return None
        structure = self.structure
        across, up = self.extent
        origin, ray = self.ray(x, y)
        candidates = []  # (key, bodies) near the point on the picture
        sites = [
            (site_id, getattr(mob, "body", mob))
            for site_id, mob in structure.atoms.items()
            if atoms and (mob.has_points() or mob.submobjects)  # hidden sites are empty groups
        ]
        if sites:
            model, sheet = structure.model, structure.sheet
            near = self.project_all([structure.site_point(i) for i, _ in sites])
            radius = np.array([sheet.site(model.site(i)).radius for i, _ in sites])
            reach = radius * structure.scale_factor * near[:, 3]  # circumradius on the picture
            gap = np.hypot(x - near[:, 0], (y - near[:, 1]) * up / across)
            candidates += [
                (("site", i, (0, 0, 0)), [body])
                for (i, body), ok in zip(sites, gap <= 1.05 * reach)
                if ok
            ]
        images = [
            (key, getattr(mob, "body", mob))
            for key, mob in structure.images.items()
            if atoms and (mob.has_points() or mob.submobjects)
        ]
        if images:  # an image is hit as its site, with the lattice shift it was drawn at
            model, sheet = structure.model, structure.sheet
            cell = np.array(model.cell, dtype=float)
            points = [
                structure.point(np.add(model.site(i).position, np.dot(shift, cell)))
                for (i, shift), _ in images
            ]
            near = self.project_all(points)
            radius = np.array([sheet.site(model.site(i)).radius for (i, _), _ in images])
            reach = radius * structure.scale_factor * near[:, 3]
            gap = np.hypot(x - near[:, 0], (y - near[:, 1]) * up / across)
            candidates += [
                (("site", i, shift), [body])
                for ((i, shift), body), ok in zip(images, gap <= 1.05 * reach)
                if ok
            ]
        spans = _bond_spans(structure) if bonds else None
        if spans is not None:  # bonds near the point on the picture, all at once
            keys, pieces, ends, widest = spans
            projected = self.project_all(ends.reshape(-1, 3)).reshape(-1, 2, 4)
            squash = np.array([1.0, up / across])
            a, b = projected[:, 0, :2] * squash, projected[:, 1, :2] * squash
            p = np.array([x, y]) * squash
            ab = b - a
            t = np.clip(((p - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-12), 0, 1)
            gap = np.linalg.norm(p - (a + t[:, None] * ab), axis=1)
            reach = widest * projected[:, :, 3].max(axis=1) + LINE_PICK
            for i in np.flatnonzero(gap <= 1.5 * reach):
                candidates.append((("bond", keys[i]), pieces[i]))
        best = None
        for key, bodies in candidates:
            for body in bodies:
                if isinstance(body, Line):
                    enter = self._near_line(x, y, body, origin, ray)
                else:
                    enter = self._enter(body, origin, ray)
                if enter is not None and (best is None or enter < best[0]):
                    best = (enter, key)
        if orbitals:
            for key, mob in structure.orbitals.items():
                for part in mob.get_family():
                    if not (isinstance(part, MeshSurface) and part.has_points()):
                        continue
                    enter = _ray_mesh(part, origin, ray)
                    if enter is not None and (best is None or enter < best[0]):
                        best = (enter, ("orbital", key))
        return None if best is None else best[1]

    def _near_line(self, x, y, line, origin, ray) -> float | None:
        """Where the ray passes a line bond's piece within a few pixels of it: the ray
        parameter ``t`` of the line's point nearest the ray (as :meth:`_enter` gives for a
        body), or None."""
        start, end = (np.asarray(p, dtype=float) for p in line.ends)
        projected = self.project_all(np.array([start, end]))
        if _segment_distance(np.array([x, y]), *projected[:, :2], self.extent) > LINE_PICK:
            return None
        along = end - start  # closest points of the ray and the segment
        a, b, c = ray @ ray, ray @ along, along @ along
        d, e = ray @ (origin - start), along @ (origin - start)
        s = np.clip((a * e - b * d) / max(a * c - b * b, 1e-12), 0.0, 1.0)
        point = start + s * along
        return float((point - origin) @ ray / a)

    def _enter(self, body, origin, ray) -> float | None:
        """Where the ray ``origin + t * ray`` enters the body's convex hull (``t``), or None."""
        cached = self.hulls.get(id(body))
        if cached is None or cached[0] is not body:
            try:
                cached = (body, ConvexHull(body.get_all_points()).equations)
            except QhullError:  # flat or degenerate: no volume to hit
                cached = (body, None)
            self.hulls[id(body)] = cached
        planes = cached[1]
        if planes is None:
            return None
        # inside: normal . p + offset <= 0 for every face
        towards = planes[:, :3] @ ray
        room = -(planes[:, :3] @ origin + planes[:, 3])
        level = np.abs(towards) < 1e-12
        if np.any(level & (room < 0)):  # parallel to a face and outside it
            return None
        with np.errstate(divide="ignore", invalid="ignore"):
            ratio = room / towards
        enter = ratio[(towards < 0) & ~level].max(initial=0.0)
        leave = ratio[(towards > 0) & ~level].min(initial=np.inf)
        return enter if enter <= leave else None

    # --- navigation (Defect-Studio: middle drag orbits, shift + middle pans, wheel zooms) -----

    def orbit(self, dx: float, dy: float) -> None:
        """Turn the view by a drag of ``(dx, dy)`` picture widths/heights (y down): about the
        screen's own axes, as Defect-Studio's camera orbits (the scene follows the mouse)."""
        self.stop()
        turn(self.frame, -180.0 * dx, 90.0 * dy)

    def pan(self, dx: float, dy: float) -> None:
        """Move the view so the scene follows a drag of ``(dx, dy)`` (y down)."""
        self.stop()
        across, up = self.extent
        fixed = dx * across * RIGHT - dy * up * UP
        self.frame.shift(-self.frame.from_fixed_frame_point(fixed, relative=True))

    def zoom(self, steps: float) -> None:
        self.stop()
        self.frame.scale(ZOOM_STEP**steps)

    def look_along(self, axis: int, sign: int) -> None:
        """Put the camera on the ``sign`` side of world axis ``axis`` (0, 1, 2 = x, y, z),
        looking back at the centre (z up in side views, y up from above or below)."""
        self.settle()
        self.frame.reorient(*LOOK_FROM[axis, sign])

    # --- stepped moves with a short transition (Defect-Studio's view toolbar and keys) -----

    @property
    def moving(self) -> bool:
        return self.transition is not None

    def _state(self) -> tuple:
        frame = self.frame
        return frame.get_orientation(), frame.get_center().copy(), frame.get_height()

    def _set_state(self, state) -> None:
        rotation, centre, height = state
        self.frame.set_orientation(rotation)
        self.frame.set_height(height)
        self.frame.move_to(centre)

    def stop(self) -> None:
        """Stop a running transition where it is now (the mouse takes over)."""
        self.transition = None

    def settle(self) -> None:
        """End a running transition where it was going (before a direct move)."""
        if self.transition is not None:
            self._set_state(self.transition[1])
            self.transition = None

    def go(self, move, animate: bool = True) -> None:
        """Apply ``move(frame)`` (any change of the camera frame) to where the view is going,
        then glide there in :data:`TRANSITION` seconds (at once with ``animate=False``)."""
        now = self._state()
        if self.transition is not None:
            self._set_state(self.transition[1])
        move(self.frame)
        end = self._state()
        self._set_state(now)
        self.transition = (now, end, time.perf_counter())
        if not animate:
            self.settle()

    def advance(self) -> None:
        """Move a running transition to the present moment (called before each picture)."""
        if self.transition is None:
            return
        (r0, c0, h0), (r1, c1, h1), t0 = self.transition
        t = min(1.0, (time.perf_counter() - t0) / TRANSITION)
        s = t * t * (3 - 2 * t)
        turn = Slerp([0.0, 1.0], Rotation.concatenate([r0, r1]))([s])[0]
        self._set_state((turn, c0 + (c1 - c0) * s, h0 + (h1 - h0) * s))
        if t >= 1.0:
            self.transition = None

    def look_toward(self, direction, up=(0.0, 0.0, 1.0), animate: bool = True) -> None:
        """Defect-Studio's align-to-axis (``SetAlignToAxis``): the camera looks along
        ``direction`` at the centre (it stands on the minus side); screen up is ``up`` made
        perpendicular to the view, or, with ``up`` along the view, Defect-Studio's fallback
        (out × y) × out."""
        forward = np.asarray(direction, dtype=float)
        forward = forward / np.linalg.norm(forward)
        top = np.asarray(up, dtype=float) - np.dot(up, forward) * forward
        if np.dot(top, top) <= 1e-8:
            right = np.cross(forward, (0.0, 0.0, 1.0))
            if np.dot(right, right) <= 1e-8:
                right = np.cross(forward, (0.0, 1.0, 0.0))
            top = np.cross(right / np.linalg.norm(right), forward)
        top = top / np.linalg.norm(top)
        out = -forward  # from the centre to the camera
        rotation = Rotation.from_matrix(np.column_stack([np.cross(top, out), top, out]))
        self.go(lambda frame: frame.set_orientation(rotation), animate)

    def orbit_by(self, right_degrees: float = 0.0, up_degrees: float = 0.0) -> None:
        """Orbit by angles about the screen's axes (Defect-Studio's arrow keys): positive
        ``right_degrees`` moves the camera to the right, positive ``up_degrees`` up."""
        self.go(lambda frame: turn(frame, right_degrees, up_degrees))

    def roll_by(self, degrees: float) -> None:
        """Turn the camera about its line of sight (Defect-Studio's Q/E): positive degrees
        about the forward direction, as DS's ``Roll`` (screen up leans toward screen right)."""
        self.go(lambda frame: turn(frame, roll_degrees=degrees))

    def pan_by(self, dx: float, dy: float) -> None:
        """Stepped :meth:`pan` (fractions of the picture, y down) with a transition."""
        across, up = self.extent
        fixed = dx * across * RIGHT - dy * up * UP
        self.go(lambda frame: frame.shift(-frame.from_fixed_frame_point(fixed, relative=True)))

    def zoom_by(self, steps: float) -> None:
        """A zoom step, at once (Defect-Studio's zoom ends a transition and jumps)."""
        self.settle()
        self.frame.scale(ZOOM_STEP**steps)

    def frame_points(self, points, animate: bool = True) -> None:
        """Centre on scene ``points`` and fit them, as :meth:`home` does (Defect-Studio's
        focus on the selection)."""
        points = np.asarray(points, dtype=float).reshape(-1, 3)
        centre = (points.min(axis=0) + points.max(axis=0)) / 2
        reach = float(np.linalg.norm(points - centre, axis=1).max())

        def fit(frame):
            frame.set_height(max(2.0, 2.8 * reach))
            frame.move_to(centre)

        self.go(fit, animate)


def turn(frame, right_degrees: float = 0.0, up_degrees: float = 0.0, roll_degrees=0.0):
    """Orbit the camera ``frame`` about its centre, relative to the screen (Defect-Studio's
    ``RendererViewCamera::Orbit`` and ``Roll``, without its pitch limit): right about the screen's
    vertical, then up about its horizontal, then a roll about the line of sight looking forward
    (into the screen), the sense of Defect-Studio's Q."""
    matrix = frame.get_orientation().as_matrix()  # columns: screen right, up, out in the scene
    for axis, degrees in ((1, right_degrees), (0, -up_degrees), (2, -roll_degrees)):
        if degrees:
            step = Rotation.from_rotvec(np.radians(degrees) * matrix[:, axis])
            matrix = step.as_matrix() @ matrix
    frame.set_orientation(Rotation.from_matrix(matrix))


def _bond_spans(structure: Structure):
    """Drawn bonds of a structure for picking: keys, their pieces, each bond's first and last
    point (scene) and its widest piece's radius; worked out once per structure (an editor
    makes a new structure for every change)."""
    cached = structure.__dict__.get("bond_spans")
    if cached is None:
        keys, pieces, ends, widest = [], [], [], []
        for key, mob in structure.bonds.items():
            drawn = [p for p in mob.submobjects if hasattr(p, "span")]
            if not drawn:
                continue
            points = [p.ends[i] for p in drawn if hasattr(p, "ends") for i in (0, 1)]
            points = points or [p.get_center() for p in drawn]  # dots only
            keys.append(key)
            pieces.append(drawn)
            ends.append((points[0], points[-1]))
            widest.append(max(getattr(p, "radius", 0.0) for p in drawn))
        cached = (
            (keys, pieces, np.array(ends).reshape(-1, 2, 3), np.array(widest)) if keys else None
        )
        structure.bond_spans = cached
    return cached


def _segment_distance(p, a, b, extent) -> float:
    """Distance from ``p`` to the segment ``a``–``b`` in picture coordinates, measured in
    half-widths (y rescaled so a distance looks the same either way)."""
    squash = np.array([1.0, extent[1] / extent[0]])
    p, a, b = p * squash, a * squash, b * squash
    ab = b - a
    t = np.clip((p - a) @ ab / (ab @ ab), 0, 1) if ab @ ab > 0 else 0.0
    return float(np.linalg.norm(p - (a + t * ab)))


def _ray_mesh(surface, origin, ray) -> float | None:
    """The ray parameter ``t`` (point = origin + t * ray) where the ray first meets one of
    the surface's triangles, or None: a bounding-box test, then Moller-Trumbore on every
    triangle at once."""
    points = surface.get_points()
    low, high = points.min(axis=0), points.max(axis=0)
    with np.errstate(divide="ignore", invalid="ignore"):
        ends = np.stack([(low - origin) / ray, (high - origin) / ray])
    flat = ray == 0  # parallel to a pair of faces: inside the slab or never
    if np.any(flat & ((origin < low) | (origin > high))):
        return None
    near = ends.min(axis=0)[~flat].max(initial=-np.inf)
    far = ends.max(axis=0)[~flat].min(initial=np.inf)
    if near > far or far < 0:
        return None
    a, b, c = (points[surface.triangle_indices.reshape(-1, 3)[:, k]] for k in range(3))
    e1, e2 = b - a, c - a
    p = np.cross(ray, e2)
    det = np.einsum("ij,ij->i", e1, p)
    ok = np.abs(det) > 1e-14
    inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
    offset = origin - a
    u = np.einsum("ij,ij->i", offset, p) * inv
    q = np.cross(offset, e1)
    v = (q @ ray) * inv
    t = np.einsum("ij,ij->i", e2, q) * inv
    hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0)
    return float(t[hit].min()) if hit.any() else None


def _orbitals_only(old: SceneConfig, new: SceneConfig) -> bool:
    """``new`` is ``old`` with other orbital records or orbital styles (or no change)."""
    from dataclasses import replace

    if old.orbitals == new.orbitals and old.style.orbitals == new.style.orbitals:
        return old == new
    return (
        replace(old, orbitals=new.orbitals, style=replace(old.style, orbitals=new.style.orbitals))
        == new
    )
