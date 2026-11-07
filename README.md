# physics-manim

A modular library and toolset for visualizing and animating physics with Manim, focused on
solid-state physics, quantum mechanics, quantum chemistry, photonics, semiconductors and group
theory. Created by [SirJamesClarkMaxwell](https://github.com/SirJamesClarkMaxwell).

> **Status: pre-alpha.** Only the renderer-independent structure core exists so far (sites
> with stable IDs, vacancies, substitutions, neighbour shells, bonds and YAML scene configs, for
> crystals and molecules alike). This README states the target. The full capability catalogue (in Polish) is in
> [`docs/brief.md`](docs/brief.md).

## Idea

Build a physical system once (a crystal with a defect, a set of orbitals, a phonon mode, a spin
Hamiltonian) and show it at the same time as 3D geometry, orbitals, vibrations, energy diagrams,
spectra, plots and equations. Edit the model and every linked view follows.

## Three parts

1. **Physics Library**: a renderer-independent physical model (structures, defects, orbitals,
   phonons, quantum states), adapters to computed data (ASE, pymatgen, Phonopy, VASP), and
   semantic visuals and animations named after physical operations (`CreateVacancy`,
   `ShowPhononMode`, `HybridizeOrbitals`, ...).
2. **Physics Studio**: an interactive 3D/2D editor (Dear ImGui) for building and modifying
   structures, defects, orbitals, cameras and scenes.
3. **Animation Engine**: integration with ManimGL, Manim CE and
   [manim-cue](https://github.com/SirJamesClarkMaxwell/manim-cue): timeline, live presentations
   and deterministic offline export.

## Principles

- Physical state is kept apart from visual, animation and editor state. The scientific model does
  not depend on Manim, the GUI or OpenGL.
- Atoms, sites, vacancies, bonds, orbitals and modes have stable IDs, not array positions.
- Every edit is a command. Undo/redo, validation, scripting and an AI agent all go through the
  same API.
- Units, coordinate systems, periodic boundaries, phase conventions and data provenance are
  explicit. Computed data, analytical models and schematic illustrations are never mixed up, and
  rendering never silently changes the physics.
- Established scientific libraries are reused instead of re-implementing solvers.
- Everything except the viewport is testable without a window or GPU.

## Roadmap (summary)

| Milestone | Scope |
|-----------|-------|
| P0 Foundation | physical model: crystal, atom, bond, vacancy, IDs, units, selection; minimal ManimGL adapter |
| P1 Studio MVP | viewport, mouse selection, add/delete/vacancy, camera, outliner, properties, project file |
| P2 Orbitals | analytic AOs, LCAO, isosurfaces, orbital editor |
| P3 Phonons | Phonopy import, q/branch selection, mode animation linked to dispersion |
| P4 Symmetry | operations, point groups, SALC, irreps |
| P5 Timeline | keyframes, preview, offline export, manim-cue integration |
| P6 Quantum | spin, Bloch sphere, open-system dynamics |
| P7 Bands | reciprocal lattice, Brillouin zone, bands, DOS |
| P8 Rendering | advanced shading, transparency, volumetrics |
| P9 Further physics | semiconductors, optics, classical and statistical physics, visual scripting |

Each milestone ends with a working end-to-end demo. The five reference scenes are the NV⁻ centre
in diamond, phonons in hBN, the Jahn–Teller effect, NV spin dynamics with decoherence, and
defect-mediated recombination in a semiconductor junction.

## Stack

Python 3.13 with uv · Manim CE 0.22 and ManimGL · Dear ImGui through imgui-bundle, moderngl,
PyOpenGL, GLFW · ASE, pymatgen, Phonopy, spglib.

## Development

```
uv sync
uv run pytest
```

Pins for Manim CE/ManimGL coexistence (setuptools, audioop-lts, pillow) are explained in
`pyproject.toml`; do not drop them.

## Related projects

- [Defect-Studio](https://github.com/SirJamesClarkMaxwell/Defect-Studio-mgr): a C++ desktop
  application for crystal structures and defects; the reference for domain model, renderer and
  GUI behaviour.
- [manim-cue](https://github.com/SirJamesClarkMaxwell/manim-cue): live ManimGL scenes, cues and
  a presenter view.

## License

MIT, see [LICENSE](LICENSE).
