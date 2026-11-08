"""F2b: sp and sp2 hybrids, then sigma, pi and delta bonding / antibonding pairs.

Animation:  ``manimgl examples/f2b_catalog.py CatalogDemo -w --hd``.
Validation: ``manimgl examples/f2b_catalog.py OrbitalSheet -w -s --hd`` writes one PNG per
panel and the two contact sheets to ``$F2B_SHEET_DIR`` (default ``media/f2b_sheet``).

Every surface is an isosurface of an explicit real wavefunction from examples/f2b_gallery.py
(hybrids at the origin; diatomics with centres (0, 0, ∓R/2), bond along z), at the level that
encloses 90 % of its sampled probability (CatalogDemo keeps the bonding orbital's level for
the antibonding one, so the morph has no jump: 91.5 % of sigma_ss*, 89.5 % of sigma_pp*).
Blue is psi > 0, orange psi < 0, nuclei grey.
Lobes are opaque, so the depth buffer is exact; hybrid sets, whose minor lobes lie inside the
other hybrids' major lobes, show those major lobes as one translucent mesh sorted back to
front (sheet) or one hybrid at a time (animation).
Camera angles, display scale, light offset, nucleus radius, fonts, panel size and timings
are explicit illustrative choices. Scripted CatalogDemo duration is 60 s.
"""

import os
import runpy
from pathlib import Path

import numpy as np
from manimlib import DL, UL, FadeOut, Group, Sphere, Text, ThreeDScene
from PIL import Image

from physics_manim.core.quantum_chem import AtomicOrbital, Orbital, overlap
from physics_manim.gl import CombineOrbitals, Hybridize, OrbitalSurface, ShowOrbital, merged_lobes

GALLERY = runpy.run_path(str(Path(__file__).with_name("f2b_gallery.py")))
SCALE = 1.5  # scene units per Å
# sp lies along z: a near side view. sp2 lies in the xy plane: an oblique top view whose
# camera azimuth (theta - 90°) falls between hybrids, so none points at the camera.
HYBRID_VIEWS = {"sp": (-35, 80), "sp²": (-100, 40)}
VIEWS = {"perspective": (-35, 65), "along bond (z)": (0, 0), "perpendicular": (-20, 90)}
FORMULAS = {
    "sp(+z)": "(φs + pz)/√2",
    "sp(−z)": "(φs − pz)/√2",
    "sp² 0°": "φs/√3 + √(2/3) px",
    "sp² 120°": "φs/√3 + √(2/3)(px cos120° + py sin120°)",
    "sp² 240°": "φs/√3 + √(2/3)(px cos240° + py sin240°)",
    "σss": "bonding  1s(A) + 1s(B)",
    "σss*": "antibonding  1s(A) − 1s(B)",
    "σpp": "bonding  pz(A) − pz(B)",
    "σpp*": "antibonding  pz(A) + pz(B)",
    "π": "bonding  px(A) + px(B)",
    "π*": "antibonding  px(A) − px(B)",
    "δ": "bonding  dxy(A) + dxy(B)",
    "δ*": "antibonding  dxy(A) − dxy(B)",
}
SLUG = str.maketrans(
    {
        "σ": "sigma",
        "π": "pi",
        "δ": "delta",
        "*": "_star",
        "²": "2",
        "°": "",
        "−": "minus",
        "+": "plus",
        "(": "_",
        ")": "",
        " ": "_",
    }
)


def light_from_camera(scene) -> None:
    """Put the light above-left of the camera, so every view is lit from the front."""
    rotation = scene.frame.get_orientation().as_matrix()
    scene.camera.light_source.move_to(scene.frame.get_center() + rotation @ (-6.0, 6.0, 12.0))


def nuclei(centres) -> Group:
    return Group(
        *(Sphere(radius=0.1, color="#AAAAAA").move_to(SCALE * np.array(c)) for c in centres)
    )


def caption(title: str, detail: str) -> Group:
    head = Text(title, font_size=40).to_corner(UL)
    line = Text(detail, font_size=26).next_to(
        head, np.array((0, -1, 0)), aligned_edge=np.array((-1, 0, 0))
    )
    return Group(head, line).fix_in_frame()


class OrbitalSheet(ThreeDScene):
    """Static panels: every hybrid and set, every molecular orbital in three views."""

    def panel(self, name, mobjects, centres, angles, title, detail, level):
        self.clear()
        self.frame.reorient(*angles)
        light_from_camera(self)
        for mob in mobjects:
            if not isinstance(mob, OrbitalSurface):  # a merged translucent set
                mob.sort_faces_back_to_front(
                    self.frame.get_implied_camera_location() - mob.get_center()
                )
        legend = (
            Text(
                f"blue ψ > 0   orange ψ < 0   |ψ| = {level:.3f} Å^-3/2 (90 % inside)", font_size=22
            )
            .to_corner(DL)
            .fix_in_frame()
        )
        self.add(nuclei(centres), *mobjects, caption(title, detail), legend)
        self.update_frame(force_draw=True)
        path = self.out / f"{name.translate(SLUG)}.png"
        self.get_image().convert("RGB").save(path)
        return path

    def construct(self):
        self.out = Path(os.environ.get("F2B_SHEET_DIR", "media/f2b_sheet"))
        self.out.mkdir(parents=True, exist_ok=True)
        hybrid, molecular = GALLERY["hybrid_cases"](), GALLERY["molecular_cases"]()
        surfaces = {
            label: OrbitalSurface(case.orbital, case.grid, case.level, scale=SCALE)
            for label, case in {**hybrid, **molecular}.items()
        }
        rows = []
        for set_name, labels in GALLERY["HYBRID_SETS"].items():
            row = []
            for label in labels:
                case = hybrid[label]
                row.append(
                    self.panel(
                        label,
                        [surfaces[label]],
                        case.centres,
                        HYBRID_VIEWS[set_name],
                        label,
                        FORMULAS[label],
                        case.level,
                    )
                )
            # Minor lobes and the 2s cores opaque, major lobes translucent around them.
            minors = [surfaces[label].negative for label in labels]
            merged = merged_lobes(*(surfaces[label].positive for label in labels))
            case = hybrid[labels[0]]
            set_views = {"perspective": HYBRID_VIEWS[set_name]}
            if set_name == "sp²":
                set_views["along z"] = (0, 0)
            for view, angles in set_views.items():
                row.append(
                    self.panel(
                        f"{set_name} set {view}",
                        [*minors, merged],
                        case.centres,
                        angles,
                        f"{set_name} set — {view}",
                        ", ".join(labels) + " (major lobes translucent)",
                        case.level,
                    )
                )
            rows.append(row)
        contact_sheet(rows, self.out / "hybrids_sheet.png")

        rows = []
        for base in ("σss", "σpp", "π", "δ"):
            row = []
            for label in (base, base + "*"):
                case = molecular[label]
                for view, angles in VIEWS.items():
                    row.append(
                        self.panel(
                            f"{label} {view}",
                            [surfaces[label]],
                            case.centres,
                            angles,
                            f"{label} — {view}",
                            FORMULAS[label],
                            case.level,
                        )
                    )
            rows.append(row)
        contact_sheet(rows, self.out / "molecular_sheet.png")


def contact_sheet(rows, path, width=640):
    """Tile panel PNGs row by row at ``width`` pixels each, on the scene background."""
    first = Image.open(rows[0][0])
    height = round(width * first.height / first.width)
    sheet = Image.new(
        "RGB", (width * max(map(len, rows)), height * len(rows)), first.getpixel((0, 0))
    )
    for r, row in enumerate(rows):
        for c, panel in enumerate(row):
            sheet.paste(
                Image.open(panel).resize((width, height), Image.LANCZOS), (c * width, r * height)
            )
    sheet.save(path)


class CatalogDemo(ThreeDScene):
    def construct(self):
        hybrid, molecular = GALLERY["hybrid_cases"](), GALLERY["molecular_cases"]()
        z_s, z_p = GALLERY["Z_S"], GALLERY["Z_P"]
        for set_name, labels, shells in (
            ("sp", GALLERY["HYBRID_SETS"]["sp"], ((0, 0), (1, 0))),
            ("sp²", GALLERY["HYBRID_SETS"]["sp²"], ((0, 0), (1, 1), (1, -1))),
        ):
            cases = [hybrid[label] for label in labels]
            grid, level = cases[0].grid, cases[0].level
            atoms = [AtomicOrbital((0, 0, 0), 2, l, m, z_s if l == 0 else z_p) for l, m in shells]
            # Each start takes the sign of its overlap with its target: Hybridize keeps the
            # start's phase, so every hybrid then ends with its large lobe positive.
            starts = [Orbital(((a, np.sign(overlap(a, c.orbital))),)) for a, c in zip(atoms, cases)]
            orbitals = [OrbitalSurface(start, grid, level, scale=SCALE) for start in starts]
            self.frame.reorient(*HYBRID_VIEWS[set_name])
            light_from_camera(self)
            label = caption(set_name, "atomic 2s, 2p")
            self.add(nuclei(cases[0].centres), label)
            self.play(*(ShowOrbital(mob) for mob in orbitals), run_time=1)
            self.wait(0.5)
            self.play(*(Hybridize(mob, c.orbital) for mob, c in zip(orbitals, cases)), run_time=2)
            self.remove(label)
            label = caption(f"{set_name} set", ", ".join(labels))
            self.add(label)
            self.wait(1)
            # One hybrid at a time: the minor lobes sit inside the other hybrids' major lobes.
            # Swapped, not faded: a transparent surface still writes depth and would cut the
            # one shown.
            for case, mob in zip(cases, orbitals):
                self.remove(label, *orbitals)
                label = caption(case.label, FORMULAS[case.label])
                self.add(mob, label)
                self.wait(2)
            self.remove(label)
            label = caption(f"{set_name} set", ", ".join(labels))
            self.add(*orbitals, label)
            self.wait(0.5)
            self.clear()

        for base in ("σss", "σpp", "π", "δ"):
            bonding, antibonding = molecular[base], molecular[base + "*"]
            grid, level = bonding.grid, bonding.level  # one isovalue for both: same basis and norm
            pair = [OrbitalSurface(part, grid, level, scale=SCALE) for part in bonding.parts]
            self.frame.reorient(*VIEWS["perspective"])
            light_from_camera(self)
            label = caption(base, "atomic orbitals on A (z < 0) and B (z > 0)")
            self.add(nuclei(bonding.centres), label)
            self.play(*(ShowOrbital(mob) for mob in pair), run_time=1)
            self.wait(0.5)
            self.play(CombineOrbitals(pair[0], bonding.parts[1]), FadeOut(pair[1]), run_time=2)
            self.remove(label, pair[1])
            label = caption(base, FORMULAS[base])
            self.add(label)
            self.play(self.frame.animate.increment_theta(np.radians(40)), run_time=2)
            # bonding -> antibonding: B's share passes through zero and returns with the opposite
            # sign, so the mid-plane node appears without a jump.
            self.play(Hybridize(pair[0], antibonding.orbital), run_time=2)
            self.remove(label)
            label = caption(base + "*", FORMULAS[base + "*"])
            self.add(label)
            self.play(self.frame.animate.increment_theta(np.radians(-40)), run_time=2)
            self.wait(0.5)
            self.clear()
