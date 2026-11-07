"""B3, GL side: a crystal clip with one sharp event at t = EVENT_TIME (a white flash)."""

from ase.build import bulk
from manimlib import WHITE, Sphere, ThreeDScene

from physics_manim.core.structure import Structure as Model
from physics_manim.gl import Structure

EVENT_TIME = 1.0


class GLClip(ThreeDScene):
    def construct(self):
        model = Model.from_ase(bulk("C", "diamond", a=3.567, cubic=True))
        self.frame.reorient(-35, 65)
        self.add(Structure(model, scale=0.8, periodic_bonds=False))
        self.wait(EVENT_TIME)
        self.add(Sphere(radius=2.5, color=WHITE).set_shading(0, 0, 0))  # the event
        self.wait(1)
