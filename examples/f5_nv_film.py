"""Render the complete NV- film (GL clips, then Cairo/SceneView) at 1080p/30 fps.

One command: uv run python examples/f5_nv_film.py
Preview:     uv run python examples/f5_nv_film.py --low
Frame/sync check: uv run python tools/f5_check.py
Output: media/f5/NVFilm.mp4. No editor or separate render command is required.
"""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from f5_nv_model import FPS, ROOT, film_config


def render(output: Path, *, low=False, sample=False):
    film_config().validate()
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    gl_config = output / "gl.yml"
    gl_config.write_text(
        'directories:\n  cache: "media/f5/gl-cache"\ncamera:\n  fps: 30\n', encoding="utf-8"
    )
    env = {
        **os.environ,
        "F5_SAMPLE": "1" if sample else "0",
        "PYTHONPATH": os.pathsep.join((str(ROOT / "examples"), os.environ.get("PYTHONPATH", ""))),
    }
    # manimgl's --fps parses as a string in 1.7.2; its default is already 30.
    subprocess.run(
        [
            sys.executable,
            "-m",
            "manimlib",
            "examples/f5_nv_gl.py",
            "NVClip",
            "-w",
            "-l" if low else "--hd",
            "--video_dir",
            str(output),
            "--config_file",
            str(gl_config),
        ],
        cwd=ROOT,
        env=env,
        check=True,
    )
    env["F5_CLIP"] = str(output / "NVClip.mp4")
    subprocess.run(
        [
            sys.executable,
            "-m",
            "manim",
            "render",
            "--renderer",
            "cairo",
            "-ql" if low else "-qh",
            "--fps",
            str(FPS),
            "--disable_caching",
            "--media_dir",
            str(output),
            "examples/f5_nv_ce.py",
            "NVFilm",
        ],
        cwd=ROOT,
        env=env,
        check=True,
    )
    host = output / "videos/f5_nv_ce" / ("480p30" if low else "1080p30") / "NVFilm.mp4"
    target = output / "NVFilm.mp4"
    shutil.copyfile(host, target)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--low", action="store_true", help="480p preview at 30 fps")
    args = parser.parse_args()
    print(render(ROOT / "media/f5", low=args.low))


if __name__ == "__main__":
    main()
