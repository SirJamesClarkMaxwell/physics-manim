"""Capture one E5 selection in the real Studio: pass atom, bond or orbital."""

import sys

kind = sys.argv[1] if len(sys.argv) > 1 else "atom"
sys.argv = sys.argv[:1]  # ManimGL parses argv on import.

from pathlib import Path

import numpy as np
from imgui_bundle import hello_imgui, imgui
from PIL import Image

from physics_manim.studio import document as edits
from physics_manim.studio.app import Studio, runner


def main():
    assert kind in {"atom", "bond", "orbital"}
    studio = Studio("examples/data/nacl.yaml")
    params = runner(studio)
    params.use_imgui_test_engine = True
    params.ini_disable = True
    params.app_window_params.window_geometry.size = (1600, 960)
    ended, finished, jobs = [], [], []
    panels = params.callbacks.show_gui

    def show_gui():
        panels()
        while jobs:
            jobs.pop(0)()
        if ended:
            ended.append(True)
            if len(ended) > 5:
                studio.quit()

    params.callbacks.show_gui = show_gui

    def steps(ctx):
        try:
            ctx.yield_(15)
            view, structure = studio.view, studio.view.structure
            if kind == "orbital":
                position = np.asarray(structure.model.centre()) + (0, 0, 9)
                studio.act(edits.add_free_preset, "p", [0], tuple(position), n=2, z=1.0)
                studio.orbital_selection = [studio.document.config.orbitals[-1].id]
                target = structure.point(position)
            elif kind == "bond":
                keys = [k for k, m in structure.bonds.items() if m.submobjects]
                key = max(keys, key=lambda k: view.project(structure.bonds[k].get_center())[2])
                studio.bond_selection = {key}
                target = structure.bonds[key].get_center()
            else:
                visible = [i for i, m in structure.atoms.items() if m.has_points() or m.submobjects]
                site = max(visible, key=lambda i: view.project(structure.site_point(i))[2])
                studio.selection = {site}
                target = structure.site_point(site)
            # Camera/GL work stays on the GUI thread; the engine test runs on another thread.
            jobs.append(lambda: view.frame.move_to(target).set_height(5))
            ctx.yield_(15)
            assert studio.view.selection_shells.family_members_with_points()
            assert not studio.message, studio.message
            finished.append(True)
        finally:
            ended.append(True)

    def register():
        engine = hello_imgui.get_imgui_test_engine()
        imgui.test_engine.get_io(engine).config_run_speed = imgui.test_engine.TestRunSpeed.fast
        test = imgui.test_engine.register_test(engine, "studio", "E5 outline")
        test.test_func = steps
        imgui.test_engine.queue_test(engine, test)

    params.callbacks.register_tests = register
    hello_imgui.run(params)
    assert finished, "selection screenshot did not finish"
    path = Path(f"reports/F6e-E5-{kind}.png")
    Image.fromarray(np.asarray(hello_imgui.final_app_window_screenshot())).save(path)
    print(path)


if __name__ == "__main__":
    main()
