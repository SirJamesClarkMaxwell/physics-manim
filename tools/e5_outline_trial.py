"""Render the E5 inverted-hull trial: uv run python tools/e5_outline_trial.py."""

from pathlib import Path

import numpy as np
import OpenGL.GL as gl
from manimlib import Camera, Cylinder, Group, Sphere, Surface

from physics_manim.core.quantum_chem import AtomicOrbital, Grid, Orbital
from physics_manim.gl.orbitals import OrbitalSurface, merged_lobes
from physics_manim.studio.selection import shell


class Shells(Group):
    def render(self, ctx, camera_uniforms):
        fbo = ctx.fbo
        before = fbo.depth_mask
        try:
            fbo.depth_mask = False
            assert not gl.glGetBooleanv(gl.GL_DEPTH_WRITEMASK)
            super().render(ctx, camera_uniforms)
            assert not gl.glGetBooleanv(gl.GL_DEPTH_WRITEMASK)
        finally:
            fbo.depth_mask = before
        assert bool(gl.glGetBooleanv(gl.GL_DEPTH_WRITEMASK)) == before


def main():
    reports = Path("reports")
    reports.mkdir(exist_ok=True)
    camera = Camera(resolution=(1200, 675), samples=4)
    atom = Sphere(radius=0.7, color="#55AA88").shift((-3, 0, 0))
    bond = Cylinder(radius=0.17, height=1.5, axis=(1, 0.4, 0), color="#AAAAAA")
    centre = (3, 0, 0)
    orbital = OrbitalSurface(
        Orbital(((AtomicOrbital(centre, 2, 1, 1), 1.0),)),
        Grid.around([centre], 3, 0.09),
        0.08,
        opacity=0.75,
        scale=0.4,
        origin=centre,
    )
    orbital.shift(centre)
    orbital = merged_lobes(orbital.positive, orbital.negative, opacity=0.75)
    orbital.sort_faces_back_to_front((0, 0, 1))
    bodies = Group(atom, bond, orbital)
    surfaces = [m for m in bodies.get_family() if isinstance(m, Surface) and m.has_points()]
    for surface in surfaces:
        p = surface.get_points()[surface.triangle_indices.reshape(-1, 3)]
        faces = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        normals = surface.get_unit_normals()[surface.triangle_indices.reshape(-1, 3)].mean(1)
        dots = (faces * normals).sum(1)
        assert np.mean(dots[dots != 0] > 0) > 0.99, type(surface).__name__
    outlines = Shells(*(shell(m) for m in surfaces))
    occluder = Sphere(radius=0.27, color="#8844AA").shift((3, 0.35, 1.3))
    for zoom in (1.0, 0.65):
        camera.frame.set_height(8 * zoom)
        camera.capture(outlines, bodies, occluder)
        camera.get_image().save(reports / f"F6e-E5-trial-{zoom:g}.png")
        # Width on the centre scanline of the isolated sphere, in actual pixels.
        image = np.asarray(camera.get_image())
        gold = np.all(
            np.abs(image[:, :, :3].astype(float) - np.array([0.91, 0.52, 0.02]) * 255) < 5, axis=2
        )
        row = gold[image.shape[0] // 2]
        indices = np.flatnonzero(row[: image.shape[1] // 2 - 100])
        runs = np.split(indices, np.flatnonzero(np.diff(indices) > 1) + 1)
        widths = [len(run) for run in runs if len(run)]
        print(f"zoom {zoom:g}: gold scanline widths {widths}; depth writes restored")
        assert len(widths) == 2 and all(1 <= width <= 3 for width in widths), widths
        camera.capture(bodies, occluder)
        baseline = np.asarray(camera.get_image())
        y = image.shape[0] // 2
        rgb = np.array([0.91, 0.52, 0.02]) * 255
        coverage = ((image[y, :500, :3].astype(float) - baseline[y, :500, :3]) @ rgb) / (rgb @ rgb)
        body_pixels = np.flatnonzero(baseline[y, :500, :3].max(axis=1))
        middle = int(np.mean(body_pixels))
        measured = [coverage[:middle].sum(), coverage[middle:].sum()]
        print(f"  MSAA coverage widths: {measured[0]:.2f}, {measured[1]:.2f} px")
        assert all(1.5 <= width <= 2.5 for width in measured), measured
        camera.capture(occluder)
        foreground = np.asarray(camera.get_image())
        mask = foreground[:, :, 0] > 30
        for axis in (0, 1):
            mask &= np.roll(mask, 3, axis) & np.roll(mask, -3, axis)
        np.testing.assert_allclose(image[mask], foreground[mask], atol=1)
        # The same occluder also rejects shell fragments when it is already in the depth buffer.
        camera.capture(occluder, outlines, bodies)
        np.testing.assert_allclose(np.asarray(camera.get_image())[mask], foreground[mask], atol=1)
    print(camera.ctx.info["GL_RENDERER"])


if __name__ == "__main__":
    main()
