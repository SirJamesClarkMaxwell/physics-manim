# physics-manim — log recenzji adwersaryjnych

---

## Runda 1 — codex, 2026-11-06: SPEC D1–D21, PLAN F0–F6

Recenzent: `codex exec -s read-only` (codex-cli 0.160.0). Zakres: `CLAUDE.md`, `SPEC.md`
D1–D21, `PLAN.md` F0–F6 i B1–B3, `docs/brief.md` jako kontekst; twierdzenia weryfikowane
w manimgl 1.7.2 i CE 0.22.1 w `.venv`, w `../manim-sceneview` i w płytkim klonie Defect-Studio.
Odpowiedź poniżej bez zmian.

Plan wymaga poprawek przed implementacją. Najpoważniejsze problemy dotyczą przejścia SALC → orbitale NV⁻, testów reprezentacji E oraz odtwarzania stanu z YAML. Nie znalazłem podstaw, by uznać samą kompozycję klipu GL w CE za niewykonalną.

Sprawdziłem dokumenty i wskazany kod. Zainstalowane wersje to **manimgl 1.7.2 i CE 0.22.1**. Poniżej `DS/` oznacza wskazany klon Defect-Studio.

1. **[KRYTYCZNE] Brakuje przejścia od dwóch SALC typu A₁ do orbitalu a₁ używanego w F4.**

   **Dowód:** `PLAN.md:107` kończy F3 na `a1(N), a1(C), e_x, e_y`; `PLAN.md:119` zaczyna obsadzanie pojedynczego `a1`. Sama symetria nie wyznacza mieszania dwóch kopii A₁. Przy niezerowym overlapie samo unormowanie każdego SALC nie gwarantuje również ich wzajemnej ortogonalności. [Doherty i in., sekcja 2, równanie 3 i dalszy opis](https://arxiv.org/pdf/1008.5224) rozróżniają ortogonalizację oraz mieszanie prowadzące do dwóch orbitali a₁.

   **Konsekwencja:** implementator musi arbitralnie wybrać orbital obsadzany w F4; różne implementacje dadzą różne gęstości i obrazy przejścia optycznego, przechodząc obecne testy.

   **Poprawka planu:** określić jedną cytowaną konwencję mieszania A₁, jawnie oznaczoną jako parametr modelu, oraz wymagać `C†SC = I` dla końcowej bazy MO.

2. **[KRYTYCZNE] Test charakteru pojedynczego SALC jest błędny dla reprezentacji E.**

   **Dowód:** `PLAN.md:112` wymaga, aby „każdy SALC” dawał charakter zgodny z tablicą; `PLAN.md:129` powtarza ten test dla stanów wieloelektronowych. Obrót C₃ miesza `e_x` i `e_y`. Charakter −1 jest śladem macierzy na całej dwuwymiarowej przestrzeni E; pojedynczy znormalizowany składnik ma dla tego obrotu element diagonalny −1/2.

   **Konsekwencja:** poprawna implementacja może nie przejść odbioru albo test zostanie napisany tak, aby sprawdzał niewłaściwą wielkość.

   **Poprawka planu:** wyznaczać macierze działania na całych podprzestrzeniach irrep, sprawdzać domknięcie działania, relacje grupowe i ich ślady. Dla wieloelektronowego ¹E testować oba składniki razem.

3. **[WAŻNE] Czterelektronowa przestrzeń aktywna nie została odróżniona od sześciu elektronów NV⁻.**

   **Dowód:** `PLAN.md:119` podaje konfiguracje `a1²e²` i `a1¹e³`, bez zamrożonego, podwójnie obsadzonego niższego orbitalu a₁. Jednocześnie obiecuje ogólną „gęstość”. [Model Doherty’ego](https://arxiv.org/pdf/1008.5224) jawnie pomija tę zamkniętą powłokę dopiero po określeniu pełnych konfiguracji sześciu elektronów.

   **Konsekwencja:** całka gęstości równa 4 może zostać przedstawiona jako pełna gęstość elektronów defektu. Test gęstości spinowej tego nie wykryje, bo zamknięta powłoka nie wnosi spinu.

   **Poprawka planu:** zadeklarować cztery elektrony aktywne i dwa zamrożone. Rozróżnić gęstość aktywną od pełnej oraz dodać odpowiednie testy całek: 4 albo 6.

4. **[WAŻNE] Weryfikacja spinowa nie obejmuje stanu docelowego przejścia optycznego.**

   **Dowód:** F4 obejmuje `a1¹e³`, ³E i animację ³A₂ → ³E (`PLAN.md:120`, `PLAN.md:124`), ale kryteria `PLAN.md:127` i `PLAN.md:129` sprawdzają wyłącznie stany konfiguracji podstawowej. Brakuje też tolerancji i sprecyzowania, czy sprawdzane jest równanie własne, czy tylko wartość oczekiwana.

   **Konsekwencja:** błędne znaki kombinacji wyznaczników lub błędna symetria ³E nie blokują odbioru finalnego filmu.

   **Poprawka planu:** objąć testami również pokazywane stany wzbudzone. W jednostkach ħ = 1 wymagać małej normy reszt `S²ψ − S(S+1)ψ` i `S_zψ − m_sψ`; dla tripletu wartością własną S² jest **2**, nie 1. Ustalić tolerancję i kolejność spin-orbitali.

5. **[WAŻNE] Porównanie radialnych próbek DS nie określa fazy, jednostek ani zachowania przy węźle.**

   **Dowód:** `PLAN.md:97` wymaga punktowej zgodności względnej ±1e−4. W `DS/install/app/assets/atoms/elements/C.atom.yaml:12` i `:75` zapisano zakresy siatek, ale nie jednostkę długości. Po zdekodowaniu próbek C i N otrzymałem zgodność kształtu z funkcjami wodoropodobnymi dla promienia w Å, lecz z **przeciwnym globalnym znakiem** względem standardowej konwencji radialnej. Względny błąd przy węźle 2s jest ponadto źle uwarunkowany.

   **Konsekwencja:** fizycznie równoważne funkcje obleją test; niezależne „naprawianie” znaków może później zmienić orientację hybryd przy zachowaniu tych samych współczynników.

   **Poprawka planu:** zapisać jednostkę, wartość promienia Bohra i wspólną konwencję faz radialnych oraz harmonik. Zastosować tolerancję mieszaną absolutną/względną, z jawną obsługą otoczenia węzłów.

6. **[WAŻNE] Interpolacja współczynników nie gwarantuje znormalizowanego orbitalu.**

   **Dowód:** `PLAN.md:91` nazywa stany pośrednie prawdziwymi kombinacjami liniowymi, ale nie wymaga renormalizacji w metryce S. Dla interpolacji między dwoma ortogonalnymi, unormowanymi orbitalami współczynniki `(1/2, 1/2)` dają normę kwadratową 1/2. Dla równoważnych fazowo końców `c` i `−c` interpolacja przechodzi przez funkcję zerową.

   **Konsekwencja:** podczas animacji zmienia się norma i rozmiar izopowierzchni z przyczyn niezwiązanych z pokazywaną fizyką; możliwe jest dzielenie przez zero.

   **Poprawka planu:** ustalić fazy końców, normalizować przez `sqrt(c†Sc)` i określić zachowanie dla zerowej normy. Dodać test normy w punktach pośrednich oraz przypadku przeciwnych faz.

7. **[WAŻNE] B2 bezpodstawnie wymaga własnego shadera.**

   **Dowód:** `PLAN.md:37`–`39` wyprowadza konieczność własnego shadera z parametryzacji UV klasy `Surface`. Tymczasem `.venv/Lib/site-packages/manimlib/mobject/types/surface.py:26` definiuje bufor pozycji, dwóch kierunków stycznych i RGBA; `:123` udostępnia indeksy trójkątów, a `:215` przekazuje je rendererowi. Shader `manimlib/shaders/surface/vert.glsl:20` oblicza normalną z tych kierunków.

   **Konsekwencja:** plan narzuca dodatkowy kod renderujący, zanim sprawdzi możliwość użycia istniejącego pipeline’u.

   **Poprawka planu:** zmienić B2 na PoC adaptera dowolnego mesha z istniejącym shaderem powierzchni. Własny shader dopuścić dopiero po wykazaniu konkretnego ograniczenia. Nie oznacza to, że gotowy publiczny mobject dowolnego mesha już istnieje.

8. **[WAŻNE] Kula nie sprawdza głównego ryzyka B2: przezroczystości nakładających się obiektów.**

   **Dowód:** `PLAN.md:83` wymaga przezroczystości i głębi, ale jedyny liczbowy test mesha w `PLAN.md:100` mierzy pole powierzchni kuli. manimgl udostępnia sortowanie trójkątów w obrębie powierzchni (`manimlib/mobject/types/surface.py:198`), co samo nie dowodzi poprawnego mieszania kilku przecinających się przezroczystych obiektów.

   **Konsekwencja:** B2 może przejść mimo znikających tylnych płatów albo błędnego zasłaniania orbitali przez atomy.

   **Poprawka planu:** dodać do PoC dwa nakładające się podpisane meshe i nieprzezroczysty atom, oglądane z kilku stron. Określić oczekiwane zasłanianie i dopuszczalne artefakty.

9. **[WAŻNE] Bramki wydajności nie rozstrzygają wykonalności animacji.**

   **Dowód:** B1 pozostawia próg „do ustalenia” (`PLAN.md:73`), a odbiór wymaga jedynie zapisania pomiaru (`:78`). F2 mierzy samo meshowanie 64³ poniżej 200 ms (`:101`), choć `:91` wymaga odbudowy w każdej klatce. Nie mierzy obliczania pola, normalnych, transferu mesha ani renderowania.

   **Konsekwencja:** dowolnie wolny kryształ może formalnie zaliczyć B1. Mesh zajmujący 190 ms zaliczy F2, choć sama ta operacja ogranicza aktualizacje do około 5,3/s.

   **Poprawka planu:** przed pomiarem określić sprzęt, geometrię, rozdzielczość sfer, liczbę orbitali i progi. Osobno ustalić wymagania podglądu oraz renderu offline; mierzyć pełną aktualizację klatki, nie tylko ekstrakcję trójkątów.

10. **[WAŻNE] Integracja obu silników jest odłożona wbrew decyzji „od pierwszego wycinka”.**

    **Dowód:** `SPEC.md:16` wyklucza etap „wszystko w GL”, a `SPEC.md:29` wymaga sceneview od pierwszego wycinka. Tymczasem F1 i F2 odbierane są jako samodzielne filmy GL (`PLAN.md:77`, `:102`), zależność i B3 pojawiają się dopiero w F5 (`:133`). Obecny adapter CE używa `ImageMobject` i jawnie opisuje obsługę **Cairo** (`../manim-sceneview/src/manimsceneview/scene_view.py:131`).

    **Konsekwencja:** docelowa ścieżka renderowania pozostaje niesprawdzona przez kilka faz; określenie „CE” nie ustala wspieranego renderera.

    **Poprawka planu:** przenieść minimalny test B3 do F1: klip GL w scenie CE Cairo plus zdarzenie kontrolne zsynchronizowane do jednej klatki. Pełną choreografię pozostawić w F5.

11. **[KRYTYCZNE] Schemat YAML nie potrafi odtworzyć operacji wymaganych przez Studio.**

    **Dowód:** zakres configu F0 (`PLAN.md:55`) obejmuje źródło, supercelę, widoczność, wiązania i styl. F6 wymaga zapisu wakancji, podstawienia i orbitali (`:150`, `:153`) oraz odtworzenia tej samej sceny (`:155`). Nie określono zapisu tych zmian domenowych ani definicji orbitali.

    **Konsekwencja:** zapis może poprawnie przejść test F0, a po otwarciu przywrócić usunięty atom, zgubić N lub orbitale.

    **Poprawka planu:** rozszerzyć jawny kontrakt YAML v1 o zmiany gatunku/wakancji powiązane ze stabilnymi ID oraz potrzebne definicje orbitali. Test round-trip wykonać na strukturze **po** tych operacjach.

12. **[WAŻNE] Port siatki DS wymaga jawnej zmiany konwencji współrzędnych.**

    **Dowód:** `PLAN.md:89` nakazuje port meshera. `DS/src/Renderer/Scene/IsosurfaceMesher.cpp:140` wyznacza pozycje przez `offset/dimensions`, co odpowiada siatce periodycznej bez powtórzonego końca przedziału; `:144` nie dodaje początku lokalnego pudełka.

    **Konsekwencja:** bezpośrednie użycie z lokalną siatką analityczną `linspace(min, max, N)` przesunie mesh i zmieni jego skalę. Dla N = 64 współrzędne zostaną pomnożone przez 63/64, a pole powierzchni zmniejszy się o około 3,1% — ponad próg testu kuli.

    **Poprawka planu:** ustalić kontrakt siatki: początek, krok, osie i obecność końców przedziału. Dodać test kuli poza początkiem układu, na siatce o różnych krokach osi.

13. **[WAŻNE] Poziomy energii i ISC nie mają określonego statusu fizycznego.**

    **Dowód:** F2 i F3 dostarczają kształty orbitali oraz symetrię, bez Hamiltonianu wyznaczającego energie. F4 dodaje diagram energetyczny, 1.945 eV i ISC (`PLAN.md:122`–`124`), lecz nie podaje parametrów ani kryteriów poprawności tych elementów.

    **Konsekwencja:** film może sugerować, że energie i przejścia wynikają z analitycznych orbitali. Wartość 1.945 eV oznacza ZPL; sama interpolacja orbitali nie wyznacza ani tej energii, ani procesu ISC.

    **Poprawka planu:** oznaczyć diagram jako schemat z cytowanymi energiami empirycznymi i podpisać 1.945 eV jako ZPL. ISC ograniczyć jawnie do cytowanego schematu przejść albo usunąć z pierwszego wycinka; obliczanie szybkości wymaga osobnego modelu.

14. **[WAŻNE] F2 rozszerza pierwszy wycinek daleko poza jego potrzeby i testy.**

    **Dowód:** `SPEC.md:58` wymaga dowolnych n, l, m; `PLAN.md:85`–`88` dodaje tablice pierwiastków, dowolne l, sp/sp² oraz π/δ. Testy obejmują tylko n ≤ 4, l ≤ 3 i próbki C/N (`:96`–`98`). Tablice Z_eff nie zapewniają wartości dla dowolnych wzbudzonych powłok.

    **Konsekwencja:** zakończenie NV⁻ zależy od szerokiego katalogu chemicznego, którego kompletności nie da się ocenić obecnymi kryteriami.

    **Poprawka planu:** dla pierwszego wycinka ograniczyć gwarantowane dane do C/N 2s, 2p, zorientowanych sp³ i kombinacji potrzebnych NV⁻. Ogólne wzory mogą pozostać, ale obsługę pozostałych powłok i konstruktorów przenieść poza odbiór tego wycinka.

15. **[DROBNE] Twierdzenie o obu płatach „w jednym przebiegu” nie zgadza się z CPU DS.**

    **Dowód:** `PLAN.md:26` opisuje jeden przebieg, ale `DS/src/Renderer/Scene/IsosurfaceMesher.cpp:170` i `:171` osobno wywołują `GenerateLobeMesh` dla znaków +1 i −1; każde wywołanie przechodzi całą siatkę.

    **Konsekwencja:** opis referencji zaniża pracę portowanego algorytmu i utrudnia interpretację benchmarku.

    **Poprawka planu:** poprawić opis na dwa przebiegi. Wspólny przebieg traktować jako ewentualną optymalizację podlegającą pomiarowi.

Nie modyfikowałem plików ani nie uruchamiałem renderów GPU; wykonałem odczyt kodu i obliczenia kontrolne próbek radialnych. Wydajność i jakość przezroczystości pozostają niepotwierdzone.

### Co weszło do planu

Claude zweryfikował w kodzie #7 (`manimlib/mobject/types/surface.py`: `data_dtype`,
`triangle_indices`, `shaders/surface/vert.glsl`: normalna z `cross(du, dv)`) i #10
(`manim-sceneview/src/manimsceneview/scene_view.py`, `_ce_class`: `ImageMobject`, Cairo).

- **#1, #2** → F3: mieszanie A₁ według Doherty i in. (2011) jako jawny parametr modelu,
  C†SC = I; test na całych podprzestrzeniach irrep (domknięcie, tablica mnożenia, ślady).
- **#3, #4** → F4: 4 elektrony aktywne + a₁′ zamrożony; gęstość aktywna 4 / pełna 6; reszty
  ‖S²ψ − S(S+1)ψ‖ i ‖S_zψ − m_sψ‖ dla wszystkich pokazywanych stanów, w tym ³E.
- **#5** → Konwencje (jednostki, a₀, fazy) i F2a.2 (wyrównanie znaku, tolerancja absolutna).
- **#6** → F2a: ustalanie faz końców, normalizacja √(c†Sc), błąd przy normie zerowej; F2a.6.
- **#7, #8** → B2: adapter na istniejącym shaderze `Surface`; PoC z dwoma meshami ± i atomem
  z 4 stron.
- **#9** → sprzęt pomiarów, geometria B1 (5×5×5), progi „(propozycja)”, pomiar pełnej
  aktualizacji klatki w F2a.8.
- **#10** → B3 minimalne w F1; renderer gospodarza CE (Cairo) w „Do decyzji”.
- **#11** → F0: kontrakt YAML v1 z edycjami domenowymi po ID i definicjami orbitali;
  round-trip po edycjach.
- **#12** → Konwencje: kontrakt siatki; F2a.5 kula poza początkiem, różne kroki osi.
- **#13** → Konwencje (źródło każdej liczby), F4: schemat z cytowanymi energiami, ZPL 1.945 eV,
  ISC tylko jako schemat.
- **#14 — przyjęte częściowo.** Zakres orbitali zostaje (decyzja prelegenta D17: σ/σ*, π/π*,
  δ/δ*, sp/sp²/sp³, wszystkie wodoropodobne). Zamiast cięcia: podział na F2a (to, czego
  potrzebuje NV⁻; blokuje F3–F5) i F2b (reszta katalogu z własnymi kryteriami); reguła Z_eff
  w D17.
- **#15** → opis meshera DS: dwa przebiegi.

---

## Runda 2 — codex, 2026-11-07: decyzje prelegenta (Cairo, progi, Studio po F1, D22)

Recenzent: `codex exec -s read-only` (codex-cli 0.160.0). Zakres: niezacommitowany diff
`SPEC.md`/`PLAN.md`/`CLAUDE.md` po decyzjach z 2026-11-07 (gospodarz CE na Cairo, progi przyjęte,
kolejność F0 → F1 → F6 → F2a → F3 → F4 → F5, budżety orientacyjne, nowa D22 — ogólność).
Odpowiedź poniżej bez zmian.

1. **[WAŻNE] Minimum image nie wystarcza do sąsiadów i wiązań w małych komórkach.**

   **Dowód:** `PLAN.md:89–93` przewiduje minimum image i port `BondGenerator`. Sprawdzenie w `.venv`: dla `ase.build.bulk("C", "diamond", a=3.567)` lista sąsiadów ASE daje cztery wiązania między ID 0 i 1, z przesunięciami `(0,0,0)`, `(-1,0,0)`, `(0,-1,0)`, `(0,0,-1)`. Macierz odległości minimum image reprezentuje tę parę tylko raz. Ponadto `DS/src/Domain/Crystal/BondGenerator.cpp:182–187,343` wyłącza wiązania periodyczne przy zbyt małej komórce i używa jednego `isPeriodic`.

   **Konsekwencja:** dosłowny port DS albo deduplikacja sąsiadów po ID zgubi trzy wiązania prymitywnego diamentu. Testy dużej superceli i CH₄ tego nie wykryją. Port nie zapewnia też PBC per oś.

   **Poprawka planu:** enumerować obrazy w promieniu odcięcia, np. przez istniejące `ase.neighborlist`; tożsamość sąsiada określać jako `(site_id, periodic_shift)`. Wiązania utożsamiać przez `(i,j,S) ≡ (j,i,−S)`, dopuszczając `i=j` dla niezerowego przesunięcia. Dodać test prymitywnego diamentu i układu z PBC tylko w jednej osi oraz ustalić sposób rysowania końców wiązań poza komórką.

2. **[WAŻNE] Grupa pustego site’u wymaga własnego wyznaczenia stabilizatora; nie jest polem datasetu spglib.**

   **Dowód:** `PLAN.md:213–228` mówi jedynie „operacje symetrii site’u ze spglib”. Po usunięciu atomu z diamentu 3×3×3 otrzymałem 215 atomów i 215 wpisów `site_symmetry_symbols` — bez wpisu wakancji. Filtrowanie operacji warunkiem `R q + t − q ∈ Z³` dla zachowanej pozycji wakancji dało 24 operacje i `-43m`; po podstawieniu najbliższego C→N: sześć operacji i `3m`. Dataset opisuje operacje w bazie krystalograficznej. [Dokumentacja spglib](https://spglib.readthedocs.io/en/stable/dataset.html).

   **Konsekwencja:** odczyt `site_symmetry_symbols` po dawnym indeksie zwróci symetrię innego atomu. Dodanie fikcyjnego atomu bez określonej procedury zmieni wejściowy model. Surowe macierze frakcyjne użyte do obracania orbitali kartezjańskich również dadzą błędne działanie.

   **Poprawka planu:** zapisać algorytm stabilizatora pustego site’u, tolerancję w Å i konwersję rotacji do współrzędnych kartezjańskich. Testować idealne, nierelaksowane struktury z jawną supercelą. Oczekiwane Td i `Γσ=A1⊕T2` są poprawne; brakującym elementem jest procedura ich uzyskania.

3. **[WAŻNE] F5 potrzebuje stanów pośrednich configu, podczas gdy `from_config` odtwarza stan końcowy.**

   **Dowód:** `PLAN.md:94–98` nakazuje zastosować kolejno wszystkie zapisane edycje. F6 zapisuje wakancję i podstawienie (`:147–150`). Tymczasem F5 zaczyna film od czystego diamentu, dopiero potem tworzy wakancję i N (`:262–264`).

   **Konsekwencja:** bezpośrednie `Structure.from_config` rozpocznie film z gotowym defektem. Ponowne wykonanie `CreateVacancy` lub `Substitute` będzie duplikować operacje albo działać na niewłaściwym stanie. Sam round-trip końcowej sceny tego nie sprawdza.

   **Poprawka planu:** oddzielić wczytanie źródła i specyfikacji edycji od materializacji ich wyniku. Scena w `examples/` powinna animować te same edycje po ID; `construct()` nadal ustala czas. Dodać test: początek filmu jest czystym diamentem, koniec części strukturalnej odpowiada configowi Studio.

4. **[WAŻNE] Kontrakt orbitali YAML v1 pozostawia do zaprojektowania dane potrzebne F2a.**

   **Dowód:** F0 wymienia tylko „rodzaj, parametry, izowartość, kolory” (`PLAN.md:97–98`). F2a wymaga kierunków z sąsiadów/wakancji, LCAO i overlapu (`:161–171`), a test zapisu sprawdza tylko „te same parametry i izowartość” (`:189–190`). Nie określono zapisu orientacji, referencji do innych site’ów i ich obrazów, współczynników ani tego, czy kierunek jest zapisany, czy przeliczany.

   **Konsekwencja:** F0 może zamknąć v1, którego F2a nie potrafi jednoznacznie wykorzystać. Ten sam YAML może później dawać inne hybrydy po zmianie reguł sąsiadów. Wraca problem odtwarzania orbitali z rundy 1, mimo obecności pola `parameters`.

   **Poprawka planu:** już w F0 ustalić minimalne rekordy dla orbitalu atomowego, skierowanej hybrydy i kombinacji liniowej: jednostki, układ współrzędnych, ID referencji, przesunięcia periodyczne i współczynniki. W F2a sprawdzać odtworzone współczynniki/orientację oraz wartości pola w punktach kontrolnych. Nie trzeba do tego silnika orbitali w F0 ani F3 przed F6.

5. **[WAŻNE] Hybrydy skierowane dokładnie na dowolnych sąsiadów nie muszą być ortogonalnymi sp³.**

   **Dowód:** `PLAN.md:170–171` dopuszcza wyliczanie kierunków z sąsiadów, a `:178` wymaga ortonormalności hybryd. Dla standardowych `hᵢ = ½s + √3/2·p(uᵢ)` zachodzi `⟨hᵢ|hⱼ⟩ = ¼ + ¾ uᵢ·uⱼ`. Ortogonalność wymaga więc tetraedrycznych kierunków. Kontrola idealnego CH₄ z ASE dała kąty `109.47122063°` i zerowy błąd macierzy Grama; po niewielkim odchyleniu jednego kierunku błąd wyniósł `0.0324843`.

   **Konsekwencja:** test CH₄ przechodzi, ale nie określa zachowania dla relaksowanego defektu lub zdeformowanej molekuły. Implementacja może obiecać jednocześnie dokładne kierunki i ortogonalność, których nie da się zachować.

   **Poprawka planu:** rozróżnić obrót idealnego ortonormalnego zestawu sp³ od niezależnych hybryd kierunkowych z niezerowym overlapem. Określić wybór albo jawne odrzucenie geometrii nietetraedrycznej; dodać jeden test odkształconej geometrii.

6. **[WAŻNE] Po przeniesieniu panelu orbitali zniknęło wymaganie jego undo/redo.**

   **Dowód:** diff usuwa orbital z operacji F6 objętych undo/redo. Nowe `PLAN.md:151` obejmuje tylko operacje strukturalne z punktu 1; F2a dodaje panel i zapis (`:172,189–190`), bez cofania zmian orbitali.

   **Konsekwencja:** Studio może zaliczyć oba odbiory, choć zmiany rodzaju orbitalu, izowartości czy koloru nie cofają się razem z pozostałym stanem. To regresja względem wcześniejszego zakresu F6.

   **Poprawka planu:** w F2a rozszerzyć istniejący stos stanów o definicje orbitali i dodać undo/redo ich dodania, zmiany oraz usunięcia, także po wakancji/podstawieniu.

7. **[WAŻNE] „Molekuła = bez siatki” utożsamia geometrię komórki z periodycznością.**

   **Dowód:** `PLAN.md:88` definiuje molekułę przez brak siatki. ASE przechowuje `cell` i `pbc` niezależnie: molekuła może mieć pudełko z `pbc=False`. CH₄ użyty w teście ma zerową komórkę i wszystkie flagi PBC wyłączone, więc nie sprawdza tego rozróżnienia.

   **Konsekwencja:** importer może zgubić pudełko nieperiodycznej molekuły albo uznać jego obecność za periodyczność. Jeden `Structure` jest wykonalny, ale ta definicja nie obejmuje poprawnie wszystkich danych wejściowych obiecanych przez F0/F6.

   **Poprawka planu:** określić `cell` i `pbc[3]` niezależnie; obecność komórki nie włącza PBC. Wymagać odpowiednich niezerowych wektorów dla osi periodycznych. Dodać round-trip molekuły z niezerowym pudełkiem i `pbc=False`.

8. **[DROBNE] Ścieżka i hash pliku nie identyfikują struktury dla całego nowego zakresu importerów.**

   **Dowód:** `PLAN.md:92,141` obiecuje każdy format ASE, lecz kontrakt źródła (`:94–95`) zawiera tylko ścieżkę i SHA-256. Zainstalowane ASE obsługuje wieloklatkowe XYZ, extxyz i traj; dokumentacja lokalnego `ase.io.read` mówi: „The last configuration will be returned by default”.

   **Konsekwencja:** wybór innej klatki w Studio nie może zostać zapisany. Identyczny plik i hash mogą wskazywać wiele struktur, z różnymi pozycjami oraz znaczeniem późniejszych edycji po ID.

   **Poprawka planu:** ustalić jedną wspólną politykę importu: jawnie wybrana klatka zapisana w configu albo obsługa wyłącznie ustalonej klatki z czytelnym ograniczeniem. Zapisywać też jawny format, gdy nie wynika jednoznacznie z pliku.

Nie zmieniałem plików ani nie uruchamiałem GUI i renderów GPU. Wydajność, przezroczystość oraz działanie viewportu Studio pozostają niepotwierdzone.

### Co weszło do planu

Wszystkie 8 przyjęte.

- **#1** F0: sąsiedzi i wiązania przez wszystkie obrazy w promieniu odcięcia (ASE `neighbor_list`),
  sąsiad = `(site_id, periodic_shift)`, `(i, j, S) ≡ (j, i, −S)`, `i = j` dla `S ≠ 0`; testy: prymityw
  diamentu, łańcuch z PBC tylko w x (F0.7). F1: wiązanie przez granicę rysowane do pozycji obrazu.
- **#2** F3: algorytm stabilizatora pustego site'u (R·q + t − q ∈ Z³, tolerancja w Å), konwersja rotacji
  do kartezjańskich, `spglib.get_pointgroup`, testy na idealnych strukturach.
- **#3** F0: specyfikacja oddzielona od materializacji (`base()`, `structure()`; F0.9). F5: scena
  startuje od `base()` i animuje edycje po kolei; test pierwszej i końcowej klatki (F5.5).
- **#4** F0: rekordy orbitali v1 (`hydrogenic`, `hybrid` z jawnym kierunkiem albo `towards`,
  `combination`) ze stabilnym `id`; walidacja referencji (F0.10). F2a.11: współczynniki, orientacja
  i wartości pola w punktach kontrolnych.
- **#5** F2a: hybryda kierunkowa nieortogonalna dla geometrii nietetraedrycznej, overlap do S, bez
  cichej ortogonalizacji; F2a.3 z testem odkształconej geometrii (Gram = a² + b²·uᵢ·uⱼ).
- **#6** F2a: stos undo obejmuje orbitale (F2a.12).
- **#7** F0 i SPEC D22: komórka i PBC niezależne, oś periodyczna wymaga komórki; test molekuły
  w pudełku z `pbc = False` (F0.8).
- **#8** F0/F6: źródło = ścieżka + sha256 + format (opcjonalny) + numer klatki.

---

## Runda 3 — codex, 2026-11-07: D23 (styl warstwowy) i F0b

Recenzent: `codex exec -s read-only` (codex-cli 0.160.0). Zakres: niezacommitowany diff `SPEC.md`
(D23) i `PLAN.md` (F0b) po prośbie prelegenta o nadpisywanie wyglądu globalnie, per projekt
i per pierwiastek oraz o wakancje i wiązania do wakancji; kod F0 i trwająca implementacja F0b.
Odpowiedź poniżej bez zmian.

1. **[WAŻNE] Globalny styl uniemożliwia odtworzenie renderu z samego projektu.**

   **Dowód:** `SPEC.md:90–92` automatycznie dołącza plik użytkownika; `PLAN.md:327` wymaga identycznych hashy klatek. Brakuje zapisanej w projekcie możliwości pominięcia globalnego stylu lub zamrożenia jego wyniku. Obecne `SceneConfig.style_sheet()` (`src/physics_manim/core/config.py:158–160`) ponownie czyta globalną warstwę.

   **Konsekwencja:** zmiana globalnego koloru C zmienia film bez zmiany YAML projektu. Inny użytkownik może otrzymać inny render, mimo identycznego źródła struktury i jego SHA-256.

   **Poprawka planu:** dodać projektowe wyłączenie globalnego stylu oraz zapis rozwiązanych stylów jako samowystarczalnego projektu. Akceptacja: po zamrożeniu projektu zmiana pliku globalnego nie zmienia rozwiązanych stylów; F5 sprawdza klatki tego projektu.

2. **[WAŻNE] Test kolejności warstw nie sprawdza pierwszeństwa.**

   **Dowód:** `PLAN.md:148–149` każe każdej warstwie ustawić *inne pole*. Taki test przejdzie również przy odwrotnej kolejności nakładania. Literalne `SPEC.md:91–92` oznacza, że projektowy `species.default.color` przebija globalny `species.C.color`. Próba w `.venv` z czerwonym globalnym C i niebieskim projektowym `default` zwróciła niebieski.

   **Konsekwencja:** implementacja o błędnej kolejności może zaliczyć F0b. Projektowy kolor wszystkich atomów usuwa też globalne rozróżnienie pierwiastków — to wynika z zapisanej reguły, ale akceptacja nie utrwala tej decyzji.

   **Poprawka planu:** zachować jawnie pierwszeństwo warstwy nad szczegółowością i dodać konflikty **tego samego pola**: globalny konkretny kontra projektowy `default`, `default` kontra konkretny wewnątrz warstwy, kategoria kontra site oraz `None` zachowujące poprzednią wartość.

3. **[WAŻNE] Nie określono, co dzieje się ze stylem site’u podczas tworzenia wakancji.**

   **Dowód:** `SPEC.md:92–96` rozdziela atomy i wakancje, lecz pozostawia site jako najwyższy poziom. `tests/test_core.py:95–96` już zapisuje styl konkretnego site’u wakancji. Nowe `StyleSheet.site()` (`core/style.py:124–131`) nakłada `sites[id]` po stylu wakancji.

   **Konsekwencja:** atom z projektowym `sites[id].mode=solid` i własnym kolorem zachowa te ustawienia po `CreateVacancy`; domyślny fioletowy ghost ich nie zastąpi. Jeszcze poważniej: `visible=False` ustawione przed operacją ukryje również powstałą wakancję. F1 nie określa, czy taki wynik jest zamierzony.

   **Poprawka planu:** zapisać, że wakancja korzysta wyłącznie z kategorii `vacancies`, następnie z trwałych nadpisań site’u, albo określić reset tych nadpisań przy zmianie obsadzenia. Dodać test sekwencji atom → wakancja z wcześniejszym kolorem, trybem i widocznością.

4. **[WAŻNE] Widoczność wiązania nie ma określonej relacji do widoczności jego końców.**

   **Dowód:** D23 daje niezależne `visible` atomom, wakancjom i wiązaniom (`SPEC.md:93–96`). F6 wymaga ukrywania atomów (`PLAN.md:194–198`), ale nie definiuje zachowania ich wiązań. F1 świadomie dopuszcza wiązanie do obrazu bez rysowania atomu-obrazu (`PLAN.md:164–165`).

   **Konsekwencja:** ukrycie atomu może pozostawić wiszące wiązania albo usuwać je zależnie od implementacji renderera. Reguła „koniec bez mobjectu oznacza niewidoczne wiązanie” dodatkowo usunie poprawne wiązania przez granicę komórki.

   **Poprawka planu:** zdefiniować końcową widoczność wiązania i etykiety względem widoczności logicznych site’ów. Oddzielić ukrycie site’u od braku rysowanego obrazu periodycznego. Dodać przypadki ukrytego atomu, ukrytej wakancji i widocznego wiązania przez granicę.

5. **[WAŻNE] „Te same reguły co `bonds()`” przenosi sprzeczność `hidden`–`manual`.**

   **Dowód:** `PLAN.md:144–145` odsyła do istniejących reguł. `BondRules` deklaruje, że ukryte wiązania nigdy nie są zwracane (`core/structure.py:96`), ale ręczne dodawane są po filtracji `hidden`. Próba w `.venv` dla tej samej pary w obu listach zwróciła `Bond(..., manual=True)`.

   **Konsekwencja:** ręczne wiązanie pozostaje widoczne po ukryciu. Rozszerzenie tego zachowania na wakancje przeczy kryterium „`hidden` usuwa wskazane” z `PLAN.md:153`.

   **Poprawka planu:** ustalić jedno pierwszeństwo dla obu metod — zgodnie z obecnym kontraktem `hidden` powinno wygrywać — i wymagać testu pary występującej jednocześnie w `manual` i `hidden`, również z odwróconymi końcami i przesunięciem.

6. **[WAŻNE] Zakres wiązań wakancji nie domyka dozwolonych stanów modelu.**

   **Dowód:** `PLAN.md:144` ogranicza metodę do wakancja–atom; D23 mówi ogólniej o wiązaniach do wakancji (`SPEC.md:96–97`). `Site.source_species` jest opcjonalne (`core/structure.py:37`); konstrukcja `Structure((Site(0, None, (0,0,0)),))` działa. Brakuje kryterium dla dwóch sąsiadujących wakancji.

   **Konsekwencja:** po utworzeniu drugiej wakancji znika połączenie między pustymi site’ami bez określonej polityki. Dla wakancji bez źródła nie wiadomo, skąd wziąć promień odcięcia ani czy ręczne połączenie jest dozwolone.

   **Poprawka planu:** jawnie dopuścić albo wykluczyć wakancja–wakancja, także dla `manual`. Przy braku źródła określić zachowanie automatyczne — np. brak generowania — oraz możliwość ręcznego połączenia bez zgadywania pierwiastka. Jeżeli diwakancje są dopuszczone, rozszerzyć klucz ich stylu: obecne „per pierwiastek atomu” nie ma zastosowania.

7. **[WAŻNE] Akceptacja wiązań wakancji nie chroni kontraktu wszystkich obrazów periodycznych.**

   **Dowód:** F0 wymaga wszystkich obrazów i klucza `(i,j,S)` (`PLAN.md:92–95`), lecz F0b sprawdza wyłącznie diament 3×3×3 (`:152–153`). Próba w `.venv` dla prymitywnego diamentu z wakancją dała czterech sąsiadów o **tym samym ID**, z przesunięciami `(0,0,-1)`, `(0,-1,0)`, `(-1,0,0)`, `(0,0,0)`.

   **Konsekwencja:** implementacja deduplikująca po ID zwróci jedno wiązanie zamiast czterech i nadal zaliczy zapisany test F0b. Ten błąd był już przedmiotem rundy 2.

   **Poprawka planu:** wymagać tego samego klucza kanonicznego i pełnej enumeracji obrazów w obu metodach. Dodać prymitywny diament z wakancją, ukrycie tylko jednego obrazu oraz przypadek PBC wyłącznie w jednej osi.

8. **[WAŻNE] `None` nie wystarcza jednocześnie do dziedziczenia i przywracania dwukolorowych wiązań.**

   **Dowód:** `PLAN.md:140–141` definiuje `None` jako dziedziczenie, a F1 wymaga dwukolorowych połówek (`:162–163`). DS bierze oba kolory z końców w `src/Renderer/StructureRendererDataBuilder.cpp:59–60`. Nowy `Style.color` dodatkowo interpretuje `None` jako kolory końców (`core/style.py:34`), podczas gdy `Style.over()` dziedziczy wtedy niższy kolor (`:41–49`).

   **Konsekwencja:** po ustawieniu globalnego jednolitego koloru wiązań projekt nie może przywrócić kolorów końców przez `color: null`. Nie określono też, czy kolory połówek pochodzą z końcowego stylu site’u, czy z tabeli pierwiastków.

   **Poprawka planu:** dodać jawne oznaczenie „kolory końców”, odrębne od dziedziczenia. Określić pobieranie kolorów z rozwiązanych stylów obu site’ów, również wakancji, i test globalnego koloru zastąpionego projektowymi połówkami.

9. **[WAŻNE] Reguła `default` nie określa wyjątków dla kategorii o kluczach będących ID.**

   **Dowód:** `SPEC.md:92` mówi o `default` w każdej warstwie/kategorii, a `PLAN.md:141–142` dodaje `sites` i `orbitals`. ID orbitalu jest dowolnym tekstem. Nowy parser akceptuje `orbitals.default`, lecz `StyleSheet.orbital()` traktuje go wyłącznie jako ID orbitalu (`core/style.py:141–145`). Próba wykazała też akceptację `bonds.C-default`, ponieważ walidator dopuszcza `default` jako składnik pary (`:93–99`).

   **Konsekwencja:** `orbitals.default` może oznaczać domyślny styl albo konkretny orbital; implementacje dadzą różne wyniki. `C-default` jest akceptowanym, nieosiągalnym wpisem dla zwykłych par pierwiastków.

   **Poprawka planu:** ograniczyć specjalny `default` do czterech kategorii gatunkowych; `sites` i `orbitals` pozostawić mapami dokładnych ID. W kluczach par dopuścić wyłącznie dwa poprawne symbole pierwiastków i stosować istniejące `pair_key()`.

10. **[WAŻNE] Zastąpienie stylów F0 nie ma kryterium zachowania danych i działających wywołań.**

    **Dowód:** F0 ma osobny `OrbitalStyle` z `isovalue` i dwoma kolorami płatów; korzysta z niego `tests/test_core.py:104`. Ogólny `Style` z `PLAN.md:140` nie zawiera tych pól. Plan nie wymienia migracji konstruktorów i testów. Podczas recenzji równoległa zmiana `config.py` spowodowała błąd kolekcji: `ImportError: cannot import name 'OrbitalStyle' from 'physics_manim.core.config'`.

    **Konsekwencja:** F0b może zaliczyć nowy round-trip, a jednocześnie stracić izowartości/kolory orbitali lub zepsuć dotychczasowe użycie API. Zachowanie `schema_version: 1` nie określa, co zrobić ze starszymi plikami i nowymi polami.

    **Poprawka planu:** jawnie zachować typ stylu orbitalnego w nowej warstwie, zaktualizować wszystkie wywołania i wymagać przejścia dotychczasowych testów F0. Dodać odczyt wcześniejszego YAML v1 z zachowaniem danych albo jawną decyzję o migracji wersji schematu.

11. **[WAŻNE] Walidacja F0b obejmuje enumy, ale pomija wartości wpływające na render.**

    **Dowód:** `PLAN.md:154` wymaga tylko walidacji kształtu i trybu. Próba `layer_from_dict()` zaakceptowała `color: [2]`, `visible: "false"` i `radius: NaN`. Nowy walidator (`core/style.py:76–85`) nie sprawdza RGB, typu bool ani skończoności promienia.

    **Konsekwencja:** tekst `"false"` może działać jak prawda, błędny RGB dotrze do renderera, a NaN zatruje geometrię. Poprawny round-trip nie wykrywa tych przypadków.

    **Poprawka planu:** rozszerzyć akceptację o skończone liczby, RGB z trzema kanałami w `[0,1]`, rzeczywiste bool oraz zakresy promienia i opacity. Te same kontrole zastosować do YAML i obiektów tworzonych z Pythona; określić też jednostkę grubości `line` względem promienia `cylinder`.

12. **[DROBNE] Wybór pliku globalnego ma nieokreślone przypadki zależne od środowiska.**

    **Dowód:** `SPEC.md:90–91` podaje jedną ścieżkę `~/.config/...`; nie ustala polityki katalogu platformowego ani rozwijania `~` w `PHYSICS_MANIM_STYLE`. Nowe `global_style_path()` zwraca `Path(override)` bez `expanduser()` (`core/style.py:233–238`), a brak wskazanego pliku jest ignorowany (`:241–245`).

    **Konsekwencja:** wartość zmiennej zawierająca dosłowne `~/...` może zostać potraktowana jako brak pliku. Literówka w jawnie wskazanej ścieżce cicho zmienia wygląd renderu.

    **Poprawka planu:** wybrać i udokumentować jedną politykę ścieżek dla trzech systemów; rozwinąć `~`. Rozróżnić brak opcjonalnego pliku domyślnego od błędu jawnego wskazania przez zmienną.

Nie zmieniałem plików ani nie uruchamiałem renderów. Pełny pytest zablokował zapis tymczasowy w sandboxie; próba bez przechwytywania wyjścia zatrzymała się na błędzie importu podczas równoległych zmian kodu.

### Co weszło do planu

Wszystkie 12 przyjęte; D23 przepisana, F0b ma nowe kryteria 1–9.

- **#1** `SceneConfig.global_style`: zamrożona kopia globalnego stylu (`freeze_global_style()`), pusta =
  wyłączony; F0b.2.
- **#2** D23: warstwa ważniejsza niż szczegółowość; F0b.1 z konfliktami tego samego pola.
- **#3** D23: nadpisanie site'u zostaje po zmianie obsadzenia; F0b.6.
- **#4** D23: wiązanie widoczne tylko przy widocznych końcach (logicznie, nie obraz); F0b.5.
- **#5** `hidden` przed `manual` w `bonds()` i `vacancy_bonds()`; F0b.4.
- **#6** Dwie wakancje nigdy połączone (ręcznie → błąd walidacji); wakancja bez źródła tylko
  ręcznie; F0b.3.
- **#7** Prymityw diamentu z wakancją i łańcuch z PBC w jednej osi w F0b.3.
- **#8** Kolor wiązania `ends` (domyślny pakietu) odrębny od dziedziczenia; połówki z końcowych
  stylów site'ów; F0b.5.
- **#9** `default` tylko w czterech kategoriach gatunkowych; para wyłącznie z dwóch symboli; F0b.7.
- **#10** `OrbitalStyle` zachowany w warstwie, testy F0 przeniesione; sekcja `style` z F0 wczytuje
  się dalej (F0b.8). Błąd importu widziany przez recenzenta pochodził z trwającej przebudowy.
- **#11** Walidacja wartości (RGB, skończone liczby, bool, zakresy) w `StyleLayer.__post_init__`,
  więc także dla obiektów z Pythona; promień w Å dla każdego kształtu; F0b.7.
- **#12** Ścieżka globalna: `~` rozwijane, jawnie wskazany brakujący plik → błąd, domyślnie
  `$XDG_CONFIG_HOME` albo `~/.config` na każdym systemie; F0b.2.

---

## Runda 4 — codex, 2026-11-07: gradienty i wzory wiązań (D23)

Recenzent: `codex exec -s read-only` (codex-cli 0.160.0). Zakres: niezacommitowany diff po prośbie
prelegenta „Kolory wiązań: wspieramy również gradienty, dashed, dotted itd”. Odpowiedź bez zmian.

1. **[WAZNE] Wzory nie mają określonej geometrii.**

   **Dowod:** [style.py:55](D:/Programming/Python/manim/manim-ssp/src/physics_manim/core/style.py:55) przechowuje wyłącznie nazwę `pattern`. D23 nie określa długości kreski, przerwy, kropki ani jednostek. Próby `dash_length: 0.2` i `dot_length: 0.1` kończą się `unknown keys`.

   **Konsekwencja:** dla tego samego wiązania `cylinder + dashdot` renderer musi sam wymyślić proporcje i sposób rozmieszczenia wzoru. Nie wiadomo też, jak wzór zachowuje się na wiązaniu krótszym od pojedynczej kreski.

   **Poprawka:** ustalić w D23 minimalną geometrię każdego wzoru, jednostki i zachowanie krótkich wiązań. Wystarczą jawne stałe; jeśli długości mają podlegać nadpisaniom, dodać pola z walidacją i dziedziczeniem.

2. **[WAZNE] Odbiór F1 nadal pozwala pominąć gradienty i nowe wzory.**

   **Dowod:** [PLAN.md:177](D:/Programming/Python/manim/manim-ssp/PLAN.md:177) wymienia dwukolorowe połówki; kryteria F1 sprawdzają demo i wydajność. Nowe F0b.10 sprawdza tylko punkty RGB i enumy. Tymczasem [style.py:229](D:/Programming/Python/manim/manim-ssp/src/physics_manim/core/style.py:229) reprezentuje `ends` przez dwa różne kolory przy tym samym `t=0.5`, a gradient zwraca bez informacji o interpretacji przezroczystości.

   **Konsekwencja:** F1 może zaliczyć odbiór, renderując wyłącznie połówki. Zwykła interpolacja między kolejnymi punktami `ends` może też dzielić przez zero. Nie ustalono, czy np. gradient do wakancji o `opacity=0.35` używa jednolitego opacity wiązania, czy przezroczystości końców.

   **Poprawka:** dopisać kontrakt: powtórzone `t` oznacza skok koloru; określić interpolację RGB oraz źródło opacity. Do odbioru F1 dodać gradient z przezroczystością, wzory dla obu kształtów oraz gradient do obrazu periodycznego, liczony na całej długości wiązania.

3. **[DROBNE] Test kierunku gradientu nie chroni deklarowanej niezależności od kolejności końców.**

   **Dowod:** [test_style.py:244](D:/Programming/Python/manim/manim-ssp/tests/test_style.py:244) wybiera pojedyncze wiązanie C–N i pojedyncze atom–wakancja, bez sprawdzenia odwróconej reprezentacji. Przypadek `gradient` dotyczy C–C o identycznych kolorach, więc przejdzie nawet po zamianie kolorów końców. Brakuje też jawnego testu listy kolorów między równymi pierwiastkami; reguła „od `bond.a`” występuje w docstringu, lecz nie w D23.

   **Konsekwencja:** usunięcie części warunku odwracającego punkty może pozostawić test zielony. Podobnie błędne pobranie obu kolorów gradientu z jednego końca.

   **Poprawka:** sprawdzić pary `(a,b,S)` i `(b,a,-S)` dla C–N oraz atom–wakancja, gradient między różnymi kolorami końcowymi i listę punktów dla C–C. Dopisać regułę równych pierwiastków do D23.

Weryfikacja: 31 testów przeszło po wyłączeniu autouse fixture; dodatkowe asercje w pamięci sprawdziły odwracanie końców, przesunięcie periodyczne, dziedziczenie wzoru i koloru oraz YAML RGB/list punktów.

Nie zmieniałem plików. Pełny pytest blokuje zapis katalogów tymczasowych; renderów GPU nie sprawdzałem, więc wygląd i przezroczystość pozostają niezweryfikowane.

### Co weszło do planu

Wszystkie 3 przyjęte.

- **#1** D23: geometria wzorów w Å, wyśrodkowanie, krótkie wiązanie w całości;
  `core.style.pattern_segments`.
- **#2** D23: interpolacja liniowa RGB, powtórzone `t` = skok (`paint_at`), przezroczystość
  z wiązania, `t` po całej długości do obrazu; F1.5 sprawdza to w renderze.
- **#3** Między równymi pierwiastkami od niższego ID (kod i D23); testy odwróconej reprezentacji
  dla C–N, C–C i atom–wakancja oraz gradientu o różnych kolorach końców.

---

## Runda 5 — codex, 2026-11-07: uwagi prelegenta do animacji, F1b

Recenzent: `codex exec -s read-only` (codex-cli 0.160.0). Zakres: niezacommitowane zmiany po
uwagach do dema NaCl (sąsiedzi, wakancja z obrysem i etykietą, warianty podstawienia,
`GrowSupercell`, `BuildFromBasis`, `from_lattice`). Odpowiedź poniżej bez zmian.

1. **[WAŻNE] Billboardy kopii śledzą oryginalny atom.**

   **Dowód:** `src/physics_manim/gl/structure.py:258–267`: updater zamyka `anchor` i `self`. ManimGL `Mobject.copy()` kopiuje listę updaterów bez zmiany domknięć. Próba: po `atom.copy().shift([5,0,0]).update(0)` środek korpusu wynosił `[4.625,0,0]`, a obrysu `[-0.375,0,0]`.

   **Konsekwencja:** kopie struktur oraz kopie startowe i docelowe używane przez animacje mają obrysy i etykiety przy niewłaściwym atomie. Dotyczy to również przesunięć w `Substitute(how="fade")`.

   **Poprawka:** aktualizować billboard względem korpusu należącego do aktualizowanej grupy, zamiast przechwytywać konkretny korpus w domknięciu. Dodać test przesuniętej kopii.

2. **[WAŻNE] Updater billboardu kasuje skalowanie i geometrię animacji.**

   **Dowód:** `src/physics_manim/gl/structure.py:256–266` odtwarza punkty ze stałego szablonu. W próbie `atom.scale(2); atom.update(0)` szerokość obrysu wróciła do `0.364`, mimo dwukrotnego powiększenia korpusu. W zainstalowanym ManimGL `Animation` domyślnie ma `suspend_mobject_updating=False`; kod tych animacji nie zmienia tego ustawienia.

   **Konsekwencja:** pulsowanie i powiększanie w `ShowNeighbors`, wzrost z punktu oraz skalowane pojawianie wakancji nie obejmują poprawnie obrysów i etykiet. Transformowane kopie również mogą tracić swoją geometrię podczas `update_mobjects()`.

   **Poprawka:** rozdzielić orientację do kamery od lokalnej geometrii i skali billboardu. Updater powinien zachowywać aktualną skalę, zamiast bezwarunkowo przywracać punkty początkowe.

3. **[WAŻNE] `GrowSupercell` zakłada ID równe indeksom tablicy.**

   **Dowód:** `src/physics_manim/gl/animations.py:305–310` uznaje ID `< n` za oryginalne i odwołuje się do `old_sites[i]`. Tymczasem `core/structure.py:181–197` nadaje po powtórzeniu ID według pozycji site’u w krotce. Poprawny model z ID `(5,7)` powoduje przy tworzeniu animacji `KeyError: 0`.

   **Konsekwencja:** animacja nie obsługuje dozwolonych struktur ze stabilnymi, nieciągłymi ID. Przy innej kolejności ID może też morfować niewłaściwe atomy; deklaracja zachowania oryginalnych ID jest nieprawdziwa.

   **Poprawka:** jawnie mapować stare ID na indeksy używane przez `repeat()` i według tej mapy dobierać oryginalne mobjecty. Uzgodnić dokumentację zachowania ID z kontraktem `repeat()`.

4. **[WAŻNE] Puste grupy powodują awarie poprawnych przypadków wejściowych.**

   **Dowód:** w ManimGL 1.7.2 `AnimationGroup.__init__` odczytuje `args[0]` również przy braku argumentów. Próby dały `IndexError: tuple index out of range` dla:
   
   - `ShowNeighbors` pojedynczego, izolowanego atomu — `animations.py:133`;
   - `BuildFromBasis` pojedynczego atomu bez wiązań — `animations.py:385`;
   - `GrowSupercell(..., reps=(1,1,1))` — `animations.py:314`.

   **Konsekwencja:** publiczne animacje zawodzą dla molekuł, pustych zbiorów sąsiadów i powtórzenia jednostkowego. Analogicznie zawiedzie grupa obrazu zawierającego wyłącznie ukryte atomy.

   **Poprawka:** nie konstruować pustych grup; gdy cała operacja jest pusta, użyć jednej animacji bez efektu. Dodać powyższe przypadki do testów.

5. **[WAŻNE] Fale sąsiadów są widoczne przed swoją fazą i wracają po zaniku.**

   **Dowód:** `animations.py:137–139` dodaje wszystkie fale przed rozpoczęciem `Succession`, która inicjuje tylko pierwszą fazę. W próbie dwóch powłok szerokości fal na początku wynosiły `[0.0, 2.976]`: druga była już rozwinięta. Po przejściu do drugiej fazy pierwsza miała ponownie pełną szerokość i opacity `0.1`. `_vanish()` nie zmienia domyślnego `FadeOut.final_alpha_value=0`, więc `finish()` przywraca wygląd.

   **Konsekwencja:** `wave=True` pokazuje przyszłe powłoki z wyprzedzeniem, a zakończone fale pozostają widoczne do końca całej animacji.

   **Poprawka:** inicjalizować widoczność każdej fali przy rozpoczęciu jej fazy i pozostawiać ją niewidoczną po zaniku, np. przez odpowiednie `final_alpha_value=1`.

6. **[WAŻNE] Przesunięty zakres `from_lattice` cicho usuwa periodyczność.**

   **Dowód:** `src/physics_manim/core/lattice.py:42–43` zwraca strukturę bez komórki, jeśli dowolny zakres zaczyna się poza zerem. Dla `points=((1,3),2,2)`, bez `keep`, próba zwróciła osiem atomów, `cell=None` i `pbc=(False,False,False)`. Docstring obiecuje periodyczny wynik bez przycinania.

   **Konsekwencja:** przesunięcie zakresu zmienia fizykę: znikają wiązania przez granice, zmieniają się powłoki sąsiadów, a `GrowSupercell` odrzuca wynik jako strukturę bez komórki.

   **Poprawka:** bez `keep` wyznaczać komórkę z długości zakresów niezależnie od ich początku. Zachować zgodność pozycji atomów i `origins`; dodać test przesuniętego zakresu.

7. **[WAŻNE] Dziedziczenie wakancji odwraca pierwszeństwo warstw D23.**

   **Dowód:** `src/physics_manim/core/style.py:208–209` najpierw rozwiązuje wszystkie warstwy `species`, potem wszystkie `vacancies` i nakłada drugą kategorię na pierwszą. W próbie globalne `vacancies.C.color=red` wygrało z projektowym `species.default.color=blue`. Pakietowe opacity wakancji `0.35` wygrało też z projektowym opacity pierwiastka `0.8`.

   **Konsekwencja:** kategoria z niższej warstwy przebija wyższą warstwę projektu, mimo reguły „warstwa ważniejsza niż szczegółowość”. Obecny test dziedziczenia nie sprawdza tego konfliktu.

   **Poprawka:** rozwiązywać styl warstwa po warstwie, nakładając w każdej `species`, następnie `vacancies`. Jeśli kategoria wakancji ma zawsze wygrywać między warstwami, trzeba jawnie zmienić D23 i utrwalić wyjątek testem.

8. **[WAŻNE] Kompilacja etykiet nie ma ograniczenia czasu ani izolacji katalogu roboczego.**

   **Dowód:** `src/physics_manim/gl/structure.py:59–74`: oba `subprocess.run()` nie mają `timeout`; `latex` dziedziczy katalog roboczy i ustawienia środowiska. `label` przyjmuje dowolny tekst LaTeX. Etykieta zawierająca nieskończoną pętlę TeX zatrzyma konstrukcję `Structure` bez limitu.

   **Konsekwencja:** błędna lub obca konfiguracja może zawiesić proces. Katalog tymczasowy wskazany przez `-output-directory` nie stanowi izolacji dostępu TeX do plików.

   **Poprawka:** dodać limit czasu obu procesów, `cwd=tmp` i jawnie wyłączyć shell escape. Nie traktować tych ustawień jako pełnego sandboxa dla niezaufanego TeX; taki przypadek wymaga osobnej izolacji.

9. **[WAŻNE] Obejście MiKTeX ignoruje kompilator wybranego szablonu.**

   **Dowód:** `structure.py:81` odrzuca pierwszy wynik `get_tex_config()`, a `_latex_to_svg()` zawsze uruchamia `latex` i oczekuje `.dvi`. Zainstalowane szablony ManimGL zawierają również konfiguracje `xelatex`, które standardowa ścieżka ManimGL obsługuje przez `.xdv`.

   **Konsekwencja:** wybór szablonu wymagającego XeLaTeX, np. z jego obsługą fontów, przestaje działać po zastosowaniu `_Label`, niezależnie od poprawności samej etykiety.

   **Poprawka:** zachować wybór kompilatora i rozszerzenia wyjściowego; obejście nieobsługiwanej flagi ograniczyć do właściwego kompilatora.

Weryfikacja: osiem wskazanych testów modelu, stylu i zamiany mobjectów przeszło po wywołaniu bezpośrednim; dodatkowe próby odtworzyły błędy opisane wyżej. Cache dyskowy ManimGL zastąpiłem wyłącznie w procesie testowym słownikiem.

Nie zmieniałem plików. Nie uruchamiałem pełnego pytest, kompilacji TeX ani renderów GPU; wygląd końcowych klatek pozostaje niezweryfikowany.

### Co weszło do kodu i planu

Wszystkie 9 przyjęte, każde z testem regresji (`tests/test_gl.py`, `test_style.py`, `test_lattice.py`).

- **#1, #2** Obrys i etykieta liczone od korpusu z tej samej grupy (`group.body`, kopiowane
  przez `Mobject.copy`) i w bieżącej skali korpusu; updater zawsze aktywny (też bez kamery).
- **#3** `Structure.repeat`: obraz 0 zachowuje ID rodzica, obraz k dostaje `k·m + id`
  (`m` = największe ID + 1; dla ID 0…n−1 bez zmian); `GrowSupercell` liczy tak samo.
- **#4** Puste operacje zamiast `AnimationGroup()` dostają animację bez efektu.
- **#5** Fala: jedna animacja (wzrost i zanik), niewidoczna przed swoją fazą i po niej.
- **#6** `from_lattice`: przesunięty zakres bez `keep` zostaje periodyczny.
- **#7** Styl wakancji warstwa po warstwie (`species`, potem `vacancies` w każdej warstwie) —
  zgodnie z D23 „warstwa ważniejsza niż kategoria i szczegółowość”.
- **#8, #9** Etykiety: kompilator z szablonu (latex → DVI, xelatex `-no-pdf` → XDV),
  `-no-shell-escape`, `cwd` w katalogu tymczasowym, limit 60 s; nie jest to piaskownica.

## Runda 6 — codex, 2026-11-07: druga próba prelegenta, F1c

Recenzent: `codex exec -s read-only` (codex-cli 0.160.0). Zakres: niezacommitowane zmiany po
drugiej próbie (sieć Bravais i strzałki, szybsze `fade`, krótsze `ShowNeighbors`, wiązania
z kopią w `GrowSupercell`, warianty `CreateVacancy`, kolejność rysowania) oraz F1c w PLAN i D16
w SPEC. Odpowiedź poniżej bez zmian.

1. **[WAZNE] Podstawienie ponownie trafia za statyczną, przezroczystą wakancję.**

   **Dowód:** `animations.py:218–219` przesuwa zmieniane części za wszystkie statyczne części, także wakancje wcześniej ustawione przez `see_through_last()`. Próba: po utworzeniu wakancji 0 i rozpoczęciu `Substitute(..., 1, "N", how="fade")` indeksy wynoszą: wakancja **15**, stary atom **19**, nowy atom **24**. Powierzchnie mają włączony test głębokości (`manimlib/mobject/types/surface.py:43`).

   **Konsekwencja:** wakancja przed podstawianym atomem zapisuje głębokość i blokuje rysowanie atomu za nią. Problem występuje właśnie w sekwencji demonstracyjnej „wakancja, potem podstawienia”. Samo sortowanie przy `commit()` nie naprawia klatek animacji.

   **Poprawka:** podczas animacji zachować kolejność: nieprzezroczyste części, części animowane, statyczne powierzchnie przezroczyste. Dla kilku nakładających się powierzchni przezroczystych potrzebna jest dodatkowo kolejność zależna od kamery albo osobna obsługa zapisu głębokości.

2. **[WAZNE] Obrys i etykieta wakancji przy `how="morph"` nie śledzą kamery.**

   **Dowód:** `_morph_site()` (`animations.py:71–72`, wywołanie `:290`) kopiuje dodatki z nowego site’u jako samodzielne obiekty. Updater `_face_camera` należy do grupy site’u, której te kopie nie otrzymują (`structure.py:307–312`). Próba z `CameraFrame`: po `interpolate(0.5)`, obrocie kamery i wywołaniu obu aktualizacji punkty tymczasowego obrysu pozostają identyczne; wszystkie jego obiekty mają zero updaterów.

   **Konsekwencja:** przy obracającej się kamerze z dema obrys przestaje być zwrócony do widza. Przy końcowym `commit()` zostaje zastąpiony poprawnie orientowaną grupą i przeskakuje. Etykieta korzysta z tego samego wadliwego mechanizmu.

   **Poprawka:** animować dodatki wewnątrz grupy zachowującej billboardowanie względem transformowanego korpusu. Test powinien obracać kamerę i wykonywać aktualizatory przed zakończeniem animacji.

3. **[WAZNE] Wiązania między kopiami pojawiają się przed lądowaniem atomów.**

   **Dowód:** `GrowSupercell`, `animations.py:438`, uruchamia `join` z `lag_ratio=0.6`, czyli przed końcem `slide`. Dla NaCl `(2,1,1)`, `periodic_bonds=False`, przy `alpha=0.5` wiązanie łączące obrazy ma opacity **0.05792**, choć atom kopii nadal jest **0.16333** jednostki sceny od celu.

   **Konsekwencja:** wiązanie pojawia się w docelowym położeniu i przez część animacji nie dochodzi do przesuwającego się atomu. To przeczy opisowi F1c: połączenia z poprzednimi kopiami pojawiają się, gdy kopia ląduje.

   **Poprawka:** rozpocząć `join` po zakończeniu `slide`, np. przez `lag_ratio=1`. Sprawdzić położenie atomu i niewidoczność połączeń przed lądowaniem.

4. **[WAZNE] `regrow` nakłada odrastanie wiązań na ich cofanie.**

   **Dowód:** `animations.py:304–305` ustawia `lag_ratio=0.5` między dwiema grupami o czasie 1. Odczytane przedziały to **`out: [0,1]`, `in: [0.5,1.5]`**. Dotyczy `how="together"` i `how="morph"` z `bonds="regrow"`.

   **Konsekwencja:** przez jedną trzecią czasu zmiany wiązań oba zestawy są obecne równocześnie. Komentarz „retract first and grow back in the second half” nie odpowiada wykonaniu.

   **Poprawka:** ustawić rozłączne fazy (`lag_ratio=1`) i sprawdzić, że nowe wiązania pozostają zwinięte do końca cofania starych.

5. **[WAZNE] Strzałki sieci pozostają przy zerze także dla przesuniętego kryształu.**

   **Dowód:** `BuildFromBasis`, `animations.py:509–511`, bezwarunkowo rysuje strzałki od fizycznego `(0,0,0)` do wektorów sieci. Nie korzysta z `shown` ani `origins`. Dla przesuniętego zakresu `from_lattice`, np. `points=((2,4),2,2)`, zero nie należy do pokazywanego fragmentu sieci.

   **Konsekwencja:** poza kryształem pojawiają się oderwane strzałki; ich początki i groty nie odpowiadają pokazywanym punktom. Obsługa przesuniętych zakresów przyjęta w rundzie 5 nie obejmuje animacji budowy.

   **Poprawka:** wybrać początek spośród pokazywanych punktów sieci, a końce liczyć jako `początek + wektor`. Jawnie ustalić zachowanie, gdy końcowy punkt wypada poza obrazem.

6. **[WAZNE] Reguła obwiedni usuwa całą sieć dla poprawnej bazy przesuniętej względem punktu sieci.**

   **Dowód:** `animations.py:485–498` wyznacza obwiednię wyłącznie z pozycji atomów. Próba: sieć `4*I`, baza `[("C",(1,1,1))]`, `points=(2,1,1)` daje **dwa atomy i zero punktów sieci**. Wszystkie początki mają `y=z=0`, a obwiednia atomów ma `y=z=1`.

   **Konsekwencja:** `BuildFromBasis` przestaje pokazywać konstrukcję „sieć + baza” już dla prostego przypadku D22 bez atomu w punkcie sieci. F1c utrwala regułę działającą dla NaCl, lecz nie zapewnia deklarowanej ogólności.

   **Poprawka:** oddzielić granicę pokazywanego fragmentu sieci od obwiedni atomów, np. przyjmować jawny filtr punktów. Dodać drugi przypadek akceptacyjny z przesuniętą bazą.

7. **[WAZNE] Nowe testy nie weryfikują deklarowanych regresji czasowych.**

   **Dowód:** `tests/test_gl.py:184–189`, mimo nazwy `test_fade_substitution_overlaps`, sprawdza tylko czas całkowity i końcowy gatunek. W `:200` komentarz mówi, że kopia wylądowała przy `alpha=0.55`; próba wykazała wtedy jeszcze **0.04038** jednostki przesunięcia. Asercja bada tylko opacity wiązania. Pomocnik `play()` (`:151–157`) pomija aktualizatory oraz używa sceny, której `add/remove` niczego nie robią.

   **Konsekwencja:** rozłączne podstawienie, przedwczesne połączenia, nieruchome billboardy i rozbicie struktury w rzeczywistej scenie mogą przejść testy.

   **Poprawka:** sprawdzać równoczesną widoczność obu atomów, położenia podczas kopiowania i aktualizatory przy obrocie kamery. Własność jednego obiektu sprawdzać sceną faktycznie przechowującą dodawane i usuwane obiekty.

Weryfikacja bez okna: 13 testów wywołanych bezpośrednio oraz wszystkie 9 par wakancji; cache dyskowy zastąpiony słownikiem w procesie. Próby końcowe nie wykazały awarii `align_family` ani pozostałości po morfowaniu wiązań.

Nie zmieniałem plików. Nie sprawdzałem renderów GPU, kompilacji etykiet ani pełnego pytest; wnioski o zasłanianiu wynikają z kolejności obiektów i kodu renderera.

### Co weszło do kodu i planu

Wszystkie 7 przyjęte, każde z testem regresji (`tests/test_gl.py`).

- **#1** Kolejność rysowania w czasie animacji: sieć, statyczne części nieprzezroczyste,
  części zmieniane, pomocnicze, statyczne części przezroczyste (wakancja nie zasłania już
  podstawianego atomu za nią). Kilka nakładających się części przezroczystych nadal bez
  sortowania po kamerze — odnotowane, nieistotne przy obecnych scenach.
- **#2** Obrys i etykieta przy `morph` żyją w grupie z updaterem `_face_camera`, liczonym od
  przekształcanego korpusu (test obraca kamerę w połowie animacji).
- **#3** `GrowSupercell`: wiązania łączące kopię z poprzednimi pojawiają się po jej
  wylądowaniu (`lag_ratio=1`); test sprawdza położenie kopii i niewidoczność połączeń.
- **#4** `regrow`: nowe wiązania rosną dopiero po cofnięciu starych (`lag_ratio=1`).
- **#5** Strzałki startują z narysowanego punktu sieci, z którego najwięcej grotów trafia
  w narysowane punkty (pierwszy w kolejności); grot może wypaść poza fragment.
- **#6** Pokazywane punkty sieci: prostopadłościan wokół narysowanych atomów i punktów, które
  zachowały całą bazę — baza bez atomu w punkcie sieci działa (test drugiego przypadku).
- **#7** Testy: prawdziwa `Scene(skip_animations=True)` zamiast atrapy (jeden obiekt kryształu
  w scenie po każdej z 9 par wakancji), równoczesna widoczność w `fade`, położenia przy
  kopiowaniu, updatery przy obrocie kamery.

Poza recenzją: `NaClSupercell` w mniejszej skali (perspektywa ucinała dolny róg).

## Runda 7 — codex, 2026-11-07: trzecia próba prelegenta, F1d

Recenzent: `codex exec -s read-only` (codex-cli 0.160.0). Zakres: niezacommitowane zmiany po
trzeciej próbie (punkty sieci opcjonalne, `ShowLatticeVectors`, animacje części jako parametr,
migotanie wiązań, dokowanie kopii superkomórki z wiązaniami) oraz F1d w PLAN i D16 w SPEC.
Odpowiedź poniżej bez zmian.

1. **[WAZNE] Migotanie wiązań `together` nadal występuje przy końcowym sprzątaniu.**

   **Dowód:** `src/physics_manim/gl/animations.py:293–299` umieszcza stare wiązania między nowymi wiązaniami a wakancją. Dla diamentu, `CreateVacancy(..., how="together", bonds="together")`, kamera `reorient(-28,72)`: render do bufora po `interpolate(1)` i po cleanup różni się o **218 pikseli** powyżej progu 5/255, maksymalnie **38/255**. Usunięcie samych starych wiązań przed pierwszym renderem redukuje różnicę do **zera**. Powierzchnie starych wiązań przy opacity 0 nadal zapisują głębokość.

   **Konsekwencja:** fragment wakancji pojawia się dopiero po usunięciu niewidocznych wiązań. Regresja występuje dla wszystkich trzech `how` z `bonds="together"`. Testy indeksów kolejności jej nie wykrywają.

   **Poprawka:** zapewnić, by wygaszane stare wiązania nie blokowały głębokością wakancji; sama kolejność „nowe przed starymi” tego nie rozwiązuje. Dodać porównanie obrazu ostatniej interpolacji i obrazu po cleanup.

2. **[WAZNE] `keep=True` i `keep_points=True` zmieniają zasłanianie przy cleanup.**

   **Dowód:** `animations.py:657–660` oraz `:720–723` wyjmują pomocnicze obiekty ze struktury i dodają je za całą strukturą. Strzałki podczas animacji są przed statycznymi przezroczystymi site’ami (`:298–299`), po niej — za nimi. Dla pojedynczej wakancji C i strzałki przecinającej jej środek porównanie buforów przed/po cleanup daje **1508 zmienionych pikseli**, maksymalnie **111/255**. Dla zachowanego punktu sieci w środku tej wakancji: **332 piksele** powyżej 5/255, maksimum **120/255**.

   **Konsekwencja:** zachowana strzałka albo punkt zmienia widoczność dokładnie przy zakończeniu animacji. Test `keep` sprawdza jedynie obecność grupy w scenie.

   **Poprawka:** zachować pomocnicze obiekty w tej samej relacji rysowania względem przezroczystych site’ów również po zakończeniu. Dodać test zachowania obrazu przy cleanup dla obu opcji.

3. **[WAZNE] `GrowSupercell.bond_animation` pomija główną grupę nowych wiązań.**

   **Dowód:** `animations.py:528–534` bezwarunkowo tworzy `_Follow`; przekazany callable jest używany dopiero w `:545` i `:549`. Próba dla NaCl `(2,1,1)`, `periodic_bonds=False`: **16 nowych wiązań, 0 wywołań `bond_animation`**.

   **Konsekwencja:** `GrowSupercell(..., bond_animation=GrowFromCenter)` nadal wygasza/rozjaśnia wiązania mechanizmem `_Follow`. Autor sceny nie może zmienić ich pojawiania się jak w `BuildFromBasis`, mimo deklaracji F1d i D16.

   **Poprawka:** zastosować przekazaną animację także do wiązań dokujących, a śledzenie końców wykonywać po jej interpolacji. Test powinien sprawdzać wywołanie callable dla każdego nowego widocznego wiązania i równocześnie przyczepienie końców.

Weryfikacja: 31 przypadków testowych uruchomionych bezpośrednio; dodatkowo geometria wiązań `(2,2,2)` i rendery do bufora bez okna.  
Nie zmieniałem plików. Pełny pytest blokował zapis plików tymczasowych; pominąłem kompilację etykiet i filmy — pozostałe artefakty czasowe nie są wykluczone.

### Co weszło do kodu i planu

Wszystkie 3 przyjęte; nowe testy porównują obraz ostatniej klatki animacji z obrazem po niej
(render do bufora bez okna, `Scene(skip_animations=True)`), wymagana różnica: 0 pikseli.

- **#1** Części, które znikają całkiem (`leaving`: wygaszane wiązania i atomy), rysowane są na
  końcu: niewidoczne nikogo nie zasłaniają, więc ich usunięcie nie zmienia obrazu. Części
  zostające są w czasie animacji w tej samej kolejności co po niej — każda zmieniająca się
  według tego, w co się zmienia (`_draw_rank`, wspólny z `Structure.see_through_last`). Test:
  9 par wakancji i 3 podstawienia obok wakancji, po 0 pikseli różnicy (wcześniej 218 i 11).
- **#2** Strzałki (`keep=True`) w czasie animacji są za całą strukturą, tak jak po niej;
  zachowane punkty sieci (`keep_points=True`) idą przed strukturę (`scene.bring_to_back`).
  Test: 0 pikseli różnicy dla obu.
- **#3** `_Follow` opakowuje animację wiązania z `bond_animation` i po jej klatce przenosi
  kształt na odcinek między bieżącymi środkami atomów. Test: `bond_animation` wywołane dla
  każdego nowego widocznego wiązania; końce nadal przyczepione (test z rundy F1d).

## Runda 8 — codex, 2026-11-07: czwarta próba prelegenta, F1e

Recenzent: `codex exec -s read-only` (codex-cli 0.160.0). Zakres: niezacommitowane zmiany po
czwartej próbie (superkomórka z widocznej komórki, wakancja `morph` domyślnie, `ring` jako
puls, prostsze sceny: `closed_cell`, `primitive_vectors`, `basis_origins`, `from_ase`,
`style`) oraz F1e w PLAN i D16 w SPEC. Odpowiedź poniżej bez zmian.

1. **[WAZNE] Wyznaczanie sieci ignoruje osie nieperiodyczne.**

   **Dowód:** `src/physics_manim/core/lattice.py:93–106` zawija wszystkie współrzędne modulo komórka i przekazuje spglib model trójwymiarowo periodyczny. Dla komórki `diag(2,2,4)`, PBC `(True,True,False)` i atomów C na wysokościach `z=0,2`, `lattice_translations` zwraca także `(0,0,0.5)`, a `primitive_vectors` — wektor `(0,0,2)`.

   **Konsekwencja:** skończony slab zostaje przedstawiony jako kryształ powtarzający się przez powierzchnię. `ShowLatticeVectors` pokazuje nieistniejącą translację, a `BuildFromBasis` traktuje warstwy jako powtórzenia sieci.

   **Poprawka:** uwzględnić PBC przy zawijaniu pozycji i wyznaczaniu równoważności; dla slabu wyznaczać wektory tylko w przestrzeni periodycznej. Dodać test wyników sieci slabu — obecny test sprawdza jedynie liczbę kopii w `closed_cell`.

2. **[WAZNE] Poprawny slab bez wektora próżni powoduje wyjątek.**

   **Dowód:** `core/lattice.py:61`, `:90` i `:161` wymagają odwracalnej macierzy 3×3. Model z komórką `diag(2,2,0)` i PBC `(True,True,False)` jest dopuszczony przez `Structure.__post_init__`. Zarówno `closed_cell`, jak i `primitive_vectors` kończą się jednak `LinAlgError: Singular matrix`.

   **Konsekwencja:** `Structure.from_ase(..., closed=True)` nie obsługuje prawidłowej dwuwymiarowej struktury, mimo niezależności komórki i PBC wymaganej przez D22.

   **Poprawka:** wyznaczać współrzędne względem niezależnych wektorów periodycznych; do spglib ewentualnie tworzyć pomocniczą pełną komórkę. Dodać przypadek slabu z zerowym trzecim wektorem.

3. **[WAZNE] `closed_cell` dodaje atomy również tam, gdzie atom już istnieje.**

   **Dowód:** `core/lattice.py:62–79` bezwarunkowo dopisuje wszystkie kopie. Dla jednostkowej komórki periodycznej i dwóch C w `(0,0,0)` oraz `(1,0,0)` wynik zawiera **16 site’ów na 8 różnych pozycjach**.

   **Konsekwencja:** dane zawierające obie ściany komórki tworzą nakładające się atomy i powielone wiązania. Nowe ID ukrywają problem przed walidacją unikalności ID. Przy wakancji można również nałożyć wakancję na istniejący atom.

   **Poprawka:** przed dodaniem kopii sprawdzać istniejące pozycje z tolerancją, zachowując oryginalne ID. Sprzeczne obsadzenia tej samej pozycji powinny dawać jawny błąd. Dodać test wejścia zawierającego przeciwległe narożniki.

4. **[WAZNE] Zaokrąglanie pozycji nie realizuje tolerancji deduplikacji i prowadzi do `AttributeError`.**

   **Dowód:** `core/lattice.py:94` używa koszyków `round(...,4)`, natomiast `:106` przekazuje tolerancję odległości do spglib. Dla jednostkowej komórki i C w `(0,0,0)` oraz `(0.999949,0,0)` pozycje nie zostają scalone, choć ich periodyczna odległość wynosi `0.000051 Å`. spglib zwraca `None`, po czym `:110` zgłasza `AttributeError: 'NoneType' object has no attribute 'rotations'`. Dla `0.999951` wywołanie przechodzi.

   **Konsekwencja:** minimalna zmiana współrzędnych przy granicy komórki przełącza działającą scenę w awarię. Wspólna stała dla współrzędnych ułamkowych i Å dodatkowo uzależnia zachowanie od rozmiaru komórki.

   **Poprawka:** porównywać pozycje przez rzeczywistą odległość periodyczną w Å, uwzględniając geometrię komórki. Sprawdzać wynik spglib przed odczytem pól i zgłaszać opisowy wyjątek. Testować obie strony granicy zaokrąglenia.

5. **[WAZNE] Zakres kandydatów `−1…1` nie zapewnia najkrótszych wektorów ani offsetów bazy.**

   **Dowód:** `core/lattice.py:116–123` ogranicza kandydatów do tego zakresu; korzystają z niego `primitive_vectors` i `basis_origins`.
   
   - Dla jednego C i komórki `[(1,0,0),(10,1,0),(0,0,1)]` wynik zawiera `(9,1,0)`, mimo że wektor sieci `(0,1,0)=b−10a` ma długość 1.
   - Dla jednostkowej komórki, Na w `(0,0,0)` i Cl w `(10.2,0,0)`, offset Cl wynosi `(9.2,0,0)` zamiast `(0.2,0,0)`.

   **Konsekwencja:** warunek objętości przechodzi, ale deklarowane „najkrótsze” wektory są błędne. Równoważne, niezawinięte współrzędne powodują wielokomórkowe przesunięcia bazy i błędne punkty wzrostu animacji.

   **Poprawka:** zredukować bazę sieci przed szukaniem wektorów; offset wyznaczać jako najbliższy obraz względem tej sieci. Dodać test komórki skośnej i przesunięcia atomu o wiele wektorów komórki. Sama kontrola wyznacznika tego nie wykrywa.

6. **[WAZNE] Dodanie `style` przesuwa dotychczasowe argumenty pozycyjne konstruktora.**

   **Dowód:** `src/physics_manim/gl/structure.py:209–218` wstawia `style` przed dotychczasowym `sheet`. Wcześniej poprawne `Structure(model, StyleSheet((package_layer(),)))` teraz kończy się `AttributeError: 'StyleSheet' object has no attribute 'species'`.

   **Konsekwencja:** istniejące sceny przekazujące arkusz lub dalsze argumenty pozycyjnie przestają działać. Nowy test używa wyłącznie argumentów nazwanych, więc regresję pomija.

   **Poprawka:** zachować kolejność dotychczasowych parametrów, a `style` dodać jako parametr wyłącznie nazwany. Dodać test starego wywołania.

7. **[WAZNE] Jawne wektory nie wystarczają już do `ShowLatticeVectors` dla dopuszczalnej wakancji.**

   **Dowód:** `gl/animations.py:760–761` wywołuje `_corner_point`, a ten bezwarunkowo uruchamia `basis_origins` (`:731`). Dla modelu z jednostkową komórką i `Site(0, None, (0,0,0))`, wywołanie `ShowLatticeVectors(crystal, np.eye(3))` kończy się `KeyError: None` w `core/lattice.py:99`. Taki site jest prawidłowym modelem; wcześniej podanie wektorów nie wymagało znajomości pierwiastka.

   **Konsekwencja:** pomocnicza animacja odmawia działania mimo kompletnych danych geometrycznych przekazanych przez autora sceny.

   **Poprawka:** przy jawnych wektorach wyznaczać domyślny początek bez analizy składu chemicznego. Dla automatycznego rozpoznawania sieci osobno obsłużyć wakancję bez `source_species`. Dodać test powyższego wywołania.

Weryfikacja: bezpośrednio przeszło 9 testów rdzenia i 23 GL; cache dyskowy Manima zastąpiłem w procesie pamięciowym ze względu na tryb tylko do odczytu. Plików nie zmieniałem.

Nie ukończyłem pełnego pytest ani czterech prób etykiet — blokował je zapis plików tymczasowych. Nie sprawdziłem filmów ani wszystkich klatek; brak pozostałych glitchy nie jest potwierdzony.

### Co weszło do kodu i planu

Wszystkie 7 przyjęte, każde z testem regresji (`tests/test_lattice.py`, `tests/test_gl.py`).

- **#1, #2** Analiza sieci na pomocniczej pełnej komórce: wektory osi periodycznych, a w
  miejsce każdej innej osi wektor próżni prostopadły do nich, o 20 Å dłuższy niż głębokość
  struktury (slab, łańcuch; także zerowy trzeci wektor). Osie sieci: periodyczne, a dla
  klastra wyciętego z kryształu (bez PBC, z komórką, np. z `closed_cell`) — osie komórki.
  `primitive_vectors` zwraca tyle wektorów, ile osi sieci.
- **#3** `closed_cell` nie dokłada kopii tam, gdzie site już jest; kopia na innym obsadzeniu
  to `ValueError`.
- **#4** Pozycje porównywane odległością (Å) z obrazem periodycznym, nie koszykami
  zaokrągleń; jedna stała `DISTANCE = 1e-3 Å` (też symprec spglib); brak wyniku spglib to
  opisowy błąd.
- **#5** Wektory prymitywne z komórki prymitywnej spglib po redukcji Niggliego; offset bazy
  jako najbliższy obraz w tej sieci (komórka skośna, współrzędne niezawinięte).
- **#6** `style` jest argumentem tylko nazwanym; dotychczasowe argumenty pozycyjne bez zmian.
- **#7** Przy jawnych wektorach `ShowLatticeVectors` nie analizuje składu (start na site'cie
  o najmniejszych x, y, z); wakancja bez `source_species` liczy się jako osobny rodzaj.

Poza recenzją: ostrzeżenie spglib 2.x o zmianie obsługi błędów wyciszone lokalnie przy
naszych wywołaniach (flaga globalna wpływałaby na pymatgen).

## Runda 9 — codex, 2026-11-07: F6, plan i rdzeń edytora

Recenzent: `codex exec -s read-only`. Zakres: ustalenia F6 w PLAN po spike'u (wspólny kontekst
GL ImGui i manimgl) oraz rdzeń studia bez GUI: `studio/document.py`, `studio/viewport.py`,
`core/elements.table_position`, `tests/test_studio.py`. `app.py` jeszcze nie istniał. Odpowiedź
poniżej bez zmian.

1. **[WAZNE] `render()` pozostawia FBO kamery jako cel rysowania ImGui.**

   **Dowód:** `src/physics_manim/studio/viewport.py:67–77` kończy render wywołaniem `Camera.blit()`. W manimgl 1.7.2 ta metoda zmienia `GL_DRAW_FRAMEBUFFER` bez przywracania poprzedniego. Próba bez okna: przed `render()` aktywne FBO miało numer **3**, po nim **2** — `camera.draw_fbo`. Backend `imgui_bundle/python_backends/opengl_backend_programmable.py:139` nie wybiera własnego FBO przed rysowaniem.

   **Konsekwencja:** sekwencja „render struktury → render ImGui” rysuje interfejs do tekstury struktury zamiast do okna. Sam wspólny kontekst nie wystarcza do integracji opisanej w planie.

   **Poprawka:** przywracać poprzednie powiązania READ/DRAW FBO i viewport po renderze albo jawnie ustanowić ten obowiązek po stronie integracji. Dodać próbę dwóch kolejnych klatek z backendem ImGui.

2. **[WAZNE] Picking zaznacza atom na pustym tle przy kształtach innych niż kula.**

   **Dowód:** `src/physics_manim/studio/viewport.py:107–112` zawsze sprawdza odległość od środka względem promienia koła. Tymczasem `gl/structure.py:180` buduje wielościany o zadanym promieniu opisanym. Dla pojedynczego C, `shape="cube"`, `radius=1`, kamery `reorient(0,0)` i kliknięcia `(0.05625, 0)` piksel obrazu wynosił **[0, 0, 0, 255]**, ale `pick()` zwrócił **0**.

   **Konsekwencja:** użytkownik wybiera atom, którego nie ma pod kursorem. Przy nakładających się obiektach pusty fragment obwiedni może również zasłonić poprawne trafienie w inny atom.

   **Poprawka:** użyć koła jako testu wstępnego, potem przecięcia promienia z właściwym kształtem; porównywać głębokość trafionej powierzchni. Zachować powyższy przypadek jako test regresji.

3. **[WAZNE] Zmiana proporcji superkomórki przenosi edycje na inne obrazy atomów.**

   **Dowód:** `src/physics_manim/studio/document.py:214–215` zmienia wyłącznie `supercell`. `core/structure.py:195–210` nadaje ID według kolejności obrazów. Odtworzenie na diamencie: po podstawieniu ID **8** w superkomórce `(2,1,1)` zmiana na `(1,2,1)` przechodzi walidację, ale pozycja podstawionego site’u zmienia się z **(3.567, 0, 0)** na **(0, 3.567, 0)**.

   **Konsekwencja:** podstawienia, wakancje, style site’ów, selekcje i ręczne wiązania mogą bez ostrzeżenia dotyczyć innych obrazów. Walidacja sprawdza istnienie ID, więc tego nie wykrywa.

   **Poprawka:** przemapować referencje przez parę „ID rodzica + współrzędne obrazu”. Referencje do usuniętych obrazów trzeba jawnie obsłużyć przed przyjęciem zmiany.

4. **[WAZNE] Zmiana klatki zachowuje referencje, choć ID są tylko indeksami nowej klatki.**

   **Dowód:** `src/physics_manim/studio/document.py:209–211` podmienia źródło, pozostawiając wszystkie edycje i referencje. Import ponownie tworzy ID z kolejności atomów. Jeśli klatka 0 ma C pod ID 0, a klatka 1 ma tam O, wcześniejsze `Substitution(0, "N")` zmienia teraz O w N. `tests/test_studio.py:140–148` sprawdza jedynie przesunięcie pozycji przy niezmienionej kolejności i składzie.

   **Konsekwencja:** wieloklatkowy XYZ ze zmianą składu lub kolejności atomów może zostać poprawnie zwalidowany, ale z edycjami zastosowanymi do niewłaściwych atomów.

   **Poprawka:** przed zachowaniem referencji sprawdzać zgodność topologii klatek. Przy braku gwarancji tożsamości wymagać resetu referencji albo jawnego mapowania; dopisać tę zasadę do ustaleń F6.

5. **[WAZNE] `set_supercell()` przyjmuje ujemne powtórzenia i obcina ułamki.**

   **Dowód:** `src/physics_manim/studio/document.py:215` wykonuje `int(n)`. W próbie:
   - `(1.9,1,1)` zostało przyjęte jako `(1,1,1)`;
   - `(-1,1,1)` przeszło również `Document`/`SceneConfig.validate()` i dało strukturę z **0 site’ów**.

   **Konsekwencja:** błędne wejście może opróżnić widok zamiast zgłosić błąd. Konwersja maskuje też pomyłki użytkownika.

   **Poprawka:** wymagać dokładnie trzech dodatnich liczb całkowitych, bez obcinania. Walidację umieścić również na wspólnej granicy `SceneConfig`/`repeat`, żeby YAML nie omijał ograniczenia.

6. **[WAZNE] Skala wiązań omija deklarowaną walidację dokumentu.**

   **Dowód:** `src/physics_manim/studio/document.py:162–173` konwertuje skalę na `float`, ale nie sprawdza zakresu ani skończoności. Zarówno **−1**, jak i **NaN** zostały przyjęte przez `Document(...)`, który wywołuje `SceneConfig.validate()`.

   **Konsekwencja:** dokument uznany za poprawny zawiera regułę niemającą sensownej interpretacji geometrycznej. Zapis YAML utrwala taki stan, a problem ujawnia się dopiero przy wyznaczaniu wiązań.

   **Poprawka:** walidować skończoną, nieujemną skalę globalną i wartości `pair_scale` we wspólnym modelu reguł. Dodać test odrzucenia NaN i wartości ujemnej przez dokument oraz loader.

7. **[WAZNE] Usuwanie ręcznego wiązania zależy od sposobu zapisania jego klucza.**

   **Dowód:** `src/physics_manim/studio/document.py:184–189` kanonizuje nowe `keys`, ale porównuje je z niekanonizowanym `rules.manual`. Konfiguracja z ręcznym `(7,0,(0,0,0))` jest obsługiwana przez renderer, jednak po `hide_bonds(..., [(7,0,(0,0,0))])` wpis nadal pozostaje w `manual`. Po `show_bonds(..., [0,7])` wraca do widoku. To samo dotyczy odwróconych kluczy z niezerowym przesunięciem.

   **Konsekwencja:** równoważne YAML-e dają inne rezultaty tych samych poleceń edytora. Usunięte ręczne wiązanie może później nieoczekiwanie wrócić.

   **Poprawka:** normalizować klucze zapisane w regułach albo kanonizować obie strony porównania. Objąć testem odwrócony klucz periodyczny i sekwencję hide → show.

8. **[WAZNE] Test pikselowy nie potwierdza twierdzenia planu o zgodności edytora z renderem sceny.**

   **Dowód:** `tests/test_studio.py:211–223` renderuje oba obiekty przez ten sam `Viewport`, tę samą kamerę standalone i ten sam `as_in_3d_scene`. Fixture w `:164–165` nie używa `SharedCamera`. Błąd w `as_in_3d_scene` wystąpi identycznie po obu stronach; brak przywracania FBO również nie wpływa na porównanie. Mimo tego `PLAN.md:379–380` przedstawia wynik „0 px” jako potwierdzenie zgodności z filmem.

   **Konsekwencja:** test sprawdza odtworzenie konfiguracji, ale może przechodzić przy zepsutej integracji ImGui i przy błędnym odwzorowaniu zachowania `ThreeDScene`.

   **Poprawka:** zachować go jako test renderowania po round-trip YAML. Osobno porównać rzeczywistą ścieżkę sceny z widokiem oraz sprawdzić współdzielony kontekst. Do tego czasu zawęzić twierdzenie w planie.

9. **[DROBNE] Podgląd równy bieżącemu stanowi oznacza dokument jako zmieniony.**

   **Dowód:** `src/physics_manim/studio/document.py:51–52` uznaje każdy istniejący `preview` za zmianę. `Document(config).show(config)` daje **`dirty == True`**, mimo że `commit()` nie doda kroku historii, ponieważ `apply()` rozpoznaje równość.

   **Konsekwencja:** dotknięcie kontrolki lub powrót suwakiem do wartości początkowej może wywołać fałszywy komunikat o niezapisanych zmianach.

   **Poprawka:** usuwać podgląd równy bieżącemu stanowi w `show()` albo uwzględniać tę równość w `dirty`. Sprawdzić przypadek również przy istniejącej gałęzi redo.

10. **[DROBNE] `bonds_within()` zwraca także wiązania niewidoczne.**

    **Dowód:** `src/physics_manim/studio/document.py:176–181` deklaruje klucze „drawn bonds”, lecz filtruje wyłącznie końce. Po ukryciu wszystkich ośmiu atomów diamentu funkcja nadal zwróciła **16 wiązań**. Pomija widoczność site’ów i styl kategorii wiązań.

    **Konsekwencja:** polecenie operujące według tego kontraktu na narysowanych wiązaniach zmienia również elementy niewidoczne.

    **Poprawka:** filtrować przez rozstrzygnięty styl wiązania albo jawnie zmienić kontrakt na wszystkie wiązania wynikające z reguł.

Weryfikacja: przeszło 11 bezpośrednich wywołań istniejących testów, z modelem źródła i cache’em zastąpionymi w pamięci, oraz opisane próby regresji. Pełny pytest zablokował brak zapisywalnego katalogu tymczasowego.

Nie sprawdziłem okna ImGui ani renderowania etykiet LaTeX; `app.py` poza zakresem. Zgodność wspólnego kontekstu z działającym interfejsem pozostaje niepotwierdzona.

### Co weszło do kodu i planu

Wszystkie 10 przyjęte, z testami regresji w `tests/test_studio.py`.

- **#1** `Viewport.render()` zapamiętuje i przywraca powiązania READ/DRAW FBO i viewport.
- **#2** Wybór myszą: promień z kamery przecinany z otoczką wypukłą narysowanej bryły
  (`scipy.spatial.ConvexHull`, cache per site), koło tylko jako test wstępny; przypadek
  sześcianu z recenzji jest testem.
- **#3, #5** Studio nie zmienia superkomórki (usunięte `set_supercell` i pole w panelu);
  `SceneConfig.validate` wymaga trzech dodatnich liczb całkowitych (także z YAML).
- **#4** Zmiana klatki odrzucona, gdy config odwołuje się do site'ów, a nowa klatka ma pod
  tymi ID inne pierwiastki.
- **#6** `BondRules.__post_init__`: skala globalna i par dodatnia i skończona (bez `bool`);
  `set_bond_scale` nie zamienia już wartości na `float` przed walidacją.
- **#7** `hide_bonds` i `add_bond` porównują klucze kanonicznie w obu kierunkach.
- **#8** Nowy test: widok = `ThreeDScene` z tym samym configiem (0 px). Wyszło przy tym, że
  widok miał czarne tło, a film `#333333` z konfiguracji manimgl — kamera edytora bierze teraz
  ustawienia sceny (`film_camera`). W prawdziwym oknie `tools/studio_acceptance.py` porównuje
  obraz z kontekstu okna z `ThreeDScene` (0 px albo pojedyncze piksele krawędzi MSAA o 1
  poziom na 255, różne w kolejnych przebiegach).
- **#9** `show()` z configiem równym bieżącemu nie ustawia podglądu.
- **#10** Kontrakt `bonds_within` zmieniony na „wiązania z reguł, narysowane czy nie”.

## Runda 10 — codex, 2026-11-07: GUI studia (F6) oraz D24 i plan F6b

Recenzent: `codex exec -s read-only`. Zakres: (A) cały kod F6 po rundzie 9 — `studio/app.py`,
`document.py`, `viewport.py`, walidacje w rdzeniu, `tools/studio_acceptance.py`; (B) nowa
decyzja D24 (obszary ukrywania, port `SceneHideVolume` z Defect-Studio, prośba prelegenta)
i faza F6b w PLAN, przed kodem. Odpowiedź poniżej bez zmian.

A — kod F6

1. **[WAŻNE] Otwarcie innego pliku bezwarunkowo usuwa niezapisane zmiany.**

   **Dowód:** `src/physics_manim/studio/app.py:75–85`: `open()` zastępuje dokument i historię bez sprawdzenia `dirty`. `runner()` nie rejestruje również ochrony przy zamknięciu okna.

   **Konsekwencja:** otwarcie kolejnego POSCAR/YAML albo zamknięcie okna bezpowrotnie usuwa pracę, również trwający podgląd edycji.

   **Poprawka:** przed zastąpieniem dokumentu i zamknięciem okna obsłużyć niezapisane zmiany: zapisz, odrzuć, anuluj. Anulowanie dialogu zapisu musi anulować również pierwotną operację.

2. **[WAŻNE] Błąd pierwszej przebudowy widoku kończy się kolejnym wyjątkiem; późniejszy pozostawia nieaktualny obraz oznaczony jako aktualny.**

   **Dowód:** `app.py:206–214` ustawia `self.shown = self.document.config` także po wyjątku z `view.show()`. Dalej `viewport()` bezwarunkowo korzysta z `view.structure.model`. Poprawny model dokumentu może mieć np. etykietę LaTeX, której kompilacja zawiedzie dopiero podczas tworzenia mobjectu.

   **Konsekwencja:** przy pierwszym otwarciu `view.structure` pozostaje `None`, więc zamiast komunikatu pojawia się `AttributeError`. Przy istniejącym widoku edytor pokazuje poprzednią strukturę, ale zapisuje nową konfigurację i nie ponawia przebudowy.

   **Poprawka:** ustawiać `shown` dopiero po udanym `show()`. Przy błędzie przerwać obsługę pickingu i zaznaczenia dla nowej konfiguracji; obsłużyć pusty widok bez dereferencji `None`.

3. **[WAŻNE] Granicą kroku undo jest aktywność całego interfejsu, więc różne kontrolki mogą zlać się w jedną operację.**

   **Dowód:** `app.py:124–127` zatwierdza podgląd wyłącznie wtedy, gdy nie jest aktywny żaden element i nie jest wciśnięty żaden przycisk myszy. `style_editor()` używa wspólnego podglądu dla koloru i promienia (`:354–364`). Przejście z aktywnego pola koloru do przeciągania promienia może zachować podgląd: podczas kliknięcia działa blokada myszy, później blokada nowego aktywnego elementu.

   **Konsekwencja:** jedno undo cofa kolor i promień razem. Podobnie operacja natychmiastowa wykonana na `document.config` może zatwierdzić wcześniejszy podgląd wraz ze swoim wynikiem. Próba w pamięci: dwa podglądy różnych pól → commit → historia długości 2; jedno undo usuwa oba pola.

   **Poprawka:** śledzić kontrolkę będącą właścicielem podglądu i zatwierdzać jej edycję przy zakończeniu albo zmianie właściciela. Dla `color_edit3` uwzględnić pola i picker w popupie. Przed odrębną operacją natychmiastową zatwierdzić poprzednią edycję.

4. **[WAŻNE] Test porównujący widok z `ThreeDScene` renderuje scenę w niewłaściwym kontekście GL.**

   **Dowód:** `tests/test_studio.py:322`: po utworzeniu sceny powstaje drugi `Camera`, który ustanawia własny kontekst standalone. Następne `scene.update_frame()` i `scene.camera.get_image()` nie wchodzą do `scene.camera.ctx`. W manimgl `Camera.capture()` nie przełącza kontekstu. Próba przez WGL potwierdziła dwa różne uchwyty kontekstów; aktywny pozostawał kontekst drugiej kamery. Numery FBO obu kamer mogą być identyczne.

   **Konsekwencja:** wynik „0 px” może oznaczać odczyt i renderowanie w zasobach drugiej kamery, zamiast niezależnego porównania filmu z widokiem. Poprawka rundy 9 #8 pozostaje niepełna mimo deklaracji w `PLAN.md:382–383`.

   **Poprawka:** cały render i odczyt filmu wykonać wewnątrz `with scene.camera.ctx`, a render widoku w jego kontekście. Dodać kontrolę, że obrazy zawierają oczekiwaną geometrię. Ścieżka `compare()` w narzędziu akceptacyjnym ma już jawne wejście do kontekstu sceny.

5. **[WAŻNE] Narzędzie akceptacyjne może zakończyć się sukcesem mimo niedokończonego lub błędnego testu silnika.**

   **Dowód:** `tools/studio_acceptance.py:184` sprawdza tylko własne `failures` oraz `len(log) < 10`. Nie sprawdza statusu testu ImGui ani ukończenia wszystkich etapów. Ponad dziesięć wpisów sukcesu powstaje przed zapisem i zakończeniem całej akceptacji. Zainstalowany imgui-bundle przechwytuje wyjątki callbacku i zapisuje je jako błąd silnika (`_imgui_test_engine_python_safety.py`), bez dopisania do tej listy.

   **Konsekwencja:** po późnym wyjątku lub przerwaniu próby i ręcznym zamknięciu okna skrypt może zwrócić `0`, mimo niesprawdzonego zapisu lub redo.

   **Poprawka:** wymagać jawnego znacznika ukończenia wszystkich etapów i pomyślnego statusu testu silnika. Zapewnić zakończenie aplikacji również po błędzie callbacku. Liczba wpisów logu nie powinna zastępować tych warunków.

6. **[WAŻNE] Zapis źródła względem YAML działa tylko dla potomków katalogu zapisu.**

   **Dowód:** `src/physics_manim/core/config.py`, `to_dict()`: `Path.relative_to()` przy źródle poza katalogiem YAML przechodzi na ścieżkę absolutną. Próba: źródło `D:/project/data/POSCAR`, YAML w `D:/project/scenes` → zapisane `D:/project/data/POSCAR`, zamiast `../data/POSCAR`.

   **Konsekwencja:** typowy projekt z oddzielnymi katalogami danych i konfiguracji przestaje działać po przeniesieniu całego katalogu projektu.

   **Poprawka:** użyć ścieżki względnej obejmującej `..`, np. `os.path.relpath`; ścieżkę absolutną pozostawić jako fallback dla różnych dysków Windows. Dodać przypadek katalogów sąsiednich.

7. **[DROBNE] Błąd otwarcia pierwszego pliku jest niewidoczny.**

   **Dowód:** `app.py:81–82` zapisuje komunikat, ale `status():187–189` wraca przed jego wyświetleniem, jeśli dokument nie istnieje.

   **Konsekwencja:** nieistniejący plik, błędny YAML lub nieobsługiwany format pozostawia tylko instrukcję otwarcia pliku.

   **Poprawka:** wyświetlać `message` również bez dokumentu.

B — D24 i plan F6b

8. **[WAŻNE] Plan nie określa kontraktu czasu dla animacji przekraczania granicy.**

   **Dowód:** `PLAN.md:435–439` wymaga każdego przejścia osobno i dopuszcza dowolne `mobject → Animation`, ale nie określa długości animacji site’u, zachowania przy następnym przejściu ani obsługi cofającego `rate_func`. Akceptacja `:452–453` sprawdza końcową klatkę i kolejność, bez wielokrotnych przecięć.

   **Konsekwencja:** przesuwana kula może objąć i opuścić atom między dwiema próbkami klatek. Porównanie masek kolejnych klatek nie zauważy obu zdarzeń. Dłuższy fade może też nadal trwać, gdy ten sam atom powinien ponownie się pojawić.

   **Poprawka:** określić interpolację parametrów, sposób znajdowania wszystkich przecięć i regułę nakładających się animacji site’u. Dodać test wejście → wyjście przy jednakowej masce na końcach oraz test dla nieliniowego czasu. Zdarzenia wyliczać w animacji uruchamianej przez `construct()`, bez zapisywania osi czasu w YAML.

9. **[WAŻNE] Animacja nie ma zdefiniowanego przejścia od statycznego stanu końcowego do `start`.**

   **Dowód:** `PLAN.md:432–436`: `from_config` od razu stosuje zapisany obszar, natomiast `MoveHideVolume` ma animować od `start` do tego obszaru. Brakuje kontraktu stanu początkowego i semantyki wymiarów zerowych. D24 nazywa `start` wartościami granicznymi.

   **Konsekwencja:** scena pokazująca strukturę przed wywołaniem animacji najpierw pokazuje maskę końcową, po czym przeskakuje do początkowej. Nie wiadomo też, czy start z promieniem lub wysokością równą zero jest dozwolony i czy obejmuje site dokładnie w środku.

   **Poprawka:** ustalić, jak autor sceny przygotowuje strukturę w stanie początkowym i co dokładnie robi `begin()`. Jawnie opisać dopuszczalne stany zdegenerowane i przynależność granicy. Testować pierwszą klatkę oraz zakończenie, nie tylko ostatnią.

10. **[WAŻNE] Walidacja `fractional` dopuszcza komórki, dla których współrzędne ułamkowe nie są jednoznaczne.**

   **Dowód:** `PLAN.md:430–431` wymaga jedynie istnienia komórki. Rdzeń dopuszcza np. slab z `cell=diag(2,2,0)` i PBC `(True,True,False)`; jest to przypadek świadomie obsłużony po rundzie 8.

   **Konsekwencja:** przeliczenie pozycji do przestrzeni ułamkowej przez odwrotność macierzy zawiedzie. Pseudoodwrotność bez dodatkowej semantyki zgubi odległość od płaszczyzny slabu i zmieni znaczenie objętości.

   **Poprawka:** wymagać dla `fractional` pełnego rzędu komórki albo zdefiniować osobny kontrakt dla komórek osobliwych. Najmniejsza kompletna wersja: opisowy błąd i test slabu z zerowym wektorem; `angstrom` nadal działa.

11. **[WAŻNE] Kotwice nie zostały włączone do ochrony referencji przy zmianie źródła.**

   **Dowód:** F6b dodaje `anchor` jako ID site’ów (`PLAN.md:425`), lecz nie przewiduje zmiany `_refers_to_sites()` ani testu zmiany klatki. Obecna funkcja zna edycje, style, selekcje, wiązania i orbitale.

   **Konsekwencja:** konfiguracja mająca wyłącznie obszar zakotwiczony w atomach będzie mogła przełączyć się na klatkę z innymi pierwiastkami pod tymi ID. Obszar zostanie zakotwiczony w innych atomach.

   **Poprawka:** dopisać kotwice do zakresu ochrony źródła i testów F6b. Określić też, czy `center` przy kotwicy jest zabroniony, ignorowany czy stanowi przesunięcie — ma to bezpośrednie znaczenie dla `start.center`.

12. **[WAŻNE] Animacja pojedynczego obszaru nie ma kontraktu łączenia z pozostałymi maskami i stylem.**

   **Dowód:** `SPEC.md:146–148` definiuje sumę aktywnych masek oraz widoczność zależną od stylu. `PLAN.md:435–439` opisuje pojawianie się site’u przy przekroczeniu granicy jednego obszaru, bez odniesienia do pozostałych warunków.

   **Konsekwencja:** opuszczenie animowanego obszaru nie może uruchamiać `FadeIn`, jeśli atom nadal obejmuje drugi obszar albo ukrywa go styl. Analogicznie wiązanie nie może wrócić, gdy drugi koniec pozostaje zamaskowany.

   **Poprawka:** wyzwalać animacje wyłącznie przy zmianie wynikowej widoczności: styl ∧ brak pokrycia przez dowolną aktywną maskę. Dodać test dwóch nakładających się obszarów, ukrycia stylem oraz wiązania z nadal ukrytym końcem.

Weryfikacja: przeszło osiem bezpośrednich wywołań istniejących testów, z odczytem źródła i cache’em zastąpionymi w pamięci. Sprawdziłem też render standalone i przełączanie kontekstów przez WGL.

Nie otwierałem okna ImGui; pełny pytest i picking przez SciPy zablokował brak zapisywalnego katalogu tymczasowego. Zachowanie interakcji w prawdziwym oknie pozostaje niepotwierdzone.

### Co weszło do kodu i planu

Wszystkie 12 przyjęte.

- **#1** Modal „Unsaved changes” (Zapisz/Odrzuć/Anuluj) przed otwarciem innego pliku i przed
  zamknięciem okna (`confirm_exit` hello_imgui); anulowany dialog zapisu nie wykonuje
  odłożonej operacji. Sprawdzane w prawdziwym oknie (skrypt akceptacji).
- **#2** `shown` tylko po udanym `show()`; nieudana konfiguracja nie jest ponawiana co klatkę;
  bez narysowanej struktury — komunikat zamiast wyjątku; obraz starszego stanu przyciemniony
  i bez wyboru myszą.
- **#3** Podgląd należy do kontrolki (`preview="<nazwa>"`): przeciągnięcie innej kontrolki
  albo inna edycja (także Ctrl+Z/Y) najpierw zamyka poprzednie jako osobny krok. Skrypt
  akceptacji: przeciągnięcie promienia = jeden krok undo.
- **#4** `Viewport.render()` i `image()` pracują we własnym kontekście kamery (`with ctx`),
  test `ThreeDScene` renderuje scenę w jej kontekście i sprawdza, że obraz zawiera kryształ.
- **#5** Skrypt akceptacji: sukces tylko z flagą ostatniego kroku i bez porażek; okno zamyka
  się po zakończeniu funkcji testu, także po wyjątku.
- **#6** Ścieżka źródła przez `os.path.relpath` (także `../data/POSCAR`), absolutna tylko
  przy innym dysku; test z katalogami obok siebie i przeniesionym projektem.
- **#7** Komunikat błędu widoczny także bez otwartego dokumentu.
- **#8, #9, #12** PLAN F6b pkt 4: kontrakt stanu początkowego (`from_config(start=True)`,
  inna maska → błąd), czasu (parametry liniowo w `rate_func(α)`, zdarzenia z próbek co
  1/1000 w czasie α, więc cofający się `rate_func` działa), widoczności wynikowej (styl ∧
  wszystkie maski) i nienachodzących na siebie animacji jednego site'u; nowe testy
  w akceptacji.
- **#9, #10** Wymiar zero = obszar pusty (także site w środku); `fractional` wymaga komórki
  pełnego rzędu także dla obszaru wyłączonego; testy (slab z zerowym wektorem).
- **#11** Kotwice w `_refers_to_sites` (zmiana klatki odrzucona); przy kotwicy `center`
  zabroniony (środek to średnia pozycji site'ów).

## Runda 11 — codex, 2026-11-07: kod F6b (obszary ukrywania)

Recenzent: `codex exec -s read-only`. Zakres: cały kod F6b — `core/volumes.py`, maska
i stany obszarów w `gl/structure.py`, `MoveHideVolume` z `_Timeline`, edycje i panel
obszarów w studiu, testy, `tools/studio_acceptance.py`, `examples/f6b_volumes.py`. Odpowiedź
poniżej bez zmian.

1. **[WAZNE] Atom niewidoczny między przejściami nadal zasłania geometrię za nim.**

   **Dowód:** `src/physics_manim/gl/animations.py:934–947`: obiekt widoczny na obu końcach pozostaje w dotychczasowej kolejności rysowania; do `leaving` trafia tylko wtedy, gdy kończy niewidoczny. Próba: atomy `(0,0,1)` i `(0,0,-1)`, kula przesuwana przez przedni atom. W połowie animacji przedni atom ma opacity `0`, ale obraz różni się o **5610 pikseli** od struktury z prawidłowo zastosowaną maską. Render bez okna, różnica kanału >5.

   **Konsekwencja:** znikający atom wycina dziurę w atomie za nim. Wielokrotne przejścia łamią kontrakt widoczności wynikowej mimo poprawnych wartości opacity.

   **Poprawka:** wyłączać ukryte części z rysowania między zdarzeniami. Podczas przejść ustalać kolejność względem aktualnie nieprzezroczystych części; jednorazowy podział na `preadd/temporary/leaving` nie wystarcza. Dodać test pikselowy zasłaniania podczas przejścia tam i z powrotem.

2. **[WAZNE] Nowo odsłonięte obrysy nie dziedziczą ustawień renderowania sceny 3D.**

   **Dowód:** `src/physics_manim/gl/structure.py:replace_model()` buduje nowe części przez `make_site()`, a `commit()` dodaje je bez ustawień wykonywanych przez `ThreeDScene.add()`. W próbie odsłonięcia atomu z `outline="solid"` jego obrys po zakończeniu miał **`depth_test=False`**, natomiast świeża struktura dodana do `ThreeDScene` — **`True`**. Obrazy różniły się o **2652 piksele** przy atomie zasłaniającym obrys.

   **Konsekwencja:** obrys prześwituje przez atom stojący przed nim. Końcowa scena nie odpowiada świeżemu `Structure.from_config(config)`. Problem obejmuje również inne nowo tworzone części wektorowe, w tym etykiety.

   **Poprawka:** przekazywać nowym częściom obowiązujące ustawienia sceny: test głębi i ustawienia kreski, również dla obiektów tymczasowych. Sprawdzić zakończenie animacji w `ThreeDScene` z obrysem za innym atomem.

3. **[WAZNE] `rate_func` przekazane przez `Scene.play()` nie steruje ruchem obszaru.**

   **Dowód:** `src/physics_manim/gl/animations.py:910–922` wylicza próbki i stan końcowy w konstruktorze, używając lokalnego `rate`. Późniejsze `Animation.update_rate_info()`, wywoływane przez `Scene.play(rate_func=...)`, zmienia tylko atrybut animacji. Dla atomu w odległości 1 Å i promienia rosnącego `0→4`:
   
   - `MoveHideVolume(..., rate_func=linear)` — przy `α=0.28` opacity wynosi `0`;
   - ustawienie `linear` przez mechanizm `Scene.play()` — przy `α=0.28` opacity nadal wynosi `1`; zdarzenie pozostaje około `α=0.3265`.

   **Konsekwencja:** standardowy sposób ustawiania tempa Manima jest ignorowany. Nadpisanie funkcją cofającą może również pozostawić niewłaściwy stan końcowy.

   **Poprawka:** przygotowywać harmonogram i zmianę stanu w `begin()`, po zastosowaniu parametrów `play()`, z jednej aktualnej funkcji czasu.

4. **[WAZNE] Poprawnie przyjęte listy współrzędnych powodują wyjątek w `at()`.**

   **Dowód:** `src/physics_manim/core/volumes.py:115–118` rozpoznaje wektor wyłącznie przez `isinstance(a, tuple)`, chociaż `_triple()` dopuszcza także listy. Wywołanie:
   
   ```python
   HideVolume(
       "v", "sphere", center=[0, 0, 0],
       radius=1, start={"radius": 0},
   ).at(0.5)
   ```
   
   kończy się `TypeError: can't multiply sequence by non-int of type 'float'`. To samo dotyczy `rotation` oraz `half_sides`, jeśli ich listowa wartość nie została nadpisana w `start`.

   **Konsekwencja:** konfiguracja poprawna według walidacji działa statycznie, ale zatrzymuje tworzenie `MoveHideVolume`.

   **Poprawka:** normalizować wszystkie wektory do krotek przy tworzeniu albo interpolować zarówno listy, jak i krotki jako tablice. Dodać regresję z częściowym `start`.

5. **[DROBNE] Błąd renderowania stanu końcowego blokuje również poprawny podgląd startu.**

   **Dowód:** `src/physics_manim/studio/app.py:267–273` zapamiętuje nieudaną konfigurację w `self.failed`, bez uwzględnienia `show_start`. Przełączenie podglądu w `:524–526` zeruje tylko `self.shown`. Przykład: stan końcowy odsłania etykietę, której kompilacja zawodzi, natomiast maska początkowa całkowicie ją ukrywa. Po błędzie przełączenie na start nadal pomija `view.show()` przez warunek `self.failed is not config`.

   **Konsekwencja:** edytor nie pokazuje poprawnego stanu początkowego; pozostaje pusty albo pokazuje starszy obraz.

   **Poprawka:** uwzględnić tryb start/koniec w kluczu zapamiętanego błędu albo czyścić `failed` przy jego przełączaniu.

Weryfikacja: 17 istniejących testów uruchomionych bezpośrednio przeszło; dodatkowo wykonałem opisane reprodukcje i rendery bez okna. Cache Manima zastąpiłem w pamięci.

Nie sprawdziłem interakcji w oknie ImGui ani kompilacji etykiet LaTeX. Pełny pytest blokuje brak zapisywalnego katalogu tymczasowego; kodu nie zmieniałem.

### Co weszło do kodu i planu

Wszystkie 5 przyjęte, każde z testem regresji (`tests/test_volumes.py`).

- **#1** Części niewidoczne w danej klatce (wszystkie przezroczystości zero) rysowane po
  wszystkich innych; test pikselowy: kula przechodzi przez atom przed drugim atomem (bez
  poprawki test pada — sprawdzone mutacją).
- **#2** `Structure.match_scene`: części zbudowane po dodaniu struktury do sceny dostają jej
  test głębi (dotyczy też wakancji i podstawień z F1); `as_in_3d_scene` robi dokładnie to, co
  `ThreeDScene.add` (płaska kreska tylko dla samego VMobjectu).
- **#3** Harmonogram w `begin()`, z `rate_func` takim, jak zostawił go `Scene.play`.
  Przy przenosinach wyszło, że `Animation.__init__` nadpisuje atrybut `name` — nazwa obszaru
  jest teraz w `volume_name`.
- **#4** Wektory obszaru (także w `start`) zamieniane na krotki przy tworzeniu.
- **#5** Nieudana budowa widoku zapamiętana razem z trybem start/koniec.

Poza recenzją: dwa testy obrazów w `test_studio.py` dopuszczają różnicę 2 poziomów na 255
(krawędzie MSAA potrafią się zaokrąglić inaczej między renderami; raz na kilka przebiegów).

## Runda 12 — codex, 2026-11-08: plan F6c i narzędzie pomiaru

Recenzent: `codex exec -s read-only`. Zakres: nowa sekcja F6c w `PLAN.md` (uwagi prelegenta
po pierwszym uruchomieniu studia: FPS, styl DS, zaznaczanie wiązań i obszarów, narzędzia DS,
obraz na cały panel), pierwsza wersja `tools/studio_profile.py`, kod studia jako punkt
wyjścia. Odpowiedź poniżej bez zmian.

1. **[WAZNE] Narzędzie zalicza przekroczenie wymaganego p95.**

   **Dowód:** `PLAN.md:519–520` wymaga mediany ≤16,7 ms i p95 ≤33 ms. `tools/studio_profile.py:176–177` oblicza oba, ale `slow` zależy wyłącznie od mediany.

   **Konsekwencja:** faza z medianą 12 ms i p95 200 ms przejdzie akceptację mimo widocznych zacięć.

   **Poprawka:** sprawdzać oba progi. Dodać mały test oceny wyników na sztucznych próbkach, w tym przypadek przekroczenia wyłącznie p95.

2. **[WAZNE] „Przeciąganie” mierzy inny przebieg edycji i historii niż rzeczywisty suwak.**

   **Dowód:** `tools/studio_profile.py:115–124` wywołuje `studio.act()` co klatkę, bez naciśnięcia myszy i aktywowania kontrolki. Następnie `Studio.frame()` (`app.py:181–185`) zatwierdza podgląd, gdy żaden przycisk ani widżet nie jest aktywny.

   **Konsekwencja:** zamiast jednego kroku undo powstają kolejne zatwierdzenia. Pomiar obejmuje inną pracę dokumentu i omija obsługę widżetu, aktywację, zwolnienie oraz rzeczywiste opóźnienie między ruchem myszy a obrazem.

   **Poprawka:** przeciągać rzeczywiste kontrolki silnikiem ImGui; sprawdzić zmianę wartości i dokładnie jeden krok undo. Obecny wariant pozostawić co najwyżej jako osobny pomiar ciągłych zmian przez API.

3. **[WAZNE] Nazwy faz nie dowodzą wykonania mierzonej interakcji; błędy mogą dać sukces.**

   **Dowód:** `studio_profile.py:103–110` ustawia `studio.volume`, ale nie aktywuje zakładki „Volumes”. Panele „Bonds”, „Source” i „Volumes” dzielą dock (`app.py:656–658`). Skrypt nie sprawdza aktywnej zakładki, zmiany orientacji, skuteczności edycji ani ukończenia testu. `Studio.act()` przechwytuje błędy (`app.py:84–85`), a profil jedynie drukuje `studio.message` przed zwróceniem wyniku.

   **Konsekwencja:** „edytor obszaru” może być niewidoczny, a szybka, odrzucona edycja może poprawić wynik. Wyjątek pod koniec ostatniej fazy nie musi spowodować kodu 1, jeśli próbki już istnieją.

   **Poprawka:** jawnie aktywować mierzone panele, potwierdzać efekty interakcji, wymagać znacznika ukończenia i braku błędów. Dla konfiguracji bez obszaru oznaczać fazę jako nieobsługiwaną albo przygotować wymagany obszar — obecnie brak fazy zawsze oznacza porażkę.

4. **[WAZNE] Pomiar usuwa koszty rozpoczęcia interakcji i nie mierzy czasu wyświetlenia klatki.**

   **Dowód:** `studio_profile.py:67–70` mierzy odstęp między wejściami do `show_gui`, a `:171` usuwa pierwsze dwie próbki każdej fazy. Pierwsza zmiana może uruchamiać budowę części, inicjalizację shaderów i cache. Wyłączenie vsync/idling (`:39–40`) usuwa ograniczenia harmonogramu, ale nie dodaje pomiaru zakończenia pracy GPU ani prezentacji. `--cprofile` działa podczas tego samego pomiaru i oceny progów.

   **Konsekwencja:** wynik opisuje przepustowość pętli aplikacji w warunkach testowych. Nie potwierdza czasu reakcji widocznego dla użytkownika; pojedynczy długi zastój może zniknąć zarówno przez odrzucenie próbek, jak i przez percentyl.

   **Poprawka:** osobno raportować rozgrzaną medianę/p95 oraz pierwszą reakcję i maksimum. Przypisywać odstęp do fazy poprzedniej klatki. Oddzielić przebieg diagnostyczny z profilerem od przebiegu akceptacyjnego; dodać próbę z normalnymi ustawieniami prezentacji. Nie opisywać pomiaru panelu jako czasu GPU.

5. **[WAZNE] Cel wydajności obejmuje za małą scenę i nie określa warunków po zmianie FBO.**

   **Dowód:** `PLAN.md:551–552` wymaga wyłącznie `nacl.yaml`; profil wymusza jedno okno 1600×960 (`studio_profile.py:43`). Tymczasem `SPEC.md:20–22` wskazuje około 1000 atomów, a `reports/B1.md` dokumentuje 1000 atomów i 2000 wiązań. F6c pkt 3 uzależni liczbę renderowanych pikseli od panelu i DPI.

   **Konsekwencja:** optymalizacja może przejść dla 64 jonów, a nadal blokować typową większą strukturę. Ten sam rozmiar logiczny okna przy większym DPI zwiększy koszt GPU.

   **Poprawka:** dołączyć scenę B1 lub odpowiednik 500–1000 atomów z wiązaniami periodycznymi. Określić dla niej próg, sprzęt odniesienia, MSAA i rzeczywisty rozmiar FBO. Sprawdzić co najmniej dwa rozmiary panelu i skalowanie DPI; raportować również liczbę widocznych atomów i części wiązań.

6. **[WAZNE] Warunek „kamera stoi” jest niewystarczający dla optymalizacji billboardów.**

   **Dowód:** diagnoza `PLAN.md:516–518` ma oparcie w kodzie: `_face_camera()` zapisuje punkty bezwarunkowo (`gl/structure.py:117–131`); `note_changed_data()` propaguje zmianę do rodziców (`manimlib/mobject/mobject.py:205–209`), a `render()` ponownie zbiera dane całej rodziny (`:2028–2036`, `:2053–2056`). Jednak `_face_camera()` zależy także od środka i szerokości bryły oraz `flat_points`, nie tylko orientacji kamery.

   **Konsekwencja:** dosłowne wykonanie pkt 2c pozostawi obrys lub etykietę w starym miejscu podczas przesunięcia, skalowania albo morphu atomu przy nieruchomej kamerze.

   **Poprawka:** pomijać zapis dopiero przy niezmienionych wszystkich wejściach billboardu. Dodać przypadki ruchu i skalowania bryły oraz wymiany etykiety przy stałej kamerze. Liczb „492 bryły” i „1,7 ms” nie traktować jako stałych właściwości sceny — raportować je z konkretnego przebiegu.

7. **[WAZNE] „Szablony — testy F1/F6b bez zmian” nie sprawdza równoważności geometrii ani topologii.**

   **Dowód:** `Surface` przechowuje `point`, `du_point`, `dv_point` jako float32 i osobne `triangle_indices` (`manimlib/mobject/types/surface.py:29–35`, `:73–120`). Próba bez okna: sfera o promieniu 0,37 i przeskalowana sfera jednostkowa różniły się w każdym z trzech pól maksymalnie o **2,384×10⁻⁷**. Druga próba: po `Sphere(resolution=(12,6)).become(Sphere(resolution=(24,12)))` obiekt miał 288 rekordów danych, ale nadal rozdzielczość `(12,6)` i maksymalny indeks 71 zamiast 287. `Mobject.become()` nie kopiuje tych metadanych (`mobject.py:718–740`).

   **Konsekwencja:** zgodność matematyczna przekształcenia nie gwarantuje identycznego obrazu, zwłaszcza normalnych. Istniejący problem topologii przy `become`/`Transform` nie zostanie wykryty samymi testami statycznych końców.

   **Poprawka:** porównać nowy builder z dotychczasowym: trzy pola punktowe, normalne, indeksy, gradienty i obrazy dla kilku promieni oraz kierunków walca. Określić tolerancję pikselową. Dodać animacje między częściami o różnych rozdzielczościach oraz sprawdzenie niezależności kopii szablonu.

8. **[WAZNE] Lista zależności przebudowy częściowej jest niepełna, a przenoszenie części wymaga jawnego zarządzania rodzicami.**

   **Dowód:** `PLAN.md:523–524` wylicza lokalne wejścia części. Builder zależy również od `origin=model.centre()`, skali, `periodic_bonds`, komórki i `frame` (`gl/structure.py:215–247`, `point()`, `all_bonds()`). Etykieta pochodzi z `sheet.label_tex()`, a gradient z `sheet.bond_paint()`. Dochodzą `match_scene()` i `see_through_last()`. Manimgl `add()` dopisuje rodzica bez odłączania poprzedniego (`mobject.py:456–464`).

   **Konsekwencja:** zmiana komórki lub centroidu molekuły może wymagać przesunięcia wszystkich części mimo niezmienionego site’u. Zmiana przezroczystości wymaga aktualizacji kolejności. Dodawanie zachowanych części do kolejnych struktur bez `remove()` utrzyma stare struktury przez `parents`, wraz z propagacją zmian i zużyciem pamięci.

   **Poprawka:** dopisać zależności globalne i regułę pełnego unieważnienia. Najprościej aktualizować istniejącą strukturę. Przy przenoszeniu odłączać części przez API. Rozszerzyć porównanie ze świeżą budową o zmianę źródła/komórki, etykiet, stylu globalnego, przezroczystości, start/koniec oraz undo/redo; sprawdzić liczbę rodziców i zwalnianie starych struktur.

9. **[WAZNE] Cache renderu i pickingu nie ma pełnego kontraktu unieważniania.**

   **Dowód:** `PLAN.md:525–528` wymienia kamerę, strukturę i ruch myszy. Kamera używa także światła i ustawień obrazu (`camera.py:238–256`). Geometria może zmieniać się w miejscu bez zmiany tożsamości struktury. Obecny cache otoczek w `Viewport._enter()` rozpoznaje zmianę wyłącznie po tożsamości bryły (`viewport.py:167–175`).

   **Konsekwencja:** zmiana promienia lub maski pod nieruchomym kursorem może pozostawić stary hover. Przesunięcie panelu pod kursorem zmienia współrzędne wyboru bez ruchu myszy. Modyfikacja bryły w miejscu może pozostawić starą otoczkę.

   **Poprawka:** określić rewizję narysowanych danych i zależności cache’y. Render unieważniać także po zmianie FBO, tła, światła, ustawień renderowania i danych updaterów; picking po zmianie geometrii, widoczności, projekcji i prostokąta obrazu. Cache obrysu uwzględnia model, komórkę i kotwice, nie tylko rekord obszaru.

10. **[WAZNE] Zmiana rozmiaru FBO nie wystarczy do poprawnego obrazu na całym panelu.**

    **Dowód:** `Camera.init_fbo()` tworzy nowe bufory MSAA i bufor wynikowy, nie zwalniając poprzednich (`camera.py:81–95`, `:108–121`). Projekcja używa stałych `FRAME_WIDTH/FRAME_HEIGHT` (`:246–250`); te same stałe występują w projekcji, pickingu i panowaniu studia (`viewport.py:128–160`, `:198–201`). Akceptacja F6c sprawdza tylko wypełnienie panelu i zrzut (`PLAN.md:559–560`).

    **Konsekwencja:** samo nowe FBO może rozciągnąć obraz i rozjechać wybór. Wielokrotne tworzenie buforów bez zwalniania zasobów zwiększy pamięć GPU. Porównanie pikselowe z filmem o innej rozdzielczości i proporcjach przestaje mieć dotychczasowe znaczenie.

    **Poprawka:** zaplanować razem zmianę projekcji, odwrotnego promienia, panowania i nakładek. Zwalniać stare FBO oraz załączniki, zachować MSAA i odtworzyć powiązania GL/viewport. Zdefiniować, czy ramka 16:9 zachowuje wysokość kadru, i testować jej zgodność z filmem przy odpowiadającej projekcji oraz wspólnej rozdzielczości porównania. Uwzględnić panel pionowy, minimalizację i zmianę DPI.

11. **[WAZNE] Walec jako jedyny test wyboru wiązania nie odpowiada obsługiwanym obrazom wiązań.**

    **Dowód:** `PLAN.md:532–534` przewiduje przecięcie walca. `_make_bond()` i `_piece()` obsługują również `Line`, kropki-sfery oraz przerwy wzoru (`gl/structure.py`, `pattern_segments()`, gałąź `shape == "line"`). Koniec periodyczny powstaje przez `model.bond_vector()`, a nie zwykłe odejmowanie pozycji site’ów.

    **Konsekwencja:** można wybrać pustą przerwę lub niewidoczne wiązanie. Promień walca nie odwzorowuje ekranowej szerokości `Line`; wiązanie periodyczne może być testowane w złym miejscu.

    **Poprawka:** określić wybór widocznych fragmentów albo świadomie przyjąć wybór całego logicznego wiązania. Dla linii używać tolerancji ekranowej, dla kropek sfer, dla walców ich fragmentów; uwzględnić przesunięcie obrazu periodycznego. Ustalić priorytet przy nakładaniu atomu, wiązania i obrysu obszaru. Dodać testy przerw wzoru, zasłaniania i kanonicznego klucza wiązania.

12. **[WAZNE] Centrowanie i gizmo nie mają kontraktu dla `fractional` ani obszaru zakotwiczonego.**

    **Dowód:** `PLAN.md:536–542` podaje średnią pozycji i edycję środka/kątów. `HideVolume` zabrania kotwicy w `fractional` oraz niezerowego środka przy kotwicy (`core/volumes.py:82–95`); obrót jest wykonywany w przestrzeni obszaru.

    **Konsekwencja:** wpisanie średniej w Å do `center` obszaru ułamkowego daje błędne położenie. Przesunięcie zakotwiczonego obszaru jest sprzeczne z aktualnym modelem. Dla skośnej komórki obrót euklidesowy gizma nie jest prostą zmianą kątów w przestrzeni ułamkowej.

    **Poprawka:** dla centrowania przeliczać Å na ułamki komórki i usuwać kotwicę. „Anchor” jawnie przełącza na Å i zeruje `center`. Określić zachowanie `start.center`. Najmniejszy zakres gizma: przesuwanie wyłączone przy kotwicy; dla `fractional` jawnie określone osie i przekształcenia albo ograniczony zakres. Testować skośną komórkę, obrót, anulowanie gestu i jedno undo.

13. **[WAZNE] Plan błędnie przypisuje kołu semantykę DS.**

    **Dowód:** `PLAN.md:538–539` przypisuje obu narzędziom zastępowanie/Shift dodaj/Ctrl odejmij. DS `ViewportRegionSelect.cpp:94–111` definiuje koło jako ciągły pędzel: domyślnie dodaje, **Shift odejmuje**. Prostokąt korzysta z osobnego `ResolveRegionSelectMode()` (`:361–367`).

    **Konsekwencja:** implementacja zgodna z planem będzie niezgodna z podanym wzorcem. Zastępowanie zaznaczenia w każdej klatce koła uniemożliwi malowanie zaznaczenia.

    **Poprawka:** rozdzielić kontrakty prostokąta i pędzla. Ustalić też zakres atomy/wiązania, wybór przez zasłaniające obiekty i przechwytywanie zdarzeń przez narzędzia oraz gizma. Akceptacja powinna obejmować ciągły pędzel, odejmowanie i brak jednoczesnego zoomu podczas zmiany promienia.

14. **[WAZNE] Akceptacja i kolejność nie zamykają całego zadeklarowanego zakresu.**

    **Dowód:** `PLAN.md:550–561` pomija m.in. koło, gizmo obszaru, etykiety długości, centrowanie bez kotwicy, Delete różnych rodzajów, style UI i oba tryby kolorów pierwiastków. Pomiar jest przed zmianą FBO, a kolejne funkcje zwiększą koszt nakładek. Całość ma jeden budżet około 10 h.

    **Konsekwencja:** można formalnie zakończyć F6c bez sprawdzenia części funkcji i z regresją wydajności po ostatnich zmianach UI.

    **Poprawka:** zamknąć kolejno: poprawny pomiar → optymalizacje → projekcja/FBO i ponowny pomiar → interakcje/UI → pomiar końcowy. Dopisać brakujące gesty i undo/redo do akceptacji. W pytest sprawdzać deterministycznie brak zbędnych przebudów/renderów i poprawność unieważniania; progi czasowe pozostawić osobnemu benchmarkowi na określonym sprzęcie.

15. **[DROBNE] D25 jest bramką dla pkt 9, ale sam zapis kadru nie narusza D5.**

    **Dowód:** `PLAN.md:547–548` proponuje zapis orientacji, środka i wysokości; `SPEC.md:23–24` rezerwuje źródło prawdy czasu dla `construct()`.

    **Konsekwencja:** bez D25 nie wiadomo, czy zapis dotyczy widoku całego panelu, czy ramki filmu, w jakich jednostkach zapisuje środek i co ma pierwszeństwo wobec ustawień sceny.

    **Poprawka:** przed pkt 9 przyjąć D25: opcjonalny, walidowany stan kadru filmowego, wartości domyślne dla starszego YAML, jawne zastosowanie przez scenę i test round-trip. Bez czasów ani klatek kluczowych — wtedy pozostaje zgodny z D5.

Nie otwierałem okien ani nie zmieniałem plików. Pytest zablokował brak zapisywalnego katalogu tymczasowego; próby geometrii wykonałem z cache’em dyskowym Manima zastąpionym w pamięci. Rzeczywiste czasy GPU i interakcje okienkowe pozostają niepotwierdzone.

### Co weszło do kodu i planu

Wszystkie przyjęte poza pkt 9 planu (kadr w configu, #15): odłożony, wymaga D25. Szczegóły
w `PLAN.md`, F6c, „Runda 12”. W skrócie:

- **#1–#5** `tools/studio_profile.py` przepisany: mediana i p95, prawdziwe przeciąganie
  widżetów z kontrolą wartości i jednego kroku undo, aktywne panele, wymagane dojście do
  końca, pierwsza i najdłuższa klatka, `--cprofile` bez oceny, `--big` (512 jonów) z własnym
  celem, `--size`. Test `judge()` (p95 przekroczone przy dobrej medianie → porażka).
- **#6** Billboard pomija zapis tylko przy niezmienionej rotacji, skali, środku i podobiektach.
- **#7** Szablony brył porównane z `Sphere`/`Line3D` (punkty, du/dv, trójkąty, niezależność
  kopii). Topologia `become` między rozdzielczościami — problem sprzed F6c, nie ruszany.
- **#8** Zależności globalne przejmowania; stara struktura oddaje części; test 10 edycji =
  budowa od zera (sprawdzony mutacją: bez maski w kluczu i bez przemalowania test pada).
- **#9** Klucze cache'y renderu, hovera i obrysów jak w PLAN.
- **#10** `SharedCamera.resize` zwalnia bufory; projekcja/wybór/przesuwanie z zasięgu kamery;
  test pikselowy: środek szerokiego i wysokiego obrazu = kadr filmu.
- **#11** Wybór wiązań przez kawałki (walec, kropka, linia); przerwy nie trafiają.
- **#12** Centrowanie (Å → ułamki, bez kotwicy), kotwica tylko w Å (zeruje środek
  i `start.center`), gizmo bez strzałek przy kotwicy. Gizmo obrotu nie powstało.
- **#13** Prostokąt i pędzel jak w DS.
- **#14** Kolejność i akceptacja rozszerzone; akceptacja w oknie: 48 kroków (POSCAR, XYZ).

Poza recenzją: akceptacja znalazła wyjątek we właściwościach zaznaczonego wiązania do wakancji
(koniec bez gatunku) — poprawione, wiązania do wakancji mają styl w tabeli `vacancy_bonds`.

## Runda 13 — codex, 2026-11-08: kod F6c

Recenzent: `codex exec -s read-only`. Zakres: commity 0589ba4 (wydajność, obraz na cały panel,
zaznaczanie wiązań i obszarów, narzędzia DS) i 1d586b4 (styl UI, układ okresowy). Odpowiedź
poniżej bez zmian.

1. **[WAZNE] Nieudana przebudowa zmienia poprzedni, nadal wyświetlany stan.**

   **Dowód:** `gl/structure.py:360` wywołuje `repaint(mob)` na części należącej jeszcze do starej struktury. Jeżeli budowa późniejszego atomu zawiedzie, `Viewport.show()` zachowuje starą strukturę, ale jej części są już przemalowane. Próba: zmiana koloru site’u 0, potem symulowany błąd budowy site’u 1 → kolor w starej strukturze zmieniony.

   **Konsekwencja:** obraz po błędzie nie odpowiada ostatniej poprawnej konfiguracji. Również jej `inputs` opisuje już niedokończoną przebudowę.

   **Poprawka:** odroczyć przemalowanie i przejęcie części do zakończenia wszystkich operacji mogących zawieść. Dodać regresję z błędem późniejszego buildera.

2. **[WAZNE] Picking linii wybiera wiązanie zasłonięte przez inne wiązanie.**

   **Dowód:** `studio/viewport.py:294` zwraca odległość do **środka odcinka**, natomiast `_enter()` zwraca parametr promienia. To różne miary. Błąd występuje również między samymi liniami: przednia od `(-100,0,1)` do `(1,0,1)`, tylna od `(-1,0,0)` do `(1,0,0)`, kamera patrząca od +Z, klik `(0,0)` → wynik wskazuje tylną linię `(2,3)`.

   **Konsekwencja:** kliknięcie widocznego wiązania może zaznaczyć i następnie ukryć inne. Mieszanie linii z walcami dodatkowo porównuje odległość w jednostkach sceny z bezwymiarowym parametrem.

   **Poprawka:** wyznaczać punkt odcinka odpowiadający kliknięciu i przeliczać jego głębokość na ten sam parametr promienia, którego używa `_enter()`.

3. **[WAZNE] Cache billboardu ignoruje zmianę jego punktów podczas animacji.**

   **Dowód:** `gl/structure.py:127–130` sprawdza orientację kamery, rozmiar i środek bryły oraz identyfikatory podobiektów. Nie sprawdza punktów obrysu ani etykiety. Próba z prawdziwym `Transform`: cel zachowuje bryłę, przesuwa obrys o `(0,2,0)`; po `finish()` i `update(0)` obrys nadal jest przesunięty o 2. Usunięcie `faced` przywraca prawidłową pozycję.

   **Konsekwencja:** wznowienie updatera po animacji nie gwarantuje ponownego ustawienia obrysu i etykiety względem atomu.

   **Poprawka:** uwzględnić zmianę danych billboardów w unieważnianiu cache albo jawnie unieważniać go po zmianie punktów i wznowieniu updatera. Zachować regresję przez `Transform`.

4. **[WAZNE] Otwarcie innego dokumentu zachowuje zaznaczone wiązania i obszar.**

   **Dowód:** `studio/app.py:164` zeruje tylko zaznaczenie atomów. Próba `Studio.open()` z podstawionym odczytem dokumentu zachowała `bond_selection={(0,1,(0,0,0))}` oraz nazwę starego obszaru. `frame():224–228` wykonuje Delete na tych wartościach.

   **Konsekwencja:** jeżeli nowy dokument zawiera taki sam klucz wiązania lub nazwę obszaru, Delete zmienia obiekt, którego użytkownik w nim nie zaznaczył. Przy brakujących ID pozostają nieskuteczne zaznaczenia i błędy operacji.

   **Poprawka:** przy otwieraniu dokumentu wyczyścić wszystkie zaznaczenia i stany przeciągania. Po undo lub zmianie modelu uzgadniać zaznaczenia z istniejącymi ID, kluczami i nazwami.

5. **[WAZNE] `validate()` przestaje wykrywać zmianę pliku źródłowego.**

   **Dowód:** `core/config.py:157–168` zapamiętuje strukturę, a `validate():185` korzysta z tego cache. Sprawdzenie SHA znajduje się w `Source.read()`. Próba: pierwsza walidacja odczytała źródło raz; po zastąpieniu odczytu błędem „source changed” następna walidacja przeszła bez odczytu.

   **Konsekwencja:** zmiana źródła po otwarciu dokumentu nie blokuje walidacji i zapisu. Powstaje YAML ze starym hashem, którego później nie można otworzyć względem zmienionego pliku.

   **Poprawka:** zachować cache materializacji, ale podczas walidacji przed zapisem osobno weryfikować hash źródła.

6. **[WAZNE] Warstwy stylu są mutowalne, mimo że memo zakłada ich niezmienność.**

   **Dowód:** `core/style.py:196–204` zapamiętuje wynik wyłącznie według kategorii i klucza. `StyleLayer` zawiera zwykłe słowniki. Próba: odczyt promienia C jako `0.5`, następnie `layer.species["C"] = Style(radius=1.0)` → `sheet.site()` nadal zwraca `0.5`, a `_walk()` już `1.0`.

   **Konsekwencja:** publiczne API zwraca nieaktualny styl. Nadpisania site’ów są odczytywane bez tego memo, więc różne części tej samej warstwy reagują niespójnie.

   **Poprawka:** usunąć memo albo rzeczywiście zamrozić kopie tabel przy tworzeniu arkusza. Samo `frozen=True` nie zamraża słowników.

7. **[WAZNE] Cache renderu pomija światło.**

   **Dowód:** klucz w `studio/viewport.py:152–159` nie zawiera `camera.light_source`, choć `Camera.refresh_uniforms()` używa jego położenia. Render standalone: po przesunięciu światła obraz zmienił **0 pikseli**; po wymuszeniu renderu zmienił **16 pikseli** przy rozdzielczości 160×90.

   **Konsekwencja:** `render()` i `image()` mogą zwracać obraz z poprzednim oświetleniem mimo aktualnego stanu kamery.

   **Poprawka:** dodać pozycję światła oraz pozostałe zmienne ustawienia obrazu kamery, w tym tło, do klucza unieważniającego render.

Weryfikacja: 9 istniejących testów wywołanych bezpośrednio przeszło; dodatkowe reprodukcje wykonano bez okien, z cache’em dyskowym Manima zastąpionym w pamięci.

Nie sprawdziłem interakcji w oknie ani pełnego profilu; pytest i ConvexHull blokował brak zapisywalnego katalogu tymczasowego. W dostępnym `REVIEW-LOG.md` nie ma rundy 12.

### Co weszło do kodu i planu

Wszystkie 7 przyjęte, każde z testem regresji w `tests/test_studio.py` (wszystkie siedem pada
na kodzie sprzed poprawek):

- **#1** Części przejęte ze starej struktury dostają nowe `inputs` i kolor dopiero po
  zbudowaniu całej nowej struktury; nieudana budowa zostawia pokazywaną strukturę bez zmian.
- **#2** Linia (wiązanie `shape: line`) zwraca parametr promienia najbliższego punktu odcinka
  — ta sama miara co wejście w otoczkę bryły.
- **#3** Billboard zapamiętuje też ramki obrysu i etykiety po własnym ustawieniu; przesunięte
  przez animację są ustawiane znowu.
- **#4** Otwarcie dokumentu czyści zaznaczenie wiązań, obszar, hover i przeciągnięcia; po
  undo/redo/edycji zaznaczenia tracą to, czego config już nie ma (`prune_selection`).
- **#5** `Source.check()` (SHA pliku) przed każdym zapisem, także gdy struktura jest w cache
  configu.
- **#6** `StyleSheet` przy tworzeniu kopiuje tabele warstw i odpowiada z tej kopii (memo po
  kategorii i kluczu jak przedtem): zmiana warstwy w miejscu po utworzeniu arkusza nie zmienia
  żadnej jego odpowiedzi — style pierwiastków i site'ów zostają spójne; nowy arkusz widzi
  zmianę. (Pierwsza wersja, z wyszukiwaniem w warstwach przy każdym wywołaniu, spowolniła
  przebudowę dużej sceny o ~20 ms — wykrył to profil.)
- **#7** Klucz renderu: także położenie światła i tło.

## Runda 14 — codex, 2026-11-08: plan F6d i D26

Recenzent: `codex exec -s read-only`. Zakres: nowa sekcja F6d w `PLAN.md` (nawigacja, osie
kryształu i lokalne jak w DS) i decyzja D26 w `SPEC.md`, przed kodem. Odpowiedź poniżej bez
zmian.

1. **[WAZNE] Strona kamery jest odwrotna niż w DS, także w kryterium akceptacji.**

   **Dowód:** `PLAN.md:660–661` i `:693–694` wymagają kamery po stronie +osi. DS `src/Renderer/RendererViewCamera.cpp:176` ustawia `forward = normalize(axis)`, a `:283–285` oblicza pozycję jako `target - forward * distance`. Dla +X kamera stoi więc na −X.

   **Konsekwencja:** implementacja wierna planowi pokaże kryształ z przeciwnej strony niż DS, a test utrwali tę rozbieżność.

   **Poprawka:** zmienić plan i test na ujemną stronę osi albo jawnie uzasadnić odstępstwo od D6. Testować osobno kierunek `target − camera_position` i znak położenia względem celu.

2. **[WAZNE] Lokalny kierunek „góry” oraz zachowanie po ukryciu osi nie odpowiadają aktualnemu DS.**

   **Dowód:** `PLAN.md:659–662` uzależnia lokalne 1/2/3 od widoczności i podaje ogólny „rzut z”. DS `src/Renderer/RendererLayer.cpp:1447–1454` używa lokalnych osi, gdy układ **istnieje**, również ukryty. Up hint to lokalne z dla widoków x/y oraz lokalne y dla widoku z. Toolbar DS zawiera starszy, sprzeczny tooltip; handler wykonujący polecenie nie sprawdza widoczności.

   **Konsekwencja:** H zmieni znaczenie skrótów. Dla pochylonego układu lokalnego można też uzyskać właściwy kierunek patrzenia, lecz błędny obrót obrazu.

   **Poprawka:** zapisać reguły handlera DS, rozróżniając globalne Z od lokalnego z. W akceptacji użyć układu obróconego względem wszystkich osi globalnych i powtórzyć 1/2/3 po H.

3. **[WAZNE] Wiele nazwanych układów nie ma zdefiniowanego układu aktywnego.**

   **Dowód:** `SPEC.md:157–166` wprowadza nazwane osie, a `PLAN.md:667` kolekcję „Axes”, ale `:659` mówi tylko o „ich x/y/z”. DS przechowuje jeden opcjonalny `defectFrame` i przy dodawaniu zastępuje poprzedni (`ViewportDefectFrame.cpp:400–401`).

   **Konsekwencja:** przy dwóch układach nie wiadomo, których używają 1/2/3, gdzie centruje kropka i który zostaje aktywny po usunięciu lub undo. Widoczność nie rozwiązuje tego wyboru.

   **Poprawka:** określić pojedynczy aktywny układ jako stan edytora, wskazywany nazwą, oraz reguły po dodaniu, usunięciu, otwarciu dokumentu i undo/redo. Sceny powinny pobierać układ jawnie po nazwie. Dodać test z dwoma układami.

4. **[WAZNE] Plan pomija routing skrótów między widokiem, panelami i aktywnymi kontrolkami.**

   **Dowód:** `studio/app.py:204–207` blokuje skróty tylko przez `want_text_input` i modal potwierdzenia; nie wymaga fokusu widoku. DS przypisuje te skróty do kontekstu `renderer.viewport.focused` w `keybindings.yaml:77–252`. F6d dodaje strzałki, cyfry, I, kropkę i `=/-`, nie definiując ich pierwszeństwa wobec ImGui.

   **Konsekwencja:** nawigacja klawiaturą po panelu lub edycja liczby może równocześnie obracać kamerę albo zmieniać zaznaczenie. Niedokładne sprawdzanie modyfikatorów może uruchamiać zwykłą i zmodyfikowaną akcję jednym naciśnięciem.

   **Poprawka:** określić fokus, blokowanie przez aktywny edytor/kontrolkę i popup oraz dokładne kombinacje modyfikatorów. Zwykły krok nie powinien korzystać z domyślnego autorepeat `is_key_pressed`; Alt ma osobny kontrakt powtarzania. Zmiana Q→T musi objąć handler, tooltipy i istniejącą akceptację Q/Esc (`PLAN.md:633`, `app.py:609`). W obecnym kodzie nie ma przesuwania obszaru strzałkami — F6c ma myszowe gizmo; nie ma więc takiego konfliktu do zachowania.

5. **[WAZNE] Obrót względem kamery wymaga zmiany wspólnej nawigacji, czego akceptacja nie zabezpiecza.**

   **Dowód:** `viewport.py:330–333` zmienia theta/phi. Korzystają z tego mysz i gizmo (`app.py:684`). Próba bez okna na manimgl 1.7.2, po `reorient(-30, 70, 40)`: poziomy obrót o 1° nastąpił wokół globalnego −Z; wartość bezwzględna iloczynu z pionową osią ekranu wyniosła **0,719846**, zamiast 1. Przejście przez biegun zatrzymało phi na 0°. DS `RendererViewCamera.cpp:209–223` obraca względem aktualnych up/right.

   **Konsekwencja:** dodanie poprawnych przycisków może pozostawić inną semantykę myszy i gizma. Test startujący od prostego ustawienia kamery tego nie wykryje.

   **Poprawka:** wskazać wspólną operację obrotu dla klawiatury, paska, myszy i gizma. Akceptacja 2 powinna sprawdzać pełną orientację po rollu, znaki czterech kierunków, przejście przez biegun oraz zachowanie środka i odległości. Dla dokładności 1e−6 nie można bez zmian przenieść ograniczenia pitch DS do około ±89,91°.

6. **[WAZNE] „Krótkie przejście” nie definiuje zachowania przy kolejnych poleceniach, a zoom błędnie przypisano DS.**

   **Dowód:** `PLAN.md:655–657` deklaruje przejście dla każdej zmiany. DS `RendererLayer.cpp:1632–1634` przy zoomie przerywa przejście i zmienia kamerę bezpośrednio. Domyślny krok zoomu wynika z `percentStep = 10` (`RendererWindowState.hpp:538`), którego F6d nie podaje. Kryteria 1–2 sprawdzają tylko końcowe ustawienia.

   **Konsekwencja:** można zaliczyć skokową implementację albo uzyskać gubienie kroków i ruch po puszczeniu klawisza. „Ciągle” może oznaczać różne prędkości zależne od FPS lub autorepeat.

   **Poprawka:** określić czas/interpolację, sposób obsługi polecenia podczas przejścia, zatrzymanie po utracie fokusu oraz przerwanie przez mysz/reset. Ustalić krok i semantykę zoomu. Testować zegarem kontrolowanym stan pośredni i końcowy, serię naciśnięć oraz puszczenie Alt; odstępstwa od DS nazwać wprost.

7. **[WAZNE] D26 nie zamyka kontraktu walidacji ani trwałości danych.**

   **Dowód:** `SPEC.md:157–160` wymaga ortonormalnej, prawoskrętnej trójki, ale nie podaje tolerancji ani reguły odrzucania/naprawiania danych. `PLAN.md:700–703` testuje konstruktor i round-trip, nie niepoprawny YAML ani bezpośrednie utworzenie obiektu w Pythonie.

   **Konsekwencja:** odczyt YAML, konstruktor i panel mogą inaczej traktować tę samą orientację. Sam poprawny round-trip nie wykryje przyjmowania NaN, odbicia, duplikatów nazw lub zależności od atomów.

   **Poprawka:** określić trzy skończone składowe każdego wektora, niepustą unikalną nazwę, bezwymiarowe kierunki oraz jawne tolerancje ortonormalności i prawoskrętności, np. kontrolę `R Rᵀ ≈ I` z `rtol=0`. Zapisywać jedną reprezentację orientacji; Euler pozostaje reprezentacją panelu. Dodać testy błędnego YAML/Pythona, starego YAML bez `axes`, wielu układów oraz zachowania początku i orientacji po superkomórce, wakancji i zmianie klatki źródła. D26 powinno jawnie potwierdzić brak automatycznego powielania/przeliczania tych pozycji.

8. **[WAZNE] „Zdegenerowane wejście daje błąd” jest sprzeczne z portowanym `MakeDefectFrame`.**

   **Dowód:** `PLAN.md:701–702` i `SPEC.md:161–162` przewidują fallback tylko bez celu x. DS `DefectModel.cpp:65` odrzuca odległość celu z poniżej `1e−4`, ale `:73–79` stosuje fallback także dla podanego celu x, którego rzut ma długość poniżej `1e−3`.

   **Konsekwencja:** x wskazujący początek lub kierunek równoległy do z ma według DS dać poprawny układ, a według literalnego kryterium — błąd.

   **Poprawka:** rozdzielić degenerację z od degeneracji rzutu x. Zapisać progi, odejmowanie początku od obu celów, normalizację oraz rozstrzyganie remisu przy wyborze osi globalnej. Testować osobno oba przypadki i jawnie podany równoległy cel x.

9. **[WAZNE] Operacje „z zaznaczenia” nie definiują swoich danych wejściowych.**

   **Dowód:** `PLAN.md:665`, `:671` pozostawia „tutaj”, wybór wakancji i kolejność atomów bez definicji. DS używa centroidu zaznaczonych atomów i najbliższej mu wakancji (`ViewportDefectFrame.cpp:398–415`, `SceneOrbitalAim.cpp:84–107`). Obecne studio przechowuje zaznaczenie atomów jako **set** (`app.py:55`), więc nie zachowuje kolejności „atom 1 → atom 2”.

   **Konsekwencja:** osie mogą dostać przeciwny zwrot lub początek przy innym defekcie. Puste zaznaczenie, same wakancje lub wiązanie nie mają określonego wyniku.

   **Poprawka:** określić centroid i dopuszczalne typy zaznaczenia, wybór najbliższej wakancji wraz z remisem oraz kolejność dwóch atomów. Zdefiniować pozycję „tutaj” dla Shift+A — studio nie ma opisanego kursora 3D. Przy pustych lub zdegenerowanych danych polecenie powinno być wyłączone albo zgłaszać błąd bez zmiany dokumentu.

10. **[WAZNE] Fallback dla molekuły nie obejmuje poprawnych struktur z niepełną komórką.**

    **Dowód:** `PLAN.md:660–662` wymaga `L⁻¹` i opisuje tylko brak komórki. Rdzeń zachowuje dowolną niezerową komórkę ASE (`core/structure.py:149–152`). Próba utworzenia struktury z komórką `diag(1,1,0)` zakończyła się poprawnie; jej odwrócenie dało `LinAlgError`. „z = c, x ku a” również nie działa przy zerowym c.

    **Konsekwencja:** poprawny slab lub łańcuch może wywołać wyjątek przy przycisku osi. Cichy fallback do XYZ mógłby pokazywać jako a* kierunek niemający związku z siecią.

    **Poprawka:** rozdzielić brak komórki, zerowy wektor i brak pełnego rzędu. Określić wyłączanie niedostępnych kierunków albo jawny fallback; dla „osi kryształu” podać normalizację c i rzut a. Akceptację rozszerzyć o molekułę, komórkę bez c oraz skośną komórkę pełnego rzędu.

11. **[WAZNE] „Alt+H pokazuje wszystko” nie ma kompletnej semantyki wiązań, masek i zaznaczenia.**

    **Dowód:** `PLAN.md:679–681` nie definiuje zakresu „wszystko”. Obecne Alt+H wykonuje wyłącznie `set_visible` dla site’ów (`app.py:218–219`). `document.py:194–197` przy ukrywaniu usuwa ręczne wiązanie z `manual`. Próba: H ręcznego wiązania, następnie obecne Alt+H — wpis pozostał w `hidden`; dodatkowe `show_bonds()` usunęło `hidden`, ale nie odtworzyło `manual`. D24 (`SPEC.md:146–148`) zabrania zdejmowania masek przez „pokaż wszystko”. DS odwraca zaznaczenie tylko wśród widocznych obiektów (`Scene/ViewModifier.cpp:29–38`).

    **Konsekwencja:** H→Alt+H może utracić ręczne wiązanie. I/Ctrl+A mogą obejmować ukryte i zamaskowane site’y. Nie wiadomo też, czy pojedyncze H ma jeden krok undo przy mieszanym zaznaczeniu.

    **Poprawka:** zagwarantować odwracalność H→Alt+H również dla ręcznych wiązań, zachować maski D24 i określić zbiór dla I/Ctrl+A. Ustalić H/Delete dla wybranego układu oraz mieszanej selekcji i rozdział historii dokumentu od widoczności nakładek. Dodać regresje wszystkich tych przypadków.

12. **[WAZNE] Obecny profiler nie wystarcza do kryterium „bez regresji” F6d.**

    **Dowód:** `PLAN.md:709` wskazuje istniejący profil. Jego faza obrotu (`tools/studio_profile.py:132–142`) przeciąga mysz; nie uruchamia przejść klawiaturowych ani nowych nakładek. Cache renderu (`viewport.py:152–162`) obserwuje orientację i punkty kamery. Ponadto zapisany wynik F6c dla dużej sceny ma p95 skali wiązań **118 ms** przy celu **67 ms** (`PLAN.md:606–611`).

    **Konsekwencja:** profiler może przejść, choć animowana kamera nie aktualizuje obrazu, albo nie wykryć kosztu osi/komórki. „Bez regresji” nie rozstrzyga też, jak oceniać już przekroczony próg.

    **Poprawka:** dodać fazy przejścia, przytrzymania Alt i ruchu z włączonymi osiami, komórką oraz długościami, dla obu rozmiarów sceny. W testach sprawdzać aktualizację obrazu podczas przejścia, brak kolejnych renderów po zakończeniu i brak renderu struktury po samym przełączeniu nakładki ImGui. Nakładki powinny korzystać z projekcji i przycięcia F6c; picking musi określić pierwszeństwo osi względem obszaru i atomu. Zapisać punkt odniesienia i dopuszczalną regresję względem znanego przekroczenia.

13. **[WAZNE] Akceptacja PNG sprawdza istnienie pliku, ale nie obiecaną zawartość.**

    **Dowód:** `PLAN.md:686` obiecuje obraz w rozdzielczości filmu, a `:708` tylko powstanie pliku. `Viewport.image(size)` (`viewport.py:173–187`) odczytuje FBO Manima, podczas gdy osie, komórka, ramka i długości mają być nakładkami ImGui.

    **Konsekwencja:** test zaliczy PNG o złym rozmiarze, pusty obraz lub eksport bez widocznych nakładek. Nie wiadomo, czy F12 zapisuje kadr filmu, czy cały panel, ani jak zachowuje się podczas przejścia kamery.

    **Poprawka:** określić kadr, obecność każdej nakładki, moment pobrania obrazu i regułę nazwy/ścieżki pliku. Test powinien odczytać PNG, sprawdzić wymiary i zawartość oraz potwierdzić zachowanie kamery i FBO po eksporcie z szerokiego i pionowego panelu.

Nie zmieniałem plików ani nie uruchamiałem okien. Wykonałem próby bez okna na manimgl 1.7.2; pełny profil GPU i interakcje ImGui pozostają niesprawdzone.

### Co weszło do kodu i planu

Przyjęte wszystkie poza częścią #11. Plan F6d przepisany (sekcja „Runda 14”), kod napisany
już według poprawionego planu, a testy w `tests/test_studio.py` sprawdzają każdy punkt:

- **#1** Kamera patrzy wzdłuż osi (stoi po stronie −osi), jak `SetAlignToAxis` w DS.
  Test: kierunek patrzenia = +oś dla czterech osi, także równoległej do z.
- **#2** 1/2/3 biorą osie lokalne, gdy istnieją (także ukryte); góra = lokalne z dla x, y
  i lokalne y dla z, jak w handlerze DS. Test z ukrytymi osiami.
- **#3** Aktywne osie: zaznaczone, a bez zaznaczenia pierwsze; po undo zaznaczenie znika.
  Test z dwiema osiami. Sceny biorą osie po nazwie (D26).
- **#4** Skróty widoku tylko przy fokusie albo kursorze nad widokiem, bez aktywnego widżetu
  i popupu. Modyfikatory muszą się zgadzać dokładnie, krok działa bez autopowtarzania, Alt
  ciągle. Q→T także w akceptacji (strzałek na obszarze nie było, potwierdzone).
- **#5** Jeden obrót względem osi ekranu (`viewport.turn`) dla klawiszy, paska, myszy
  i gizma, bez limitu pitch DS. Test: kamera startowa z rolką, 4 kierunki i rolka w obie
  strony, oś obrotu, kąt, znaki, przejście przez biegun, środek.
- **#6** Przejście trwa 0,2 s. Kolejne polecenie liczy się od celu, mysz zatrzymuje
  przejście w miejscu, zoom działa od razu (DS), krok zoomu = krok kółka. Test na zegarze:
  stan w połowie, łańcuch, klatki rysowane tylko w trakcie, mysz, zoom. Okno nie usypia się
  w trakcie przejścia, potem wraca ustawienie runnera.
- **#7** D26: tolerancja 1e-6, odrzucanie (nazwa, skończoność, ortonormalność,
  prawoskrętność, klucze); trójka w YAML; osie nie zmieniają się z superkomórką ani edycją.
  Testy: 6 przypadków błędnego YAML, brak sekcji bez osi, duplikaty, superkomórka i wakancja.
- **#8** `make_axes`: osobno degeneracja z (< 1e-4, błąd) i rzutu x (< 1e-3, oś globalna,
  remis x); test z celem x na osi z.
- **#9** Add:
  - środek zaznaczenia (bez kursora 3D);
  - wakancja najbliższa środkowi (remis: pierwsza);
  - dwa site'y w kolejności klikania (`Studio.order`);
  - niepoprawne wejście daje komunikat bez zmiany dokumentu.
- **#10** Molekuła: x/y/z. Slab: brak c i brak sieci odwrotnej (przyciski wyłączone,
  klawisz daje komunikat); „osie kryształu” bez a lub c dają błąd. Test na slabie.
- **#11** H na mieszanym zaznaczeniu to jeden krok undo; Alt+H nie zdejmuje masek; I
  i Ctrl+A działają wśród rysowanych site'ów (jak „widoczne” w DS).
  **Odrzucona część:** ręczne wiązanie ukryte przez H wraca tylko przez undo albo „Show
  bonds between”, tak jak po Delete. Rozdzielenie „usuń” i „ukryj” dla wiązań wymagałoby
  nowego pola w configu, a prośba tego nie dotyczy.
- **#12** Profil ma fazy „keys” (przejścia, Alt trzymany) i „overlays” (komórka, osie,
  długości). Punktem odniesienia dużej sceny jest wynik F6c. Test sprawdza, że przejście
  rysuje klatki i przestaje po końcu. Nakładki korzystają z projekcji F6c, a wybór osi
  wygrywa z obszarem i atomem.
- **#13** PNG to obraz manimgl 1920×1080 bez nakładek, zapisany po zakończeniu przejścia,
  pod nazwą `<config>-view-<n>.png`, bez nadpisywania. Test: wymiary, treść, brak
  nadpisania, kamera bez zmian.

## Runda 15 — codex, 2026-11-08: kod F6d

Recenzent: `codex exec -s read-only`. Zakres: commit becd4e7 (nawigacja DS, osie kryształu
i lokalne, skróty, pasek, PNG; testy, akceptacja, profil). Odpowiedź poniżej bez zmian.

Numery linii odnoszą się do **becd4e7**, bez późniejszych zmian w katalogu roboczym.

1. **[KRYTYCZNE] Profiler może skasować istniejący config.**

   **Dowód:** `tools/studio_profile.py:65–66,244–248` zapisuje pod przewidywalną nazwą `<stem>-big.yaml`, a następnie bezwarunkowo ją usuwa. Próba z zamockowanym startem runnera potwierdziła sekwencję `save → wyjątek → unlink`.
   
   **Konsekwencja:** istniejący plik użytkownika zostaje nadpisany i usunięty, również po nieudanym uruchomieniu okna. Samo nadpisywanie istniało wcześniej; commit dodaje usuwanie.
   
   **Poprawka:** tworzyć plik tymczasowy o unikalnej nazwie obok źródła i usuwać wyłącznie ten utworzony przez daną próbę.

2. **[WAZNE] Q/E obracają w przeciwną stronę niż DS; test tego nie wykrywa.**

   **Dowód:** `studio/app.py:315–320` przekazuje dla Q dodatni kąt, a `studio/viewport.py:467–470` obraca wokół `out`. DS przekazuje dla Q dodatni kąt (`RendererLayer.cpp:1539–1541`), lecz obraca wokół `forward = -out` (`RendererViewCamera.cpp:327–338`). Dla 10° otrzymałem górę ekranu `(-0.173648,0.984808,0)` zamiast `(0.173648,0.984808,0)`. Odwrócenie wyłącznie znaku rolki nadal przechodzi `test_steps_turn_about_the_screen_axes`.
   
   **Konsekwencja:** Q/E, Alt+Q/E i przyciski rolki mają odwrotną semantykę względem wzorca.
   
   **Poprawka:** uzgodnić znak wspólnej operacji rolki z DS. Testować pełną oczekiwaną macierz dla obu znaków, również po wcześniejszym obrocie kamery.

3. **[WAZNE] Celowanie osi w zaznaczenie jest niedostępne z interfejsu.**

   **Dowód:** `studio/app.py:1193–1206` wywołuje `axes_editor` tylko bez zaznaczonych site’ów. Wtedy `:1281–1288` wyłącza oba przyciski celowania. Próba wywołania panelu potwierdziła: puste zaznaczenie pokazuje wyłączony edytor; `{1}` całkowicie go pomija.
   
   **Konsekwencja:** „z toward selection” i „x toward selection” nie dają się użyć. Dodanie site’ów przez Ctrl/Shift nie pomaga.
   
   **Poprawka:** udostępnić edytor aktywnych osi także przy zaznaczeniu site’ów. Dodać test rzeczywistej ścieżki panelu i wykonania celowania.

4. **[WAZNE] Blokada fokusu i popupów obejmuje tylko część skrótów.**

   **Dowód:** `studio/app.py:235–263` obsługuje Ctrl+A, H, Delete, I, Shift+A i narzędzia przed sprawdzeniem `view_focused`/`view_free`. Próby potwierdziły H przy braku fokusu, Shift+A przy zablokowanym widoku, Shift+I odwracające zaznaczenie oraz Alt+Shift+H pokazujące wszystko. Alt+Delete wykonuje usuwanie; Shift+Esc zostaje przechwycony przez wcześniejszą gałąź modyfikatorów.
   
   **Konsekwencja:** operacje dokumentu i zaznaczenia uruchamiają się podczas pracy w innych panelach lub popupach. Dokładne kombinacje z planu nie są egzekwowane.
   
   **Poprawka:** objąć skróty widoku wspólną bramką i jawnie sprawdzać komplet modyfikatorów. Routing wykonywać na aktualnym stanie widoku, zamiast polegać wyłącznie na `view_focused` zapisanym poprzednią klatkę (`:514–516`).

5. **[WAZNE] Dodawanie osi pomija najbliższą wakancję, jeżeli jest zaznaczona.**

   **Dowód:** `studio/document.py:383–387` filtruje wakancje przez `s.id not in ids`. Na `water.xyz`, po utworzeniu wakancji 0, zaznaczenie `[0,1]` daje „the structure has no vacancy”, mimo poprawnego, niezerowego kierunku. Przy dodatkowej wakancji 2 wybiera ją w odległości **1.183 Å**, pomijając wakancję 0 odległą o **0.484 Å**.
   
   **Konsekwencja:** polecenie odmawia działania albo zapisuje początek na niewłaściwej wakancji.
   
   **Poprawka:** wybierać spośród wszystkich wakancji zgodnie z planem. Zbieżność początku i celu pozostawić walidacji `make_axes`. Dodać przypadek mieszanego zaznaczenia oraz remis.

6. **[WAZNE] Walidacja nie dotrzymuje kontraktu D26.**

   **Dowód:** `core/axes.py:46` pozostawia domyślne `rtol` w `np.allclose`. `LocalAxes("a", x=(1.000003,0,0))` zostaje przyjęte przy błędzie `R·Rᵀ−I ≈ 6.000009e-6`, przekraczającym ustalone `1e-6`. Ponadto `:127` zamienia YAML-owe `null`, `false` i liczby na nazwy `"None"`, `"False"` i `"42"`, choć konstruktor odrzuca te same wartości.
   
   **Konsekwencja:** biblioteka przyjmuje niepoprawne układy, a YAML i Python mają różne zasady walidacji.
   
   **Poprawka:** ustawić `rtol=0` i przekazywać nazwę bez `str()`. Dodać test granicy tolerancji oraz nazw o niewłaściwym typie.

7. **[WAZNE] Ciągły obrót nie utrzymuje aktywnego renderowania.**

   **Dowód:** `studio/app.py:304–306,316–318` wykonuje ciągły obrót bez przejścia, więc `view.moving` pozostaje `False`. Do `keep_awake` trafia wyłącznie ta flaga (`:519`). Próba Alt+Right pozostawiła `enable_idling=True`. Profiler wyłącza idling globalnie (`tools/studio_profile.py:70`), więc tego przypadku nie bada.
   
   **Konsekwencja:** przy trzymanym klawiszu bez kolejnych zdarzeń wejściowych runner może przejść do idle; obrót zwalnia i przestaje być płynny.
   
   **Poprawka:** uwzględnić trzymany skrót ciągłego ruchu w warunku podtrzymania renderowania. Sprawdzić przywrócenie ustawienia po puszczeniu klawisza i utracie fokusu, z idlingiem włączonym.

8. **[WAZNE] Test eksportu przepuszcza usunięcie `settle()` i pomija ścieżkę `SharedCamera.resize`.**

   **Dowód:** `tests/test_studio.py:969–980` eksportuje po `home()`, bez aktywnego przejścia, używa zwykłej `Camera` i sprawdza tylko orientację. Acceptance również czeka na zakończenie ruchu przed F12 (`tools/studio_acceptance.py:444–448`), a potem akceptuje dowolny istniejący PNG o właściwym rozmiarze.
   
   **Konsekwencja:** regresje kończenia przejścia, przywracania FBO, środka lub skali kamery mogą przejść oba sprawdzenia.
   
   **Poprawka:** eksportować w połowie przejścia z kamery o innym rozmiarze niż film. Sprawdzać cel przejścia, pełny stan kamery, przywrócony rozmiar FBO oraz dokładnie jeden nowy plik w folderze configu innym niż folder źródła.

9. **[DROBNE] Edycja jednej współrzędnej początku zmienia pozostałe.**

   **Dowód:** `studio/app.py:1265–1270` zaokrągla wszystkie trzy wartości przez `round(x,4)`. Dla początku `(0.123456789,1.234567891,2.345678912)` zmiana wyłącznie x zmienia również y o `3.2109e-5 Å` i z o `2.1088e-5 Å`.
   
   **Konsekwencja:** panel zapisuje niezamówioną zmianę położenia, także dla początku wyznaczonego dokładnie z pozycji site’u.
   
   **Poprawka:** zachowywać oryginalne wartości nieedytowanych składowych; formatowanie ograniczyć do wyświetlania.

10. **[DROBNE] Narysowane ujemne półosie nie są wybieralne.**

    **Dowód:** `studio/app.py:609–611` sprawdza tylko odcinki do punktów 1–3, podczas gdy `draw_axes` rysuje też punkty 4–6. Próba kliknięcia w środek ujemnej półosi x zwróciła site znajdujący się pod nią.
    
    **Konsekwencja:** kliknięcie widocznej osi może zaznaczyć atom lub obszar, wbrew ustalonemu pierwszeństwu osi.
    
    **Poprawka:** uwzględnić wszystkie sześć odcinków w `hit_at`.

11. **[DROBNE] Oczekiwanie acceptance zależy od szybkości maszyny.**

    **Dowód:** `tools/studio_acceptance.py:368–372` czeka maksymalnie 120 klatek, podczas gdy przejście trwa 0,2 sekundy zegara rzeczywistego. Przy kontrolowanym kroku 1 ms po 120 klatkach przejście nadal trwało; helper kończy oczekiwanie bez zgłoszenia przekroczenia limitu.
    
    **Konsekwencja:** szybsza maszyna może oblać poprawną implementację.
    
    **Poprawka:** czekać na warunek z limitem czasu rzeczywistego i jawnie zgłaszać jego przekroczenie.

12. **[DROBNE] Profiler usuwa niewłaściwe osie, gdy config już je zawiera.**

    **Dowód:** `tools/studio_profile.py:155,168` dodaje układ z automatyczną nazwą, ale usuwa zawsze `"axes"`. Przy istniejącym `"axes"` nowy układ otrzyma nazwę `"axes 2"`.
    
    **Konsekwencja:** dalsze fazy mierzą zmienioną scenę: oryginalny układ znika, a pomiarowy pozostaje.
    
    **Poprawka:** zapamiętać nazwę rzeczywiście dodanego układu i usunąć właśnie jego.

Uruchomiłem 3 testy pytest oraz próby bez okna obejmujące geometrię, mutacje znaków, Slerp, cache przejścia, YAML i eksport przez kamerę z mechanizmem `SharedCamera.resize`. Cache dyskowy ManimGL zastąpiłem w tych procesach pamięciowym.

Nie uruchamiałem okien, acceptance ani profilu GPU; pełny pytest blokuje brak możliwości zapisu plików tymczasowych. Nie zmieniałem plików projektu.

### Co weszło do kodu i planu

Wszystkie 12 przyjęte. Testy regresji są w `tests/test_studio.py` (#2, #5, #6, #8, #9, #10
padają na kodzie sprzed poprawek), a akceptacja w oknie przeszła na POSCAR (72 kroki) i XYZ
(67):

- **#1** Profil `--big` zapisuje config do własnego pliku tymczasowego obok źródła
  (`mkstemp`) i usuwa tylko ten plik. Nazwa użytkownika `*-big.yaml` nie jest już używana.
- **#2** Rolka jak w DS: dodatni kąt wokół kierunku patrzenia (−out). Test sprawdza pełny
  kierunek góry ekranu w obie strony.
- **#3** Edytor osi jest widoczny także przy zaznaczonych site'ach (najpierw osie, potem
  site'y), więc „z/x toward selection” działa. Akceptacja: osie i jeden site, klik, z
  wskazuje site.
- **#4** Skróty sceny (Ctrl+A, H, Alt+H, Delete, I, Shift+A, T/B/C, Esc) i widoku działają
  tylko w ramce widoku albo outlinera, które mają fokus w tej klatce, bez aktywnego widżetu
  i popupu, z dokładnie wymaganymi modyfikatorami (`_only`). Globalne zostają tylko
  Ctrl+Z/Y/S i F12.
- **#5** Osie „wakancja → zaznaczenie” wybierają spośród wszystkich wakancji, także
  zaznaczonych; sama wakancja daje błąd `make_axes`. Test na wodzie z dwiema wakancjami.
- **#6** Tolerancja D26 bez `rtol` (‖R·Rᵀ − I‖max ≤ 1e-6); nazwa z YAML przekazywana bez
  `str()`, więc `null`, `false` i liczby są odrzucane jak w konstruktorze.
- **#7** Trzymany Alt + strzałka albo Q/E przy fokusie widoku wyłącza usypianie (jak
  przejście); po puszczeniu wraca ustawienie runnera.
- **#8** Test eksportu: F12 w połowie przejścia (cel osiągnięty), kamera z `resize` (FBO
  w rozmiarze filmu, potem z powrotem), środek i wysokość bez zmian, dokładnie jeden plik
  w folderze configu innym niż folder źródła.
- **#9** Przeciągnięcie trzech pól zmienia tylko pola ruszone (`_edited`); pozostałe zostają
  dokładnie, bez kopii float32 z ImGui.
- **#10** Wybór obejmuje też ujemne półosie; test z kliknięciem w środek −x.
- **#11** Akceptacja czeka na koniec przejścia według zegara (3 s) i zgłasza przekroczenie.
- **#12** Profil usuwa osie, które sam dodał (zapamiętana nazwa).

## Runda 16 — codex, 2026-11-08: kod F2a

Recenzent: `codex exec -s read-only`. Zakres: 391d50f, 3c8c82d, 880839d, 61723f8
(`quantum_chem`, mesher, B2, orbitale w `gl.Structure` i w studiu). Odpowiedź poniżej bez
zmian.

Stan odniesienia: `61723f8`. Weryfikacja bez okien: **98 testów przeszło**, 4 wyłączono z powodu plików tymczasowych. Pomiar pełnej klatki odtworzony bez zapisu raportu: mediana **848 ms**, p95 **909 ms**; obejmuje etapy wymagane przez PLAN #8.

1. **[WAŻNE] Niescalone składniki AO powodują fałszywe normy.**

   **Dowód:** [quantum_chem.py:289](D:/Programming/Python/manim/manim-ssp/src/physics_manim/core/quantum_chem.py:289), `:335–364`. Dla `Orbital(((s, 1e8), (s, -99999999)))`, równoważnego pojedynczemu 2s, `overlap(o, o)` zwraca **0**, a całka na siatce **1.00034**. Odwrotnie: dokładnie zerowa kombinacja węglowych `h(+x) + h(−x) + 2s` zostaje zaakceptowana; numeryczna norma `5.55e-16` daje współczynniki około **4.24e7**.

   **Konsekwencja:** poprawny orbital może zostać uznany za zerowy, a funkcja zerowa przejść normalizację. Obecny test kasowania dwóch identycznych rekordów nie wykrywa drugiego przypadku.

   **Poprawka:** scalać współczynniki identycznych `AtomicOrbital` przed overlapem i normalizacją; odrzucać normę nierozróżnialną numerycznie od zera względem skali obliczenia. Dodać obie reprodukcje.

2. **[WAŻNE] Animacje strukturalne pozostawiają nieaktualne orbitale.**

   **Dowód:** [structure.py:650](D:/Programming/Python/manim/manim-ssp/src/physics_manim/gl/structure.py:650). `replace_model/commit` obsługują wyłącznie atomy i wiązania. Po utworzeniu orbitalu przez `Structure.from_config` i podstawieniu C→N model zawiera N, lecz orbital 2s zachowuje **Z_eff=3.217**, zamiast **3.847**. Tą ścieżką działa `Substitute`.

   **Konsekwencja:** animacja pokazuje orbital innego pierwiastka. Zmiana pozycji site’u lub komórki pozostawia również stare centra i kierunki zależne od `Towards`.

   **Poprawka:** zachować definicje powiązanych orbitali i uwzględnić ich przeliczenie w zmianie modelu oraz `commit`, wraz z zależnymi kombinacjami.

3. **[WAŻNE] `nearest_shift` wybiera niewłaściwy obraz w komórce skośnej.**

   **Dowód:** [document.py:460](D:/Programming/Python/manim/manim-ssp/src/physics_manim/studio/document.py:460). Dla `a=(2,0,0)`, `b=(1,√3,0)` i przesunięcia `0.49a+0.49b` funkcja zwraca `(0,0,0)`: odległość **1.69741 Å**. Obraz `(-1,0,0)` leży **1.00060 Å** od centrum.

   **Konsekwencja:** hybryda dodana w Studio wskazuje na niewłaściwy obraz periodyczny. Zaokrąglanie niezależnych współrzędnych ułamkowych nie minimalizuje odległości kartezjańskiej.

   **Poprawka:** użyć istniejącego `ase.geometry.find_mic`, z uwzględnieniem PBC, i wyznaczyć całkowity `shift` z różnicy wektorów. Dodać test komórki skośnej.

4. **[WAŻNE] Stałe pudełko ucina dozwolone orbitale.**

   **Dowód:** [structure.py:517](D:/Programming/Python/manim/manim-ssp/src/physics_manim/gl/structure.py:517). Margines zawsze wynosi 3 Å. Dla 2pₓ z jawnym `Z_eff=1` i izowartością `0.005`, dostępną w panelu, `ψ(3,0,0)=0.08628`. Każdy płat ma **424 otwarte krawędzie** na granicy pudełka.

   **Konsekwencja:** znaczna część płata znika. Mesher zgodnie ze swoim kontraktem pozostawia powierzchnię otwartą, ale `Structure` nie zapewnia odpowiedniego zakresu próbkowania.

   **Poprawka:** dobierać zakres do orbitalu i izowartości; rozszerzać go, dopóki pole na wszystkich ścianach nie spadnie poniżej poziomu z zapasem.

5. **[WAŻNE] `Transform` zachowuje stare indeksy mesha.**

   **Dowód:** [orbitals.py:19](D:/Programming/Python/manim/manim-ssp/src/physics_manim/gl/orbitals.py:19). Adapter dziedziczy interpolację danych `Mobject`, która nie przenosi `triangle_indices`. Reprodukcja: transformacja trójkąta w kwadrat z dwóch trójkątów kończy się czterema poprawnymi punktami, ale indeksami **`[0,1,2]`**, zamiast **`[0,1,2,0,2,3]`**.

   **Konsekwencja:** po zakończeniu standardowej animacji brakuje połowy powierzchni.

   **Poprawka:** obsłużyć topologię przy wyrównywaniu i interpolacji meshy. Jeśli dana zmiana topologii nie jest obsługiwana, zgłaszać jawny błąd przed animacją.

6. **[WAŻNE] Częściowe odsłanianie powierzchni kończy się wyjątkiem.**

   **Dowód:** [orbitals.py:34](D:/Programming/Python/manim/manim-ssp/src/physics_manim/gl/orbitals.py:34). Przy `resolution=(0,0)` odziedziczone `Surface.pointwise_become_partial` próbuje przekształcić punkty do siatki UV. Dla pojedynczego trójkąta wywołanie z przedziałem `[0,0.5]` daje **`ValueError: cannot reshape array of size 9 into shape (0,0,3)`**. Z tej metody korzysta `ShowCreation`.

   **Konsekwencja:** standardowe animacje odsłaniania `MeshSurface`, również wewnątrz `OrbitalSurface`, przerywają scenę.

   **Poprawka:** nadpisać operacje wymagające UV i zdefiniować odsłanianie według trójkątów albo jawnie odrzucać tę animację z informacją o obsługiwanej alternatywie.

7. **[WAŻNE] Orbitale w `Structure` pomijają sortowanie zastosowane w B2.**

   **Dowód:** [structure.py:518](D:/Programming/Python/manim/manim-ssp/src/physics_manim/gl/structure.py:518), `:704`. Oba płaty mają **zero updaterów**; `see_through_last` porządkuje części, nie trójkąty. W renderze pojedynczej hybrydy ręczne sortowanie zmieniło **7377 pikseli** obrazu 320×180, a po obrocie kamery **13310**.

   **Konsekwencja:** Studio i `Structure.from_config` mają dodatkowe błędy przezroczystości względem sprawdzonego wariantu B2, także wewnątrz pojedynczego płata.

   **Poprawka:** sortować oba płaty przy zmianie kamery i po remeshu. Dodać regresję renderującą orbital przez `Structure`, zamiast wyłącznie bezpośrednio przez adapter.

8. **[WAŻNE] Studio zatwierdza orbitale, których nie potrafi odtworzyć.**

   **Dowód:** [document.py:464](D:/Programming/Python/manim/manim-ssp/src/physics_manim/studio/document.py:464). Domyślne ustawienie panelu to `(2,1,0)`. Dodanie go na H przechodzi `Document.apply` i tworzy krok historii, lecz `orbitals_from_config` zgłasza **`no tabulated Z_eff for H 2p; supply Z explicitly`**. Panel hybryd dopuszcza również `n=1`.

   **Konsekwencja:** zwykły przycisk dodawania tworzy zapisywalny stan, którego `Structure.from_config` nie narysuje; viewport zachowuje wcześniejszy obraz.

   **Poprawka:** przed zatwierdzeniem sprawdzać dostępność wymaganych ładunków oraz warunki fizyczne orbitalu, w tym `n≥2` dla hybryd. Błąd powinien pozostawić dokument bez zmian.

9. **[DROBNE] Automatyczna siatka normalizacji przekracza tolerancję używaną w testach.**

   **Dowód:** [quantum_chem.py:276](D:/Programming/Python/manim/manim-ssp/src/physics_manim/core/quantum_chem.py:276), `:358`. Dla C 2s automatyczna siatka daje normę **1.00130283**. Po normalizacji kombinacji `s+s` dokładna norma wynosi **0.99869887**, czyli błąd przekracza `1e-3`.

   **Konsekwencja:** kombinacja zmienia amplitudę już znormalizowanego orbitalu wyłącznie wskutek błędu kwadratury. Obecny test kombinacji tego nie obejmuje.

   **Poprawka:** korzystać z analitycznych overlapów tam, gdzie są znane; dla pozostałych przypadków sprawdzać zbieżność siatki. Dodać test `s+s`.

Nie sprawdzałem interakcji okienkowych ani ponownego renderu MP4. Cztery testy wymagające plików tymczasowych pozostają niezweryfikowane w tym przebiegu.

### Co weszło do kodu i planu

Przyjęte wszystkie, #2 w wersji uproszczonej. Każde ma test regresji w
`tests/test_studio.py`; akceptacja w oknie (POSCAR) przechodzi:

- **#1** `Orbital` scala składniki tego samego orbitalu atomowego i pomija zerowe.
  `normalize` odrzuca normę ≤ 1e-10 · skala (|c|ᵀ|S||c|). Test: 2s zapisane jako dwie
  znoszące się części ma normę 1; kombinacja h(+x) + h(−x) − 2a·s jest odrzucona.
- **#2** Częściowo: `replace_model` wskazuje orbitale z członem w zmienionym albo usuniętym
  site'cie, a `commit` je usuwa. Scena dodaje je z nowego configu, bo `Structure` trzyma
  rozwiązane orbitale, nie rekordy. Przeliczania w miejscu nie ma (rekord, `Towards`
  i komórka żyją w configu). Test: podstawienie C→N usuwa orbital tego site'u, a inny
  zostaje.
- **#3** `nearest_shift` sprawdza sąsiednie obrazy zaokrąglonego przesunięcia i wybiera
  najbliższy kartezjańsko. Test na komórce skośnej (1,0006 Å).
- **#4** Siatka orbitalu rośnie (×1,5, do 6 razy), dopóki |ψ| na ścianach nie spadnie
  poniżej połowy izowartości; około 100 punktów na bok. Test: 2pₓ z Z = 1 i izowartością
  0,005 daje zamknięte płaty.
- **#5** `MeshSurface` odrzuca `Transform` między różnymi topologiami (jawny błąd przed
  animacją), a `become` kopiuje trójkąty.
- **#6** `pointwise_become_partial` odsłania kolejne trójkąty (ShowCreation przechodzi po
  siatce meshera).
- **#7** Płaty orbitali w `Structure` z kamerą są sortowane od tyłu do przodu, gdy kamera się
  ruszy (`note_changed_data`, żeby indeksy trafiły do GPU). Test: obrót kamery zmienia
  kolejność, zbiór trójkątów zostaje.
- **#8** Studio odmawia dodania orbitalu bez tabelowanego Z_eff (np. H 2p), hybrydy z n < 2
  i orbitalu na wakancji, zanim cokolwiek trafi do historii.
- **#9** Macierz S kombinacji jest analityczna wszędzie, gdzie `overlap` ją zna (jedno
  centrum); siatka tylko między centrami. Test: s + s ma normę 1 ± 1e-12.

## Runda 17 — codex, 2026-11-08: kod F3 i F4

Recenzent: `codex exec -s read-only`. Zakres: 36c4d8a (teoria grup) i 2f7a999 (wyznaczniki,
stany NV⁻, poziomy w CE). Odpowiedź poniżej bez zmian.

1. **[WAZNE] `densities()` nie sprawdza ortonormalności orbitali.**

   **Dowód:** [many_body.py:179](/D:/Programming/Python/manim/manim-ssp/src/physics_manim/core/many_body.py:179) waliduje kształt i skończoność próbek, ale nie macierz nakładania. W `.venv` znormalizowany stan jednego elektronu z orbitalem `2*f`, gdzie `∫|f|²=1`, zwrócił `∫active ≈ 4`. Zaakceptowano również dwa identyczne orbitale obsadzone elektronami o jednakowym spinie oraz identyczny orbital rdzenia.

   **Konsekwencja:** API zwraca pozornie poprawne gęstości dla nieprawidłowego modelu wyznacznikowego; sama normalizacja wektora stanu nie zapewnia liczby elektronów ani respektowania zakazu Pauliego.

   **Poprawka:** sprawdzać macierz Grama całej bazy aktywnej i zamrożonej względem jednostkowej. Odrzucać nieortonormalne dane; dodać testy złej normy, powtórzonego orbitalu i nakładania rdzenia z przestrzenią aktywną.

2. **[WAZNE] Orientacja `e_x/e_y` nie jest powiązana z osiami lokalnymi D26.**

   **Dowód:** [nv_symmetry.py:50](/D:/Programming/Python/manim/manim-ssp/examples/nv_symmetry.py:50) wybiera N i kolejność C przez sortowanie sąsiadów; współczynniki ustala w [wierszu 65](/D:/Programming/Python/manim/manim-ssp/examples/nv_symmetry.py:65). Funkcja nie przyjmuje ani nie zwraca `LocalAxes`. Dla poprawnego układu `z: N→V`, `x` ku rzutowi C1, `y=z×x`, maksymalna różnica między działaniem na E a kartezjańskim blokiem `xy` wynosi `1.7320508076`. Po zmianie znaku `e_y` spada do `3.33e-16`.

   **Konsekwencja:** scena korzystająca z takich osi D26 otrzyma przeciwną orientację składowej `y`. Zgodność współczynników z formułą Doherty’ego nie ustala jeszcze związku etykiet C1–C3 z zapisanym układem przestrzennym.

   **Poprawka:** jawnie powiązać przykład z nazwanym układem D26, ustalić względem niego kolejność C oraz transformację partnerów E. Testować konkretne macierze działania w tych osiach.

3. **[WAZNE] Bezwzględny próg Gram–Schmidta usuwa poprawne SALC po zmianie skali bazy.**

   **Dowód:** [group_theory.py:337](/D:/Programming/Python/manim/manim-ssp/src/physics_manim/core/group_theory.py:337) przyjmuje kolumnę tylko dla `norm > 1e-12`. Po pomnożeniu wszystkich hybryd NV przez `1e-7` metryka pozostaje dodatnio określona, a rozkład nadal wynosi `{'A1': 2, 'E': 1}`. Jednak `salcs("A1")` i `salcs("E")` zwracają obie macierze `(4, 0)`.

   **Konsekwencja:** wynik zależy od arbitralnej normalizacji wejściowych kombinacji liniowych. Funkcja milcząco gubi wszystkie stany mimo przyjęcia niezależnej bazy.

   **Poprawka:** stosować próg względny wobec norm wejściowych wektorów bazowych w metryce S. Dodać test niezmienności wymiarów SALC przy wspólnym przeskalowaniu orbitali.

4. **[WAZNE] Własna tablica charakterów nie wystarcza do obsługi dowolnej grupy wymaganej przez D22/F3.**

   **Dowód:** [group_theory.py:159](/D:/Programming/Python/manim/manim-ssp/src/physics_manim/core/group_theory.py:159) dopasowuje klasy wyłącznie przez odcisk. Poprawne macierze C2v i jawnie dostarczona, poprawna tablica kończą się `ValueError: conjugacy class fingerprint is missing or ambiguous`: obie klasy odbić mają odcisk `(2, -1, 1, 1)`. Nie istnieje wejście pozwalające wskazać ich przyporządkowanie. Ograniczenie jest opisane, ale przeczy wymaganiu „dowolna grupa punktowa podana jako operacje + tablica”.

   **Konsekwencja:** zwykłego przypadku C2v, np. symetrii cząsteczki wody, nie da się obsłużyć przez dostarczenie danych.

   **Poprawka:** dopuścić jawne przyporządkowanie wyznaczonych klas do kolumn tablicy, walidowane względem sprzężenia i liczności. Automatyczny odcisk zachować dla jednoznacznych przypadków.

5. **[DROBNE] Testy nie chronią deklarowanej konwencji faz.**

   **Dowód:** [test_group_theory.py:124](/D:/Programming/Python/manim/manim-ssp/tests/test_group_theory.py:124) dzieli współczynniki przez współczynnik tego samego orbitalu, usuwając jego znak. [test_many_body.py:78](/D:/Programming/Python/manim/manim-ssp/tests/test_many_body.py:78) sprawdza podpisane współczynniki tylko dla `¹E_y`. Dwie osobne mutacje wykonane w pamięci — `e_x→−e_x` oraz `³E(x,m_s=0)→−³E(x,m_s=0)` — każda pozostawiła **43/43 testy zaliczone**. Źródło definiuje konkretne współczynniki w równaniu (3) i Tabeli 1. [Doherty i in.](https://arxiv.org/html/1008.5224)

   **Konsekwencja:** testy własności spinowych i podprzestrzeni mogą przejść po utracie zgodności z przyjętą konwencją faz; nie dowodzą zgodności podpisanych stanów z tabelą.

   **Poprawka:** sprawdzać podpisane współczynniki względem niezależnego wzorca źródłowego oraz fazy partnerów orbitalnych w ustalonych osiach.

Weryfikacja rdzenia: **43 testy zaliczone**, z `-s --noconftest -p no:cacheprovider`; standardowe uruchomienie blokował brak zapisywalnego katalogu tymczasowego.

Nie wykonałem renderów CE/LaTeX — zebrałem tylko 6 testów CE; ich wynik wizualny pozostaje niezweryfikowany. Pełny tekst źródła 5.48 eV był niedostępny (HTTP 403).

### Co weszło do kodu i planu

Wszystkie 5 przyjęte, z testami regresji:

- **#1** `densities()` sprawdza macierz Grama orbitali aktywnych i zamrożonych na siatce
  (`tolerance`, domyślnie 1e-2). Test: norma 4, ten sam orbital dwa razy, rdzeń w przestrzeni
  aktywnej — błąd; poprawny przypadek daje 2 elektrony.
- **#2** `examples/nv_symmetry.py` zwraca osie lokalne D26: początek w wakancji, z od N ku
  wakancji, x ku C1 (najniższe ID), y = z × x. C2 to węgiel o y > 0, więc e_x i e_y
  transformują się jak x i y. Test: dla każdej operacji D_E(g) = blok xy macierzy w tych
  osiach (±1e-9), oś N–V niezmienna, fazy C1 > 0 w e_x, C2 > 0 w e_y.
- **#3** Próg Grama–Schmidta względny (1e-10 · S_jj). Test: baza przeskalowana o 1e-7
  daje te same wymiary SALC.
- **#4** `PointGroup(class_names=...)`: jawne przypisanie klas tablicy, sprawdzane
  względem sprzężenia, liczności, det i śladu. Odcisk zostaje dla przypadków jednoznacznych.
  Test: C2v bez nazw — błąd z podpowiedzią, z nazwami — charaktery, złe nazwy — błąd.
- **#5** Test wszystkich 14 stanów względem tabeli 1 przepisanej osobno (znaki każdego
  wyznacznika, także globalne) oraz fazy partnerów E (#2).

## Runda 18 — codex, 2026-11-08: kod F2b

Recenzent: `codex exec -s read-only`. Zakres: niezacommitowane zmiany F2b w
`core/quantum_chem.py` (`oriented`, `hybrids`, `bond_orbitals`), docstring `CombineOrbitals`,
testy F2b. Odpowiedź poniżej bez zmian.

1. **[WAŻNE] Konstruktor i animacja używają różnych norm.**  
   **Dowód:** [quantum_chem.py:365](D:/Programming/Python/manim/manim-ssp/src/physics_manim/core/quantum_chem.py:365) łączy analityczne `S₁₁=S₂₂=1` z próbkowanym overlapem. `CombineOrbitals` używa całej macierzy próbkowanej. Dla istniejącego przypadku `delta xy` na `BOND_GRID` normy kwadratowe wynoszą `0.99778556` i `0.98938135`. Odtworzenie ścieżki współczynników animacji daje różnicę względem `bond.antibonding` równą **0.00535199·max|ψ|**. Automatyczna siatka również zawodzi: dla dwóch 1s, `Z=1`, odległość `0.1 Å`, norma antywiążącego wynosi `1.07019691`; przy `0.001 Å` próbkowane `S>1` powoduje wyjątek.  
   **Konsekwencja:** deklarowana normalizacja oraz zgodność konstruktora z końcem animacji nie są zapewnione. Pominięcie norm dla d w teście ukrywa część problemu.  
   **Poprawka:** przy jawnej siatce używać pełnego `overlap_matrix((a, b), grid)`. Dla automatycznej sprawdzać zbieżność, szczególnie gdy `1−S` jest małe. Porównywać konstruktor i animację także dla δ/δ*.

2. **[WAŻNE] Faza zewnętrznego płata nie gwarantuje konstruktywnej interferencji heterojądrowej w obszarze wiązania.**  
   **Dowód:** [quantum_chem.py:357](D:/Programming/Python/manim/manim-ssp/src/physics_manim/core/quantum_chem.py:357). Dla centrów `(0,0,−0.7)` i `(0,0,0.7)`, pierwszego orbitalu `2s, Z=3` i drugiego `3p_z, Z=3.5`, w środku:
   `first=+0.364348`, `second=−0.227122`, `bonding=0.079683`, `antibonding=0.581618`. Suma dodatkowo zmienia znak między `z=0` i `z=0.2`, wewnątrz odcinka między jądrami. Obecny test heterojądrowy sprawdza wyłącznie 2s–2p.  
   **Konsekwencja:** obietnica wiążącej sumy jest szersza niż implementacja. Parzystość harmoniki i znak ostatniego płata nie uwzględniają położenia węzłów radialnych względem drugiego centrum.  
   **Poprawka:** określić, w którym obszarze suma ma być konstruktywna, i uwzględnić tam fazy radialne. Usunąć bezwarunkową obietnicę braku węzła; dodać przypadki 2s–3p i 2p–3d z różnymi Z. Sama zgodność faz nie stanowi też dowodu energetycznego wiązania.

3. **[WAŻNE] `oriented` odrzuca ramy dopuszczone przez D26 i `LocalAxes`.**  
   **Dowód:** [quantum_chem.py:282](D:/Programming/Python/manim/manim-ssp/src/physics_manim/core/quantum_chem.py:282). `LocalAxes("ok", x=(1+4e-7,0,0))` przechodzi walidację ortonormalności `1e-6`, ale przekazanie go do `oriented` dla `l=1,2,4` kończy się `ArithmeticError`. Dopuszczona niedokładność ramy przekracza próg reszty dopasowania `1e-9`.  
   **Konsekwencja:** poprawny zapis osi z YAML lub Studio może być bezużyteczny dla orbitali. Komunikat błędnie wskazuje uwarunkowanie punktów.  
   **Poprawka:** uzgodnić interpretację ram zaakceptowanych z tolerancją z obliczeniem rotacji i kontrolą reszty. Dodać test z rzeczywistym `LocalAxes` blisko granicy tolerancji.

4. **[WAŻNE] Długość wektora `normal` zmienia orientację orbitalu.**  
   **Dowód:** [quantum_chem.py:354](D:/Programming/Python/manim/manim-ssp/src/physics_manim/core/quantum_chem.py:354) przekazuje nieznormalizowany wektor jako przesunięcie celu. `make_axes` przy rzucie krótszym niż `1e-3` wybiera oś zastępczą. Dla wiązania wzdłuż z i `m=1`, `normal=(0,1,0)` daje p_y, natomiast `(0,1e-4,0)` daje p_x — mimo identycznego kierunku i braku równoległości. Mutacja całkowicie ignorująca `normal` przeszła **26/26 testów F2b**.  
   **Konsekwencja:** zmiana skali argumentu obraca π/δ; testy tego nie wykrywają.  
   **Poprawka:** znormalizować poprawny `normal` przed utworzeniem celu. Sprawdzać bezpośrednio kierunek lokalnego x oraz niezmienność względem długości `normal`.

5. **[WAŻNE] Domyślna siatka może wymagać dziesiątek gigabajtów już dla n≤6.**  
   **Dowód:** wywołanie z [quantum_chem.py:364](D:/Programming/Python/manim/manim-ssp/src/physics_manim/core/quantum_chem.py:364) trafia do `_integration_grid`. Dla 1s–6p, obu `Z=1`, odległość `1.4 Å`, siatka ma `865×865×876`, czyli **655 445 100 punktów**. Sama tablica współrzędnych potrzebuje **14.65 GiB**, przed polami i tablicami pomocniczymi.  
   **Konsekwencja:** zwykłe wywołanie bez `grid` może wyczerpać pamięć. Komentarz o koszcie nie zabezpiecza publicznego API.  
   **Poprawka:** sprawdzić rozmiar przed alokacją i przy przekroczeniu limitu wymagać jawnej siatki. Objąć taki przypadek testem bez tworzenia tablic punktów.

6. **[DROBNE] Test kryterium 3 nie egzekwuje dokładnie tolerancji zapisanej w PLAN.**  
   **Dowód:** [test_quantum_chem.py:585](D:/Programming/Python/manim/manim-ssp/tests/test_quantum_chem.py:585) wybiera co siódmy punkt, a następnie stosuje `atol=1e-3*scale` i domyślne `rtol`. Dla `sigma s`, `scale=2.11133`, więc dopuszczalny błąd absolutny przekracza `2.1e-3`, zamiast zapisanego `1e-3`.  
   **Konsekwencja:** przejście testu nie dowodzi literalnego spełnienia kryterium na całej siatce.  
   **Poprawka:** sprawdzać pełną siatkę, ewentualnie porcjami, z `atol=1e-3, rtol=0`.

7. **[DROBNE] Deklaracja dowolnego l ma nieujawniony limit numeryczny.**  
   **Dowód:** [quantum_chem.py:97](D:/Programming/Python/manim/manim-ssp/src/physics_manim/core/quantum_chem.py:97). `real_ylm(86,86,[0.3,0.4,0.5])` zwraca `−inf`; odpowiednie `oriented(n=87,l=86,m=86,axes=I)` kończy się `LinAlgError`. Dla sprawdzonych `l≤60` uwarunkowanie próbek nie było przyczyną problemu.  
   **Konsekwencja:** poprawne liczby kwantowe mogą dawać nieskończone pole lub nieczytelny wyjątek, mimo deklaracji pełnej ogólności.  
   **Poprawka:** obliczać bezpośrednio znormalizowane harmoniki stabilną metodą albo jawnie ograniczyć wspierany zakres i walidować go.

Weryfikacja: **76 testów przeszło, 4 wymagające zapisu pominięto**. Kryterium 1 rzeczywiście obejmuje 21 funkcji radialnych dla n≤6 i macierz Grama 25 harmonik dla l≤4. Testy kryteriów 2 i 4 przeszły. Mutacje transpozycji ramy oraz usunięcia obu reguł znaku zostały wykryte.

Pominięto wskazane pliki użytkownika i demo; niczego nie zmieniono. Test GL zablokował zapis cache ManimGL — zgodność współczynników sprawdzono bez renderowania.

### Co weszło do kodu i planu

Wszystkie 7 przyjęte, z testami regresji:

- **#1** `bond_orbitals` normalizuje pełną próbkowaną macierzą `overlap_matrix((a, b), grid)`,
  tą samą, której używa `CombineOrbitals` na tej siatce; bez siatki — siatka automatyczna,
  też w całości próbkowana (macierz Grama próbek jest dodatnio półokreślona, więc bliskie
  centra nie dają S > 1). Test: normy na siatce = 1 (±1e-9) dla wszystkich par, także d;
  ostatnia klatka `CombineOrbitals` = `bonding`/`antibonding` (±1e-9 · max) dla s, σ p, π, δ.
- **#2** Znak drugiego orbitalu: przy równych n, l, Z — parzystość lustra (−1)^(l+|m|)
  (węzeł antywiążącego w płaszczyźnie środkowej, kryterium 4); w pozostałych przypadkach —
  znak dodatniego overlapu (kombinacja w fazie, niższa w obrazie Hückla /
  Wolfsberga–Helmholza); brak overlapu → błąd. Obietnica „brak węzła” dla par
  heterojądrowych usunięta z docstringu. Testy: 2s–2p, 2s–3p (przypadek recenzenta), 2p–3d,
  2p–2p o różnych Z — overlap > 0; para bez overlapu — błąd.
- **#3** `_frame` zamienia ramę w tolerancji LocalAxes (1e-6) na najbliższy dokładny obrót
  (SVD). Test: `LocalAxes` z x = (1 + 4e-7, 0, 0) dla l = 1, 2, 4.
- **#4** `normal` normalizowany przed `make_axes`; zerowy — błąd. Test: długości 1, 1e-4,
  1e3 dają to samo p_y; skośny `normal` wyznacza oś x orbitalu.
- **#5** `MAX_GRID_POINTS = 10**7` dla siatek automatycznych (także w `overlap`): błąd
  „pass a grid” przed alokacją. Test: 1s–6p wodoru (~6,6·10⁸ punktów).
- **#6** Test kryterium 3 na całej siatce, `rtol=0`, `atol=1e-3`.
- **#7** `MAX_L = 80`: `real_ylm` (więc i `AtomicOrbital`, `oriented`) odrzuca l > 80
  z jawnym komunikatem. Pomiar: macierz Grama harmonik dla l = 20…80 dokładna do 3e-13;
  SciPy przepełnia się od ok. l = 86. Test: l = 80 skończone, 81 i 86 — błąd.

## Runda 19 — codex, 2026-11-08: poprawki wizualizacji orbitali (F2c)

Recenzent: `codex exec -s read-only`. Zakres: niezacommitowane zmiany F2c — `enclosed_level`,
`gl/orbitals.py` (krycie, `merged_lobes`, pusty płat), `examples/f2b_gallery.py`,
`f2b_catalog.py` (`OrbitalSheet`, `CatalogDemo`), `f2b_sections.py`, testy walidacyjne i GL,
sekcja PLAN F2c. Testy walidacyjne napisał wcześniej codex (workspace-write) według punktów
1–9 zgłoszenia. Odpowiedź poniżej bez zmian.

1. **[WAŻNE] Niewidoczne hybrydy nadal zasłaniają orbital pokazywany pojedynczo.** Dowód: [f2b_catalog.py:224](/D:/Programming/Python/manim/manim-ssp/examples/f2b_catalog.py:224) ustawia krycie pozostałych obiektów na 0, ale pozostawia je w scenie. Shader powierzchni nie odrzuca przezroczystych fragmentów; pomiar `GL_DEPTH_WRITEMASK` dał `1`. W renderze 480×270, z geometrią i kątami katalogu, druga hybryda sp straciła **4338 z 12656** widocznych pikseli, a trzecia sp² — **5186 z 13399**. Konsekwencja: prezentacja ponownie pokazuje niekompletne płaty, mimo poprawnej funkcji falowej. Poprawka: na czas prezentacji pojedynczej hybrydy usuwać pozostałe ze sceny; dodać porównanie renderu z orbitalem rysowanym samodzielnie.

2. **[WAŻNE] Dodatkowy `style` nadpisuje poprawnie ustawiony kolor pustego płata.** Dowód: [orbitals.py:113](/D:/Programming/Python/manim/manim-ssp/src/physics_manim/gl/orbitals.py:113) nadpisuje RGBA po `set_points`. Reprodukcja: pusty pomarańczowy płat z kryciem 0,8 → `set_color("#00FF00", opacity=0.25)` → `set_mesh(nonempty)` daje ponownie pomarańczowy kolor i krycie 0,8. Tymczasem natywny ManimGL 1.7.2 zachowuje styl przez `_data_defaults` w [mobject.py:240](/D:/Programming/Python/manim/manim-ssp/.venv/Lib/site-packages/manimlib/mobject/mobject.py:240). Bez dodatkowego `style` przejście pusty → niepusty zachowało RGBA `(1, 0.533333, 0.2, 0.8)`. Konsekwencja: diagnoza o zerowaniu RGBA w [PLAN.md:982](/D:/Programming/Python/manim/manim-ssp/PLAN.md:982) jest fałszywa dla zainstalowanej wersji, a jej „naprawa” wprowadza regresję. Poprawka: wykorzystać istniejące dane domyślne Manima jako jedno źródło stylu. Osobno naprawić rzeczywisty `IndexError` w odczycie krycia pustej tablicy.

3. **[WAŻNE] Krycie pustego płata nie przechodzi przez animację ani `become` grupy.** Dowód: [orbitals.py:66](/D:/Programming/Python/manim/manim-ssp/src/physics_manim/gl/orbitals.py:66) odczytuje własne `style`, którego interpolacja Manima nie aktualizuje. Dla pustego płata z kryciem 0,8 pełne `animate.set_opacity(0.2)` — `begin`, `interpolate(1)`, `finish` — pozostawia **0,8**, również po ponownym utworzeniu siatki. Dla dwóch pustych `OrbitalSurface`, `a.become(b)` pozostawiło krycie płata `a` równe **1,0**, choć w `b` wynosiło **0,2**: rodzic kopiuje dane dzieci bez wywołania ich nadpisanego `become`. Konsekwencja: płat pojawiający się później może odzyskać niewłaściwe krycie. Nowy test w [test_gl_orbitals.py:64](/D:/Programming/Python/manim/manim-ssp/tests/test_gl_orbitals.py:64) jedynie konstruuje `ShowOrbital`, więc tego nie wykrywa. Poprawka: zapewnić przenoszenie stylu pustego płata podczas interpolacji i kopiowania rodziny; przetestować oba pełne przebiegi.

4. **[WAŻNE] `merged_lobes` nie zachowuje wyświetlanej geometrii wejściowej.** Dowód: [orbitals.py:207](/D:/Programming/Python/manim/manim-ssp/src/physics_manim/gl/orbitals.py:207) pobiera pierwotne `mesh.vertices`, po czym stosuje wszystkim mapowanie pierwszego płata. Po `b.shift([4, 0, 0])` pierwszy punkt `b` miał pozycję `(4, 0, 0)`, a odpowiadający punkt wyniku scalenia — `(0, 0, 0)`. Różne `scale` i `origin` również zostają zastąpione parametrami pierwszego płata. Test wręcz utrwala tę zmianę geometrii w [test_gl_orbitals.py:88](/D:/Programming/Python/manim/manim-ssp/tests/test_gl_orbitals.py:88). Konsekwencja: publiczna funkcja opisana jako „snapshot” przesuwa lub deformuje poprawnie ustawione obiekty. Poprawka: scalać aktualne punkty i normalne w jednym układzie sceny albo jawnie odrzucać nieobsługiwane mapowania i transformacje.

5. **[DROBNE] Scalanie usuwa kolory per wierzchołek.** Dowód: [orbitals.py:215](/D:/Programming/Python/manim/manim-ssp/src/physics_manim/gl/orbitals.py:215) powiela wyłącznie pierwszy wiersz RGBA każdego płata. Trójkąt z czerwonym, zielonym i niebieskim wierzchołkiem po scaleniu miał wszystkie trzy wierzchołki czerwone. Konsekwencja: wynik traci gradienty i inne informacje zakodowane kolorem; obecny test sprawdza tylko jednolite kolory. Poprawka: konkatenować pełne tablice RGBA, nadpisując jedynie żądane krycie.

6. **[DROBNE] `enclosed_level` łamie deklarowaną niezmienniczość skali dla skończonych danych.** Dowód: bezpośrednie podnoszenie do kwadratu w [isosurface.py:198](/D:/Programming/Python/manim/manim-ssp/src/physics_manim/core/isosurface.py:198) przepełnia lub zeruje liczby. Dla `v = arange(1., 28.).reshape(3,3,3)` próg wynosi **13**; dla `1e200*v` funkcja zwraca **inf**, a dla `1e-200*v` zgłasza „values must not vanish everywhere”. Konsekwencja: poprawne wejście może dać niedopuszczalny próg albo fałszywy błąd. Poprawka: przed liczeniem gęstości podzielić amplitudy przez ich maksimum, a wynikowy próg przeskalować z powrotem; dodać jeden test skrajnych skal.

7. **[DROBNE] Film nie stosuje wszędzie deklarowanego progu 90%.** Dowód: [f2b_catalog.py:234](/D:/Programming/Python/manim/manim-ssp/examples/f2b_catalog.py:234) używa progu orbitalu wiążącego również dla antywiążącego. Dla σss progi wynoszą odpowiednio **0,097585** i **0,109508**; użyty w filmie próg obejmuje **91,5091%** prawdopodobieństwa σss*. Dla σpp* obejmuje **89,4666%**. Przeczy to opisowi w [f2b_catalog.py:9](/D:/Programming/Python/manim/manim-ssp/examples/f2b_catalog.py:9). Konsekwencja: arkusz i film pokazują różne granice tego samego orbitalu pod jedną deklaracją. Poprawka: stosować indywidualne progi 90% albo opisać świadome porównanie pary przy wspólnej amplitudzie. Sama wspólna baza i norma nie oznacza jednakowego rozkładu amplitud.

8. **[DROBNE] Czas ekspozycji hybryd nie spełnia akceptacji F2c.** Dowód: [f2b_catalog.py:227](/D:/Programming/Python/manim/manim-ssp/examples/f2b_catalog.py:227) utrzymuje pojedynczą hybrydę przez **1,5 s**, podczas gdy [PLAN.md:1019](/D:/Programming/Python/manim/manim-ssp/PLAN.md:1019) wymaga co najmniej **2 s** stanów końcowych. Konsekwencja: po poprawieniu zasłaniania nadal pozostaje niespełnione jawne kryterium odbioru. Poprawka: wydłużyć pauzę do 2 s i zaktualizować deklarowany czas filmu.

Zweryfikowałem: **87 testów numerycznych przeszło w 11,96 s; 12 testów GL przeszło w 2,85 s, 1 pominięty**. Ze względu na ograniczenia zapisu uruchomiłem je bez `conftest`, przechwytywania i cache pytest; cache Manima zastąpiłem słownikiem w RAM. Cztery celowane mutacje — znak φB, zamiana px/py, przesunięcie centrum B i usunięcie normalizacji — zostały wykryte.

Potwierdziłem zapis głębi i kolejność rysowania, poprawne offsety indeksów oraz sortowanie wspólnej listy trójkątów. Liczby składowych pozostały zgodne dla kroków 0,06–0,12 Å. Progi katalogu dają około 90% również z wagami trapezowymi. `ShowOrbital → Hybridize` i niezależność kopii przeszły. Test „ukrytego płata” potwierdza zawieranie wybranych wierzchołków poza rdzeniem, ale nie widoczność renderu. Nie znalazłem naruszeń D22, języka kodu ani nowych zależności.

Nie renderowałem pełnego filmu i arkuszy ani nie weryfikowałem historycznego kolażu. Prywatnego `nacl.yaml` nie czytałem; niczego nie zmieniłem. Ryzyko blokujące akceptację: nadal błędna widoczność płatów w `CatalogDemo`.

### Co weszło do kodu i planu

Wszystkie 8 przyjęte:

- **#1** Pojedyncze hybrydy w `CatalogDemo` podmieniane (`remove`/`add`), nie wygaszane —
  poprawione jeszcze przed odpowiedzią po obejrzeniu klatek filmu (miska zamiast płata).
  Uzasadnienie w komentarzu i w akceptacji PLAN F2c.
- **#2** Diagnoza poprawiona: ManimGL 1.7.2 zachowuje styl pustego płata w `_data_defaults`.
  Własny `style` usunięty; `MeshSurface.get_opacity` czyta `_data_defaults` dla pustego płata
  (realny `IndexError` w `ShowOrbital`). Punkt 3 diagnozy w PLAN przepisany.
- **#3** Znika razem z #2 (jedno źródło stylu: Manim). Test regresji: `ShowOrbital` na 1s,
  potem 1s(A) − 1s(B) — płat ujemny w swoim kolorze i kryciu.
- **#4, #5** `merged_lobes` bierze to, co wyświetlane: bieżące punkty, normalne z rysowanych
  stycznych, pełne RGBA per wierzchołek, bieżące trójkąty; wynik bez mapowania (skala 1,
  początek 0). Test: przesunięty płat, gradient kolorów, normalne, offsety, jedno sortowanie.
- **#6** `enclosed_level` dzieli przez max|v| przed kwadratem i skaluje wynik z powrotem.
  Test: 1e200, −1e-200, 1e-300 razy pole.
- **#7** Wspólny próg pary w filmie zostaje (płynne przejście wiążący → antywiążący), ale jest
  opisany w docstringu z liczbami recenzenta (91,5 % σss*, 89,5 % σpp*); arkusz używa
  progów 90 % każdego orbitalu.
- **#8** Pojedyncza hybryda trzymana 2 s; czas filmu 60 s.

## Runda 20 — codex, 2026-11-08: zestawy hybryd i pary σ/π/δ w Studio (F2d)

Recenzent: `codex exec -s read-only`. Zakres: niezacommitowane zmiany F2d (kod napisał codex
w trybie workspace-write) — rekord `BondOrbital` (config, YAML, walidacja), `hybrid_directions`,
rozwiązywanie par w `orbitals_from_config`, `add_hybrid_set`, `add_bond_pair`, panel Orbitals,
testy, sekcja PLAN F2d. Odpowiedź poniżej bez zmian.

1. **[WAŻNE] „Add bond pair” może wybrać niewłaściwy obraz periodyczny.** Dowód: [document.py:532](D:/Programming/Python/manim/manim-ssp/src/physics_manim/studio/document.py:532) używa `nearest_shift`, który przeszukuje tylko 27 przesunięć wokół zaokrąglonych współrzędnych. Dla komórki `[(2,0,0),(9,2,0),(0,0,5)]`, PBC we wszystkich osiach i atomów `(0,0,0)`, `(3.25,0.7,0)` otrzymuję shift `(-1,0,0)` i długość **1,432655 Å**. Najbliższy obraz ma shift `(-2,0,0)` i długość **1,025914 Å**, potwierdzone przez ASE `find_mic`. Konsekwencja: nowa akcja zapisuje inną orientację i odległość wiązania niż deklarowane. Poprawka: użyć algorytmu minimum image z ASE w istniejącym helperze i dodać ten przypadek regresyjny.

2. **[WAŻNE] Zmiana partnera periodycznego pozostawia nieaktualny orbital w scenie.** Dowód: resolver zapisuje przesunięte centrum w [quantum_chem.py:544](D:/Programming/Python/manim/manim-ssp/src/physics_manim/core/quantum_chem.py:544), natomiast `_orbitals_on` w [gl/structure.py:728](D:/Programming/Python/manim/manim-ssp/src/physics_manim/gl/structure.py:728) porównuje centra wyłącznie z pozycjami site’ów w komórce. Dla partnera `(7,0.6,1.1)`, komórki 6 Å i shift `(-1,0,0)` centrum orbitalu wynosi `(1,0.6,1.1)`. Bezpośrednie wykonanie istniejącej metody daje `_orbitals_on({1}) == {}`, chociaż zmiana pierwszego atomu poprawnie wykrywa orbital. Konsekwencja: `replace_model`/`commit`, także podczas animacji wakancji lub podstawienia partnera, zachowują orbital opisujący poprzedni atom. Poprawka: uwzględnić równoważność centrów przez obrazy PBC przy wykrywaniu nieaktualnych orbitali.

3. **[WAŻNE] Walidacja dopuszcza obrazy w nieperiodycznych osiach.** Dowód: [config.py:263](D:/Programming/Python/manim/manim-ssp/src/physics_manim/core/config.py:263) sprawdza wyłącznie długość i całkowitość `shift`. Dla nieperiodycznej molekuły C–C w pudełku 6 Å, z atomami `(0,0,0)` i `(0,0,1.5)`, rekord z `Towards(1,(1,0,0))` przechodzi walidację i tworzy centrum **`(6,0,1.5)`**. Bez komórki analogiczny rekord kończy się dopiero błędem NumPy `matmul`. Konsekwencja: YAML może po cichu wprowadzić nieistniejący atom do modelu orbitalnego. Poprawka: odrzucać niezerowe składowe shift w osiach bez PBC, z komunikatem zawierającym ID orbitalu.

4. **[DROBNE] Walidacja typów przepuszcza booleany jako parametry liczbowe.** Dowód: w [config.py:268](D:/Programming/Python/manim/manim-ssp/src/physics_manim/core/config.py:268) `z_eff=True` przechodzi `validate()`, lecz resolver zgłasza później `Z must be positive and finite`. Ponadto `partner.site=True` przechodzi walidację i zostaje rozwiązany jako site `1`. Oba przypadki można również zapisać w YAML. Konsekwencja: błędny dokument zostaje zaakceptowany albo wskazuje inny atom niż sugeruje typ danych. Poprawka: sprawdzać typ ID jako liczbę całkowitą bez `bool`, a Z jako liczbę rzeczywistą bez `bool`, przed sprawdzaniem wartości.

5. **[DROBNE] Test cache nie wykrywa pomieszania różnych par w jednym configu.** Dowód: wszystkie cztery przypadki [test_quantum_chem.py:735](D:/Programming/Python/manim/manim-ssp/tests/test_quantum_chem.py:735) zawierają pojedynczą parę. Mutacja wykonana wyłącznie w pamięci — zastąpienie klucza przez `key = (record.normal,)` — **przeszła wszystkie cztery przypadki**. Następnie config zawierający σ i π z `normal=None` zwrócił identyczne orbitale dla obu rekordów. Obecna implementacja zwraca poprawnie różne orbitale. Konsekwencja: testy nie chronią istotnej własności nowego cache. Poprawka: jeden test z kilkoma różnymi parami oraz oboma stanami każdej pary w tym samym configu.

Zweryfikowałem i potwierdziłem:

- Cztery istniejące przypadki resolvera σ/π/δ i pary heterojądrowej, uruchomione bezpośrednio z testów ze strukturą w pamięci: zgodność z API, ładunki i warunek płaszczyzny środkowej przeszły. Łącznie około **10 s**.
- Mutacje zamiany bonding/antibonding, pominięcia shift, normal oraz ramy przy dodawaniu zestawu zostały wykryte przez odpowiednie asercje.
- sp/sp²/sp³ zgadzają się z API także dla LocalAxes z `x=(1+4e-7,0,0)`; maksymalny błąd macierzy Grama wyniósł **3,34·10⁻¹⁶**. Wielokrotne dodawanie zachowuje unikalność ID.
- Zmiana i usunięcie osi pozostawiają zapisane kierunki bez zmian. To odpowiada zapisowi kierunków kartezjańskich opisanemu w PLAN F2d.
- Serializacja rekordów domyślnych i niestandardowych, para O–H z jawnym Z, undo/redo, usunięcie rekordu, `_refers_to_sites` i odrzucenie wakancji przeszły sprawdzenia w pamięci.
- Panel wykonał trzy klatki w rzeczywistym ImGui **1.93.0** bez błędów API. Sygnatury `combo`, pary disabled i użycie kolejności zaznaczenia są poprawne. Studio rysuje rozwiązane współczynniki bez ponownej normalizacji na siatce renderowania.
- Równoległy `normal` przechodzi walidację configu; czytelny błąd pojawia się dopiero w resolverze. PLAN F2d nie zapewnia pełnego testu rozwiązania pary molekularnej: istniejący test O–H sprawdza głównie utworzenie rekordów i zapis Z.

Nie zmieniłem plików ani nie odczytywałem treści prywatnego YAML. Pełną suitę zablokowały uprawnienia do cache i plików tymczasowych; nie sprawdziłem renderowania GPU.  
Ryzyko przed przyjęciem F2d: błędna geometria obrazów periodycznych i pozostawianie nieaktualnych orbitali podczas zmian struktury.

### Co weszło do kodu i planu

Wszystkie 5 przyjęte, z testami regresji:

- **#1** `nearest_shift` liczy obraz minimalny przez `ase.geometry.find_mic` (dotyczy też
  „Add hybrid toward”). Test: komórka recenzenta, 1,0259 Å.
- **#2** `Structure._orbitals_on` uznaje centrum orbitalu za leżące na site’cie także przez obraz
  periodyczny (osie z PBC). Test: para przez granicę komórki znika po podstawieniu partnera.
- **#3** Walidacja: przesunięcie `Towards` (partner pary i kierunek hybrydy) musi mieć zera
  w osiach bez PBC. Test: molekuła w pudełku, oba rodzaje rekordów.
- **#4** ID site’ów w walidacji muszą być liczbami całkowitymi, nie `bool` (TypeError); `z_eff`
  pary — liczbą rzeczywistą, nie `bool`. Testy: `z_eff=True`, `site=True`, `Towards(True)`.
- **#5** Test kilku par w jednym configu: σ i π na tych samych atomach (`normal=None`) oraz
  σss w drugą stronę — każdy rekord równy swojej parze z `bond_orbitals`, oba stany.

Poza recenzją: panel sprawdzony w prawdziwym oknie Studio (silnik testów ImGui): diament,
„Add bond pair” na dwóch sąsiadach daje σ 2p / σ* 2p, „Add set” cztery sp³, wszystkie płaty
narysowane, ok. 89 FPS w pasku stanu.

## Runda 21 — codex, 2026-11-08: plan F6e „Studio jak DS” i decyzje D27–D29

Recenzent: `codex exec -s read-only`. Zakres: niezacommitowane zmiany SPEC (uzupełnienie D17,
domyślny gradient w D23, nowe D27–D29) i nowa sekcja PLAN F6e, napisana po drugiej próbie
Studio przez prelegenta i dwóch analizach kodu DS wykonanych przez codex. Odpowiedź poniżej
bez zmian.

Plan wymaga poprawek przed implementacją. Większość uwag ma przypisany pakiet prac, ale kontrakt orbitali nie obsługuje części obiecanych operacji, a zgodność z DS jest miejscami deklarowana zbyt szeroko.

1. **[KRYTYCZNE] Rekord orbitalu nie pozwala wykonać zaplanowanego odczepienia.**  
   **Dowód:** [PLAN:1105](/D:/Programming/Python/manim/manim-ssp/PLAN.md:1105) zapisuje wyłącznie `sites`, podczas gdy [PLAN:1223](/D:/Programming/Python/manim/manim-ssp/PLAN.md:1223) przewiduje move po odczepieniu. DS przechowuje niezależne centra oraz opcjonalne kotwice ([RendererWindowState.hpp:257](/D:/STUDIA/Fizyka/02_Master-Studies/Defect-Studio-mgr/src/Renderer/RendererWindowState.hpp:257)); G sam odczepia orbital ([SceneTransform.cpp:295](/D:/STUDIA/Fizyka/02_Master-Studies/Defect-Studio-mgr/src/Renderer/Scene/SceneTransform.cpp:295)).  
   **Skutek:** checkbox zakotwiczenia, G oraz zmiana presetów jedno-/dwuośrodkowych nie mają pełnej reprezentacji w YAML.  
   **Poprawka:** dodać centra swobodne i opcjonalne kotwice; określić zachowanie przy zmianie liczby centrów. Nie potrzeba całej proponowanej w analizie warstwy `model`.

2. **[WAŻNE] Ponowne użycie `hybrids()` nie odtwarza orientacji DS.**  
   **Dowód:** OURS ma sp² w xy ([quantum_chem.py:305](/D:/Programming/Python/manim/manim-ssp/src/physics_manim/core/quantum_chem.py:305)), DS w xz ([OrbitalPresets.cpp:39](/D:/STUDIA/Fizyka/02_Master-Studies/Defect-Studio-mgr/src/Domain/Electronic/OrbitalPresets.cpp:39)). Mapowanie harmonik jest zgodne: **`m=+1 → p_x`, `m=-1 → p_y`, `m=0 → p_z`** ([OURS:104](/D:/Programming/Python/manim/manim-ssp/src/physics_manim/core/quantum_chem.py:104), [DS:84](/D:/STUDIA/Fizyka/02_Master-Studies/Defect-Studio-mgr/src/Domain/Electronic/HydrogenicOrbital.cpp:84)).  
   **Skutek:** test „zgodność z naszym API” może zatwierdzić orientację niezgodną z DS.  
   **Poprawka:** jawna tabela member→harmonika/kierunek; dla nowych presetów sp² zastosować obrót, zachowując dotychczasowe API.

3. **[WAŻNE] Znaki i normalizacja wymagają kontraktu, nie kopiowania współczynników DS.**  
   **Dowód:** DS stosuje stałe `−s+p` i współczynniki centrów `1/√2` ([OrbitalPresets.cpp:61](/D:/STUDIA/Fizyka/02_Master-Studies/Defect-Studio-mgr/src/Domain/Electronic/OrbitalPresets.cpp:61)); OURS uwzględnia znak zewnętrznego płata zależny od n oraz normalizuje wiązania w metryce overlapu ([quantum_chem.py:257](/D:/Programming/Python/manim/manim-ssp/src/physics_manim/core/quantum_chem.py:257), [395](/D:/Programming/Python/manim/manim-ssp/src/physics_manim/core/quantum_chem.py:395)).  
   **Skutek:** bezpośredni port może zmienić normę, kolory faz lub względne znaki przy różnych powłokach.  
   **Poprawka:** zachować nasze znaki σ/π/δ i normalizację; hybrydy kierować ku sobie. Ramę DS przekazać jako poprzeczną oś x do `bond_orbitals(normal=...)`. `phase_flipped` ma negować całe ψ, również używane przez `Combination`, nie tylko zamieniać kolory.

4. **[WAŻNE] „n = powłoka walencyjna” nadal prowadzi do błędów dodawania.**  
   **Dowód:** [PLAN:1111](/D:/Programming/Python/manim/manim-ssp/PLAN.md:1111) nie określa minimum n dla presetu ani wyboru n dla pary H–Cl. Dla C domyślne n=2 nie dopuszcza d/f. DS podnosi minimum zależnie od presetu, a dla par bierze większą powłokę i średnie Z ([OrbitalPresets.cpp:170](/D:/STUDIA/Fizyka/02_Master-Studies/Defect-Studio-mgr/src/Domain/Electronic/OrbitalPresets.cpp:170), [SceneOrbitalGeometry.cpp:356](/D:/STUDIA/Fizyka/02_Master-Studies/Defect-Studio-mgr/src/Renderer/Scene/SceneOrbitalGeometry.cpp:356)).  
   **Skutek:** część menu ponownie kończy się błędem zamiast dodaniem orbitalu.  
   **Poprawka:** określić n osobno dla centrów albo jawny wspólny wybór; przed dodaniem obsłużyć brak tablicowego Z. Zachować D17: bez średniej i bez cichego fallbacku. Generator musi jawnie używać `method="clementi"` — domyślne API mendeleev używa Slatera ([źródło](https://mendeleev.readthedocs.io/en/stable/_modules/mendeleev/models.html#Element.zeff)).

5. **[WAŻNE] Próg 20% maksimum może ponownie usunąć fazę.**  
   **Dowód:** [PLAN:1143](/D:/Programming/Python/manim/manim-ssp/PLAN.md:1143) kopiuje maksimum próbek DS ([HydrogenicOrbital.cpp:269](/D:/STUDIA/Fizyka/02_Master-Studies/Defect-Studio-mgr/src/Domain/Electronic/HydrogenicOrbital.cpp:269)). Obliczenie OURS: dla 2s największa amplituda ujemna wynosi **13,53%** maksimum przy jądrze. W pudełku ±4 Å dla C 2s zmiana 48³→49³ zmienia próg 20% z **0,211 na 0,598** przez trafienie w jądro.  
   **Skutek:** znikający płat i skoki wyglądu podczas zmiany rozdzielczości.  
   **Poprawka:** ustalić stałe odniesienie maksimum dla podglądu; dodać test 2s/3s i dokładnego zgłoszenia σ3p. Dostępny już próg prawdopodobieństwa z F2c zachować jako świadomą alternatywę.

6. **[WAŻNE] „Bez migracji” nie zachowuje wyglądu istniejących rekordów.**  
   **Dowód:** stare wartości to próg 0,1 i krycie 0,55 ([structure.py:60](/D:/Programming/Python/manim/manim-ssp/src/physics_manim/gl/structure.py:60)); nowe to 20%, 0,75 i 48³. DS ma odmienne domyślne obiekty ([RendererWindowState.hpp:228](/D:/STUDIA/Fizyka/02_Master-Studies/Defect-Studio-mgr/src/Renderer/RendererWindowState.hpp:228)).  
   **Skutek:** stary YAML bez jawnego stylu renderuje się inaczej; nowe presety s–f nie zastępują też całego zakresu dowolnych l z D17.  
   **Poprawka:** określić kompatybilność starych kindów, zachować edycję ich rzeczywistych pól i dodać regresję F2a–F2d/NV. Przy przełączeniu na `iso_fraction` usuwać nadrzędny absolutny `isovalue`.

7. **[WAŻNE] PBC gubi kontrakt tożsamości potrzebny pomiarom.**  
   **Dowód:** [PLAN:1195](/D:/Programming/Python/manim/manim-ssp/PLAN.md:1195) mapuje klik obrazu na źródłowy site, ale pomiary wymagają `(site, shift)`. Obecny [Viewport.hit():241](/D:/Programming/Python/manim/manim-ssp/src/physics_manim/studio/viewport.py:241) zwraca samo ID. DS ma osobny przełącznik **Periodic bonds**, a domknięcie atomami tylko w podglądach tworzenia ([ViewportToolbars.cpp:442](/D:/STUDIA/Fizyka/02_Master-Studies/Defect-Studio-mgr/src/Presentation/Panels/ViewportToolbars.cpp:442), [CrystalStructurePreviewWindow.cpp:35](/D:/STUDIA/Fizyka/02_Master-Studies/Defect-Studio-mgr/src/Renderer/CrystalStructurePreviewWindow.cpp:35)).  
   **Skutek:** pomiar site→jego obraz może dać zero zamiast długości komórki.  
   **Poprawka:** zachować pełny hit niezależnie od zaznaczenia źródła; rozdzielić przełączniki wiązań i obrazów. Nowe domknięcie oznaczyć jako świadome rozszerzenie DS. Dziedziczenie maski źródła jest zgodne z D24.

8. **[WAŻNE] Budżet 33 ms potrzebuje pełnego scenariusza i polityki cache.**  
   **Dowód:** [PLAN:1152](/D:/Programming/Python/manim/manim-ssp/PLAN.md:1152). Lokalnie sam meshing zapisanych próbek 24³/32³/48³/64³ zajmował około **9,5/15,4/30,9/62,9 ms**. Port pętli DS po 9292 trójkątach kosztował **130 ms**, wersja NumPy **0,77 ms** ([DS picking:426](/D:/STUDIA/Fizyka/02_Master-Studies/Defect-Studio-mgr/src/Renderer/Scene/SceneOrbitalGeometry.cpp:426)).  
   **Skutek:** cache sam nie zapewni 30 FPS; niski próg może wyjść poza zapamiętane pudełko ([OURS:218](/D:/Programming/Python/manim/manim-ssp/src/physics_manim/gl/structure.py:218)).  
   **Poprawka:** wektoryzowane picking, aktualizacja tylko zmienionych orbitali, scalanie zdarzeń suwaka, rozszerzanie bounds. Zdefiniować orbital/e, zakresy suwaków, rozdzielczość, sprzęt oraz osobny limit reakcji po puszczeniu.

9. **[WAŻNE] Obrys pomija zapis głębi i kolejność przebiegów.**  
   **Dowód:** [PLAN:1250](/D:/Programming/Python/manim/manim-ssp/PLAN.md:1250) wymienia tylko test głębi; DS wyłącza zapis głębi i przywraca stan ([OpenGlRendererBackend.cpp:2583](/D:/STUDIA/Fizyka/02_Master-Studies/Defect-Studio-mgr/src/Renderer/OpenGl/OpenGlRendererBackend.cpp:2583)). `replace_shader_code` istnieje, ale nie zarządza tym stanem.  
   **Skutek:** sama eliminacja przednich fragmentów nie gwarantuje poprawnego zasłaniania. Sylwetka 2D nie spełnia wymagań dla wklęsłych orbitali.  
   **Poprawka:** najpierw mały PoC: kolejność shell/body, depth-write off, winding, 2 px przy zoomie i przywracanie stanu. Nie zatwierdzać automatycznie fallbacku 2D.

10. **[WAŻNE] D27 obiecuje więcej niż zakres E2–E4.**  
    **Dowód:** uwaga 6 obejmuje płaszczyzny/strzałki, ale [PLAN:1282](/D:/Programming/Python/manim/manim-ssp/PLAN.md:1282) je odkłada. Orbitale DS są wybierane także w trybach z `pickLabels`, czyli Ctrl+3/4/5 ([ViewportSceneOrbitalInteraction.cpp:30](/D:/STUDIA/Fizyka/02_Master-Studies/Defect-Studio-mgr/src/Presentation/Panels/ViewportSceneOrbitalInteraction.cpp:30)); plan wymienia tylko „Wszystko”.  
    **Skutek:** akceptacja „uwagi 1–10 spełnione” byłaby fałszywa.  
    **Poprawka:** jawna macierz typ×tryb×klik/ramka/koło i lista zaakceptowanych odroczeń. Nie budować adapterów nieistniejących obiektów na zapas — D22.

11. **[WAŻNE] Transformacje i pomiary mają nieopisane odstępstwa od DS.**  
    **Dowód:** [PLAN:1204](/D:/Programming/Python/manim/manim-ssp/PLAN.md:1204) zawsze zaczyna cykl od Global; DS zaczyna od wybranej orientacji ([ModalTransform.cpp:264](/D:/STUDIA/Fizyka/02_Master-Studies/Defect-Studio-mgr/src/Renderer/Scene/ModalTransform.cpp:264)). Brakuje orbitalnego scale, obrotu/skali etykiet i zatwierdzania uchwytu puszczeniem. DS A działa globalnie, F dotyczy wyrównanych etykiet odległości ([RendererLayer.cpp:2389](/D:/STUDIA/Fizyka/02_Master-Studies/Defect-Studio-mgr/src/Renderer/RendererLayer.cpp:2389)).  
    **Skutek:** skróty wyglądają znajomo, ale zachowują się inaczej.  
    **Poprawka:** dopisać dokładne reguły, zakres „wszystkie” pomiarów, trzy kliknięcia kąta oraz testy modyfikatorów i zerowych ramion.

12. **[WAŻNE] D29 i równoległe pakiety wymagają wspólnego kontraktu wcześniej.**  
    **Dowód:** [PLAN:1101](/D:/Programming/Python/manim/manim-ssp/PLAN.md:1101) równolegli zmiany tych samych `config/style/document/viewport/Structure`; E3 dodatkowo konsumuje etykiety E4. Obecne `restore()` usuwa wszystkie edycje site’u ([document.py:139](/D:/Programming/Python/manim/manim-ssp/src/physics_manim/studio/document.py:139)), a `Structure.commit()` usuwa orbitale zmienionych site’ów ([structure.py:759](/D:/Programming/Python/manim/manim-ssp/src/physics_manim/gl/structure.py:759)).  
    **Skutek:** konflikty semantyczne mimo poprawnego merge; restore może cofać ruch, a film tracić orbitale.  
    **Poprawka:** najpierw rekordy/walidacja/serializacja i właściciel integracji; potem niezależne UI. Dopisać zachowanie move+restore, zmian źródła, kotwic, masek i pomiarów. Rozszerzenie v1 samo w sobie nie przeczy D18.

13. **[DROBNE] Poprawić deklaracje domyślnych i akceptację wizualną.**  
    **Dowód:** DS domyślnie wybiera **Style**, nie Category ([ElementCatalogPanel.hpp:57](/D:/STUDIA/Fizyka/02_Master-Studies/Defect-Studio-mgr/src/Presentation/Panels/ElementCatalogPanel.hpp:57)); Category jest tu życzeniem użytkownika. [SPEC:120](/D:/Programming/Python/manim/manim-ssp/SPEC.md:120) nadal nazywa `ends` domyślnym, choć niżej ustala gradient.  
    **Skutek:** sprzeczne kryteria portu.  
    **Poprawka:** usunąć stare sformułowanie; dodać oczekiwane zrzuty, DPI, wąski viewport i test zainstalowanych assets. API tekstur istnieje w 1.93 ([stub:572](/D:/Programming/Python/manim/manim-ssp/.venv/Lib/site-packages/imgui_bundle/hello_imgui.pyi:572), [dokumentacja](https://pthom.github.io/hello_imgui/book/doc-api/)); własny loader jest zbędny.

Zweryfikowałem: CLAUDE.md, wskazany diff i obie analizy; odpowiednie źródła OURS/DS, testy regresyjne oraz lokalne wersje bibliotek; harmoniki, progi i czasy CPU w pamięci. Gradient, Category ograniczone do tabeli, wielokrotne dodawanie i per-atom Z są zasadniczo dobrze ukierunkowane. D6 pozostaje zachowane; D19 nie wymaga teraz portowania 3D do CE — wspólna fizyka i film GL wystarczają.

Nie zmieniałem plików ani nie otwierałem `examples/data/nacl.yaml`. Nie uruchamiałem testów ani GUI/GPU; wygląd obrysów, przezroczystość i pełne 33 ms pozostają niepotwierdzone.

### Co weszło do kodu i planu

Wszystkie 13 przyjęte; sekcja F6e przepisana, SPEC poprawiony:

- **#1** Rekord `preset` ma `centers`: zakotwiczone (`site`, `shift`) albo swobodne (`position`).
  Odczepienie checkboxem albo G; reguły zmiany liczby centrów jak DS `centerB`.
- **#2** Jawna tabela płatków z m (nasze +1 = p_x, −1 = p_y, jak w DS); sp² presetu w xz jak
  w DS przez obrót, `hybrids()` bez zmian.
- **#3** Znaki i normy z `bond_orbitals` (metryka overlapu); rama DS jako `normal`; hybrydy
  wiązania skierowane do siebie; `phase_flipped` neguje ψ także w `Combination`.
- **#4** n i Z osobno dla każdego centrum, n podnoszone do minimum presetu; bez uśredniania
  (D17, odstępstwo od DS opisane); pole „Z dla powłok spoza tablicy” w menu i pozycje wyłączone
  z podpisem; generator tablicy z jawnym `method="clementi"`.
- **#5** Domyślnie `iso: enclosed 0.9` (F2c) zamiast 20% maksimum DS; tryb `fraction` z
  odniesieniem na stałej siatce; testy 2s/3s i σ 3p z ankiety.
- **#6** Stare rodzaje rekordów zachowują wygląd (0,1, 0,55, 0,12 Å); panel edytuje ich
  prawdziwe pola; regresja pikseli F2a–F2d i NV⁻; zmiana trybu usuwa bezwzględne `isovalue`.
- **#7** Trafienie zwraca `(site, shift)`, zaznaczenie trzyma kolejność trafień z obrazami;
  osobne przełączniki „Periodic bonds” (DS) i „Periodic images” (świadome rozszerzenie DS).
- **#8** Scenariusz pomiaru (NaCl 64, trzy presety, rozdzielczość 48, ten komputer), cele
  p95 ≤ 33 ms w trakcie i ≤ 300 ms po puszczeniu; wektoryzowane trafianie, tylko zmieniony
  orbital, ostatnia wartość suwaka w klatce, rosnące pudełko.
- **#9** E5 zaczyna się od próby (kolejność, zapis głębi, nawinięcie, 2 px przy zoomie); bez
  automatycznego wariantu 2D — przy porażce pytam prelegenta.
- **#10** Macierz typ × tryb zaznaczania (orbitale w Ctrl+3/4/5 jak `pickLabels`); płaszczyzny
  i strzałki jawnie poza F6e, do decyzji prelegenta.
- **#11** Cykl osi od orientacji z paska jak w DS; zatwierdzanie puszczeniem uchwytu; obrót
  i skala etykiet; A globalnie, F tylko wyrównane odległości; zakres „wszystkie”; trzy
  kliknięcia kąta; brak S dla orbitali opisany jako odstępstwo.
- **#12** Nowy pakiet EK (kontrakty, jeden właściciel) przed UI; „Restore” zdejmuje wakancję
  i podstawienie, „Reset position” przesunięcie; `Structure.commit` przelicza orbitale
  przesuniętych site'ów; integracja `app.py`/`viewport.py` u mnie.
- **#13** Category opisane jako życzenie prelegenta (DS: Style); usunięte „domyślne pakietu”
  przy `ends` w D23; akceptacja z DPI 150%, wąskim widokiem i testem zasobów w pakiecie.

## Runda 22 — codex, 2026-11-11: kod F6e E0–E4

Recenzent: `codex exec -s read-only`. Zakres: `git diff 8cc6560..971fcf9` — podział `app.py`
(E0), kontrakty danych (EK), orbitale jako obiekty sceny DS (E1), paski, tryby zaznaczania
i obrazy periodyczne (E2a/E2b), gizmo i modalne G/R/S (E3), pomiary w Studio i filmie (E4)
oraz commit poprawek 971fcf9. E5 poza zakresem. Odpowiedź poniżej bez zmian.

1. **[WAŻNE] Zmiana modelu z obrazami PBC przerywa animację albo pozostawia nieaktualne obrazy.** Dowód: `src/physics_manim/gl/structure.py:1009`, `:1050`. Dla konfiguracji z `examples/data/nacl.vasp`, `Structure.from_config(c, periodic_images=True)` i przesunięcia site’u 0 o `(0.2, 0.3, 0.4)`, wywołanie `replace_model()` kończy się `KeyError: (0, 23, (0, -1, 0))`: zbiór starych wiązań zawiera klucze pominięte przy budowie widoku z obrazami. Przy `periodic_bonds=False` operacja przechodzi, ale po `commit()` źródło przesuwa się o zadany wektor, a obraz `(0, (0,0,1))` pozostaje na miejscu — zmiana jego środka wynosi tylko około `10⁻⁷`. Konsekwencja: film z obrazami może się przerwać albo pokazywać sprzeczne pozycje tego samego atomu. Poprawka: uwzględnić faktycznie istniejące wiązania oraz aktualizować obrazy i ich wiązania w transakcji zmiany modelu.

2. **[WAŻNE] Ramka i koło nie realizują macierzy zaznaczania E2.** Dowód: `src/physics_manim/studio/app.py:684`. `select_region()` przegląda wyłącznie `structure.atoms` i `structure.bonds`; pomija orbitale, etykiety i obrazy atomów. Dodatkowo wywołanie z `mode="replace"` oraz pustym obszarem pozostawia wcześniejsze `orbital_selection=['outside']` i `label_selection={'outside'}`. Konsekwencja: Ctrl+3/4/5 działa inaczej dla kliknięcia i zaznaczenia obszarem; zastąpienie zaznaczenia może pozostawić obiekty pod późniejsze Delete lub transformację. Poprawka: objąć istniejące typy wspólną operacją zaznaczania obszarem i czyścić wszystkie zastępowane zaznaczenia.

3. **[WAŻNE] Wpisana translacja Lattice używa długości w Å zamiast ułamka wektora komórki.** Dowód: `src/physics_manim/studio/gizmo.py:361`. Dla bazy `diag(4,3,5)`, orientacji Lattice, więzu X i tekstu `1/8`, `evaluate_transform()` zwraca `(0.125,0,0)`, zamiast `(0.5,0,0)`. DS używa surowego wektora komórki: `ModalTransform.cpp:143`; `latticeUnits` jest domyślnie włączone (`ModalTransform.hpp:117`). PLAN nie opisuje odstępstwa. Konsekwencja: znany z DS ruch o ułamek komórki daje inną pozycję. Poprawka: w numerycznej translacji Lattice stosować wektor komórki bez normalizacji.

4. **[WAŻNE] Starszych rekordów orbitalnych nie można edytować zgodnie z zaakceptowanym planem.** Dowód: `src/physics_manim/studio/orbital_panel.py:167`, `:255`. Po zaznaczeniu rekordu `Hydrogenic` panel wywołuje `legacy_fields()`, które wszystkie pola, w tym `n`, `l`, `m` i `z_eff`, rysuje wyłącznie przez `text_disabled()`. Konsekwencja: użytkownik istniejącego YAML nie może zmienić tych parametrów w Studio, choć EK.2 wymaga ich edycji; tylko kierunek i partner miały pozostać do odczytu. Poprawka: dodać kontrolki rzeczywistych pól starszych rekordów, korzystające z istniejącej transakcji dokumentu.

5. **[WAŻNE] Walidacja presetów przepuszcza brak wymaganego Z.** Dowód: `src/physics_manim/core/config.py:547`. Konfiguracja z `PresetOrbital('d', 'd', (OrbitalCenter(site=0),))` na Na z `nacl.vasp` przechodzi `validate()`. Następne `orbitals_from_config(c, c.structure())` zgłasza `ValueError: no tabulated Z_eff for Na 3d; supply Z explicitly`. Konsekwencja: dokument uznany za poprawny i dopuszczony do zapisu nie nadaje się do renderowania; zabezpieczenie menu nie chroni wejścia YAML/Python. Poprawka: podczas walidacji sprawdzać dostępność wymaganych podpowłok Z dla każdego centrum presetu.

6. **[DROBNE] Dojście suwakiem krycia do 1 przebudowuje siatkę.** Dowód: `src/physics_manim/gl/structure.py:862`. Dla presetu s zmiana `opacity=0.9 → 1.0` przez `update_orbitals()` wywołuje `signed_mesh()` jeden raz i zastępuje obiekt siatki. Przyczyną jest `opacity < 1` w kluczu geometrii. Konsekwencja: pełny zakres suwaka narusza wymaganie E1 „zmiana krycia bez nowej siatki” i wykonuje zbędny meshing. Poprawka: aktualizować sorter przezroczystości niezależnie od geometrii.

Zweryfikowałem i potwierdziłem:

- `move → vacancy → restore` zachowuje przesunięcie; `reset_positions` przywraca pozycję źródłową.
- Pomiar site’u 0 do jego obrazu `(1,0,0)` daje `11.28 Å`; rekord przechodzi serializację i odczyt w pamięci.
- Dwa wybrane atomy dają dwa jednoośrodkowe orbitale.
- `Move(site=True)`, bool w przesunięciu centrum i pomiar zerowej długości są odrzucane.

Nie zmieniałem plików. Nie uruchamiałem pełnego zestawu testów, okna ani renderowania GPU; zgodność pikseli Studio–film i budżet 33 ms pozostają niepotwierdzone. `uv run` blokował dostęp do cache, więc reprodukcje wykonałem interpreterem `.venv`, zastępując dyskowy cache Manima atrapą w pamięci.
### Co weszło do kodu i planu

Wszystkie 6 przyjęte; poprawki napisał codex (`workspace-write`, gałąź `f6e-r22`), każda
z testem regresji, który najpierw odtworzył błąd (`tests/test_round22.py`, 26 testów):

- **#1** `Structure.replace_model` bierze tylko istniejące wiązania; obrazy i ich wiązania
  przebudowuje w transakcji, a `_Change`/`MoveHideVolume` je animują. Test także na komórce
  skośnej.
- **#2** `select_region` jednym torem obejmuje atomy, obrazy, wiązania, orbitale, etykiety,
  osie i obszary według `can_select`; tryb „replace” czyści każde zaznaczenie.
- **#3** Wpisana translacja w orientacji Lattice mnoży surowy wektor komórki (DS
  `latticeUnits`); test macierzy więzów poprawiony.
- **#4** Panel edytuje prawdziwe pola starszych rekordów (site, n, l, m, Z, hybryda,
  antibonding, normal, wyrazy kombinacji) przez transakcje dokumentu; kierunek i partner tylko
  do odczytu.
- **#5** Walidacja presetu sprawdza Z każdego centrum (`OrbitalCenter.charge`, wspólne
  z resolverem); `preset_subshells` przeniesione do `core/config.py`.
- **#6** Krycie poza kluczem geometrii; sortowanie przezroczystości przestawiane w `paint`.

Po scaleniu (233f1fc, 70c1fa7) lokalnie: 1007 testów przechodzi (w sandboksie codex 5 testów
padło na dostęp do MiKTeX).

## Runda 23 — codex, 2026-11-11: kod F6e E5 i status w PLAN

Recenzent: `codex exec -s read-only`. Zakres: commit 0c10763 (obrys zaznaczenia: `studio/selection.py`,
`viewport.py`, `overlays.py`, `measure.py`, testy, profil) oraz status E5 w PLAN (c285b42).
Odpowiedź poniżej bez zmian.

1. **[WAŻNE] Obrys wiązania `line + dashdot` pomija wszystkie kreski.** Dowód: `src/physics_manim/studio/viewport.py:205–228`. Dla `SceneConfig(source=Source.from_file("examples/data/nacl.vasp"))` i `set_style(config, "bonds", ["default"], shape="line", pattern="dashdot")` pierwsze widoczne wiązanie zawiera **3 linie i 3 powierzchnie kropek**, ale zaznaczenie tworzy tylko **3 powłoki kropek**. Obecność choć jednej powierzchni blokuje gałąź tworzącą otoczki linii. Konsekwencja: zaznaczone wiązanie ma niepełny obrys; status „Zakres jak w punkcie 2” w `PLAN.md:1380` jest zbyt szeroki. Poprawka: zbierać powierzchnie oraz otoczki odcinków `Line` niezależnie; dodać przypadek mieszanego wzoru.

2. **[WAŻNE] Testy integracji przechodzą przy całkowicie wyłączonym rozszerzeniu obrysu.** Dowód: `tests/test_studio_selection.py:31`, `:67`, `:112`, `:123`. W próbie mutacyjnej podmieniłem wyłącznie w pamięci `float offset = 2.0 * pixel_size * gl_Position.w;` na `float offset = 0.0;`. Nadal przeszły testy cyklu zaznaczenia i eksportu, przebudowy, nawinięcia oraz obu wariantów wireframe/line na NaCl. Porównanie całego obrazu wykrywa zmianę również przez półprzezroczysty orbital, więc nie dowodzi istnienia brzegu atomu ani wiązania. Konsekwencja: regresja usuwająca podstawową funkcję E5 pozostaje zielona. Poprawka: testować oddzielnie nieprzezroczysty atom i wiązanie, mierząc złote piksele poza sylwetką oraz szerokość brzegu przy dwóch zoomach.

3. **[DROBNE] Wartość p95 w statusie PLAN nie ma potwierdzenia we wskazanych wynikach.** Dowód: `PLAN.md:1386` podaje **8,2 ms** dla NaCl 64, wszystkich zaznaczonych atomów i obrotu. `reports/F6e-E5-profile.txt:13` oraz tabela w `reports/F6e-E5-trial.md` podają **15,79 ms** dla tej fazy. Nie znalazłem zapisu pomiaru 8,2 ms. Konsekwencja: podanego wyniku na `dev` nie można zweryfikować na podstawie raportu; oba wyniki mieszczą się jednak w progu akceptacji. Poprawka: dołączyć surowy pomiar z `dev` albo wpisać udokumentowane 15,79 ms.

Zweryfikowałem i potwierdziłem:

- Reprodukcje uruchomiłem interpreterem `.venv`, z cache Manima zastąpionym pamięcią.
- Na NaCl przechodzą oryginalne testy cyklu zaznaczenia, usuwania powłok, eksportu PNG, przebudowy i ukrycia.
- Zmiana izowartości, przesunięcie site’u i zmiana promienia odświeżają odpowiednie powłoki; wyłączenie obrazów periodycznych usuwa ich powłoki.
- Powłoka orbitalu współdzieli indeksy także po aktualizacji sortowania przezroczystości przy obrocie kamery.
- Przywracanie depth mask działa dla obu stanów początkowych, również po wyjątku. Test odcienia 45% i obrysu etykiety przechodzi.
- Przeczytałem wskazane shadery i ścieżki renderowania DS. Oddzielenie powłok od `Structure`, wyłączenie ich w eksporcie i opis przybliżenia etykiet odpowiadają kodowi.

Nie zmieniałem plików. Nie uruchamiałem pełnej suity ani profilu okna; nie potwierdziłem wizualnie 150% DPI, wszystkich wklęsłych orbitali ani projekcji ortograficznej. Nie odtworzyłem kolizji identyfikatorów po GC — nie zgłaszam jej jako udowodnionego defektu.
### Co weszło do kodu i planu

Wszystkie 3 przyjęte:

- **#1** `Viewport.set_selection` zbiera powłoki powierzchni i otoczki odcinków `Line`
  niezależnie (kropki i kreski wzoru dashdot). Test: każdy wzór linii daje tyle powłok, ile
  kawałków ma wiązanie. Poprawka codex (f9c1185).
- **#2** Nowe testy pikselowe: nieprzezroczysty atom i wiązanie bez orbitalu, złote piksele poza
  sylwetką, szerokość brzegu 1,5–2,5 px przy zoomie 1 i 0,65. Mutacja `offset = 0.0` daje 4/4
  porażki (`reports/F6e-E5-r23.md`).
- **#3** PLAN i strona postępów podają udokumentowane 15,8 ms (`reports/F6e-E5-profile.txt`)
  zamiast niezapisanego pomiaru 8,2 ms.

Po scaleniu (c6a79db) lokalnie: 1029 testów przechodzi.

## Runda 24 — codex, 2026-11-11: D30 (Slater), plan F6f i F2e

Recenzent: `codex exec -s read-only`. Zakres: commit 9eaf740 — decyzja D30, sekcje PLAN F6f i F2e,
odpowiedzi ankiety F6e. Odpowiedź poniżej bez zmian.

1. **[WAŻNE] Slater nie gwarantuje prostego σ*, a diagnoza Cl–Na miesza dwa różne efekty.**  
   Dowód: `docs/surveys/f6e.md:77` przypisuje niesymetryczność i pierścienie węzłowi 3p. Tymczasem centra Cl–Na mają różne Z, co zgodnie z D17 daje niesymetryczne funkcje także dla Slatera. `PLAN.md:1448` sprawdza tylko płaszczyznę środkową homojądrowego Cl–Cl. Dodatkowo brak węzłów radialnych AO nie oznacza braku dodatkowych powierzchni węzłowych MO: dla osiowego Slaterowskiego p mamy \(f(t)\propto t|t|^{n-2}e^{-\zeta|t|}\), a antywiążąca suma dwóch p może mieć dodatkowe zera wskutek interferencji.  
   Konsekwencja: implementacja może przejść akceptację, zachowując wygląd będący powodem zgłoszenia.  
   Poprawka: rozdzielić usunięcie węzłów radialnych AO od asymetrii heterojądrowej i węzłów interferencyjnych. Dodać odbiór przypadku Cl–Na z ankiety oraz przekroje ψ ze znakiem, z podanymi n, Z, odległością i progiem.

2. **[WAŻNE] Plan nie obejmuje zmiany metryki overlapu wymaganej przez Slatera.**  
   Dowód: `quantum_chem.py:456–475` przy wspólnym centrum, l, m i Z zakłada ortogonalność różnych n oraz jednostkowy overlap tego samego n. To własność bazy wodoropodobnej, nie ogólnych STO. `Combination` korzysta z tego skrótu w `orbitals_from_config()`. F2e nie wymienia jego zmiany.  
   Konsekwencja: np. kombinacja Slaterowskich 1s i 2s z tym samym Z zostanie znormalizowana przy błędnym założeniu zerowego overlapu. Mieszane modele przy identycznych liczbach kwantowych mogą zostać uznane za identyczną funkcję.  
   Poprawka: dopisać model radialny do tożsamości `AtomicOrbital`, kluczy cache i warunków skrótów analitycznych. Wymagać testów overlapu oraz normalizacji kombinacji STO–STO i STO–hydrogenic.

3. **[WAŻNE] Brakuje konwencji faz dla Slaterowskich hybryd.**  
   Dowód: `hybrid()` mnoży s przez \((-1)^{n-1}\), a p przez \((-1)^{n-2}\), kompensując znaki zewnętrznych płatów funkcji Laguerre’a. Slaterowskie dodatnie R nie mają tych zmian znaku. F2e określa normalizację, lecz nie zastępuje tej reguły.  
   Konsekwencja: proste podłączenie nowego R odwróci duży płat hybrydy względem żądanego kierunku; wpłynie również na presety wiązań z hybryd.  
   Poprawka: określić fazę STO i zależną od modelu konwencję współczynników. Dodać test kierunku dużego płata sp/sp²/sp³ oraz konstruktywnego składania hybryd skierowanych ku sobie.

4. **[WAŻNE] Kontrakt pola `radial` nie rozstrzyga kombinacji ani znaczenia „tej samej części radialnej”.**  
   Dowód: D30 mówi o rekordach orbitali ogólnie, natomiast `PLAN.md:1443–1446` wylicza cztery rodzaje bez `Combination` i wymaga „tej samej części radialnej na obu centrach”. D17 wymaga osobnych n i Z; hybrydy mają dodatkowo osobne Z dla s i p.  
   Konsekwencja: implementer może ujednolicić parametry centrów wbrew D17 albo propagować `radial` z kombinacji do jej składników, zmieniając również stare rekordy.  
   Poprawka: zapisać, że wspólny jest **wybór modelu**, przy zachowaniu osobnych parametrów podpowłok i centrów. Określić, czy `Combination` dopuszcza mieszane modele i dziedziczy funkcje składników bez nadpisywania. Dodać jawne domyślne `hydrogenic` również dla konstruktorów Python oraz test zapisu–odczytu nowego orbitalu przy innych ustawieniach użytkownika.

5. **[WAŻNE] Naprawa R dla atomów nie ma określonej semantyki.**  
   Dowód: `PLAN.md:1432` wymaga naprawy obrotu atomów, lecz wcześniejszy kontrakt E3 (`PLAN.md:1325`) przewiduje dla atomów wyłącznie G. F6f nie określa, czy R obraca pozycje grupy wokół pivota, ani co robi przy pojedynczym atomie i pivocie „każdy osobno”.  
   Konsekwencja: poprawne zachowanie bez widocznego przesunięcia może zostać uznane za błąd; implementacje klawiatury i gizma mogą się rozjechać.  
   Poprawka: rozszerzyć kontrakt E3 o obrót pozycji atomów, zasady pivota, zapis jako `move`, aktualizację kotwic i wiązań oraz jedno undo. Testować grupę co najmniej dwóch atomów.

6. **[DROBNE] Kryteria F6f nie określają powtarzalnego pomiaru ani zakresu ustawień.**  
   Dowód: F6f wymaga p95 ≤ 33 ms bez podania sceny, liczby orbitali, zakresu Z, rozdzielczości i sposobu pomiaru. Nie określa też jakości końcowego przeliczenia po przeciąganiu. „Rozmiar etykiet” nie rozstrzyga relacji ze stylem zapisanym w scenie; samo „drugi przypadek” nie wskazuje przypadku.  
   Konsekwencja: wynik wydajności i poprawność ustawień zależą od interpretacji wykonawcy.  
   Poprawka: wskazać scenariusz pomiarowy i drugi przypadek, wymaganie pełnej jakości po puszczeniu suwaka oraz pierwszeństwo ustawień wobec stylu projektu. Dodać odbiór trwałości ustawień po restarcie.

7. **[DROBNE] D30 pozostawia wzór bez jednostek i nie aktualizuje jawnie D17 oraz odstępstwa D27.**  
   Dowód: D30 podaje \(e^{-Zr/n}\), podczas gdy API przyjmuje r w Å i używa promienia Bohra. D17 nadal bezwarunkowo określa część radialną jako wodoropodobną. F2e odsyła do D30, lecz nie nazywa zmiany odstępstwem od DS wymaganym przez D27.  
   Konsekwencja: literalna implementacja wzoru w jednostkach API daje błędną skalę, a dokument zawiera sprzeczne wskazówki.  
   Poprawka: podać \(R=N r^{n-1}e^{-\alpha r}\), \(\alpha=Z_\mathrm{eff}/(na_0)\), \(N=(2\alpha)^{n+1/2}/\sqrt{\Gamma(2n+1)}\). Dodać wyjątek D30 w D17 i jawne odstępstwo od DS w PLAN.

Zweryfikowałem i potwierdziłem:

- **W obecnych danych repo nie ma podwójnego dzielenia przez n.** Generator wywołuje `mendeleev.zeff(method="clementi")`; ta metoda zwraca ładunek jądra minus stałą ekranowania, nie wykładnik ζ. Zatem C 2p: Z_eff = 3,1358 daje ζ = 1,5679 w jednostkach atomowych. Bezpośrednio tablicowanych wykładników ζ nie wolno dzielić ponownie. Potwierdza to [kod źródłowy mendeleev](https://raw.githubusercontent.com/lmmentel/mendeleev/master/mendeleev/models.py).
- Wskazany `HydrogenicOrbital.cpp` DS stosuje funkcję Laguerre’a i skalę \(Z/(na_0)\). Slater stanowi zmianę modelu względem DS.
- Reguła „brak pola w YAML = hydrogenic” pozwala zachować stare sceny; wymaga konsekwentnego zachowania również w API, serializacji i metryce.
- F6f zawiera zadania odpowiadające zgłoszeniom o ikonach, etykietach, rzutowaniu, obrocie, obrysie, wydajności Z, podpowiedziach i ustawieniach.

Nie modyfikowałem plików ani nie uruchamiałem testów i renderów. Wydajność oraz wizualny efekt proponowanego Slatera pozostają niezweryfikowane.
### Co weszło do planu

Wszystkie 7 przyjęte:

- **#1** F2e ma osobny odbiór przypadku z ankiety (σ* Cl 3p – Na 3p, Z = 2,5, 2,82 Å, iso 0,79):
  przekroje ψ ze znakiem, oba modele; asymetria heterojądrowa zostaje, interferencyjne zera
  opisane i pokazane prelegentowi.
- **#2** `radial` w tożsamości `AtomicOrbital`, kluczach cache i skrótach overlapu; overlap
  STO–STO i STO–wodoropodobny liczony; testy normalizacji kombinacji.
- **#3** Fazy hybryd zależne od modelu (bez czynników (−1)^… dla Slatera); test kierunku dużego
  płata i konstruktywnego składania.
- **#4** D30: wspólny wybór modelu, osobne n i Z (D17); `Combination` bez pola `radial`,
  składniki z własnymi modelami; jawne `hydrogenic` także w konstruktorach Python.
- **#5** Kontrakt E3 rozszerzony: R obraca pozycje atomów wokół pivota jako `move`, S skaluje
  odległości; przy jednym atomie lub pivocie „każdy osobno” bez zmiany i komunikat.
- **#6** F6f: scenariusz pomiaru Z (NaCl 64, p/σ*/sp³, 96, Z 1 → 8), pełna jakość ≤ 300 ms po
  puszczeniu, drugi przypadek `water.xyz`, trwałość ustawień, styl sceny przed ustawieniem.
- **#7** D30 z jednostkami (α = Z_eff/(n·a₀), N = (2α)^(n+½)/√Γ(2n+1)); wyjątek w D17;
  odstępstwo od DS opisane.

F2e i F6f pracowały już na wersji sprzed rundy — poprawki trafiają do nich zadaniem
uzupełniającym po zakończeniu.

## Runda 25 — codex, 2026-11-11: kod F2e i F6f

Recenzent: `codex exec -s read-only`. Zakres: commity 5ba72c5 (F2e), cc103c4 i 2fbf019 (F6f).
Odpowiedź poniżej bez zmian.

1. **[WAŻNE] Poprawka shadera Studio przedostaje się do filmowego `Structure`.**  
   Dowód: [`viewport.py:280`](/D:/Programming/Python/manim/manim-ssp/src/physics_manim/studio/viewport.py:280) modyfikuje `shader_code_replacements` w miejscu. Kopie geometrii z `_unit()` współdzielą ten słownik. Na `water.xyz`: utworzenie filmowego `Structure`, następnie `Viewport.show(config); render()` zmienia również słownik wcześniej utworzonego filmu. Nowy film też zawiera `studio_orthographic`. Po `view.camera.capture(film)` uniform programu wynosi **1.0**, mimo że film nie definiuje tego uniformu.  
   Konsekwencja: film dostaje niedozwoloną poprawkę Studio; w użytym kontekście GL renderuje się ortograficznie zamiast perspektywicznie.  
   Poprawka: przed dodaniem podmian skopiować słownik na każdym mobjectcie Studio. Testować zarówno istniejący, jak i nowy film oraz render w tym samym kontekście.

2. **[WAŻNE] Kombinacja Slaterowskich 1s i 2s nie daje się obliczyć.**  
   Dowód: [`quantum_chem.py:499`](/D:/Programming/Python/manim/manim-ssp/src/physics_manim/core/quantum_chem.py:499). Dla wspólnego centrum, `Z=1`, `l=m=0`, modeli Slatera i `n=1,2`, `overlap(a,b)` zgłasza: `the automatic grid would hold 11,390,625 points; pass a grid`. Całka radialna daje **0.48384982573494933**. Również `orbitals_from_config()` dla takich dwóch rekordów i `Combination(..., (("a",1),("b",1)))` kończy się wyjątkiem. Przypadek mieszany Slater–hydrogenic także zawodzi.  
   Konsekwencja: prawidłowe konfiguracje wymagane przez D30 nie działają; `Combination` nie pozwala przekazać sugerowanej siatki.  
   Poprawka: dla wspólnego centrum obliczać całkę radialną jednowymiarowo lub analitycznie, zachowując dokładną ortogonalność części kątowej.

3. **[WAŻNE] R obraca zaznaczone obrazy periodyczne wokół niewłaściwego pivota.**  
   Dowód: [`gizmo.py:279`](/D:/Programming/Python/manim/manim-ssp/src/physics_manim/studio/gizmo.py:279) pomija przesunięcia zapisane w `hits`. Dla `diamond.vasp`, zaznaczenia `(0,(0,0,0))`, `(1,(-1,0,0))` i `R Z 90` pivot wynosi **(0.445875,0.445875,0.445875)** zamiast **(-1.337625,0.445875,0.445875)**. Atom 0 trafia do około **(0.89175,0,0)** zamiast **(-0.89175,1.7835,0)**.  
   Konsekwencja: obrót grupy obejmującej granicę komórki zmienia inną geometrię niż zaznaczona; ten sam błąd dotyczy S.  
   Poprawka: liczyć pivot i transformację z pozycji zaznaczonych obrazów, a przy zapisie `Move` odjąć ich przesunięcia sieciowe. Sprzeczne transformacje kilku obrazów tego samego site’u należy odrzucać.

4. **[WAŻNE] Zgrubny podgląd nie usuwa kosztu normalizacji σ*.**  
   Dowód: [`structure.py:843`](/D:/Programming/Python/manim/manim-ssp/src/physics_manim/gl/structure.py:843) ogranicza próbkowanie powierzchni dopiero po rozwiązaniu orbitalu. Na `nacl.vasp`, z presetami Slatera p/σ*/sp³, `n=3`, rozdzielczością 96 i aktywnym `orbital_preview={"sigma"}`, kolejne zmiany Z pierwszego centrum σ* na **1.1, 1.2, 1.3, 1.4** kosztowały odpowiednio **388, 390, 393, 386 ms** dla `show()+render()` po rozgrzewce. Drugie centrum miało Z=1. Normalizacja nadal używa `_preset_grid()` liczącej około dwóch milionów punktów.  
   Konsekwencja: wymagany przypadek σ* nadal działa przy około 2–3 FPS, przekraczając próg 33 ms. Profil samych presetów p tego nie wykrywa.  
   Poprawka: objąć podglądem także obliczanie normalizacji pary; po puszczeniu przywrócić pełną dokładność. Mierzyć scenariusz p/σ*/sp³ zapisany w PLAN.

5. **[WAŻNE] Przezroczysty orbital całkowicie usuwa obrys widocznego atomu.**  
   Dowód: [`viewport.py:293`](/D:/Programming/Python/manim/manim-ssp/src/physics_manim/studio/viewport.py:293) rysuje orbitale przed powłokami zaznaczenia, pozostawiając ich głębokość w buforze. Na `water.xyz`, kamera 320×180, wysokość kadru 6, zaznaczony site 0: **98 złotych pikseli** obrysu. Po dodaniu na nim presetu Slatera s, `n=1`, `Z=0.5`, `opacity=0.1`: **0 złotych pikseli**.  
   Konsekwencja: atom prześwituje przez orbital, lecz jego zaznaczenie znika.  
   Poprawka: rozdzielić przebieg obiektów nieprzezroczystych, powłok i przezroczystych powierzchni; przezroczysty orbital nie powinien maskować obrysu jak ciało nieprzezroczyste.

6. **[WAŻNE] Ortograficzny podgląd pokazuje nieprawdziwy kadr filmu perspektywicznego.**  
   Dowód: domyślna ortografia z [`viewport.py:114`](/D:/Programming/Python/manim/manim-ssp/src/physics_manim/studio/viewport.py:114) nadal korzysta z prostokąta `film_frame()` wyznaczanego wyłącznie proporcjami obrazu. Przy domyślnej kamerze punkt **(6,0,5)** ma współrzędną ekranową x **0.84375** w ortografii, ale **1.74967** w perspektywie filmu: podgląd umieszcza go wewnątrz kadru, film poza nim.  
   Konsekwencja: komponowanie sceny według oznaczenia „film” może prowadzić do ucięcia obiektów w renderze.  
   Poprawka: zapewnić osobny podgląd perspektywicznej kamery filmu; prostokąta w ortografii nie przedstawiać jako wiarygodnej granicy filmu.

Zweryfikowałem i potwierdziłem:

- Normalizację Slatera: 63 całki dla n=1…6 i trzech Z, z tolerancją 1e−6.
- Domyślne `hydrogenic`, walidację i konwersję czterech rodzajów starszych rekordów oraz zgodność pikseli domyślnego modelu z jawnym `hydrogenic`.
- Rozdzielenie cache próbek według `radial`, płaszczyznę środkową homojądrowego σ* oraz zachowanie wrapperów shaderów po przebudowie diamentu i wody.
- Zgodność promieni z projekcją obróconej kamery w obu trybach.
- Uzupełnianie częściowych Preferences oraz powrót do ustawień domyślnych z komunikatem dla błędnej zawartości.
- Odrzucenie zerowego kierunku z, poprawny fallback dla współliniowych x/z i przywrócenie `depth_mask=True` po obrysie.

Nie zmieniłem plików. Nie uruchamiałem pełnego pytest ani ręcznego GUI; reprodukcje wykonałem przez `.venv\Scripts\python.exe -B`, ponieważ uv wymagał zapisu cache. Dyskowy cache Manima zastąpiłem wyłącznie w pamięci procesu.
### Co weszło do kodu

Wszystkie 6 przyjęte; poprawki codex (gałąź `f6f-r25`, bc8fae3), każda z testem regresji, który
najpierw odtworzył błąd (`tests/test_round25.py`, 17 testów):

- **#1** Kopia `shader_code_replacements` na każdym mobjectcie Studio; film (istniejący i nowy, ten
  sam kontekst GL) bez łatki rzutowania.
- **#2** Wspólne centrum: dokładna ortogonalność kątowa i kwadratura radialna 1-D; Slater 1s·2s
  przy Z = 1 = 0,48384982573494933; `Combination` takich rekordów działa.
- **#3** R/S na obrazach periodycznych: pivot z pozycji obrazów, `Move` minus przesunięcie sieci,
  sprzeczne obrazy jednego site'u odrzucone z komunikatem.
- **#4** Podgląd Z obejmuje normalizację par σ (siatka zgrubna, osobny cache jakości); szybszy
  mesher (aktywne kostki przez wycinki, całkowite klucze krawędzi — te same siatki).
- **#5** Kolejność: nieprzezroczyste ciała → powłoki → przezroczyste orbitale; woda 98 → 98 pikseli
  obrysu.
- **#6** W ortografii zamiast ramki filmu podpowiedź „film frame: switch to perspective”.

Po scaleniu (993b8cf) lokalnie: 1156 testów; NaCl 64 wszystkie fazy w celu, Z na p/σ*/sp³ (n = 3,
96) p95 20,2 ms, pełna jakość po puszczeniu 157 ms.
