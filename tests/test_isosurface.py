"""F2a: endpoint-inclusive, welded isosurfaces without rendering dependencies."""

from dataclasses import FrozenInstanceError
from time import perf_counter

import numpy as np
import pytest
from scipy.interpolate import RegularGridInterpolator

from physics_manim.core.isosurface import Mesh, enclosed_level, lobes, mesh, upsample


def grid(origin, step, shape):
    axes = [start + spacing * np.arange(n) for start, spacing, n in zip(origin, step, shape)]
    return axes, np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1)


def assert_winding(surface):
    points = surface.vertices[surface.triangles]
    faces = np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0])
    assert np.all(np.einsum("ij,ij->i", faces, surface.normals[surface.triangles].sum(axis=1)) > 0)
    np.testing.assert_allclose(np.linalg.norm(surface.normals, axis=1), 1, atol=1e-12)


def assert_closed(surface):
    edges = surface.triangles[:, [(0, 1), (1, 2), (2, 0)]].reshape(-1, 2)
    _, counts = np.unique(np.sort(edges, axis=1), axis=0, return_counts=True)
    assert np.all(counts == 2)
    # Each shared edge must also be traversed in opposite directions.
    directed = np.unique(edges, axis=0)
    np.testing.assert_array_equal(directed, np.unique(edges[:, ::-1], axis=0))


@pytest.mark.parametrize("analytic_gradient", [False, True])
def test_offset_sphere_area_normals_and_closed_mesh(analytic_gradient):
    centre = np.array((0.3, -0.2, 0.5))
    origin, step, radius = (-1.11, -1.57, -0.91), (0.05, 0.06, 0.07), 1.0
    axes, xyz = grid(origin, step, (59, 49, 43))
    values = 2 - np.linalg.norm(xyz - centre, axis=-1)

    def gradient(points):
        radial = points - centre
        return -radial / np.linalg.norm(radial, axis=-1, keepdims=True)

    surface = mesh(values, origin, step, 1, gradient=gradient if analytic_gradient else None)
    assert surface.sign == 1
    assert surface.area() == pytest.approx(4 * np.pi * radius**2, rel=0.01)
    assert np.all(np.einsum("ij,ij->i", surface.vertices - centre, surface.normals) > 0)
    assert_winding(surface)
    assert_closed(surface)
    assert len(np.unique(surface.vertices, axis=0)) == len(surface.vertices)
    assert np.unique(surface.triangles).size == len(surface.vertices)
    interpolated = RegularGridInterpolator(axes, values)(surface.vertices)
    np.testing.assert_allclose(interpolated, 1, atol=0.003)
    np.testing.assert_allclose(2 - np.linalg.norm(surface.vertices - centre, axis=1), 1, rtol=0.01)
    if analytic_gradient:
        expected = -gradient(surface.vertices)
        np.testing.assert_allclose(surface.normals, expected, atol=1e-12)


def p_field(points):
    return points[..., 2] * np.exp(-np.linalg.norm(points, axis=-1))


def p_gradient(points):
    radius = np.linalg.norm(points, axis=-1, keepdims=True)
    return np.exp(-radius) * (np.array((0, 0, 1)) - points[..., 2, None] * points / radius)


@pytest.mark.parametrize("gradient", [None, p_gradient])
def test_p_orbital_lobes_have_opposite_signs_and_outward_normals(gradient):
    origin, step = (-3, -3, -3), (0.075, 0.075, 0.075)
    _, xyz = grid(origin, step, (81, 81, 81))
    level = 0.25
    positive, negative = lobes(p_field(xyz), origin, step, level, gradient)
    for surface, sign in ((positive, +1), (negative, -1)):
        assert surface.sign == sign
        assert len(surface.triangles) > 0
        assert np.all(sign * surface.vertices[:, 2] > 0)
        assert np.all(
            np.einsum("ij,ij->i", surface.normals, -sign * p_gradient(surface.vertices)) > 0
        )
        np.testing.assert_allclose(sign * p_field(surface.vertices), level, rtol=0.01)
        assert_winding(surface)
        assert_closed(surface)
    assert positive.area() == pytest.approx(negative.area(), rel=1e-12)


@pytest.mark.parametrize("level", [1.0, 1.5])
def test_linear_field_both_signs_endpoints_and_origin_translation(level):
    origin, step, shape = np.zeros(3), (0.2, 0.3, 0.4), (6, 6, 6)
    _, xyz = grid(origin, step, shape)
    values = xyz[..., 0] / step[0] - 2.5
    offset = np.array((3, -7, 0.5))
    for surface, shifted in zip(
        lobes(values, origin, step, level), lobes(values, offset, step, level)
    ):
        assert len(surface.triangles) > 0
        assert surface.area() == pytest.approx(3)
        np.testing.assert_allclose(surface.vertices[:, 0], (2.5 + surface.sign * level) * step[0])
        np.testing.assert_allclose(
            surface.normals, np.tile((-surface.sign, 0, 0), (len(surface.vertices), 1))
        )
        assert np.all(surface.vertices >= origin)
        assert np.all(surface.vertices <= np.array(step) * (np.array(shape) - 1))
        np.testing.assert_allclose(shifted.vertices, surface.vertices + offset)
        np.testing.assert_allclose(shifted.normals, surface.normals)
        np.testing.assert_array_equal(shifted.triangles, surface.triangles)
        assert len(np.unique(surface.vertices, axis=0)) == len(surface.vertices)
        assert_winding(surface)


def test_grid_gradients_are_trilinearly_interpolated_with_axis_steps():
    origin, step = (0.2, -0.4, -1.3), (0.3, 0.7, 0.2)
    _, xyz = grid(origin, step, (6, 7, 11))
    values = xyz[..., 0] * xyz[..., 1] + 2 * xyz[..., 2]
    surface = mesh(values, origin, step, 0.4)
    gradient = np.column_stack(
        (surface.vertices[:, 1], surface.vertices[:, 0], np.full(len(surface.vertices), 2))
    )
    expected = -gradient / np.linalg.norm(gradient, axis=1, keepdims=True)
    np.testing.assert_allclose(surface.normals, expected, atol=1e-12)


def test_sphere_crossings_at_grid_samples_are_welded_without_degenerate_faces():
    origin, step = (-1.5, -1.5, -1.5), (0.25, 0.25, 0.25)
    _, xyz = grid(origin, step, (13, 13, 13))
    surface = mesh(2 - np.sum(xyz**2, axis=-1), origin, step, 1)
    assert_closed(surface)
    assert_winding(surface)
    assert len(np.unique(surface.vertices, axis=0)) == len(surface.vertices)


def test_zero_gradient_falls_back_to_an_incident_outward_face():
    _, xyz = grid((0, 0, 0), (1, 1, 1), (3, 3, 3))
    surface = mesh(xyz[..., 0], (0, 0, 0), (1, 1, 1), 0.5, gradient=np.zeros_like)
    assert_winding(surface)
    np.testing.assert_allclose(surface.normals[:, 0], -1)


@pytest.mark.parametrize(
    "shape,value,sign",
    [
        ((0, 3, 4), 0, 1),
        ((1, 3, 4), 2, 1),
        ((3, 3, 3), 0, 1),
        ((3, 3, 3), 2, 1),
        ((3, 3, 3), 1, 1),
        ((3, 3, 3), 2, -1),
    ],
)
def test_no_crossings_return_empty_mesh(shape, value, sign):
    surface = mesh(np.full(shape, value), (0, 0, 0), (1, 1, 1), 1, sign)
    assert surface.vertices.shape == surface.normals.shape == surface.triangles.shape == (0, 3)
    assert surface.vertices.dtype.kind == surface.normals.dtype.kind == "f"
    assert surface.triangles.dtype.kind in "iu"
    assert surface.sign == sign
    assert surface.area() == 0


def test_mesh_is_frozen():
    surface = mesh(np.zeros((2, 2, 2)), (0, 0, 0), (1, 1, 1), 1)
    assert isinstance(surface, Mesh)
    with pytest.raises(FrozenInstanceError):
        surface.sign = -1


@pytest.mark.parametrize(
    "kwargs,message",
    [
        ({"values": np.zeros((2, 2))}, "three-dimensional"),
        ({"values": np.full((2, 2, 2), np.nan)}, "finite"),
        ({"origin": (0, 0)}, "origin"),
        ({"origin": (0, np.inf, 0)}, "origin"),
        ({"step": (1, 0, 1)}, "step"),
        ({"step": (1, -1, 1)}, "step"),
        ({"step": (1, np.nan, 1)}, "step"),
        ({"step": 1}, "step"),
        ({"level": 0}, "level"),
        ({"level": -1}, "level"),
        ({"level": np.inf}, "level"),
        ({"level": np.nan}, "level"),
        ({"sign": 0}, "sign"),
        ({"sign": True}, "sign"),
    ],
)
def test_invalid_mesh_inputs(kwargs, message):
    arguments = {"values": np.zeros((2, 2, 2)), "origin": (0, 0, 0), "step": (1, 1, 1), "level": 1}
    arguments.update(kwargs)
    with pytest.raises(ValueError, match=message):
        mesh(**arguments)


@pytest.mark.parametrize("gradient", [lambda v: np.zeros(3), lambda v: v * np.nan])
def test_invalid_gradient_output(gradient):
    values = np.indices((2, 2, 2))[0]
    with pytest.raises(ValueError, match="gradient"):
        mesh(values, (0, 0, 0), (1, 1, 1), 0.5, gradient=gradient)


@pytest.mark.parametrize("factor", [1, 2, 3, np.int64(4)])
def test_upsample_preserves_samples_and_linear_fields(factor):
    rng = np.random.default_rng(123)
    values = rng.normal(size=(3, 4, 5))
    result = upsample(values, factor)
    assert result.shape == tuple((np.array(values.shape) - 1) * factor + 1)
    np.testing.assert_array_equal(result[::factor, ::factor, ::factor], values)
    _, xyz = grid((0, 0, 0), (1, 1, 1), values.shape)
    linear = xyz @ np.array((2, -3, 4)) + 7
    refined = upsample(linear, factor)
    _, fine_xyz = grid((0, 0, 0), (1 / factor,) * 3, refined.shape)
    np.testing.assert_allclose(refined, fine_xyz @ np.array((2, -3, 4)) + 7, atol=1e-12)
    # A mixed term distinguishes trilinear interpolation from tetrahedral interpolation.
    mixed = xyz[..., 0] * xyz[..., 1] * xyz[..., 2]
    np.testing.assert_allclose(upsample(mixed, factor), np.prod(fine_xyz, axis=-1), atol=1e-12)


@pytest.mark.parametrize("factor", [0, -1, 1.5, True])
def test_invalid_upsample_factor(factor):
    with pytest.raises(ValueError, match="factor"):
        upsample(np.zeros((2, 2, 2)), factor)


def test_upsample_empty_and_singleton_axes():
    assert upsample(np.empty((0, 2, 3)), 3).shape == (0, 2, 3)
    values = np.arange(6).reshape(1, 2, 3)
    result = upsample(values, 3)
    assert result.shape == (1, 4, 7)
    np.testing.assert_array_equal(result[::3, ::3, ::3], values)


def test_64_cubed_p_orbital_timing(record_property):
    origin, step = (-5, -5, -5), (10 / 63,) * 3
    _, xyz = grid(origin, step, (64, 64, 64))
    values = p_field(xyz)
    start = perf_counter()
    positive, negative = lobes(values, origin, step, 0.12)
    elapsed = perf_counter() - start
    record_property("meshing_seconds", elapsed)
    print(f"64^3 p orbital, both lobes with grid normals: {elapsed:.4f} s")
    assert len(positive.triangles) > 0 and len(negative.triangles) > 0
    assert elapsed < 2.0


def test_enclosed_level_scales_with_the_field_at_extreme_amplitudes():
    values = np.arange(1.0, 28.0).reshape(3, 3, 3)
    level = enclosed_level(values, 0.5)
    assert level == 22.0  # 27² + ... + 22² is the first sum past half of the total
    for k in (1e200, -1e-200, 1e-300):
        assert enclosed_level(k * values, 0.5) == pytest.approx(abs(k) * level, rel=1e-12)
    with pytest.raises(ValueError, match="vanish"):
        enclosed_level(np.zeros((2, 2, 2)), 0.5)
    with pytest.raises(ValueError, match="fraction"):
        enclosed_level(values, 1.0)
