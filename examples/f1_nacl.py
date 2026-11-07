"""F1 demos on rock salt.

``NaClDefect``: the textbook NaCl cube is built from its fcc lattice and two-ion basis (both
found from the crystal), its primitive vectors are shown, then the neighbour shells of the
central Cl, a chlorine vacancy (F centre) and bromine substitutions, one per choreography
(``fade`` twice: with a short delay and at once). ``NaClVacancies``: the three vacancy
choreographies one after another. ``NaClSupercell``: the conventional cell grows into a 2×2×2
supercell.

Render: ``manimgl examples/f1_nacl.py NaClDefect -w --hd`` (and the other scenes).
"""

from ase.build import bulk
from manimlib import IN, OUT, ThreeDScene

from physics_manim.core.style import Style, StyleLayer
from physics_manim.gl import Structure
from physics_manim.gl.animations import (
    VACANCY_MODES,
    BuildFromBasis,
    CreateVacancy,
    GrowSupercell,
    ShowLatticeVectors,
    ShowNeighbors,
    Substitute,
)

SALT = bulk("NaCl", "rocksalt", a=5.64, cubic=True)  # the conventional cell
# Smaller ions keep the centre visible (Cl- larger than Na+, as their ionic radii); vacancies
# and bromine carry LaTeX labels.
STYLE = StyleLayer(
    species={
        "Na": Style(radius=0.38),
        "Cl": Style(radius=0.5),
        "Br": Style(radius=0.55, label="auto"),
    },
    vacancies={"default": Style(label="auto")},
)


def textbook_cube(scene) -> Structure:
    """The cube with ions on its faces, edges and corners, under a slowly turning camera."""
    scene.frame.reorient(-28, 72)
    scene.frame.add_updater(lambda frame, dt: frame.increment_theta(0.015 * dt))
    return Structure.from_ase(SALT, closed=True, style=STYLE, scale=0.6, frame=scene.frame)


class NaClDefect(ThreeDScene):
    def construct(self):
        crystal = textbook_cube(self)
        model = crystal.model
        centre = model.nearest(model.centre(), "Cl")
        second_shell = [n.id for n in model.neighbor_shells(centre, 2)[1].neighbors]

        self.play(BuildFromBasis(crystal))
        self.play(ShowLatticeVectors(crystal))
        self.wait(0.5)
        self.play(ShowNeighbors(crystal, centre, shells=2, keep=False))
        self.wait(0.5)
        self.play(CreateVacancy(crystal, centre))
        self.wait(1)
        for site, how, direction, lag in zip(
            second_shell[:4],
            ("ring", "morph", "fade", "fade"),
            (OUT, OUT, OUT, IN),
            (0.25, 0.25, 0.25, 0.0),
            strict=True,
        ):
            self.play(Substitute(crystal, site, "Br", how=how, direction=direction, lag_ratio=lag))
            self.wait(0.7)
        self.wait(1.5)


class NaClVacancies(ThreeDScene):
    """``lift`` on the central Cl, then ``together`` and ``morph`` on two edge-centre Cl."""

    def construct(self):
        crystal = textbook_cube(self)
        model = crystal.model
        centre = model.nearest(model.centre(), "Cl")
        edges = [n.id for n in model.neighbor_shells(centre, 2)[1].neighbors]
        self.add(crystal)
        self.wait(0.5)
        for site, how in zip((centre, edges[0], edges[2]), VACANCY_MODES, strict=True):
            self.play(CreateVacancy(crystal, site, how=how))
            self.wait(1)
        self.wait(1)


class NaClSupercell(ThreeDScene):
    def construct(self):
        # Centred on the far corner: the middle of the 2×2×2 supercell it grows into.
        crystal = Structure.from_ase(
            SALT,
            style=STYLE,
            scale=0.34,
            origin=SALT.cell.sum(axis=0),
            periodic_bonds=False,
            frame=self.frame,
        )
        self.frame.reorient(-28, 72)
        self.add(crystal)
        self.wait(1)
        self.play(GrowSupercell(crystal, (2, 2, 2)))
        self.wait(2)
