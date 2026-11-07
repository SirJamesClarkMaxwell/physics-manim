# physics-manim — PLAN

Dokument wewnętrzny. Decyzje: `SPEC.md`. Recenzje: `REVIEW-LOG.md`. Pierwszy pionowy wycinek:
**NV⁻ w diamencie** (D8), od razu w docelowym układzie silników (D3): gospodarz CE, 3D z manimgl
przez `SceneView`.

Zasady faz: zakres zamknięty, kryteria akceptacji niżej — nic poza nimi. Każda faza kończy się
czymś, co da się uruchomić (test, scena, film). Kod DS przepisujemy, nie projektujemy od nowa (D6).

**Kolejność (2026-11-07):** F0 → F0b → F1 → F6 → F2a → F3 → F4 → F5; F2b obok, nie blokuje. Studio
zaraz po F1, bo strukturę i to, co ma być renderowane, prelegent ustala w edytorze. Numery faz
zostają stałe (odwołania w `REVIEW-LOG.md`).

**Ogólność (D22):** w `src/` nic specyficznego dla NV⁻ — scena NV⁻ żyje w `examples/`. Każdy
ogólny klocek ma w akceptacji drugi przypadek, inny niż NV⁻.

**Budżety** (czas pracy agenta, bez prób prelegenta) są orientacyjne. Przy przekroczeniu
dwukrotnym — krótki raport stanu; praca idzie dalej, chyba że prelegent zatrzyma. Suma ~59 h,
ścieżka do pełnego filmu NV⁻ (bez F2b) ~55 h.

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
przyjęte przez prelegenta 2026-11-07. Gospodarz CE na rendererze Cairo (D3).

## F0 — rdzeń struktury (bez Manima)

Port `Domain/Crystal` + `Domain/Defects` na Python nad ASE/spglib.

- `core`: jednostki, dane pierwiastków (metadane naukowe z pymatgen, paleta i promienie
  wyświetlania z DS), provenance.
- `core` — **struktura wspólna dla wszystkich gałęzi (D22):** site'y o stabilnych ID (`int`,
  etykieta liczona); komórka i PBC per oś **niezależne** — obecność komórki nie włącza PBC,
  oś periodyczna wymaga komórki (molekuła = PBC wyłączone, pudełko zostaje; runda 2, #7);
  wakancja jako site bez atomu z `source_species` (DS `VacancySite`); edycje zwracające nowy
  stan; supercela `repeat` z mapowaniem ID: site `k·m + id` = site `id` rodzica w obrazie `k`,
  `m` = największe ID + 1 (obraz 0 zachowuje ID; runda 5, #3).
- Sąsiedzi i wiązania przez **wszystkie obrazy w promieniu odcięcia** (ASE `neighbor_list`),
  nie minimum image. Sąsiad = `(site_id, periodic_shift)`; wiązanie `(i, j, S) ≡ (j, i, −S)`,
  `i = j` dozwolone dla `S ≠ 0` (runda 2, #1). Reguły wiązań z portu `BondGenerator` (skala
  1.18, nadpisania per para, ręczne, ukryte; wiązania „geometryczne”, nie chemiczne).
- Wczytywanie przez ASE. Źródło w configu: ścieżka + sha256 + format (opcjonalny) + numer
  klatki (domyślnie ostatnia, jak `ase.io.read`; runda 2, #8).
- **Config YAML v1 (D18)** — jawny kontrakt: `schema_version`; źródło; supercela; **lista
  edycji domenowych po stabilnych ID** (wakancja, podstawienie); widoczność; reguły i wiązania
  ręczne; kolory/promienie; nazwane selekcje; rekordy orbitali. **Specyfikacja oddzielona od
  materializacji** (runda 2, #3): `base()` = źródło + supercela bez edycji, `structure()` =
  edycje zastosowane po kolei — scena może animować te same edycje od stanu bazowego.
- **Rekordy orbitali v1** (runda 2, #4; F0 tylko waliduje i zapisuje, liczy F2a): każdy ze
  stabilnym `id`. `hydrogenic` (site, n, l, m, `z_eff` opcjonalny); `hybrid` (site, `sp`/`sp2`/
  `sp3`, kierunek jawny: wektor kartezjański albo `towards: {site, shift}` — referencja
  zapisana, nie liczona na nowo z reguł sąsiadów); `combination` (lista `{orbital, coefficient}`,
  referencje tylko do wcześniejszych rekordów). Styl orbitalu: izowartość, kolory ±, widoczność.

Akceptacja:
1. Diament 3×3×3 (216 atomów) z POSCAR: dla site'u centralnego 1. powłoka = 4 sąsiadów
   w 1.545 Å (±0.001), 2. powłoka = 12 w 2.523 Å (±0.001).
2. Wakancja zachowuje ID i pozycję; ID pozostałych site'ów niezmienione po wakancji
   i podstawieniu.
3. Liczba wiązań w czystym diamencie 3×3×3 z PBC = 432; po wakancji 428.
4. Round-trip YAML na strukturze **po** wakancji i podstawieniu C→N: zapis → odczyt daje stan
   równy wejściowemu (gatunki, wakancje, ID, styl).
5. Rdzeń nie importuje `manim` ani `manimlib` — wymuszone regułą ruff `TID251`.
6. Ogólność: molekuła (ASE `molecule("CH4")`) — ten sam kod daje 4 wiązania C–H
   (1.090 Å ±0.001) i 1. powłokę C = 4 H; round-trip YAML jak w pkt 4.
7. Małe komórki: prymityw diamentu (2 atomy) — 4 wiązania 0–1 o różnych przesunięciach,
   1. powłoka = 4; łańcuch C z PBC tylko w osi x — wiązanie z własnym obrazem, brak wiązań
   w osiach y, z.
8. Molekuła w niezerowym pudełku z `pbc = False`: komórka zachowana, brak wiązań przez ściany,
   round-trip YAML.
9. `base()` to struktura bez edycji; zastosowanie edycji z configu po kolei daje `structure()`.
10. Rekordy orbitali: round-trip; referencja do nieistniejącego site'u albo orbitalu → błąd.

**Budżet:** ~6 h, raport przy 12 h.

**Wynik (2026-11-07): zamknięta.** Kryteria 1–10 w `tests/test_core.py`; razem 33 testy zielone.
Kod: `core/structure.py` (model, sąsiedzi, wiązania, `repeat`), `core/config.py` (YAML v1),
`core/elements.py` + `core/data/atom_styles.yaml` (style z DS). Odstępstwa od opisu wyżej:
promienie kowalencyjne z ASE (Cordero 2008 — te same wartości co w DS) zamiast pymatgen; bez
osobnego modułu jednostek (jednostki w docstringach i nazwach argumentów); provenance = sha256
źródła; supercela w rdzeniu, więc pakiet `solid_state` powstanie z pierwszą własną treścią.
Do hybrydy dodane `n` (powłoka walencyjna) — bez niego rekord nie wyznacza orbitalu.

## F0b — styl warstwowy i wiązania do wakancji (D23; przed F1)

- `core/style.py`: `Style` (kolor, promień, kształt, tryb, przezroczystość, widoczność; `None` =
  z warstwy niżej), warstwa stylu z kategoriami `species`, `vacancies`, `bonds`, `vacancy_bonds`,
  `sites` (tylko projekt), `orbitals` (tylko projekt), arkusz rozwiązujący styl site'u i wiązania.
- Domyślne pakietu jako plik w tym samym formacie co plik globalny i sekcja `style` configu.
- `Structure.vacancy_bonds(rules)`: wiązania wakancja–atom z promieniem pierwiastka źródłowego,
  te same reguły (`hidden`, nadpisania per para) co `bonds()`.

Akceptacja (po rundzie 3):
1. Kolejność: każda warstwa wnosi swoje pole, a konflikty **tego samego pola** rozstrzygają się:
   projektowy `default` > globalny pierwiastek, konkretny > `default` w warstwie, site >
   kategoria, `None` zachowuje wartość z niższego poziomu.
2. Plik globalny: `PHYSICS_MANIM_STYLE` z `~`; jawnie wskazany brakujący plik → błąd; brak pliku
   domyślnego → pusta warstwa; `sites`/`orbitals` w pliku globalnym → błąd. Zamrożony
   `global_style`: zmiana pliku globalnego nie zmienia stylu; pusty = wyłączony; round-trip.
3. Wiązania do wakancji: diament 3×3×3 — 4 po 1.545 Å (±0.001), po C→N: 3 do C i 1 do N,
   `hidden` usuwa, atom–atom nadal 428, diwakancja: 6 i żadnego między wakancjami; prymityw
   diamentu z wakancją — 4 obrazy, ukrycie jednego zostawia 3; łańcuch z PBC tylko w x — obie
   strony; wakancja bez źródła — tylko ręczne; ręczne między wakancjami → błąd.
4. `hidden` wygrywa z `manual` w obu metodach, także przy odwróconych końcach i przesunięciu.
5. Styl wiązania: `ends` daje połówki w kolorach końcowych stylów site'ów (z wakancją), projekt
   przywraca `ends` nad globalnym kolorem jednolitym; wiązanie z ukrytym końcem niewidoczne,
   wiązanie przez granicę z widocznymi końcami widoczne.
6. Nadpisanie site'u zostaje po zamianie atomu w wakancję (kolor, widoczność), tryb z kategorii.
7. Walidacja per kategoria: kształt, tryb, RGB, liczby skończone, bool, zakresy; `C-default`
   i nieposortowana para → błąd; to samo dla obiektów z Pythona; `orbitals.default` to zwykłe ID.
8. Round-trip YAML ze wszystkimi kategoriami; sekcja `style` w formacie z F0 nadal się wczytuje.
9. Domyślny kolor Si różny od O.
10. Gradienty i wzory (prośba prelegenta 2026-11-07): `gradient` i lista punktów dają poprawne
    punkty (t, RGB) w kierunku z D23 niezależnie od kolejności końców (`(a, b, S)` i `(b, a, −S)`
    dla C–N, C–C i atom–wakancja); interpolacja ze skokiem przy powtórzonym `t`; geometria wzorów
    (wyśrodkowane, krótkie wiązanie w całości, kropka o średnicy grubości); wzory tylko dla
    wiązań; lista z jednym kolorem → błąd; round-trip YAML.

**Budżet:** ~2 h, raport przy 4 h.

**Wynik (2026-11-07): zamknięta.** Kryteria w `tests/test_style.py`; razem 73 testy zielone.

## F1 — kryształ w manimgl + animacje semantyczne + B3 minimalne

- `physics_manim.gl.Structure` (mobject, kryształ i molekuła — D22): atomy, wiązania
  (dwukolorowe połówki jak w DS), ghost wakancji jako styl, etykiety; dostęp
  `structure.atom(id)`. `Structure.from_config(...)`. Wiązanie przez granicę komórki rysowane
  do pozycji obrazu (`periodic_shift`), bez rysowania atomu-obrazu (runda 2, #1).
- Animacje z własną choreografią (D16): `ShowNeighbors`, `CreateVacancy`, `Substitute`.
- **B1:** diament 5×5×5 (1000 atomów) + wiązania; rozdzielczość sfer zapisana w raporcie.
  Mierzone: czas budowy, fps podglądu w oknie, czas klatki renderu 1080p.
  Progi: budowa ≤ 5 s, podgląd ≥ 30 fps, render ≤ 1 s/klatkę. Przy porażce —
  instancjonowany mobject (dalej w Manimie, D4).
- **B3 minimalne:** klip GL z demo F1 w scenie CE (Cairo) przez `SceneView` + zdarzenie
  kontrolne CE (np. błysk) ustawione na czas zdarzenia w klipie.

Akceptacja:
1. Scena demo (diament → sąsiedzi → wakancja → N) renderuje się `manimgl -w` do mp4.
2. B1: pomiar w `reports/`, progi spełnione albo decyzja prelegenta.
3. B3: zdarzenie CE i zdarzenie w klipie GL zgrane w granicy 1 klatki (sprawdzone na klatkach
   wyjściowego mp4).
4. Próba prelegenta: każda z trzech animacji wygląda inaczej i czytelnie.
5. Styl z D23 w renderze (runda 4): gradient z przezroczystością, wzory dashed/dotted/dashdot
   dla obu kształtów (cylinder, line), gradient na wiązaniu do obrazu periodycznego liczony na
   całej długości — scena testowa i zrzut w `reports/`.

**Stan (2026-11-07): czeka na próbę prelegenta (F1.4).** Kod: `gl/structure.py` (`Structure`:
kształty sphere/cube/octahedron/tetrahedron, tryby, wiązania z gradientami i wzorami, opcja
`periodic_bonds`), `gl/animations.py` (`ShowNeighbors`, `CreateVacancy`, `Substitute`).
F1.1: `examples/f1_crystal.py` → mp4 1080p. F1.2: `reports/B1.md` — budowa 3.9 s, podgląd
257 kl/s, render 0.23 s/kl (wszystkie progi spełnione). F1.3: `reports/B3.md` — różnica GL–CE
0 klatek. F1.5: `reports/F1-bond-styles.png`. Zmiana domyślnych: C w kolorze szarym Jmol
(czarny z DS ginie na ciemnym tle Manima). manimgl 1.7.2: `--fps` się wysypuje (string), więc
klipy GL idą w domyślnych 30 kl/s. `manim-sceneview` przypięty do `ae30c73` (D7).

**Budżet:** ~8 h, raport przy 16 h.

## F1b — uwagi prelegenta do animacji i animacje budowy (2026-11-07)

Po obejrzeniu dema NaCl:
- `ShowNeighbors` wolniej (2.5 s na powłokę, atom po atomie) i tylko sąsiedzi faktycznie
  narysowani (bez obrazów periodycznych i ukrytych site'ów); fala opcjonalna (`wave=True`).
- Wakancja w stylu usuniętego pierwiastka, przezroczysta, z przerywanym obrysem i opcjonalną
  etykietą LaTeX (D23).
- `Substitute(how=...)`: `ring` (dotychczasowy), `morph` (kolor i promień), `fade` (zanik i
  pojawienie wzdłuż `direction`, domyślnie +z).
- Nowe: `GrowSupercell(structure, reps)` i `BuildFromBasis(structure, origins, lattice)` z
  `core.lattice.from_lattice` (sieć + baza, opcjonalne przycięcie do skończonego klastra).
- Animacje są właścicielem całego obiektu `Structure` (manimgl dodaje do sceny mobject animacji;
  grupa z części rozbijała strukturę w liście sceny); pomocnicze obiekty (pierścień, sieć) są
  tymczasowymi częściami struktury.
- Etykiety: manimgl 1.7.2 woła `latex -no-pdf`, czego MiKTeX nie przyjmuje — etykiety
  kompilujemy sami tym samym preambułem (`latex` → DVI → `dvisvgm`).

Akceptacja:
1. `examples/f1_nacl.py`: `NaClDefect` (budowa z bazy, sąsiedzi, wakancja, trzy warianty
   podstawienia) i `NaClSupercell` renderują się do mp4 1080p.
2. Po każdej animacji kryształ jest w scenie jednym obiektem (sprawdzone w renderze).
3. Testy: `from_lattice` (podręcznikowy sześcian NaCl: 14 Na + 13 Cl, 54 wiązania; diament
   z fcc + bazy równy ASE), zamiana modelu przy superkomórce, wakancja z obrysem i etykietą,
   dziedziczenie stylu wakancji, etykiety `auto`.
4. Próba prelegenta (razem z F1.4).

## F1c — druga próba prelegenta (2026-11-07)

Uwagi po obejrzeniu filmów F1b:
1. `BuildFromBasis`: rysowane tylko punkty sieci we fragmencie kryształu (prostopadłościan
   wokół narysowanych atomów i punktów, które zachowały całą bazę); atomy, których punkt leży
   poza nim, rosną w miejscu. Wektory sieci jako strzałki 3D (walec + stożek) z narysowanego
   punktu, grot na punkcie sieci — płaska strzałka manimgl z boku wyglądała jak kreska.
2. `Substitute(how="fade")`: zanik i pojawienie zachodzą na siebie (`lag_ratio`, domyślnie
   0.25, 0 = naraz); domyślny czas 1.2 s (`ring` 2.5 s, `morph` 2 s).
3. `ShowNeighbors`: 1.5 s na powłokę (było 2.5).
4. `GrowSupercell`: wiązania przychodzą z kopią komórki — wewnętrzne wsuwają się razem z nią,
   łączące z kopiami już obecnymi pojawiają się, gdy ląduje; wiązania przez brzeg superkomórki
   na końcu.
5. `CreateVacancy(how=…, bonds=…)`: `how` = `lift` (atom odlatuje, potem wakancja), `together`
   (atom odlatuje, a wakancja pojawia się w tym samym czasie), `morph` (atom przechodzi
   w wakancję w miejscu); `bonds` = `regrow` / `together` / `morph` analogicznie, domyślnie para
   do `how`.
6. Kolejność rysowania: manimgl nie sortuje po głębokości, więc część przezroczysta (także przy
   zerowej nieprzezroczystości) zasłania to, co narysowane po niej. `Structure` trzyma części
   przezroczyste na końcu listy; w czasie animacji kolejność to: sieć, statyczne
   nieprzezroczyste, zmieniane, pomocnicze, statyczne przezroczyste; sieć `BuildFromBasis`
   przy wygaszaniu idzie na koniec.
7. Na później (F6): widok edytora rysuje manimgl — ten sam `gl.Structure` co render.

Akceptacja:
1. `examples/f1_nacl.py`: `NaClDefect`, `NaClVacancies` (trzy warianty wakancji) i
   `NaClSupercell` renderują się do mp4 1080p; kryształ po każdej animacji jest jednym obiektem.
2. Testy (w prawdziwej `Scene` bez okna): każda para `how` × `bonds` kończy się wakancją
   bez pozostałości, kryształ jednym obiektem; `regrow` bez nakładania; obrys przy `morph`
   obraca się z kamerą; `fade` z oboma atomami naraz; kopia superkomórki z własnymi
   wiązaniami, połączenia dopiero po lądowaniu; 14 punktów sieci w sześcianie NaCl, baza bez
   atomu w punkcie sieci, strzałki z narysowanego punktu; części przezroczyste na końcu, także
   w czasie animacji (runda 6).
3. Próba prelegenta.

## F1d — trzecia próba prelegenta (2026-11-07)

Uwagi po obejrzeniu filmów F1c:
1. Punkty sieci w `BuildFromBasis` opcjonalne, domyślnie wyłączone (`points=False`); bez nich
   atomy rosną ze swojego środka, nadal punkt sieci po punkcie.
2. Wektory sieci to osobna animacja `ShowLatticeVectors(structure, lattice, origin)`: płaskie
   strzałki 2D obracane wokół własnej osi do kamery, rosną od początku i chowają się do niego
   (albo zostają: `keep=True`). Autor sceny decyduje, kiedy i czy je pokazać.
3. Części animacji jako parametr: `BuildFromBasis(atom_animation=…, bond_animation=…)`,
   `GrowSupercell(bond_animation=…)` — wywoływalne `mobject → Animation`, więc klasa animacji
   (`FadeIn`, `GrowFromCenter`) też działa. Domyślnie wiązania: `GrowFromCenter`, także dla
   wiązań dokujących kopii (runda 7).
4. Migotanie wiązań (wakancja `lift`/`together`, podstawienie `fade`): przyczyną była kolejność
   rysowania części przezroczystych (manimgl zapisuje głębokość także przy zerowej
   nieprzezroczystości). Reguła: części zostające rysowane w kolejności, jaką będą miały po
   zmianie (nieprzezroczyste wiązania, nieprzezroczyste site'y, przezroczyste wiązania,
   przezroczyste site'y; zmieniająca się część według tego, w co się zmienia), potem
   pomocnicze, na końcu części znikające całkiem — niewidoczne nikogo nie zasłaniają, więc ich
   usunięcie nie zmienia obrazu (runda 7).
5. `GrowSupercell`: kopie przylatują z zewnątrz (`distance`, ułamek przesunięcia kopii)
   i dokują; ich wiązania są od początku przyczepione do obu atomów i rozciągają się
   (`_Follow`: kształt wiązania rozciągnięty wzdłuż osi i obrócony na odcinek między bieżącymi
   środkami atomów, grubość bez zmian).
6. Strona postępów: kod sceny przy każdym demie i zwijane aktualizacje.

Akceptacja:
1. `NaClDefect` (budowa bez punktów, potem wektory), `NaClVacancies`, `NaClSupercell` do mp4
   1080p; kryształ jednym obiektem po każdej animacji.
2. Testy: punkty domyślnie wyłączone; `atom_animation`/`bond_animation` wywołane dla każdej
   części (też w `GrowSupercell`); strzałki rosną od początku, grot na punkcie sieci,
   płaszczyzna strzałki zawiera wektor, a jej szerokość leży w poprzek linii wzroku; nowe
   wiązania przed wygaszanymi; wiązania kopii widoczne w trakcie dokowania i łączą bieżące
   środki atomów; obraz ostatniej klatki = obraz po animacji (0 pikseli) dla 9 par wakancji,
   3 podstawień obok wakancji, `keep=True` i `keep_points=True` (runda 7).
3. Próba prelegenta.

## F1e — czwarta próba prelegenta: prostsze sceny (2026-11-07)

Uwagi po obejrzeniu filmów F1d:
1. Superkomórka: kopie znowu wysuwają się z komórki już widocznej na ekranie (jak w F1c), a ich
   wiązania idą z nimi. Wiązanie do atomów, które zostają, jest przyczepione do obu i
   rozciąga się z atomu pozostającego w miejscu, gdy kopia się oddala; dopóki końce się
   krzyżują, nie ma długości. `bond_animation` domyślnie `FadeIn`.
2. Wakancja: wiązania nie znikają, żeby potem wrócić. Domyślnie `how="morph"`,
   `bonds="morph"`: atom przechodzi w wakancję, a wiązania w przerywane, w miejscu. Atom
   i wiązania zmieniają się równolegle przez całą animację. `lift` zostaje jako wariant:
   atom wewnątrz kryształu jest zasłonięty, dopóki nie minie sąsiadów, i wyglądał jak błysk.
   `ring` w podstawieniu: pierścień rozchodzi się od atomu i gaśnie, zamiast wpadać z daleka
   (`FadeIn(scale=…)` w manimgl zaczyna od obiektu powiększonego). Domyślne podstawienie:
   `morph`.
3. Mniej pracy w scenie: sieć i bazę wylicza biblioteka.
   - `core.lattice.closed_cell(model)`: komórka jak w podręczniku — atomy na ścianach,
     krawędziach i narożnikach powtórzone na przeciwległych (tylko wzdłuż osi periodycznych);
     klaster z zachowaną komórką.
   - `core.lattice.primitive_vectors(model)`: trzy najkrótsze wektory generujące sieć
     (spglib: czyste translacje komórki), z preferencją składowych nieujemnych.
   - `core.lattice.basis_origins(model)`: punkt sieci każdego site'u; site'y różniące się
     o translację sieci to ten sam atom bazy, wakancja liczy się jako usunięty atom.
   - `core.Structure.centre()`, `nearest(position, species)`.
   - `gl.Structure.from_ase(atoms, closed=…, style=…)`; `style` = warstwa projektu nad
     pakietową i globalną (D23), `sheet` zastępuje cały stos.
   - `BuildFromBasis(crystal)` i `ShowLatticeVectors(crystal)` bez dodatkowych argumentów:
     punkty sieci i wektory prymitywne z kryształu, strzałki z zajętego punktu sieci
     o najmniejszych x, y, z.
   Scena NaCl to teraz `Structure.from_ase(bulk(...), closed=True, style=STYLE)` i wywołania
   animacji; bez wektorów, bazy, zakresu punktów i filtra sześcianu.
4. Błąd znaleziony przy okazji: `_Follow` z animacją, która nie zmienia punktów (`FadeIn`:
   manimgl blokuje dane wspólne dla stanu początkowego i końcowego), kumulował przesunięcie
   z klatki na klatkę. Teraz każda klatka zaczyna od kształtu narysowanego przez animację.
5. Testy: fixture izolujący styl globalny ustawia pusty `XDG_CONFIG_HOME` (jawnie wskazany
   plik musi istnieć — D23).
6. Runda 8: sieć liczona na pełnej komórce pomocniczej (osie nieperiodyczne → wektor próżni),
   więc slab i łańcuch dają 2 i 1 wektor; porównania pozycji w Å; redukcja Niggliego;
   `closed_cell` bez duplikatów; `style` tylko nazwany.

Akceptacja:
1. `NaClDefect`, `NaClVacancies`, `NaClSupercell` do mp4 1080p; kryształ jednym obiektem;
   wykrywacz błysków (piksele, które pojawiają się na jedną klatkę) nic nie zgłasza przy
   wakancji.
2. Testy: `closed_cell` (NaCl 27 jonów i 54 wiązania; diament 18; slab bez powtórzeń wzdłuż
   osi nieperiodycznej), `primitive_vectors` (fcc, bcc, hcp — objętość komórki prymitywnej),
   `basis_origins` (NaCl, diament; wakancja zachowuje punkt), scena z `from_ase` bez
   ustawień (grupy punktów sieci, wektory fcc z narożnika), `style` albo `sheet`; kopia
   superkomórki startuje na komórce, wiązania przyczepione, bez długości, gdy końce się
   krzyżują; slab (z wektorem próżni i bez), komórka skośna, atom przy krawędzi komórki,
   offset przez wiele komórek, sprzeczne obsadzenie w `closed_cell` (runda 8).
3. Próba prelegenta.

## F6 — Studio minimalne (D15, D6; zaraz po F1)

- Okno ImGui (imgui-bundle) z widokiem manimgl (wzór: ImGui z manimgl w manim-cue). Widok
  rysuje ten sam `gl.Structure` co render, więc podgląd w edytorze wygląda jak film (uwaga
  prelegenta 2026-11-07).
  Port z DS: outliner, właściwości obiektu (przycięte), ustawienia wiązań, katalog pierwiastków,
  mysz w viewporcie, undo (stos stanów).
- Wejście: dowolny plik struktury czytany przez ASE (POSCAR, CIF, XYZ, …), kryształ albo
  molekuła; format i wybrana klatka zapisywane w configu (runda 2, #8).
- Wyjście: config YAML v1 (F0) — edycje domenowe, widoczność, wiązania, kolory, wielkości.
  Panel orbitali dochodzi w F2a.

Akceptacja:
1. Otwórz POSCAR → zaznacz atomy myszą → ukryj/pokaż, wakancja, podstawienie, reguła wiązań,
   kolor/promień → zapisz YAML.
2. `Structure.from_config` na tym YAML daje tę samą scenę co w edytorze (te same gatunki,
   wakancje, ID, widoczność, styl).
3. Undo/redo każdej z operacji z pkt 1.
4. Ogólność: to samo dla molekuły z pliku XYZ (bez siatki).

**Budżet:** ~12 h, raport przy 24 h.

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
- Hybrydy z kierunków podanych jawnie albo wyliczonych z sąsiadów / wakancji (D22: to samo
  API dla NV⁻ i dla CH4). Hybryda kierunkowa h = a·s + b·p(u) (sp³: a = ½, b = √3/2) wskazuje
  dokładnie u; dla nietetraedrycznych kierunków nie jest ortogonalna do pozostałych —
  ⟨hᵢ|hⱼ⟩ = a² + b²·uᵢ·uⱼ trafia do S i LCAO to uwzględnia; bez cichej ortogonalizacji
  (runda 2, #5).
- Studio (F6): panel orbitali na site'cie (rekordy v1 z F0), zapis w YAML; stos undo
  obejmuje orbitale (runda 2, #6).

Akceptacja:
1. ∫R_nl² r² dr = 1 (±1e-6) dla C i N 2s, 2p.
2. Zgodność z próbkami DS (C, N; 2s, 2p) po wyrównaniu jednostek (Å) i znaku:
   max|ΔR| ≤ 1e-4 · max|R| (tolerancja absolutna — obejmuje otoczenie węzła 2s).
3. Hybrydy sp³ w kierunkach tetraedrycznych ortonormalne (±1e-6), kąty między osiami
   109.47° (±0.01°); w odkształconej geometrii macierz Grama = a² + b²·uᵢ·uⱼ (±1e-6).
4. Baza orbitali końcowych: C†SC = I (±1e-3 na siatce).
5. Mesh kuli o środku poza początkiem układu, na siatce o różnych krokach osi: pole powierzchni
   w granicy 1% od 4πR².
6. Interpolacja: norma = 1 (±1e-3) dla t ∈ {0, 0.25, 0.5, 0.75, 1}; końce o przeciwnych fazach
   nie przechodzą przez funkcję zerową; norma zerowa daje błąd.
7. B2: zrzuty 4 widoków w `reports/` + ocena prelegenta.
8. Pomiar **pełnej aktualizacji klatki** (pole + mesh + normalne + przesłanie + render) dla
   siatki 64³ i 4 orbitali w `reports/`. Próg: render offline ≤ 1 s/klatkę.
9. Scena demo: sp³ powstaje z 2s + 2p, σ/σ* z dwóch sp³ — render mp4.
10. Ogólność: hybrydy sp³ węgla w CH4 wyliczone z sąsiadów wskazują na 4 H (kąt ≤ 0.01°).
11. Orbital ustawiony w Studio → YAML → `Structure.from_config` pokazuje ten sam orbital:
    te same rekordy (współczynniki, orientacja) i wartości pola w punktach kontrolnych (±1e-6).
12. Undo/redo dodania, zmiany i usunięcia orbitalu w Studio, także po wakancji/podstawieniu.

**Budżet:** ~12 h (B2 2 h, orbitale atomowe i LCAO 2 h, mesher 3 h, interpolacja i animacje
2 h, panel Studio 2 h, pomiar 1 h), raport przy 24 h.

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

**Budżet:** ~4 h, raport przy 8 h.

## F3 — teoria grup, minimum (D20)

- Operator rzutowy ogólny (D22): dowolna grupa punktowa podana jako operacje + tablica
  charakterów (tablice jako dane; na start C3v i Td).
- Grupa site'u, także pustego (runda 2, #2): operacje (R, t) ze spglib dla struktury z defektem
  (baza krystalograficzna); stabilizator punktu q: R·q + t − q ∈ Z³, różnica po zaokrągleniu
  przeliczona na Å, tolerancja 1e-3 Å; rotacje kartezjańskie R_c = Lᵀ·R·L⁻ᵀ (wiersze L =
  wektory siatki); symbol grupy przez `spglib.get_pointgroup`. Testy na idealnych,
  nierelaksowanych strukturach z jawną supercelą.
- NV⁻: reprezentacja na bazie {σ_N, σ_C1, σ_C2, σ_C3}; podprzestrzenie A1 (dwie kopie) i E.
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
5. Ogólność: ten sam kod dla wakancji w czystym diamencie — grupa site'u -43m (Td),
   Γ_σ = A1 ⊕ T2, testy podprzestrzeni jak w pkt 2.

**Budżet:** ~5 h, raport przy 10 h.

## F4 — stany wieloelektronowe NV⁻

- `SlaterDeterminant` ogólny: N elektronów w M orbitalach przestrzennych (D22).
- NV⁻: sześć elektronów, a₁′ podwójnie obsadzony i zamrożony, **4 elektrony aktywne** w {a₁, e_x,
  e_y}. Spin-orbitale w ustalonej, udokumentowanej kolejności, stan jako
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
5. Ogólność: 2 elektrony w 2 orbitalach przestrzennych — S² na pełnej przestrzeni
   6 wyznaczników ma wartości własne 2 (×3) i 0 (×3) (±1e-10).

**Budżet:** ~6 h, raport przy 12 h.

## F5 — kompozycja NV⁻ end-to-end

- Zależność `manim-sceneview` (D7). Jedno polecenie renderuje klipy GL (3D), potem scenę
  CE (Cairo) z `SceneView` (2D: wzory, diagramy).
- Scena: diament → sąsiedzi → wakancja + N → dangling bonds sp³ → SALC → diagram poziomów →
  wyznaczniki → stany → przejście optyczne (ZPL). Demo nr 1 z briefu, bez dynamiki
  wieloelektronowej. Struktura, widoczność, styl i orbitale z configu YAML zapisanego w Studio;
  scena startuje od `base()` i animuje edycje configu po kolei (runda 2, #3).

Akceptacja:
1. Jedno polecenie daje pełny mp4 1080p.
2. Ponowny render daje identyczne klatki (hash).
3. Zdarzenia klipu GL i CE zgrane w granicy 1 klatki.
4. Próba prelegenta.
5. Część strukturalna filmu czyta config YAML zapisany w Studio: pierwsza klatka = `base()`
   (czysty diament), koniec części strukturalnej = `structure()`; w `src/` brak kodu
   specyficznego dla NV⁻ (scena w `examples/`).

**Budżet:** ~6 h, raport przy 12 h.

## Poza wycinkiem (świadomie)

WAVECAR/CUBE/CHGCAR, fonony, pasma, BZ, port 3D na OpenGL w CE, timeline, AI, Blender,
własny renderer, zewnętrzny pakiet teorii grup (D20), Studio poza edycją configu, szybkości
przejść (ISC, radiacyjne), dynamika wieloelektronowa, renderer OpenGL w CE (razem z portem 3D).
