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
