"""F6b demos: hide volumes (SPEC D24).

``NaClCluster``: a chlorine vacancy in a 2×2×2 rock-salt block, then a sphere anchored on it
shrinks and leaves only the cluster around it: each ion fades as the boundary passes it.
``DiamondLayer``: a box in fractions of the cell closes in on the middle layer of a diamond
crystal (the second case: a fractional frame, a box, a cell that is not the same shape).

Render: ``manimgl examples/f6b_volumes.py NaClCluster -w --hd`` (and ``DiamondLayer``).
"""

from ase.build import bulk
from manimlib import ThreeDScene

from physics_manim.core.lattice import closed_cell
from physics_manim.core.structure import Structure as Model
from physics_manim.core.style import Style, StyleLayer
from physics_manim.core.volumes import HideVolume
from physics_manim.gl import Structure
from physics_manim.gl.animations import CreateVacancy, MoveHideVolume

SALT = bulk("NaCl", "rocksalt", a=5.64, cubic=True).repeat((2, 2, 2))
STYLE = StyleLayer(
    species={"Na": Style(radius=0.38), "Cl": Style(radius=0.5)},
    vacancies={"default": Style(label="auto")},
)


class NaClCluster(ThreeDScene):
    def construct(self):
        self.frame.reorient(-28, 72)
        model = closed_cell(Model.from_ase(SALT))
        centre = model.nearest(model.centre(), "Cl")
        # keep what is within 4.2 Å of the vacancy: the six Na and the twelve Cl around it
        cluster = HideVolume(
            "cluster", "sphere", anchor=(centre,), radius=4.2, invert=True, start={"radius": 16.0}
        )
        crystal = Structure(
            model,
            style=STYLE,
            scale=0.4,
            volumes=(cluster,),
            start_volumes=True,
            frame=self.frame,
        )
        self.add(crystal)
        self.play(CreateVacancy(crystal, centre))
        self.play(MoveHideVolume(crystal, "cluster", show_outline=True, run_time=4.0))
        self.wait()


class DiamondLayer(ThreeDScene):
    def construct(self):
        self.frame.reorient(-28, 72)
        diamond = bulk("C", "diamond", a=3.567, cubic=True).repeat((3, 3, 3))
        layer = HideVolume(
            "layer",
            "box",
            frame="fractional",
            center=(0.5, 0.5, 0.5),
            half_sides=(0.6, 0.6, 0.1),
            invert=True,
            start={"half_sides": (0.6, 0.6, 0.6)},
        )
        crystal = Structure.from_ase(
            diamond,
            scale=0.35,
            periodic_bonds=False,
            volumes=(layer,),
            start_volumes=True,
            frame=self.frame,
        )
        self.add(crystal)
        self.play(MoveHideVolume(crystal, "layer", show_outline=True, run_time=4.0))
        self.wait()
