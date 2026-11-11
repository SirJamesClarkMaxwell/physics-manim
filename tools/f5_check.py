"""Render F5's structural excerpt twice; compare decoded frames and B3-style sync.

Run: uv run python tools/f5_check.py
All renders/logs/hashes go under media/f5/check; no report is overwritten.
The excerpt is 2.4 seconds at 480p/30 fps, without the later LaTeX/orbital section.
"""

import hashlib
import json
import sys
from pathlib import Path

import av

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
from b3_sync import first_bright_frame
from f5_nv_film import render
from f5_nv_model import FPS, ROOT, SAMPLE_SECONDS


def frame_hashes(video):
    with av.open(str(video)) as container:
        return [
            hashlib.sha256(frame.to_ndarray(format="rgb24").tobytes()).hexdigest()
            for frame in container.decode(video=0)
        ]


def main():
    output = ROOT / "media/f5/check"
    first = render(output / "a", low=True, sample=True)
    second = render(output / "b", low=True, sample=True)
    result = {}
    for name in ("NVClip.mp4", "NVFilm.mp4"):
        a, b = frame_hashes(first.parent / name), frame_hashes(second.parent / name)
        assert len(a) == round(SAMPLE_SECONDS * 0.2 * FPS), (name, len(a))
        assert a == b, f"Non-identical decoded frames in {name}"
        result[name] = {"frames": len(a), "sha256": a}
    # Fixed patches at (-6, 3) in the GL frame and (6, 3) in CE; GL view width 7.2.
    clip_frame = first_bright_frame(first.parent / "NVClip.mp4", (0.07, 0.085, 0.12, 0.135))
    gl_frame = first_bright_frame(first, (0.055, 0.067, 0.305, 0.315))
    ce_frame = first_bright_frame(first, (0.915, 0.93, 0.12, 0.135))
    expected = round(2 * 0.2 * FPS)
    assert abs(clip_frame - expected) <= 1, (clip_frame, expected)
    assert abs(gl_frame - ce_frame) <= 1, (gl_frame, ce_frame)
    assert abs(gl_frame - clip_frame) <= 1, (gl_frame, clip_frame)
    result["sync"] = {
        "clip": clip_frame,
        "embedded": gl_frame,
        "ce": ce_frame,
        "offset_frames": gl_frame - ce_frame,
    }
    (output / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Identical GL and CE frames; sync: {result['sync']}; {output / 'result.json'}")


if __name__ == "__main__":
    main()
