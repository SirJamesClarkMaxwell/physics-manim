"""CE geometry and animation checks; only the MathTex check needs LaTeX."""

import runpy
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from manim import Scene, tempconfig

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

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
SOURCE = "Test fixture, illustrative energies and positions"


@pytest.fixture(autouse=True)
def ce_output(tmp_path, monkeypatch):
    # relative to a temporary working directory: MiKTeX's dvisvgm 3.2 fails on an absolute
    # --output path when run from Python (Windows API error 87), and CE passes its tex_dir
    monkeypatch.chdir(tmp_path)
    with tempconfig(
        {
            "media_dir": "media",
            "text_dir": "media/Text",
            "tex_dir": "media/Tex",
            "renderer": "cairo",
            "pixel_width": 640,
            "pixel_height": 360,
            "frame_rate": 5,
            "write_to_movie": False,
            "save_last_frame": True,
            "disable_caching": True,
        }
    ):
        yield


def diagram():
    return LevelDiagram(
        [Level("s", (0, -0.8), SOURCE), Level("p", (0, 0.9), SOURCE)],
        band_edges=[Level("VB", (0, -2), SOURCE, 0), Level("CB", (0, 2), SOURCE, 5)],
    )


def test_level_geometry_and_occupation_follow_shifted_anchors():
    levels = diagram().shift([1.3, 0.2, 0])
    determinant = SlaterDeterminant((0, 1, 2))
    occupation = OccupationDiagram(levels, determinant, ("s", "p"))
    assert set(levels.energy_labels) == {"VB", "CB"}
    assert set(occupation.arrows) == {0, 1, 2}
    for index, arrow in occupation.arrows.items():
        anchor = levels.lines[("s", "p")[index // 2]].get_center()
        assert abs(arrow.get_center()[1] - anchor[1]) < 1e-10
        assert (arrow.get_end()[1] > arrow.get_start()[1]) == (index % 2 == 0)
        assert (arrow.get_center()[0] < anchor[0]) == (index % 2 == 0)


def test_fill_optical_and_isc_animations_render_without_latex(tmp_path):
    levels = diagram()
    occupation = OccupationDiagram(levels, SlaterDeterminant((0, 1, 2)), ("s", "p"))
    optical = OpticalTransition(levels, "s", "p", energy_ev=2, source=SOURCE)
    emission = OpticalTransition(levels, "p", "s", energy_ev=2, source=SOURCE)
    isc = IntersystemCrossing(levels, "p", "s", source=SOURCE)
    assert optical.label.text == "ZPL2eV"
    assert optical.arrow.get_end()[1] > optical.arrow.get_start()[1]
    assert emission.arrow.get_end()[1] < emission.arrow.get_start()[1]

    class CheckScene(Scene):
        def construct(self):
            self.add(levels)
            self.play(FillLevels(occupation), run_time=0.4)
            self.play(optical, run_time=0.4)
            self.play(isc, run_time=0.4)

    scene = CheckScene()
    scene.render()
    for arrow in occupation.arrows.values():
        assert arrow in scene.get_mobject_family_members()
        assert arrow.height > 0.5
    assert optical.label in scene.get_mobject_family_members()
    assert isc.arrow in scene.get_mobject_family_members()
    assert list(tmp_path.rglob("*.png"))


def test_nv_example_provenance_and_six_electrons(monkeypatch):
    monkeypatch.syspath_prepend(str(EXAMPLES))
    example = runpy.run_path(str(EXAMPLES / "f4_nv_levels.py"))
    levels = example["orbital_diagram"]()
    assert set(levels.energy_labels) == {"VB", "CB"}
    assert example["DIAMOND_GAP_EV"] == 5.48
    assert example["ZPL_EV"] == 1.945
    assert all(level.source for level in levels.levels + levels.band_edges)
    assert all(level.energy_ev is None for level in levels.levels)
    assert all(level.source for level in example["term_diagram"]().levels)
    basis, states = example["nv_states"]()
    for state in states:
        if state.term == "3A2" and state.ms == 1:
            active = basis.determinants[state.vector.nonzero()[0].item()]
            full = SlaterDeterminant((0, 1) + tuple(p + 2 for p in active.occupied))
            assert len(OccupationDiagram(levels, full, ("a₁′", "a₁", "e_x", "e_y")).arrows) == 6


@pytest.fixture(scope="module")
def usable_latex(tmp_path_factory):
    """Probe compilation, not just PATH; MiKTeX may exist but be uninitialized."""
    if not shutil.which("latex") or not shutil.which("dvisvgm"):
        pytest.skip("LaTeX/dvisvgm is missing")
    directory = tmp_path_factory.mktemp("latex-probe")
    # Disable MiKTeX's installer and bound compiler time before trying CE's template.
    tex = directory / "probe.tex"
    tex.write_text(
        r"\documentclass{standalone}\usepackage{amsmath}\begin{document}$x$\end{document}",
        encoding="utf-8",
    )
    command = [shutil.which("latex")]
    if "miktex" in command[0].lower():
        command.append("--disable-installer")
    command += [
        "-interaction=batchmode",
        "-halt-on-error",
        f"-output-directory={directory}",
        str(tex),
    ]
    try:
        probe = subprocess.run(command, check=False, capture_output=True, timeout=20)
        if probe.returncode:
            pytest.skip("LaTeX is installed but cannot compile in this environment")
        # CE's own media folder, relative to the working directory: MiKTeX's dvisvgm 3.2
        # fails on an absolute --output path when run from Python (Windows API error 87).
        probe = subprocess.run(
            [sys.executable, "-c", "from manim import MathTex; MathTex('x')"],
            check=False,
            capture_output=True,
            timeout=30,
            cwd=directory,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        pytest.skip(f"LaTeX toolchain unavailable: {error}")
    if probe.returncode:
        pytest.skip("CE's LaTeX template or SVG conversion is unavailable")


def test_mathtex_parts_are_individually_addressable(usable_latex):
    determinant = SlaterDeterminant((0, 1, 2))
    ket = SlaterDeterminantTex(determinant, ("s", r"p_x"))
    assert len(ket) == 5
    assert set(ket.spin_parts) == {0, 1, 2}
    assert ket.spin_parts[0].tex_string == r"s\uparrow"
    assert ket.spin_parts[1].tex_string == r"s\downarrow"
    assert ket.spin_parts[2].tex_string == r"p_x\uparrow"
    ket.spin_parts[1].set_color("RED")
    assert ket.spin_parts[1].get_color() != ket.spin_parts[0].get_color()


def test_nv_scene_renders_with_latex(usable_latex, monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(EXAMPLES))
    example = runpy.run_path(str(EXAMPLES / "f4_nv_levels.py"))
    example["NVLevels"]().render()
    assert list(tmp_path.rglob("*.png"))


def test_input_errors():
    for kwargs in (
        {"source": ""},
        {"position": (np.nan, 0)},
        {"energy_ev": np.inf},
        {"energy_ev": True},
        {"energy_ev": "2"},
    ):
        values = {"label": "s", "position": (0, 0), "source": SOURCE}
        values.update(kwargs)
        with pytest.raises(ValueError):
            Level(**values)
    with pytest.raises(ValueError, match="uniquely"):
        LevelDiagram([Level("s", (0, 0), SOURCE)] * 2)
    levels = diagram()
    with pytest.raises(ValueError, match="exceeds"):
        OccupationDiagram(levels, SlaterDeterminant((4,)), ("s", "p"))
    with pytest.raises(ValueError, match="distinct"):
        OccupationDiagram(levels, SlaterDeterminant((0,)), ("s", "s"))
    with pytest.raises(ValueError, match="no electrons"):
        FillLevels(OccupationDiagram(levels, SlaterDeterminant(()), ("s", "p")))
    with pytest.raises(ValueError, match="source"):
        OpticalTransition(levels, "s", "p", energy_ev=2, source="")
    with pytest.raises(ValueError, match="positive"):
        OpticalTransition(levels, "s", "p", energy_ev=-2, source=SOURCE)
    with pytest.raises(ValueError, match="differ"):
        IntersystemCrossing(levels, "s", "s", source=SOURCE)
