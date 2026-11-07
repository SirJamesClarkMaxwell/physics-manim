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
from manimlib import OUT, FadeIn, GrowFromCenter, Scene

from physics_manim.core.lattice import basis_origins, from_lattice
from physics_manim.gl.animations import (
    SUBSTITUTIONS,
    VACANCY_BOND_MODES,
    VACANCY_MODES,
    CreateVacancy,
    ShowLatticeVectors,
    Substitute,
    _face_arrow,
    _flat_arrow,
)
from physics_manim.gl.structure import _see_through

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


def test_supercell_copy_slides_out_with_its_bonds_stretching():
    cell = Model.from_ase(bulk("NaCl", "rocksalt", a=A_NACL, cubic=True))
    mob = Structure(cell, periodic_bonds=False)
    animation = GrowSupercell(mob, (2, 1, 1))
    change = animation.change
    joins = [(k, m) for k, m in change["new_bonds"].items() if min(k[:2]) < 8 <= max(k[:2])]
    assert joins
    copy = change["new_sites"][12]
    landing = mob.point(change["model"].site(12).position)
    offset = np.array(cell.cell[0]) * mob.scale_factor

    def centre(i):
        atom = change["new_sites"][i] if i in change["new_sites"] else mob.atom(i)
        return atom.get_center()

    animation.begin()
    animation.interpolate(0.0)  # the copy starts on the cell already on screen
    assert np.allclose(copy.get_center(), landing - offset, atol=1e-6)
    animation.interpolate(0.75)  # sliding out, past the atoms it bonds to
    assert landing[0] - offset[0] < copy.get_center()[0] < landing[0] - 0.01
    for key, bond in joins:  # attached to both atoms where they are now
        midpoint = (centre(key[0]) + centre(key[1])) / 2
        assert np.allclose(bond.get_center(), midpoint, atol=0.05)
    animation.interpolate(0.3)  # ends still crossing: the joining bonds have no length yet
    assert all(np.ptp(_points(m) @ [1.0, 0.0, 0.0]) < 1e-3 for _, m in joins)  # all along x
    animation.interpolate(1.0)
    assert np.allclose(copy.get_center(), landing, atol=1e-6)
    assert all(_opacity(m) > 0.99 and _size(m) > 0.1 for _, m in joins)


def test_lattice_points_are_optional_and_stay_inside_the_crystal(scene):
    model, origins = nacl_cube()
    assert not BuildFromBasis(Structure(model), origins).dots.submobjects  # off by default
    mob = Structure(model)
    animation = BuildFromBasis(mob, origins, points=True)
    assert len(animation.dots.submobjects) == 14  # corners and face centres of the fcc cube
    animation.begin()
    assert mob.submobjects[0] is animation.dots  # drawn before the atoms and hidden bonds
    animation.finish()
    animation.clean_up_from_scene(scene)
    assert animation.dots not in mob.submobjects


def test_lattice_points_of_a_basis_off_its_points():
    model, origins = from_lattice(4 * np.identity(3), [("C", (1, 1, 1))], (2, 1, 1))
    animation = BuildFromBasis(Structure(model), origins, points=True)
    assert len(animation.dots.submobjects) == 2


def test_build_takes_animation_classes_for_its_parts():
    model, origins = nacl_cube()
    mob = Structure(model)
    seen = []

    def bond_animation(bond):
        seen.append(bond)
        return FadeIn(bond)

    BuildFromBasis(mob, origins, atom_animation=FadeIn, bond_animation=bond_animation)
    assert len(seen) == len(mob.bonds) == 54


def test_lattice_vectors_grow_from_their_start_and_face_the_camera(scene):
    model, _ = nacl_cube()
    mob = Structure(model, frame=scene.frame)
    scene.add(mob)
    animation = ShowLatticeVectors(mob, FCC)
    arrows = animation.arrows.submobjects
    animation.begin()
    animation.interpolate(0.1)  # growing
    start = mob.point((0, 0, 0))
    for arrow, vector in zip(arrows, FCC, strict=True):
        reach = np.max((arrow.get_points() - start) @ np.asarray(vector))
        assert 0 < reach < 0.9 * (np.asarray(vector) @ vector) * mob.scale_factor
    animation.interpolate(0.5)  # grown: the tip on the lattice point
    for arrow, vector in zip(arrows, FCC, strict=True):
        end = start + np.asarray(vector) * mob.scale_factor
        tip = arrow.get_points()[np.argmax(arrow.get_points() @ np.asarray(vector))]
        assert np.allclose(tip, end, atol=1e-6)
    scene.frame.increment_phi(0.7)
    view = scene.frame.get_orientation().as_matrix() @ OUT
    for arrow in arrows:
        _face_arrow(arrow)
        points = arrow.get_points() - arrow.start
        normal = np.linalg.svd(points - points.mean(axis=0))[2][-1]  # of the arrow's plane
        assert abs(normal @ arrow.vector) < 1e-6
        side = np.cross(normal, arrow.vector / np.linalg.norm(arrow.vector))
        assert abs(side @ view) < 1e-6  # its width lies across the line of sight
    animation.interpolate(1.0)
    animation.finish()
    animation.clean_up_from_scene(scene)
    assert all(a not in mob.get_family() and a not in scene.mobjects for a in arrows)
    kept = ShowLatticeVectors(mob, FCC, keep=True)
    scene.play(kept)
    assert kept.arrows in scene.mobjects


def test_flat_arrow_tip_ends_on_the_lattice_point():
    end = np.array([1.0, 2.0, 0.5])
    arrow = _flat_arrow(np.zeros(3), end, "#ff0000")
    points = _points(arrow)
    assert np.allclose(points[np.argmax(points @ end)], end, atol=1e-6)


def test_see_through_parts_are_drawn_last():
    mob = Structure(diamond((1, 1, 1)).with_vacancy(0))  # ghost and vacancy bonds see-through
    sites = {id(m) for m in mob.atoms.values()}
    keys = [(_see_through(m), id(m) in sites) for m in mob.submobjects if _drawn(m)]
    assert (True, True) in keys and (True, False) in keys  # see-through bonds, then the vacancy
    assert [k for k in keys if k[0]] == sorted(k for k in keys if k[0])
    assert keys.index((True, False)) > max(i for i, k in enumerate(keys) if not k[0])


def _order(mob, *parts):
    ids = [id(m) for m in mob.submobjects]
    return [ids.index(id(m)) for m in parts]


def test_a_vacancy_is_drawn_after_an_atom_arriving_behind_it(scene):
    mob = Structure(diamond((1, 1, 1)), frame=scene.frame)
    scene.add(mob)
    scene.play(CreateVacancy(mob, 0))
    animation = Substitute(mob, 1, "N", how="fade")
    animation.begin()
    ghost, new, old = _order(
        mob, mob.atom(0), animation.change["new_sites"][1], animation.change["old_sites"][1]
    )
    assert new < ghost < old  # the leaving atom last: once invisible it hides nothing


def test_crossfading_bonds_draw_the_new_ones_first(scene):
    mob = Structure(diamond((1, 1, 1)), frame=scene.frame)
    animation = CreateVacancy(mob, 0, how="together", bonds="together")
    animation.begin()
    new = _order(mob, *animation.change["new_bonds"].values())
    old = _order(mob, *animation.change["old_bonds"].values())
    assert max(new) < min(old)  # the fading, wider old bond blends over the new one


# --- review round 7: the last frame of an animation is the picture after it -------------------


def _picture(scene):
    for mob in scene.mobjects:
        mob.update(0)
    scene.camera.capture(*scene.render_groups)
    return np.asarray(scene.camera.get_image(), dtype=int)


def _jump(scene, animation) -> int:
    """Pixels that change between the animation's last frame and the scene after it."""
    animation.begin()
    animation.interpolate(1.0)
    before = _picture(scene)
    animation.finish()
    animation.clean_up_from_scene(scene)
    return int((np.abs(_picture(scene) - before).max(axis=-1) > 5).sum())


def _vacancy_scene(scene):
    scene.frame.reorient(-28, 72)
    mob = Structure(diamond((1, 1, 1)), periodic_bonds=False, frame=scene.frame)
    scene.add(mob)
    return mob


@pytest.mark.parametrize(
    ("how", "bonds"), list(itertools.product(VACANCY_MODES, VACANCY_BOND_MODES))
)
def test_vacancy_ends_without_a_jump(scene, how, bonds):
    mob = _vacancy_scene(scene)
    assert _jump(scene, CreateVacancy(mob, 0, how=how, bonds=bonds)) == 0


@pytest.mark.parametrize("how", SUBSTITUTIONS)
def test_substitution_next_to_a_vacancy_ends_without_a_jump(scene, how):
    mob = _vacancy_scene(scene)
    scene.play(CreateVacancy(mob, 0))
    assert _jump(scene, Substitute(mob, 1, "N", how=how)) == 0


def test_kept_helpers_end_without_a_jump(scene):
    mob = _vacancy_scene(scene)
    scene.play(CreateVacancy(mob, 0))
    lattice = 3.567 * np.identity(3)
    assert _jump(scene, ShowLatticeVectors(mob, lattice, keep=True)) == 0
    model, origins = from_lattice(lattice, [("C", (0, 0, 0))], (2, 2, 2))
    crystal = Structure(model.with_vacancy(0), frame=scene.frame)
    scene.clear()
    scene.add(scene.frame, crystal)
    assert _jump(scene, BuildFromBasis(crystal, origins, points=True, keep_points=True)) == 0


def test_supercell_bonds_take_the_given_animation_and_stay_attached():
    cell = Model.from_ase(bulk("NaCl", "rocksalt", a=A_NACL, cubic=True))
    mob = Structure(cell, periodic_bonds=False)
    seen = []

    def bond_animation(bond):
        seen.append(bond)
        return GrowFromCenter(bond)

    animation = GrowSupercell(mob, (2, 1, 1), bond_animation=bond_animation)
    drawn = [m for m in animation.change["new_bonds"].values() if _drawn(m)]
    assert {id(m) for m in seen} == {id(m) for m in drawn}


# --- simpler scenes (F1e) -----------------------------------------------------------------------


def test_textbook_cube_from_ase_builds_and_shows_vectors_without_setup(scene):
    crystal = Structure.from_ase(
        bulk("NaCl", "rocksalt", a=A_NACL, cubic=True), closed=True, frame=scene.frame
    )
    assert len(crystal.atoms) == 27
    build = BuildFromBasis(crystal)  # lattice and basis found from the crystal
    points = {tuple(np.round(o, 6)) for o in basis_origins(crystal.model).values()}
    assert len(build.animations[-1].animations[0].animations) == len(points)  # one group each
    vectors = ShowLatticeVectors(crystal)
    corner = crystal.point((0.0, 0.0, 0.0))
    assert all(np.allclose(arrow.start, corner) for arrow in vectors.arrows.submobjects)
    drawn = sorted(tuple(np.round(a.vector / crystal.scale_factor, 6)) for a in vectors.arrows)
    assert drawn == sorted(tuple(np.round(v, 6)) for v in FCC)  # the fcc primitive vectors


def test_style_layer_or_whole_sheet():
    layer = StyleLayer(species={"C": Style(radius=0.3)})
    model = diamond((1, 1, 1))
    assert Structure(model, style=layer).sheet.site(model.site(0)).radius == 0.3
    with pytest.raises(ValueError, match="either"):
        Structure(model, style=layer, sheet=StyleSheet((package_layer(),)))


def test_positional_arguments_keep_their_place():
    model = diamond((1, 1, 1))
    sheet = StyleSheet((package_layer(),))
    assert Structure(model, sheet).sheet is sheet  # style is keyword-only


def test_given_vectors_need_no_chemistry():
    cell = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    model = Model(
        (Site(0, None, (0.0, 0.0, 0.0)), Site(1, "C", (0.5, 0.5, 0.5))), cell, (True,) * 3
    )
    vectors = ShowLatticeVectors(Structure(model), np.identity(3))
    assert all(np.allclose(a.start, Structure(model).point((0, 0, 0))) for a in vectors.arrows)
