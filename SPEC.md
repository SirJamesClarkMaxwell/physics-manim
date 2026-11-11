# physics-manim — SPEC (decyzje)

Dokument wewnętrzny. Wizja i pełny katalog: `docs/brief.md` — to katalog aspiracyjny, nie zakres.
Decyzje D-n zmieniamy tylko z podanym powodem; zmiana → runda recenzji codex (D9).

## Decyzje

- **D1 Cel i odbiorcy.** Seminaria, YouTube, wykłady. Biblioteka dla każdego, kto robi animacje
  fizyki — więc publiczne API, instalacja z pip, zero prywatnych zależności.
- **D2 Język.** Wszystko w repo po angielsku (kod, komentarze, docstringi, README, commity).
  Po polsku tylko dokumenty wewnętrzne (`SPEC.md`, `PLAN.md`, `CLAUDE.md`, `docs/brief.md`) i rozmowa.
- **D3 Silniki.** Gospodarzem sceny jest Manim CE (2D: wzory, diagramy, manim-plots). 3D to
  mobjecty manimgl. Na razie 3D trafia do CE przez `SceneView` z manim-sceneview: klip GL
  renderowany wcześniej i odtwarzany w scenie CE, zsynchronizowany z jej zegarem. Docelowo port 3D
  na renderer OpenGL w CE. Konsekwencja: 3D i 2D z różnych silników łączy tylko czas gospodarza,
  bez żywego linku (ChildView działa wyłącznie w obrębie jednego silnika). Tak od pierwszego
  wycinka — bez etapu „wszystko w GL” (2026-11-06: „od razu całość”). Gospodarz CE renderuje
  przez Cairo (SceneView w CE wspiera tylko Cairo); renderer OpenGL w CE dopiero razem z portem
  3D (2026-11-07).
- **D4 Renderer = Manim.** Bez własnego renderera; rozdział XIII briefu (PBR, OIT, instancing)
  poza zakresem, dopóki pomiar nie pokaże potrzeby. Pierwszy pomiar: supercela ~1000 atomów
  w manimgl.
- **D5 Źródło prawdy czasu = `construct()`.** Brak dokumentu timeline'u. Przewijanie/cofanie
  przez mechanizmy manimgl / manim-cue.
- **D6 Defect-Studio jako wzorzec, nie zależność.** DS wymaga prywatnego `punktukas-tools`, którego
  nie możemy dać. DS wyznacza, jak mniej więcej ma wyglądać UI i co ma umieć; jego działający kod
  przepisujemy do Pythona zamiast projektować od nowa. Funkcje tniemy tam, gdzie trzeba — w tym
  to, co DS robi przez punktukas (zastępstwo ASE/pymatgen/spglib albo cięcie).
- **D7 manim-plots / manim-cue / manim-sceneview.** Nie dodajemy przed pierwszym użyciem w kodzie.
  Potem `[tool.uv.sources]` z `git` + `rev` (sha/tag); przy wspólnym rozwoju lokalnie
  `path = "../…", editable = true`, bez commitowania. manim-sceneview potrzebny od pierwszego
  wycinka (D3). Stan 2026-11-06: wszystkie trzy rozwiązują się razem z naszym zestawem; plots
  tylko CE, bez tagów; sceneview ma kod i metadane 0.1.0 (SceneView, FrameSource, ChildView),
  jeszcze nie na PyPI; cue usunął Qt (D50) i bierze sceneview z `../manim-sceneview`.
- **D8 Pierwszy pionowy wycinek: NV⁻.** Orbitale analityczne: hybrydy sp3 (dangling bonds)
  i ich kombinacje liniowe (SALC C3v); stany wieloelektronowe jako wyznaczniki Slatera.
  Bez WAVECAR/CUBE/CHGCAR. Model orbitali: D17.
- **D9 Proces jak manim-cue.** `SPEC.md` (decyzje) + `PLAN.md` (fazy, kryteria akceptacji)
  + `CLAUDE.md`. Zmiana planu albo decyzji → `codex exec -s read-only`, wynik w `REVIEW-LOG.md`.
- **D10 Testy lokalnie.** Bez GitHub Actions.
- **D11 Zależności opcjonalne** (QuTiP, phono3py, pymatgen-analysis-defects, pyvista, …)
  dodajemy razem z milestone'em, który ich używa.
- **D12 Środowisko.** uv, Python 3.13, piny z manim-cue (powody w `pyproject.toml`).
- **D13 Filozofia Manima.** Obiekty użytkowe to mobjecty (jak `Axes`, `Square`): dodaje się je do
  sceny, animuje, stylizuje. Pod spodem rdzeń fizyczny bez importu Manima — to szczegół
  implementacji, ale dzięki niemu port GL→CE (D3) dotyka tylko warstwy mobjectów, a fizykę
  testujemy bez okna.
- **D14 Wiele gałęzi fizyki.** Fizyka ciała stałego to jedna z gałęzi, nie cały projekt. Gałęzie
  jako osobne podpakiety (ciało stałe, chemia kwantowa, teoria grup, mechanika kwantowa, …) nad
  wspólnym rdzeniem (jednostki, ID, provenance, style, dane pierwiastków).
- **D15 UI = edytor plików konfiguracyjnych.** Edytor ImGui tworzy pliki czytane przez bibliotekę:
  które atomy widoczne, jakie wiązania, kolory, wielkości, orbitale itd. Biblioteka działa też
  bez edytora, z samego kodu.
- **D16 Animacje semantyczne z własną choreografią.** Każda operacja fizyczna (wakancja,
  podstawienie, sąsiedzi, relaksacja, mod fononowy, …) ma własny wygląd animacji, a nie jedno
  ogólne „przejście”. Wspólny pod spodem może być najwyżej diff stanów po ID. Animacja może mieć
  kilka wariantów wybieranych parametrem (2026-11-07: podstawienie `ring` / `morph` / `fade`
  wzdłuż ±z; wakancja `lift` / `together` / `morph`, jej wiązania `regrow` / `together` /
  `morph`); tempo i kolejność są parametrami. Części animacji (np. pojawianie się wiązań) są
  parametrem `mobject → Animation`, więc przyjmują klasę animacji Manima; elementy pomocnicze
  (punkty sieci, wektory sieci) są opcjonalne — wektory jako osobna animacja. To, co da się
  wyliczyć ze struktury (sieć, baza, wektory prymitywne, komórka „podręcznikowa”), biblioteka
  wylicza sama; argumenty służą do nadpisania, nie są wymagane. Animacje budowy: `GrowSupercell` (komórka →
  superkomórka) i `BuildFromBasis` (sieć Bravais + baza atomowa).
- **D17 Orbitale — Defect-Studio jest wyznacznikiem.** Co tam działa dobrze, robimy tak samo.
  Część radialna (wyjątek: D30 — przełącznik, Slater dla nowych orbitali Studio): wodoropodobna z Z_eff Clementiego–Raimondiego per powłoka (jak DS:
  `method: hydrogen_like`, np. C 2s 3.217, 2p 3.136), część kątowa: rzeczywiste harmoniki
  sferyczne. Zakres: wszystkie orbitale wodoropodobne (dowolne n, l, m); hybrydy sp, sp², sp³
  w dowolnej orientacji (DS ma tylko stałe); kombinacje molekularne σ/σ*, π/π*, δ/δ* i dalsze —
  wszystko animowalne. Z_eff tylko dla powłok z tablic Clementiego–Raimondiego; dla innych
  podawany jawnie, bez cichej wartości domyślnej; orbitale wodoropodobne dokładne z podanym Z
  (domyślnie 1). Wycinek NV⁻ czeka tylko na część potrzebną NV⁻ (PLAN F2a), reszta katalogu
  w F2b (runda 1, #14). Wzorzec danych: pliki `install/app/assets/atoms/elements/*.atom.yaml`
  w DS (32 pierwiastki, `orbital_definitions`: typ, składowe, presety izowartości, kolory płatów).
  - Uzupełnienie z 2026-11-08 (F6e, D27):
    - Orbital w Studio to obiekt sceny jak DS `SceneOrbital`: rekord `preset` (19 presetów DS
      z płatkami; jedno albo dwa centra, zakotwiczone na site'cie z obrazem albo swobodne;
      n i Z osobno dla każdego centrum; obrót; odwrócenie fazy). Orientacje płatków jak w DS,
      znaki i normy jak w naszym `bond_orbitals`.
    - Styl orbitalu:
      - krycie (dla presetów domyślnie 0,75);
      - isovalue: ułamek prawdopodobieństwa (`enclosed`, dla presetów domyślnie 0,9), ułamek
        |ψ| jak w DS (`fraction`, odniesienie na stałej siatce) albo wartość bezwzględna;
      - rozdzielczość (domyślnie 48 na oś).

      Domyślne 20% maksimum z DS chowa fazę ujemną 2s (13,5% maksimum), dlatego nie jest
      domyślne. Rekordy sprzed F6e zachowują swój wygląd.
    - Tablica Z_eff obejmuje pełne tabele Clementiego–Raimondiego (1963, 1967), nie tylko
      pierwiastki DS.
    - Kolory płatów zostają: niebieski +, pomarańczowy − (F2c).
- **D18 Pliki konfiguracyjne w YAML** (D15) z polem `schema_version`, jak w DS.
- **D19 Dwa wejścia per silnik:** `physics_manim.gl` i `physics_manim.ce`, jak `manimlib` / `manim`.
  Rdzeń fizyczny wspólny, bez importu silnika.
- **D20 Teoria grup — własne minimum do czasu publikacji zewnętrznego pakietu.** Powstaje
  niezależny pakiet teorii grup z artykułem; do jego publikacji physics-manim go nie importuje
  ani nie zależy od niego (także opcjonalnie). Na wycinek NV⁻ własne minimum w
  `group_theory`: tablica charakterów C3v, operacje symetrii ze spglib, operator rzutowy
  P^Γ = (d/|G|) Σ χ(g)* R(g) → SALC. Po publikacji — adapter jako zależność opcjonalna (D11),
  a nasze minimum zostaje albo staje się cienką nakładką.
- **D21 Izopowierzchnie:** przepisany `src/Renderer/Scene/IsosurfaceMesher` z DS (marching
  tetrahedra, 6 czworościanów na sześcian) na wektoryzowany NumPy, bez nowej zależności;
  scikit-image dopiero, gdy pomiar pokaże, że za wolno.
- **D22 Ogólność implementacji.** Prelegent nie wie, do czego jeszcze użyje pakietu; wyjście
  poza fizykę ciała stałego prawie pewne (2026-11-07). Zasady: (1) struktura w rdzeniu — site'y,
  komórka i PBC per oś niezależnie (molekuła = bez PBC); kryształ i molekuła to ten sam model
  i ten sam mobject `Structure`;
  (2) w `src/` nic specyficznego dla jednego przykładu — NV⁻ to scena w `examples/`, biblioteka
  daje klocki ogólne (edycje po ID, hybrydy z kierunków, SALC dla dowolnej grupy, wyznaczniki
  dla N elektronów); (3) dane zamiast przypadków w kodzie (pierwiastki, Z_eff, tablice
  charakterów, style); (4) każdy ogólny klocek ma w akceptacji drugi przypadek (molekuła, Td,
  inna liczba elektronów). Ogólność dotyczy modelu i API, nie warstw na zapas: bez pluginów
  i abstrakcji z jedną implementacją.
- **D23 Styl warstwowy (2026-11-07; runda 3).** Użytkownik nadpisuje wygląd na każdym poziomie.
  - Warstwy od najsłabszej: domyślne pakietu → globalny plik użytkownika → projekt (sekcja
    `style` configu; w niej na końcu pojedyncze site'y). **Warstwa ważniejsza niż
    szczegółowość:** projektowy `default` przebija globalny wpis pierwiastka. W warstwie: wpis
    `default` kategorii, potem wpis konkretny. `None` = wartość z niższego poziomu.
  - Kategorie z `default`: atomy per pierwiastek, wakancje per pierwiastek źródłowy, wiązania per
    posortowana para (`C-N`), wiązania do wakancji per pierwiastek atomu. `sites` i `orbitals` —
    tylko dokładne ID, tylko w projekcie.
  - Pola: kolor, promień (Å dla każdego kształtu; dla wiązania połowa grubości), kształt
    (atom/wakancja: sphere, cube, octahedron, tetrahedron; wiązanie: cylinder, line), wzór
    linii (tylko wiązania: solid, dashed, dotted, dashdot), tryb (solid, ghost, wireframe —
    atomy i wakancje), przezroczystość, widoczność; wartości walidowane (RGB w [0, 1], liczby
    skończone, prawdziwe bool), także dla obiektów z Pythona.
  - Kolor wiązania (2026-11-07, prośba prelegenta o gradienty): RGB; `ends` = połówki w kolorach
    końcowych stylów obu site'ów (także wakancji; odrębne od dziedziczenia);
    `gradient` = płynne przejście między tymi kolorami; lista ≥ 2 kolorów = gradient przez
    punkty rozłożone równo, od atomu do wakancji, a między atomami od pierwiastka pierwszego
    w kluczu pary (`C` w `C-N`), między równymi pierwiastkami od niższego ID — wynik nie zależy
    od kolejności końców. Rdzeń daje rendererowi listę punktów (t, RGB) od `a` do `b`, `t` po
    całej długości (także do obrazu periodycznego); RGB interpolowane liniowo, powtórzone `t` =
    skok koloru; przezroczystość zawsze z wiązania, nie z końców (runda 4). Domyślny tryb
    pakietu dla wiązań i wiązań do wakancji: `gradient`, jak w DS (2026-11-08, F6e; wcześniej
    `ends`).
  - Geometria wzorów (Å, wzdłuż wiązania): kreska 0.30, przerwa 0.20; kropka = kula o średnicy
    grubości wiązania, przerwa 0.12; dashdot = kreska, przerwa, kropka, przerwa. Wzór wyśrodkowany
    na wiązaniu; wiązanie krótsze od jednego okresu rysowane w całości (runda 4).
  - Nadpisanie site'u należy do site'u bez względu na obsadzenie (zostaje po wakancji).
  - Wiązanie widoczne tylko, gdy oba jego site'y są widoczne (logicznie; nierysowany obraz
    periodyczny nie ukrywa wiązania).
  - Plik globalny: `$PHYSICS_MANIM_STYLE` (musi istnieć, `~` rozwijane), inaczej
    `$XDG_CONFIG_HOME/physics-manim/style.yaml` z domyślnym `~/.config` — ta sama reguła na
    każdym systemie; brak pliku domyślnego = pusta warstwa. Projekt może zamrozić kopię
    globalnego stylu (`global_style`; pusta = wyłączony) — render z zamrożonym stylem nie
    zależy od plików użytkownika (F5).
  - Wiązania do wakancji: jak zwykłe (wszystkie obrazy, ten sam klucz kanoniczny, `hidden`
    przed `manual` — tak samo w `bonds()`), promień pierwiastka źródłowego; wakancja bez
    źródła — tylko ręczne; dwie wakancje nigdy nie są połączone (ręcznie → błąd).
  - Wakancja (2026-11-07, uwaga prelegenta po demie NaCl): styl pierwiastka, który usunięto
    (kolor, promień, kształt), a nad nim kategoria `vacancies`; domyślnie przezroczysta (ghost,
    0.35) z przerywanym obrysem. Pola `outline` (none/solid/dashed/dotted/dashdot — obrys
    zwrócony do kamery) i `label` (LaTeX albo `auto`: symbol, dla wakancji V z pierwiastkiem) dla
    atomów i wakancji.
  - Domyślne pakietu: dane DS w naszym formacie; Si poprawiony (w DS ma kolor O), C szary Jmol
    (czarny z DS ginie na ciemnym tle Manima).
- **D24 Obszary ukrywania (2026-11-07, prośba prelegenta; port `SceneHideVolume` z DS).** Kula,
  prostopadłościan albo walec ukrywa site'y wewnątrz (`invert`: na zewnątrz). Typowo: klaster
  wokół defektu, środkowa warstwa slabu.
  - Układ: `angstrom` (środek w Å albo średnia pozycji site'ów `anchor`, ten sam obszar w każdej
    superkomórce; przy kotwicy bez `center`) albo `fractional` (ułamki wektorów komórki pełnego
    rzędu; obszar rośnie z komórką, kula jest elipsoidą w komórce nieortogonalnej). Obrót: kąty
    Eulera XYZ w stopniach (jak w DS). Granica należy do wnętrza; wymiar zero = obszar pusty.
  - **Maska, nie styl:** site rysowany, gdy styl go pokazuje i nie pokrywa go żaden aktywny
    obszar. Pokaż wszystko nie zdejmuje maski; obszar wyłącza `active`. Wiązanie znika z każdym
    końcem (D23). Maska dotyczy także wakancji i etykiet.
  - Config YAML v1, sekcja `hide_volumes`; edytor (F6b) tworzy i zmienia obszary.
  - **Animacja (D16):** obszar przechodzi między stanem początkowym (`start`: wartości graniczne
    zapisane w configu — środek, obrót, wymiary) a zapisanym; site znika albo pojawia się, gdy
    mija go granica (każde przejście osobno; liczy się widoczność wynikowa: styl ∧ wszystkie
    maski), nie wszystkie naraz. Scena zaczyna od struktury w stanie `start`. Config trzyma
    stany, nie oś czasu (D5): kiedy, decyduje scena. Obrys obszaru w filmie opcjonalny
    (domyślnie nie, jak `renderable` w DS).
- **D26 Osie lokalne (2026-11-08, prośba prelegenta; port osi defektu z DS, „empty”).**
  - Nazwany układ: początek (Å) i prawoskrętna, ortonormalna trójka x, y, z.
  - Walidacja: nazwa niepusta i unikalna, każda składowa skończona, ‖R·Rᵀ − I‖ ≤ 1e-6 (atol)
    i det R > 0. Inne dane zostają odrzucone (bez naprawiania); konstruktor i YAML działają
    tak samo.
  - Zapis w configu, sekcja `axes` (YAML v1, pole opcjonalne; config bez osi jej nie pisze).
    Orientacja jest zapisana jako trójka; kąty Eulera są tylko w panelu.
  - Jak w DS przechowywane są pozycje, nie powiązania z atomami, więc osie nie podążają za
    relaksacją. Superkomórka, edycje i zmiana klatki źródła ich nie przeliczają.
  - Studio używa osi aktywnych: zaznaczonych, a bez zaznaczenia pierwszych w configu. Sceny
    biorą osie jawnie po nazwie.
  - Tworzenie jak `MakeDefectFrame` w DS: z od początku do celu, x to rzut celu x na
    płaszczyznę prostopadłą do z (bez celu: najmniej równoległa oś globalna), y = z × x.
    Do tego osie globalne oraz osie kryształu (z = c, x ku a).
  - Osie są ogólne (D22), nie tylko dla defektów:
    - Studio patrzy wzdłuż nich (1/2/3);
    - sceny i kod orbitali biorą z nich orientację (np. z wzdłuż osi N–V, e_x/e_y w F3/F4).
  - Widoczność osi w widoku i ich wygląd to stan widoku, nie configu. W filmie osie
    pojawiają się tylko, gdy scena sama je narysuje.
- **D27 Studio jest portem DS (2026-11-08, druga próba prelegenta).**
  - Wygląd, paski z ikonami, skróty, tryby i wygląd zaznaczenia, gizmo i transformacje
    modalne, pomiary oraz orbitale jako obiekty sceny bierzemy z DS. Nie projektujemy ich sami.
  - Ikony PNG z DS są skopiowane do pakietu na prośbę prelegenta. DS dalej nie jest
    zależnością (D6).
  - Odstępstwa tylko tam, gdzie rozstrzyga inna decyzja (D17: Z per atom i podpowłoka, kolory
    płatów; D22; film z configu). Każde jest opisane w PLAN.
  - Przed budową panelu albo interakcji czytam odpowiedni plik DS.
- **D28 Pomiary w configu (2026-11-08, F6e).**
  - Odległości i kąty to rekordy sekcji `measurements`: punkty jako (site, przesunięcie
    obrazu), położenie i obrót etykiety, wyrównanie do wiązania, odwrócenie, widoczność, styl.
  - Studio tworzy je skrótami DS (M i warianty). `Structure` rysuje je także w filmie.
- **D29 Przesunięcia atomów jako edycje (2026-11-08, F6e).**
  - Edycja `move` (site → pozycja w Å) obok wakancji i podstawień, tworzona gizmem
    i klawiszem G.
  - Wiązania oraz kotwice orbitali i obszarów liczą się od pozycji po edycji (osie D26 nie
    mają kotwic).
  - „Restore” zdejmuje wakancję i podstawienie, a „Reset position” zdejmuje przesunięcie. Źródłowy plik
    struktury się nie zmienia.

- **D30 Część radialna orbitali: przełącznik, domyślnie Slater (2026-11-11, ankieta F6e).**
  - Rekordy orbitali mają pole `radial`: `slater` (bez węzłów radialnych) albo `hydrogenic`
    (Laguerre, jak DS). Slater: R = N·r^(n−1)·e^(−αr), α = Z_eff/(n·a₀), N = (2α)^(n+½)/√Γ(2n+1),
    r w tych samych jednostkach co a₀; Z_eff to ładunek efektywny z tablicy Clementiego
    (`mendeleev`, `method="clementi"`), nie wykładnik ζ — dzielimy przez n raz.
  - Wspólny jest wybór modelu, nie parametry: n i Z zostają osobne per centrum i podpowłoka (D17).
    `Combination` nie ma pola `radial`; składniki zachowują własne modele, mieszanie dozwolone.
  - **Odstępstwo od DS (D27):** DS ma tylko część wodoropodobną.
  - Studio tworzy nowe orbitale ze `slater` (domyślne w ustawieniach). Rekord bez pola w YAML
    to `hydrogenic`: istniejące sceny, przykłady F2a–F2d i film NV⁻ wyglądają jak dotąd.
  - Powód: prelegent ocenił σ* z 3p jako „zdecydowanie nie wygląda jak σ*” — węzeł radialny 3p
    dzieli płaty na wewnętrzne i zewnętrzne. Zamyka pytanie o 2s z rdzeniem (F2c).

## Otwarte

- **O2** API — szczegóły w dyskusji (D13–D16 ustalone).
- **O3** Audyt DS + manim-cue — po ustaleniu, co dokładnie robimy i kiedy.
- **O4** Push na GitHub — później.
- **O5** Narzędzia: aktualizacja uv (lokalnie 0.6.16), `.gitattributes` (ostrzeżenia CRLF).
