"""F5's pre-rendered GL clip; run through f5_nv_film.py."""

import os

from f5_nv_model import CLIP_SECONDS, MO_IDS, film_config, time_scale
from manimlib import WHITE, FadeIn, FadeOut, Group, Square, ThreeDScene

from physics_manim.core.config import Hybrid, Substitution, Vacancy
from physics_manim.gl import Structure
from physics_manim.gl.animations import CreateVacancy, ShowNeighbors, Substitute


class NVClip(ThreeDScene):
    def construct(self):
        config = film_config()
        unit = time_scale()
        crystal = Structure.from_config(
            config, base=True, scale=0.85, frame=self.frame, periodic_bonds=False
        )
        self.frame.reorient(-35, 65)
        self.frame.set_height(8)
        self.add(crystal)
        assert crystal.model == config.base()
        self.wait(2 * unit)
        if os.environ.get("F5_SAMPLE") == "1":
            # B3 diagnostic: a fixed-frame white patch, outside the crystal.
            marker = Square(
                side_length=0.6, fill_color=WHITE, fill_opacity=1, stroke_width=0
            ).move_to([-6, 3, 0])
            self.add(marker.fix_in_frame())
        self.play(
            ShowNeighbors(crystal, config.edits[0].site, shells=1, keep=False), run_time=2 * unit
        )
        self.wait(unit)
        for edit in config.edits:
            if isinstance(edit, Vacancy):
                animation = CreateVacancy(crystal, edit.site, how="lift", bonds="regrow")
            elif isinstance(edit, Substitution):
                animation = Substitute(crystal, edit.site, edit.species, how="ring")
            else:
                raise TypeError(f"Unsupported film edit: {edit}")
            self.play(animation, run_time=2 * unit)
            self.wait(unit if isinstance(edit, Vacancy) else 2 * unit)
        assert crystal.model == config.structure()
        if os.environ.get("F5_SAMPLE") == "1":
            return

        # Build each orbital with the same renderer, visibility and style as Studio.
        # Keep these detached so only the current basis/MO is shown.
        orbitals = Structure.from_config(
            config,
            scale=crystal.scale_factor,
            origin=crystal.origin,
            frame=self.frame,
            periodic_bonds=False,
            detached_orbitals=True,
        ).orbitals
        dangling = Group(*(orbitals[r.id] for r in config.orbitals if isinstance(r, Hybrid)))
        self.play(
            FadeIn(dangling),
            self.frame.animate.set_height(5).move_to(crystal.site_point(config.edits[0].site)),
            run_time=unit,
        )
        self.wait(2 * unit)
        previous = dangling
        for key in MO_IDS:
            current = orbitals[key]
            self.play(FadeOut(previous), FadeIn(current), run_time=unit)
            self.wait(2 * unit)
            previous = current
        assert abs(self.time - CLIP_SECONDS * unit) < 1 / 30
