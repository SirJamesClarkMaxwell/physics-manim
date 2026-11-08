"""NV- levels hosted by Manim CE/Cairo, with a frozen a1' pair.

Run: uv run manim -ql examples/f4_nv_levels.py NVLevels

States and relative phases: Doherty et al., NJP 13, 025019 (2011), section 2,
Table 1 and Eq. (4), https://arxiv.org/abs/1008.5224. The one-electron ordering
follows its Fig. 2 and preceding text. Absolute a1/e orbital energies are not
specified there, so their drawing coordinates here are explicitly schematic.
The 1.945 eV ZPL is cited in section 1 and Fig. 3; it is not a single-particle
orbital separation or a vertical excitation energy.

ISC pathways 3E -> 1A1 and 1E -> 3A2: Goldman et al., Phys. Rev. B 91,
165201 (2015), Fig. 1, https://arxiv.org/abs/1412.4865. Singlet placement and
all ISC arrows are schematic, without rates. The two singlets are connected
by an unlabeled relaxation arrow, not another ISC.

Diamond CB-VB gap: 5.480 +/- 0.004 eV near 0 K, "Bandgap evolution of
diamond", Diamond and Related Materials (2023), conclusions,
https://www.sciencedirect.com/science/article/pii/S0925963522008202.
We show the rounded central value, not a room-temperature measurement.
"""

from manim import (
    DOWN,
    RIGHT,
    UP,
    Arrow,
    Create,
    FadeIn,
    FadeOut,
    Indicate,
    ReplacementTransform,
    Scene,
    Text,
    VGroup,
)
from nv_states import nv_states

from physics_manim.ce import (
    FillLevels,
    IntersystemCrossing,
    Level,
    LevelDiagram,
    OccupationDiagram,
    OpticalTransition,
    SlaterDeterminantTex,
)
from physics_manim.core.many_body import SlaterDeterminant

DOHERTY = "Doherty et al. (2011), section 2, Table 1 / Fig. 2-3; arXiv:1008.5224"
ISC_SOURCE = "Goldman et al., PRB 91, 165201 (2015), Fig. 1; arXiv:1412.4865"
GAP_SOURCE = "Bandgap evolution of diamond (2023), conclusions; S0925963522008202; near 0 K"
DIAMOND_GAP_EV = 5.48
ZPL_EV = 1.945


def orbital_diagram():
    """One-electron scheme; only the bandgap has a numeric energy label."""
    return LevelDiagram(
        [
            Level("a₁′", (0, -2.1), DOHERTY),
            Level("a₁", (0, -0.7), DOHERTY),
            Level("e_x", (-0.65, 0.8), DOHERTY, tex=r"e_x"),
            Level("e_y", (0.65, 0.8), DOHERTY, tex=r"e_y"),
        ],
        band_edges=[
            Level("VB", (0, -1.55), "VB maximum chosen as the energy reference", 0),
            Level("CB", (0, 1.85), GAP_SOURCE, DIAMOND_GAP_EV),
        ],
    )


def term_diagram():
    """Many-electron terms; singlet offsets deliberately have no numeric labels."""
    return LevelDiagram(
        [
            Level("³A₂", (-1.2, -1.8), DOHERTY),
            Level("³E", (-1.2, 1.55), DOHERTY),
            Level("¹E", (1.65, -0.7), ISC_SOURCE),
            Level("¹A₁", (1.65, 0.65), ISC_SOURCE),
        ]
    )


class NVLevels(Scene):
    """Fill six electrons, excite/emit at the ZPL, then show a schematic ISC cycle."""

    def construct(self):
        basis, states = nv_states()
        ground = next(s for s in states if s.term == "3A2" and s.ms == 1)
        excited = next(s for s in states if s.term == "3E" and s.component == "x" and s.ms == 1)

        def full_determinant(state):
            active = basis.determinants[state.vector.nonzero()[0].item()]
            return SlaterDeterminant((0, 1) + tuple(index + 2 for index in active.occupied))

        ground_det, excited_det = map(full_determinant, (ground, excited))
        orbitals = orbital_diagram().shift([-3.6, 0.1, 0])
        terms = term_diagram().shift([2.45, 0.1, 0])
        occupation = OccupationDiagram(orbitals, ground_det, ("a₁′", "a₁", "e_x", "e_y"))
        ket = SlaterDeterminantTex(ground_det, (r"a_1'", r"a_1", r"e_x", r"e_y"), font_size=27)
        ket.to_edge(DOWN, buff=0.85)
        title = Text("NV⁻  |  six electrons, one frozen pair", font_size=30).to_edge(UP)
        captions = VGroup(
            Text("One-electron orbitals", font_size=24).move_to([-3.5, 2.65, 0]),
            Text("Many-electron terms", font_size=24).move_to([2.3, 2.65, 0]),
        )
        note = Text(
            "Schematic positions • CB gap near 0 K • ISC without rates", font_size=18
        ).to_edge(DOWN, buff=0.35)
        self.play(FadeIn(title), FadeIn(captions), Create(orbitals), Create(terms), FadeIn(note))
        self.play(FillLevels(occupation), FadeIn(ket))
        self.play(Indicate(ket.spin_parts[0]), Indicate(ket.spin_parts[1]))

        absorption = OpticalTransition(terms, "³A₂", "³E", energy_ev=ZPL_EV, source=DOHERTY)
        excited_occupation = OccupationDiagram(orbitals, excited_det, ("a₁′", "a₁", "e_x", "e_y"))
        # Match common spin-orbitals so only a1-down moves to ey-down.
        excited_occupation.submobjects = [
            excited_occupation.arrows[index] for index in (0, 1, 2, 7, 4, 6)
        ]
        excited_ket = SlaterDeterminantTex(
            excited_det, (r"a_1'", r"a_1", r"e_x", r"e_y"), font_size=27
        ).move_to(ket)
        self.play(
            absorption,
            ReplacementTransform(occupation, excited_occupation),
            ReplacementTransform(ket, excited_ket),
        )
        occupation, ket = excited_occupation, excited_ket
        self.wait(0.7)
        self.play(FadeOut(absorption.arrow), FadeOut(absorption.label))
        emission = OpticalTransition(terms, "³E", "³A₂", energy_ev=ZPL_EV, source=DOHERTY)
        ground_occupation = OccupationDiagram(orbitals, ground_det, ("a₁′", "a₁", "e_x", "e_y"))
        ground_ket = SlaterDeterminantTex(
            ground_det, (r"a_1'", r"a_1", r"e_x", r"e_y"), font_size=27
        ).move_to(ket)
        self.play(
            emission,
            ReplacementTransform(occupation, ground_occupation),
            ReplacementTransform(ket, ground_ket),
        )
        occupation, ket = ground_occupation, ground_ket
        self.play(FadeOut(emission.arrow), FadeOut(emission.label))
        # The ISC scheme is independent of the displayed pure triplet occupation.
        self.play(FadeOut(occupation), FadeOut(ket))
        self.play(IntersystemCrossing(terms, "³E", "¹A₁", source=ISC_SOURCE))
        relaxation = Arrow(
            terms.lines["¹A₁"].get_right() + RIGHT * 0.25,
            terms.lines["¹E"].get_right() + RIGHT * 0.25,
            buff=0.12,
        )
        self.play(Create(relaxation))
        self.play(IntersystemCrossing(terms, "¹E", "³A₂", source=ISC_SOURCE))
        self.wait()
