"""Numerical validation of the F2b lecture catalogue, without a renderer."""

import runpy
from pathlib import Path

import numpy as np
import pytest
from scipy.ndimage import label

from physics_manim.core.isosurface import enclosed_level, lobes, mesh
from physics_manim.core.quantum_chem import (
    A0_ANGSTROM,
    AtomicOrbital,
    Grid,
    Orbital,
    evaluate,
    overlap,
    overlap_matrix,
)

GALLERY = runpy.run_path(str(Path(__file__).resolve().parents[1] / "examples" / "f2b_gallery.py"))
HYBRIDS = tuple(name for group in GALLERY["HYBRID_SETS"].values() for name in group)
MOLECULES = {
    "σss": ("", (1, 0)),
    "σss*": ("z", (1, 1)),
    "σpp": ("", (1, 2)),
    "σpp*": ("z", (2, 2)),
    "π": ("x", (1, 1)),
    "π*": ("xz", (2, 2)),
    "δ": ("xy", (2, 2)),
    "δ*": ("xyz", (4, 4)),
}
ALL_CASES = (*HYBRIDS, *MOLECULES)
HYBRID_AXES = np.array(
    [(0, 0, 1), (0, 0, -1)] + [(np.cos(t), np.sin(t), 0) for t in np.deg2rad([0, 120, 240])]
)


@pytest.fixture(scope="module")
def catalogue():
    cases = GALLERY["hybrid_cases"]() | GALLERY["molecular_cases"]()
    assert set(cases) == set(ALL_CASES)
    return cases


@pytest.fixture(scope="module")
def surfaces(catalogue):
    return {
        name: lobes(c.values, c.grid.origin, c.grid.step, c.level) for name, c in catalogue.items()
    }


@pytest.fixture(scope="module")
def points():
    return np.random.default_rng(20261108).uniform(-1.6, 1.6, (512, 3))


@pytest.fixture(scope="module")
def sphere():
    i = np.arange(6000) + 0.5
    z = 1 - 2 * i / len(i)
    phi = np.pi * (3 - np.sqrt(5)) * i
    radius = np.sqrt(1 - z**2)
    return np.column_stack((radius * np.cos(phi), radius * np.sin(phi), z))


@pytest.mark.parametrize("name", ALL_CASES)
def test_catalogue_normalization(name, catalogue):
    """Point 1: each catalogue orbital is normalized on its own and an independent grid."""
    case = catalogue[name]
    assert case.grid.integrate(abs(case.values) ** 2) == pytest.approx(1, abs=2e-3)
    fine = Grid.around(case.centres, padding_angstrom=3.0, step_angstrom=0.06)
    assert np.all(np.array(fine.step) < case.grid.step)
    assert np.all(np.array(fine.origin) < case.grid.origin)
    values = evaluate(case.orbital, fine.points())
    assert fine.integrate(abs(values) ** 2) == pytest.approx(1, abs=5e-3)


@pytest.mark.parametrize("group", GALLERY["HYBRID_SETS"])
def test_hybrid_analytic_gram_matrix(group, catalogue):
    """Points 1+2: the sp pair and sp2 triple have analytic identity Gram matrices."""
    orbitals = [catalogue[name].orbital for name in GALLERY["HYBRID_SETS"][group]]
    # overlap_matrix requires a grid; overlap supplies the exact same-centre metric.
    gram = np.array([[overlap(a, b) for b in orbitals] for a in orbitals])
    np.testing.assert_allclose(gram, np.eye(len(orbitals)), atol=1e-10, rtol=0)
    if group == "sp²":
        for orbital in orbitals:
            assert abs(overlap(orbital, GALLERY["SP2_LEFTOVER"])) <= 1e-10


@pytest.mark.parametrize("name,expected", list(zip(HYBRIDS, HYBRID_AXES)))
def test_hybrid_major_lobe_orientation(name, expected, catalogue, surfaces, sphere):
    """Point 3: the positive major lobe points along its label and exceeds the minor lobe."""
    case = catalogue[name]
    direction = sphere[np.argmax(evaluate(case.orbital, sphere))]
    assert direction @ expected >= np.cos(np.deg2rad(3))
    major, minor = evaluate(case.orbital, np.array([expected, -expected]))
    assert major > 0 > minor
    assert major > abs(minor)
    negative = surfaces[name][1]
    assert len(negative.vertices) > 0 and len(negative.triangles) > 0


def test_hybrid_axes_are_antiparallel_or_planar_120_degrees(catalogue):
    """Point 3: actual p-term axes form an antiparallel pair and a planar 120-degree triple."""
    axes = []
    for name in HYBRIDS:
        coefficients = {atom.m: c for atom, c in catalogue[name].orbital.terms if atom.l == 1}
        axis = np.array([coefficients.get(m, 0) for m in (1, -1, 0)])
        axes.append(axis / np.linalg.norm(axis))
    axes = np.array(axes)
    np.testing.assert_allclose(axes, HYBRID_AXES, atol=1e-10, rtol=0)
    assert axes[0] @ axes[1] == pytest.approx(-1, abs=1e-10)
    np.testing.assert_allclose(axes[2:, 2], 0, atol=1e-10, rtol=0)
    np.testing.assert_allclose(
        (axes[2:] @ axes[2:].T)[np.triu_indices(3, 1)], -0.5, atol=1e-10, rtol=0
    )


@pytest.mark.parametrize("n,l,m,antisymmetric", [(2, 1, 1, "x"), (3, 2, -2, "xy")])
def test_atomic_coordinate_mirror_nodes(n, l, m, antisymmetric, points):
    """Point 4: p_x and d_xy have exactly their specified antisymmetric coordinate mirrors."""
    orbital = AtomicOrbital((0, 0, 0), n, l, m, GALLERY["Z_P"] if l == 1 else GALLERY["D_Z"])
    values = evaluate(orbital, points)
    tolerance = 1e-10 * np.max(abs(values))
    odd = set()
    for axis, coordinate in enumerate("xyz"):
        mirrored = points.copy()
        mirrored[:, axis] *= -1
        reflected = evaluate(orbital, mirrored)
        is_odd = np.max(abs(values + reflected)) <= tolerance
        is_even = np.max(abs(values - reflected)) <= tolerance
        assert is_odd != is_even, coordinate
        if is_odd:
            odd.add(coordinate)
    assert odd == set(antisymmetric)


@pytest.mark.parametrize("name", MOLECULES)
def test_molecular_coordinate_mirrors(name, catalogue, points):
    """Points 5+6: every molecular coordinate mirror has the specified even or odd parity."""
    case = catalogue[name]
    values = evaluate(case.orbital, points)
    tolerance = 1e-10 * np.max(abs(values))
    odd = set()
    for axis, coordinate in enumerate("xyz"):
        mirrored = points.copy()
        mirrored[:, axis] *= -1
        reflected = evaluate(case.orbital, mirrored)
        is_odd = np.max(abs(values + reflected)) <= tolerance
        is_even = np.max(abs(values - reflected)) <= tolerance
        assert is_odd != is_even, coordinate
        if is_odd:
            odd.add(coordinate)
    assert odd == set(MOLECULES[name][0])


@pytest.mark.parametrize("name", MOLECULES)
def test_molecular_axial_rotations(name, catalogue, points):
    """Points 5+6: sigma is cylindrical, pi flips at 180 degrees, delta at 90 degrees."""
    orbital = catalogue[name].orbital
    angles = (
        (0.173, 1.234, 2.719)
        if name.startswith("σ")
        else (np.pi if name.startswith("π") else np.pi / 2,)
    )
    sign = 1 if name.startswith("σ") else -1
    values = evaluate(orbital, points)
    for angle in angles:
        c, s = np.cos(angle), np.sin(angle)
        rotation = np.array([(c, -s, 0), (s, c, 0), (0, 0, 1)])
        np.testing.assert_allclose(
            evaluate(orbital, points @ rotation.T),
            sign * values,
            atol=1e-10 * np.max(abs(values)),
            rtol=0,
        )


@pytest.mark.parametrize("name", ["δ", "δ*"])
def test_delta_circle_has_four_sign_changes(name, catalogue):
    """Points 5+6: a circle through atom A crosses the four delta angular sectors."""
    case = catalogue[name]
    angles = 0.123 + np.arange(720) * 2 * np.pi / 720
    circle = np.column_stack(
        (0.8 * np.cos(angles), 0.8 * np.sin(angles), np.full(720, case.centres[0][2]))
    )
    values = evaluate(case.orbital, circle)
    assert np.all(values != 0)
    signs = np.signbit(values)
    assert np.count_nonzero(signs != np.roll(signs, 1)) == 4


@pytest.mark.parametrize(
    "name,shell", [("σss", (1, 0, 0)), ("σpp", (2, 1, 0)), ("π", (2, 1, 1)), ("δ", (3, 2, -2))]
)
def test_molecular_parts_phases_and_normalization_constants(name, shell, catalogue, points):
    """Points 5+6: signed parts give positive sum/difference fits and unit-part coefficients."""
    case = catalogue[name]
    for index, part in enumerate(case.parts):
        assert len(part.terms) == 1
        atom, coefficient = part.terms[0]
        assert (atom.n, atom.l, atom.m) == shell
        phase = (-1) ** (atom.n - atom.l - 1)
        if index == 1:
            phase *= (-1) ** (atom.l + abs(atom.m))
        assert coefficient == pytest.approx(phase, abs=1e-12)
        assert overlap(part, part) == pytest.approx(1, abs=1e-12)

    raw = [evaluate(part, points) for part in case.parts]
    for suffix, sign in [("", 1), ("*", -1)]:
        target = evaluate(catalogue[name + suffix].orbital, points)
        combination = raw[0] + sign * raw[1]
        coefficient = np.dot(combination, target) / np.dot(combination, combination)
        assert coefficient > 0
        np.testing.assert_allclose(target, coefficient * combination, atol=1e-12, rtol=1e-10)

    # Use unit-norm sampled parts: finite-grid atomic norms are slightly different from one.
    norms = np.sqrt(np.diag(overlap_matrix(case.parts, case.grid)).real)
    parts = tuple(
        Orbital(tuple((atom, c / norm) for atom, c in part.terms))
        for part, norm in zip(case.parts, norms)
    )
    S = overlap(parts[0], parts[1], case.grid).real
    assert 0 < S < 1
    unit = [evaluate(part, points) for part in parts]
    for suffix, sign in [("", 1), ("*", -1)]:
        combination = unit[0] + sign * unit[1]
        target = evaluate(catalogue[name + suffix].orbital, points)
        coefficient = np.dot(combination, target) / np.dot(combination, combination)
        assert coefficient == pytest.approx(1 / np.sqrt(2 * (1 + sign * S)), rel=1e-9)
        np.testing.assert_allclose(target, coefficient * combination, atol=1e-12, rtol=1e-10)


@pytest.mark.parametrize(
    "name,point",
    [
        ("σss", (0, 0, 0)),
        ("σpp", (0, 0, 0)),
        ("π", (0.6, 0, 0)),
        ("δ", (0.6 / np.sqrt(2), 0.6 / np.sqrt(2), 0)),
    ],
)
def test_molecular_constructive_overlap(name, point, catalogue):
    """Points 5+6: facing bonding parts reinforce, while the antibonding midpoint cancels."""
    case = catalogue[name]
    values = np.array([evaluate(part, point) for part in case.parts])
    assert values[0] * values[1] > 0
    assert abs(evaluate(case.orbital, point)) > np.max(abs(values))
    assert abs(evaluate(catalogue[name + "*"].orbital, point)) <= 1e-12 * np.max(abs(values))


@pytest.mark.parametrize("name", ALL_CASES)
def test_catalogue_signed_isosurfaces(name, catalogue, surfaces):
    """Point 7: the enclosed-probability level produces every sign reached by the field."""
    case = catalogue[name]
    assert case.level == enclosed_level(case.values, GALLERY["ENCLOSED"])
    for sign, surface in zip((1, -1), surfaces[name]):
        expected = np.max(sign * case.values) > case.level
        assert bool(len(surface.vertices)) == expected
        assert bool(len(surface.triangles)) == expected
    if name in MOLECULES:
        counts = tuple(label(sign * case.values > case.level)[1] for sign in (1, -1))
        assert counts == MOLECULES[name][1]
        if name == "σss":
            assert case.values.min() >= -1e-12
            assert len(surfaces[name][1].triangles) == 0
        else:
            assert all(len(surface.triangles) > 0 for surface in surfaces[name])


@pytest.mark.parametrize("name", MOLECULES)
def test_molecular_atomic_centres(name, catalogue):
    """Point 8: both atomic parts sit at the specified H-H or C-C separation on z."""
    case = catalogue[name]
    R = GALLERY["HH_ANGSTROM"] if name.startswith("σss") else GALLERY["CC_ANGSTROM"]
    expected = ((0, 0, -R / 2), (0, 0, R / 2))
    assert case.centres == expected
    for part, centre in zip(case.parts, expected):
        assert part.terms
        assert all(
            isinstance(atom, AtomicOrbital) and atom.centre == centre for atom, _ in part.terms
        )


def test_atomic_mesh_coordinates_are_angstroms():
    """Point 8: an off-origin anisotropic 1s mesh preserves origin, steps and axis order."""
    centre = np.array((0.37, -0.41, 0.63))
    orbital = AtomicOrbital(tuple(centre), 1, 0, 0, 1)
    grid = Grid((-1.13, -1.91, -0.87), (0.04, 0.05, 0.06), (80, 65, 56))
    level = 0.2
    surface = mesh(evaluate(orbital, grid.points()), grid.origin, grid.step, level)
    assert len(surface.vertices) > 0 and len(surface.triangles) > 0
    assert np.linalg.norm(surface.vertices.mean(axis=0) - centre) < 0.02
    radius = -A0_ANGSTROM * np.log(level * np.sqrt(np.pi * A0_ANGSTROM**3))
    assert np.linalg.norm(surface.vertices - centre, axis=1).mean() == pytest.approx(
        radius, abs=max(grid.step)
    )


@pytest.mark.parametrize("name", ALL_CASES)
def test_density_and_meshes_are_invariant_under_global_phase(name, catalogue, surfaces, points):
    """Point 9: global sign preserves density and enclosed level, swapping signed meshes."""
    case = catalogue[name]
    negative = Orbital(tuple((atom, -c) for atom, c in case.orbital.terms))
    np.testing.assert_array_equal(
        abs(evaluate(negative, points)) ** 2, abs(evaluate(case.orbital, points)) ** 2
    )
    np.testing.assert_array_equal((-case.values) ** 2, case.values**2)
    assert enclosed_level(-case.values, GALLERY["ENCLOSED"]) == case.level
    swapped = lobes(-case.values, case.grid.origin, case.grid.step, case.level)
    for original, opposite in zip(surfaces[name], swapped[::-1]):
        assert original.sign == -opposite.sign
        np.testing.assert_array_equal(original.vertices, opposite.vertices)
        np.testing.assert_array_equal(original.triangles, opposite.triangles)


def test_symmetry_node_is_exact_zero(catalogue, points):
    """Points 5+6: delta-star vanishes on z=0 by symmetry, independently of isovalue."""
    case = catalogue["δ*"]
    plane = points.copy()
    plane[:, 2] = 0
    scale = np.max(abs(evaluate(case.orbital, points)))
    assert scale > 0
    assert np.max(abs(evaluate(case.orbital, plane))) <= 1e-12 * scale


def test_threshold_disconnection_is_not_a_node(catalogue):
    """Points 6+7: a high sigma-ss threshold disconnects lobes without a bond-axis node."""
    case = catalogue["σss"]
    midpoint = evaluate(case.orbital, (0, 0, 0))
    level = (midpoint + np.min(evaluate(case.orbital, case.centres))) / 2
    assert level > midpoint > 0
    assert label(case.values > level)[1] == 2
    segment = np.zeros((1001, 3))
    segment[:, 2] = np.linspace(case.centres[0][2], case.centres[1][2], len(segment))
    assert np.all(evaluate(case.orbital, segment) > 0)


def test_hidden_minor_lobe_is_enclosed_not_missing(catalogue, surfaces):
    """Points 3+7: beyond the 2s radial node, the sp(+z) negative (minor-lobe) mesh lies
    inside the sp(-z) major lobe. Inside the node both hybrids share the negative 2s core."""
    minor = surfaces["sp(+z)"][1]
    other = catalogue["sp(−z)"]
    assert len(minor.vertices) > 0 and len(minor.triangles) > 0
    node = 2 * A0_ANGSTROM / GALLERY["Z_S"] + max(other.grid.step)  # hydrogenic 2s node + 1 step
    outer = minor.vertices[np.linalg.norm(minor.vertices, axis=1) > node]
    assert len(outer) > len(minor.vertices) / 2
    values = evaluate(other.orbital, outer)
    assert np.all(values > other.level), (
        f"{np.count_nonzero(values <= other.level)}/{len(values)} negative-mesh vertices "
        "are outside the opposite major lobe"
    )
