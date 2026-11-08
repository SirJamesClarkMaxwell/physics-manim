"""Orbital geometry, offscreen rendering and opt-in F2a measurements.

Regenerate reports: F2A_REPORTS=1 and PYTEST_ADDOPTS="tests/test_gl_orbitals.py -q"
with ``uv run pytest``. ManimGL must receive no pytest command-line arguments.
"""

import os
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import numpy as np
import pytest
from manimlib import Camera, Group, Sphere

from physics_manim.core.isosurface import mesh
from physics_manim.core.quantum_chem import (
    AtomicOrbital,
    Grid,
    Orbital,
    bond_orbitals,
    evaluate,
    hybrid,
    overlap_matrix,
)
from physics_manim.gl import CombineOrbitals, Hybridize, MeshSurface, OrbitalSurface, ShowOrbital
from physics_manim.gl import orbitals as orbital_module


def sphere_mesh(centre, radius=1, sign=1):
    grid = Grid.around([centre], radius + 0.2, 0.075)
    values = radius**2 + 1 - np.sum((grid.points() - centre) ** 2, axis=-1)
    return mesh(sign * values, grid.origin, grid.step, 1, sign=sign)


def test_mesh_adapter_normals_affine_and_indices():
    source = sphere_mesh((1, 2, -1))
    surface = MeshSurface(source, scale=1.7, origin=(0.2, 0.4, 0.6), opacity=0.45)
    np.testing.assert_allclose(surface.get_points(), (source.vertices - surface.origin) * 1.7)
    np.testing.assert_allclose(surface.get_unit_normals(), source.normals, atol=4e-5)
    np.testing.assert_array_equal(surface.triangle_indices, source.triangles.ravel())
    assert surface.shader_folder == "surface" and surface.depth_test
    np.testing.assert_allclose(surface.data["rgba"][:, 3], 0.45)
    rgba = np.tile((0.1, 0.2, 0.3, 0.45), (len(source.vertices), 1))
    rgba[:, 0] = np.linspace(0, 1, len(rgba))
    surface.set_rgba_array(rgba)
    np.testing.assert_allclose(surface.data["rgba"], rgba, atol=1e-7)


def test_adapter_rejects_invalid_mesh_and_mapping():
    from dataclasses import replace

    source = sphere_mesh((0, 0, 0))
    for invalid in (
        replace(source, normals=np.zeros_like(source.normals)),
        replace(source, triangles=np.array([[0, 1, len(source.vertices)]])),
        replace(source, triangles=np.array([[0.0, 1.0, 2.0]])),
    ):
        with pytest.raises(ValueError, match="mesh"):
            MeshSurface(invalid)
    for options in ({"scale": 0}, {"scale": np.inf}, {"origin": (0, np.nan, 0)}):
        with pytest.raises(ValueError):
            MeshSurface(source, **options)


def test_b2_offscreen():
    camera = Camera(resolution=(960, 540), samples=4)
    with camera.ctx:
        control = MeshSurface(sphere_mesh((-2.4, 0, 0), 0.65), color="#88CC88")
        atom = Sphere(radius=0.48, color="#FFFFFF", resolution=(31, 61))
        positive = MeshSurface(sphere_mesh((-0.45, 0, 0)), color="#3399FF", opacity=0.45)
        negative = MeshSurface(
            sphere_mesh((0.45, 0.2, 0.3), sign=-1), color="#FF8833", opacity=0.45
        )
        group = Group(control, atom, positive, negative).apply_depth_test()
        for name, orientation in {
            "front": (0, 0),
            "back": (0, 180),
            "side": (90, 90),
            "oblique": (-35, 65),
        }.items():
            camera.frame.reorient(*orientation)
            for surface in (positive, negative):
                surface.sort_faces_back_to_front(camera.frame.get_implied_camera_location())
            camera.capture(group)
            picture = camera.get_image()
            pixels = np.asarray(picture)[..., :3].astype(int)
            assert np.count_nonzero(pixels.max(axis=-1) > 30) > 3000
            assert np.count_nonzero(pixels[..., 2] > pixels[..., 0] + 40) > 200
            assert np.count_nonzero(pixels[..., 0] > pixels[..., 2] + 40) > 200
            if os.environ.get("F2A_REPORTS") == "1":
                picture.save(Path("reports") / f"B2-{name}.png")


def carbon(centre=(0, 0, 0), direction=(1, 0, 0)):
    return hybrid(centre, 2, direction, z_s=3.217, z_p=3.136)


def test_remesh_keeps_lobes_style_and_handles_empty_geometry():
    orbital = carbon()
    grid = Grid.around([(0, 0, 0)], 2.5, 0.15)
    mob = OrbitalSurface(orbital, grid, 0.12, opacity=0.4, origin=(0.2, 0, 0), scale=1.3)
    positive, negative = mob.positive, mob.negative
    positive.set_color("#22AA66")
    rgba = positive.data["rgba"][0].copy()
    mob.set_orbital(Orbital(()))
    assert not positive.has_points() and not negative.has_points()
    mob.set_orbital(carbon(direction=(0, 1, 0)))
    assert mob.positive is positive and mob.negative is negative
    np.testing.assert_allclose(positive.data["rgba"], np.tile(rgba, (len(positive.data), 1)))
    for surface in (positive, negative):
        assert surface.has_points()
        np.testing.assert_allclose(surface.get_unit_normals(), surface.mesh.normals, atol=4e-5)
    old = mob.orbital
    with pytest.raises(ValueError, match="real orbital"):
        mob.set_orbital(Orbital(tuple((a, 1j * c) for a, c in orbital.terms)))
    assert mob.orbital is old


def test_semantic_animations_remesh_normalized_fields():
    grid = Grid.around([(-0.7725, 0, 0), (0.7725, 0, 0)], 2.5, 0.18)
    target = carbon((-0.7725, 0, 0))
    start = Orbital(((target.terms[0][0], 1),))
    mob = OrbitalSurface(start, grid, 0.1, opacity=0.6)
    surfaces = tuple(mob.submobjects)
    for animation in (
        ShowOrbital(mob),
        Hybridize(mob, target),
    ):
        animation.begin()
        for t in (0, 0.25, 0.5, 0.75, 1):
            animation.interpolate(t)
            assert overlap_matrix([mob.orbital], grid)[0, 0] == pytest.approx(1, abs=1e-3)
        animation.finish()
    assert mob.positive.get_opacity() == pytest.approx(0.6)
    other = carbon((0.7725, 0, 0), (-1, 0, 0))
    for antibonding in (False, True):
        mob.set_orbital(target)
        animation = CombineOrbitals(mob, other, antibonding=antibonding)
        animation.begin()
        for t in (0, 0.5, 1):
            animation.interpolate(t)
            assert overlap_matrix([mob.orbital], grid)[0, 0] == pytest.approx(1, abs=1e-3)
        animation.finish()
        midpoint = evaluate(mob.orbital, (0, 0, 0))
        assert abs(midpoint) < 1e-10 if antibonding else abs(midpoint) > 0.01
    assert tuple(mob.submobjects) == surfaces


@pytest.mark.parametrize("n,l,m", [(2, 1, 1), (3, 2, -2), (2, 0, 0), (2, 1, 0)])
def test_combine_orbitals_ends_on_the_bond_constructor(n, l, m):
    a, b = np.array((-0.7, 0, 0)), np.array((0.7, 0, 0))
    grid = Grid.around([a, b], 2.5, 0.18)
    bond = bond_orbitals(
        AtomicOrbital(a, n, l, m, 3.136), AtomicOrbital(b, n, l, m, 3.136), (0, 1, 1), grid
    )
    points = grid.points()
    for antibonding, target in ((False, bond.bonding), (True, bond.antibonding)):
        mob = OrbitalSurface(bond.first, grid, 0.1)
        animation = CombineOrbitals(mob, bond.second, antibonding=antibonding)
        animation.begin()
        animation.interpolate(1)
        animation.finish()
        field, expected = evaluate(mob.orbital, points), evaluate(target, points)
        np.testing.assert_allclose(field, expected, rtol=0, atol=1e-9 * np.abs(expected).max())


def test_changing_topology_uploads_to_existing_camera():
    grid = Grid.around([(0, 0, 0)], 2.5, 0.15)
    mob = OrbitalSurface(carbon(), grid, 0.1)
    camera = Camera(resolution=(320, 180))
    with camera.ctx:
        camera.capture(mob)
        before = np.asarray(camera.get_image()).copy()
        mob.set_orbital(Orbital(()))
        camera.capture(mob)
        assert np.asarray(camera.get_image())[..., :3].max() == 0
        mob.set_orbital(carbon(direction=(0, 1, 0)))
        camera.capture(mob)
        after = np.asarray(camera.get_image())
        assert np.count_nonzero(before != after) > 100


@pytest.mark.skipif(os.environ.get("F2A_REPORTS") != "1", reason="opt-in offline measurement")
def test_full_frame_measurement():
    grid = Grid((-2.5,) * 3, (5 / 63,) * 3, (64,) * 3)
    directions = [(1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)]
    targets = [carbon(direction=u) for u in directions]
    mobs = [OrbitalSurface(h, grid, 0.1) for h in targets]
    camera = Camera(resolution=(960, 540), samples=4)
    group = Group(*mobs)
    rows = []
    timings = {}
    original_evaluate, original_lobes = orbital_module.evaluate, orbital_module.lobes
    original_set_mesh = MeshSurface.set_mesh

    def timed_evaluate(orbital, points):
        start = perf_counter()
        result = original_evaluate(orbital, points)
        key = "field" if points.ndim == 4 else "normals"
        timings[key] += perf_counter() - start
        return result

    def timed_lobes(*args, **kwargs):
        start, normals = perf_counter(), timings["normals"]
        result = original_lobes(*args, **kwargs)
        timings["mesh"] += perf_counter() - start - (timings["normals"] - normals)
        return result

    def timed_set_mesh(surface, source):
        start = perf_counter()
        result = original_set_mesh(surface, source)
        timings["adapter"] += perf_counter() - start
        return result

    with camera.ctx:
        for frame in range(22):
            timings = dict.fromkeys(("field", "mesh", "normals", "adapter"), 0.0)
            start = perf_counter()
            with (
                patch.object(orbital_module, "evaluate", timed_evaluate),
                patch.object(orbital_module, "lobes", timed_lobes),
                patch.object(MeshSurface, "set_mesh", timed_set_mesh),
            ):
                for mob, target in zip(mobs, targets):
                    t = (frame % 11) / 10
                    coeffs = [c * t if a.l else 1 - t / 2 for a, c in target.terms]
                    coeffs = np.array(coeffs) / np.linalg.norm(coeffs)
                    mob.set_orbital(
                        Orbital(tuple((a, c) for (a, _), c in zip(target.terms, coeffs)))
                    )
            sort_start = perf_counter()
            for mob in mobs:
                for surface in mob.submobjects:
                    surface.sort_faces_back_to_front(camera.frame.get_implied_camera_location())
            timings["sort"] = perf_counter() - sort_start
            render_start = perf_counter()
            camera.capture(group)
            camera.ctx.finish()
            timings["upload_render"] = perf_counter() - render_start
            timings["total"] = perf_counter() - start
            if frame >= 2:
                rows.append(timings.copy())
        gpu = camera.ctx.info["GL_RENDERER"]
    lines = [
        "# F2a — pełna aktualizacja klatki",
        "",
        f"GPU: {gpu}. Windows, Python 3.13, manimgl 1.7.2, NumPy marching tetrahedra.",
        "4 orbitale C 2s → sp³; każdy na siatce 64³, pudełko ±2,5 Å, izowartość 0,1.",
        "Każda klatka liczy nowe pole, mesh obu znaków, normalne z różnic centralnych",
        "evaluate, bufory Surface, sortowanie, upload i render 960×540 MSAA 4.",
        "Synchronizacja GPU ctx.finish(); bez kodowania wideo i odczytu PNG.",
        "20 klatek pomiarowych po 2 rozgrzewkowych; bez cache pól i meshy.",
        "",
        "| Etap | Mediana [ms] | p95 [ms] |",
        "|---|---:|---:|",
    ]
    for key, label in (
        ("field", "Pole"),
        ("mesh", "Mesh bez normalnych"),
        ("normals", "Normalne — ewaluacje gradientu"),
        ("adapter", "Bufory CPU Surface"),
        ("sort", "Sortowanie"),
        ("upload_render", "Upload + render GPU"),
        ("total", "Pełna klatka"),
    ):
        values = [r[key] * 1000 for r in rows]
        lines.append(f"| {label} | {np.median(values):.2f} | {np.percentile(values, 95):.2f} |")
    median, p95 = (
        np.median([r["total"] for r in rows]),
        np.percentile([r["total"] for r in rows], 95),
    )
    lines += [
        "",
        f"Próg ≤1 s/klatkę: {'SPEŁNIONY' if p95 <= 1 else 'NIESPEŁNIONY'} (mediana {median:.3f} s, p95 {p95:.3f} s).",
        "Czasy etapów nie sumują się dokładnie do całości (obsługa Pythona i pomiaru).",
        "Mesh obejmuje także interpolację przecięć i końcową normalizację normalnych;",
        "wiersz normalnych mierzy sześć ewaluacji pola na wierzchołkach każdego płata.",
    ]
    Path("reports/F2a-frame.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert p95 <= 1
