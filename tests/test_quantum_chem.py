"""F2a orbital acceptance, including optional read-only Defect-Studio reference data."""

import base64
from dataclasses import FrozenInstanceError, replace
from pathlib import Path

import numpy as np
import pytest
import yaml
from ase import Atoms
from ase.build import bulk, molecule
from ase.io import write
from numpy.polynomial.legendre import leggauss
from scipy.integrate import quad

from physics_manim.core.config import (
    BondOrbital,
    Combination,
    Hybrid,
    Hydrogenic,
    SceneConfig,
    Source,
    Substitution,
    Towards,
    Vacancy,
    load,
    save,
)
from physics_manim.core.quantum_chem import (
    A0_ANGSTROM,
    AtomicOrbital,
    Grid,
    Orbital,
    bond_orbitals,
    directions_to_neighbours,
    evaluate,
    hybrid,
    hybrids,
    lowdin,
    normalize,
    orbitals_from_config,
    oriented,
    overlap,
    overlap_matrix,
    radial,
    real_ylm,
    z_eff,
)
from physics_manim.core.structure import Structure

DS_ELEMENTS = Path(
    "D:/STUDIA/Fizyka/02_Master-Studies/Defect-Studio-mgr/install/app/assets/atoms/elements"
)
TETRAHEDRON = np.array([(1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)]) / np.sqrt(3)


def carbon_hybrid(centre, direction, kind="sp3"):
    return hybrid(centre, 2, direction, kind, z_eff("C", 2, 0), z_eff("C", 2, 1))


def hybrid_axis(orbital):
    coefficients = {atom.m: coefficient for atom, coefficient in orbital.terms if atom.l == 1}
    vector = np.array([coefficients.get(m, 0) for m in (1, -1, 0)])
    return vector / np.linalg.norm(vector)


def angle(first, second):
    return np.degrees(np.arccos(np.clip(np.dot(first, second), -1, 1)))


@pytest.fixture(scope="module")
def vacancy_case():
    # Same 3x3x3 conventional supercell as test_core.diamond, with a central vacancy.
    structure = Structure.from_ase(bulk("C", "diamond", a=3.567, cubic=True).repeat((3, 3, 3)))
    site = structure.nearest(structure.centre())
    structure = structure.with_vacancy(site)
    neighbours = structure.neighbor_shells(site, 1)[0].neighbors
    orbitals = [
        carbon_hybrid(
            structure.site(neighbour.id).position,
            structure.bond_vector(neighbour.id, site, tuple(-s for s in neighbour.shift)),
        )
        for neighbour in neighbours
    ]
    return structure, site, neighbours, orbitals


@pytest.mark.parametrize("symbol", ["C", "N"])
@pytest.mark.parametrize("l", [0, 1])
def test_radial_normalization(symbol, l):
    z = z_eff(symbol, 2, l)
    integral, _ = quad(lambda r: radial(2, l, z, r) ** 2 * r**2, 0, np.inf, epsabs=1e-10)
    assert integral == pytest.approx(1, abs=1e-6)
    assert radial(2, l, z, 1e-9) > 0


def test_hydrogen_ground_state_and_general_laguerre():
    r = np.array([0, 0.1, 1.0])
    np.testing.assert_allclose(radial(1, 0, 1, r), 2 * A0_ANGSTROM**-1.5 * np.exp(-r / A0_ANGSTROM))
    for n in range(1, 7):
        for l in range(n):
            integral, _ = quad(lambda r, n=n, l=l: radial(n, l, 1, r) ** 2 * r**2, 0, np.inf)
            assert integral == pytest.approx(1, abs=1e-6)


@pytest.mark.parametrize("symbol", ["C", "N"])
@pytest.mark.parametrize("l", [0, 1])
def test_ds_radial_samples(symbol, l):
    path = DS_ELEMENTS / f"{symbol}.atom.yaml"
    if not path.exists():
        pytest.skip("Defect-Studio element bundles are not available")
    bundle = yaml.safe_load(path.read_text(encoding="utf-8"))
    sample = next(row for row in bundle["radial_orbitals"] if row["n"] == 2 and row["l"] == l)
    assert sample["method"] == "hydrogen_like"
    assert sample["data_format"] == "float32_little_endian"
    grid = sample["grid"]
    radii_angstrom = np.linspace(grid["r_min"], grid["r_max"], grid["n_points"])
    ds_samples = np.frombuffer(base64.b64decode(sample["samples_base64"]), dtype="<f4").astype(
        float
    )
    assert len(ds_samples) == grid["n_points"] == sample["sample_count"]
    # The radial norm with dr in Å is one: samples are Å^-3/2, not a0^-3/2.
    assert np.trapezoid(ds_samples**2 * radii_angstrom**2, radii_angstrom) == pytest.approx(
        1, abs=1e-6
    )
    ds_to_angstrom = 1.0  # Explicit unit conversion: DS already uses Å^-3/2.
    reference = -ds_samples * ds_to_angstrom  # DS's global radial phase is reversed.
    values = radial(2, l, sample["zeff"], radii_angstrom)
    assert np.max(np.abs(values - reference)) <= 1e-4 * np.max(np.abs(reference))


def test_charge_table_and_unknown_shell():
    assert z_eff("C", 2, 0) == 3.2166
    assert z_eff("C", 2, 1) == 3.1358
    assert z_eff("N", 2, 0) == 3.8474
    assert z_eff("N", 2, 1) == 3.834
    for symbol, n, l in [("C", 3, 0), ("Mg", 3, 1), ("C", 30, 25)]:
        with pytest.raises(ValueError, match="no tabulated Z_eff.*supply Z explicitly"):
            z_eff(symbol, n, l)


@pytest.mark.parametrize(
    "symbol,n,l,value",
    [
        ("C", 2, 0, 3.2166),
        ("C", 2, 1, 3.1358),
        ("N", 2, 1, 3.8340),
        ("Na", 3, 0, 2.5074),
        ("Cl", 3, 1, 6.1161),
        ("Cu", 4, 0, 5.8424),
        ("Rn", 6, 1, 16.0758),
    ],
)
def test_published_clementi_charges(symbol, n, l, value):
    assert z_eff(symbol, n, l) == value


def test_charge_table_contains_h_through_rn():
    from ase.data import chemical_symbols

    bundled = Path(__file__).parents[1] / "src/physics_manim/core/data/zeff.yaml"
    table = yaml.safe_load(bundled.read_text(encoding="utf-8"))
    assert set(table) == set(chemical_symbols[1:87])
    assert sum(map(len, table.values())) == 810


def test_matching_ds_elements_charges():
    if not DS_ELEMENTS.exists():
        pytest.skip("Defect-Studio element bundles are not available")
    for symbol in ("H", "B", "C", "N", "O", "F", "Mg", "Al", "Si", "P", "S", "Cl", "Ti"):
        bundle = yaml.safe_load((DS_ELEMENTS / f"{symbol}.atom.yaml").read_text(encoding="utf-8"))
        for row in bundle["radial_orbitals"]:
            if (symbol, row["orbital"]) == ("Mg", "3p"):
                continue  # DS includes an unoccupied shell outside Clementi's table.
            assert z_eff(symbol, row["n"], row["l"]) == pytest.approx(row["zeff"], abs=0.01)


def test_real_harmonics_orthonormal():
    cos_theta, weights = leggauss(16)
    phi = np.arange(40) * 2 * np.pi / 40
    xyz = np.stack(
        np.broadcast_arrays(
            np.sqrt(1 - cos_theta[:, None] ** 2) * np.cos(phi),
            np.sqrt(1 - cos_theta[:, None] ** 2) * np.sin(phi),
            cos_theta[:, None] * np.ones_like(phi),
        ),
        axis=-1,
    )
    fields = np.array([real_ylm(l, m, xyz) for l in range(5) for m in range(-l, l + 1)])
    gram = np.einsum("aij,bij,i->ab", fields, fields, weights) * (2 * np.pi / len(phi))
    np.testing.assert_allclose(gram, np.eye(25), atol=1e-6)


def test_real_harmonics_cartesian_signs_and_origin():
    scale = np.sqrt(3 / (4 * np.pi))
    for m, axis in [(1, 0), (-1, 1), (0, 2)]:
        assert real_ylm(1, m, np.eye(3)[axis]) == pytest.approx(scale)
        assert real_ylm(1, m, -np.eye(3)[axis]) == pytest.approx(-scale)
    x, y, z = np.array([1, 2, 3]) / np.sqrt(14)
    dscale = np.sqrt(15 / (4 * np.pi))
    assert real_ylm(2, -2, (x, y, z)) == pytest.approx(dscale * x * y)
    assert real_ylm(np.int64(2), np.int64(-2), (x, y, z)) == pytest.approx(dscale * x * y)
    assert real_ylm(2, -1, (x, y, z)) == pytest.approx(dscale * y * z)
    assert real_ylm(2, 1, (x, y, z)) == pytest.approx(dscale * x * z)
    assert real_ylm(0, 0, np.zeros(3)) == pytest.approx(1 / np.sqrt(4 * np.pi))
    for l in range(1, 5):
        for m in range(-l, l + 1):
            assert real_ylm(l, m, np.zeros(3)) == 0


def test_grid_contract_and_trapezoid():
    grid = Grid((2, -1, 4), (0.2, 0.3, 0.4), (4, 5, 6))
    points = grid.points()
    assert points.shape == (4, 5, 6, 3)
    np.testing.assert_allclose(points[0, 0, 0], grid.origin)
    np.testing.assert_allclose(points[-1, -1, -1], (2.6, 0.2, 6.0))
    np.testing.assert_allclose(points[1, 2, 3], (2.2, -0.4, 5.2))
    volume = 0.6 * 1.2 * 2.0
    assert grid.integrate(np.ones(grid.shape)) == pytest.approx(volume)
    assert grid.integrate(points[..., 0]) == pytest.approx(2.3 * volume)
    around = Grid.around([(1, 2, 3), (1.5, 4, -1)], 0.4, 0.3)
    np.testing.assert_allclose(around.points()[0, 0, 0], (0.6, 1.6, -1.4))
    np.testing.assert_allclose(around.points()[-1, -1, -1], (1.9, 4.4, 3.4))
    assert np.all(np.array(around.step) <= 0.3)
    with pytest.raises(ValueError, match="field shape"):
        grid.integrate(np.ones((2, 2, 2)))
    with pytest.raises(FrozenInstanceError):
        grid.origin = (0, 0, 0)


def test_atomic_evaluation_and_exact_overlap():
    origin = (0, 0, 0)
    basis = [
        AtomicOrbital(origin, n, l, m, 2)
        for n in range(1, 4)
        for l in range(n)
        for m in range(-l, l + 1)
    ]
    S = [[overlap(a, b) for b in basis] for a in basis]
    np.testing.assert_allclose(S, np.eye(len(basis)), atol=1e-14)
    atom = AtomicOrbital((1, 2, 3), 2, 1, 1, 2)
    point = np.array([1.2, 2.1, 2.9])
    offset = point - atom.centre
    expected = radial(2, 1, 2, np.linalg.norm(offset)) * real_ylm(1, 1, offset)
    assert evaluate(atom, point) == pytest.approx(expected)
    assert evaluate(Orbital(((atom, 2j),)), point) == pytest.approx(2j * expected)
    assert overlap(Orbital(((atom, 2j),)), atom) == -2j
    with pytest.raises(FrozenInstanceError):
        atom.z = 3


def test_tetrahedral_hybrids_analytic_and_numeric():
    orbitals = [carbon_hybrid((0, 0, 0), direction) for direction in TETRAHEDRON]
    analytic = np.array([[overlap(a, b) for b in orbitals] for a in orbitals])
    np.testing.assert_allclose(analytic, np.eye(4), atol=1e-6)
    for i, orbital in enumerate(orbitals):
        np.testing.assert_allclose(hybrid_axis(orbital), TETRAHEDRON[i], atol=1e-14)
        for j in range(i):
            assert angle(hybrid_axis(orbital), hybrid_axis(orbitals[j])) == pytest.approx(
                109.47, abs=0.01
            )
        # Where carbon bonds (outside the 2s node), the large positive lobe points along +u.
        directions = np.vstack((TETRAHEDRON, -TETRAHEDRON, np.eye(3), -np.eye(3)))
        for radius in (0.5, 0.77, 1.2):
            values = evaluate(orbital, radius * directions)
            assert np.argmax(values) == i and values[i] > abs(values[i + 4])
    grid = Grid.around([(0, 0, 0)], 4, 0.1)
    np.testing.assert_allclose(overlap_matrix(orbitals, grid), np.eye(4), atol=1e-3)


@pytest.mark.parametrize("kind,p_count", [("sp", 1), ("sp2", 2), ("sp3", 3)])
def test_distorted_hybrid_gram(kind, p_count):
    directions = np.array([(1, 0, 0), (1, 2, 0), (-1, 0, 2)], dtype=float)
    directions /= np.linalg.norm(directions, axis=1)[:, None]
    orbitals = [carbon_hybrid((0, 0, 0), u, kind) for u in directions]
    S = np.array([[overlap(a, b) for b in orbitals] for a in orbitals])
    expected = (1 + p_count * directions @ directions.T) / (p_count + 1)
    np.testing.assert_allclose(S, expected, atol=1e-6)
    assert abs(S[0, 1]) > 0.1  # Distorted directions were not silently orthogonalized.


def test_methane_hybrids_from_neighbours(tmp_path):
    atoms = molecule("CH4")
    structure = Structure.from_ase(atoms)
    directions = directions_to_neighbours(structure, 0, 4)
    neighbours = structure.neighbor_shells(0, 1)[0].neighbors
    records = []
    for i, (u, neighbour) in enumerate(zip(directions, neighbours)):
        expected = structure.bond_vector(0, neighbour.id, neighbour.shift)
        assert angle(u, expected / np.linalg.norm(expected)) <= 0.01
        assert angle(hybrid_axis(carbon_hybrid(structure.site(0).position, u)), u) <= 0.01
        records.append(Hybrid(f"h{i}", 0, 2, "sp3", Towards(neighbour.id)))
    path = tmp_path / "ch4.xyz"
    write(path, atoms)
    config = SceneConfig(Source.from_file(path), orbitals=tuple(records))
    resolved = orbitals_from_config(config)
    for i, u in enumerate(directions):
        assert angle(hybrid_axis(resolved[f"h{i}"]), u) <= 0.01
    with pytest.raises(ValueError, match="fewer than 5"):
        directions_to_neighbours(structure, 0, 5)


def test_vacancy_dangling_hybrids_and_lowdin(vacancy_case):
    structure, vacancy, neighbours, orbitals = vacancy_case
    directions = directions_to_neighbours(structure, vacancy, 4)
    assert len(neighbours) == 4
    for u, neighbour, orbital in zip(directions, neighbours, orbitals):
        expected = structure.bond_vector(vacancy, neighbour.id, neighbour.shift)
        assert angle(u, expected / np.linalg.norm(expected)) <= 0.01
        assert angle(hybrid_axis(orbital), -u) <= 0.01
    grid = Grid.around([orbital.terms[0][0].centre for orbital in orbitals], 3.5, 0.13)
    S = overlap_matrix(orbitals, grid)
    assert np.max(np.abs(S - np.eye(4))) > 0.01
    C = lowdin(S)
    np.testing.assert_allclose(C.conj().T @ S @ C, np.eye(4), atol=1e-3)
    orthogonal = [
        Orbital(
            tuple(
                (atom, c * coefficient)
                for h, c in zip(orbitals, column)
                for atom, coefficient in h.terms
            )
        )
        for column in C.T
    ]
    # Integrate the transformed fields independently of multiplying the Gram matrices.
    points = grid.points()
    fields = np.array([evaluate(h, points) for h in orbitals])
    transformed = np.einsum("ij,ixyz->jxyz", C, fields)
    for i in range(4):
        np.testing.assert_allclose(
            evaluate(orthogonal[i], points[:1]), transformed[i, :1], atol=1e-12
        )
        for j in range(4):
            assert grid.integrate(transformed[i].conj() * transformed[j]) == pytest.approx(
                float(i == j), abs=1e-3
            )


def test_periodic_neighbour_images_and_towards(tmp_path):
    atoms = bulk("C", "diamond", a=3.567)
    structure = Structure.from_ase(atoms).with_vacancy(0)
    neighbours = structure.neighbor_shells(0, 1)[0].neighbors
    assert len({n.id for n in neighbours}) == 1
    assert len({n.shift for n in neighbours}) == 4
    directions = directions_to_neighbours(structure, 0, 4)
    path = tmp_path / "diamond.extxyz"
    write(path, atoms)
    records = tuple(
        Hybrid(str(i), n.id, 2, "sp3", Towards(0, tuple(-s for s in n.shift)))
        for i, n in enumerate(neighbours)
    )
    config = SceneConfig(Source.from_file(path), edits=(Vacancy(0),), orbitals=records)
    orbitals = orbitals_from_config(config)
    for i, u in enumerate(directions):
        assert angle(hybrid_axis(orbitals[str(i)]), -u) <= 0.01


def test_normalize_and_complex_lowdin():
    S = np.array([[1, 0.2j], [-0.2j, 1]])
    coeffs = normalize([1, 2j], S)
    assert np.vdot(coeffs, S @ coeffs) == pytest.approx(1)
    C = lowdin(S)
    np.testing.assert_allclose(C.conj().T @ S @ C, np.eye(2), atol=1e-12)
    for coefficients, metric in [([0, 0], S), ([1, -1], np.ones((2, 2))), ([1], [[-1]])]:
        with pytest.raises(ValueError, match="norm"):
            normalize(coefficients, metric)
    for metric in [np.ones((2, 2)), [[-1]], [[0]], np.empty((0, 0))]:
        with pytest.raises(ValueError, match="positive definite"):
            lowdin(metric)
    with pytest.raises(ValueError, match="Hermitian"):
        lowdin([[1, 1], [0, 1]])


def test_config_combination_normalization_and_roundtrip(tmp_path):
    path = tmp_path / "ch4.xyz"
    write(path, molecule("CH4"))
    config = SceneConfig(
        Source.from_file(path),
        orbitals=(
            Hydrogenic("s", 0, 2, 0, 0),
            Hydrogenic("px", 0, 2, 1, 1),
            Hybrid("h", 0, 2, "sp3", (2, 0, 0)),
            Combination("mix", (("s", 0.3), ("h", -0.8))),
            Combination("nested", (("mix", 2.0), ("px", 0.1))),
            Hydrogenic("explicit", 1, 3, 2, -2, 2.5),
        ),
    )
    orbitals = orbitals_from_config(config)
    assert orbitals["s"].terms[0][0].z == 3.2166
    assert orbitals["px"].terms[0][0].z == 3.1358
    assert orbitals["explicit"].terms[0][0].centre == config.structure().site(1).position
    assert orbitals["explicit"].terms[0][0].z == 2.5
    for name in ("mix", "nested"):
        assert overlap(orbitals[name], orbitals[name]) == pytest.approx(1, abs=1e-3)
    # Normalization scales the supplied coefficients together, preserving their relative phase.
    points = np.array([(0.1, 0.2, 0.3), (-0.2, 0.1, 0), (1.0, 0.5, -0.2)])
    raw = 0.3 * evaluate(orbitals["s"], points) - 0.8 * evaluate(orbitals["h"], points)
    ratio = evaluate(orbitals["mix"], points) / raw
    np.testing.assert_allclose(ratio, np.full(3, ratio[0]), atol=1e-12)
    save(config, tmp_path / "orbitals.yaml")
    loaded = load(tmp_path / "orbitals.yaml")
    assert loaded.orbitals == config.orbitals
    for name, orbital in orbitals_from_config(loaded).items():
        np.testing.assert_allclose(
            evaluate(orbital, points), evaluate(orbitals[name], points), atol=1e-6
        )
    cancelled = replace(
        config, orbitals=(config.orbitals[0], Combination("zero", (("s", 1), ("s", -1))))
    )
    with pytest.raises(ValueError, match="zero.*norm"):
        orbitals_from_config(cancelled)
    with pytest.raises(ValueError, match="no tabulated Z_eff"):
        orbitals_from_config(replace(config, orbitals=(Hydrogenic("missing", 0, 3, 0, 0),)))


def test_config_combination_on_two_centres(tmp_path):
    path = tmp_path / "h2.xyz"
    write(path, molecule("H2"))
    config = SceneConfig(
        Source.from_file(path),
        orbitals=(
            Hydrogenic("left", 0, 1, 0, 0),
            Hydrogenic("right", 1, 1, 0, 0),
            Combination("sigma", (("left", 1), ("right", 1))),
        ),
    )
    orbitals = orbitals_from_config(config)
    distance = np.linalg.norm(config.structure().bond_vector(0, 1, (0, 0, 0)))
    rho = distance / A0_ANGSTROM
    S = np.exp(-rho) * (1 + rho + rho**2 / 3)  # Exact overlap of two hydrogen 1s orbitals.
    assert overlap(orbitals["left"], orbitals["right"]) == pytest.approx(S, abs=1e-3)
    expected = 1 / np.sqrt(2 + 2 * S)
    np.testing.assert_allclose([c for _, c in orbitals["sigma"].terms], expected, atol=1e-3)


def test_numeric_overlap_fallback_and_complex_matrix():
    first = AtomicOrbital((0, 0, 0), 2, 1, 1, 3.136)
    second = AtomicOrbital((0.8, 0, 0), 2, 1, 1, 3.136)
    grid = Grid.around([first.centre, second.centre], 3.5, 0.15)
    S = overlap_matrix([first, Orbital(((second, 1j),))], grid)
    np.testing.assert_allclose(S, S.conj().T, atol=1e-14)
    assert abs(S[0, 1]) > 0.01
    assert overlap(first, Orbital(((second, 1j),)), grid) == pytest.approx(S[0, 1])
    assert overlap(first, second) == pytest.approx(S[0, 1].imag, abs=1e-3)


@pytest.mark.parametrize(
    "call",
    [
        lambda: radial(0, 0, 1, 0),
        lambda: radial(2, 2, 1, 0),
        lambda: radial(2.5, 0, 1, 0),
        lambda: radial(2, 0, 0, 0),
        lambda: radial(2, 0, np.nan, 0),
        lambda: radial(2, 0, "1", 0),
        lambda: radial(2, 0, 1j, 0),
        lambda: radial(2, 0, 1, -1),
        lambda: real_ylm(1, 2, (1, 0, 0)),
        lambda: real_ylm(1, 1, (1, np.nan, 0)),
        lambda: AtomicOrbital((0, 0), 1, 0, 0),
        lambda: hybrid((0, 0, 0), 2, (0, 0, 0)),
        lambda: hybrid((0, 0, 0), 2, (0, 0, 1), "sp4"),
        lambda: hybrid((0, 0, 0), 1, (0, 0, 1)),
        lambda: Grid((0, 0, 0), (1, 0, 1), (3, 3, 3)),
        lambda: Grid((0, 0, 0), (1, 1, 1), (3, 1, 3)),
        lambda: Grid.around([], 1, 0.1),
        lambda: Grid.around([(0, 0, 0)], 1, 0),
        lambda: Orbital(((AtomicOrbital((0, 0, 0), 1, 0, 0), np.inf),)),
        lambda: normalize([1], [[np.nan]]),
        lambda: normalize([1, 2], [[1]]),
    ],
)
def test_invalid_inputs_raise(call):
    with pytest.raises(ValueError):
        call()


@pytest.mark.parametrize("t", [0, 0.25, 0.5, 0.75, 1])
def test_interpolate_coefficients_norm_and_opposite_phases(t):
    from physics_manim.core.quantum_chem import align_phases, interpolate_coefficients

    S = np.array([[1, 0.25j], [-0.25j, 1.2]])
    c = interpolate_coefficients([1, 0], [0.2j, 1], t, S)
    assert np.vdot(c, S @ c) == pytest.approx(1, abs=1e-3)
    start = np.array([1, 0.5j])
    for phase in (-1, 1j, np.exp(0.7j)):
        c = interpolate_coefficients(start, phase * start, t, S)
        np.testing.assert_allclose(c, normalize(start, S), atol=1e-12)
    a, b = align_phases([1, 0], [0.2j, 1], S)
    assert np.vdot(a, S @ b).real >= 0
    assert abs(np.vdot(a, S @ b).imag) < 1e-12


def test_interpolate_coefficients_rejects_zero_and_invalid_inputs():
    from physics_manim.core.quantum_chem import interpolate_coefficients

    for start, end, S in [([0, 0], [1, 0], np.eye(2)), ([1, 0], [1, -1], np.ones((2, 2)))]:
        with pytest.raises(ValueError, match="norm"):
            interpolate_coefficients(start, end, 0.5, S)
    for t in (-0.1, 1.1, np.nan):
        with pytest.raises(ValueError, match="t must"):
            interpolate_coefficients([1], [1], t, [[1]])


def test_interpolated_field_norm_on_two_centres():
    from physics_manim.core.quantum_chem import interpolate_coefficients

    basis = [AtomicOrbital((x, 0, 0), 1, 0, 0) for x in (-0.37, 0.37)]
    grid = Grid.around([a.centre for a in basis], 5, 0.15)
    S = overlap_matrix(basis, grid)
    for t in (0, 0.25, 0.5, 0.75, 1):
        c = interpolate_coefficients([1, 0], [1, -1], t, S)
        values = evaluate(Orbital(tuple(zip(basis, c))), grid.points())
        assert grid.integrate(abs(values) ** 2) == pytest.approx(1, abs=1e-3)


# --- F2b: the full catalogue --------------------------------------------------------------------


def random_frame(seed):
    from scipy.spatial.transform import Rotation

    return Rotation.random(random_state=seed).as_matrix().T  # rows: local x, y, z


@pytest.mark.parametrize("l", range(5))
def test_oriented_orbitals_are_rotated_harmonics(l):
    rows = random_frame(l)
    centre = np.array((0.3, -0.2, 0.5))
    points = np.random.default_rng(10 + l).normal(size=(50, 3)) + centre
    for m in range(-l, l + 1):
        orbital = oriented(centre, l + 1, l, m, 2.0, rows)
        local = (points - centre) @ rows.T
        expected = radial(l + 1, l, 2.0, np.linalg.norm(local, axis=1)) * real_ylm(l, m, local)
        np.testing.assert_allclose(evaluate(orbital, points), expected, atol=1e-12)
        assert overlap(orbital, orbital) == pytest.approx(1, abs=1e-12)
    assert len(oriented(centre, 3, 2, 1, 2.0, np.eye(3)).terms) == 1
    with pytest.raises(ValueError, match="right-handed"):
        oriented(centre, 2, 1, 0, 1.0, np.diag((1, 1, -1)))


@pytest.mark.parametrize(
    "kind,count,expected", [("sp", 2, 180.0), ("sp2", 3, 120.0), ("sp3", 4, 109.47)]
)
def test_hybrid_sets_in_any_orientation(kind, count, expected):
    rows = random_frame(42)
    zs, zp = z_eff("C", 2, 0), z_eff("C", 2, 1)
    orbitals = hybrids((1, 2, 3), 2, kind, rows, zs, zp)
    assert len(orbitals) == count
    S = np.array([[overlap(a, b) for b in orbitals] for a in orbitals])
    np.testing.assert_allclose(S, np.eye(count), atol=1e-6)
    axes = [hybrid_axis(orbital) for orbital in orbitals]
    for i in range(count):
        for j in range(i):
            assert angle(axes[i], axes[j]) == pytest.approx(expected, abs=0.01)
    if kind == "sp2":  # in the local xy plane, the first along local x
        np.testing.assert_allclose(np.array(axes) @ rows[2], 0, atol=1e-12)
        np.testing.assert_allclose(axes[0], rows[0], atol=1e-12)
    else:  # the first along local z
        np.testing.assert_allclose(axes[0], rows[2], atol=1e-12)
    # The p orbitals left over are orthogonal to the set.
    left = {"sp": (1, -1), "sp2": (0,), "sp3": ()}[kind]
    for m in left:
        p = oriented((1, 2, 3), 2, 1, m, zp, rows)
        assert max(abs(overlap(p, h)) for h in orbitals) < 1e-12
    with pytest.raises(ValueError, match="unknown hybrid"):
        hybrids((0, 0, 0), 2, "sp4")


A_BOND, B_BOND = np.array((0.2, -0.1, 0.3)), np.array((1.0, 0.6, 1.1))  # oblique, 1.27 Å
BOND_GRID = Grid.around([A_BOND, B_BOND], 3.5, 0.12)
BOND_CASES = {  # (l, m) on each side, in the bond frame; |m| = 0, 1, 2 -> sigma, pi, delta
    "sigma s": ((0, 0), (0, 0)),
    "sigma p": ((1, 0), (1, 0)),
    "sigma s-p": ((0, 0), (1, 0)),
    "sigma d": ((2, 0), (2, 0)),
    "pi x": ((1, 1), (1, 1)),
    "pi y": ((1, -1), (1, -1)),
    "pi d": ((2, 1), (2, 1)),
    "delta xy": ((2, -2), (2, -2)),
    "delta x2-y2": ((2, 2), (2, 2)),
}


def bond_case(name, z_second=3.0):
    (la, m), (lb, _) = BOND_CASES[name]
    return bond_orbitals(
        AtomicOrbital(A_BOND, la + 1 if la else 2, la, m, 3.0),
        AtomicOrbital(B_BOND, lb + 1 if lb else 2, lb, m, z_second),
        normal=(0, 0, 1),
        grid=BOND_GRID,
    )


def about_bond(degrees):
    from scipy.spatial.transform import Rotation

    axis = (B_BOND - A_BOND) / np.linalg.norm(B_BOND - A_BOND)
    rotation = Rotation.from_rotvec(np.radians(degrees) * axis).as_matrix()
    return lambda points: A_BOND + (points - A_BOND) @ rotation.T


@pytest.mark.parametrize("name", BOND_CASES)
def test_bonds_under_rotation_about_the_axis(name):
    """sigma is invariant, pi changes sign at 180°, delta at 90° (F2b acceptance 3)."""
    order = abs(BOND_CASES[name][0][1])
    points = BOND_GRID.points()
    for orbital in bond_case(name)[2:]:
        values = evaluate(orbital, points)
        for degrees in (37.0, 90.0, 180.0):
            turned = evaluate(orbital, about_bond(degrees)(points))
            if order == 0:
                np.testing.assert_allclose(turned, values, rtol=0, atol=1e-3)
            elif degrees == 180 / order:
                np.testing.assert_allclose(turned, -values, rtol=0, atol=1e-3)
        assert grid_norm(orbital) == pytest.approx(1, abs=1e-9)  # normalized on this grid


def grid_norm(orbital):
    return BOND_GRID.integrate(evaluate(orbital, BOND_GRID.points()) ** 2)


@pytest.mark.parametrize("name", [n for n, (a, b) in BOND_CASES.items() if a == b])
def test_homonuclear_antibonding_vanishes_on_the_mid_plane(name):
    bond = bond_case(name)
    axis = (B_BOND - A_BOND) / np.linalg.norm(B_BOND - A_BOND)
    u = np.cross(axis, (1, 0, 0))
    u /= np.linalg.norm(u)
    v = np.cross(axis, u)
    s, t = np.meshgrid(np.linspace(-2, 2, 41), np.linspace(-2, 2, 41))
    plane = (A_BOND + B_BOND) / 2 + s[..., None] * u + t[..., None] * v
    cloud = BOND_GRID.points()
    scale = np.abs(evaluate(bond.antibonding, cloud)).max()
    assert np.abs(evaluate(bond.antibonding, plane)).max() <= 1e-6 * scale
    # The bonding sum has no node there (sigma is nonzero on the axis, the others off it).
    assert (
        np.abs(evaluate(bond.bonding, plane)).max()
        > 0.05 * np.abs(evaluate(bond.bonding, cloud)).max()
    )


@pytest.mark.parametrize(
    "first,second",
    [
        ((2, 0, 0, 3.0), (2, 1, 0, 3.5)),  # 2s-2p sigma
        ((2, 0, 0, 3.0), (3, 1, 0, 3.5)),  # 2s-3p: B's inner lobe reaches the midpoint (round 18)
        ((2, 1, 1, 3.0), (3, 2, 1, 4.0)),  # 2p-3d pi
        ((2, 1, 0, 3.0), (2, 1, 0, 3.5)),  # equal n, l, unequal Z: no mirror symmetry
    ],
)
def test_heteronuclear_bonding_is_the_in_phase_sum(first, second):
    bond = bond_orbitals(
        AtomicOrbital(A_BOND, *first), AtomicOrbital(B_BOND, *second), (0, 0, 1), BOND_GRID
    )
    assert overlap(bond.first, bond.second, BOND_GRID) > 0.01
    for orbital in bond[2:]:
        assert grid_norm(orbital) == pytest.approx(1, abs=1e-9)


def test_bond_frame_follows_the_normal_direction_only():
    a, b = AtomicOrbital((0, 0, 0), 2, 1, 1, 3.0), AtomicOrbital((0, 0, 1.4), 2, 1, 1, 3.0)
    grid = Grid.around([(0, 0, 0), (0, 0, 1.4)], 3, 0.15)
    for length in (1.0, 1e-4, 1e3):
        bond = bond_orbitals(a, b, (0, length, 0), grid)
        assert {atom.m for atom, _ in bond.first.terms} == {-1}  # local x = global y: p_y
    tilted = bond_orbitals(a, b, (1, 1, 0.3), grid)
    np.testing.assert_allclose(hybrid_axis(tilted.first), np.array((1, 1, 0)) / np.sqrt(2))


def test_frames_within_the_axes_tolerance_are_accepted():
    from physics_manim.core.axes import LocalAxes

    axes = LocalAxes("ok", (0, 0, 0), (1 + 4e-7, 0, 0), (0, 1, 0), (0, 0, 1))
    for l in (1, 2, 4):
        orbital = oriented((0, 0, 0), l + 1, l, 1, 2.0, axes)
        assert {atom.m: c for atom, c in orbital.terms} == {1: pytest.approx(1, abs=1e-6)}


@pytest.fixture
def bond_config(tmp_path):
    path = tmp_path / "pair.extxyz"
    write(path, Atoms("CC", positions=[A_BOND, B_BOND + (6, 0, 0)], cell=(6, 6, 6), pbc=True))
    return SceneConfig(Source.from_file(path))


def test_bond_record_yaml_round_trip(bond_config, tmp_path):
    records = (
        BondOrbital("custom", 0, Towards(1, (-1, 0, 0)), 2, 1, -1, 3.1, True, (0, 1, 0)),
        BondOrbital("default", 0, Towards(1), 2, 1, 0),
    )
    config = replace(bond_config, orbitals=records)
    path = tmp_path / "bonds.yaml"
    save(config, path)
    assert load(path).orbitals == records
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert data["orbitals"][0]["kind"] == "bond"
    default = data["orbitals"][1]
    default.pop("antibonding")
    default["partner"].pop("shift")
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    assert load(path).orbitals == records


@pytest.mark.parametrize(
    "fields,message",
    [
        ({"partner": Towards(99)}, "no site"),
        ({"partner": Towards(0)}, "different sites"),
        ({"m": 2}, "quantum numbers"),
        ({"n": 1}, "quantum numbers"),
        ({"m": 0.5}, "quantum numbers"),
        ({"z_eff": 0}, "positive and finite"),
        ({"z_eff": float("nan")}, "positive and finite"),
        ({"antibonding": "false"}, "bool"),
        ({"partner": Towards(1, (0.5, 0, 0))}, "three integers"),
        ({"normal": (0, 0, 0)}, "normal"),
        ({"normal": (0, float("inf"), 1)}, "normal"),
        ({"z_eff": True}, "positive and finite"),
        ({"partner": Towards(True)}, "integer"),
        ({"site": True}, "integer"),
    ],
)
def test_bond_record_validation(bond_config, fields, message):
    record = replace(BondOrbital("bond", 0, Towards(1), 2, 1, 0), **fields)
    with pytest.raises((ValueError, TypeError), match=message):
        replace(bond_config, orbitals=(record,)).validate()


@pytest.mark.parametrize("vacancy", [0, 1], ids=["site", "partner"])
def test_bond_record_rejects_vacancy_centres(bond_config, vacancy):
    config = replace(
        bond_config,
        edits=(Vacancy(vacancy),),
        orbitals=(BondOrbital("bond", 0, Towards(1), 2, 1, 0),),
    )
    with pytest.raises(ValueError, match="vacancy"):
        config.validate()


@pytest.mark.parametrize(
    "n,l,m,z,normal,partner_species",
    [
        (2, 1, 0, None, None, "C"),
        (2, 1, 1, None, (0, 1, 0), "C"),
        (3, 2, -2, 6, (0, 0, 1), "C"),
        (2, 1, -1, None, (0, 1, 0), "N"),
    ],
    ids=["sigma", "pi", "delta", "heteronuclear"],
)
def test_bond_pair_resolves_in_its_frame(
    bond_config, monkeypatch, n, l, m, z, normal, partner_species
):
    from physics_manim.core import quantum_chem
    from physics_manim.core.axes import make_axes
    from physics_manim.studio.document import add_bond_pair

    config = replace(bond_config, edits=(Substitution(1, partner_species),))
    config = add_bond_pair(config, 0, 1, n, l, m, z)
    config = replace(config, orbitals=tuple(replace(o, normal=normal) for o in config.orbitals))
    assert config.orbitals[0].partner.shift == (-1, 0, 0)
    calls = []

    def counted(*args, **kwargs):
        calls.append(1)
        return bond_orbitals(*args, **kwargs)

    monkeypatch.setattr(quantum_chem, "bond_orbitals", counted)
    resolved = list(orbitals_from_config(config).values())
    assert len(calls) == 1  # one automatic integration for the two records
    atoms = [
        AtomicOrbital(centre, n, l, m, z_eff(species, n, l) if z is None else z)
        for centre, species in [(A_BOND, "C"), (B_BOND, partner_species)]
    ]
    expected = bond_orbitals(*atoms, normal=normal)
    points = np.random.default_rng(5).uniform(-2, 3, size=(200, 3))
    for actual, wanted in zip(resolved, expected[2:]):
        values = evaluate(wanted, points)
        np.testing.assert_allclose(
            evaluate(actual, points), values, rtol=0, atol=1e-10 * abs(values).max()
        )
    assert {a.z for a, _ in resolved[0].terms} == {a.z for a in atoms}
    if partner_species == "C":
        frame = make_axes("bond", A_BOND, B_BOND)
        s, t = np.meshgrid(np.linspace(-2, 2, 21), np.linspace(-2, 2, 21))
        plane = (A_BOND + B_BOND) / 2 + s[..., None] * frame.x + t[..., None] * frame.y
        scale = abs(evaluate(resolved[1], points)).max()
        assert abs(evaluate(resolved[1], plane)).max() <= 1e-6 * scale


def test_images_along_axes_without_pbc_are_rejected(tmp_path):
    """Round 20: a shift along a non-periodic axis would invent an atom."""
    path = tmp_path / "cc.extxyz"
    write(path, Atoms("CC", positions=[(0, 0, 0), (0, 0, 1.5)], cell=(6, 6, 6), pbc=False))
    base = SceneConfig(Source.from_file(path))
    for record in (
        BondOrbital("bond", 0, Towards(1, (1, 0, 0)), 2, 1, 0),
        Hybrid("h", 0, 2, "sp3", Towards(1, (0, 0, -1))),
    ):
        with pytest.raises(ValueError, match="without PBC"):
            replace(base, orbitals=(record,)).validate()
    replace(base, orbitals=(BondOrbital("bond", 0, Towards(1), 2, 1, 0),)).validate()


def test_several_bond_pairs_in_one_config_resolve_to_their_own_pair(bond_config):
    """Round 20: the pair cache keys on both atoms and the normal, not on the normal alone."""
    from physics_manim.studio.document import add_bond_pair

    config = add_bond_pair(bond_config, 0, 1, 2, 1, 0)  # sigma
    config = add_bond_pair(config, 0, 1, 2, 1, 1)  # pi, same atoms, normal None
    config = add_bond_pair(config, 1, 0, 2, 0, 0)  # sigma_ss, the other way round
    resolved = orbitals_from_config(config)
    points = np.random.default_rng(9).uniform(-2, 3, size=(200, 3))
    shift = np.array(config.orbitals[0].partner.shift) @ np.diag((6.0, 6, 6))
    b_image = B_BOND + (6, 0, 0) + shift
    for (n, l, m, first, second), records in zip(
        [
            (2, 1, 0, A_BOND, b_image),
            (2, 1, 1, A_BOND, b_image),
            (2, 0, 0, B_BOND + (6, 0, 0), None),
        ],
        np.reshape(config.orbitals, (3, 2)),
    ):
        if second is None:  # site 1 toward site 0's image
            back = np.array(records[0].partner.shift) @ np.diag((6.0, 6, 6))
            second = A_BOND + back
        z = z_eff("C", n, l)
        pair = bond_orbitals(AtomicOrbital(first, n, l, m, z), AtomicOrbital(second, n, l, m, z))
        for record, wanted in zip(records, (pair.bonding, pair.antibonding)):
            values = evaluate(wanted, points)
            np.testing.assert_allclose(
                evaluate(resolved[record.id], points), values, atol=1e-10 * abs(values).max()
            )


def test_bond_record_keeps_the_automatic_grid_limit(bond_config, monkeypatch):
    from physics_manim.core import quantum_chem

    monkeypatch.setattr(quantum_chem, "MAX_GRID_POINTS", 1)
    config = replace(
        bond_config, orbitals=(BondOrbital("bond", 0, Towards(1, (-1, 0, 0)), 2, 1, 0),)
    )
    with pytest.raises(ValueError, match="pass a grid"):
        orbitals_from_config(config)


def test_bonding_is_the_sum_with_signs_and_inputs_are_checked():
    bond = bond_case("sigma s-p", z_second=3.5)
    midpoint = (A_BOND + B_BOND) / 2
    # Heteronuclear s-p sigma: the facing lobes agree in the bonding orbital.
    assert evaluate(bond.first, midpoint) > 0 and evaluate(bond.second, midpoint) > 0
    assert abs(evaluate(bond.bonding, midpoint)) > abs(evaluate(bond.antibonding, midpoint))
    first = AtomicOrbital(A_BOND, 2, 1, 1, 3.0)
    with pytest.raises(ValueError, match="same m"):
        bond_orbitals(first, AtomicOrbital(B_BOND, 2, 1, 0, 3.0))
    with pytest.raises(ValueError, match="parallel"):
        bond_orbitals(first, AtomicOrbital(B_BOND, 2, 1, 1, 3.0), normal=B_BOND - A_BOND)
    with pytest.raises(ValueError, match="nonzero"):
        bond_orbitals(first, AtomicOrbital(B_BOND, 2, 1, 1, 3.0), normal=(0, 0, 0))
    with pytest.raises(ValueError, match="two different points"):
        bond_orbitals(first, AtomicOrbital(A_BOND, 2, 1, 1, 3.0))
    far = Grid.around([(0, 0, 0), (30, 0, 0)], 1.5, 0.3)  # 1s and 2s 30 Å apart: no overlap
    with pytest.raises(ValueError, match="do not overlap"):
        bond_orbitals(
            AtomicOrbital((0, 0, 0), 1, 0, 0, 3), AtomicOrbital((30, 0, 0), 2, 0, 0, 3), grid=far
        )
    # 1s with 6p of hydrogen: the automatic grid would need ~6.6e8 points.
    with pytest.raises(ValueError, match="pass a grid"):
        bond_orbitals(AtomicOrbital((0, 0, 0), 1, 0, 0), AtomicOrbital((0, 0, 1.4), 6, 1, 0))


def test_the_supported_l_is_explicit():
    assert np.isfinite(real_ylm(80, 80, (0.3, 0.4, 0.5)))
    with pytest.raises(ValueError, match="supported 80"):
        real_ylm(81, 0, (0, 0, 1))
    with pytest.raises(ValueError, match="supported 80"):
        AtomicOrbital((0, 0, 0), 87, 86, 86)
