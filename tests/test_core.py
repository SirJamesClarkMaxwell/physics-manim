"""F0 acceptance (PLAN.md): structure core and scene config v1, without Manim."""

import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from ase import Atoms
from ase.build import bulk, molecule
from ase.io import write

from physics_manim.core.config import (
    Combination,
    Hybrid,
    Hydrogenic,
    OrbitalStyle,
    SceneConfig,
    Source,
    Style,
    Substitution,
    Towards,
    Vacancy,
    load,
    save,
)
from physics_manim.core.elements import atom_style, vacancy_style
from physics_manim.core.structure import BondRules, Structure

ROOT = Path(__file__).resolve().parents[1]
A_DIAMOND = 3.567  # Å


@pytest.fixture
def diamond(tmp_path) -> SceneConfig:
    """Conventional diamond cell from a POSCAR, repeated 3×3×3 (216 atoms)."""
    path = tmp_path / "POSCAR"
    write(path, bulk("C", "diamond", a=A_DIAMOND, cubic=True), format="vasp")
    return SceneConfig(Source.from_file(path), supercell=(3, 3, 3))


def central_site(structure: Structure) -> int:
    positions = np.array([site.position for site in structure.sites])
    centre = np.array(structure.cell).sum(axis=0) / 2
    return structure.sites[int(np.argmin(np.linalg.norm(positions - centre, axis=1)))].id


def first_neighbour(structure: Structure, site_id: int) -> int:
    return structure.neighbor_shells(site_id, 1)[0].neighbors[0].id


def test_diamond_neighbour_shells(diamond):  # F0.1
    structure = diamond.base()
    assert len(structure.sites) == 216
    first, second = structure.neighbor_shells(central_site(structure), 2)
    assert len(first.neighbors) == 4
    assert first.distance == pytest.approx(1.545, abs=1e-3)
    assert len(second.neighbors) == 12
    assert second.distance == pytest.approx(2.523, abs=1e-3)


def test_edits_keep_site_ids(diamond):  # F0.2
    base = diamond.base()
    vacancy = central_site(base)
    nitrogen = first_neighbour(base, vacancy)
    edited = base.with_vacancy(vacancy).with_substitution(nitrogen, "N")

    assert [site.id for site in edited.sites] == [site.id for site in base.sites]
    assert edited.site(vacancy).is_vacancy
    assert edited.site(vacancy).position == base.site(vacancy).position
    assert edited.site(vacancy).display_label == "V_C"
    assert edited.site(nitrogen).species == "N"
    untouched = {vacancy, nitrogen}
    assert [s for s in edited.sites if s.id not in untouched] == [
        s for s in base.sites if s.id not in untouched
    ]


def test_bond_counts(diamond):  # F0.3
    base = diamond.base()
    assert len(base.bonds()) == 432
    assert len(base.with_vacancy(central_site(base)).bonds()) == 428


def edited_config(config: SceneConfig) -> SceneConfig:
    base = config.base()
    vacancy = central_site(base)
    nitrogen = first_neighbour(base, vacancy)
    hidden = next(bond.key for bond in base.bonds() if vacancy not in (bond.a, bond.b))
    return replace(
        config,
        edits=(Vacancy(vacancy), Substitution(nitrogen, "N")),
        bonds=BondRules(pair_scale={"C-N": 1.1}, hidden=(hidden,)),
        species_style={"C": Style(radius=0.3)},
        site_style={vacancy: Style(color=(0.72, 0.2, 0.82), visible=True)},
        selections={"defect": (vacancy, nitrogen)},
        orbitals=(
            Hybrid("dangling", nitrogen, 2, "sp3", Towards(vacancy)),
            Hydrogenic("n2s", nitrogen, 2, 0, 0),
            Hybrid("fixed", nitrogen, 2, "sp2", (0.0, 0.0, 1.0)),
            Combination("mix", (("dangling", 0.6), ("n2s", -0.8))),
        ),
        orbital_style={"dangling": OrbitalStyle(0.05, ((1.0, 0.2, 0.2), (0.2, 0.2, 1.0)))},
    )


def test_yaml_round_trip_after_edits(diamond, tmp_path):  # F0.4
    config = edited_config(diamond)
    path = tmp_path / "scene.yaml"
    save(config, path)
    assert "path: POSCAR" in path.read_text(encoding="utf-8")
    loaded = load(path)
    assert loaded == config
    assert loaded.structure() == config.structure()


def test_core_cannot_import_engines():  # F0.5
    for line in ("import manim", "from manimlib.scene.scene import Scene", "import imgui_bundle"):
        probe = subprocess.run(
            [sys.executable, "-m", "ruff", "check", "--select", "TID251"]
            + ["--stdin-filename", "src/physics_manim/core/probe.py", "-"],
            input=line + "\n",
            check=False,
            capture_output=True,
            text=True,
            cwd=ROOT,
        )
        assert "TID251" in probe.stdout, line
    clean = subprocess.run(
        [sys.executable, "-m", "ruff", "check", "src"],
        check=False,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    assert clean.returncode == 0, clean.stdout


def test_methane_uses_the_same_code(tmp_path):  # F0.6
    structure = Structure.from_ase(molecule("CH4"))
    assert structure.cell is None and structure.pbc == (False, False, False)
    bonds = structure.bonds()
    assert len(bonds) == 4
    assert all(bond.length == pytest.approx(1.090, abs=1e-3) for bond in bonds)
    carbon = next(site.id for site in structure.sites if site.species == "C")
    (shell,) = structure.neighbor_shells(carbon, 1)
    assert [structure.site(n.id).species for n in shell.neighbors] == ["H"] * 4

    path = tmp_path / "ch4.xyz"
    write(path, molecule("CH4"))
    config = SceneConfig(Source.from_file(path), site_style={carbon: Style(color=(0, 0, 0))})
    save(config, tmp_path / "ch4.yaml")
    assert load(tmp_path / "ch4.yaml") == config


def test_primitive_diamond_bonds_through_images():  # F0.7
    structure = Structure.from_ase(bulk("C", "diamond", a=A_DIAMOND))
    bonds = structure.bonds()
    assert {(bond.a, bond.b) for bond in bonds} == {(0, 1)}
    assert len({bond.shift for bond in bonds}) == 4
    assert all(bond.length == pytest.approx(1.545, abs=1e-3) for bond in bonds)
    assert len(structure.neighbor_shells(0, 1)[0].neighbors) == 4


def test_chain_periodic_along_x_only():  # F0.7
    atoms = Atoms("C", positions=[(0, 0, 0)], cell=[1.4, 10, 10], pbc=(True, False, False))
    bonds = Structure.from_ase(atoms).bonds()
    assert [(bond.a, bond.b, bond.shift) for bond in bonds] == [(0, 0, (1, 0, 0))]


def test_molecule_in_box_keeps_cell_without_periodicity(tmp_path):  # F0.8
    atoms = molecule("CH4")
    atoms.center(vacuum=0.1)  # a box tight enough that periodic images would bond
    structure = Structure.from_ase(atoms)
    assert structure.cell is not None and structure.pbc == (False, False, False)
    bonds = structure.bonds()
    assert len(bonds) == 4 and all(bond.shift == (0, 0, 0) for bond in bonds)
    assert len(replace(structure, pbc=(True, True, True)).bonds()) > 4  # control

    path = tmp_path / "box.extxyz"
    write(path, atoms)
    config = SceneConfig(Source.from_file(path))
    save(config, tmp_path / "box.yaml")
    loaded = load(tmp_path / "box.yaml")
    assert loaded == config
    assert loaded.structure().cell is not None and loaded.structure().pbc == (False,) * 3


def test_base_then_edits_gives_structure(diamond):  # F0.9
    config = edited_config(diamond)
    structure = config.base()
    assert not any(site.is_vacancy for site in structure.sites)
    for edit in config.edits:
        structure = edit.apply(structure)
    assert structure == config.structure()


@pytest.mark.parametrize(
    "orbital",
    [
        Hydrogenic("missing-site", 9999, 2, 0, 0),
        Hydrogenic("bad-l", 0, 2, 2, 0),
        Hybrid("bad-target", 0, 2, "sp3", Towards(9999)),
        Hybrid("bad-kind", 0, 2, "sp4", (0.0, 0.0, 1.0)),
        Combination("forward-ref", (("later", 1.0),)),
    ],
    ids=lambda orbital: orbital.id,
)
def test_invalid_orbital_records_raise(diamond, orbital):  # F0.10
    with pytest.raises(ValueError):
        replace(diamond, orbitals=(orbital,)).validate()


def test_orbital_on_a_vacancy_raises(diamond):  # F0.10
    config = edited_config(diamond)
    vacancy = config.edits[0].site
    with pytest.raises(ValueError, match="vacancy"):
        replace(config, orbitals=(Hydrogenic("on-vacancy", vacancy, 2, 0, 0),)).validate()


def test_changed_source_file_is_rejected(diamond):
    diamond.source.path.write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="changed since"):
        diamond.base()


def test_element_styles_come_from_defect_studio_data():
    assert atom_style("N").color == (0.19, 0.31, 0.97)
    assert vacancy_style().opacity == 0.35
