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

## Do dopisania po E5

Pytania o obrys zaznaczenia.
