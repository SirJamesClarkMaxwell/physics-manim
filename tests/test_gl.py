"""F1: the manimgl structure mobject (construction and model swaps; rendering is in tools/)."""

from ase.build import bulk

from physics_manim.core.structure import Structure as Model
from physics_manim.core.style import Style, StyleLayer, StyleSheet, package_layer
from physics_manim.gl import Structure


def diamond(reps=(2, 2, 2)) -> Model:
    return Model.from_ase(bulk("C", "diamond", a=3.567, cubic=True)).repeat(reps)


def test_one_mobject_per_site_and_bond():
    model = diamond()
    mob = Structure(model)
    assert set(mob.atoms) == {site.id for site in model.sites}
    assert set(mob.bonds) == {bond.key for bond in model.bonds()}
    inside = Structure(model, periodic_bonds=False)
    assert all(not any(key[2]) for key in inside.bonds)
    assert len(inside.bonds) < len(mob.bonds)


def test_hidden_sites_have_no_geometry():
    model = diamond()
    sheet = StyleSheet((package_layer(), StyleLayer(sites={0: Style(visible=False)})))
    mob = Structure(model, sheet=sheet)
    assert not mob.atom(0).get_family()[1:] and not mob.atom(0).has_points()
    assert all(not mob.bond(key).has_points() for key in mob.bonds_of(0))


def test_vacancy_swap_replaces_only_touched_mobjects():
    model = diamond()
    mob = Structure(model)
    untouched = {key: m for key, m in mob.bonds.items() if 0 not in key[:2]}
    change = mob.replace_model(model.with_vacancy(0))
    assert set(change["old_sites"]) == {0}
    assert set(change["old_bonds"]) == set(mob.bonds_of(0))
    assert len(change["new_bonds"]) == 4  # bonds to the new vacancy
    mob.commit(change)
    assert mob.model.site(0).is_vacancy
    assert all(mob.bonds[key] is m for key, m in untouched.items())
    assert set(mob.bonds) == {b.key for b in model.with_vacancy(0).bonds()} | {
        b.key for b in model.with_vacancy(0).vacancy_bonds()
    }


def test_supercell_swap_keeps_original_sites():
    cell = Model.from_ase(bulk("NaCl", "rocksalt", a=5.64, cubic=True))
    mob = Structure(cell, periodic_bonds=False)
    originals = {i: mob.atom(i) for i in mob.atoms}
    change = mob.replace_model(cell.repeat((2, 1, 1)))
    assert not change["old_sites"]  # the first cell stays as it is
    assert set(change["new_sites"]) == set(range(8, 16))
    mob.commit(change)
    assert all(mob.atom(i) is m for i, m in originals.items())
    assert len(mob.atoms) == 16
    assert set(mob.bonds) == {b.key for b in mob.model.bonds() if not any(b.shift)}


def test_vacancy_site_has_outline_and_label():
    model = diamond((1, 1, 1)).with_vacancy(0)
    sheet = StyleSheet((package_layer(), StyleLayer(vacancies={"default": Style(label="auto")})))
    ghost = Structure(model, sheet=sheet).atom(0)
    assert hasattr(ghost, "body") and len(ghost.submobjects) == 3  # body, dashed outline, label


# --- review round 5 ---------------------------------------------------------------------------

from physics_manim.core.structure import Site
from physics_manim.gl.animations import (
    BuildFromBasis,
    GrowSupercell,
    ShowNeighbors,
)


def ghost_with_label():
    model = diamond((1, 1, 1)).with_vacancy(0)
    sheet = StyleSheet((package_layer(), StyleLayer(vacancies={"default": Style(label="auto")})))
    return Structure(model, sheet=sheet).atom(0)


def test_billboards_follow_their_own_copy():
    import numpy as np

    copy = ghost_with_label().copy().shift([5, 0, 0])
    copy.update(0)
    outline = copy.submobjects[1]
    assert np.allclose(outline.get_center(), copy.body.get_center(), atol=1e-6)


def test_billboards_keep_the_body_scale():
    ghost = ghost_with_label()
    width = ghost.submobjects[1].get_width()
    ghost.body.scale(2)
    ghost.update(0)
    assert abs(ghost.submobjects[1].get_width() - 2 * width) < 1e-6


def test_supercell_with_non_contiguous_ids():
    sites = (Site(5, "C", (0.0, 0.0, 0.0)), Site(7, "C", (0.89, 0.89, 0.89)))
    model = Model(sites, cell=((3.57, 0, 0), (0, 3.57, 0), (0, 0, 3.57)), pbc=(True,) * 3)
    assert {s.id for s in model.repeat((2, 1, 1)).sites} == {5, 7, 13, 15}
    GrowSupercell(Structure(model), (2, 1, 1))  # builds without KeyError


def test_empty_operations_do_not_crash():
    lone = Model((Site(0, "C", (0.0, 0.0, 0.0)),))
    ShowNeighbors(Structure(lone), 0)
    mob = Structure(lone)
    BuildFromBasis(mob, {0: (0.0, 0.0, 0.0)})
    GrowSupercell(Structure(diamond((1, 1, 1))), (1, 1, 1))


def test_waves_are_invisible_outside_their_phase():
    mob = Structure(diamond())
    centre = next(iter(mob.atoms))
    animation = ShowNeighbors(mob, centre, shells=2, wave=True)
    assert all(w.get_opacity() == 0 for w in animation.waves)
    animation.begin()
    animation.interpolate(1.0)
    assert all(w.get_opacity() == 0 for w in animation.waves)


# --- speaker feedback, round 2 (F1c) and review round 6 ------------------------------------

import itertools

import numpy as np
import pytest
from manimlib import Scene

from physics_manim.core.lattice import from_lattice
from physics_manim.gl.animations import (
    VACANCY_BOND_MODES,
    VACANCY_MODES,
    CreateVacancy,
    Substitute,
    _arrow,
)

A_NACL = 5.64
FCC = [(0, A_NACL / 2, A_NACL / 2), (A_NACL / 2, 0, A_NACL / 2), (A_NACL / 2, A_NACL / 2, 0)]


@pytest.fixture
def scene():
    return Scene(skip_animations=True)  # no window; play() runs begin, finish and clean-up


def _drawn(mob):
    return any(part.has_points() for part in mob.get_family())


def _opacity(mob):
    return max(part.get_opacity() for part in mob.get_family() if part.has_points())


def _points(mob):
    return np.vstack([part.get_points() for part in mob.get_family() if part.has_points()])


def _size(mob):
    return np.ptp(_points(mob), axis=0).max()


def nacl_cube():
    def in_cube(p):
        return bool(np.all(p >= -1e-6) and np.all(p <= A_NACL + 1e-6))

    basis = [("Na", (0, 0, 0)), ("Cl", (A_NACL / 2, 0, 0))]
    return from_lattice(FCC, basis, points=[(-2, 3)] * 3, keep=in_cube)


def labelled_vacancies():
    return StyleSheet((package_layer(), StyleLayer(vacancies={"default": Style(label="auto")})))


@pytest.mark.parametrize(
    ("how", "bonds"), list(itertools.product(VACANCY_MODES, VACANCY_BOND_MODES))
)
def test_every_vacancy_choreography_ends_in_the_vacancy(scene, how, bonds):
    mob = Structure(diamond((1, 1, 1)), periodic_bonds=False, frame=scene.frame)
    scene.add(mob)
    scene.play(CreateVacancy(mob, 0, how=how, bonds=bonds))
    assert mob.model.site(0).is_vacancy
    assert [m for m in scene.mobjects if m is not scene.frame] == [mob]  # one object in scene
    parts = [*mob.atoms.values(), *mob.bonds.values()]
    assert {id(m) for m in mob.submobjects} == {id(m) for m in parts}  # no helper left over
    assert all(_opacity(mob.bond(k)) > 0 for k in mob.bonds_of(0))


def test_vacancy_arguments():
    mob = Structure(diamond((1, 1, 1)))
    with pytest.raises(ValueError, match="how"):
        CreateVacancy(mob, 0, how="explode")
    with pytest.raises(ValueError, match="bonds"):
        CreateVacancy(mob, 0, bonds="explode")
    assert CreateVacancy(mob, 0, how="morph").run_time == 2.0


def test_regrown_bonds_wait_until_the_old_ones_are_gone():
    mob = Structure(diamond((1, 1, 1)), periodic_bonds=False)
    animation = CreateVacancy(mob, 0, how="together", bonds="regrow")
    animation.begin()
    animation.interpolate(0.45)  # old bonds still retracting
    assert all(_size(m) < 1e-3 for m in animation.change["new_bonds"].values())
    animation.interpolate(1.0)
    assert all(_size(m) > 0.1 for m in animation.change["new_bonds"].values())


def test_morphing_vacancy_keeps_its_outline_facing_the_camera(scene):
    mob = Structure(diamond((1, 1, 1)), sheet=labelled_vacancies(), frame=scene.frame)
    animation = CreateVacancy(mob, 0, how="morph")
    animation.begin()
    animation.interpolate(0.5)
    mob.update(0)
    outline = animation.temporary[0].submobjects[0]
    before = _points(outline).copy()
    scene.frame.increment_theta(0.8)
    mob.update(0)
    assert not np.allclose(_points(outline), before)  # turned with the camera
    body = animation.change["old_sites"][0]
    assert np.allclose(outline.get_center(), body.get_center(), atol=2e-3)  # dashes: uneven box


def test_fade_substitution_overlaps():
    mob = Structure(diamond((1, 1, 1)))
    animation = Substitute(mob, 0, "N", how="fade")
    assert animation.run_time == 1.2
    assert Substitute(mob, 0, "N", how="ring").run_time == 2.5
    animation.begin()
    animation.interpolate(0.5)
    old, new = animation.change["old_sites"][0], animation.change["new_sites"][0]
    assert _opacity(old) > 0.05 and _opacity(new) > 0.05  # both on screen at once


def test_supercell_copy_lands_before_its_joining_bonds():
    cell = Model.from_ase(bulk("NaCl", "rocksalt", a=A_NACL, cubic=True))
    mob = Structure(cell, periodic_bonds=False)
    animation = GrowSupercell(mob, (2, 1, 1))
    new_bonds = animation.change["new_bonds"].items()
    inner = [m for k, m in new_bonds if k[0] >= 8 and k[1] >= 8]
    joins = [m for k, m in new_bonds if min(k[:2]) < 8 <= max(k[:2])]
    assert inner and joins
    copy = animation.change["new_sites"][12]
    landing = mob.point(animation.change["model"].site(12).position)
    animation.begin()
    animation.interpolate(0.4)  # the copy is still sliding
    assert np.linalg.norm(copy.get_center() - landing) > 0.01
    assert all(_opacity(m) > 0.3 for m in inner)  # its own bonds come with it
    assert all(_opacity(m) < 1e-6 for m in joins)
    animation.interpolate(1.0)
    assert np.allclose(copy.get_center(), landing, atol=1e-6)
    assert all(_opacity(m) > 0.99 for m in joins)


def test_lattice_points_stay_inside_the_crystal(scene):
    model, origins = nacl_cube()
    mob = Structure(model)
    animation = BuildFromBasis(mob, origins, lattice=FCC)
    dots, arrows = animation.lattice_mobjects.submobjects
    assert len(dots.submobjects) == 14  # corners and face centres of the fcc cube
    animation.begin()
    assert mob.submobjects[:2] == [dots, arrows]  # drawn before the atoms and hidden bonds
    animation.finish()
    animation.clean_up_from_scene(scene)
    assert dots not in mob.submobjects


def test_lattice_points_of_a_basis_off_its_points():
    model, origins = from_lattice(4 * np.identity(3), [("C", (1, 1, 1))], (2, 1, 1))
    animation = BuildFromBasis(Structure(model), origins)
    assert len(animation.lattice_mobjects.submobjects[0].submobjects) == 2


def test_arrows_start_on_a_drawn_lattice_point():
    lattice = 4 * np.identity(3)
    model, origins = from_lattice(lattice, [("C", (0, 0, 0))], ((2, 4), 2, 2))
    mob = Structure(model)
    arrows = BuildFromBasis(mob, origins, lattice=lattice).lattice_mobjects.submobjects[1]
    start = mob.point((8, 0, 0))  # the lattice's own zero is not in this fragment
    for arrow in arrows.submobjects:
        shaft = arrow.submobjects[0].get_points()
        assert np.linalg.norm(shaft - start, axis=1).min() < 0.05


def test_arrow_tip_ends_on_the_lattice_point():
    end = np.array([1.0, 2.0, 0.5])
    arrow = _arrow(np.zeros(3), end, "#ff0000")
    points = _points(arrow)
    assert np.allclose(points[np.argmax(points @ end)], end, atol=1e-6)


def test_see_through_parts_are_drawn_last():
    mob = Structure(diamond((1, 1, 1)).with_vacancy(0))  # ghost and vacancy bonds see-through
    flags = [_opacity(m) < 1 for m in mob.submobjects if _drawn(m)]
    assert any(flags) and flags == sorted(flags)


def test_a_vacancy_is_drawn_after_a_substitution_behind_it(scene):
    mob = Structure(diamond((1, 1, 1)), frame=scene.frame)
    scene.add(mob)
    scene.play(CreateVacancy(mob, 0))
    animation = Substitute(mob, 1, "N", how="fade")
    animation.begin()
    order = [id(m) for m in mob.submobjects]
    ghost = order.index(id(mob.atom(0)))
    assert ghost > order.index(id(animation.change["old_sites"][1]))
    assert ghost > order.index(id(animation.change["new_sites"][1]))
