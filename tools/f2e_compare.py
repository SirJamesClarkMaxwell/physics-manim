"""Render F2e's static ManimGL sheet: uv run python tools/f2e_compare.py.

Cl--Cl and Cl--Na: 2.8 Angstrom separation, Clementi Cl 3p, explicit Na 3p Z=2.5.
Both models use the same display scale and a 90% enclosed-probability isosurface.
"""

from pathlib import Path

import numpy as np
from manimlib import Camera, Group, Sphere
from PIL import Image, ImageDraw, ImageFont

from physics_manim.core.config import OrbitalCenter, PresetOrbital
from physics_manim.core.isosurface import enclosed_level
from physics_manim.core.quantum_chem import preset_orbital, z_eff
from physics_manim.core.structure import Structure
from physics_manim.gl.orbitals import OrbitalSurface, sample_orbital


def main():
    out = Path("reports/F2e-compare.png")
    out.parent.mkdir(exist_ok=True)
    camera = Camera(resolution=(600, 400), samples=4)
    camera.frame.set_height(10)
    # Bond along x, camera slightly above the molecular plane; pi is in the image plane.
    camera.frame.reorient(0, 15)
    camera.light_source.move_to((-5, 7, 12))
    sheet = Image.new("RGB", (2400, 1800), "#222222")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 24)
    for row, (partner, model) in enumerate(
        (("Cl", "hydrogenic"), ("Cl", "slater"), ("Na", "hydrogenic"), ("Na", "slater"))
    ):
        centers = (
            OrbitalCenter(position=(-1.4, 0, 0), n=3, z=z_eff("Cl", 3, 1)),
            OrbitalCenter(
                position=(1.4, 0, 0), n=3, z=2.5 if partner == "Na" else z_eff("Cl", 3, 1)
            ),
        )
        for col, preset in enumerate(("sigma", "sigma*", "pi", "pi*")):
            orbital = preset_orbital(
                PresetOrbital("mo", preset, centers, radial=model), Structure(())
            )
            samples = sample_orbital(orbital, 112, None)
            level = enclosed_level(samples.values, 0.9)
            assert level > 0 and np.isfinite(level)
            surface = OrbitalSurface(orbital, samples.grid, level, opacity=1.0)
            nuclei = Group(
                *(Sphere(radius=0.07, color="#BBBBBB").move_to(c.position) for c in centers)
            )
            camera.clear()
            camera.capture(surface, nuclei)
            sheet.paste(camera.get_image().convert("RGB"), (col * 600, row * 450 + 50))
            label = f"Cl-{partner}  {model}  {preset}  |psi|={level:.3f}"
            draw.text((col * 600 + 12, row * 450 + 12), label, fill="white", font=font)
    draw.text(
        (12, 1770),
        "3p-3p; R=2.8 A; Cl: Clementi; Na: Z=2.5; enclosed 90%; blue + / orange -",
        fill="white",
        font=font,
    )
    sheet.save(out)
    print(out)


if __name__ == "__main__":
    main()
