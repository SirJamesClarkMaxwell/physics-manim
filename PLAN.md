# physics-manim — PLAN

Dokument wewnętrzny. Decyzje: `SPEC.md`. Recenzje: `REVIEW-LOG.md`. Pierwszy pionowy wycinek:
**NV⁻ w diamencie** (D8), od razu w docelowym układzie silników (D3): gospodarz CE, 3D z manimgl
przez `SceneView`.

Zasady faz: zakres zamknięty, kryteria akceptacji niżej — nic poza nimi. Każda faza kończy się
czymś, co da się uruchomić (test, scena, film). Kod DS przepisujemy, nie projektujemy od nowa (D6).

**Kolejność (2026-11-08):** F0 → F0b → F1 → F6 → F6b → F6c → F6d → F2a → F3 → F4 → F5; F2b obok, nie
blokuje. Studio zaraz po F1, bo strukturę i to, co ma być renderowane, prelegent ustala w
edytorze; F6b (obszary ukrywania, D24) zaraz po nim, na prośbę prelegenta. Numery faz zostają
stałe (odwołania w `REVIEW-LOG.md`).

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

Ustalenia (2026-11-07, po spike'u):
- **Jeden proces, wspólny kontekst GL.** Kamera manimgl (`SharedCamera`) tworzy kontekst
  moderngl na kontekście okna ImGui (`moderngl.create_context()`), rysuje do własnego FBO,
  a ImGui pokazuje teksturę tego FBO bez kopii przez CPU (spike: NaCl 27 jonów, ~1000 kl/s).
  Bez procesu-robota jak w manim-cue — edytor nie odtwarza scen, tylko rysuje strukturę.
  Widok to `gl.Structure.from_config(config)` z tym, co robi `ThreeDScene.add` (depth test,
  `set_flat_stroke(False)`) i z kamerą o ustawieniach sceny filmowej (`film_camera`: tło,
  rozdzielczość i MSAA z konfiguracji manimgl). Testy pikselowe: widok = `ThreeDScene` z tym
  samym configiem (0 px, kontekst standalone) i widok po round-trip YAML = widok edytora;
  w prawdziwym oknie (`tools/studio_acceptance.py`) obraz z kontekstu okna = `ThreeDScene`
  (0 px albo pojedyncze piksele krawędzi MSAA o 1 poziom). `render()` przywraca powiązane
  wcześniej FBO i viewport (runda 9, #1).
- **Pakiet `physics_manim.studio`:** `document.py` bez GUI i bez Manima (zakaz importu jak
  w rdzeniu): `Document` = lista stanów `SceneConfig` + indeks (undo/redo = ruch po liście,
  nowa edycja po undo ucina gałąź redo); edycje to funkcje `SceneConfig → SceneConfig`
  (ukryj/pokaż, wakancja, podstawienie, przywrócenie, styl w tabeli warstwy projektu,
  skala wiązań globalna/para, ukryte/ręczne wiązania, format i klatka źródła).
  Przeciąganie suwaka/koloru: `show` (podgląd bez kroku historii), `commit` po puszczeniu
  myszy = jeden krok undo. `viewport.py`: kamera, przebudowa, rzut jak
  `emit_gl_Position.glsl`, wybór myszą: promień z kamery przecinany z otoczką wypukłą
  narysowanej bryły site'u (kula, wielościan; siatka liczona jak pełna), najbliższe wejście
  wygrywa (runda 9, #2); orbit/pan/zoom.
  `app.py`: panele ImGui.
- **Mysz jak w DS:** środkowy przycisk = obrót, Shift + środkowy = przesunięcie, kółko =
  zoom, Alt + lewy = obrót (touchpad), lewy klik = wybór (Ctrl przełącza, Shift dodaje).
  Klawisze: Ctrl+Z/Ctrl+Y, Ctrl+S, H/Alt+H (ukryj/pokaż wszystko), Delete = wakancja, Esc.
- Pokazanie site'u zdejmuje jego nadpisanie `visible`; jawne `visible: true` tylko, gdy
  niższa warstwa go ukrywa.
- Układ okresowy (katalog pierwiastków): `core.elements.table_position(z)`.
- **ID są indeksami pliku (runda 9, #3–#5).** Zmiana klatki odrzucona, gdy config odwołuje się
  do site'ów (edycje, style site'ów, wiązania, selekcje, orbitale), a nowa klatka ma pod tymi
  ID inne pierwiastki. Superkomórki studio nie zmienia (numeracja obrazów przesunęłaby edycje);
  ustawia się ją w YAML, `validate` wymaga trzech dodatnich liczb całkowitych.
- `BondRules`: skala globalna i par dodatnia i skończona (runda 9, #6); klucze wiązań
  porównywane kanonicznie w obu kierunkach (#7).
- Wartości z widżetów zaokrąglane do 4 miejsc (ImGui liczy we float32).
- Runda 10: krok undo należy do kontrolki (przeciąganie innej kontrolki albo inna edycja
  zamyka poprzednie jako osobny krok); niezapisane zmiany przy otwieraniu pliku i zamykaniu
  okna → modal Zapisz/Odrzuć/Anuluj (`confirm_exit` hello_imgui); widok, którego nie da się
  zbudować, nie udaje aktualnego (przyciemniony, bez wyboru myszą); `Viewport` renderuje
  i czyta we własnym kontekście GL; źródło zapisywane względem YAML także przez `..`.
- `tools/studio_acceptance.py` (ImGui Test Engine w prawdziwym oknie): sukces tylko, gdy
  test doszedł do ostatniego kroku i nie ma porażek; okno zamyka się po teście także po
  błędzie. Funkcja testu biegnie w wątku silnika testów, więc praca GL idzie do kolejki
  wykonywanej w wątku głównym.

Akceptacja:
1. Otwórz POSCAR → zaznacz atomy myszą → ukryj/pokaż, wakancja, podstawienie, reguła wiązań,
   kolor/promień → zapisz YAML.
2. `Structure.from_config` na tym YAML daje tę samą scenę co w edytorze (te same gatunki,
   wakancje, ID, widoczność, styl).
3. Undo/redo każdej z operacji z pkt 1.
4. Ogólność: to samo dla molekuły z pliku XYZ (bez siatki).

**Budżet:** ~12 h, raport przy 24 h.

## F6b — obszary ukrywania (D24; port `SceneHideVolume` z DS)

1. `core/volumes.py` (bez Manima): `HideVolume` — `name`, `kind` (sphere, box, cylinder),
   `frame` (`angstrom`, `fractional`), `center`, `anchor` (ID site'ów; tylko `angstrom`; przy
   kotwicy `center` zabroniony, środek to średnia pozycji), `rotation` (stopnie, XYZ jak
   w DS), wymiary per kształt (`radius`; `half_sides`; `radius` + `half_height`; ≥ 0),
   `invert`, `active`, `start` (wartości graniczne animacji: nadpisania `center` — nie przy
   kotwicy —, `rotation` i wymiarów). Walidacja przy tworzeniu. `covered(structure, volumes)`
   → ID site'ów pod maską; granica należy do wnętrza; wymiar zero = obszar pusty (kula
   rosnąca od zera nic nie ukrywa na starcie, także site'u w środku). `fractional` wymaga
   komórki pełnego rzędu (slab z zerowym wektorem → błąd; `angstrom` działa).
2. Config YAML v1: sekcja `hide_volumes` (lista; nazwy unikalne; `anchor` istnieje;
   `fractional` wymaga komórki). Kotwice należą do referencji chronionych przy zmianie
   klatki (F6, runda 9 #4).
3. `gl.Structure`: site pod maską nie jest rysowany (jak `visible: false`, razem z wiązaniami);
   `from_config` przekazuje obszary. Obrys obszaru (krawędzie: prostopadłościan 12, walec
   dwa okręgi i 4 tworzące, kula trzy koła wielkie) jako osobny mobject.
4. `gl.animations.MoveHideVolume(structure, name, start=None, appear=FadeIn,
   disappear=FadeOut, fade=0.15, show_outline=False)` (`appear`/`disappear`: klasa animacji
   albo `mobject → Animation`). Kontrakt (runda 10):
   - **Stan początkowy:** struktura ma już pokazywać obszar w stanie `start`
     (`Structure.from_config(config, start=True)`); inna maska → `ValueError`, bez skoku.
   - **Czas:** parametry obszaru (środek, obrót, wymiary) liniowo między `start` a stanem
     zapisanym, w funkcji `rate_func(α)` animacji (domyślnie `smooth`; może się cofać).
     Zdarzenia liczone w czasie α z próbek co 1/1000 animacji: przejście krótsze niż próbka
     ginie (granica świadoma, w docstringu).
   - **Widoczność wynikowa:** zdarzenie tylko przy zmianie widoczności site'u = styl ∧ brak
     pokrycia przez którykolwiek aktywny obszar (także inne niż animowany); wiązanie: oba
     końce widoczne ∧ styl wiązania.
   - **Każde przejście osobno:** site może zniknąć i wrócić; animacja jednego zdarzenia trwa
     `fade` czasu (wyśrodkowana na chwili przejścia), skrócona tak, by nie nachodziła na
     następne zdarzenie tego samego site'u. Po końcu struktura = `from_config(config)`.
5. Studio: panel obszarów — dodaj (kula/prostopadłościan/walec) w środku zaznaczenia i
   zakotwiczony w nim, edycja wymiarów, środka, obrotu, `invert`, `active`, „zapisz jako start
   animacji”; obrys w widoku; undo; YAML.
6. Przykład: NaCl — klaster wokół wakancji wycięty kulą (`invert`) i animacja kurczenia kuli;
   drugi przypadek: molekuła albo slab przycięty prostopadłościanem.

Zrobione (2026-11-07):
- `gl.Structure` trzyma definicje obszarów (`volumes`, ze `start`) i ich bieżące stany
  (`volume_states`, maska z nich); `start_volumes=True` / `from_config(start=True)` — stan
  początkowy; `replace_model(model, states)`; `volume_outline`.
- `MoveHideVolume` planuje zdarzenia w `begin()` (więc `rate_func` z `Scene.play` działa);
  każdy obiekt ma własny `_Timeline` (manimgl `Succession` dzieli czas po równo); części
  niewidoczne w danej klatce rysowane na końcu (przezroczyste piszą głębię); kończy tam,
  gdzie zostawia go `rate_func(1)`.
- Części tworzone po dodaniu struktury do sceny dostają jej test głębi (`match_scene`), także
  w innych animacjach (wakancja, podstawienie).
- Studio: panel „Volumes” (dodaj wokół zaznaczenia, wymiary, środek, obrót, odwrócenie,
  włącz/wyłącz, „Use these values as the start”, usuń), podgląd stanu startowego, obrys jako
  nakładka ImGui (nie trafia do obrazu filmu), w outlinerze „(in a volume)”.
- Przykłady `examples/f6b_volumes.py`: `NaClCluster`, `DiamondLayer` (ułamki komórki, bez
  wiązań periodycznych); detektor błysków: 0 (bez obrysu; cienki obrys w ruchu detektor liczy
  jako błyski).

Akceptacja:
1. Testy rdzenia: każdy kształt, `invert`, `active`, obrót, `fractional` (komórka skośna),
   kotwica, granica; molekuła bez komórki (`angstrom` działa, `fractional` → błąd).
2. YAML round-trip; błędy walidacji (nieznany kształt, ujemny wymiar, kotwica bez site'u).
3. Maska nie zmienia stylu: pokaż wszystko (Alt+H) nie odsłania site'ów pod maską; wyłączenie
   `active` odsłania.
4. Animacja: pierwsza klatka = struktura w stanie `start`, ostatnia = struktura po
   zmianie (testy pikselowe); site'y znikają w kolejności mijania przez granicę (test
   czasów); przejście tam i z powrotem (kula przesuwa się przez atom, maski na końcach
   równe); nieliniowy `rate_func`; dwa nakładające się obszary, ukrycie stylem i wiązanie
   z wciąż ukrytym końcem nie wywołują pojawienia się.
5. Studio: dodanie i edycja obszaru, undo/redo, zapis; obraz z YAML = edytor.
6. Próba prelegenta.

**Budżet:** ~10 h, raport przy 20 h.

## F6c — pierwsza próba studia przez prelegenta (2026-11-07/08)

Uwagi prelegenta po pierwszym uruchomieniu (`physics-studio examples/data/nacl.yaml`): FPS
spada do 4–8 („absolutnie nie akceptowalne”, najpierw profilowanie); styl UI jak w DS;
zaznaczanie wiązań i obszarów; układ okresowy jak w DS (inne kolory); gizmo, narzędzia
zaznaczania, etykiety wiązań jak w DS; obszar wyśrodkowany na wybranych atomach; obraz manima
na całe okienko, a potem kadr edytora w scenie filmowej. Kolejność pracy jak niżej.

1. **Pomiar (`tools/studio_profile.py`).** Prawdziwe okno studia, silnik testów ImGui, vsync
   i usypianie wyłączone; fazy: ruch myszy nad widokiem, obrót, zaznaczony atom, otwarty
   edytor obszaru, przeciąganie suwaka (promień obszaru, kolor i promień gatunku, skala
   wiązań). Wynik: mediana i p95 odstępu klatek na fazę, ms na panel; `--cprofile`.
   Pomiar wyjściowy (NaCl 64 jony + kula, 1600×960, RTX 4060): ruch/obrót ~11 ms
   (≈90 kl/s), **przeciąganie 220–310 ms (3–5 kl/s)** — każda klatka przebudowuje całą
   strukturę (`Sphere`/`Line3D` liczą siatkę w Pythonie, 1,7 ms na kulę), a obrys wakancji
   z updaterem oznacza co klatkę całą strukturę jako zmienioną (manimgl czyta wtedy dane
   wszystkich 492 brył).
   **Cel:** mediana ≤ 16,7 ms (60 kl/s) w każdej fazie, także przy przeciąganiu; p95 ≤ 33 ms.
   Narzędzie kończy się kodem 1, gdy cel nie jest spełniony.
2. **Wydajność.** (a) Bryły z szablonu: kula i walec liczone raz na rozdzielczość, części to
   kopie z przekształceniem (ten sam obraz; dotyczy też filmów). (b) Widok przebudowuje tylko
   części, których dane wejściowe się zmieniły (site: site, styl, etykieta, maska; wiązanie:
   wiązanie, styl, kolory, końce, maska); wynik = budowa od zera (test pikselowy).
   (c) Billboardy (obrys, etykieta) nie ruszają punktów, gdy kamera stoi. (d) Widok nie
   rysuje klatki ponownie, gdy ani kamera, ani struktura się nie zmieniły. (e) Rzut
   wektorowo, raz na klatkę; wybór pod kursorem tylko po ruchu myszy albo kamery; obrys
   obszaru liczony raz na stan.
3. **Obraz na cały panel.** Kamera edytora przyjmuje proporcje i rozdzielczość panelu
   (rozmiar FBO = panel × skala DPI); ramka filmu 16:9 rysowana jako nakładka (co trafi do
   filmu). Nakładki (obrysy, okręgi) przycięte do obrazu.
4. **Zaznaczanie wiązań i obszarów.** Klik w wiązanie (promień z kamery przecięty z walcem)
   i w obrys obszaru (odległość od rzutu krawędzi w pikselach), także z outlinera (sekcje
   „Bonds” i „Volumes”). Delete na wiązaniu = ukryj wiązanie, na obszarze = usuń obszar.
   Właściwości pokazują zaznaczony rodzaj.
5. **Obszar na wybranych atomach.** W edytorze obszaru „Anchor on selection” (kotwica =
   zaznaczone site'y) i „Centre on selection” (środek = średnia pozycji, bez kotwicy).
6. **Narzędzia DS w widoku.** Zaznaczanie prostokątem (B) i kołem (C; kółko myszy zmienia
   promień) z trybami jak w DS (zwykle zastąp, Shift dodaj, Ctrl odejmij); pasek narzędzi
   w widoku. Gizmo nawigacji w rogu (osie X/Y/Z: klik ustawia widok wzdłuż osi, przeciąganie
   obraca). Gizmo przesunięcia i obrotu zaznaczonego obszaru (środek, kąty Eulera; jeden krok
   undo na przeciągnięcie). Etykiety długości wiązań (Å, nakładka, przełącznik).
7. **Styl UI z DS.** Kolory, zaokrąglenia, odstępy i font z `AppearanceConfig` DS (ciemny
   brąz, akcent pomarańczowy, Segoe UI 16 px, gdy jest w systemie; inaczej font ImGui).
8. **Układ okresowy jak w DS.** Port `PeriodicTableGrid`/`ElementCatalogPanel`: kolory
   kategorii pierwiastków (DS), przełącznik na kolory stylu pakietu.
9. **Kadr edytora w filmie** (jeśli starczy czasu; wymaga D25 w SPEC). Sekcja `view` configu
   (orientacja, środek, wysokość kadru); „Save view” w studiu; `studio_scene.py` ją stosuje.

Runda 12 (codex, plan i narzędzie pomiaru; wszystkie przyjęte poza zaznaczonymi):
- Pomiar sprawdza medianę **i** p95 (#1); przeciąga prawdziwe widżety i sprawdza zmianę
  wartości oraz dokładnie jeden krok undo (#2); aktywuje mierzone panele, wymaga dojścia do
  końca testu i braku błędów (#3); podaje pierwszą klatkę fazy i najdłuższą, odstęp należy do
  klatki, która go wywołała; `--cprofile` nie ocenia celu (#4). Przebiegu z vsync nie ma
  (zmierzyłby monitor, nie studio).
- **Duża scena** (#5): `--big` (struktura configu 2×2×2: 512 jonów NaCl, 1536 wiązań, po
  przeciągnięciu skali 3072). Cel dla niej: mediana ≤ 33 ms, p95 ≤ 67 ms (30 kl/s).
  `--size=WxH` dla innych okien; FBO = panel × skala DPI ekranu.
- Billboard pomija zapis tylko przy tej samej rotacji kamery, skali i środku bryły oraz tych
  samych podobiektach (#6). Szablony: testy zgodności z `Sphere`/`Line3D` (punkty, du/dv,
  trójkąty) i niezależności kopii (#7); problem topologii `become` między rozdzielczościami
  istniał wcześniej, poza F6c.
- Przejmowanie części (#8): zależności globalne (skala, początek, kamera, wiązania
  periodyczne, test głębi) — przy różnicy nic nie jest przejmowane; stara struktura oddaje
  części (rodzice); test: 10 kolejnych edycji (kolor, promień, skala wiązań, gradient,
  wakancja, obszar, przezroczystość, widoczność) = budowa od zera, piksel w piksel.
- Cache (#9): render — struktura, `_data_has_changed`, punkty i orientacja kamery, fovy,
  rozmiar FBO (światło stoi); hover — mysz, prostokąt obrazu, rewizja obrazu; obrys — stan
  obszaru na danej strukturze.
- FBO (#10): `resize` zwalnia stare bufory; projekcja, promień wyboru i przesuwanie liczą
  z zasięgu kamery; ramka filmu w środku, kadr filmu zachowany (szerszy panel: ta sama
  wysokość, węższy: ta sama szerokość) — test pikselowy: środek szerokiego i wysokiego obrazu
  = film.
- Wiązania (#11): wybór przez otoczkę każdego kawałka (walec, kropka), linia — kilka
  pikseli; przerwa wzoru nie trafia; krawędź obszaru (nakładka) wygrywa w promieniu 5 px,
  inaczej najbliższe wzdłuż promienia.
- Obszary (#12): „Centre on selection” przelicza Å na ułamki komórki i zdejmuje kotwicę;
  „Anchor on selection” tylko dla Å, zeruje środek i `start.center`; gizmo bez strzałek przy
  kotwicy i przy podglądzie startu. Gizmo obrotu — nie (obrót liczbami w panelu).
- DS (#13): prostokąt — zastąp / Shift dodaj / Ctrl odejmij; koło — pędzel: dodaje, Shift
  odejmuje, kółko myszy zmienia promień (6–400 px).
- Kolejność i akceptacja (#14): pomiar → optymalizacje → FBO → interakcje → pomiar końcowy;
  akceptacja w oknie rozszerzona (niżej).
- Pkt 9 (kadr w configu) odłożony: wymaga D25 (#15).

Zrobione (2026-11-08):
- Pomiar wyjściowy (pierwsza wersja narzędzia, edycja przez API co klatkę): ruch i obrót
  ~11 ms, przeciąganie 220–310 ms (3–5 kl/s). Przyczyny: każda klatka przeciągania budowała
  całą strukturę (325 ms dla NaCl: siatki `Sphere`/`Line3D` próbkowane w Pythonie), obrys
  wakancji z updaterem oznaczał co klatkę całą strukturę jako zmienioną, a wybór pod kursorem
  rzutował każdy punkt osobno przez scipy (311 tys. wywołań na 1470 klatek).
- Poprawki: szablony brył (budowa NaCl 325 → 77 ms); przejmowanie niezmienionych części
  i przemalowanie przy zmianie samego koloru (części zachowują bufory GPU); składanie
  rodziny bez kwadratowych `add`/`remove` manimgl; wyszukiwanie wiązań, struktura configu
  i style — liczone raz; billboard bez zapisu, gdy nic się nie ruszyło; widok rysuje tylko
  po zmianie; rzut i wstępny wybór wektorowo, wiązania raz na strukturę.
- Pomiar końcowy (prawdziwe przeciąganie widżetów, okno 1600×960, obraz 951×644 px):

  | faza | NaCl 64 jony: mediana / p95 ms | 512 jonów: mediana / p95 ms |
  |---|---|---|
  | ruch myszy | 1,2 / 13,6 | 2,1 / 7,6 |
  | obrót | 11,5 / 17,0 | 3,0 / 22,7 |
  | promień obszaru | 3,6 / 12,8 | 5,5 / 51,6 |
  | promień gatunku | 4,5 / 16,9 | 7,2 / 65,0 |
  | kolor gatunku | 3,0 / 23,2 | 5,4 / 43,8 |
  | skala wiązań | 3,2 / 22,4 | 6,2 / **118** |

  Mediana przeciągania jest niska, bo silnik testów przesuwa mysz co ~2 klatki; o odczuciu
  mówi p95 (klatki ze zmianą). **Znana granica:** na dużej scenie przejście progu skali
  wiązań dodaje ~1500 wiązań naraz — pojedyncze klatki do ~290 ms; koszt to tworzenie
  `ShaderWrapper` manimgl dla każdej nowej bryły (repr tablic w `refresh_id`).
- Obraz na cały panel, ramka filmu (przełącznik „Film”), nakładki przycięte do obrazu.
- Zaznaczanie wiązań (klik, outliner z `ListClipper`, właściwości: długości, ukryj, promień
  par; wiązania do wakancji — tabela `vacancy_bonds`) i obszarów (klik w krawędź, outliner).
  Delete: site'y → wakancje, wiązania → ukryte, obszar → usunięty. H ukrywa site'y i wiązania.
- Narzędzia DS: pasek (Select Q, Box B, Circle C, „Lengths” — etykiety długości wiązań,
  „Film”), gizmo nawigacji (klik w oś: widok wzdłuż niej, przeciąganie tarczy: obrót), gizmo
  przesuwania obszaru (jeden krok undo na przeciągnięcie).
- Styl UI z DS (`studio/theme.py`: kolory, zaokrąglenia, odstępy, Segoe UI 16 px), układ
  okresowy jak `PeriodicTableGrid` (komórki z fontu, tekst czarny/biały wg luminancji, złota
  ramka, kolory stylu albo kategorii — `core.elements.category`).
- Akceptacja w oknie (`tools/studio_acceptance.py`): 48 kroków na POSCAR i na XYZ, w tym klik
  w wiązanie, prostokąt, Q/Esc, klik w krawędź obszaru, centrowanie i kotwica z zaznaczenia,
  gizmo nawigacji, obraz w kontekście okna = `ThreeDScene` (0 px przy rozdzielczości filmu).

Akceptacja:
1. `tools/studio_profile.py` na `examples/data/nacl.yaml`: cel z pkt 1 (mediana i p95)
   spełniony w każdej fazie; `--big`: cel dużej sceny; liczby przed i po w raporcie.
2. Przebudowa częściowa daje ten sam obraz co budowa od zera (test pikselowy po każdej
   z edycji: kolor, promień, skala wiązań, gradient, wakancja, maska obszaru,
   przezroczystość, widoczność); szablony brył zgodne z manimgl; testy F1 i F6b bez zmian.
3. `tools/studio_acceptance.py` dalej przechodzi (POSCAR, XYZ) i obejmuje: zaznaczenie
   wiązania i obszaru kliknięciem, zaznaczanie prostokątem, Q/Esc, centrowanie i kotwicę
   z zaznaczenia, gizmo nawigacji.
4. Obraz dowolnego kształtu: środek = kadr filmu piksel w piksel (test); nakładki przycięte.
5. Próba prelegenta (w tym pędzel, gizmo obszaru, etykiety długości, styl, układ okresowy —
   oceniane ręcznie).

**Budżet:** ~10 h, raport przy 20 h.

## F6d — nawigacja, osie kryształu i osie lokalne jak w DS (2026-11-08)

Prośba prelegenta: „obracanie kryształu tak jak w DS, lokalne osie, a, b, c, a\*, b\*, c\*,
empty, hide (pod skrótem H) i inne funkcje DS, które uznasz za stosowne”.

Wzór w DS:
- `Presentation/Panels/ViewportToolbars.cpp` — pasek widoku;
- `ViewportDefectFrame.cpp` — osie defektu;
- `Domain/Defects/DefectModel.cpp` — `MakeDefectFrame`;
- `Renderer/RendererViewCamera.cpp` — `SetAlignToAxis`, `Orbit`, `Roll`;
- `RendererLayer.cpp` — obsługa skrótów;
- `install/users/default/config/keybindings.yaml` — skróty.

Skróty są jak w DS, także tam, gdzie zmieniają dotychczasowe skróty studia.

1. **Obrót względem ekranu (DS `Orbit`, `Roll`).** Ten sam obrót wokół osi ekranu dla
   klawiszy, paska, myszy i gizma nawigacji. W odróżnieniu od DS bez limitu ±89,91°: widok
   przechodzi przez biegun.
   - Strzałka obraca o krok: pole „°” na pasku, domyślnie 1° jak w DS, kółko nad polem zmienia
     krok. Jedno naciśnięcie to jeden krok, bez autopowtarzania.
   - Alt + strzałka obraca o krok co klatkę, póki klawisz wciśnięty.
   - Home/End/PageUp/PageDown obracają o 90°.
   - Q/E to rolka wokół osi patrzenia (Alt: ciągle).
   - Shift + strzałki przesuwają o krok w pikselach (domyślnie 10).
   - `=`/`-` przybliżają i oddalają o krok kółka (10%) od razu, jak zoom w DS.
   - Kropka centruje na zaznaczeniu.
   - Krok to przejście 0,2 s (smoothstep, DS `ViewTransitionRequested`). Kolejne polecenie
     liczy się od celu trwającego przejścia; mysz zatrzymuje je tam, gdzie jest; „Home” na
     pasku (reset widoku) przerywa. W trakcie przejścia okno nie usypia się, a potem wraca
     ustawienie runnera.
2. **Widok wzdłuż osi (DS `SetAlignToAxis`).** Przyciski a, b, c, a\*, b\*, c\*.
   - Kamera patrzy wzdłuż osi (stoi po stronie −osi: DS `Position = target − forward·d`).
     Góra ekranu to rzut globalnego z, a dla osi równoległej do z — `(f × y) × f`.
   - 1/2/3 to a/b/c; gdy istnieją osie lokalne (także ukryte, jak w handlerze DS) — ich
     x/y/z, z górą = lokalne z (dla x, y) albo lokalne y (dla z).
   - Shift + 1/2/3 to zawsze a/b/c, Alt + 1/2/3 to a\*/b\*/c\* (wiersze L⁻ᵀ: a\*·a = 1,
     a\* ⟂ b, c).
   - Bez komórki (molekuła) a/b/c i a\*/b\*/c\* to x/y/z. Brakujący wektor komórki (slab
     z c = 0) i sieć odwrotna komórki bez pełnego rzędu są niedostępne: przycisk wyłączony,
     klawisz daje komunikat. Bez cichej zamiany na osie kartezjańskie.
3. **Osie lokalne (D26; DS: osie defektu, „empty”).**
   - Shift+A albo prawy klik w widoku otwiera menu Add:
     - osie: „przy zaznaczeniu, osie globalne” (środek zaznaczonych site'ów, bez nich środek
       struktury: studio nie ma kursora 3D);
     - „z: wakancja → zaznaczenie” (początek w wakancji najbliższej środkowi zaznaczenia,
       remis — pierwsza w kolejności site'ów, z ku środkowi);
     - „z: site 1 → site 2” (dokładnie dwa site'y, w kolejności klikania);
     - obszary ukrywania: kula, prostopadłościan, walec.

     Niepoprawne wejście daje komunikat w pasku stanu i nie zmienia dokumentu.
   - **Aktywne osie** dla 1/2/3 to zaznaczone, a bez zaznaczenia pierwsze w configu. Po
     usunięciu i po undo zaznaczenie znika, jeśli osi już nie ma.
   - Outliner ma węzeł „Axes”.
   - Właściwości osi:
     - początek (Å) i obrót (Euler XYZ °; kąty wpisywane trzymane w trakcie przeciągania,
       jeden krok undo);
     - kierunki;
     - „z (x) w stronę zaznaczenia”;
     - osie globalne, osie kryształu (z = c, x ku a; brak a lub c to błąd);
     - „odwróć z” (z i x odwrócone, jak w DS);
     - „usuń”.
   - Długość (domyślnie 1,6 Å jak w DS) i grubość osi to stan widoku.
   - Nakładka: x, y, z w kolorach DS, półosie ujemne przygaszone, pierścień na zaznaczonych.
     Kliknięcie w początek albo w oś zaznacza osie i wygrywa z obszarem i atomem.
   - `make_axes` jak w DS: z = cel − początek (|z| < 1e-4 to błąd). x to rzut (cel x −
     początek) prostopadle do z, a gdy celu x nie ma albo rzut ma długość < 1e-3, to
     najmniej równoległa oś globalna (remis: x przed y przed z); y = z × x.
4. **Ukrywanie i zaznaczanie (DS).** Skróty widoku działają przy fokusie albo kursorze nad
   widokiem, gdy żaden widżet nie jest używany i nie jest otwarty popup. Modyfikatory muszą
   się zgadzać dokładnie.
   - H ukrywa zaznaczone site'y i wiązania (jeden krok undo) oraz zaznaczone osie (stan widoku).
   - Alt+H pokazuje wszystkie site'y (styl) i osie. Nie zdejmuje masek obszarów (D24) i nie
     przywraca ukrytych wiązań: Delete na wiązaniu to też ukrycie; przywraca je undo albo
     „Show bonds between”.
   - I odwraca zaznaczenie, a Ctrl+A zaznacza wszystko — w obu przypadkach wśród rysowanych
     site'ów (DS: wśród widocznych).
   - Narzędzie zwykłego zaznaczania przechodzi z Q na T (jak w DS). „Reset view” zostaje
     w menu Camera i na pasku („Home”); klawisz Home obraca, jak w DS.
5. **Nakładki (popover „Overlays” na pasku).** Przełączają widok, nie config: długości
   wiązań, komórka (krawędzie superkomórki), osie lokalne, ramka filmu.
6. **Eksport PNG (F12, DS).**
   - Zapisuje obraz manimgl w kadrze filmu 1920×1080, bez nakładek, bo nakładki nie trafiają
     do filmu.
   - Przed zapisem kończy przejście.
   - Plik `<config>-view-<n>.png` trafia obok configu (bez configu: obok źródła) i nigdy
     nie nadpisuje istniejącego.
   - Kamera i rozmiar FBO wracają do stanu sprzed eksportu.

Poza F6d:
- gizmo obrotu obszaru i osi (obrót liczbami w panelu);
- przesuwanie i obracanie atomów (G/R/S; struktura pochodzi z pliku);
- rodzicielstwo obiektów w osiach;
- zapisane widoki (V; wiąże się z D25).

Akceptacja:
1. Test: a, b, c, a\*, b\*, c\* i lokalne x, y, z:
   - kamera patrzy wzdłuż osi (±1e-6) i stoi po stronie −osi;
   - góra ekranu zgodnie z pkt 2, także dla osi równoległej do z;
   - w komórce heksagonalnej L·L\*ᵀ = I, a kąt między a i a\* wynosi 30°;
   - molekuła: osie kartezjańskie;
   - slab: brak c i brak sieci odwrotnej.
2. Test: obrót o krok w każdą z 4 stron i rolka w obie strony, także z kamery obróconej
   i z rolką (Euler −30°, 70°, 40°):
   - obrót wokół właściwej osi ekranu, kąt ±1e-6;
   - kamera przesuwa się w stronę strzałki;
   - 3 × 90° w górę przechodzi przez biegun;
   - środek widoku stoi.

   Przejście na zegarze testu:
   - w połowie drogi stan pośredni, każda klatka rysowana;
   - drugie polecenie liczone od celu pierwszego;
   - po końcu brak kolejnych klatek;
   - mysz zatrzymuje przejście w miejscu, zoom działa od razu.
3. Test:
   - `make_axes`: ortonormalne i prawoskrętne; z wskazuje cel; x jest rzutem celu x;
     cel x leżący na osi z daje osie globalne; remis rozstrzyga x; z o zerowej długości
     daje błąd;
   - błędny YAML (lewoskrętne, nieortonormalne, NaN, pusta nazwa, nieznany klucz, brak
     nazwy) zostaje odrzucony; config bez osi nie zapisuje sekcji `axes`; zduplikowane
     nazwy są odrzucane;
   - superkomórka i edycja nie ruszają osi;
   - dodanie (3 sposoby), celowanie, odwrócenie, osie kryształu i usunięcie dają round-trip
     YAML oraz undo każdego kroku;
   - dwie osie: 1/2/3 biorą zaznaczone albo pierwsze, także ukryte i po undo;
   - H na site'ach i wiązaniu to jeden krok undo;
   - PNG ma 1920×1080, nie jest pusty, nie nadpisuje poprzedniego i nie zmienia kamery.
4. `tools/studio_acceptance.py` (POSCAR, XYZ) dodatkowo obejmuje:
   - 1 i Alt+1 (wzdłuż a, a\*), strzałkę (jeden krok), Q (rolka);
   - H, Alt+H, I;
   - Shift+A → „z: site 1 → site 2” (osie zaznaczone);
   - „Flip z” i Ctrl+Z;
   - 3 wzdłuż lokalnego z;
   - F12 (PNG 1920×1080).

   Prostokąt zaczyna się pod paskiem (prostokąt paska zapisany w studiu).
5. `tools/studio_profile.py` ma nowe fazy: „keys” (30 kroków z przejściami i Alt + strzałka
   trzymana 60 klatek) oraz „overlays” (komórka, osie, wszystkie długości wiązań, obrót
   i ruch myszy). Cel F6c spełniony na NaCl. Na dużej scenie nowe fazy mieszczą się w celu
   dużej sceny, a znana granica skali wiązań z F6c się nie pogarsza ponad rozrzut pomiaru.
   Próba prelegenta.

Runda 14 (codex, plan; wszystkie przyjęte poza zaznaczonymi):
- Strona kamery jak w DS: patrzy wzdłuż osi (#1).
- Lokalne 1/2/3, gdy osie istnieją, z górą z handlera DS (#2).
- Aktywne osie: zaznaczone albo pierwsze (#3).
- Skróty:
  - tylko przy fokusie widoku, bez aktywnego widżetu i popupu;
  - dokładne modyfikatory, krok bez autopowtarzania;
  - Q→T także w akceptacji (#4).
- Obrót względem ekranu dla klawiszy, paska, myszy i gizma, z testem kamery z rolką,
  znaków i bieguna (#5). Limitu pitch DS nie przenosimy.
- Przejście:
  - czas 0,2 s;
  - kolejne polecenie od celu, mysz zatrzymuje;
  - zoom od razu jak w DS, krok zoomu = krok kółka (#6).
- D26: tolerancje i odrzucanie błędnych danych; orientacja zapisana jako trójka, Euler tylko
  w panelu; osie nie zmieniają się z superkomórką ani edycją (#7).
- `make_axes`: osobne degeneracje z i rzutu x (#8).
- Dane wejściowe Add: środek, najbliższa wakancja, kolejność klikania, brak kursora 3D (#9).
- Komórka niepełna: brakujące osie wyłączone, bez cichego zastępowania (#10).
- Semantyka ukrywania:
  - H to jeden krok undo;
  - Alt+H nie zdejmuje masek i nie przywraca wiązań;
  - I i Ctrl+A działają wśród rysowanych site'ów (#11).

  Częściowo: ręczne wiązanie ukryte przez H wraca tylko przez undo, jak po Delete; osobnego
  „usuń” i „ukryj” dla wiązań nie ma.
- Profil:
  - fazy klawiszy i nakładek;
  - test, że przejście rysuje klatki i przestaje po końcu (#12);
  - punkt odniesienia dużej sceny to wynik F6c.
- PNG: kadr, brak nakładek, nazwa, kamera i FBO po eksporcie — w teście (#13).

Zrobione (2026-11-08):
- `core/axes.py`: `LocalAxes`, `make_axes`, `crystal_axes`, `reciprocal_axes`, YAML.
- Sekcja `axes` w configu.
- Edycje w `studio/document.py`.
- Przejścia i `turn` w `studio/viewport.py`.
- Pasek DS, menu Add, nakładki, panel osi, skróty i F12 w `studio/app.py`.
- Testy w `tests/test_studio.py`.
- Akceptacja w oknie: 60/60 kroków na POSCAR i XYZ.
- Profil (okno 1600×960, obraz 943×626 px, RTX 4060):

  | faza | NaCl 64 jony: mediana / p95 ms | 512 jonów: mediana / p95 ms |
  |---|---|---|
  | ruch myszy | 1,4 / 6,4 | 2,4 / 13,7 |
  | obrót | 2,0 / 8,6 | 3,9 / 23,6 |
  | klawisze (przejścia, Alt) | 8,3 / 9,5 | 18,9 / 22,4 |
  | nakładki (komórka, osie, długości) | 2,6 / 8,7 | 5,5 / 22,9 |
  | promień obszaru | 3,3 / 8,5 | 5,8 / 54,9 |
  | promień gatunku | 3,6 / 15,2 | 6,8 / 64,4 |
  | kolor gatunku | 3,2 / 10,7 | 5,8 / 45,8 |
  | skala wiązań | 3,3 / 19,2 | 6,3 / **147** (F6c: 118) |

  Skala wiązań na dużej scenie to ta sama granica co w F6c: ok. 1500 nowych wiązań naraz,
  najdłuższa klatka 284 ms (F6c: ~290 ms). Rozrzut p95 między przebiegami jest duży, bo
  w 121 klatkach tylko kilka przekracza próg.

**Budżet:** ~6 h, raport przy 12 h.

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

Zrobione (2026-11-08; moduły napisał codex w tle, przejrzane i poprawione tutaj):
- `core/quantum_chem.py`:
  - R_nl z Z_eff (tablica w `core/data/zeff.yaml` z pakietów pierwiastków DS, 32
    pierwiastki), rzeczywiste Y_lm;
  - hybrydy sp/sp²/sp³, kierunki do sąsiadów;
  - overlap analityczny i na siatce, `normalize`, `lowdin`;
  - rekordy configu rozwiązane na strukturze;
  - interpolacja współczynników z ustaleniem faz.
- `core/isosurface.py` (port `IsosurfaceMesher`): 6 czworościanów na sześcian, spawanie
  wierzchołków, normalne z gradientu, upsampling.
- `gl/orbitals.py`: `MeshSurface` (B2), `OrbitalSurface`, `ShowOrbital`, `Hybridize`,
  `CombineOrbitals`.
- `gl.Structure` rysuje orbitale configu (części przejmowane jak site'y). Studio ma panel
  „Orbitals”: dodanie na atomie, hybryda w stronę drugiego zaznaczonego site'u, kombinacje,
  izowartość, kolory płatów, undo.
- **Poprawka fizyki:** przy R_nl > 0 przy jądrze 2s jest ujemne w obszarze wiązania, więc
  ½·s + (√3/2)·p(u) miało duży płat wzdłuż −u. Test kierunku patrzył do wnętrza węzła 2s.
  Teraz każdy składnik bierze znak zewnętrznego płata (−1)^(n−l−1); macierz Grama bez zmian;
  test na promieniach wiązania.
- Akceptacja:
  1. normalizacja ±1e-6 — tak;
  2. próbki DS — max 7,0e-7 względnie;
  3. sp³ — kąty 109,47°, Gram w geometrii odkształconej ±1e-6;
  4. Löwdin — C†SC = I z dokładnością 4e-16;
  5. kula — pole w granicy 0,09%;
  6. interpolacja — norma ±1e-3, przeciwne fazy, błąd przy normie zerowej;
  7. B2 — `reports/B2.md` z 4 widokami (oczekiwania zapisane przed renderem), czeka na ocenę
     prelegenta;
  8. pełna klatka (pole, mesh, normalne, upload, render) dla 4 orbitali na 64³ —
     mediana 0,84 s, p95 0,92 s (próg 1 s; `reports/F2a-frame.md`);
  9. demo `examples/f2a_orbitals.py` (sp³ z 2s + 2p, σ i σ* z dwóch sp³), mp4 1080p
     na stronie postępów;
  10. CH4 — hybrydy na 4 H;
  11. Studio → YAML → `Structure.from_config` — te same rekordy i pole w punktach
      kontrolnych (test i akceptacja w oknie);
  12. undo/redo dodania, zmiany i usunięcia orbitalu, także po wakancji i podstawieniu.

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

Zrobione (2026-11-08; rdzeń tutaj, scenę demo napisał codex w tle):
- `core/quantum_chem.py`:
  - `oriented(centre, n, l, m, Z, axes)` — orbital (n, l, m) osi lokalnych (LocalAxes D26 albo
    macierz wierszy x, y, z) zapisany w globalnych rzeczywistych harmonikach; dokładny, bo
    obrót miesza tylko 2l+1 harmonik jednego l;
  - `hybrids(centre, n, kind, axes)` — pełny zestaw sp (±z), sp² (płaszczyzna xy, od x), sp³
    (+z i trzy pod arccos(−1/3)); pozostałe p przez `oriented`;
  - `bond_orbitals(first, second, normal, grid)` — pary σ, π, δ, φ… (|m| = 0, 1, 2, 3…)
    w ramie wiązania, `BondOrbitals(first, second, bonding, antibonding)`; znak opisany
    w rundzie 18; normalizacja na tej samej siatce co `CombineOrbitals`;
  - jawne granice: l ≤ 80 (`MAX_L`), siatka automatyczna ≤ 10⁷ punktów (`MAX_GRID_POINTS`).
- Animacje: `Hybridize` (do sp, sp²) i `CombineOrbitals(first, second)` (σ/π/δ) bez zmian
  w kodzie. Demo `examples/f2b_catalog.py`: sp, sp², σ/σ*, π/π*, δ/δ* (3d z jawnym,
  ilustracyjnym Z = 6), mp4 1080p na stronie postępów.
- Demo F2a i F2b: znak orbitalu startowego z jego overlapu z celem. Wcześniej `Hybridize`
  dopasowywał fazę celu do startu, więc hybryda z 2s kończyła z dużym płatem ujemnym (kolory
  niespójne). σ → σ* bez skoku (przez `Hybridize`). Film F2a wyrenderowany ponownie.
- Akceptacja:
  1. normalizacja R_nl dla n ≤ 6, wszystkich l, i Y_lm dla l ≤ 4 — istniejące testy F2a;
  2. sp 180°, sp² 120°, sp³ 109,47° (±0,01°) w losowej orientacji, ortonormalność ±1e-6;
  3. obrót wokół skośnej osi wiązania: σ niezmienne, π −ψ przy 180°, δ −ψ przy 90°, na
     całej siatce ±1e-3 (s, p, s–p, d dla σ; p, d dla π; oba δ);
  4. antywiążący homojądrowy: |ψ| ≤ 1e-6 · max|ψ| w płaszczyźnie środkowej dla σ, π, δ.
- Studio: panel Orbitals ma pole Z (0 = tablica Clementiego–Raimondiego), więc dodaje też
  orbitale powłok spoza tablicy; bez Z — błąd z prośbą o Z. Zestawy w osiach lokalnych
  i pary σ/π/δ są na razie tylko w API.

## F2c — poprawki wizualizacji orbitali (prośba prelegenta, 2026-11-08)

Zgłoszenie (zrzut F2b): sp bez stałego duży/mały płat, dwie hybrydy sp nie do odróżnienia,
sp² nieczytelne, jedno σ/σ* prawie znika, złe węzły, π ≈ π*, δ niejasne, przezroczystość,
kamera i progi zakrywają geometrię. Wymagania: jawne ψ: R³ → R, osobne powierzchnie +ψ_iso
i −ψ_iso, wspólna konwencja progu, osobne sceny σss, σss*, σpp, σpp*, π, π*, δ, δ* z osią
wiązania z i centrami ±R/2, arkusz z trzema widokami każdego MO, przekroje 2D ze znakiem,
testy liczbowe 1–9 niezależne od renderera.

Diagnoza (sprawdzona liczbowo, nie z obrazka):
1. **Matematyka była poprawna** i zostaje: normy 1 na siatce, sp/sp² ortonormalne
   analitycznie, fazy `bond_orbitals` = konwencje zgłoszenia (σpp = p_z^A − p_z^B,
   π = p_x^A + p_x^B, δ = d_xy^A + d_xy^B; antywiążące z drugim znakiem).
2. **Głębia (główna przyczyna).** ManimGL rysuje powierzchnie w kolejności mobjectów z testem
   i zapisem głębi. Płat dodatni (krycie 0,55) rysowany przed ujemnym zasłaniał w całości
   ujemne płaty za nim, a te przed nim prześwitywały — wzór faz zależał od kąta kamery.
3. **Pusty płat.** 1s nie ma płata ujemnego, a `ShowOrbital` czytał krycie pustego płata
   i rzucał `IndexError` (σss nie było w filmie, więc błąd nie wyszedł). Kolor płata, który
   pojawia się później, ManimGL zachowuje sam (`_data_defaults`; runda 19 poprawiła tu moją
   pierwszą diagnozę).
4. **Kamera.** Wiązanie wzdłuż x i jedna kamera (−25°, 65°): δ oglądane prawie z boku;
   sp(+z) i sp² 240° skierowane prosto w kamerę wyglądały jak kule.
5. **Zestawienie.** Kolaż był z klatek co ~2 s: „σ prawie znika” to początek `ShowOrbital`,
   „π ≈ π*” to klatki w trakcie łączenia — nie stany końcowe.
6. **Zbiór sp.** Mały płat każdej hybrydy (poza węzłem 2s) leży w całości wewnątrz dużego
   płata drugiej: zakrycie geometryczne, nie brak płata.
7. **Próg.** Stałe 0,12 Å^-3/2 wypadało blisko 90 % prawdopodobieństwa (0,10–0,14) dla
   wszystkich tych orbitali — nie było główną przyczyną, ale było arbitralne.
8. **Rdzeń 2s.** Wodoropodobne 2s ma węzeł radialny (0,33 Å dla C), więc hybryda ma mały
   ujemny rdzeń przy jądrze złączony z małym płatem. Fizycznie poprawne (2s Hartree–Focka
   węgla też ma węzeł); objaśnione, nie usunięte.

Zrobione:
- `core/isosurface.enclosed_level(values, fraction)` — próg, wewnątrz którego jest dany ułamek
  próbkowanego prawdopodobieństwa; jeden dla obu znaków, skaluje się z |k|.
- `gl/orbitals`: krycie domyślne 1,0 (bufor głębi dokładny); `merged_lobes(*lobes, opacity)` —
  jedna siatka z kolorami płatów, sortowana od tyłu jako całość (zestawy hybryd: małe płaty
  nieprzezroczyste, duże półprzezroczyste; migawka punktów, normalnych i kolorów tak, jak są
  wyświetlane); `MeshSurface.get_opacity` działa dla pustego płata.
- `examples/f2b_gallery.py` (bez Manima): katalog wykładowy — sp(±z), sp² 0°/120°/240°,
  σss (H 1s, 0,741 Å), σpp i π (C 2p, 1,545 Å), δ (3d, Z = 6) z gwiazdkami; próg 90 %.
- `examples/f2b_catalog.py`: `OrbitalSheet` — panele PNG i dwa arkusze (hybrydy pojedynczo
  i w zestawach; każdy MO: perspektywa, wzdłuż wiązania, prostopadle); `CatalogDemo` od nowa:
  oś z, kamera i światło dla widoku, hybrydy pokazywane też pojedynczo, σss dodane, podpisy
  „σpp: pz(A) − pz(B)” itd., obrót kamery na stanach końcowych.
- `examples/f2b_sections.py`: przekroje ψ ze znakiem (kontury ±poziom, węzły przerywane).
- `tests/test_orbital_validation.py` (codex + poprawka): punkty 1–9 zgłoszenia oraz trzy
  testy rozróżniające węzeł symetrii (δ*, z = 0), rozłączenie progiem (σss wysoko, ψ > 0 na
  odcinku) i płat ukryty geometrycznie (sp).

Akceptacja:
1. Testy 1–9 i trzy rozróżniające przechodzą; liczby składowych {ψ > c} / {ψ < −c} przy
   progu 90 %: σss 1/0, σss* 1/1, σpp 1/2, σpp* 2/2, π 1/1, π* 2/2, δ 2/2, δ* 4/4.
2. Arkusze i przekroje obejrzane: σ* i π* z płaszczyzną z = 0, π jedna płaszczyzna
   z osią, δ cztery obszary faz, sp duży/mały płat w przeciwnych kierunkach, sp² 120°.
3. Film F2b bez uciętych płatów (hybrydy pokazywane pojedynczo są podmieniane, nie
   wygaszane: przezroczysta powierzchnia nadal zapisuje głębię), stany końcowe ≥ 2 s.

## F2d — zestawy hybryd i pary σ/π/δ w Studio (2026-11-08)

Zrobione:
- Panel Orbitals: „Add set” dodaje pełne sp/sp²/sp³ na zaznaczonym atomie, w układzie
  globalnym albo nazwanych osiach lokalnych D26; wybór osi jest pamiętany w panelu.
- `hybrid_directions` udostępnia kierunki używane również przez `hybrids`.
  `add_hybrid_set` zapisuje zwykłe rekordy `Hybrid` z jawnymi kierunkami kartezjańskimi.
- `BondOrbital` w configu i YAML: partner z obrazem periodycznym, liczby kwantowe w ramie
  wiązania, opcjonalne Z i kierunek poprzeczny; walidacja obu atomów i liczb kwantowych.
- „Add bond pair” / `add_bond_pair`: dwa zaznaczone atomy, najbliższy obraz partnera,
  rekord wiążący i antywiążący σ/π/δ/φ…; Z z tablic obu pierwiastków albo jawne dla obu.
  Resolver używa `bond_orbitals` i jednej automatycznej integracji dla obu rekordów pary,
  zachowując limit `MAX_GRID_POINTS`. Edycje tworzą nowy config i działają z undo/redo.

Akceptacja (testy bez GUI):
1. sp/sp²/sp³ globalnie i w LocalAxes: ortonormalność analityczna ±1e-12, zgodność z `hybrids`,
   unikalne ID; błędy dla wakancji, n < 2, nieznanych osi i brakujących ładunków z tablic.
2. `BondOrbital`: zapis/odczyt YAML także z wartościami domyślnymi; odrzucenie nieznanego
   partnera, tego samego site'u, wakancji, błędnego m i niepoprawnych parametrów.
3. Pary σ/π/δ zgodne z API na punktach próbnych, także w obrazie periodycznym; dla par
   homojądrowych antywiążące |ψ| ≤ 1e-6 · max|ψ| w płaszczyźnie środkowej.
4. Drugi przypadek: molekuła, para heterojądrowa i jawne Z; usuwanie oraz undo/redo bez
   zmiany oryginalnego configu; istniejący limit automatycznej siatki nadal obowiązuje.

Po rundzie 20: obraz partnera przez minimum image ASE, nieaktualne orbitale wykrywane przez
obrazy PBC, przesunięcia tylko w osiach z PBC, typy ID i Z bez `bool`, test kilku par w jednym
configu. Panel kliknięty w prawdziwym oknie (silnik testów ImGui): para σ/σ* i zestaw sp³
narysowane, ok. 89 FPS. Orbitale w Studio są nadal półprzezroczyste (0,55) — ten sam problem
głębi co w F2c; czekam na decyzję prelegenta, czy dać je nieprzezroczyste.

## F6e — Studio jak DS: druga próba prelegenta (2026-11-08)

Prelegent testował F2d na bloku NaCl (64 jony). Werdykt: „to co mamy absolutnie nie wygląda
tak jak to czego się spodziewałem, wziąwszy pod uwagę, że mamy działające DS i referencję”.
Odtąd Studio jest wiernym portem DS (D27): wygląd, skróty, obiekty i zachowanie bierzemy z DS.
Odstępstwa tylko tam, gdzie rozstrzyga inna decyzja SPEC, i każde jest opisane niżej
(oznaczenie **Odstępstwo**).

**Uwagi prelegenta (1–10) i wnioski z ankiety:**
1. Brak przełącznika obrazów periodycznych: wiązania przez granicę kończą się w powietrzu,
   a na ich końcu powinny stać atomy.
2. Panel Elements: domyślnie kolory „Category”. To życzenie prelegenta; DS domyślnie ma
   „Style”.
3. Wiązania: domyślnie gradient (w DS zwykłe wiązania zawsze mają gradient).
4. Ikony z DS i skróty pomiarów: M, Alt+M, Ctrl+M, Ctrl+Alt+M (z Shift dla kątów).
5. Pasek poziomy i pionowy jak w DS.
6. Zaznaczanie atomów, wiązań, etykiet, płaszczyzn i strzałek jak w DS. Dotyczy wyglądu (u nas
   płaskie kółka i linie bez zasłaniania) i trybów zaznaczania.
7. Orbitale: brak krycia, dodawania wielu naraz oraz zmiany n l m i typu po dodaniu.
8. Przeciąganie isovalue spada do ok. 8 FPS. Pomiar: jedna zmiana isovalue to 225 ms na
   orbital (90 ms liczenie ψ w ok. 580 tys. punktów, 130 ms siatka z gradientem
   z różnic skończonych). Cieniowanie już jest gładkie (normalne z gradientu, mesher z DS).
9. Orbitali nie da się zaznaczyć w widoku.
10. Gizmo move/rotate/scale z DS ze skrótami G/R/S, X/Y/Z i Shift+X/Y/Z.

Z ankiety F2d:
- π i δ nie dało się dodać, bo typ wybierało m w trzecim polu `n l m`.
- Hybrydy mają osobne pole n, z domyślnym n = 2 dały błąd „Cl 2s”.
- „Add set” jest wyszarzony przy dwóch zaznaczonych atomach.
- „Add orbital” dodaje orbital tylko na pierwszym atomie.
- σ 3p przy Z = 2,5 „nie ma fazy ujemnej”: węzeł radialny chowa ujemne płaty wewnętrzne
  w kulach atomów, a zewnętrzne (|ψ| ≈ 0,09) są poniżej isovalue 0,1.
- Na nie ma Z_eff w tablicy (`zeff.yaml` ma tylko 32 pierwiastki z DS).

Wzór w DS (analizy codex: `RendererWindowState.hpp:228`, `OrbitalPresets.cpp`,
`RendererPanelOrbitalMenu.cpp`, `ObjectPropertiesPanelOrbital.cpp`, `SceneOrbitalGeometry.cpp`,
`SceneTransform.cpp`, `ViewportToolbars.cpp`, `ViewportVerticalToolbar.cpp`, `ViewportGizmo.cpp`,
`ViewportModalTransform.cpp`, `ModalTransform.cpp`, `RendererLayer.cpp:2183`,
`RendererConfig.hpp:35`, `OpenGlRendererBackend.cpp`, `CrystalStructurePreviewWindow.cpp:35`,
`ViewportSceneOrbitalInteraction.cpp`, `install/users/default/config/keybindings.yaml`).

### Kolejność i podział pracy (po rundzie 21)

Prace wykonuje codex (`workspace-write`), każdy pakiet w osobnym worktree i na osobnej gałęzi.
Scalam po kolei, z pełną suitą testów i pomiarem FPS po każdym scaleniu.

1. **E0 (zrobione, 9a3d48a):** `studio/app.py` podzielony na moduły `toolbars.py`,
   `orbital_panel.py` i `overlays.py`, bez zmiany zachowania (603 testy przechodzą).
2. **EK — kontrakty danych, jeden właściciel, przed resztą:**
   - rekordy, walidacja i YAML: orbital `preset`, `measurements`, edycja `move`;
   - semantyka `restore` i przesunięć, `Structure.commit` dla przesuniętych site'ów;
   - tablica Z_eff;
   - styl orbitalu;
   - zwrot trafienia z obrazem `(site, shift)`.

   Bez UI. Po scaleniu EK pakiety UI nie zmieniają już `core/config.py` ani `core/style.py`.
3. **E1 i E2 równolegle**, potem **E3 i E4 równolegle**, na końcu **E5**. E5 zaczyna się od
   próbnej implementacji.
4. Integrację `app.py` i `viewport.py` po każdym scaleniu prowadzę ja.

### EK — kontrakty (wspólne dla E1–E4)

1. **Orbital `preset` w configu** (YAML v1, `kind: preset`, D17):
   - `preset` — jeden z 19 presetów DS: s, p, d, f, sp, sp2, sp3, sigma, sigma*, pi, pi*,
     delta, delta*, sp-sigma, sp-sigma*, sp2-sigma, sp2-sigma*, sp3-sigma, sp3-sigma*;
   - `member` — numer płatka według jawnej tabeli (niżej);
   - `centers` — jedno albo dwa centra. Każde jest zakotwiczone (`site` i `shift` jak
     `Towards`) albo swobodne (`position` w Å). Odczepienie (checkbox albo G) zamienia kotwicę
     na pozycję, w której centrum właśnie jest;
   - `n` i `z` osobno dla każdego centrum. Domyślne n to powłoka walencyjna pierwiastka,
     podniesiona do minimum presetu (p ≥ 2, d ≥ 3, f ≥ 4, hybrydy ≥ 2). σ dla n = 1 składa
     się z orbitali s, jak w DS. `z` = None oznacza tablicę Clementiego–Raimondiego dla atomu
     i podpowłoki (D17). Centrum swobodne wymaga jawnego Z.

     **Odstępstwo:** bez uśredniania Z i bez wspólnej powłoki pary (D17); DS uśrednia Z
     i bierze większą powłokę;
   - `rotation` — kąty Eulera XYZ w stopniach, tylko dla presetów jednoośrodkowych;
   - `phase_flipped` — neguje całe ψ, także jako składnik `Combination`.

   Zmiana presetu z jedno- na dwuośrodkowy dokłada drugie centrum swobodne w odległości
   1,5 Å wzdłuż x, jak DS `centerB`. Zmiana z dwu- na jednoośrodkowy usuwa drugie centrum.

   **Tabela płatków** (jawna, test na punktach):
   - p: z, x, y → m = 0, +1, −1. Nasze rzeczywiste harmoniki: +1 = p_x, −1 = p_y, tak jak w DS;
   - d: z², xz, yz, x²−y², xy → m = 0, +1, −1, +2, −2;
   - f: m = 0, +1, −1, +2, −2, +3, −3;
   - sp: ±z;
   - sp²: w płaszczyźnie xz, jak w DS. Nasze `hybrids()` zostaje w xy, a preset dokłada
     obrót;
   - sp³: +z i trzy tetraedryczne przy azymutach 0/120/240°;
   - π i δ: x i y (m = ±1, ±2 w ramie wiązania).

   **Znaki i normy zostają nasze.** σ/π/δ biorą się z `bond_orbitals`, z normalizacją
   w metryce overlapu. Ramę DS (z = A→B, x = norm(pomocnicza × z), pomocnicza globalne z, przy
   równoległości y) podajemy jako `normal`. Wiązanie z hybryd składa się z dwóch hybryd
   skierowanych do siebie, a wiążący i antywiążący to ich suma i różnica w tej samej metryce.
   Stałych współczynników DS (`−s + p`, 1/√2) nie kopiujemy.
2. **Istniejące rodzaje** (`hydrogenic`, `hybrid`, `bond`, `combination`) zostają z dotychczasowym
   wyglądem: bezwzględne isovalue 0,1, krycie 0,55 i siatka 0,12 Å, chyba że styl mówi inaczej.
   Panel właściwości edytuje ich prawdziwe pola: n, l, m i Z; kierunek i partnera tylko do
   odczytu. Dowolne l z D17 jest nadal dostępne przez te rodzaje. Regresja: przykłady F2a–F2d
   i sceny NV⁻ renderują się tak samo jak przed F6e (porównanie pikseli).
3. **Styl orbitalu** (D23, tylko dokładne ID). Nowe pola:
   - `opacity`;
   - `iso` — tryb `enclosed` (ułamek prawdopodobieństwa jak w F2c) albo `fraction`
     (ułamek odniesienia |ψ| jak DS `isoFraction`), bezwzględne `isovalue` zostaje;
   - `resolution` (punkty na oś);
   - `smooth`.

   Przełączenie trybu usuwa bezwzględne `isovalue`. Domyślne dla presetów: krycie 0,75
   i rozdzielczość 48 (jak w DS), `iso: enclosed 0.9`.

   **Odstępstwo od DS 20%:**
   - w 2s największa ujemna amplituda to 13,5% maksimum przy jądrze, więc próg 20% chowa fazę
     ujemną, czyli dokładnie to, na co skarżył się prelegent;
   - maksimum próbek skacze z rozdzielczością (C 2s: 48³→49³ zmienia próg 0,211→0,598);
   - tryb `fraction` liczy więc odniesienie na stałej siatce, niezależnej od rozdzielczości
     wyświetlania, i jest do wyboru.

   Kolory płatów zostają nasze: niebieski +, pomarańczowy − (F2c).
4. **Pełna tablica Z_eff** w `zeff.yaml`: Clementi–Raimondi 1963 (H–Kr) i 1967 (do Rn), każda
   podpowłoka. Generuje ją skrypt `tools/zeff_table.py` przez `uvx --with mendeleev`, jawnie
   z `method="clementi"`, bo domyślnie mendeleev daje Slatera. Źródło jest w nagłówku pliku.
   Sprawdzone: Na 3s 2,5074, C 2p 3,1358, Cl 3p 6,1161.

   Wyniki generatora (86 pierwiastków, 810 podpowłok):
   - z 32 pierwiastków z pakietów DS 13 zgadza się do 0,01 (H, B, C, N, O, F, Mg, Al, Si, P,
     S, Cl, Ti);
   - 19 w DS nie jest wartościami Clementiego (błąd w danych DS): przesunięte powłoki,
     np. As 4s 7,449 to Clementi As 4p, Cu 4s 3,688 zamiast 5,842, Pb 6p 6,5 zamiast 12,39.
     Biorę wartości Clementiego;
   - nieobsadzone Mg 3p, Cd 5p i Mo 5p z DS znikają (D17: spoza tablicy jawne Z).
5. **Edycja `move`** (D29): site → pozycja w Å.
   - „Restore” usuwa tylko wakancję i podstawienie, a nowe „Reset position” usuwa
     przesunięcie.
   - Kotwice orbitali i obszarów oraz pomiary liczą się od pozycji po edycji. Maski D24 też.
   - `Structure.commit` przy przesunięciu przelicza orbitale zakotwiczone na tym site'cie,
     zamiast je usuwać. Usuwanie zostaje dla wakancji.
   - `set_source` traktuje przesunięcia jak inne edycje (te same ID i pierwiastki).
6. **Pomiary** (D28): rekordy `distance` i `angle`.
   - Punkty jako (site, shift); kąt to [ramię, wierzchołek, ramię] z przesunięciami obrazów.
     **Odstępstwo:** DS gubi przesunięcia kątów.
   - Pola `offset`, `rotation_degrees`, `align_to_bond`, `flipped`, `visible` i styl etykiety
     z wartościami domyślnymi DS (tekst (.92,.92,.85), skala 1).
   - Zerowe ramię albo odległość site'u do siebie to błąd walidacji.
7. **Trafienie z obrazem.** `Viewport.hit` zwraca `("site", id, shift)`. Zaznaczenie trzyma ID
   (dla edycji) i kolejność trafień z przesunięciami (dla pomiarów i par orbitali), więc
   pomiar site → jego obraz daje długość komórki, a nie zero.

### E1 — orbitale jako obiekty sceny DS (uwagi 7, 8, 9 i ankieta)

1. **Menu „Orbital” jak w DS.** Jest w menu Add (Shift+A, prawy przycisk) i pod przyciskiem
   „add orbital” na pasku pionowym.
   - Checkbox „Zakotwicz na N zaznaczonych atomach”.
   - Grupy: Atomowe, Hybrydy, Wiążące, Antywiążące, Wiązania z hybryd. Każdy preset ma
     podmenu płatków i pozycję „Wszystkie płatki (k)”.
   - Preset jednoośrodkowy dodaje jeden orbital na każdy zaznaczony atom. Dwuośrodkowy wymaga
     dokładnie dwóch atomów i bierze trafienie z obrazem albo najbliższy obraz.
   - Dodane orbitale zostają zaznaczone, a zaznaczenie atomów znika (jak w DS).
   - Bez zaznaczonych atomów i bez kotwiczenia orbital staje w środku widoku jako centrum
     swobodne. Kursora 3D nie ma.
   - Pole „Z dla powłok spoza tablicy” u góry menu: pozycja, której brakuje Z, jest wyłączona
     z podpisem „(wymaga Z: C 3d)”, dopóki pole jest puste (D17).
2. **Właściwości orbitalu jak w DS** (panel obiektu dla zaznaczonego orbitalu, każda zmiana to
   jeden krok undo, przeciąganie też jeden):
   - preset i płatek (combo), n i Z dla każdego centrum (checkbox „z tablicy”);
   - kotwica każdego centrum (checkbox) albo jego pozycja;
   - obrót (wyłączony dla dwuośrodkowych, jak w DS) i odwrócenie fazy;
   - kolory, krycie, tryb i wartość isovalue, rozdzielczość, gładkie cieniowanie.

   **Odstępstwo:** bez `scale` i `stretch` z DS. Zniekształcają ψ, a nie są fizyczne (D17).
3. **Rysowanie.** Oba płaty orbitalu to jedna siatka sortowana od tyłu (`merged_lobes`), więc
   półprzezroczysty orbital nie zasłania sam siebie. Między orbitalami zostaje kolejność
   rysowania, jak w DS.
4. **Szybkość.** Scenariusz pomiaru (rozszerzony `tools/studio_profile.py`, ten komputer):
   - NaCl 64 jony z wiązaniami;
   - trzy presety: para σ Cl–Na, sp³ na Cl i p na Na, rozdzielczość 48;
   - przeciąganie isovalue przez cały zakres suwaka, a osobno krycia.

   Cele:
   - p95 ≤ 33 ms na klatkę w trakcie przeciągania;
   - ≤ 300 ms od puszczenia suwaka do pełnej siatki;
   - zmiana krycia i koloru bez nowej siatki.

   Środki:
   - próbki ψ i gradient siatki w pamięci podręcznej; isovalue to tylko marching tetrahedra
     (zmierzone: 24³/32³/48³/64³ ≈ 9,5/15,4/30,9/62,9 ms);
   - w trakcie przeciągania podgląd 24–32³ z próbek przy progu z pełnej siatki;
   - tylko zmieniony orbital dostaje nową siatkę;
   - z wartości suwaka liczy się ostatnia w klatce;
   - pudełko rośnie, gdy niski próg wychodzi poza zapisane próbki.
5. **Zaznaczanie orbitali w widoku.**
   - Promień kontra trójkąty z pamięci podręcznej, wektoryzowane w NumPy (zmierzone 0,77 ms
     na 9292 trójkąty, pętla jak w DS 130 ms), wstępnie kula ograniczająca.
   - Najbliższe trafienie wygrywa z atomami i wiązaniami za nim. Węzeł i szczelina to pudło.
   - Ctrl/Shift jak przy atomach, Delete usuwa zaznaczone orbitale.
   - Tryby zaznaczania jak w DS: orbitale biorą tryby Ctrl+3, Ctrl+4 i Ctrl+5 (`pickLabels`).
6. **Panel Orbitals:** zostaje lista z widocznością i „Combine”. Znikają pola `n l m`, Z,
   „Add orbital”, „Add hybrid toward”, „Add set” i „Add bond pair”, które zastępuje menu.

### E2 — paski, ikony, tryby zaznaczania, domyślne, obrazy PBC (uwagi 1, 2, 3, 5, 6)

1. **Ikony DS** skopiowane do `src/physics_manim/studio/assets/icons/` jako dane pakietu
   (prośba prelegenta; DS nadal nie jest zależnością). Lista z
   `ViewportToolbars.cpp:293` i `ViewportVerticalToolbar.cpp:138`, w tym `tool-mode-*`.
   Ładowanie przez `hello_imgui.add_assets_search_path` i `im_texture_id_from_asset`.
   Font Awesome 6 z imgui_bundle doklejony do czcionki interfejsu (⅔ rozmiaru, jak w DS).
   Test: ikony są znajdowane w zainstalowanym pakiecie.
2. **Pasek poziomy** u góry widoku, w kolejności DS: a/b/c/a\*/b\*/c\*, orbit, rolka, krok
   obrotu, pan, krok pana, zoom, orientacja transformacji, pivot, Overlays, Elements, eksport.
   Pozycje bez odpowiednika u nas są pominięte. Rozmiary i kolory jak w DS (ikony 18,
   osie 20, skalowanie DPI). Na wąskim widoku pasek się przewija.
3. **Pasek pionowy** pod nim, po lewej, w kolejności DS: select, measure distance, measure
   angle, move, rotate, scale, box, circle, menu trybu zaznaczania, add orbital. Pomijam kursor
   3D, tekst, płaszczyzny, strzałki i dodawanie atomów (lista na końcu fazy).
4. **Tryby zaznaczania** Ctrl+1…5 jak w DS, także w menu na pasku pionowym. Macierz
   typ × tryb (klik, ramka i koło tak samo):

   | tryb | atomy | wiązania | etykiety pomiarów | orbitale |
   |---|---|---|---|---|
   | Ctrl+1 atomy | tak | — | — | — |
   | Ctrl+2 atomy + wiązania | tak | tak | — | — |
   | Ctrl+3 wiązania + etykiety | — | tak | tak | tak |
   | Ctrl+4 wszystko | tak | tak | tak | tak |
   | Ctrl+5 etykiety | — | — | tak | tak |

   Osie lokalne i krawędzie obszarów są klikalne w każdym trybie, jak dziś.
5. **Category domyślnie** w panelu Elements (życzenie prelegenta). Tak jak w DS dotyczy to
   kolorów tablicy okresowej, nie atomów.
6. **Gradient domyślnie** (zmiana D23): `style.yaml` dla zwykłych wiązań i wiązań do wakancji.
   `ends` zostaje do wyboru. Dotychczasowe przykłady bez jawnego trybu zmienią wygląd wiązań,
   co jest celem.
7. **Wiązania i obrazy periodyczne** to dwa osobne przełączniki w Overlays, a obrazy mają też
   przycisk na pasku poziomym.
   - „Periodic bonds” pochodzi z DS i domyślnie jest włączony.
   - „Periodic images” to **świadome rozszerzenie DS**, które ma domknięcie atomami tylko
     w podglądach tworzenia. Rysuje:
     - domknięcie komórki jak `AddBoundaryImageAtoms`, z tolerancją z `closed_cell`: ściany,
       krawędzie, narożniki, tylko osie z PBC, bez duplikatów;
     - atomy na końcach wiązań przez granicę.

   Obraz zachowuje (site, shift), dziedziczy styl, wakancję, ukrycie i maskę obszaru (D24)
   swojego site'u. Klik w obraz zaznacza site źródłowy i zapamiętuje trafienie z przesunięciem
   (EK 7). Obrazy nie trafiają do configu ani do `structure()`; to stan widoku. Film: opcja
   sceny `periodic_images` w `Structure`, domyślnie wyłączona.

### E3 — gizmo i transformacje modalne (uwaga 10)

1. **Sesja modalna jak DS `ModalTransform`:**
   - G/R/S. X/Y/Z wiąże z osią, Shift+X/Y/Z z płaszczyzną bez tej osi. Jak w DS kolejne
     naciśnięcie tej samej osi przechodzi: orientacja wybrana na pasku → druga orientacja →
     bez więzu;
   - liczby z klawiatury (cyfry, minus, kropka, `/`, Backspace; błędna liczba nie zatwierdza);
   - Ctrl przyciąga do 0,1 Å, 5° i 0,1 (Ctrl+Shift dziesięć razy drobniej);
   - Enter albo lewy przycisk zatwierdza, puszczenie uchwytu gizma też. Esc albo prawy
     przycisk przywraca stan;
   - Shift+R powtarza ostatnią zatwierdzoną transformację.

   Orientacja: Global, Local (aktywne osie D26), Lattice (wektory komórki, płaszczyzny skośne
   poprawnie). Pivot: środek zaznaczenia albo każdy obiekt osobno. Jedna transformacja to
   jeden krok undo, także dla zaznaczenia mieszanego. Podgląd zawsze liczony od stanu
   początkowego.
2. **Gizmo na ekranie** (tryby move/rotate/scale z paska pionowego), wymiary i kolory DS:
   - osie 100 px, groty 16×12, trzon 3,5 px;
   - kolory (230,70,70), (90,210,90), (90,150,240);
   - uchwyty płaszczyzn 34 px od środka (połowa boku 7), końcówki skali 7, środek 12;
   - pierścienie obrotu o promieniu 72 (trafienie 10 px), trackball 100;
   - złoty kolor pod kursorem dla skali i obrotu.

   Uchwyty wygrywają z wyborem obiektów. Rzuty i promienie liczy `viewport.py`.
3. **Co da się przekształcać** (tylko obiekty, które istnieją, D22):
   - atomy: G tworzy edycję `move` (EK 5); R (od F6f) obraca pozycje zaznaczonych atomów wokół
     pivota i zapisuje je jako `move` (kotwice i wiązania liczone od nowych pozycji, jedno
     undo); przy pivocie „każdy osobno” albo jednym atomie R nie zmienia pozycji i pasek
     stanu to mówi; S skaluje odległości od pivota tak samo;
   - osie lokalne: G i R;
   - obszary ukrywania: G, R i S;
   - orbitale: G odczepia i przesuwa centra, R obraca preset jednoośrodkowy, a dwuośrodkowy
     odczepia i obraca centra wokół pivota. **Odstępstwo:** brak S, bo nie ma `scale`;
   - etykiety pomiarów: G przesuwa (`offset`), R obraca (`rotation_degrees`), S skaluje (styl).

### E4 — pomiary i etykiety (uwaga 4)

1. **Skróty DS:**
   - M dodaje odległości dla zaznaczonych, Alt+M usuwa je z zaznaczonych;
   - Ctrl+M dodaje odległości dla wszystkich narysowanych wiązań, Ctrl+Alt+M usuwa wszystkie
     odległości;
   - z Shift to samo dla kątów („wszystkie” = każdy kąt między wiązaniami przy każdym atomie);
   - dwa zaznaczone atomy bez wiązania też dają odległość. Kąt z trzech atomów: wierzchołek
     z wiązań, inaczej środkowy w kolejności klikania;
   - M bez zaznaczenia włącza narzędzie: dwa kliknięcia to odległość, a Shift+M i trzy
     kliknięcia to kąt;
   - A przełącza wyrównanie do wiązania dla wszystkich etykiet, F obraca o 180° zaznaczone
     wyrównane etykiety odległości;
   - Ctrl+Shift+./, zmienia skalę zaznaczonych etykiet o 0,1 (w zakresie 0,2–5).

   Dodawanie jest idempotentne. Przyciski „measure distance” i „measure angle” są na pasku
   pionowym.
2. **Etykiety:** billboard, 2 miejsca po przecinku dla Å, 1 dla stopni, rysowane na końcu bez
   testu głębi, jak w DS. W Studio to obiekty zaznaczalne (tryby z tabeli E2).
3. **Film:** `Structure` rysuje pomiary z configu tak samo, więc zapisane pomiary trafiają do
   filmu. „Bond lengths” w Overlays zostaje jako podgląd edytora.

### E5 — wygląd zaznaczenia jak w DS (uwaga 6), na końcu

1. **Najpierw próbna implementacja** na jednej kuli, jednym wiązaniu i orbitalu z węzłem.
   Sprawdza:
   - powłokę rozszerzoną wzdłuż normalnych o 2 px w kolorze (.91,.52,.02);
   - odrzucanie przednich fragmentów przez `replace_shader_code` i kierunek nawinięcia;
   - kolejność: powłoka przed ciałem, zapis głębi wyłączony na czas powłoki i przywrócony;
   - stałe 2 px przy zoomie.

   Wynik próby trafia do PLAN, zanim powstanie reszta. Jeśli manimgl 1.7.2 na to nie pozwala,
   przerywam i pytam prelegenta. Wariantu 2D nie przyjmuję sam: nie obrysuje wklęsłych
   orbitali ani zasłonięć.
2. **Zakres:** atomy, wiązania i orbitale. Etykiety dostają obrys i 45% odcień, jak w DS.
   Ciała zachowują kolory. Bez podświetlenia pod kursorem (DS go nie ma). W filmie żadnych
   znaczników edytora. Zastępuje płaskie kółka i linie z F6c.
3. Sprawdzenie, czy cienka pozioma linia na zrzucie prelegenta to ramka filmu 16:9.

Zrobione (2026-11-11; codex w tle, przejrzane tutaj, 0c10763):
- **Próba udana bez forka** (`tools/e5_outline_trial.py`, `reports/F6e-E5-trial.md`):
  - powłoka współdzieli dane wierzchołków ciała;
  - `replace_shader_code` przesuwa ją wzdłuż normalnej w płaszczyźnie prostopadłej do kamery
    o `2 * pixel_size * w`, jak w DS `isosurface.vert`, a `gl_FrontFacing` odrzuca przody;
  - `SelectionShells.render` rysuje przed ciałami z `ctx.fbo.depth_mask = False` w
    `try/finally`;
  - pokrycie brzegu wynosi 2,00 px i 2,25 px przy dwóch zoomach, zasłanianie się zgadza.
- **Ograniczenie:** przez półprzezroczyste ciało widać też powłokę za nim, jak przy kolejności
  DS.
- **Zakres jak w punkcie 2:**
  - powłoki należą do `Viewport` i nie trafiają do `Structure` ani do eksportu PNG;
  - etykiety mają obrys z 16 przesuniętych rysowań tekstu ImGui (przybliżenie MSDF DS) i 45%
    odcień.
- **Pozioma linia** to kadr 16:9 z `film_frame()`.
- **NaCl 64, wszystkie atomy zaznaczone, obrót:** p95 15,8 ms (`reports/F6e-E5-profile.txt`). NaCl 512 przekracza
  własny próg w tej fazie (p95 77 ms) i przy skali wiązań. To poza F6e, jak spike dużej sceny.

### Akceptacja F6e

1. Testy bez GUI dla każdego pakietu:
   - EK: zapis i odczyt YAML; walidacja; tabela płatków na punktach dla każdego presetu i płatka
     (orientacje jak w DS, znaki i normy jak u nas); `phase_flipped` w `Combination`; tablica Z;
     move + restore + reset; kotwice po przesunięciu; pomiar site → obraz = długość komórki;
   - E1: N atomów daje N orbitali; pozycja wymagająca Z jest wyłączona; jeden krok undo na
     przeciągnięcie; krycie bez nowej siatki; isovalue bez nowego ψ; 2s i 3s pokazują obie
     fazy przy `enclosed 0.9`; σ 3p z ankiety pokazuje fazę ujemną; zaznaczanie;
   - E2: obrazy na NaCl, w komórce skośnej i przy osiach bez PBC; zaznaczenie źródła; macierz
     trybów; Category i gradient domyślnie; ikony w pakiecie;
   - E3: macierz więzów i orientacji, liczby, przyciąganie, Esc, powtórka, jedno undo, kamery
     obrócone i perspektywiczne;
   - E4: PBC, kąt, zerowe ramię, macierz modyfikatorów, trwałość, undo, zgodność Studio
     z filmem (piksele);
   - regresja: przykłady F2a–F2d i sceny NV⁻ bez zmian (poza gradientem wiązań).
2. Każdy pakiet ma drugi przypadek (D22): molekuła XYZ albo komórka skośna.
3. W prawdziwym oknie (silnik testów ImGui) na NaCl 64:
   - scenariusz z E1.4 i przeciąganie gizma: p95 ≤ 33 ms;
   - zrzuty pasków (także przy 150% DPI i na wąskim widoku), menu orbitali, gizma
     i zaznaczenia obejrzane przeze mnie przed przekazaniem.
4. Ankieta z prelegentem (pytania z oczekiwanym wynikiem, odpowiedź działa / nie działa
   z uwagą).

### Poza F6e (do decyzji prelegenta)

Z DS jeszcze nie przenoszę: płaszczyzn, strzałek i krzywych (uwaga 6 wymienia ich
zaznaczanie), narzędzia tekstu, kursora 3D, dodawania atomów, historii widoków (V, Shift+V),
kopiowania i duplikowania (Ctrl+C/D/V, Shift+D), porównania przemieszczeń. Każde z nich może być
osobną fazą, jeśli prelegent ich potrzebuje. Uwaga 6 jest spełniona dla obiektów, które
istnieją.

## F6f — ankieta F6e i ustawienia (2026-11-11)

Ankieta F6e na `nacl.vasp` (odpowiedzi w `docs/surveys/f6e.md`): F (gizmo) i G (pomiary) działają;
A, B, D, E, H częściowo; C — σ* „zdecydowanie nie wygląda jak σ*” (→ F2e, D30). Prelegent prosi
też o ustawienia. Pakiet F6f (codex, gałąź `f6f`):

1. Okno ustawień jak w DS, zapis per użytkownik (nie w YAML sceny): skala UI/ikon, rozmiar
   etykiet, grubość obrysu, rzutowanie, domyślna część radialna (D30).
2. Ikony pasków i etykiety długości wiązań za małe — rozmiary z DS, skalowane ustawieniami i DPI.
3. Rzutowanie ortograficzne domyślnie, przełącznik na perspektywę (pasek i ustawienia);
   trafianie, gizmo, pomiary, obrys i kadr filmu poprawne w obu.
4. R na atomach nic nie robi (G działa) — przyczyna, test, poprawka; S sprawdzone.
5. Obrys niepełny (atom tylko na części brzegu, wiązanie prawie bez) i za cienki — przyczyna,
   testy pikselowe z sąsiadami w obu rzutowaniach, grubość domyślna jak DS albo 3 px.
6. Przeciąganie Z spada do 2–3 FPS — podgląd zgrubny w trakcie jak isovalue, pełna jakość po
   puszczeniu (≤ 300 ms). Pomiar: `tools/studio_profile.py`, NaCl 64, trzy presety
   (p, σ*, sp³), rozdzielczość 96, Z przeciągane 1 → 8; p95 ≤ 33 ms w trakcie.
7. Znaczniki „(?)” z podpowiedzią przy polach orbitali (Z i inne).
8. Menu „Osie defektu” jak w DS (`ViewportDefectFrame.cpp`, `DrawDefectFrameMenu` i
   `DrawDefectFrameAddMenu`), w miejscu, gdzie DS je ma: na istniejących osiach i bieżącym
   zaznaczeniu atomów — „z w stronę zaznaczenia” (początek zostaje), „x w stronę zaznaczenia”,
   „Osie globalne”, „Osie kryształu (z = c)”, „Z osi zaznaczonego obiektu” (orbital z własną ramą),
   „Zaznacz osie”; bez osi — menu dodawania (już jest w Shift+A). Jedno undo na komendę.
   Prośba z testu na diamencie 2026-11-11 („align empty z to selection oraz set, oraz set defect
   local axes”).

Test na diamencie (2026-11-11): R na grupie ≥ 3 atomów z pivotem „Selection centre” nadal nic
nie robi — punkt 4 musi to odtworzyć dokładnie (`examples/data/diamond.vasp`).

Ustawienia użytkownika dotyczą wyglądu edytora (skala UI, ikony, obrys, rzutowanie widoku,
domyślny model radialny nowych orbitali); styl zapisany w scenie (np. rozmiar etykiet w filmie)
ma pierwszeństwo przed ustawieniem dla filmu, ustawienie zmienia tylko podgląd w Studio.

Akceptacja: testy regresji bez GUI, drugi przypadek (D22: `examples/data/water.xyz` dla
rzutowania i R), ustawienia przetrwają restart, zrzuty `reports/F6f-*.png` obejrzane, pomiar
FPS z punktu 6, ponowna ankieta punktów A, B, D, E, H.

Zrobione (2026-11-11; codex w tle, przejrzane tutaj; cc103c4, 2fbf019):
- 1–7 jak wyżej: Tools → Preferences (zapis per użytkownik), większe ikony i etykiety, ortografia
  domyślnie z przełącznikiem, R/S na pozycjach atomów (przyczyna: E3 ograniczał atomy do G),
  obrys 3 px bez wymazywania przez ciała rysowane później, podgląd Z, znaczniki „(?)”.
- 8: menu osi defektu DS pod prawym kliknięciem; domyślny model radialny w Preferences.
- Regresja F6f (suwaki p95 56–99 ms przez rekurencyjną podmianę shadera rzutowania) usunięta.
- NaCl 64 na `dev`: wszystkie fazy w celu, najgorsze p95 17 ms; Z 19,7 ms. 1139 testów.
- Ponowny test prelegenta 2026-11-12 na diamencie: działa. F6e i F6f zamknięte.

## F2e — część radialna Slatera (D30)

- `radial: slater | hydrogenic` w rekordach orbitali (preset, `Hydrogenic`, `Hybrid`,
  `BondOrbital`), YAML i walidacja; brak pola = `hydrogenic`.
- Funkcja radialna Slatera znormalizowana numerycznie i analitycznie (test ±1e-6), Z_eff jak dla
  wodoropodobnych; hybrydy i pary σ/π/δ z tą samą częścią radialną na obu centrach.
- Studio: nowe orbitale `slater` (z ustawień F6f), pole w właściwościach; stare rekordy bez zmian.
- `radial` wchodzi do tożsamości `AtomicOrbital`, kluczy cache i warunków skrótów overlapu
  (`quantum_chem.py` zakłada ortonormalność różnych n przy wspólnym centrum — prawda tylko dla
  wodoropodobnych); overlap STO–STO i STO–wodoropodobny liczony, testy normalizacji kombinacji.
- Fazy hybryd: `hybrid()` kompensuje znaki zewnętrznych płatów Laguerre'a czynnikami (−1)^(n−1)
  i (−1)^(n−2); dla Slatera (R > 0) bez tych czynników. Test: duży płat sp/sp²/sp³ w żądanym
  kierunku, hybrydy skierowane ku sobie składają się konstruktywnie (oba modele).
- **Odstępstwo od DS (D27):** DS ma tylko część wodoropodobną.
- Testy: σ* 3p–3p (Cl–Cl) bez węzłów radialnych — dokładnie jedna płaszczyzna węzłowa między
  atomami; 2s bez węzła przy jądrze; regresja pikseli F2a–F2d i filmu NV⁻ (bez zmian).
- Przypadek z ankiety osobno: σ* Cl 3p (Z tablicowe) – Na 3p (Z = 2,5), d = 2,82 Å, iso enclosed
  0,79: przekrój ψ ze znakiem wzdłuż osi i w płaszczyźnie zawierającej oś, oba modele.
  Asymetria płatów wynika z różnych Z (fizyka pary heterojądrowej, zostaje); Slater usuwa
  pierścienie z węzłów radialnych 3p. Dodatkowe zera z interferencji, jeśli są, opisane w raporcie
  i pokazane prelegentowi.
- Obrazek porównawczy σ, σ*, π, π* dla Cl–Cl i Cl–Na w obu modelach: `reports/F2e-*.png`.

Zrobione (2026-11-11; codex w tle, przejrzane tutaj, 5ba72c5):
- `radial` we wszystkich rekordach i `AtomicOrbital`; brak pola = `hydrogenic` (piksele starych
  scen bez zmian); Studio tworzy `slater`, combo z podpowiedzią w Properties.
- Kryterium testu σ* poprawione: na osi pp σ* zmienia znak w kątowych węzłach obu p (przy
  jądrach) i w płaszczyźnie środkowej — 3 razy dla Slatera, więcej dla wodoropodobnego 3p.
  „Jedna płaszczyzna węzłowa między atomami” była prawdą; „jedna zmiana znaku na osi” nie.
- `reports/F2e-compare.png`: Slater usuwa wewnętrzne płaty radialne 3p; Cl–Na zostaje
  asymetryczne (różne Z).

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

Zrobione (2026-11-08; codex w tle, przejrzane tutaj):
- `core/group_theory.py` i `core/data/character_tables.yaml` (C3v, Td; Cotton):
  - grupa z macierzy kartezjańskich, klasy sprzężone dopasowane do tablicy (rząd, det,
    ślad, liczność; niejednoznaczne odrzucane);
  - grupa site'u (także pustego) ze spglib;
  - reprezentacja na orbitalach (dokładne permutacje hybryd albo na siatce z kontrolą
    niezmienniczości), redukcja, projektory, SALC ortonormalne w metryce S;
  - mieszanie dwóch A1 z jawnym kątem.
- NV⁻ w `examples/nv_symmetry.py` (konwencje Doherty 2011: e_x ∝ 2C1 − C2 − C3,
  e_y ∝ C2 − C3). Przykład zwraca osie lokalne D26: z od N ku wakancji, x ku C1, C2 po
  stronie y > 0. Dzięki temu e_x i e_y transformują się jak x i y (runda 17).
- Akceptacja:
  1. Γσ = 2A1 ⊕ E;
  2. podprzestrzenie, tablica mnożenia, ślady;
  3. 3m;
  4. C†SC = I z dokładnością 1e-16;
  5. wakancja w diamencie: −43m, A1 ⊕ T2.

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

Zrobione (2026-11-08; codex w tle, przejrzane tutaj):
- `core/many_body.py`:
  - wyznaczniki N elektronów w M orbitalach (spin-orbitale przeplecione: 2p = (p, ↑),
    2p+1 = (p, ↓); rosnąca kolejność kreacji, znaki fermionowe);
  - pełna baza, S_z, S±, S², macierz gęstości jednocząstkowej;
  - gęstości aktywna, pełna (z zamrożonym rdzeniem) i spinowa.
- `examples/nv_states.py`: 14 stanów konfiguracyjnych z tabeli 1 i równania (4) Dohertyego
  2011; 4 elektrony aktywne nad zamrożoną parą a₁′; bez mieszania ¹E–¹E′ z równania (9).
- `ce/levels.py`:
  - schemat poziomów (liczby tylko cytowane: przerwa 5,48 eV w pobliżu 0 K, ZPL 1,945 eV);
  - diagram obsadzeń (wzór DS);
  - ket jako `MathTex` z adresowalnymi spin-orbitalami;
  - wypełnianie, przejście ³A₂ ↔ ³E, ISC jako cytowany schemat (Goldman 2015) bez
    szybkości;
  - scena `examples/f4_nv_levels.py`, mp4 na stronie.
- Testy LaTeX w CE działają w katalogu tymczasowym ze ścieżkami względnymi: `dvisvgm`
  z MiKTeX 3.2 uruchomiony z Pythona nie przyjmuje bezwzględnej ścieżki `--output`
  (błąd Windows 87). Render z katalogu projektu działa.
- Akceptacja:
  1. S², S_z ≤ 1e-10 dla wszystkich 14 stanów;
  2. ∫ gęstość aktywna 4, pełna 6, spinowa ³A₂(+1) 2 = |e_x|² + |e_y|²;
  3. ¹E i ³E — test podprzestrzeni;
  4. każda liczba na diagramie ma źródło w kodzie;
  5. 2 e w 2 orbitalach: S² = 2 (×3), 0 (×3).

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
