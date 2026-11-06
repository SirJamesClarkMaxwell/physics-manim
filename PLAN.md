# physics-manim — PLAN

Dokument wewnętrzny. Decyzje: `SPEC.md`. Recenzje: `REVIEW-LOG.md`. Pierwszy pionowy wycinek:
**NV⁻ w diamencie** (D8), od razu w docelowym układzie silników (D3): gospodarz CE, 3D z manimgl
przez `SceneView`.

Zasady faz: zakres zamknięty, kryteria akceptacji niżej — nic poza nimi. Każda faza kończy się
czymś, co da się uruchomić (test, scena, film). Kod DS przepisujemy, nie projektujemy od nowa (D6).

## Ustalenia z kodu (2026-11-06; runda 1 je zweryfikowała)

Defect-Studio (płytki klon `main`):

- **Domena jest mała:** `src/Domain/Crystal` + `src/Domain/Defects` to ok. 1230 linii C++.
  `AtomSite` (species, pozycja, frakcyjne, `index`, label, charge, magnetization, occupancy,
  selective dynamics), `VacancySite` (pozycja, `sourceSpecies`, etykieta `V_<X>`), `Bond`
  (indeksy atomów, długość, `origin` Auto/Manual, `visible`, `periodicShift` dla wiązań przez
  granicę komórki), `BondGenerationSettings` (`globalCutoffScale = 1.18`, nadpisania per para).
- **Pliki orbitali `install/app/assets/atoms/elements/*.atom.yaml` (32 pierwiastki) nie są
  czytane przez kod C++** — tylko przez skrypt migracji. Zawierają radialne funkcje
  wodoropodobne z Z_eff Clementiego–Raimondiego (próbki float32/base64, siatka liniowa 1024
  punkty, promień w Å, **globalny znak przeciwny** do standardowej konwencji — runda 1, #5)
  i `orbital_definitions` (atomic / hybrid / crystal_bloch_contribution: składowe
  `real_sph_harm` ze współczynnikami, presety izowartości, kolory płatów ±). Generatora próbek
  w repo nie ma. → Liczymy analitycznie sami, próbki DS to dane wzorcowe w testach.
- **To, co w DS działa przy orbitalach**, to izopowierzchnie z siatek (WAVECAR przez punktukas):
  `src/Renderer/Scene/IsosurfaceMesher` — CPU marching tetrahedra (6 czworościanów na
  sześcian, 16 przypadków, **dwa przebiegi**: osobno płat + i −, płaskie normalne) jako
  referencja; wersja GPU (`isosurface_march.comp`) ma normalne z gradientu gęstości i to ona
  wygląda gładko. Siatka DS jest periodyczna (`offset/dimensions`, bez powtórzonego końca,
  bez początku lokalnego pudełka) — port wymaga jawnej zmiany konwencji (runda 1, #12).
  `UpsampleOrbitalGrid` zagęszcza siatkę przed meshowaniem.
- UI do późniejszego portu (F6): `SceneOutlinerPanel` (~400 linii), `ObjectPropertiesPanel`
  (~1050), `BondSettingsPanel` (~300), `ElementCatalogPanel` + `PeriodicTableGrid` (~300),
  `RendererPanelInput` (~290, mysz), `Core/Undo/UndoStack` (~380), `Core/Commands` (~900).

manimgl 1.7.2 / manim-sceneview:

- `Surface` (`manimlib/mobject/types/surface.py`) ma bufor `point`, `du_point`, `dv_point`,
  `rgba` na wierzchołek i własne `triangle_indices`; shader `surface/vert.glsl` liczy normalną
  z `cross(du, dv)`. → Dowolny mesh da się podać przez istniejący shader (B2).
- `sort_faces_back_to_front` sortuje trójkąty **w obrębie jednej** powierzchni — nie rozwiązuje
  przezroczystości kilku przecinających się obiektów.
- `SceneView` w CE to `ImageMobject` renderera **Cairo** (`scene_view.py`, `_ce_class`).

## Konwencje (obowiązują wszystkie fazy)

- Długość w Å, energia w eV, jawnie w nazwach argumentów. a₀ = 0.529177210544 Å (CODATA 2022).
- Fazy: R_nl > 0 dla r → 0⁺; rzeczywiste harmoniki w standardowej postaci kartezjańskiej
  (pₓ ∝ x, …), zespolone z fazą Condona–Shortleya. Próbki DS porównujemy po wyrównaniu znaku.
- **Kontrakt siatki pola:** początek (Å), krok per oś (Å), osie kartezjańskie, końce przedziału
  włączone (`linspace`). Wartości w punktach siatki, indeks `[ix, iy, iz]`.
- Każda liczba fizyczna pokazywana w scenie (energie, długości przejść) ma źródło w kodzie
  (stała z cytowaniem w docstringu). Diagramy energii to schematy z cytowanymi wartościami
  empirycznymi, nie wynik obliczeń.

## Ryzyka techniczne (bramki)

- **B1 — wydajność kryształu w manimgl (D4).** `Sphere` w manimgl to `Surface` z siatką uv;
  supercela ~1000 atomów + wiązania może być za ciężka. Bramka w F1.
- **B2 — mesh trójkątów przez istniejący shader `Surface`.** Adapter: wierzchołki z meshera,
  `du_point`/`dv_point` z dwóch stycznych prostopadłych do normalnej, własne `triangle_indices`.
  Własny shader dopiero po wykazaniu konkretnego ograniczenia. Główne ryzyko: przezroczystość
  wielu nakładających się obiektów. PoC na początku F2a.
- **B3 — klip GL w scenie CE (Cairo).** Minimalny test w F1, pełna choreografia w F5.

Sprzęt pomiarów: Windows 11, NVIDIA RTX 4060, sterownik 610.88, Python 3.13. Progi poniżej
oznaczone „(propozycja)” czekają na potwierdzenie prelegenta.

## F0 — rdzeń struktury (bez Manima)

Port `Domain/Crystal` + `Domain/Defects` na Python nad ASE/spglib.

- `core`: jednostki, dane pierwiastków (metadane naukowe z pymatgen, paleta i promienie
  wyświetlania z DS), provenance.
- `solid_state`: struktura z siatką, site'ami o stabilnych ID (`int`, etykieta liczona),
  wakancja jako site bez atomu z `source_species` (DS `VacancySite`), supercela z mapowaniem
  ID → (rodzic, obraz), sąsiedzi wg powłok (minimum image), edycje zwracające nowy stan,
  wiązania wg portu `BondGenerator` (skala 1.18, nadpisania per para, `periodic_shift`,
  `origin`, oznaczenie „geometryczne”).
- **Config YAML v1 (D18)** — jawny kontrakt: `schema_version`; źródło struktury (ścieżka +
  sha256); supercela; **lista edycji domenowych po stabilnych ID** (wakancja, podstawienie),
  stosowana po kolei na źródle; widoczność; reguły i wiązania ręczne; kolory/promienie;
  nazwane selekcje; **definicje orbitali na site'ach** (rodzaj, parametry, izowartość, kolory).
  Pola orbitali zdefiniowane w F0, wypełniane od F2a.

Akceptacja:
1. Diament 3×3×3 (216 atomów) z POSCAR: dla site'u centralnego 1. powłoka = 4 sąsiadów
   w 1.545 Å (±0.001), 2. powłoka = 12 w 2.523 Å (±0.001).
2. Wakancja zachowuje ID i pozycję; ID pozostałych site'ów niezmienione po wakancji
   i podstawieniu.
3. Liczba wiązań w czystym diamencie 3×3×3 z PBC = 432; po wakancji 428.
4. Round-trip YAML na strukturze **po** wakancji i podstawieniu C→N: zapis → odczyt daje stan
   równy wejściowemu (gatunki, wakancje, ID, styl).
5. Rdzeń nie importuje `manim` ani `manimlib` — wymuszone regułą ruff `TID251`.

## F1 — kryształ w manimgl + animacje semantyczne + B3 minimalne

- `physics_manim.gl.Crystal` (mobject): atomy, wiązania (dwukolorowe połówki jak w DS), ghost
  wakancji jako styl, etykiety; dostęp `crystal.atom(id)`. `Crystal.from_config(...)`.
- Animacje z własną choreografią (D16): `ShowNeighbors`, `CreateVacancy`, `Substitute`.
- **B1:** diament 5×5×5 (1000 atomów) + wiązania; rozdzielczość sfer zapisana w raporcie.
  Mierzone: czas budowy, fps podglądu w oknie, czas klatki renderu 1080p.
  Progi (propozycja): budowa ≤ 5 s, podgląd ≥ 30 fps, render ≤ 1 s/klatkę. Przy porażce —
  instancjonowany mobject (dalej w Manimie, D4).
- **B3 minimalne:** klip GL z demo F1 w scenie CE (Cairo) przez `SceneView` + zdarzenie
  kontrolne CE (np. błysk) ustawione na czas zdarzenia w klipie.

Akceptacja:
1. Scena demo (diament → sąsiedzi → wakancja → N) renderuje się `manimgl -w` do mp4.
2. B1: pomiar w `reports/`, progi spełnione albo decyzja prelegenta.
3. B3: zdarzenie CE i zdarzenie w klipie GL zgrane w granicy 1 klatki (sprawdzone na klatkach
   wyjściowego mp4).
4. Próba prelegenta: każda z trzech animacji wygląda inaczej i czytelnie.

## F2a — orbitale potrzebne NV⁻ (blokuje F3–F5)

- **Najpierw B2 (PoC):** adapter mesha na `Surface`. Scena testowa: kula, dwa nakładające się
  meshe ze znakiem ± i nieprzezroczysty atom, oglądane z 4 stron (przód, tył, bok, skos).
  Oczekiwane zasłanianie i dopuszczalne artefakty opisane w raporcie przed pomiarem.
- `quantum_chem`: radialne wodoropodobne R_nl z Z_eff (Clementi–Raimondi) dla C i N 2s, 2p
  (ogólne wzory dozwolone, gwarancja odbioru tylko tu); rzeczywiste Y_lm; orbital atomowy na
  site'cie; hybrydy sp³ zorientowane na wakancję; LCAO z macierzą overlapu S.
- Izopowierzchnie (D21): port `IsosurfaceMesher` z kontraktem siatki (Konwencje) zamiast
  periodycznej konwencji DS + normalne z gradientu (jak wersja GPU) + upsampling.
- Animacje orbitali przez interpolację współczynników i ponowne meshowanie w każdej klatce.
  Przed interpolacją fazy końców są ustalane (maksymalny overlap, bez przejścia przez zero);
  w każdej klatce normalizacja przez √(c†Sc); norma zerowa → jawny błąd.
  `Hybridize` (2s + 2p → sp³), `CombineOrbitals` (φA ± φB → σ/σ*), `ShowOrbital`.

Akceptacja:
1. ∫R_nl² r² dr = 1 (±1e-6) dla C i N 2s, 2p.
2. Zgodność z próbkami DS (C, N; 2s, 2p) po wyrównaniu jednostek (Å) i znaku:
   max|ΔR| ≤ 1e-4 · max|R| (tolerancja absolutna — obejmuje otoczenie węzła 2s).
3. Hybrydy sp³ ortonormalne (±1e-6), kąty między osiami 109.47° (±0.01°).
4. Baza orbitali końcowych: C†SC = I (±1e-3 na siatce).
5. Mesh kuli o środku poza początkiem układu, na siatce o różnych krokach osi: pole powierzchni
   w granicy 1% od 4πR².
6. Interpolacja: norma = 1 (±1e-3) dla t ∈ {0, 0.25, 0.5, 0.75, 1}; końce o przeciwnych fazach
   nie przechodzą przez funkcję zerową; norma zerowa daje błąd.
7. B2: zrzuty 4 widoków w `reports/` + ocena prelegenta.
8. Pomiar **pełnej aktualizacji klatki** (pole + mesh + normalne + przesłanie + render) dla
   siatki 64³ i 4 orbitali w `reports/`. Próg (propozycja): render offline ≤ 1 s/klatkę.
9. Scena demo: sp³ powstaje z 2s + 2p, σ/σ* z dwóch sp³ — render mp4.

## F2b — pełny katalog orbitali (D17; nie blokuje F3–F5)

- Orbitale wodoropodobne dokładne dla dowolnych n, l, m z podanym Z (domyślnie Z = 1, atom
  wodoru). Orbitale pierwiastków z Z_eff tylko dla powłok z tablic Clementiego–Raimondiego;
  dla innych powłok Z_eff musi być podany jawnie — bez cichej wartości domyślnej.
- Hybrydy sp, sp² w dowolnej orientacji; konstruktory σ/σ*, π/π*, δ/δ*; ich animacje.

Akceptacja:
1. Normalizacja R_nl (±1e-6) dla n ≤ 6, wszystkich l; Y_lm ortonormalne (±1e-6) dla l ≤ 4.
2. sp: 180°, sp²: 120° (±0.01°), ortonormalność (±1e-6).
3. Symetria względem osi wiązania (obrót o kąt φ wokół osi): σ niezmienne, π zmienia znak przy
   φ = 180°, δ zmienia znak przy φ = 90° (±1e-3 na siatce).
4. Orbital antywiążący homojądrowy: ψ = 0 w płaszczyźnie środkowej (±1e-6 · max|ψ|).

## F3 — teoria grup, minimum (D20)

- Tablica charakterów C3v; operacje symetrii site'u wakancji ze spglib (dla struktury NV);
  reprezentacja na bazie {σ_N, σ_C1, σ_C2, σ_C3}; operator rzutowy → podprzestrzenie A1 (dwie
  kopie) i E.
- Mieszanie dwóch SALC A₁ w orbitale a₁ (w przerwie) i a₁′ (niższy) według **jednej**
  cytowanej konwencji: Doherty i in., New J. Phys. 13, 025019 (2011), arXiv:1008.5224, sekcja 2.
  Parametr mieszania jest jawnym parametrem modelu.

Akceptacja:
1. Rozkład z charakterów: Γ_σ = 2A1 ⊕ E.
2. Dla każdej podprzestrzeni irrep: operacje odwzorowują ją w siebie (reszta ≤ 1e-3 na
   siatce), macierze reprezentacji spełniają tablicę mnożenia grupy, ich ślady są równe
   charakterom z tablicy (±1e-3).
3. Grupa site'u wakancji w strukturze NV rozpoznana jako 3m (C3v).
4. Końcowa baza MO {a₁′, a₁, e_x, e_y}: C†SC = I (±1e-3).

## F4 — stany wieloelektronowe NV⁻

- Sześć elektronów: a₁′ podwójnie obsadzony i zamrożony, **4 elektrony aktywne** w {a₁, e_x,
  e_y}. `SlaterDeterminant` (spin-orbitale w ustalonej, udokumentowanej kolejności), stan jako
  kombinacja wyznaczników, gęstość aktywna i pełna, gęstość spinowa. Konfiguracje: a₁² e²
  (³A₂, ¹E, ¹A₁), a₁¹ e³ (³E, ¹E′). Konwencje stanów: Doherty i in. (2011) jak w F3.
- Mobjecty CE: schematyczny diagram poziomów (VB/CB, a₁, e w przerwie) z cytowanymi
  energiami, diagram obsadzeń (wzór: DS `OccupationDiagramPanel`), wyznaczniki w `MathTex`
  z częściami do podświetlania.
- Animacje: obsadzanie poziomów; przejście optyczne ³A₂ ↔ ³E podpisane jako **ZPL 1.945 eV**;
  ISC wyłącznie jako cytowany schemat przejść, bez szybkości.

Akceptacja:
1. Dla każdego pokazywanego stanu (³A₂ wszystkie m_s, ¹E oba składniki, ¹A₁, ³E wszystkie
   składniki, ¹E′ jeśli pokazywany), w jednostkach ħ = 1: ‖S²ψ − S(S+1)ψ‖ ≤ 1e-10
   i ‖S_zψ − m_sψ‖ ≤ 1e-10 (tryplet: S² = 2, singlet: 0).
2. ∫ gęstość aktywna = 4, ∫ gęstość pełna = 6 (±1e-3); ∫ gęstość spinowa ³A₂(m_s = +1) = 2,
   rozkład = |e_x|² + |e_y|² (±1e-3).
3. Stany wieloelektronowe ¹E i ³E: test podprzestrzeni jak F3.2 (oba składniki razem).
4. Każda energia na diagramie ma źródło w kodzie (Konwencje).

## F5 — kompozycja NV⁻ end-to-end

- Zależność `manim-sceneview` (D7). Jedno polecenie renderuje klipy GL (3D), potem scenę
  CE (Cairo) z `SceneView` (2D: wzory, diagramy).
- Scena: diament → sąsiedzi → wakancja + N → dangling bonds sp³ → SALC → diagram poziomów →
  wyznaczniki → stany → przejście optyczne (ZPL). Demo nr 1 z briefu, bez dynamiki
  wieloelektronowej.

Akceptacja:
1. Jedno polecenie daje pełny mp4 1080p.
2. Ponowny render daje identyczne klatki (hash).
3. Zdarzenia klipu GL i CE zgrane w granicy 1 klatki.
4. Próba prelegenta.

## F6 — Studio minimalne (D15, D6)

- Okno ImGui (imgui-bundle) z widokiem manimgl (wzór: ImGui z manimgl w manim-cue).
  Port z DS: outliner, właściwości obiektu (przycięte), ustawienia wiązań, katalog pierwiastków,
  mysz w viewporcie, undo (stos stanów).
- Wyjście: config YAML v1 (F0) — edycje domenowe, widoczność, wiązania, kolory, wielkości,
  orbitale na site'ach.

Akceptacja:
1. Otwórz POSCAR → zaznacz atomy myszą → ukryj/pokaż, wakancja, podstawienie, reguła wiązań,
   kolor/promień, orbital na site'cie → zapisz YAML.
2. `Crystal.from_config` na tym YAML daje tę samą scenę co w edytorze (te same gatunki,
   wakancje, ID, styl, orbitale).
3. Undo/redo każdej z operacji z pkt 1.

## Poza wycinkiem (świadomie)

WAVECAR/CUBE/CHGCAR, fonony, pasma, BZ, port 3D na OpenGL w CE, timeline, AI, Blender,
własny renderer, zewnętrzny pakiet teorii grup (D20), Studio poza edycją configu, szybkości
przejść (ISC, radiacyjne), dynamika wieloelektronowa.

## Do decyzji

- **Renderer gospodarza CE:** `SceneView` w CE wspiera dziś tylko Cairo. Gospodarz CE na
  Cairo do czasu portu (D3), czy rozszerzenie sceneview o renderer OpenGL CE wcześniej?
- Progi oznaczone „(propozycja)” w F1 i F2a.
- Kolejność F6: po F5 czy wcześniej, żeby configi z edytora zasilały demo NV⁻.
- Szacunki czasu faz.
