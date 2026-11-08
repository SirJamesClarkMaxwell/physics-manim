"""Schematic CE level diagrams with explicit provenance, occupations and kets.

Positions are drawing coordinates, never inferred energies. Numeric energy
labels are optional and require a source. No material-specific constants live
here. Occupation arrows follow Defect-Studio's OccupationDiagramPanel.cpp:
merged spin channels, up blue on the left, down orange on the right.
"""

from __future__ import annotations

from dataclasses import dataclass
from numbers import Real

import numpy as np
from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    YELLOW,
    AnimationGroup,
    Arrow,
    Create,
    DashedLine,
    FadeIn,
    GrowArrow,
    Indicate,
    LaggedStart,
    Line,
    MathTex,
    Text,
    VGroup,
)

from physics_manim.core.many_body import SlaterDeterminant


def _source(source):
    if not isinstance(source, str) or not source.strip():
        raise ValueError("a nonempty source citation is required")


@dataclass(frozen=True)
class Level:
    """One named level: schematic (x,y), source, and optional numeric eV label.

    A chosen zero of energy should be identified as a reference in ``source``.
    An unknown energy stays None; drawing coordinates are not physical values.
    ``tex`` draws the label with MathTex (e.g. ``e_x``); without it the label is plain text
    and the diagram needs no LaTeX.
    """

    label: str
    position: tuple[float, float]
    source: str
    energy_ev: float | None = None
    tex: str | None = None

    def __post_init__(self):
        _source(self.source)
        if not isinstance(self.label, str) or not self.label.strip():
            raise ValueError("level label must be nonempty")
        position = np.asarray(self.position, dtype=float)
        if position.shape != (2,) or not np.all(np.isfinite(position)):
            raise ValueError("position must contain two finite drawing coordinates")
        object.__setattr__(self, "position", tuple(position))
        if self.energy_ev is not None and (
            isinstance(self.energy_ev, bool)
            or not isinstance(self.energy_ev, Real)
            or not np.isfinite(self.energy_ev)
        ):
            raise ValueError("energy_ev must be finite")


class LevelDiagram(VGroup):
    """Named level ticks and optional VB/CB edges, with no LaTeX dependency.

    ``lines[label]`` and ``labels[label]`` are public highlight/animation targets.
    All coordinates are schematic; ``energy_labels`` contains only cited values.
    """

    def __init__(self, levels, *, band_edges=(), color="WHITE", **kwargs):
        super().__init__(**kwargs)
        self.levels = tuple(levels)
        self.band_edges = tuple(band_edges)
        records = self.levels + self.band_edges
        if not records or len({level.label for level in records}) != len(records):
            raise ValueError("a diagram requires nonempty, uniquely named levels")
        self.lines = {}
        self.labels = {}
        self.energy_labels = {}
        for level in records:
            is_band = level in self.band_edges
            width = 3.6 if is_band else 0.9
            centre = np.array([*level.position, 0.0])
            line = Line(centre + LEFT * width / 2, centre + RIGHT * width / 2, color=color)
            shown = (
                MathTex(level.tex, font_size=30, color=color)
                if level.tex
                else Text(level.label, font_size=23, color=color)
            )
            label = shown.next_to(line, LEFT if is_band else DOWN, buff=0.15 if is_band else 0.33)
            self.lines[level.label] = line
            self.labels[level.label] = label
            self.add(line, label)
            if level.energy_ev is not None:
                energy = Text(f"{level.energy_ev:g} eV", font_size=19, color=color).next_to(
                    line, RIGHT, buff=0.15
                )
                self.energy_labels[level.label] = energy
                self.add(energy)


class OccupationDiagram(VGroup):
    """Spin arrows for one determinant, anchored on a LevelDiagram's ticks.

    ``orbital_labels`` maps spatial-orbital indices to named ticks; ``arrows``
    maps occupied spin-orbital indices to individually addressable Arrow objects.
    For a superposition, display its determinant components separately.
    """

    def __init__(
        self, diagram: LevelDiagram, determinant: SlaterDeterminant, orbital_labels, **kwargs
    ):
        super().__init__(**kwargs)
        orbital_labels = tuple(orbital_labels)
        if len(set(orbital_labels)) != len(orbital_labels) or any(
            label not in diagram.lines for label in orbital_labels
        ):
            raise ValueError("orbital labels must name distinct diagram levels")
        if any(p >= 2 * len(orbital_labels) for p in determinant.occupied):
            raise ValueError("determinant exceeds the supplied spatial orbitals")
        self.determinant = determinant
        self.arrows = {}
        for index in determinant.occupied:
            up = index % 2 == 0
            centre = diagram.lines[orbital_labels[index // 2]].get_center()
            centre = centre + (LEFT if up else RIGHT) * 0.12
            direction = UP if up else DOWN
            arrow = Arrow(
                centre - direction * 0.27,
                centre + direction * 0.27,
                buff=0,
                color="#508CFF" if up else "#FF734B",
                stroke_width=3,
                max_tip_length_to_length_ratio=0.3,
            )
            self.arrows[index] = arrow
            self.add(arrow)


class FillLevels(LaggedStart):
    """Fill occupied spin-orbitals in creation order, growing each spin arrow."""

    def __init__(self, occupation: OccupationDiagram, *, lag_ratio=0.2, **kwargs):
        if not occupation.arrows:
            raise ValueError("there are no electrons to fill")
        super().__init__(
            *(GrowArrow(arrow) for arrow in occupation.arrows.values()),
            group=occupation,
            lag_ratio=lag_ratio,
            **kwargs,
        )


class SlaterDeterminantTex(MathTex):
    """An ordered occupation ket, with ``spin_parts[index]`` for highlighting.

    This is a normalized Slater determinant ket, not a product of distinguishable
    electrons. Spatial labels are LaTeX; the spin order matches the physics core.
    """

    def __init__(self, determinant: SlaterDeterminant, orbital_tex, **kwargs):
        orbital_tex = tuple(orbital_tex)
        if any(p >= 2 * len(orbital_tex) for p in determinant.occupied):
            raise ValueError("determinant exceeds the supplied spatial orbital labels")
        tokens = [
            orbital_tex[index // 2] + (r"\uparrow" if index % 2 == 0 else r"\downarrow")
            for index in determinant.occupied
        ]
        super().__init__(r"\lvert", *(tokens or [r"\mathrm{vac}"]), r"\rangle", **kwargs)
        self.determinant = determinant
        self.spin_parts = {index: self[i + 1] for i, index in enumerate(determinant.occupied)}


class OpticalTransition(AnimationGroup):
    """Draw a directed optical ZPL arrow and highlight its many-electron levels.

    Reverse ``initial``/``final`` for emission. The energy is supplied empirical
    data, not an orbital energy difference or an output of the determinant core.
    The caller controls the scene clock; no physical rates are implied.
    """

    def __init__(self, diagram, initial, final, *, energy_ev, source, color=YELLOW, **kwargs):
        _source(source)
        if (
            isinstance(energy_ev, bool)
            or not isinstance(energy_ev, Real)
            or not np.isfinite(energy_ev)
            or energy_ev <= 0
        ):
            raise ValueError("transition energy_ev must be positive and finite")
        if initial == final:
            raise ValueError("transition endpoints must differ")
        self.source = source
        self.energy_ev = energy_ev
        start = diagram.lines[initial].get_left() + LEFT * 0.25
        end = diagram.lines[final].get_left() + LEFT * 0.25
        self.arrow = Arrow(start, end, buff=0.08, color=color)
        self.label = Text(f"ZPL {energy_ev:g} eV", font_size=22, color=color).next_to(
            self.arrow, LEFT, buff=0.18
        )
        super().__init__(
            GrowArrow(self.arrow),
            FadeIn(self.label),
            Indicate(diagram.lines[initial], color=color),
            Indicate(diagram.lines[final], color=color),
            **kwargs,
        )


class IntersystemCrossing(AnimationGroup):
    """Draw one cited, schematic ISC pathway as a dashed arrow; contains no rates."""

    def __init__(self, diagram, initial, final, *, source, color="#B18CFF", **kwargs):
        _source(source)
        if initial == final:
            raise ValueError("transition endpoints must differ")
        self.source = source
        initial_line, final_line = diagram.lines[initial], diagram.lines[final]
        rightward = initial_line.get_center()[0] < final_line.get_center()[0]
        self.arrow = DashedLine(
            initial_line.get_right() if rightward else initial_line.get_left(),
            final_line.get_left() if rightward else final_line.get_right(),
            buff=0.12,
            color=color,
        ).add_tip(tip_length=0.15)
        self.label = Text("ISC", font_size=20, color=color).move_to(
            self.arrow.get_center() + UP * 0.28
        )
        super().__init__(Create(self.arrow), FadeIn(self.label), **kwargs)
