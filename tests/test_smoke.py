"""Environment smoke test: the whole stack imports and the scientific core agrees on physics."""

import importlib

import pytest

STACK = [
    "physics_manim",
    "manim",
    "manimlib",
    "imgui_bundle",
    "glfw",
    "OpenGL.GL",
    "moderngl",
    "moderngl_window",
    "ase",
    "pymatgen.core",
    "phonopy",
    "spglib",
    "seekpath",
    "h5py",
]


@pytest.mark.parametrize("module", STACK)
def test_imports(module):
    importlib.import_module(module)


def test_diamond_space_group_agrees_across_ase_pymatgen_spglib():
    from ase.build import bulk
    from pymatgen.io.ase import AseAtomsAdaptor
    from pymatgen.symmetry.analyzer import SpacegroupAnalyzer

    atoms = bulk("C", "diamond", a=3.567)
    cell = (atoms.cell[:], atoms.get_scaled_positions(), atoms.numbers)

    import spglib

    assert spglib.get_symmetry_dataset(cell).number == 227
    structure = AseAtomsAdaptor.get_structure(atoms)
    assert SpacegroupAnalyzer(structure).get_space_group_number() == 227
