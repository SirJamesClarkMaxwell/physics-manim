"""B3 check: render the GL clip, play it in a CE (Cairo) scene, compare event frames.

Run: ``uv run python tools/b3_sync.py``. Writes ``reports/B3.md``.
"""

import os
import subprocess
import sys
from pathlib import Path

import av

ROOT = Path(__file__).resolve().parents[1]
FPS = 30
OUT = ROOT / "media" / "b3"


def run(args, env=None):
    result = subprocess.run(args, check=False, cwd=ROOT, env=env, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f"{args[2]} failed: " + result.stderr[-3000:])


def first_bright_frame(video: Path, region) -> int:
    with av.open(str(video)) as container:
        for index, frame in enumerate(container.decode(video=0)):
            rgb = frame.to_ndarray(format="rgb24")
            h, w, _ = rgb.shape
            x0, x1, y0, y1 = region
            patch = rgb[int(y0 * h) : int(y1 * h), int(x0 * w) : int(x1 * w)]
            if patch.mean() > 200:
                return index
    raise RuntimeError(f"no bright frame in {video}")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    python = sys.executable
    # manimgl 1.7.2 passes --fps on as a string and crashes; its default is already 30.
    run(
        [python, "-m", "manimlib", "tools/b3_gl_clip.py", "GLClip", "-w", "-l"]
        + ["--video_dir", str(OUT)]
    )
    clip = OUT / "GLClip.mp4"
    env = {**os.environ, "B3_CLIP": str(clip)}
    run(
        [
            python,
            "-m",
            "manim",
            "render",
            "-ql",
            "--fps",
            str(FPS),
            "--media_dir",
            str(OUT),
            "tools/b3_ce_host.py",
            "CEHost",
        ],
        env=env,
    )
    host = next(OUT.rglob("CEHost.mp4"))
    gl_in_clip = first_bright_frame(clip, (0.4, 0.6, 0.4, 0.6))
    gl_in_host = first_bright_frame(host, (0.2, 0.3, 0.45, 0.55))  # centre of the view
    ce_in_host = first_bright_frame(host, (0.7, 0.78, 0.45, 0.55))  # the CE square
    ok = abs(gl_in_host - ce_in_host) <= 1
    report = f"""# B3 — klip GL w scenie CE (Cairo)

Narzędzie: `tools/b3_sync.py` (`tools/b3_gl_clip.py`, `tools/b3_ce_host.py`), {FPS} kl/s, 480p.
Zdarzenie w obu silnikach w t = 1.0 s: w klipie GL biała kula, w CE biały kwadrat.

| | pierwsza jasna klatka |
|---|---|
| klip GL (sam) | {gl_in_clip} |
| klip GL w scenie CE | {gl_in_host} |
| zdarzenie CE | {ce_in_host} |

Różnica GL–CE w filmie gospodarza: {gl_in_host - ce_in_host} kl. Kryterium F1.3 (≤ 1 klatka):
{"spełnione" if ok else "NIESPEŁNIONE"}.
"""
    (ROOT / "reports" / "B3.md").write_text(report, encoding="utf-8")
    sys.stdout.buffer.write(report.encode("utf-8"))
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
