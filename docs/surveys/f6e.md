# Ankieta F6e — do zadania prelegentowi

Prelegent poprosił 2026-11-08 o zadanie tych pytań później („nie mogę teraz przetestować”).
Forma jak zawsze: krótkie pytanie z oczekiwanym wynikiem, odpowiedź „Działa / Nie działa /
Częściowo” i miejsce na uwagę. Studio uruchomić na `examples/data/nacl.vasp` (nie na prywatnym
`nacl.yaml`).

## Gotowe do zadania (E1, E2a, E2b)

- **A. Paski jak w DS.** U góry widoku jest pasek poziomy z ikonami DS:
  - a/b/c, obroty, przesunięcia, zoom i Home;
  - obrazy periodyczne, Overlays, Elements i eksport.

  Po lewej jest pasek pionowy: select, pomiary, move/rotate/scale, box, circle, tryby
  zaznaczania i add orbital. Ctrl+1…5 zmienia tryb zaznaczania. Czy wygląda i działa jak
  w DS?
- **B. Obrazy periodyczne.** Ikona kostek na pasku (albo Overlays → „Periodic images”).
  Oczekiwane:
  - komórka domyka się do kostki 5×5×5 jonów;
  - żadne wiązanie nie kończy się w powietrzu;
  - klik w atom-obraz zaznacza jego oryginał.
- **C. Menu orbitali jak w DS.** Shift+A → Orbital albo przycisk „add orbital”:
  - na kilku zaznaczonych Cl: p → p_z, potem p → „All lobes”;
  - na parze Cl, Shift+Na: σ oraz π → π_x, z polem „Z for shells outside the table” = 2,5
    (Na 3p nie ma w tablicy; bez Z pozycja jest wyszarzona z podpisem).

  Oczekiwane: orbital na każdym zaznaczonym atomie, σ/π na parze, obie fazy widoczne.
- **D. Właściwości i szybkość.** Kliknij orbital w widoku albo na liście. W Properties zmień
  płatek, n, Z, iso (enclosed, fraction albo absolute), krycie i rozdzielczość, potem
  przeciągnij „iso value”. Oczekiwane: zmiany od razu w widoku, płynnie (ok. 30 FPS i więcej),
  a Delete usuwa orbital.

## Gotowe do zadania (E3, E4) — dopisane 2026-11-10

- **E. G/R/S z klawiatury.** Zaznacz 2–3 atomy i naciśnij G. Oczekiwane:
  - atomy idą za myszą;
  - X wiąże z osią x, kolejne X przechodzi do drugiej orientacji, potem bez więzu;
    Shift+Z to płaszczyzna xy;
  - wpisanie `1.5` i Enter przesuwa o 1,5 Å, Ctrl przyciąga do 0,1 Å;
  - Esc albo prawy przycisk przywraca, Shift+R powtarza ostatnią transformację;
  - Ctrl+Z cofa całość jednym krokiem.

  R obraca (Ctrl co 5°). S działa na obszary ukrywania i etykiety.
- **F. Gizmo na ekranie.** Narzędzia move/rotate/scale na pasku pionowym, orientacja
  (Global / Local / Lattice) i pivot na pasku poziomym. Oczekiwane: strzałki, kwadraty
  płaszczyzn i pierścienie jak w DS, złoty kolor pod kursorem, płynne przeciąganie.
- **G. Pomiary.** Oczekiwane:
  - dwa atomy + M dają etykietę „x.xx Å”, trzy atomy + Shift+M kąt „x.x°”;
  - Ctrl+M mierzy wszystkie wiązania, Alt+M usuwa pomiary zaznaczonych, Ctrl+Alt+M wszystkie;
  - M bez zaznaczenia włącza narzędzie dwóch kliknięć, a Shift+M trzech;
  - klik w etykietę ją zaznacza. Na zaznaczonej etykiecie A wyrównuje do wiązań, F obraca
    o 180°, Ctrl+Shift+. i , zmieniają rozmiar, G/R/S przesuwają, obracają i skalują,
    Delete usuwa;
  - pomiar do atomu-obrazu (obrazy periodyczne włączone) pokazuje długość komórki.

## Gotowe do zadania (E5) — dopisane 2026-11-11

- **H. Obrys zaznaczenia jak w DS.** Zaznacz atom, wiązanie i orbital (także kilka naraz,
  Ctrl+A). Oczekiwane:
  - wokół zaznaczonego ciała cienki (2 px) złoty brzeg, stały przy zoomie, zasłaniany przez
    ciała przed nim; ciało zachowuje swój kolor;
  - brak dawnych płaskich kółek, linii i podświetlenia pod kursorem;
  - zaznaczona etykieta pomiaru ma obrys i złoty odcień;
  - eksport PNG i film bez obrysów;
  - przy wszystkich atomach zaznaczonych obrót widoku nadal płynny.

  Uwaga: biały prostokąt z podpisem „film” to kadr 16:9 filmu — to on dawał poziomą linię na
  wcześniejszym zrzucie.

## Odpowiedzi prelegenta (2026-11-11, `nacl.vasp`)

- **A. Paski:** częściowo — ikony bardzo małe, tak samo tekst etykiet wiązań.
- **B. Obrazy periodyczne:** uwagi ogólne — obrys zaznaczenia atomu tylko na części brzegu,
  wiązanie prawie bez obrysu; brak przełączania rzutowania (perspektywa / ortograficzne,
  domyślnie ortograficzne); obracanie atomów nie działa.
- **C. Menu orbitali:** σ* na parze Cl–Na „zdecydowanie nie wygląda jak σ*” (niesymetryczny,
  pierścienie) — przyczyna: węzeł radialny wodoropodobnego 3p; decyzja D30 (Slater domyślnie).
- **D. Właściwości:** przy przeciąganiu Z FPS spada do 2–3, zwłaszcza przy dużych Z; prośba
  o znaczek „?” z wyjaśnieniem pól.
- **E. G/R/S:** G działa, R nie.
- **F. Gizmo:** działa.
- **G. Pomiary:** działa.
- **H. Obrys:** grubszy.
- Ogólnie: „dobrze by było zrobić jakieś ustawienia”.

Poprawki: PLAN F6f i F2e.

## Test na diamencie (2026-11-11, `diamond.vasp`)

- Obrazy periodyczne: działa.
- Orbitale C–C (σ, σ*, π*, sp³ All lobes): działa — kształty podręcznikowe (2p bez węzła radialnego).
- R na grupie ≥ 3 atomów, pivot „Selection centre”: nadal nie działa.
- Brakuje: „align empty z to selection”, „set” i „set defect local axes” (menu osi defektu DS)
  → PLAN F6f punkt 8.
- Pomiary (1,54 Å, 109,5°) i G: działa.

## Ponowny test po F6f i rundzie 25 (2026-11-12, `diamond.vasp`)

Ikony i Preferences, rzutowanie, R/S na grupie, obrys (także przez przezroczysty orbital), Slater
i przeciąganie Z, menu osi defektu: „działa”. (Wcześniej menu osi wywracało Studio — 72f7508.)
