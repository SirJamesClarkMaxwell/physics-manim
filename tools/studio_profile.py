"""Frame time of the studio window on real scenes, split by panel (PLAN F6c).

    uv run python tools/studio_profile.py [CONFIG] [--big] [--size=WxH] [--cprofile]

Opens CONFIG (default ``examples/data/nacl.yaml``; ``--big`` repeats its structure 2x2x2) in
the studio and lets the ImGui test engine drive it the way a user does: the mouse moving over
the view, an orbit drag, an atom selected, a hide volume selected, and drags of real widgets
(the volume's radius, a species' radius and colour, the bond scale), each checked to change the
value and to make exactly one undo step. Vsync and idling are off, so a frame interval is the
real cost of a frame (application loop and GPU submission; not the time to the screen).

Prints, per phase: median and 95th percentile of the frame interval after the first frames,
the first frame (the reaction to the change) and the longest, and the median milliseconds of
each panel. Exits 1 when the test did not finish, a step failed, or a phase misses the PLAN
target (median and p95; the big scene has its own). ``--cprofile`` prints the functions taking
the most time and does not judge the target (the profiler slows everything down).
"""

import sys

args = [a for a in sys.argv[1:] if not a.startswith("--")]
flags = [a for a in sys.argv[1:] if a.startswith("--")]
sys.argv = sys.argv[:1]  # manimgl reads the command line when it is imported

import cProfile
import os
import pstats
import tempfile
import time
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

import numpy as np
from imgui_bundle import hello_imgui, imgui

from physics_manim.core import config as configs
from physics_manim.studio import document as edits
from physics_manim.studio.app import Studio, runner

te = imgui.test_engine
# PLAN F6c: (median, p95) frame interval in ms; the 64-ion block at 60 FPS, the big one at 30
TARGETS = {"normal": (1000 / 60, 1000 / 30), "big": (1000 / 30, 1000 / 15)}
SETTLE = 3  # frames of a phase not in its median and p95 (counted in "first" and "longest")


def judge(times, target: tuple[float, float]) -> dict:
    """Statistics of a phase's frame intervals (ms) and whether they meet ``target``."""
    times = np.asarray(times, dtype=float)
    steady = times[SETTLE:] if len(times) > SETTLE + 5 else times
    median, p95 = float(np.median(steady)), float(np.percentile(steady, 95))
    return {
        "median": median,
        "p95": p95,
        "first": float(times[0]),
        "longest": float(times.max()),
        "frames": len(times),
        "ok": median <= target[0] and p95 <= target[1],
    }


def main(path: str) -> int:
    big = "--big" in flags
    if big:  # the same scene repeated 2x2x2 (8 times the sites)
        config = configs.load(path)
        config = replace(config, supercell=tuple(2 * n for n in config.supercell))
        source = Path(path)  # a file of its own next to the source: never a user's file
        handle, path = tempfile.mkstemp(".yaml", source.stem + "-big-", source.parent)
        os.close(handle)
        configs.save(config, path)
    size = next((f[7:] for f in flags if f.startswith("--size=")), "1600x960")
    studio = Studio(path)
    params = runner(studio)
    params.fps_idling.enable_idling = False
    params.fps_idling.vsync_to_monitor = False
    params.use_imgui_test_engine = True
    params.ini_disable = True
    params.app_window_params.window_geometry.size = tuple(int(v) for v in size.split("x"))

    phase = ["load"]
    parts: dict[tuple[str, str], list[float]] = defaultdict(list)
    frames: dict[str, list[float]] = defaultdict(list)
    started = [None, None]  # when the current frame started, and in which phase
    failures: list[str] = []
    finished: list[bool] = []
    ended: list[bool] = []

    def timed(name, function):
        def wrapper():
            begin = time.perf_counter()
            function()
            parts[phase[0], name].append(1000 * (time.perf_counter() - begin))

        return wrapper

    for window in params.docking_params.dockable_windows:
        window.gui_function = timed(window.label, window.gui_function)
    panels = timed("frame", params.callbacks.show_gui)

    def show_gui() -> None:
        now = time.perf_counter()
        if started[0] is not None:  # the interval belongs to the frame that just ended
            frames[started[1]].append(1000 * (now - started[0]))
        started[:] = [now, phase[0]]
        panels()
        if ended:
            ended.append(True)
            if len(ended) > 3:
                studio.quit()

    params.callbacks.show_gui = show_gui

    def expect(condition, what: str) -> None:
        if not condition:
            failures.append(what)

    def steps(ctx) -> None:
        try:
            run(ctx)
            finished.append(True)
        finally:
            ended.append(True)

    def run(ctx) -> None:
        ctx.yield_(20)  # the first frames build the structure and the camera
        document = studio.document
        x0, y0, width, height = studio.view_box
        rng = np.random.default_rng(0)

        def wander(n: int) -> None:
            for _ in range(n):
                fx, fy = rng.uniform(0.25, 0.75, 2)
                ctx.mouse_move_to_pos(imgui.ImVec2(x0 + fx * width, y0 + fy * height))

        phase[0] = "hover"
        wander(100)
        phase[0] = "orbit"
        before = studio.view.frame.get_orientation().as_quat().copy()
        ctx.mouse_move_to_pos(imgui.ImVec2(x0 + width / 2, y0 + height / 2))
        ctx.mouse_down(2)
        for i in range(100):
            ctx.mouse_move_to_pos(
                imgui.ImVec2(x0 + width / 2 + 3 * (i % 40), y0 + height / 2 + (i % 20))
            )
        ctx.mouse_up(2)
        turned = studio.view.frame.get_orientation().as_quat()
        expect(not np.allclose(before, turned), "orbit: the view turned")
        phase[0] = "keys"  # F6d: stepped turns with transitions, then Alt + arrow held
        for i in range(30):
            ctx.key_press(imgui.Key.right_arrow if i % 2 else imgui.Key.up_arrow)
            ctx.yield_(2)
        chord = int(imgui.Key.left_arrow) | int(imgui.Key.mod_alt)
        ctx.key_down(chord)
        ctx.yield_(60)
        ctx.key_up(chord)
        keyed = studio.view.frame.get_orientation().as_quat()
        expect(not np.allclose(turned, keyed), "keys: the view turned")
        phase[0] = "between"
        studio.act(edits.add_axes, "global", [])
        added = studio.document.config.axes[-1].name
        studio.show_cell = studio.show_lengths = True
        ctx.yield_(3)
        phase[0] = "overlays"  # cell edges, local axes and every bond length drawn
        ctx.mouse_down(2)
        for i in range(60):
            ctx.mouse_move_to_pos(
                imgui.ImVec2(x0 + width / 2 + 3 * (i % 30), y0 + height / 2 + (i % 15))
            )
        ctx.mouse_up(2)
        wander(40)
        phase[0] = "between"
        studio.show_cell = studio.show_lengths = False
        studio.act(edits.remove_axes, added)  # not undo: a redo branch would skew the checks
        ctx.yield_(3)
        phase[0] = "selected"
        drawn = studio.view.structure
        site = next(i for i in drawn.atoms if i not in drawn.masked)
        studio.selection = {site}
        ctx.yield_(2)
        expect(studio.selection == {site}, "selected: one site")
        wander(100)
        phase[0] = "between"
        before_all = document.config
        # Exercise every body's shell, rather than selecting sites hidden by the demo volume.
        document.apply(replace(before_all, hide_volumes=()))
        ctx.yield_(3)
        phase[0] = "all selected"
        studio.selection = set(drawn.atoms)
        ctx.yield_(2)
        expect(studio.selection == set(drawn.atoms), "all selected: every site")
        expect(not studio.view.structure.masked, "all selected: no masked sites")
        ctx.mouse_down(2)
        wander(100)
        ctx.mouse_up(2)
        phase[0] = "between"
        document.apply(before_all)
        studio.selection = {site}
        ctx.yield_(3)
        config = document.config
        created_volume = not config.hide_volumes
        if created_volume:
            studio.act(edits.add_volume, "sphere", [])
            ctx.yield_(3)
            config = document.config
        volume = config.hide_volumes[0].name
        if volume is not None:
            phase[0] = "volume"
            ctx.window_focus("//Volumes")
            studio.volume = volume
            ctx.yield_(2)
            expect(ctx.item_exists("Volumes/**/radius (Å)"), "volume: its editor is open")
            wander(100)

        def drag(name: str, ref: str, read) -> None:
            """Hold the mouse on a widget and drag left and right for 60 frames."""
            phase[0] = "between"
            ctx.mouse_move(ref)
            start = studio_mouse()
            steps_before, value = len(document.history), read()
            ctx.mouse_down(0)
            phase[0] = name
            for i in range(60):
                ctx.mouse_move_to_pos(imgui.ImVec2(start.x + 120 * np.sin(i / 9), start.y))
            ctx.mouse_up(0)
            phase[0] = "between"
            ctx.yield_(3)
            expect(read() != value, f"{name}: the value changed")
            expect(len(document.history) == steps_before + 1, f"{name}: one undo step")
            expect(not studio.message, f"{name}: no error ({studio.message})")

        if volume is not None:
            drag(
                "volume radius",
                "Volumes/**/radius (Å)",
                lambda: document.config.hide_volumes[0].radius,
            )
        if created_volume:
            phase[0] = "between"
            studio.act(edits.remove_volume, volume)
            studio.volume = None
            ctx.yield_(3)
        species = document.config.structure().site(site).species  # Properties shows it
        ctx.window_focus("//Properties")
        ctx.yield_(2)
        own = f"Properties/**/species:{species}"
        drag(
            "species radius",
            f"{own}/radius (Å)",
            lambda: document.config.style.species.get(species),
        )
        drag(
            "species colour",
            f"{own}/colour/##X",
            lambda: document.config.style.species.get(species),
        )
        ctx.window_focus("//Bonds")
        ctx.yield_(2)
        drag("bond scale", "Bonds/scale", lambda: document.config.bonds.scale)
        phase[0] = "between"
        # PLAN F6f item 6: NaCl 64, Slater p/sigma*/sp3, n=3, resolution 96.
        studio.selection.clear()
        centers = (
            configs.OrbitalCenter(site=0, n=3, z=1.0),
            configs.OrbitalCenter(site=1, n=3, z=1.0),
        )
        records = tuple(
            configs.PresetOrbital(
                key, preset, centers if preset == "sigma*" else centers[:1], radial="slater"
            )
            for key, preset in (("p", "p"), ("sigma", "sigma*"), ("sp3", "sp3"))
        )
        from physics_manim.core.style import OrbitalStyle

        document.apply(
            replace(
                document.config,
                orbitals=records,
                style=replace(
                    document.config.style,
                    orbitals={r.id: OrbitalStyle(resolution=96) for r in records},
                ),
            )
        )
        studio.orbital_selection = ["sigma"]
        ctx.window_focus("//Properties")
        ctx.yield_(5)
        # The wildcard finds the first centre; the checks below verify which Z changed.
        ref = "Properties/**/Z"
        ctx.mouse_move(ref)
        start = studio_mouse()
        steps_before = len(document.history)
        ctx.mouse_down(0)
        phase[0] = "orbital Z"
        for i in range(1, 71):
            ctx.mouse_move_to_pos(imgui.ImVec2(start.x + 10 * i, start.y))
        phase[0] = "Z release"
        ctx.mouse_up(0)
        ctx.yield_(3)
        expect(abs(document.config.orbitals[1].centers[0].z - 8) < 0.02, "Z dragged 1 -> 8")
        expect(document.config.orbitals[1].centers[1].z == 1, "second centre Z stays 1")
        expect(len(document.history) == steps_before + 1, "orbital Z: one undo step")
        expect(not studio.view.orbital_preview, "Z release restores full quality")
        release = max(frames["Z release"], default=float("inf"))
        print(f"Z release: full-quality frame {release:.2f} ms")
        expect(release <= 300, f"full quality after release <= 300 ms ({release:.2f} ms)")
        phase[0] = "end"

    def studio_mouse() -> imgui.ImVec2:
        position = imgui.get_io().mouse_pos
        return imgui.ImVec2(position.x, position.y)

    def register() -> None:
        engine = hello_imgui.get_imgui_test_engine()
        te.get_io(engine).config_run_speed = te.TestRunSpeed.fast
        test = te.register_test(engine, "studio", "profile")
        test.test_func = steps
        te.queue_test(engine, test)

    params.callbacks.register_tests = register
    profiler = cProfile.Profile() if "--cprofile" in flags else None
    if profiler:
        profiler.enable()
    try:
        hello_imgui.run(params)
    finally:
        if big:
            Path(path).unlink(missing_ok=True)  # the 2x2x2 config written above
    if profiler:
        profiler.disable()

    structure = studio.view.structure if studio.view else None
    if structure is not None:
        print(
            f"{Path(path).name}: {len(structure.atoms)} sites, {len(structure.bonds)} bonds, "
            f"picture {tuple(studio.view.camera.default_pixel_shape)} px, window {size}"
        )
    target = TARGETS["big" if big else "normal"]
    names = [w.label for w in params.docking_params.dockable_windows] + ["frame"]
    slow = []
    for name in (
        "hover",
        "orbit",
        "keys",
        "overlays",
        "selected",
        "all selected",
        "volume",
        "volume radius",
        "species radius",
        "species colour",
        "bond scale",
        "orbital Z",
    ):
        if name not in frames:
            print(f"{name:15s} not measured")
            continue
        result = judge(frames[name], target)
        if not result["ok"]:
            slow.append(name)
        print(
            f"{name:15s} median {result['median']:6.2f} ms ({1000 / result['median']:4.0f} FPS)"
            f"  p95 {result['p95']:6.2f}  first {result['first']:6.2f}"
            f"  longest {result['longest']:6.2f}  ({result['frames']} frames)"
            + ("" if result["ok"] else "  SLOW")
        )
        costs = {n: np.median(parts[name, n]) for n in names if parts[name, n]}
        print(" " * 16 + "  ".join(f"{n} {c:.2f}" for n, c in costs.items() if c >= 0.05))
    if profiler:
        stats = pstats.Stats(profiler)
        stats.sort_stats("tottime").print_stats(25)
        stats.sort_stats("cumulative").print_stats(40)
    for line in failures:
        print("FAIL", line)
    if not finished:
        print("FAIL the test did not reach its last step (see the engine's log above)")
    print(f"target: median <= {target[0]:.1f} ms, p95 <= {target[1]:.1f} ms")
    if failures or not finished:
        return 1
    return 0 if profiler or not slow else 1


if __name__ == "__main__":
    sys.exit(main(args[0] if args else "examples/data/nacl.yaml"))
