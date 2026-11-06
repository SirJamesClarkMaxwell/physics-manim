# PHYSICS-MANIM — MASTER BRIEF / KATALOG FUNKCJONALNOŚCI DLA CLAUDE

## Rola i cel

Jesteś architektem oprogramowania naukowego oraz doświadczonym programistą Pythona, C++ i grafiki 3D. Twoim zadaniem jest przeanalizowanie i zaprojektowanie **modułowej biblioteki do wizualizacji i animowania fizyki w Manimie**, szczególnie fizyki ciała stałego, mechaniki kwantowej, chemii kwantowej, fotoniki, półprzewodników, teorii grup i szerzej fizyki.

**Nie ograniczaj się do nowych klas `Mobject`.** Docelowy system ma mieć trzy części:

1. **Physics Library** — domenowe obiekty fizyczne, reprezentacje matematyczne, adaptery do wyników obliczeń, wizualizacje i animacje semantyczne.
2. **Physics Studio** — interaktywny edytor 3D/2D do tworzenia i modyfikowania struktur, atomów, defektów, orbitalów, wiązań, wykresów, kamer i scen.
3. **Physics Animation Engine** — integracja modelu i edytora z ManimGL, Manim CE i `manim-cue`; timeline, animacje, prezentacje na żywo i eksport finalny.

Idea: użytkownik buduje układ fizyczny **raz**, a następnie może wyświetlać go równocześnie jako geometrię 3D, orbitale, fonony, diagramy energetyczne, widma, wykresy i wzory. Modyfikacja jednego modelu synchronizuje wszystkie powiązane widoki.

### Materiały obowiązkowe do audytu

- https://github.com/SirJamesClarkMaxwell/Defect-Studio-mgr — **wzorzec funkcjonalności, customizacji, stylu renderingu, interaktywnego GUI, architektury domeny, renderera i warstw aplikacji**. Zajrzyj do kodu i `CLAUDE_REPO_CONTEXT.md`, `docs/work/project/TODO.md`, `docs/work/project/old-ds-functionality.md`, a nie wyłącznie do README. W szczególności przejrzyj Domain/Crystal, Renderer, Presentation, Core/Commands, Undo, JobSystem, ScientificRuntime, import ASE/pymatgen, viewport, eksport obrazów i plany T07–T15.
- https://github.com/SirJamesClarkMaxwell/manim-cue — infrastruktura żywych scen ManimGL, zewnętrznych cue, cofania, przerywania, presenter view i planowanych integracji. **Uwaga:** to na dziś nie jest kompletny translator Manim CE ↔ GL. Przeczytaj `README.md`, `SPEC.md`, `PLAN.md`.
- Phonopy: https://phonopy.github.io/phonopy/ — fonony, wektory własne, dyspersje, DOS, modulacje, irreps.
- ASE: https://ase-lib.org/ — geometria, modele atomowe, trajektorie, formaty, kalkulatory.
- pymatgen: https://pymatgen.org/ — krystalografia, pasma, gęstości stanów, dane VASP, analiza materiałowa.
- Dodatkowo według potrzeby: spglib, phono3py, pymatgen-analysis-defects, SciPy/NumPy, SymPy, QuTiP, PyVista/VTK, Blender, Manim CE, ManimGL.

**Ważne rozróżnienie:** Poniższa lista to **vision / target capabilities**, a nie twierdzenie, że funkcje są już zaimplementowane. Weryfikuj stan na podstawie aktualnego kodu repozytoriów; dokumenty TODO i README mogą być nieaktualne. Rozróżniaj `Implemented`, `Partial`, `Planned`, `Research`, wraz z podstawą oceny.

## I. ARCHITEKTURA PRODUKTU / ZASADY

- Oddziel `PhysicalState` (rzeczywista struktura, stan kwantowy, parametry) od `VisualState` (styl, kolor, widoczność), `AnimationState` (oś czasu, keyframes) oraz `EditorState` (selekcja, layout, kamera podglądu).
- Model naukowy nie zależy od Manima, GUI, OpenGL ani Blendera. Renderer dostaje niemutowalny snapshot lub wąski interfejs.
- Stabilne identyfikatory: atom, pozycja sieci, wakancja, wiązanie, orbital, mod, state, measurement, scena; nie polegaj wyłącznie na pozycjach w tablicach.
- `AtomSite`, `VacancySite`, `Bond`, `CrystalStructure`, `LatticeCell`, `DefectConfiguration`, `PhysicalObject`, `VisualObject`, `SceneObject`, `Viewport`, `Timeline`, `Cue` mają jasne relacje i ownership.
- Wszystkie operacje edycyjne jako komendy (undo/redo, walidacja, historia, automatyzacja). UI i agent AI korzystają z tego samego API komend.
- Jednostki, układy współrzędnych, periodic boundary conditions, fazy wektorów własnych, normalizacja i provenance danych są jawne.
- Oddziel dane obliczone, przybliżony model analityczny oraz ilustrację schematyczną. Rendering nie może podstępnie zmieniać fizyki.
- Stawiaj na używanie istniejących bibliotek naukowych zamiast ponownego implementowania solverów.
- Zachowaj testowalność bez startowania okna czy GPU. Dodaj golden image tests i testy poprawności fizycznej.
- Reuse istniejących systemów Defect Studio, ale nie kopiuj bez potrzeby całego C++ do pakietu Python.

## II. KATALOG: ATOMY, KRYSZTAŁY I STRUKTURY

### Atomy, wiązania i podstawowe obiekty

- Obiekty `Atom`, `AtomSite`, `Species`, `AtomicGroup`, `Molecule`, `Bond`, `VacancySite`.
- Pełne właściwości pierwiastków: Z, masa, promienie, kolory, elektroujemność i inne metadane naukowe.
- Styles: sphere, ball-and-stick, space filling, point, transparent sphere, Gaussian blob, nucleus/electron cloud.
- Kolor, promień i materiał globalnie/per-element/per-atom/per-grupa/per-stan; etykiety pierwiastka, indeksu, współrzędnych, spinu, magnetyzacji, ładunku, obsadzenia.
- Ukrywanie bez fizycznego usuwania; transparentność, podświetlanie, selekcja, focus, isolate.
- Dynamiczne wiązania: auto-bond wg promieni, custom bonds, progi per-para, ręczne tworzenie/usuwanie/ukrywanie, siła/grubość/styl, długości, porównania.
- Wiązanie jako geometryczny obiekt sceny **niekoniecznie** oznacza wiązanie chemiczne — należy oznaczyć, czy zostało wykryte heurystycznie, czy pochodzi z modelu fizycznego.

### Krystalografia

- Sieci 1D/2D/3D, dowolne wektory, baza, komórka prymitywna/konwencjonalna, supercell dowolną macierzą.
- Presety: sc, bcc, fcc, hcp, diamond, zinc blende, wurtzite, rock salt, perovskite, spinel, grafen, hBN, MoS₂, inne materiały 2D.
- Repeat/wrap/unwrap/replicate, orientacje, Miller planes/directions, przekroje, clipping, odsłanianie warstw, periodic images.
- Transformacje Cartesian↔fractional, deformations, strain, shear, compression, thermal expansion, rotation, cell interpolation, porównywanie struktur.
- Lokalna analiza: sąsiedztwo 1., 2., 3. i dalszych powłok, liczba koordynacyjna, długości/ kąty/ dihedrale, mass center, środowisko koordynacyjne, Voronoi polyhedra, Wigner–Seitz, RDF, histograms, geometria nieidealna.
- Struktury periodyczne, nieperiodyczne, powierzchnie, amorficzne, moiré, stacking.
- Import/export CIF, POSCAR, CONTCAR, XYZ, extended XYZ, XSF, CUBE i innych przez odpowiednie adaptery.

### Defekty i powierzchnie

- Vacancy, interstitial, substitution, antisite, dopant, charge state, spin state, multi-defect complex.
- Fizycznie puste miejsce pozostaje `VacancySite` z pozycją i ID; ghost sphere to tylko opcja renderingu.
- Otoczenie defektu, dangling bonds, pristine/defect toggle, lokalne deformacje i relaksacje, różne konfiguracje metastabilne, migracja, bariery, NEB.
- Dislocations edge/screw, Burgers vectors, stacking faults, twins, grain boundaries, reconstructions, heterointerfaces, adsorbates, intercalation, 2D defects.
- Edycja sceny jednym kliknięciem: `Create Vacancy`, `Change Element`, `Add Interstitial`, `Create Defect Group`, `Show Neighbors`, `Compare with Pristine`.
- Parametry naukowe: formation energies, transition levels, charge states, diffusion, reconfiguration, optically active defects.

## III. ORBITALE, WIĄZANIA I CHEMIA KWANTOWA

- Orbitale analityczne AO: s, p, d, f, funkcje radialne, realne i zespolone harmoniki sferyczne, dowolne n,l,m, obroty lokalnej bazy.
- Wyświetlanie `Re ψ`, `Im ψ`, `arg ψ`, amplitudy `ψ`, gęstości `|ψ|²`, przekrojów 2D, izopowierzchni ±, radial plots, phase color maps.
- LCAO: współczynniki c_i, normalizacja i macierz overlap, konstruktory +/−, interferencja, orbital bonding/antibonding.
- σ/π/δ bonds, sp/sp²/sp³/(opcjonalnie wyższe kombinacje), animacje hybrydyzacji z rzeczywistymi współczynnikami, lokowanie w przestrzeni.
- Molecular orbitals: MO diagrams, HOMO/LUMO, obsadzenia, single-particle vs many-electron states, spin orbitals, determinants, symmetry adapted orbitals.
- `OrbitalComposer` w GUI: dodawanie baz AO, edycja współczynników, rotacja, isovalue, opacity, radial scale, color mapping, plane clipping, shape/normalization warnings.
- Import orbitals z CUBE/CHGCAR/PARCHG i innych rezultatów DFT; rozróżnij edycję wizualną od zmiany pola źródłowego.
- Automatyczna relacja: podświetlenie orbitalu w 3D ↔ punkt na MO energy diagram ↔ symetria ↔ obsadzenie.

## IV. FONONY, DYNAMIKA KRYSZTAŁU, WIBRONIKA

- Phonon normal modes, eigenvectors, q, ν, ω, masses, phase conventions, real-space displacement w supercell.
- Acoustic/optical, LA/TA/LO/TO, longitudinal/transverse, circular/elliptical, wave packets, standing and traveling modes, mode superposition.
- Wektory przemieszczenia, kolorowanie amplitudy, animation time scale, faza, podświetlenie atomów, porównanie wielu modów; wyraźne oznaczenie artificially exaggerated amplitude.
- Phonopy import: `phonopy_params.yaml`, eigenvectors, band YAML/HDF5, DOS/PDOS, irreps, thermal displacements, modulations, group velocities, dynamical structure factor. Weryfikuj konkretne API i format plików.
- Click (q,ν) on dispersion → play vibration 3D; scrub q path → live changing eigenvectors; synchronize with DOS.
- Imaginary frequency: prawidłowo interpretuj niestabilność przez ω²<0 (nie udawaj stabilnego drgania harmonicznego).
- Electron–phonon coupling: configurational coordinates, Q, geometry differences ground/excited, mass-weighted normal coordinates, mode projections, Huang–Rhys, Debye–Waller, ZPL/PSB, Franck–Condon, reorganization, Stokes shift, phonon embedding.
- Jahn–Teller, dynamic JT, pseudo-JT: adiabatic potential surfaces, conical intersections, E⊗e, splitting degeneracies, minima, tunneling, vibronic dynamics, couplings.

## V. PRZESTRZEŃ ODWROTNA I ELEKTRONY W KRYSZTALE

- Reciprocal lattice, reciprocal vectors, BZ (1st and higher), Wigner–Seitz in k-space, high symmetry points, k/q paths, Monkhorst–Pack, Ewald sphere, Bragg planes, diffraction.
- Electronic bands E_n(k), 3D E(kx,ky), bandgap, direct/indirect, effective mass, curvature, velocity, SOC, Rashba, strain, band folding/unfolding, orbital projection, transitions.
- DOS/PDOS, Fermi level, Fermi–Dirac, Fermi surface, van Hove singularity, isoenergy contours, occupations and doping.
- Models: Kronig–Penney, tight-binding, SSH, Bloch states, Wannier functions, propagation in periodic potentials, Bloch oscillations, semiclassical motion, Berry phase/curvature, topological edge states.

## VI. SYMETRIA I TEORIA GRUP

- Space and point groups, symmetry operations, axes/planes, rotations/reflections/inversion/translations; animate action on atomic sites and orbitals.
- Wyckoff positions, equivalent sites, site symmetry, defect-induced symmetry breaking, group/subgroup relations.
- Character tables, representation matrices, reducible/irreducible decompositions, projection operators, SALC, tensor products, selection rules.
- Cayley diagrams, irreps, group actions, rotations in vector spaces, relation groups→representations.
- Lie groups/algebras, generators, exp maps, SO(3), SU(2), angular momentum coupling, Clebsch–Gordan, symmetrization/antisymmetrization.
- NV⁻ demo: diamond → vacancy + nitrogen → C3v → dangling-bond basis σ_i → SALC a1/e_x/e_y → orbital diagram → Slater determinants → singlet/triplet → optical transitions.
- Prefer reusable adapter to existing group-theory tooling (e.g. `groupy-symmetry`, jeśli dostępny) over duplicate implementations.

## VII. PÓŁPRZEWODNIKI, TRANSPORT, DEFEKTY METASTABILNE

- Band diagrams Ec, Ev, EF, quasi-Fermi, pn/pin/Schottky/heterojunction, band bending, depletion, accumulation, band offsets.
- Poisson/electrostatic potential/charge density, carrier profiles, bias, illumination.
- Drift/diffusion, mobility, conductivity, tunneling, hopping, ballistic transport, electron/hole capture/emission, SRH/radiative/Auger, generation, recombination.
- Defect trap occupation, charge state dynamics, negative-U, metastable barriers, persistent photoconductivity, frequency-dependent response, dipole response, polarization, tunneling to states.
- I–V, C–V, DLTS, admittance/impedance, σ(f), photovoltaic metrics Voc/Jsc/FF, loss channels, optics of solar cells.
- Memristors: SET/RESET, HRS/LRS, hysteresis, filamentary vs non-filamentary models, light/electric programming, ion migration vs metastable electronic defect occupancy.
- One shared simulation drives device drawing + band diagram + observable traces + equations.

## VIII. MECHANIKA KWANTOWA, SPIN, OPEN SYSTEMS

- Kets, bras, bases, Hilbert spaces, operators, eigenvalues, unitary dynamics, measurements, POVM, uncertainty, tensor products, entanglement, reduced density matrix.
- Wavefunctions ψ(x,t), ψ(x,y,t), ψ(x,y,z,t), amplitude/phase/density, Fourier x↔p, wavepacket, tunneling, scattering, harmonic oscillator, Wigner and phase space.
- Fock space: creation/annihilation, occupation numbers, bosonic/fermionic symmetry, Slater determinants, coherent/squeezed states, field modes.
- Bloch sphere, Pauli matrices, SU(2), spin 1/2 and higher, Zeeman, SOC, hyperfine, spin-spin, spin Hamiltonians.
- Rabi, Ramsey, Hahn echo, DD, RWA, rotating frame, Landau–Zener, STIRAP, spin control pulses.
- Open systems: Lindblad, ρ(t), T1/T2/T2*, quantum jumps, quantum trajectories, spectral density, spin bath, Markovian/non-Markovian, decoherence and measurement backaction.
- Defect qubits: NV, SiV, GeV, SiC and hBN; fine structure, ODMR, ISC, spin-dependent fluorescence, SCC, single photons, spin–phonon coupling, interacting emitters.
- QuTiP adapter for trusted dynamics; distinguish representation (schematic on Bloch sphere) from computed dynamics.

## IX. OPTYKA, FOTONIKA I APARATURA

- E/B fields, EM waves, polarization, plane/spherical waves, Poynting, group/phase velocity, propagation, diffraction/interference, reflection/refraction/absorption.
- Thin-film optics, transfer matrices, waveguides, cavities, resonators, photonic modes.
- Experiment components with visual geometry and ports: laser, beamsplitter, mirror, lens, polarizer, waveplate, objectives, samples, detectors/APD, spectrometer, interferometer, confocal, HBT, homodyne, ODMR, lock-in, microwave antenna and pulse sequences.
- Single photon: modes, wavepackets, Fock |1>, quadratures, g2(τ), antibunching, HOM, photon detection, coherent vs number states; avoid false physical identification of photon with glowing ball.

## X. OGÓLNA FIZYKA I MATEMATYKA

- Classical mechanics: trajectories, rigid body, oscillations, central force, Kepler, noninertial, Lagrangian/Hamiltonian, action, phase portraits, nonlinear dynamics, chaos.
- Statistical mechanics / thermodynamics: ensembles, partition function, Boltzmann/Fermi/Bose statistics, heat equation, diffusion, phase transitions, Ising, transport, Monte Carlo, thermal conductivity.
- Math objects: linear maps, bases, dual spaces, tensors, Lie groups/algebras, geometry differential, projections, vector fields, Fourier, complex analysis, Green functions, propagators, functional analysis, spectral theory, path integrals.
- Symbols in LaTeX should be semantically linked to the corresponding object in 2D/3D: highlight term in equation → highlight vector, mode, orbital or component in viewport.

## XI. SCIENTIFIC DATA / PLOTS / VOLUMETRICS

- Import of VASP: POSCAR/CONTCAR, OUTCAR, vasprun.xml, DOSCAR, EIGENVAL, CHGCAR, PARCHG, LOCPOT, trajectories; also QE, Gaussian/ORCA/CUBE as adapters.
- 3D fields: scalar/vector/tensor, densities, charge difference, spin density, electrostatic potential, stress, forces, magnetization; lazy loading large datasets.
- Isosurfaces ±, volumetric rendering, slices, contour/heatmap, streamline/fieldlines, clipping, local selection, opacity, materials, render high quality.
- Validate structure-field alignment, grid indexing, units, axes, magnetic spin channels, periodic boundaries, per-frame field definition.
- `ScientificPlot`: 2D/3D, arbitrary data, heatmaps, spectra, DOS/PDOS, band/phonon graphs, log axes, fitting, error bars, residuals, FFT, uncertainty, linked cursors, units, export.
- Data provenance / metadata / generated vs measured tagging.

## XII. INTERAKTYWNY PHYSICS STUDIO (GUI)

### Layout

- Main menu File/Edit/Add/View/Physics/Animate/Render.
- Scene Outliner (hierarchy, collections/groups/tags, eye/lock).
- 3D viewport, optionally multi-viewport, camera axis gizmo.
- Properties panel for atom/bond/vacancy/orbital/phonon/field/plot/camera/material.
- Inspector for scientific data source/units/validation.
- Timeline / animation curves / graph editor / keyframes.
- Command palette, Asset Library, presets, Periodic Table picker, console/REPL, Logs/Errors, Job Monitor, Render Preview, Presenter View.
- Dockable customizable panels, saved layouts, themes, shortcuts.

### Interaction

- Click, shift-click, box/lasso/brush select, by element/group/range/coordination/spin/amplitude/symmetry.
- Transform G/R/S, world/local axes, constraints, gizmos, numeric inputs, snapping to atom/plane/bond/grid.
- Add/remove/substitute atom, create vacancy, edit bond, duplicate, hide/unhide, show neighbors, isolate, compare.
- 3D cursor, pivots, helper empties, origins, lights, measurement tools.
- Undo/redo; history and source provenance, safe immutable scientific data edits.
- Orbit/pan/zoom, ortho/perspective, camera presets, align to lattice, frame selection, smooth camera paths.
- High-performance preview vs final render with obvious difference.

### Orbital editor

- Choose s/p/d/f, analytic vs imported vs constructed vs schematic.
- Choose isovalue, opacity, color of signed amplitude or complex phase, radial scale, basis rotation, coefficients, real/imag/density, cross sections; rebuild preview.
- Editing of imported DFT orbitals must be explicit operation on derived copy, not silent modification of source data.

### Animation authoring

- Timeline, multi-track, keyframes for geometry, camera, orbitals, material, field parameters, scientific observables.
- Scrub to arbitrary time (reliable random-access state), easing, animation curves, bookmarks, loops, clip management.
- Physics constraints: label follows atom, orbital anchored to site, bond updates with positions, band diagram driven by Hamiltonian, camera tracks defect, graphs linked to q/temperature/field.
- Undo of edits distinct from rewind of live presentation; define semantics clearly.
- Event-driven semantic animation, not only interpolation of mesh vertices.

## XIII. RENDERER / APPEARANCE

- Instanced atoms/bonds; scalable rendering of supercells.
- High quality shading: PBR, smooth geometry, ambient occlusion, shadows, MSAA/FXAA/TAA (where appropriate), HDR, tone mapping, outlines, glow, depth-of-field, transparency OIT/depth peeling.
- Isosurfaces and volume rendering of complex fields, performant clipping and LOD.
- Ray tracing / Blender optional adapter for high-end final output; GPU compute where justified.
- Style presets: Scientific Clean, Dark Scientific, VESTA-like, Molecular Orbital, Publication, Chalkboard, Schematic, Cinematic.
- High-quality text and TeX, vector exports where supported, annotations; linked semantic formula labels and references.
- Camera: orbit, track, keyframe path, ortho/perspective, crystallographic orientations, synchronized cameras.
- Export PNG/JPEG, MP4, alpha video/image sequences, SVG/PDF for 2D where feasible, high-resolution stills, FBO preview/crop, transparent background.
- Reproducible renderer defaults, high fidelity at 1080p/4K, color management, stable appearance.

## XIV. MANIM CE / MANIMGL / MANIM-CUE

- Shared renderer-independent Scene Specification / intermediate representation; adapters to ManimGL and Manim CE; capability flags and explicit fallbacks for non-equivalent effects.
- Do not assume classes from CE and GL are wire compatible. Avoid forking Manim unless proven necessary.
- Interactive live scenes through `manim-cue` command interface: triggers, cue sheet, presenter notes, next/back, interruption, loops, external GUI parameters.
- Physically synchronized 2D + 3D + math + plots in single scene/timebase; separate processes/compositing only when strictly justified.
- Save editing state and export script/scene specification; option to render deterministic offline.
- Animation behaviors named for physical operations: `CreateVacancy`, `ShowPhononMode`, `HybridizeOrbitals`, `SplitDegenerateLevel`, `ShowBandBending`, `ShowOpticalTransition`.

## XV. SCRIPTING, AUTOMATION, AI

- Python API independent of UI; also notebook, headless CI/batch render, CLI.
- Visual scripting/node graph: LoadStructure → CreateDefect → SelectNeighbors → CreateOrbitals → Animate → Export.
- Agent AI and command palette using same validated command API: natural-language instructions produce auditable operations, never direct silent mutable state changes.
- Reusable templates: `CrystalIntroduction`, `DefectFormation`, `BondingOrbitals`, `PhononDispersion`, `BandStructure`, `BrillouinZone`, `EnergyLevelDiagram`, `BlochSphereDynamics`, `OpticalTransition`, `QuantumExperiment`, `SemiconductorJunction`, `HamiltonianDerivation`, `GroupRepresentation`, `ComparisonScene`, `ScientificPresentation`.
- Citation/BibTeX ingestion, citation order based on appearance, DOI links in interactive output, reference slides.
- Project saved as manifest + data refs + scenes + styles + timeline + camera + scripts + exports; versions/units/provenance/asset hashes; no forced duplication of multi-GB raw files.

## XVI. WZORCOWE SCENY I API (SZKIC, NIE ZAIMPLEMENTOWANE API)

```python
from physics_manim import PhysicsScene, Crystal, Vacancy

class NVCenterIntroduction(PhysicsScene):
    def construct(self):
        crystal = Crystal.from_file('diamond.vasp')
        crystal.set_style('scientific-dark')
        nv = crystal.create_defect(
            Vacancy(site=45), substitutions={44: 'N'}
        )
        nv.show_neighbors(shell=1)
        nv.show_local_axes()
        self.add(crystal)
        self.play(crystal.animate.highlight_defect(nv))
        orbitals = nv.create_dangling_bond_orbitals(hybridization='sp3')
        self.play(orbitals.animate.show())
        self.play(self.camera.animate.orbit(angle=90, axis='z'))
```

Semantic scientific selection (illustrative API):

```python
selection = crystal.select(element='C', within=5.0, center=vacancy)
crystal.highlight_neighbors(atom_id, shell=1)
crystal.show_plane((1, 1, 1))
```

Scientific modes: 

```python
mode = PhononMode.from_phonopy('phonopy_params.yaml', q=(0, 0, 0), branch=4)
scene.bind(mode, crystal)
scene.animate_mode(mode, amplitude_scale=4.0, cycles=2)
```

**Obowiązek:** oceń i ulepsz te API, nie kopiuj ich bezkrytycznie. Zadbaj o rozróżnienie modelu, widoku, sceny i czasu.

## XVII. DEMO / TESTY AKCEPTACYJNE

1. **NV⁻**: diament → N+vakancja → lokalne orbitale → C3v/SALC → wieloelektronowe poziomy → przejścia. Testuje domenę, orbitale, symetrię, camera, multi-view.
2. **Fonony w hBN**: wybór gałęzi dyspersji i q → odpowiadający mod 3D z Phonopy, synchronized plots; testuje dane, konwencje i wydajność.
3. **Jahn–Teller**: Qx/Qy, powierzchnia energii, deformacja kryształu, zmiana stanów; testuje multi-view i animacje fizyczne.
4. **Spin NV / open quantum system**: spin Hamiltonian, Bloch sphere, Rabi/Ramsey, dekoherencja; testuje QuTiP + live parameters + plots.
5. **Rekombinacja przez defekt / złącze półprzewodnikowe**: band diagram, trap occupation, capture/emission, σ(f), I–V; testuje obserwable i relacje model-widok.

### Testy przekrojowe

- Units and coordinate conversion.
- Stable IDs across edits and animation.
- Preservation of domain data across render adapters.
- Physical consistency of phonons, orbitals, quantum states.
- Correct transparent rendering and depth handling.
- deterministic re-render, representative pixel tests where stable.
- Ctrl-Z/redo on scene edits; scrubbing random-access; live cue interruption semantics.
- Large supercell performance, lazy volume data, cancellation, loading UI.
- Multiple viewports and interaction without dropping frames.

## XVIII. ROADMAP / PRIORYTETY

- **P0 Foundation:** independent physical model, crystal/atom/bond/vacancy, IDs, units, selection, renderer abstraction, ManimGL minimal adapter.
- **P1 Physics Studio MVP:** interactive viewport, mouse selection, add/delete/vacancy, camera, outliner, property editor, persistent project.
- **P2 Orbitals:** analytic AO, LCAO, isosurfaces, custom orbital GUI, solid validation.
- **P3 Phonons:** Phonopy import, q/branch interactive selection, mode animation and linked plot.
- **P4 Symmetry:** operations, SALC, point groups, irrep visualizations.
- **P5 Timeline:** keyframes, animation preview, offline/export + Manim cue integration.
- **P6 Quantum:** spin, Bloch sphere, quantum state and open-system dynamics.
- **P7 Bands:** reciprocal lattice, BZ, electronic bands, DOS and linked views.
- **P8 Rendering:** advanced shaders, transparency, volumetrics, high quality export.
- **P9 Further physics:** semiconductor, optics, classical/statistical, AI/visual scripting.

Planuj iteracyjnie: dla każdego milestone działająca demonstracja end-to-end, a nie wyłącznie kolejna abstrakcyjna warstwa. Oddziel MVP od roadmapy pełnej wizji.

## XIX. OD CLAUDE OCZEKUJĘ TERAZ

Na podstawie aktualnego stanu kodu **obu repozytoriów** oraz powyższego katalogu przygotuj:

1. **Audyt istniejących elementów**: funkcja, repo/ścieżka źródła, stan (`Implemented/Partial/Planned/Missing`), uwagi techniczne. Nie deklaruj czegoś jako ukończonego wyłącznie na podstawie TODO.
2. **Mapę zależności i architekturę**: diagram komponentów, ownership, dane, eventy, komendy, renderery, Python/C++, UI, testy.
3. **Feature matrix** całego katalogu: module, feature, priority, dependencies, inputs/outputs, complexity/risks, target milestone.
4. **MVP dokładnie zdefiniowane**: minimalny workflow użytkownika `import structure -> select atoms -> create vacancy/bond/orbital -> preview -> animate -> export`. Daj kryteria akceptacji i demo.
5. **Decyzje architektoniczne**: osobny Python core vs wydzielenie rendererów Defect Studio, CE/GL compatibility, ECS vs domain, project persistence, immutable snapshots, GPU/volume handling, GUI framework. Zidentyfikuj trade-offs zamiast proponować wszystko równocześnie.
6. **Proponowane Python API**, zestaw modeli danych, pseudokod klas i ich granice.
7. **Roadmapę z kolejnością implementacji**, granularnymi taskami, możliwymi do delegowania do agentów (bez niepotrzebnego nadmiaru abstrakcji).
8. **Zestaw testów i pięć scen referencyjnych** z mierzalnymi kryteriami.
9. **Nie zaczynaj implementacji bez potrzeby**. Najpierw przedstaw plan, audyt i decyzje do rozstrzygnięcia; oznacz fakty zweryfikowane w kodzie, założenia i aspiracyjne rozszerzenia.

Nie spłaszczaj wizji do projektu „atomki w Manimie”; obejmuje ona cały scientific animation workflow — od fizycznego modelu i rzeczywistych danych, przez edytor, aż do animacji i prezentacji.
