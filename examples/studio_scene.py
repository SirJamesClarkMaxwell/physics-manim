"""Play a scene config saved in the studio: the structure as configured, then every hide volume
that has start values moves from them to its saved state.

    $env:SCENE = "examples/data/nacl.yaml"; uv run manimgl examples/studio_scene.py PlayConfig

Without ``-w`` manimgl opens a preview window; with ``-w --hd`` it writes an mp4.
"""

import os

from manimlib import ThreeDScene

from physics_manim.core import config as configs
from physics_manim.gl import Structure
from physics_manim.gl.animations import MoveHideVolume


class PlayConfig(ThreeDScene):
    def construct(self):
        config = configs.load(os.environ.get("SCENE", "examples/data/nacl.yaml"))
        self.frame.reorient(-28, 72)
        crystal = Structure.from_config(
            config,
            start=True,
            frame=self.frame,
            measurement_resolution=self.camera.get_pixel_shape(),
        )
        self.add(crystal)
        self.wait(0.5)
        for volume in config.hide_volumes:
            if volume.start:
                self.play(MoveHideVolume(crystal, volume.name, show_outline=True, run_time=4.0))
        self.wait()
