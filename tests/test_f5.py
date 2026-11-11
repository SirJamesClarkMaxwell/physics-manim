"""F5 contracts without a window; rendered frame/sync checks live in tools/f5_check.py."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
from f5_nv_model import CLIP_SECONDS, CUES, FPS, MO_IDS, film_config

from physics_manim.core.config import Combination, Hybrid, load, save
from physics_manim.core.group_theory import orbital_representation, site_group
from physics_manim.core.quantum_chem import Grid, orbitals_from_config
from physics_manim.gl import Structure
from physics_manim.gl.animations import CreateVacancy, Substitute


@pytest.mark.parametrize("low", [False, True])
def test_render_uses_current_quality_after_a_previous_render(tmp_path, monkeypatch, low):
    import f5_nv_film

    calls = []

    def run(command, **kwargs):
        calls.append(command[2])
        if command[2] == "manim":
            # Both quality folders may exist after a preview followed by a final render.
            for quality in ("480p30", "1080p30"):
                movie = tmp_path / "videos/f5_nv_ce" / quality / "NVFilm.mp4"
                movie.parent.mkdir(parents=True, exist_ok=True)
                movie.write_bytes(quality.encode())

    monkeypatch.setattr(f5_nv_film.subprocess, "run", run)
    movie = f5_nv_film.render(tmp_path, low=low)
    assert calls == ["manimlib", "manim"]
    assert movie.read_bytes() == (b"480p30" if low else b"1080p30")


def test_config_roundtrip_and_animated_endpoints(tmp_path):
    config = film_config()
    path = tmp_path / "nv.yaml"
    save(config, path)
    assert load(path) == config
    base = config.base()
    assert len(base.sites) == 64
    assert all(s.species == "C" and not s.is_vacancy for s in base.sites)
    mob = Structure.from_config(config, base=True, periodic_bonds=False)
    assert mob.model == base and not mob.orbitals
    vacancy, nitrogen = config.edits
    # Exercise the same semantic animations' model changes as the film, without a window.
    animation = CreateVacancy(mob, vacancy.site)
    mob.commit(animation.change)
    animation = Substitute(mob, nitrogen.site, nitrogen.species)
    mob.commit(animation.change)
    assert mob.model == config.structure()
    assert mob.sheet == config.style_sheet()
    assert mob.volumes == config.hide_volumes
    assert sum(s.is_vacancy for s in mob.model.sites) == 1
    assert sum(s.species == "N" for s in mob.model.sites) == 1


def test_config_orbitals_are_the_f3_salcs():
    config = film_config()
    resolved = orbitals_from_config(config)
    sigma = [resolved[r.id] for r in config.orbitals if isinstance(r, Hybrid)]
    model = config.structure()
    vacancy = config.edits[0].site
    centre = model.site(vacancy).position
    grid = Grid.around([o.terms[0][0].centre for o in sigma], 3, 0.12)
    rep = orbital_representation(site_group(model, vacancy), sigma, centre, grid)
    assert rep.decomposition() == {"A1": 2, "E": 1}
    records = {r.id: r for r in config.orbitals}
    sigma_ids = [r.id for r in config.orbitals if isinstance(r, Hybrid)]
    coefficients = np.array([[dict(records[k].terms).get(s, 0) for k in MO_IDS] for s in sigma_ids])
    assert all(isinstance(records[k], Combination) for k in MO_IDS)
    np.testing.assert_allclose(coefficients.T @ rep.metric @ coefficients, np.eye(4), atol=1e-3)
    for column, irrep in zip(coefficients.T, ("A1", "A1", "E", "E")):
        np.testing.assert_allclose(rep.projector(irrep) @ column, column, atol=1e-3)


def test_cues_on_frame_boundaries():
    for scale in (1, 0.2):
        times = [cue[0] * scale * FPS for cue in CUES] + [CLIP_SECONDS * scale * FPS]
        assert times == sorted(set(times))
        assert all(abs(t - round(t)) < 1e-10 for t in times)
