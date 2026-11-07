"""B3, CE side: the GL clip in a Cairo scene through SceneView, with a CE event at the same time."""

import os

from manim import LEFT, RIGHT, WHITE, Scene, Square
from manimsceneview import SceneView

EVENT_TIME = 1.0


class CEHost(Scene):
    def construct(self):
        view = SceneView(self, os.environ["B3_CLIP"], height=4).shift(3 * LEFT)
        self.add(view)
        self.wait(EVENT_TIME)
        self.add(Square(side_length=3, fill_color=WHITE, fill_opacity=1).shift(3.5 * RIGHT))
        self.wait(1)
