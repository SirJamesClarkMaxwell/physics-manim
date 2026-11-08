"""Signed 2D cross sections of the F2b orbitals, evaluated directly from their wavefunctions.

Run: ``python examples/f2b_sections.py`` (writes sections_hybrids.png and
sections_molecular.png to ``$F2B_SHEET_DIR``, default ``media/f2b_sheet``).
Blue is psi > 0, orange psi < 0; solid contours at ±level (the 3D isosurfaces), dashed
contour psi = 0 (nodes), grey dots nuclei. Diatomic panels show a plane containing the bond
(xz, or x = y for delta, whose xz plane is nodal) and the plane z = -R/2 through atom A.
The colour scale saturates at 2.5 times each orbital's level so the lobes, not the cusps at
the nuclei, set the contrast. Plane size and sampling are explicit illustrative choices.
matplotlib comes with manimgl; it is not a project dependency of its own.
"""

import os
import runpy
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

from physics_manim.core.quantum_chem import evaluate

GALLERY = runpy.run_path(str(Path(__file__).with_name("f2b_gallery.py")))
HALF_WIDTH, SAMPLES = 3.0, 301  # Å, points per side
SIGNED = LinearSegmentedColormap.from_list("signed", ["#FF8833", "#333333", "#3399FF"])
DIAGONAL = np.array((1.0, 1.0, 0.0)) / np.sqrt(2)


def section(ax, case, origin, u, v, title):
    """Draw psi on origin + s u + t v, with s, t in [-HALF_WIDTH, HALF_WIDTH] Å."""
    s = np.linspace(-HALF_WIDTH, HALF_WIDTH, SAMPLES)
    S, T = np.meshgrid(s, s, indexing="xy")
    points = np.asarray(origin) + S[..., None] * u + T[..., None] * v
    psi = evaluate(case.orbital, points).real
    limit = 2.5 * case.level
    ax.imshow(
        psi, origin="lower", extent=(s[0], s[-1], s[0], s[-1]), cmap=SIGNED, vmin=-limit, vmax=limit
    )
    ax.contour(
        S, T, psi, levels=[-case.level, case.level], colors=["#FFC48C", "#9CCBFF"], linewidths=1.2
    )
    ax.contour(S, T, psi, levels=[0.0], colors="#BBBBBB", linewidths=0.8, linestyles="--")
    for centre in case.centres:
        offset = np.asarray(centre) - origin
        if abs(offset @ np.cross(u, v)) < 1e-9:  # the nucleus lies in this plane
            ax.plot(offset @ u, offset @ v, "o", color="#AAAAAA", markersize=4)
    ax.set_title(title, color="white", fontsize=10)
    ax.set_xticks([])
    ax.set_yticks([])


def figure(rows, path):
    fig, axes = plt.subplots(
        len(rows),
        max(map(len, rows)),
        squeeze=False,
        figsize=(3.2 * max(map(len, rows)), 3.4 * len(rows)),
        facecolor="#333333",
    )
    for r, row in enumerate(rows):
        for c in range(axes.shape[1]):
            if c < len(row):
                section(axes[r, c], *row[c])
            else:
                axes[r, c].axis("off")
    fig.tight_layout()
    fig.savefig(path, dpi=110, facecolor=fig.get_facecolor())
    plt.close(fig)


def main():
    out = Path(os.environ.get("F2B_SHEET_DIR", "media/f2b_sheet"))
    out.mkdir(parents=True, exist_ok=True)
    x, y, z, zero = np.eye(3)[0], np.eye(3)[1], np.eye(3)[2], np.zeros(3)
    hybrid = GALLERY["hybrid_cases"]()
    figure(
        [
            [
                (hybrid[k], zero, x, z, f"{k}   plane y = 0 (x →, z ↑)")
                for k in ("sp(+z)", "sp(−z)")
            ],
            [
                (hybrid[k], zero, x, y, f"{k}   plane z = 0 (x →, y ↑)")
                for k in ("sp² 0°", "sp² 120°", "sp² 240°")
            ],
        ],
        out / "sections_hybrids.png",
    )
    molecular = GALLERY["molecular_cases"]()
    rows = []
    for base in ("σss", "σpp", "π", "δ"):
        row = []
        for label in (base, base + "*"):
            case = molecular[label]
            along, name = (DIAGONAL, "x = y") if base == "δ" else (x, "y = 0")
            atom_a = np.asarray(case.centres[0])
            row.append((case, zero, along, z, f"{label}   plane {name} (bond ↑)"))
            row.append((case, atom_a, x, y, f"{label}   plane z = −R/2 (x →, y ↑)"))
        rows.append(row)
    figure(rows, out / "sections_molecular.png")


if __name__ == "__main__":
    main()
