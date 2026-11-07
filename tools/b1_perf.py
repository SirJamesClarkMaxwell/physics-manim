"""B1 check: 1000-atom crystal in manimgl — build time, preview frame time, 1080p render time.

Run: ``uv run python tools/b1_perf.py``. Writes ``reports/B1.md``.
"""

import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "media" / "b1"
RENDER_FRAMES = 60  # the 2 s orbit at the default 30 frames per second


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    stats_file = OUT / "stats.json"
    env = {**os.environ, "B1_OUT": str(stats_file)}
    start = time.perf_counter()
    result = subprocess.run(
        [sys.executable, "-m", "manimlib", "tools/b1_scene.py", "B1", "-w", "--hd"]
        + ["--video_dir", str(OUT)],
        check=False,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    total = time.perf_counter() - start
    if result.returncode:
        raise RuntimeError(result.stderr[-3000:])
    s = json.loads(stats_file.read_text(encoding="utf-8"))
    preview_fps = 1000 / s["orbit_frame_ms"]
    # Upper bound per written frame: the whole process (start-up, build, timing loops, encoding)
    # divided by the written frames.
    render_s = total / RENDER_FRAMES
    rows = [
        ("budowa mobjectu (model + mobjecty)", f"{s['build_s']:.2f} s", "≤ 5 s", s["build_s"] <= 5),
        (
            "podgląd: kamera krąży, 1080p",
            f"{preview_fps:.0f} kl/s ({s['orbit_frame_ms']:.1f} ms)",
            "≥ 30 kl/s",
            preview_fps >= 30,
        ),
        (
            "render 1080p z zapisem mp4 (górna granica)",
            f"{render_s:.2f} s/kl",
            "≤ 1 s/kl",
            render_s <= 1,
        ),
    ]
    table = "\n".join(f"| {a} | {b} | {c} | {'tak' if ok else 'NIE'} |" for a, b, c, ok in rows)
    report = f"""# B1 — kryształ 1000 atomów w manimgl

Narzędzie: `tools/b1_perf.py` (scena `tools/b1_scene.py`). Diament 5×5×5 ({s["atoms"]} atomów,
{s["bonds"]} wiązań z wiązaniami do obrazów periodycznych), jeden `Sphere`
{tuple(s["sphere_resolution"])} na atom i `Line3D` na kawałek wiązania (połówki w kolorach końców).
Sprzęt: {platform.system()} {platform.release()}, NVIDIA RTX 4060, Python {platform.python_version()},
manimgl 1.7.2. Rozdzielczość {s["pixels"][0]}×{s["pixels"][1]}.

| pomiar | wynik | próg | spełniony |
|---|---|---|---|
{table}

Uzupełniająco: cały kryształ obracany w każdej klatce — {s["moving_frame_ms"]:.0f} ms/kl
(koszt po stronie CPU: przeliczenie punktów 1000 sfer i 4000 walców). Animacje F1 ruszają
pojedyncze atomy, więc podgląd zależy od ruchu kamery. Podgląd mierzony bez okna (render do
bufora poza ekranem i odczyt pikseli), co zawyża czas klatki względem okna.
"""
    (ROOT / "reports" / "B1.md").write_text(report, encoding="utf-8")
    sys.stdout.buffer.write(report.encode("utf-8"))


if __name__ == "__main__":
    main()
