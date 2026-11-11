"""PLAN F6 acceptance in the real studio window, clicked through by the ImGui test engine.

    uv run python tools/studio_acceptance.py OUT_DIR [poscar|xyz]

Opens a structure file, selects atoms with the mouse in the view, hides and shows them, makes
a vacancy and a substitution, changes a bond rule, a radius and a colour (#1); undoes and redoes
every step (#3); saves the YAML and checks it loads to the same config (#2). Writes
``scene.yaml`` and ``studio.png`` (the window at the end) to OUT_DIR.
"""

import sys

args = sys.argv[1:]
sys.argv = sys.argv[:1]  # manimgl reads the command line when it is imported

import time
from pathlib import Path

import ase.io
import numpy as np
from ase.build import bulk, molecule
from imgui_bundle import hello_imgui, imgui
from manimlib import ThreeDScene
from PIL import Image

from physics_manim.core import config as configs
from physics_manim.core.axes import crystal_axes, reciprocal_axes
from physics_manim.core.volumes import covered
from physics_manim.gl import Structure
from physics_manim.studio.app import Studio, runner

te = imgui.test_engine


def main(out: Path, kind: str) -> int:
    out.mkdir(parents=True, exist_ok=True)
    if kind == "poscar":
        path = out / "POSCAR"
        ase.io.write(path, bulk("C", "diamond", a=3.567, cubic=True), format="vasp")
    else:
        path = out / "water.xyz"
        ase.io.write(path, molecule("H2O"))
    studio = Studio(str(path))
    scene = ThreeDScene(skip_animations=True)  # a film scene, made before the window exists
    params = runner(studio)
    jobs = []  # run on the main thread: the test function runs on the test engine's own thread
    panels = params.callbacks.show_gui

    def show_gui() -> None:
        panels()
        while jobs:
            jobs.pop(0)()
        if ended:  # the test ended, passed or not: close the window a few frames later,
            ended.append(True)  # so the last frame (the screenshot) is drawn
            if len(ended) > 5:
                studio.quit()

    params.callbacks.show_gui = show_gui
    params.use_imgui_test_engine = True
    params.ini_disable = True  # the default layout, whatever the user arranged
    failures: list[str] = []
    log: list[str] = []
    finished: list[bool] = []  # set by the last step only
    ended: list[bool] = []  # set however the test function ends

    def expect(condition, what: str) -> None:
        (log if condition else failures).append(what)

    def steps(ctx) -> None:
        try:
            run_steps(ctx)
        finally:
            ended.append(True)

    def run_steps(ctx) -> None:
        document = studio.document
        ctx.yield_(5)
        view = studio.view
        # the two sites nearest the camera (nothing is drawn in front of them) among those
        # away from the tools and the navigation gizmo in the picture's corners
        x0, y0, width, height = studio.view_box

        def central_point_window(p) -> bool:
            """A window point in the middle of the picture, away from the tools and gizmo."""
            x0, y0, width, height = studio.view_box
            return (
                abs(p[0] - x0 - width / 2) < 0.3 * width
                and abs(p[1] - y0 - height / 2) < 0.3 * height
            )

        def central_point(scene_point):
            """The window point of a scene point, if it is in the middle of the picture."""
            x, y = studio.to_screen(view.project_all(scene_point))[0]
            return imgui.ImVec2(float(x), float(y)) if central_point_window((x, y)) else None

        def central(site) -> bool:  # and not covered by a bond pointing at the camera
            p = studio.screen_point(site.id)
            inner = abs(p.x - x0 - width / 2) < 0.3 * width
            inner = inner and abs(p.y - y0 - height / 2) < 0.3 * height
            hit = view.hit(*studio.to_view(p))
            return inner and hit is not None and hit[:2] == ("site", site.id)

        front = sorted(
            filter(central, document.config.structure().sites),
            key=lambda s: -view.project(view.structure.site_point(s.id))[2],
        )
        a, b = front[0].id, front[1].id
        states = [document.config]

        def click(site: int, *mods) -> None:
            for mod in mods:
                ctx.key_down(mod)
            ctx.mouse_move_to_pos(studio.screen_point(site))
            ctx.mouse_click(0)
            for mod in mods:
                ctx.key_up(mod)
            ctx.yield_(2)

        def step(name: str) -> None:
            ctx.yield_(3)
            expect(document.config != states[-1], f"{name}: a new state")
            states.append(document.config)

        click(a)
        expect(studio.selection == {a}, f"click selects site {a}")
        click(b, imgui.Key.mod_shift)
        expect(studio.selection == {a, b}, f"shift+click adds site {b}")
        ctx.key_press(imgui.Key.h)
        step("hide")
        sheet, model = document.config.style_sheet(), document.config.structure()
        expect(all(sheet.site(model.site(i)).visible is False for i in (a, b)), "H hides both")
        ctx.key_press(int(imgui.Key.h) | int(imgui.Key.mod_alt))
        step("show all")
        expect(not document.config.style.sites, "Alt+H shows them, no override left")

        click(a)
        ctx.key_press(imgui.Key.delete)
        step("vacancy")
        expect(document.config.structure().site(a).is_vacancy, f"Delete: site {a} is a vacancy")

        click(b)
        ctx.item_click("Elements/S" if kind == "xyz" else "Elements/N")
        ctx.item_click("Properties/**/Substitute with " + ("S" if kind == "xyz" else "N"))
        step("substitution")
        species = document.config.structure().site(b).species
        expect(species in ("N", "S"), f"site {b} substituted ({species})")

        ctx.item_input_value("Bonds/scale", 1.3)
        step("bond rule")
        expect(abs(document.config.bonds.scale - 1.3) < 1e-6, "bond scale 1.3")

        before = len(document.history)
        ctx.item_drag_with_delta(f"Properties/**/sites:{b}/radius (Å)", imgui.ImVec2(60, 0))
        ctx.yield_(3)
        expect(len(document.history) == before + 1, "a radius drag is one undo step")
        states.append(document.config)
        ctx.item_input_value(f"Properties/**/sites:{b}/radius (Å)", 0.45)
        step("radius")
        radius = document.config.style.sites.get(b, None)
        radius = radius and radius.radius
        expect(radius == 0.45, f"site {b} radius {radius}")
        typed = {"X": 30, "Y": 200, "Z": 90}  # no element's colour: each field is a change
        for channel, value in typed.items():  # one undo step per typed field
            ctx.item_input_value(f"Properties/**/sites:{b}/colour/##{channel}", value)
            step(f"colour {channel}")
        color = document.config.style.sites[b].color
        wanted = tuple(round(v / 255, 4) for v in typed.values())
        expect(color == wanted, f"site {b} colour {color}")

        # F6c: a click on a bond selects the bond; a box around the picture selects every drawn
        # site; Esc clears the selection
        structure = view.structure

        def on_bond(key):
            """A point of the bond, in the middle of the picture, where a click hits it."""
            pieces = [p for p in structure.bonds[key].submobjects if hasattr(p, "ends")]
            if not pieces:
                return None
            start, end = np.asarray(pieces[0].ends[0]), np.asarray(pieces[-1].ends[1])
            for t in np.linspace(0.2, 0.8, 13):
                point = central_point(start + t * (end - start))
                if point is not None and view.hit(*studio.to_view(point)) == ("bond", key):
                    return point
            return None

        bond = next((k for k in structure.bonds if on_bond(k) is not None), None)
        expect(bond is not None, "a bond to click")
        if bond is not None:
            ctx.mouse_move_to_pos(on_bond(bond))
            ctx.mouse_click(0)
            ctx.yield_(2)
            expect(
                studio.bond_selection == {bond} and not studio.selection,
                f"click selects bond {bond}",
            )
        ctx.key_press(imgui.Key.b)
        ctx.yield_(1)
        x0, y0, width, height = studio.view_box
        top = studio.toolbar_box[3] + 10.0  # below the view's toolbar
        ctx.mouse_move_to_pos(imgui.ImVec2(x0 + 0.3 * width, top))
        ctx.mouse_down(0)
        ctx.mouse_move_to_pos(imgui.ImVec2(x0 + width - 2, y0 + height - 2))
        ctx.mouse_up(0)
        ctx.yield_(2)
        drawn = {i for i, m in view.structure.atoms.items() if m.has_points() or m.submobjects}
        inside = {
            i
            for i in drawn
            if studio.screen_point(i).x >= x0 + 0.3 * width and studio.screen_point(i).y >= top
        }
        expect(
            inside and studio.selection == inside,
            f"box selects sites {sorted(inside)} (got {sorted(studio.selection)}, {studio.tool})",
        )
        ctx.key_press(imgui.Key.t)
        ctx.key_press(imgui.Key.escape)
        ctx.yield_(1)
        expect(
            studio.tool == "select" and not studio.selection,
            "T and Esc: select tool, nothing selected",
        )

        # hide volumes (F6b): a sphere on site b, its animation's start, a smaller end, inverted
        ctx.window_focus("//Volumes")
        studio.selection, studio.bond_selection = {b}, set()  # b may sit behind a bond now
        ctx.yield_(1)
        ctx.item_click("Volumes/Add sphere")
        step("add a sphere")
        ball = document.config.hide_volumes[0]
        expect(ball.anchor == (b,) and ball.radius == 4.0, f"sphere anchored on site {b}")
        ctx.item_input_value("Volumes/**/radius (Å)", 9.0)
        step("sphere radius")
        ctx.item_click("Volumes/**/Use these values as the start")
        step("animation start")
        end = 1.7 if kind == "poscar" else 0.5  # nearest neighbours stay; in water only the atom
        ctx.item_input_value("Volumes/**/radius (Å)", end)
        step("sphere radius again")
        ctx.item_click("Volumes/**/hide outside instead")
        step("invert")
        ball = document.config.hide_volumes[0]
        expect(
            ball.start and ball.start.get("radius") == 9.0 and ball.radius == end and ball.invert,
            f"start {ball.start}, end radius {ball.radius}, inverted",
        )
        wanted = covered(document.config.structure(), [ball])
        ctx.yield_(3)
        expect(
            wanted and studio.view.structure.masked == wanted, "the view hides what the sphere cuts"
        )
        ctx.item_click("Volumes/Show where animations start")
        ctx.yield_(3)
        expect(
            studio.view.structure.masked == covered(document.config.structure(), [ball.started()]),
            "the start view shows the start state",
        )
        ctx.item_click("Volumes/Show where animations start")
        ctx.yield_(3)

        # F6c: the volume's edge selects the volume; Centre and Anchor on selection; the
        # navigation gizmo's Z looks from above
        click(a)
        studio.volume = None
        edge = next(
            (
                (line[i] + line[i + 1]) / 2
                for _, lines in studio.outlines()
                for line in lines
                for i in range(len(line) - 1)
                if central_point_window((line[i] + line[i + 1]) / 2)
            ),
            None,
        )
        expect(edge is not None, "a volume edge to click")
        if edge is not None:
            ctx.mouse_move_to_pos(imgui.ImVec2(*edge))
            ctx.mouse_click(0)
            ctx.yield_(2)
            expect(studio.volume == ball.name, "click on its edge selects the volume")
        studio.selection = {a}
        ctx.yield_(1)
        ctx.item_click("Volumes/**/Centre on selection")
        step("centre on selection")
        moved = document.config.hide_volumes[0]
        site_a = document.config.structure().site(a).position
        expect(
            not moved.anchor and np.allclose(moved.center, site_a), "centred on site a, no anchor"
        )
        studio.selection = {a, b}
        ctx.yield_(1)
        ctx.item_click("Volumes/**/Anchor on selection")
        step("anchor on selection")
        expect(
            document.config.hide_volumes[0].anchor == tuple(sorted((a, b))), "anchored on a and b"
        )
        x0, y0, width, height = studio.view_box
        rotation = view.frame.get_orientation().as_matrix()
        z = np.array([x0 + width - 74.0, studio.toolbar_box[3] + 74.0]) + 41.0 * np.array(
            [rotation[2][0], -rotation[2][1]]
        )
        ctx.mouse_move_to_pos(imgui.ImVec2(*z))
        ctx.mouse_click(0)
        ctx.yield_(2)
        looking = view.frame.get_orientation().as_matrix()[:, 2]
        expect(np.allclose(looking, (0, 0, 1), atol=1e-6), "gizmo Z: the camera looks from above")

        # the picture drawn in the window's context is the film scene's (ThreeDScene)
        def compare() -> None:  # GL work: on the main thread, where the contexts live
            scene.add(Structure.from_config(document.config, frame=scene.frame))
            scene.frame.become(view.frame)
            with scene.camera.ctx:  # the scene's own context; the window's is current after
                scene.update_frame(0, force_draw=True)
                film = np.asarray(scene.camera.get_image()).astype(int)
            projection = view.projection
            try:
                view.projection = "perspective"  # The film camera is unchanged by F6f.
                mine = view.image(scene.camera.get_pixel_shape()).astype(int)
            finally:
                view.projection = projection
            gap = np.abs(film - mine).max(axis=2)
            where = np.argwhere(gap > 0)[:3].tolist()
            expect(  # MSAA edges may round one level apart between contexts
                gap.max() <= 2,
                f"view in the window's GL context = ThreeDScene ({int((gap > 0).sum())} px, "
                f"largest {int(gap.max())} levels, at {where})",
            )
            Image.fromarray(film.astype(np.uint8)).save(out / "film.png")

        jobs.append(compare)
        ctx.yield_(3)

        history = len(document.history)
        for state in reversed(states[:-1]):
            ctx.key_press(int(imgui.Key.z) | int(imgui.Key.mod_ctrl))
            ctx.yield_(1)
            if document.config != state:
                break
        expect(document.config == states[0], f"Ctrl+Z back to the start ({history} states)")
        for state in states[1:]:
            ctx.key_press(int(imgui.Key.y) | int(imgui.Key.mod_ctrl))
            ctx.yield_(1)
            if document.config != state:
                break
        expect(document.config == states[-1], "Ctrl+Y forward to the end")

        click(b)
        document.path = out / "scene.yaml"
        ctx.key_press(int(imgui.Key.s) | int(imgui.Key.mod_ctrl))
        ctx.yield_(3)
        expect(not document.dirty, "Ctrl+S saved")
        expect(configs.load(out / "scene.yaml") == document.config, "YAML loads to the same config")

        studio.selection = {b}  # seen from above, b may be covered: select it directly
        ctx.key_press(imgui.Key.h)  # an unsaved change
        ctx.yield_(2)
        expect(studio.confirm_exit() is False, "closing with unsaved changes asks first")
        ctx.yield_(3)
        ctx.item_click("//Unsaved changes/Cancel")
        ctx.yield_(2)
        expect(studio.pending is None and document.dirty, "Cancel keeps the window and the edit")
        ctx.key_press(int(imgui.Key.z) | int(imgui.Key.mod_ctrl))
        ctx.yield_(2)
        expect(not document.dirty and studio.confirm_exit(), "after undo nothing is unsaved")
        f6d(ctx)
        f2a(ctx)
        ctx.yield_(5)
        finished.append(True)

    def f6d(ctx) -> None:
        """F6d (Defect-Studio): 1 / Alt+1, arrows, Q, H / Alt+H, I, Shift+A axes, Flip z,
        undo, F12."""
        document, view = studio.document, studio.view
        x0, y0, width, height = studio.view_box
        ctx.mouse_move_to_pos(imgui.ImVec2(x0 + width / 2, y0 + height / 2))  # over the view
        ctx.yield_(2)

        def settled() -> None:
            end = time.perf_counter() + 3.0  # a transition takes 0.2 s
            while view.moving and time.perf_counter() < end:
                ctx.yield_(1)
            expect(not view.moving, "the camera transition ended")

        def forward() -> np.ndarray:
            return -view.frame.get_orientation().as_matrix()[:, 2]

        def unit(v) -> np.ndarray:
            return np.asarray(v, dtype=float) / np.linalg.norm(v)

        model = document.config.structure()
        ctx.key_press(imgui.Key._1)
        settled()
        expect(np.allclose(forward(), unit(crystal_axes(model)[0]), atol=1e-6), "1: along a")
        ctx.key_press(int(imgui.Key._1) | int(imgui.Key.mod_alt))
        settled()
        expect(
            np.allclose(forward(), unit(reciprocal_axes(model)[0]), atol=1e-6), "Alt+1: along a*"
        )
        before = view.frame.get_orientation().as_matrix()
        ctx.key_press(imgui.Key.right_arrow)
        settled()
        after = view.frame.get_orientation().as_matrix()
        angle = np.degrees(np.arccos(np.clip((np.trace(after @ before.T) - 1) / 2, -1, 1)))
        expect(abs(angle - studio.rotation_step) < 1e-4, f"Right: one step ({angle:.4f} deg)")
        ctx.key_press(imgui.Key.q)
        settled()
        rolled = view.frame.get_orientation().as_matrix()
        expect(
            np.allclose(rolled[:, 2], after[:, 2], atol=1e-9) and not np.allclose(rolled, after),
            "Q: a roll about the line of sight",
        )

        drawn = studio.drawn_sites()
        some = sorted(drawn)[:2]
        studio.selection = set(some)
        ctx.yield_(1)
        ctx.key_press(imgui.Key.h)
        ctx.yield_(3)
        sheet = document.config.style_sheet()
        expect(all(sheet.site(model.site(i)).visible is False for i in some), f"H hides {some}")
        ctx.key_press(int(imgui.Key.h) | int(imgui.Key.mod_alt))
        ctx.yield_(3)
        sheet = document.config.style_sheet()
        expect(all(sheet.site(model.site(i)).visible is not False for i in some), "Alt+H")
        studio.selection = {some[0]}
        ctx.yield_(3)
        ctx.key_press(imgui.Key.i)
        ctx.yield_(1)
        expect(studio.selection == studio.drawn_sites() - {some[0]}, "I inverts the selection")

        first, second = some
        studio.selection, studio.order = {first, second}, [first, second]
        ctx.yield_(1)
        ctx.key_press(int(imgui.Key.a) | int(imgui.Key.mod_shift))
        ctx.yield_(2)
        ctx.item_click("//$FOCUSED/z: site 1 -> site 2")
        ctx.yield_(3)
        axes = document.config.axes
        toward = unit(np.subtract(model.site(second).position, model.site(first).position))
        expect(
            len(axes) == 1 and studio.axes == axes[0].name and np.allclose(axes[0].z, toward),
            "Shift+A: axes from site 1 to site 2, selected",
        )
        studio.selection = set()
        ctx.yield_(2)
        ctx.item_click("Properties/**/Flip z")
        ctx.yield_(3)
        expect(np.allclose(document.config.axes[0].z, -toward), "Flip z")
        ctx.key_press(int(imgui.Key.z) | int(imgui.Key.mod_ctrl))
        ctx.yield_(2)
        expect(np.allclose(document.config.axes[0].z, toward), "Ctrl+Z: z back")
        name = document.config.axes[0].name
        aim = next(s.id for s in model.sites if s.id not in (first, second))
        studio.axes, studio.selection = name, {aim}  # the axes and a site: aim at the site
        ctx.yield_(2)
        ctx.item_click("Properties/**/z toward selection")
        ctx.yield_(3)
        origin = np.asarray(document.config.axes[0].origin)
        wanted = unit(np.subtract(model.site(aim).position, origin))
        expect(np.allclose(document.config.axes[0].z, wanted), f"z toward site {aim}")
        ctx.key_press(int(imgui.Key.z) | int(imgui.Key.mod_ctrl))
        ctx.yield_(2)
        studio.selection = set()
        ctx.mouse_move_to_pos(imgui.ImVec2(x0 + width / 2, y0 + height / 2))
        ctx.yield_(1)
        ctx.key_press(imgui.Key._3)  # with local axes: along their z
        settled()
        expect(np.allclose(forward(), toward, atol=1e-6), "3: along the local z")

        ctx.key_press(imgui.Key.f12)
        ctx.yield_(3)
        saved = sorted(out.glob("*-view-*.png"))
        size = Image.open(saved[-1]).size if saved else None
        expect(size == (1920, 1080), f"F12 saves the film frame as PNG ({size})")

    def f2a(ctx) -> None:
        """A catalogue hybrid anchored on a site is drawn; its
        isovalue drag is one undo step; undo and redo; saved YAML draws the same orbital."""
        from physics_manim.core.quantum_chem import evaluate

        document = studio.document
        model = document.config.structure()
        vacancy = next((s.id for s in model.sites if s.is_vacancy), None)
        host = next((s.id for s in model.sites if s.species in ("C", "N", "O")), None)
        if vacancy is None or host is None:  # water after the edits: no 2s/2p atom is left
            log.append("Orbitals: skipped, no vacancy and C/N/O atom in this structure")
            return
        ctx.window_focus("//Orbitals")
        studio.selection, studio.order = {host}, [host]
        ctx.yield_(2)
        studio.add_orbitals("sp3", [0], [(host, (0, 0, 0))], True, None)
        ctx.yield_(5)
        record = document.config.orbitals[-1] if document.config.orbitals else None
        expect(
            record is not None and record.preset == "sp3" and record.centers[0].site == host,
            f"Orbitals: catalogue sp3 on site {host}",
        )
        if record is None:
            return
        drawn = studio.view.structure.orbitals.get(record.id)
        expect(drawn is not None and drawn.has_points(), "the view draws its lobes")
        studio.orbital_selection = [record.id]
        studio.axes = None
        ctx.yield_(2)
        steps = len(document.history)
        ctx.window_focus("//Properties")
        ctx.yield_(2)
        ctx.item_drag_with_delta("Properties/**/iso value", imgui.ImVec2(40, 0))
        ctx.yield_(3)
        expect(len(document.history) == steps + 1, "an isovalue drag is one undo step")
        level = document.config.style.orbitals.get(record.id)
        ctx.key_press(int(imgui.Key.z) | int(imgui.Key.mod_ctrl))
        ctx.key_press(int(imgui.Key.z) | int(imgui.Key.mod_ctrl))
        ctx.yield_(2)
        expect(not document.config.orbitals or document.config.orbitals[-1] != record, "undo")
        ctx.key_press(int(imgui.Key.y) | int(imgui.Key.mod_ctrl))
        ctx.key_press(int(imgui.Key.y) | int(imgui.Key.mod_ctrl))
        ctx.yield_(3)
        expect(document.config.style.orbitals.get(record.id) == level, "redo")
        document.save(out / "orbitals.yaml")
        loaded = configs.load(out / "orbitals.yaml")
        film = Structure.from_config(loaded)
        points = np.random.default_rng(1).uniform(-2, 2, (20, 3))
        same = np.allclose(
            evaluate(film.orbitals[record.id].orbital, points),
            evaluate(studio.view.structure.orbitals[record.id].orbital, points),
            atol=1e-6,
        )
        expect(same, "saved YAML draws the same orbital (field at control points)")

    def register() -> None:
        engine = hello_imgui.get_imgui_test_engine()
        te.get_io(engine).config_run_speed = te.TestRunSpeed.fast
        test = te.register_test(engine, "studio", "acceptance")
        test.test_func = steps
        te.queue_test(engine, test)

    params.callbacks.register_tests = register
    hello_imgui.run(params)
    shot = np.asarray(hello_imgui.final_app_window_screenshot())
    Image.fromarray(shot).save(out / "studio.png")
    expect(len(np.unique(shot.reshape(-1, shot.shape[-1]), axis=0)) > 50, "the window shows the UI")
    for line in log:
        print("ok  ", line)
    for line in failures:
        print("FAIL", line)
    print(studio.message or "no error message")
    if not finished:
        print("FAIL the test did not reach its last step (see the engine's log above)")
    return 1 if failures or not finished else 0


if __name__ == "__main__":
    sys.exit(main(Path(args[0]), args[1] if len(args) > 1 else "poscar"))
