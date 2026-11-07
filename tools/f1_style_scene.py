"""F1.5: bond styles in the renderer — gradients with transparency, patterns, both shapes, and a
gradient on bonds to periodic images. Still: ``manimgl tools/f1_style_scene.py BondStyles -w -s --hd``.
"""

import numpy as np
from ase.build import bulk
from manimlib import DOWN, LEFT, RIGHT, UP, Scene, Text

from physics_manim.core.structure import BondRules, Site
from physics_manim.core.structure import Structure as Model
from physics_manim.core.style import GRADIENT, Style, StyleLayer, StyleSheet, package_layer
from physics_manim.gl import Structure

STOPS = ((1.0, 0.2, 0.2), (0.2, 1.0, 0.2), (0.2, 0.4, 1.0))
PAIR = Model((Site(0, "C", (0.0, 0.0, 0.0)), Site(1, "N", (3.0, 0.0, 0.0))))
LONG_BOND = BondRules(manual=((0, 1, (0, 0, 0)),))  # 3 Å, long enough to show each pattern


def sheet(**bond) -> StyleSheet:
    project = StyleLayer(bonds={"C-N": Style(**bond)}, species={"default": Style(radius=0.25)})
    return StyleSheet((package_layer(), project))


class BondStyles(Scene):
    def construct(self):
        patterns = ("solid", "dashed", "dotted", "dashdot")
        rows = []
        for row, shape in enumerate(("cylinder", "line")):
            for col, pattern in enumerate(patterns):
                style = sheet(color=STOPS, pattern=pattern, shape=shape, radius=0.12, opacity=0.6)
                mob = Structure(PAIR, sheet=style, rules=LONG_BOND, scale=0.7)
                mob.move_to(np.array([-4.8 + 3.2 * col, 2.6 - 1.5 * row, 0]))
                label = Text(f"{shape}, {pattern}", font_size=20).next_to(mob, DOWN, buff=0.1)
                rows += [mob, label]
        ends = Structure(PAIR, sheet=sheet(radius=0.12), rules=LONG_BOND, scale=0.7).move_to(
            np.array([-3.2, -0.6, 0])
        )
        grad = Structure(PAIR, sheet=sheet(color=GRADIENT, radius=0.12), rules=LONG_BOND, scale=0.7)
        grad.move_to(np.array([1.6, -0.6, 0]))
        rows += [
            ends,
            Text("ends (default)", font_size=20).next_to(ends, DOWN, buff=0.1),
            grad,
            Text("gradient of end colours", font_size=20).next_to(grad, DOWN, buff=0.1),
        ]
        # Primitive diamond: every bond reaches a periodic image; the gradient spans its length.
        diamond = Model.from_ase(bulk("C", "diamond", a=3.567))
        project = StyleLayer(bonds={"C-C": Style(color=STOPS, radius=0.1)})
        crystal = Structure(diamond, sheet=StyleSheet((package_layer(), project)), scale=0.8)
        crystal.rotate(0.6, axis=UP).rotate(0.3, axis=RIGHT).move_to(np.array([0, -2.6, 0]))
        rows += [crystal, Text("bonds to periodic images", font_size=20).next_to(crystal, LEFT)]
        self.add(*rows)
