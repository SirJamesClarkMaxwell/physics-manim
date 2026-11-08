"""F0b acceptance (PLAN.md): layered style (SPEC D23) and bonds to vacancies."""

import re
from dataclasses import replace

import numpy as np
import pytest
from ase import Atoms
from ase.build import bulk
from ase.io import write

from physics_manim.core.config import (
    Hydrogenic,
    SceneConfig,
    Source,
    Vacancy,
    from_dict,
    load,
    save,
)
from physics_manim.core.structure import BondRules, Site, Structure
from physics_manim.core.style import (
    ENDS,
    GLOBAL_STYLE_ENV,
    GRADIENT,
    OrbitalStyle,
    Style,
    StyleLayer,
    StyleSheet,
    global_layer,
    layer_from_dict,
    package_layer,
    paint_at,
    pattern_segments,
)

A_DIAMOND = 3.567  # Å
RED, GREEN, BLUE = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
CARBON = Site(7, "C", (0.0, 0.0, 0.0))


def diamond() -> Structure:
    return Structure.from_ase(bulk("C", "diamond", a=A_DIAMOND, cubic=True)).repeat((3, 3, 3))


def central_site(structure: Structure) -> int:
    positions = np.array([site.position for site in structure.sites])
    centre = np.array(structure.cell).sum(axis=0) / 2
    return structure.sites[int(np.argmin(np.linalg.norm(positions - centre, axis=1)))].id


def other_end(bond, site_id: int) -> int:
    return bond.b if bond.a == site_id else bond.a


def poscar(tmp_path):
    path = tmp_path / "POSCAR"
    write(path, bulk("C", "diamond", a=A_DIAMOND, cubic=True), format="vasp")
    return path


# --- F0b.1: layer order -----------------------------------------------------------------------


def test_each_layer_contributes():
    package = StyleLayer(species={"default": Style(RED, 1.0, "sphere", "solid", 1.0, True)})
    user = StyleLayer(species={"default": Style(opacity=0.9), "C": Style(shape="cube")})
    project = StyleLayer(species={"C": Style(mode="wireframe")}, sites={7: Style(visible=False)})
    style = StyleSheet((package, user, project)).site(CARBON)
    assert style == Style(RED, 1.0, "cube", "wireframe", 0.9, False)


def test_same_field_conflicts():
    # Layer beats specificity: a project default overrides a global entry for carbon.
    user = StyleLayer(species={"C": Style(color=RED)})
    project = StyleLayer(species={"default": Style(color=BLUE)})
    assert StyleSheet((user, project)).site(CARBON).color == BLUE
    # Within a layer the specific entry beats the default one.
    layer = StyleLayer(species={"default": Style(radius=0.3), "C": Style(radius=0.5)})
    assert StyleSheet((layer,)).site(CARBON).radius == 0.5
    # The site beats its category.
    layer = StyleLayer(species={"C": Style(mode="wireframe")}, sites={7: Style(mode="solid")})
    assert StyleSheet((layer,)).site(CARBON).mode == "solid"
    # None keeps the value from below.
    project = StyleLayer(species={"C": Style(radius=1.0)})
    assert StyleSheet((user, project)).site(CARBON).color == RED


# --- F0b.2: global style file -----------------------------------------------------------------


def test_global_style_file(tmp_path, monkeypatch):
    path = tmp_path / "style.yaml"
    path.write_text("schema_version: 1\nstyle:\n  species:\n    C: {color: [0, 1, 0]}\n")
    monkeypatch.setenv(GLOBAL_STYLE_ENV, str(path))
    assert StyleSheet((package_layer(), global_layer())).site(CARBON).color == (0, 1, 0)

    path.write_text("schema_version: 1\nstyle:\n  sites:\n    0: {visible: false}\n")
    with pytest.raises(ValueError, match="unknown keys"):
        global_layer()

    monkeypatch.setenv(GLOBAL_STYLE_ENV, str(tmp_path / "missing.yaml"))
    with pytest.raises(FileNotFoundError):
        global_layer()  # an explicitly named file must exist
    monkeypatch.delenv(GLOBAL_STYLE_ENV)
    assert global_layer() == StyleLayer()  # the default file is optional


def test_global_style_path_expands_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    (tmp_path / "mine.yaml").write_text(
        "schema_version: 1\nstyle:\n  species:\n    C: {radius: 2}\n"
    )
    monkeypatch.setenv(GLOBAL_STYLE_ENV, "~/mine.yaml")
    assert global_layer().species["C"].radius == 2


def test_frozen_global_style_makes_render_reproducible(tmp_path, monkeypatch):
    style_file = tmp_path / "style.yaml"
    style_file.write_text("schema_version: 1\nstyle:\n  species:\n    C: {color: [1, 0, 0]}\n")
    monkeypatch.setenv(GLOBAL_STYLE_ENV, str(style_file))
    frozen = SceneConfig(Source.from_file(poscar(tmp_path))).freeze_global_style()
    save(frozen, tmp_path / "scene.yaml")

    style_file.write_text("schema_version: 1\nstyle:\n  species:\n    C: {color: [0, 0, 1]}\n")
    loaded = load(tmp_path / "scene.yaml")
    assert loaded.style_sheet().site(CARBON).color == (1, 0, 0)
    live = replace(loaded, global_style=None)
    assert live.style_sheet().site(CARBON).color == (0, 0, 1)
    disabled = replace(loaded, global_style=StyleLayer())
    assert disabled.style_sheet().site(CARBON).color == package_layer().species["C"].color


# --- Site overrides through occupancy changes ---------------------------------------------------


def test_site_override_stays_when_the_atom_becomes_a_vacancy():
    base = diamond()
    site_id = central_site(base)
    project = StyleLayer(sites={site_id: Style(color=GREEN, visible=False)})
    sheet = StyleSheet((package_layer(), project))
    vacancy = sheet.site(base.with_vacancy(site_id).site(site_id))
    assert (vacancy.color, vacancy.visible) == (GREEN, False)
    assert vacancy.mode == "ghost"  # not overridden, so it comes from the vacancy category


# --- F0b.3: bonds to vacancies ----------------------------------------------------------------


def test_vacancy_bonds_in_a_supercell():
    base = diamond()
    vacancy = central_site(base)
    with_vacancy = base.with_vacancy(vacancy)
    bonds = with_vacancy.vacancy_bonds()
    assert len(bonds) == 4
    assert all(vacancy in (bond.a, bond.b) for bond in bonds)
    assert all(bond.length == pytest.approx(1.545, abs=1e-3) for bond in bonds)
    assert len(with_vacancy.bonds()) == 428

    nitrogen = other_end(bonds[0], vacancy)
    nv = with_vacancy.with_substitution(nitrogen, "N")
    ends = sorted(nv.site(other_end(bond, vacancy)).species for bond in nv.vacancy_bonds())
    assert ends == ["C", "C", "C", "N"]
    assert len(nv.vacancy_bonds(BondRules(hidden=(nv.vacancy_bonds()[0].key,)))) == 3

    divacancy = with_vacancy.with_vacancy(nitrogen)
    assert len(divacancy.vacancy_bonds()) == 6  # 3 atoms around each vacancy, none between them


def test_vacancy_bonds_through_periodic_images():
    primitive = Structure.from_ase(bulk("C", "diamond", a=A_DIAMOND)).with_vacancy(0)
    bonds = primitive.vacancy_bonds()
    assert {(bond.a, bond.b) for bond in bonds} == {(0, 1)}
    assert len({bond.shift for bond in bonds}) == 4
    assert len(primitive.vacancy_bonds(BondRules(hidden=(bonds[0].key,)))) == 3

    chain = Atoms("C2", positions=[(0, 0, 0), (1.4, 0, 0)], cell=[2.8, 10, 10], pbc=(1, 0, 0))
    bonds = Structure.from_ase(chain).with_vacancy(0).vacancy_bonds()
    assert sorted(bond.shift for bond in bonds) == [(-1, 0, 0), (0, 0, 0)]  # both sides of 0


def test_hidden_beats_manual():
    structure = Structure.from_ase(bulk("C", "diamond", a=A_DIAMOND))
    # The same bond written with reversed ends and the opposite shift.
    rules = BondRules(manual=((0, 1, (-1, 0, 0)),), hidden=((1, 0, (1, 0, 0)),))
    keys = [bond.key for bond in structure.bonds(rules)]
    assert (0, 1, (-1, 0, 0)) not in keys and len(keys) == 3
    with_vacancy = structure.with_vacancy(0)
    assert len(with_vacancy.vacancy_bonds(rules)) == 3


def test_vacancy_without_source_species():
    sites = (Site(0, None, (0.0, 0.0, 0.0)), Site(1, "C", (1.5, 0.0, 0.0)))
    structure = Structure(sites)
    assert structure.vacancy_bonds() == ()  # no radius to guess from
    manual = structure.vacancy_bonds(BondRules(manual=((0, 1, (0, 0, 0)),)))
    assert [(bond.a, bond.b, bond.manual) for bond in manual] == [(0, 1, True)]


def test_manual_bond_between_two_vacancies_is_rejected(tmp_path):
    config = SceneConfig(
        Source.from_file(poscar(tmp_path)),
        edits=(Vacancy(0), Vacancy(1)),
        bonds=BondRules(manual=((0, 1, (0, 0, 0)),)),
    )
    with pytest.raises(ValueError, match="two vacancies"):
        config.validate()


# --- Bond style ---------------------------------------------------------------------------------


def test_vacancy_bond_style():
    base = diamond()
    structure = base.with_vacancy(central_site(base))
    project = StyleLayer(vacancy_bonds={"C": Style(color=(1.0, 1.0, 0.0))})
    sheet = StyleSheet((package_layer(), project))
    vacancy_bond = sheet.bond(structure, structure.vacancy_bonds()[0])
    assert vacancy_bond.pattern == "dashed" and vacancy_bond.color == (1.0, 1.0, 0.0)
    atom_bond = sheet.bond(structure, structure.bonds()[0])
    assert (atom_bond.shape, atom_bond.pattern) == ("cylinder", "solid")


def test_bond_halves_take_end_colours():
    base = diamond()
    vacancy = central_site(base)
    structure = base.with_vacancy(vacancy)
    user = StyleLayer(bonds={"default": Style(color=RED)})
    project = StyleLayer(
        bonds={"default": Style(color=ENDS)},
        vacancy_bonds={"default": Style(color=ENDS)},
        sites={vacancy: Style(color=GREEN)},
    )
    sheet = StyleSheet((package_layer(), user, project))
    bond = structure.bonds()[0]
    carbon = package_layer().species["C"].color
    assert sheet.bond_paint(structure, bond) == (
        (0, carbon),
        (0.5, carbon),
        (0.5, carbon),
        (1, carbon),
    )
    vacancy_bond = structure.vacancy_bonds()[0]
    colors = {color for _, color in sheet.bond_paint(structure, vacancy_bond)}
    assert colors == {carbon, GREEN}  # vacancy half from the vacancy's final style
    assert StyleSheet((package_layer(), user)).bond_paint(structure, bond) == ((0, RED), (1, RED))


def test_bond_gradients_and_patterns():
    base = diamond()
    vacancy = central_site(base)
    nv = base.with_vacancy(vacancy)
    nitrogen = other_end(nv.vacancy_bonds()[0], vacancy)
    nv = nv.with_substitution(nitrogen, "N")
    stops = (RED, GREEN, BLUE)
    project = StyleLayer(
        bonds={"C-N": Style(color=stops, pattern="dotted"), "C-C": Style(color=GRADIENT)},
        vacancy_bonds={"default": Style(color=stops, pattern="dashdot")},
    )
    sheet = StyleSheet((package_layer(), project))
    carbon = package_layer().species["C"].color
    cc = next(b for b in nv.bonds() if nitrogen not in (b.a, b.b))
    assert sheet.bond_paint(nv, cc) == ((0, carbon), (1, carbon))
    # Explicit stops run C -> N whichever end the bond lists first.
    cn = next(b for b in nv.bonds() if nitrogen in (b.a, b.b))
    paint = sheet.bond_paint(nv, cn)
    at_nitrogen = paint[-1][1] if cn.b == nitrogen else paint[0][1]
    assert at_nitrogen == BLUE and [t for t, _ in paint] == [0, 0.5, 1]
    assert sheet.bond(nv, cn).pattern == "dotted"
    # ... and from the atom to the vacancy on vacancy bonds.
    vb = nv.vacancy_bonds()[0]
    paint = sheet.bond_paint(nv, vb)
    at_vacancy = paint[0][1] if vb.a == vacancy else paint[-1][1]
    assert at_vacancy == BLUE and sheet.bond(nv, vb).pattern == "dashdot"


def test_bond_visibility_follows_its_ends():
    base = diamond()
    vacancy = central_site(base)
    structure = base.with_vacancy(vacancy)
    atom = other_end(structure.vacancy_bonds()[0], vacancy)
    project = StyleLayer(sites={atom: Style(visible=False), vacancy: Style(visible=False)})
    sheet = StyleSheet((package_layer(), project))
    for bond in structure.bonds() + structure.vacancy_bonds():
        expected = atom not in (bond.a, bond.b) and vacancy not in (bond.a, bond.b)
        assert sheet.bond(structure, bond).visible is expected

    primitive = Structure.from_ase(bulk("C", "diamond", a=A_DIAMOND))
    sheet = StyleSheet((package_layer(),))
    crossing = [bond for bond in primitive.bonds() if any(bond.shift)]
    assert crossing and all(sheet.bond(primitive, bond).visible for bond in crossing)


# --- F0b.4: validation --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({"species": {"C": {"shape": "dashed"}}}, "species.C.shape"),
        ({"bonds": {"default": {"shape": "cube"}}}, "bonds.default.shape"),
        ({"bonds": {"C-C": {"mode": "ghost"}}}, "bonds.C-C.mode"),
        ({"bonds": {"N-C": {}}}, "sorted pair"),
        ({"bonds": {"C-default": {}}}, "unknown chemical symbol"),
        ({"species": {"Xx": {}}}, "unknown chemical symbol"),
        ({"species": {"C": {"colour": [0, 0, 0]}}}, "unknown keys"),
        ({"species": {"C": {"color": [2, 0, 0]}}}, "species.C.color"),
        ({"species": {"C": {"color": [0, 0]}}}, "species.C.color"),
        ({"species": {"C": {"color": "ends"}}}, "species.C.color"),
        ({"species": {"C": {"pattern": "dashed"}}}, "species.C.pattern"),
        ({"bonds": {"default": {"pattern": "wavy"}}}, "bonds.default.pattern"),
        ({"bonds": {"default": {"color": [[1, 0, 0]]}}}, "two RGB stops"),
        ({"bonds": {"default": {"color": [[1, 0, 0], [0, 2, 0]]}}}, "bonds.default.color"),
        ({"species": {"C": {"visible": "false"}}}, "species.C.visible"),
        ({"species": {"C": {"radius": float("nan")}}}, "species.C.radius"),
        ({"vacancies": {"default": {"opacity": 2}}}, "vacancies.default.opacity"),
        ({"orbitals": {"s": {"isovalue": -1}}}, "orbitals.s.isovalue"),
    ],
)
def test_style_validation(data, message):
    with pytest.raises(ValueError, match=re.escape(message)):
        layer_from_dict(data)


def test_python_built_styles_are_validated_too():
    with pytest.raises(ValueError, match="color"):
        StyleLayer(species={"C": Style(color=(2.0, 0.0, 0.0))})


def test_orbital_style_keys_are_ids(tmp_path):
    config = SceneConfig(
        Source.from_file(poscar(tmp_path)), style=StyleLayer(orbitals={"default": OrbitalStyle()})
    )
    with pytest.raises(ValueError, match="no orbital 'default'"):
        config.validate()


# --- F0b.5: YAML ------------------------------------------------------------------------------


def test_yaml_round_trip_with_every_category(tmp_path):
    style = StyleLayer(
        species={"default": Style(opacity=0.8), "C": Style(color=(0.1, 0.1, 0.1), shape="cube")},
        vacancies={"C": Style(mode="wireframe", radius=0.5)},
        bonds={
            "default": Style(radius=0.05, color=ENDS),
            "C-N": Style(shape="line", color=(RED, BLUE), pattern="dotted"),
            "C-C": Style(color=GRADIENT),
        },
        vacancy_bonds={"N": Style(color=(1.0, 0.0, 0.0), visible=False)},
        sites={0: Style(visible=False)},
        orbitals={"s": OrbitalStyle(0.02, ((1, 0, 0), (0, 0, 1)), False)},
    )
    config = SceneConfig(
        Source.from_file(poscar(tmp_path)),
        edits=(Vacancy(1),),
        style=style,
        orbitals=(Hydrogenic("s", 0, 2, 0, 0),),
        global_style=StyleLayer(species={"C": Style(radius=0.2)}),
    )
    save(config, tmp_path / "scene.yaml")
    assert load(tmp_path / "scene.yaml") == config


def test_f0_style_section_still_loads(tmp_path):
    path = poscar(tmp_path)
    data = {
        "schema_version": 1,
        "source": {"path": "POSCAR", "sha256": Source.from_file(path).sha256},
        "style": {
            "species": {"C": {"radius": 0.3}},
            "sites": {0: {"color": [0.7, 0.2, 0.8], "visible": True}},
        },
    }
    config = from_dict(data, tmp_path)
    assert config.style.species["C"].radius == 0.3
    assert config.style.sites[0].visible is True


# --- F0b.6: package defaults --------------------------------------------------------------------


def test_package_defaults():
    assert package_layer().bonds["default"].color == GRADIENT
    assert package_layer().vacancy_bonds["default"].color == GRADIENT
    sheet = StyleSheet((package_layer(),))
    silicon = sheet.site(Site(0, "Si", (0.0, 0.0, 0.0)))
    oxygen = sheet.site(Site(1, "O", (0.0, 0.0, 0.0)))
    assert silicon.color != oxygen.color
    assert oxygen.color == (1.0, 0.05, 0.05)  # Defect-Studio value kept
    vacancy = sheet.site(Site(2, None, (0.0, 0.0, 0.0), source_species="C"))
    assert (vacancy.mode, vacancy.opacity) == ("ghost", 0.35)
    unknown = sheet.site(Site(3, "Og", (0.0, 0.0, 0.0)))
    assert unknown.radius == 0.40 and unknown.shape == "sphere"


def reversed_bond(bond):
    return bond._replace(a=bond.b, b=bond.a, shift=tuple(-x for x in bond.shift))


def colour_at_site(paint, bond, site_id):
    return paint[0][1] if bond.a == site_id else paint[-1][1]


def test_paint_does_not_depend_on_end_order():  # F0b.10, round 4 #3
    base = diamond()
    vacancy = central_site(base)
    nv = base.with_vacancy(vacancy)
    nitrogen = other_end(nv.vacancy_bonds()[0], vacancy)
    nv = nv.with_substitution(nitrogen, "N")
    project = StyleLayer(
        bonds={"C-N": Style(color=(RED, GREEN, BLUE)), "C-C": Style(color=(RED, BLUE))},
        vacancy_bonds={"default": Style(color=(RED, BLUE))},
        species={"N": Style(color=GREEN)},
    )
    sheet = StyleSheet((package_layer(), project))
    cn = next(b for b in nv.bonds() if nitrogen in (b.a, b.b))
    cc = next(b for b in nv.bonds() if nitrogen not in (b.a, b.b))
    vb = nv.vacancy_bonds()[0]
    for bond, site, expected in (
        (cn, nitrogen, BLUE),
        (cc, min(cc.a, cc.b), RED),
        (vb, vacancy, BLUE),
    ):
        for representation in (bond, reversed_bond(bond)):
            paint = sheet.bond_paint(nv, representation)
            assert colour_at_site(paint, representation, site) == expected
    # A gradient between different end colours keeps each colour at its own end.
    gradient = StyleSheet((package_layer(), replace(project, bonds={"C-N": Style(color=GRADIENT)})))
    for representation in (cn, reversed_bond(cn)):
        paint = gradient.bond_paint(nv, representation)
        assert colour_at_site(paint, representation, nitrogen) == GREEN


def test_paint_at_interpolates_and_jumps():
    stops = ((0.0, RED), (0.5, RED), (0.5, BLUE), (1.0, BLUE))
    assert paint_at(stops, 0.25) == RED and paint_at(stops, 0.75) == BLUE
    assert paint_at(stops, 0.5) == BLUE  # the colour after the jump, no division by zero
    assert paint_at(((0.0, RED), (1.0, BLUE)), 0.5) == (0.5, 0.0, 0.5)


def test_pattern_segments():
    assert pattern_segments("solid", 1.5, 0.1) == [(0.0, 1.0, "dash")]
    assert pattern_segments("dashed", 0.3, 0.1) == [(0.0, 1.0, "dash")]  # too short: whole
    for pattern in ("dashed", "dotted", "dashdot"):
        segments = pattern_segments(pattern, 1.545, 0.06)
        assert len(segments) > 1
        assert all(0 <= t0 < t1 <= 1 for t0, t1, _ in segments)
        assert segments[0][0] == pytest.approx(1 - segments[-1][1])  # centred
    dots = pattern_segments("dotted", 1.545, 0.06)
    assert all((t1 - t0) * 1.545 == pytest.approx(0.12) for t0, t1, kind in dots if kind == "dot")
    kinds = [kind for _, _, kind in pattern_segments("dashdot", 1.545, 0.06)]
    assert kinds[:2] == ["dash", "dot"]


def test_vacancy_takes_its_element_style():
    na = Site(0, None, (0.0, 0.0, 0.0), source_species="Na")
    package = StyleSheet((package_layer(),))
    vacancy = package.site(na)
    sodium = package_layer().species["Na"]
    assert (vacancy.color, vacancy.radius) == (sodium.color, sodium.radius)
    assert (vacancy.mode, vacancy.opacity, vacancy.outline) == ("ghost", 0.35, "dashed")
    project = StyleLayer(species={"Na": Style(radius=0.38)}, vacancies={"Na": Style(color=RED)})
    vacancy = StyleSheet((package_layer(), project)).site(na)
    assert (vacancy.radius, vacancy.color) == (0.38, RED)


def test_labels():
    project = StyleLayer(
        species={"Na": Style(label="auto"), "Cl": Style(label=r"\mathrm{Cl}^-")},
        vacancies={"default": Style(label="auto")},
    )
    sheet = StyleSheet((package_layer(), project))
    assert sheet.label_tex(Site(0, "Na", (0.0, 0.0, 0.0))) == r"\mathrm{Na}"
    assert sheet.label_tex(Site(1, "Cl", (0.0, 0.0, 0.0))) == r"\mathrm{Cl}^-"
    vacancy = Site(2, None, (0.0, 0.0, 0.0), source_species="Cl")
    assert sheet.label_tex(vacancy) == r"V_{\mathrm{Cl}}"
    assert StyleSheet((package_layer(),)).label_tex(vacancy) is None


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({"bonds": {"default": {"outline": "dashed"}}}, "bonds.default.outline"),
        ({"species": {"C": {"outline": "wavy"}}}, "species.C.outline"),
        ({"vacancy_bonds": {"default": {"label": "x"}}}, "vacancy_bonds.default.label"),
        ({"species": {"C": {"label": 3}}}, "species.C.label"),
    ],
)
def test_outline_and_label_validation(data, message):
    with pytest.raises(ValueError, match=re.escape(message)):
        layer_from_dict(data)


def test_vacancy_style_follows_layer_order():  # review round 5 #7
    vacancy = Site(0, None, (0.0, 0.0, 0.0), source_species="C")
    user = StyleLayer(vacancies={"C": Style(color=RED)})
    project = StyleLayer(species={"default": Style(color=BLUE, opacity=0.8)})
    style = StyleSheet((package_layer(), user, project)).site(vacancy)
    assert style.color == BLUE  # the project layer beats the global vacancy entry
    assert style.opacity == 0.8  # and the package's vacancy opacity
