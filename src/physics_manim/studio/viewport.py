"""The editor's 3D view: the same ``gl.Structure`` a film renders, drawn by a manimgl camera.

In the studio the camera draws into the GUI's own OpenGL context (:class:`SharedCamera`), and
the GUI shows the camera's texture directly, with no copy through the CPU. Tests use a plain
manimgl ``Camera`` with its standalone context. Picking follows manimgl's projection
(``shaders/inserts/emit_gl_Position.glsl``), so a click hits what is drawn under it.
"""

from __future__ import annotations

import contextlib

import moderngl
import numpy as np
import OpenGL.GL as gl
from manimlib import Camera, ThreeDScene, VMobject
from manimlib.config import manim_config
from manimlib.constants import FRAME_HEIGHT, FRAME_WIDTH, RIGHT, UP
from scipy.spatial import ConvexHull, QhullError

from physics_manim.core.config import SceneConfig
from physics_manim.gl.structure import Structure

ORIENTATION = (-30, 70)  # manimgl ThreeDScene.default_frame_orientation, degrees
ZOOM_STEP = 0.9


class SharedCamera(Camera):
    """A manimgl camera drawing into the OpenGL context current at creation (the GUI's)."""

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
        self.frame = camera.frame
        self.structure: Structure | None = None
        self.hulls: dict[int, tuple] = {}  # site ID -> (drawn body, its convex hull)

    def show(self, config: SceneConfig, start: bool = False) -> None:
        """Rebuild the drawn structure from ``config`` (the camera stays where it is);
        ``start=True`` shows the hide volumes where their animations start."""
        # ponytail: a full rebuild per edit; diff by site ID (Structure.replace_model) if large
        # supercells make editing slow
        self.structure = Structure.from_config(config, start=start, frame=self.frame)
        as_in_3d_scene(self.structure)

    def home(self) -> None:
        """Default orientation, zoomed to fit the structure."""
        self.frame.to_default_state()
        self.frame.reorient(*ORIENTATION)
        if self.structure is not None:
            reach = max(
                (
                    np.linalg.norm(self.structure.site_point(s.id))
                    for s in self.structure.model.sites
                ),
                default=1.0,
            )
            self.frame.set_height(max(2.0, 2.8 * reach))

    def render(self) -> int:
        """Draw the structure; returns the OpenGL name of the texture holding the picture
        (bottom row first, as OpenGL stores it)."""
        camera = self.camera
        with self._drawing():
            if self.structure is not None:
                self.structure.update(0)
                camera.capture(self.structure)
            else:
                camera.clear()
            camera.blit(camera.fbo, camera.draw_fbo)
        return camera.draw_fbo.color_attachments[0].glo

    def image(self) -> np.ndarray:
        """A fresh render as an RGBA array, top row first."""
        self.render()
        with self._drawing():
            return np.asarray(self.camera.get_image())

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

    def project(self, point) -> tuple[float, float, float, float]:
        """``(x, y, depth, scale)`` of a scene point: x and y in [-1, 1] across the picture
        (y up), depth larger nearer the camera, ``scale`` turning a scene length at that point
        into the same units as x."""
        frame = self.frame
        v = frame.to_fixed_frame_point(point)
        w = 1.0 - v[2] * frame.get_scale() / frame.get_focal_distance()
        sx = 2.0 / FRAME_WIDTH / w
        return v[0] * sx, v[1] * 2.0 / FRAME_HEIGHT / w, v[2], sx / frame.get_scale()

    def pick(self, x: float, y: float) -> int | None:
        """ID of the drawn site under the picture point ``(x, y)`` (as in :meth:`project`),
        the nearest to the camera when several overlap; None for empty space.

        The ray from the camera through the point is clipped against the convex hull of each
        site's drawn body (sphere or polyhedron; a wireframe counts as filled), so a click
        beside a cube's corner misses it."""
        if self.structure is None:
            return None
        aspect = FRAME_WIDTH / FRAME_HEIGHT
        frame = self.frame
        origin = frame.get_implied_camera_location()
        ray = frame.from_fixed_frame_point((x * FRAME_WIDTH / 2, y * FRAME_HEIGHT / 2, 0)) - origin
        best = None
        for site in self.structure.model.sites:
            mob = self.structure.atom(site.id)
            body = getattr(mob, "body", mob)
            if not body.get_all_points().size:  # hidden: an empty group
                continue
            style = self.structure.sheet.site(site)
            px, py, _, scale = self.project(self.structure.site_point(site.id))
            reach = style.radius * self.structure.scale_factor * scale  # circumradius
            if np.hypot(x - px, (y - py) / aspect) > 1.05 * reach:
                continue
            hit = self._enter(site.id, body, origin, ray)
            if hit is not None and (best is None or hit < best[0]):
                best = (hit, site.id)
        return None if best is None else best[1]

    def _enter(self, site_id: int, body, origin, ray) -> float | None:
        """Where the ray ``origin + t * ray`` enters the body's convex hull (``t``), or None."""
        cached = self.hulls.get(site_id)
        if cached is None or cached[0] is not body:
            try:
                cached = (body, ConvexHull(body.get_all_points()).equations)
            except QhullError:  # flat or degenerate: no volume to hit
                cached = (body, None)
            self.hulls[site_id] = cached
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
        """Turn the view by a drag of ``(dx, dy)`` picture widths/heights (y down)."""
        self.frame.increment_theta(-dx * np.pi)
        self.frame.increment_phi(-dy * np.pi / 2)

    def pan(self, dx: float, dy: float) -> None:
        """Move the view so the scene follows a drag of ``(dx, dy)`` (y down)."""
        fixed = dx * FRAME_WIDTH * RIGHT - dy * FRAME_HEIGHT * UP
        self.frame.shift(-self.frame.from_fixed_frame_point(fixed, relative=True))

    def zoom(self, steps: float) -> None:
        self.frame.scale(ZOOM_STEP**steps)
