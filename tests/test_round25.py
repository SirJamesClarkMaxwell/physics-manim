"""Round 25: reviewer reproductions through the production paths."""

from dataclasses import replace
from unittest.mock import MagicMock

import numpy as np
import pytest
from manimlib import Camera

from physics_manim.core import config as cfg
from physics_manim.core.quantum_chem import AtomicOrbital, orbitals_from_config, overlap
from physics_manim.core.style import OrbitalStyle
from physics_manim.gl import Structure
from physics_manim.studio.app import Studio
from physics_manim.studio.document import Document
from physics_manim.studio.viewport import Viewport


def scene(source="water.xyz"):
    return cfg.SceneConfig(cfg.Source.from_file(f"examples/data/{source}"))


def test_studio_shader_does_not_escape_to_films():
    config = scene()
    existing = Structure.from_config(config)
    view = Viewport(Camera(resolution=(320, 180)))
    view.show(config)
    view.render()
    for film in (existing, Structure.from_config(config)):
        assert all(
            "studio_orthographic" not in str(m.shader_code_replacements) for m in film.get_family()
        )
        view.camera.capture(film)
        assert all(
            "studio_orthographic" not in m.shader_wrapper.program
            for m in film.family_members_with_points()
        )


@pytest.mark.parametrize("model", ["slater", "hydrogenic"])
def test_same_centre_radial_overlap_and_combination(model):
    from scipy.integrate import quad

    from physics_manim.core.quantum_chem import radial

    a = AtomicOrbital((0, 0, 0), 1, 0, 0, 1, "slater")
    b = AtomicOrbital((0, 0, 0), 2, 0, 0, 1, model)
    expected = (
        0.48384982573494933
        if model == "slater"
        else quad(
            lambda r: radial(1, 0, 1, r, "slater") * radial(2, 0, 1, r, model) * r * r, 0, np.inf
        )[0]
    )
    assert overlap(a, b) == pytest.approx(expected, abs=1e-10)
    assert overlap(a, replace(b, l=1)) == 0
    config = replace(
        scene(),
        orbitals=(
            cfg.Hydrogenic("a", 0, 1, 0, 0, 1, "slater"),
            cfg.Hydrogenic("b", 0, 2, 0, 0, 1, model),
            cfg.Combination("sum", (("a", 1), ("b", 1))),
        ),
    )
    total = orbitals_from_config(config)["sum"]
    assert overlap(total, total) == pytest.approx(1, abs=1e-10)


@pytest.mark.parametrize("operation,value", [("rotate", "90"), ("scale", "2")])
def test_selected_periodic_images_transform(operation, value):
    studio = Studio()
    studio.document = Document(scene("diamond.vasp"))
    studio.selection = {0, 1}
    studio.hits = [(0, (0, 0, 0)), (1, (-1, 0, 0))]
    studio.view = Viewport(Camera(resolution=(320, 180)))
    studio.view.show(studio.document.config)
    studio.view_box = (0, 0, 320, 180)
    assert studio.begin_transform(operation, (100, 100), 2 if operation == "rotate" else None)
    np.testing.assert_allclose(studio.modal.pivot, (-1.337625, 0.445875, 0.445875))
    studio.modal.text = value
    studio.preview_transform((100, 100))
    assert studio.finish_transform()
    if operation == "rotate":
        np.testing.assert_allclose(
            studio.document.config.structure().site(0).position, (-0.89175, 1.7835, 0), atol=1e-9
        )
    else:
        np.testing.assert_allclose(
            studio.document.config.structure().site(0).position,
            (1.337625, -0.445875, -0.445875),
            atol=1e-9,
        )
    assert studio.document.undo()
    studio.hits.append((0, (1, 0, 0)))
    assert studio.begin_transform(operation, (100, 100), 2 if operation == "rotate" else None)
    studio.modal.text = value
    studio.preview_transform((100, 100))
    assert not studio.modal.valid
    assert "conflict" in studio.message.lower()
    assert not studio.finish_transform()


def test_pair_normalization_uses_preview_grid(monkeypatch):
    from physics_manim.core import quantum_chem as qc

    seen = []
    original = qc.overlap_matrix

    def record(orbitals, grid):
        seen.append(int(np.prod(grid.shape)))
        return original(orbitals, grid)

    monkeypatch.setattr(qc, "overlap_matrix", record)
    centers = (cfg.OrbitalCenter(site=0, n=3, z=1.1), cfg.OrbitalCenter(site=1, n=3, z=1))
    config = replace(
        scene("nacl.vasp"),
        orbitals=(cfg.PresetOrbital("sigma", "sigma*", centers, radial="slater"),),
    )
    view = Viewport(Camera(resolution=(160, 90)))
    view.orbital_preview = {"sigma"}
    view.show(config)
    assert seen and max(seen) <= 30000
    preview = view.structure.orbitals["sigma"]
    seen.clear()
    view.orbital_preview.clear()
    view.show(config)
    assert max(seen) > 1000000
    assert view.structure.orbitals["sigma"] is not preview


def test_translucent_orbital_preserves_atom_rim():
    view = Viewport(Camera(resolution=(320, 180)))
    config = scene()
    view.show(config)
    view.frame.set_height(6)

    def gold():
        view.set_selection({0})
        view.render()
        rgb = np.asarray(view.camera.get_image())[:, :, :3].astype(float)
        return np.count_nonzero(
            (rgb[:, :, 0] > 170) & (rgb[:, :, 1] > 85) & (rgb[:, :, 1] < 160) & (rgb[:, :, 2] < 65)
        )

    before = gold()
    config = replace(
        config,
        orbitals=(
            cfg.PresetOrbital("s", "s", (cfg.OrbitalCenter(site=0, n=1, z=0.5),), radial="slater"),
        ),
        style=cfg.StyleLayer(orbitals={"s": OrbitalStyle(opacity=0.1)}),
    )
    view.show(config)
    after = gold()
    assert before >= 90
    assert after >= 0.8 * before, (before, after)


@pytest.mark.parametrize("projection", ["orthographic", "perspective"])
def test_film_frame_only_in_perspective(projection, monkeypatch):
    from physics_manim.studio import overlays

    monkeypatch.setattr(overlays, "_u32", lambda c: 0)
    monkeypatch.setattr(overlays.imgui, "get_font_size", lambda: 16)
    studio = Studio()
    studio.view = Viewport(Camera(resolution=(320, 180)))
    studio.view.projection = projection
    studio.view_box = (0, 0, 800, 600)
    studio.view.camera.extent = (14.222222, 10.666667)
    draw = MagicMock()
    studio.film_frame(draw)
    if projection == "orthographic":
        draw.add_rect.assert_not_called()
        assert draw.add_text.call_args.args[-1] == "film frame: switch to perspective"
    else:
        draw.add_rect.assert_called_once()
        assert draw.add_text.call_args.args[-1] == "film"


@pytest.mark.parametrize("model", ["slater", "hydrogenic"])
@pytest.mark.parametrize("nx", [2, 8, 9, 17])
def test_grid_evaluation_and_slab_metric_match_direct_quadrature(model, nx):
    from physics_manim.core.quantum_chem import (
        Grid,
        Orbital,
        evaluate,
        overlap_matrix,
        radial,
        real_ylm,
    )

    grid = Grid((-0.8, -0.7, -0.6), (0.2, 0.3, 0.4), (nx, 6, 7))
    atoms = [
        AtomicOrbital((0.1, 0.2, 0.3), 3, l, m, 2.5, model)
        for l, m in [(0, 0), (1, -1), (1, 0), (1, 1), (2, 1)]
    ]
    points = grid.points()
    fields = [
        radial(a.n, a.l, a.z, np.linalg.norm(points - a.centre, axis=-1), model)
        * real_ylm(a.l, a.m, points - a.centre)
        for a in atoms
    ]
    for a, expected in zip(atoms, fields):
        np.testing.assert_allclose(evaluate(a, grid), expected, atol=1e-14)
    orbital = Orbital(tuple((a, 1j if i % 2 else 1.0) for i, a in enumerate(atoms)))
    expected = sum(c * f for (_, c), f in zip(orbital.terms, fields))
    np.testing.assert_allclose(evaluate(orbital, grid), expected, atol=1e-14)
    basis = [orbital, atoms[0]]
    sampled = [expected, fields[0]]
    reference = [[grid.integrate(a.conj() * b) for b in sampled] for a in sampled]
    np.testing.assert_allclose(overlap_matrix(basis, grid), reference, atol=1e-14)
