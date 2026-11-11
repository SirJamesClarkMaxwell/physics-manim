"""F6f: complete exposed rims with attached neighbours, through the real viewport pass."""

from pathlib import Path

import numpy as np
import pytest
from manimlib import Camera, Cylinder, Group, Sphere
from manimlib.utils.shaders import PROGRAM_UNIFORM_MIRRORS
from scipy.ndimage import binary_dilation

from physics_manim.studio.viewport import Viewport


@pytest.mark.parametrize("projection", ["orthographic", "perspective"])
@pytest.mark.parametrize("kind", ["atom", "bond"])
def test_exposed_rim_survives_attached_neighbours(projection, kind):
    PROGRAM_UNIFORM_MIRRORS.clear()
    camera = Camera(resolution=(640, 360), samples=4)
    view = Viewport(camera)
    view.projection = projection
    if kind == "atom":
        body = Sphere(radius=0.7, color="#55AA88")
        neighbours = Group(
            *(
                Cylinder(radius=0.12, height=1.5, axis=axis, color="#888888").shift(shift)
                for axis, shift in [((1, 0, 0), (0.8, 0, -0.2)), ((0, 1, 0), (0, 0.8, -0.2))]
            )
        )
    else:
        body = Cylinder(radius=0.17, height=2, axis=(1, 0, 0), color="#55AA88")
        neighbours = Group(*(Sphere(radius=0.4, color="#888888").shift((x, 0, 0)) for x in (-1, 1)))
    scene = Group(body)
    scene.atoms = {0: body} if kind == "atom" else {}
    scene.bonds = {0: body} if kind == "bond" else {}
    scene.images, scene.orbitals = {}, {}
    view.structure = scene
    view.frame.set_height(4)
    view.set_selection({0}, {0})
    view.render(editor_marks=False)
    silhouette = np.asarray(camera.get_image())[:, :, :3].max(axis=2) > 0
    view.render()
    alone = np.asarray(camera.get_image()).copy()
    scene.add(neighbours)
    view.drawn = None
    view.render()
    together = np.asarray(camera.get_image()).copy()
    rgb = np.array([0.91, 0.52, 0.02]) * 255
    gold_alone = np.all(abs(alone[:, :, :3] - rgb) < 8, axis=2)
    gold_together = np.all(abs(together[:, :, :3] - rgb) < 8, axis=2)
    camera.capture(neighbours)
    occupied = binary_dilation(
        np.asarray(camera.get_image())[:, :, :3].max(axis=2) > 0, iterations=2
    )
    exposed = gold_alone & ~occupied
    ring = binary_dilation(silhouette, iterations=2) & ~silhouette & ~occupied
    assert np.count_nonzero(gold_together & ring) / np.count_nonzero(ring) > 0.90
    coverage = np.count_nonzero(gold_together & exposed) / np.count_nonzero(exposed)
    assert np.count_nonzero(exposed) > 100
    assert coverage > 0.98, coverage
    rear = Sphere(radius=0.5, color="#888888").shift((0.7, 0, -1.5))
    scene.add(rear)
    view.drawn = None
    view.render()
    behind = np.asarray(camera.get_image()).copy()
    gold_behind = np.all(abs(behind[:, :, :3] - rgb) < 8, axis=2)
    assert np.count_nonzero(gold_behind & exposed) / np.count_nonzero(exposed) > 0.98
    print(f"{kind} {projection}: exposed rim coverage {coverage:.1%}")
    # Keep reviewable evidence from the exact pixel regression scene.
    from PIL import Image

    Image.fromarray(together).save(Path("reports") / f"F6f-pixel-{kind}-{projection}.png")
