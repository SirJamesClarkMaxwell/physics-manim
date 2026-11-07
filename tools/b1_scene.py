"""B1 scene: a 5x5x5 diamond supercell (1000 atoms) with bonds; timings go to $B1_OUT."""

import json
import os
import time

from ase.build import bulk
from manimlib import OUT, ThreeDScene

from physics_manim.core.structure import Structure as Model
from physics_manim.gl import Structure
from physics_manim.gl.structure import SPHERE_RESOLUTION


class B1(ThreeDScene):
    def construct(self):
        t0 = time.perf_counter()
        model = Model.from_ase(bulk("C", "diamond", a=3.567, cubic=True)).repeat((5, 5, 5))
        crystal = Structure(model, scale=0.35)
        t1 = time.perf_counter()
        self.frame.reorient(-35, 65)
        self.add(crystal)

        def draw():
            self.camera.capture(*self.mobjects)
            self.camera.get_raw_fbo_data()

        draw()
        n = 30
        t2 = time.perf_counter()
        for _ in range(n):  # preview: the camera orbits, the crystal stands still
            self.frame.increment_theta(0.01)
            draw()
        t3 = time.perf_counter()
        for _ in range(n):  # worst case: the whole crystal moves every frame
            crystal.rotate(0.01, axis=OUT)
            draw()
        t4 = time.perf_counter()
        stats = {
            "atoms": len(model.atoms),
            "bonds": len(crystal.bonds),
            "sphere_resolution": list(SPHERE_RESOLUTION),
            "build_s": t1 - t0,
            "orbit_frame_ms": (t3 - t2) / n * 1000,
            "moving_frame_ms": (t4 - t3) / n * 1000,
            "pixels": list(self.camera.get_pixel_shape()),
        }
        with open(os.environ["B1_OUT"], "w", encoding="utf-8") as f:
            json.dump(stats, f)
        self.play(self.frame.animate.increment_theta(0.5), run_time=2)
