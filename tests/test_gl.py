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
