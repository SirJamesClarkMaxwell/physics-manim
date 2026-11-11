"""F5 Cairo host: GL geometry, SALC formulas, then the existing F4 diagrams.

All energies and state conventions are sourced in f4_nv_levels.py; the ZPL
is a many-electron transition, not the schematic one-electron level spacing.
"""

import os

from f4_nv_levels import NVLevels
from f5_nv_model import CLIP_SECONDS, CUES, FPS, SAMPLE_SECONDS, time_scale
from manim import DOWN, LEFT, UP, WHITE, FadeOut, MathTex, Square, Text, VGroup, config
from manimsceneview import SceneView

# MiKTeX/dvisvgm on Windows requires a relative output path (see F4).
config.tex_dir = "media/f5/Tex"


class NVFilm(NVLevels):
    def construct(self):
        unit = time_scale()
        title = Text("NV⁻ | from diamond to an optical transition", font_size=30).to_edge(UP)
        view = SceneView(self, os.environ["F5_CLIP"], height=4.05).shift(3.2 * LEFT)
        source = Text("Doherty et al. (2011), section 2 | arXiv:1008.5224", font_size=15).to_edge(
            DOWN, buff=0.3
        )
        self.add(view, title, source)
        formulas = {
            12: r"\{\sigma_N,\sigma_{C_1},\sigma_{C_2},\sigma_{C_3}\}",
            15: r"\Gamma_\sigma=2A_1\oplus E",
            18: r"C^\dagger S C=I",
            21: r"e_x\propto 2\sigma_{C_1}-\sigma_{C_2}-\sigma_{C_3}",
            24: r"e_y\propto\sigma_{C_2}-\sigma_{C_3}",
        }
        panel = None
        sample = os.environ.get("F5_SAMPLE") == "1"
        cues = tuple(cue for cue in CUES if not sample or cue[0] < SAMPLE_SECONDS)
        for index, (at, heading, caption) in enumerate(cues):
            if panel is not None:
                self.remove(panel)
            panel = VGroup(Text(heading, font_size=27), Text(caption, font_size=18))
            if at in formulas:
                formula = MathTex(formulas[at], font_size=25)
                if formula.width > 5.5:
                    formula.scale_to_fit_width(5.5)
                panel.add(formula)
            if at in (15, 18):
                panel.add(Text("A1 mixing: θ = 0.3 rad (illustrative)", font_size=16))
            panel.arrange(DOWN, buff=0.4).move_to([3.4, 0, 0])
            self.add(panel)
            if at == 2 and os.environ.get("F5_SAMPLE") == "1":
                self.add(
                    Square(
                        side_length=0.4, fill_color=WHITE, fill_opacity=1, stroke_width=0
                    ).move_to([6, 3, 0])
                )
            end = (
                cues[index + 1][0]
                if index + 1 < len(cues)
                else (SAMPLE_SECONDS if sample else CLIP_SECONDS)
            )
            # Canonical frame durations avoid ceil(0.6000000000000001 * 30) = 19 frames.
            self.wait(round((end - at) * unit * FPS) / FPS)
        if sample:
            return
        self.play(*(FadeOut(mob) for mob in list(self.mobjects)))
        # Reuse F4's sourced levels, determinants, term states and ZPL choreography.
        super().construct()
