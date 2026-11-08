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

## Do dopisania po E3–E5

Pytania o gizmo i G/R/S, pomiary M oraz obrys zaznaczenia.
