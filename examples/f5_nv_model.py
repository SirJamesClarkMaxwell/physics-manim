"""Engine-free inputs shared by the F5 scenes and their checks.

The YAML uses the Studio schema. Its MO coefficients follow ``nv_symmetry``
(Doherty 2011, Eq. 3), with an illustrative, unfitted mixing angle of 0.3 rad.
Times below are scene choreography in seconds, not physical dynamics.
"""

import os
from pathlib import Path

from physics_manim.core.config import Substitution, Vacancy, load

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "examples/data/nv.yaml"
FPS = 30
MO_IDS = ("a1prime", "a1", "ex", "ey")
# Both engines schedule these events against the host's clock (B3).
CUES = (
    (0, "Diamond", "Clean diamond supercell"),
    (2, "Neighbours", "Four tetrahedral neighbours"),
    (5, "Vacancy", "Remove one carbon atom"),
    (8, "Nitrogen", "Substitute a neighbouring carbon"),
    (12, "Dangling bonds", "Four directed sp3 hybrids"),
    (15, "SALCs: a1 prime", "Lower, nitrogen-like A1 orbital"),
    (18, "SALCs: a1", "Gap, carbon-like A1 orbital"),
    (21, "SALCs: ex", "First component of E"),
    (24, "SALCs: ey", "Second component of E"),
)
CLIP_SECONDS = 27
SAMPLE_SECONDS = 12


def time_scale():
    """The check runs the structural excerpt five times faster."""
    return 0.2 if os.environ.get("F5_SAMPLE") == "1" else 1.0


def film_config():
    config = load(CONFIG)
    # Fail before starting an expensive render if an edited config needs new choreography.
    if (
        len(config.edits) != 2
        or not isinstance(config.edits[0], Vacancy)
        or not isinstance(config.edits[1], Substitution)
    ):
        raise ValueError("F5 expects a vacancy followed by a substitution")
    if config.global_style is None:
        raise ValueError("Freeze the global style in the film config for reproducible frames")
    return config
