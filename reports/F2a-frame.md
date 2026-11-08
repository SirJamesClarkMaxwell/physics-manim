# F2a — pełna aktualizacja klatki

GPU: NVIDIA GeForce RTX 4060/PCIe/SSE2. Windows, Python 3.13, manimgl 1.7.2, NumPy marching tetrahedra.
4 orbitale C 2s → sp³; każdy na siatce 64³, pudełko ±2,5 Å, izowartość 0,1.
Każda klatka liczy nowe pole, mesh obu znaków, normalne z różnic centralnych
evaluate, bufory Surface, sortowanie, upload i render 960×540 MSAA 4.
Synchronizacja GPU ctx.finish(); bez kodowania wideo i odczytu PNG.
20 klatek pomiarowych po 2 rozgrzewkowych; bez cache pól i meshy.

| Etap | Mediana [ms] | p95 [ms] |
|---|---:|---:|
| Pole | 284.51 | 292.33 |
| Mesh bez normalnych | 397.12 | 441.45 |
| Normalne — ewaluacje gradientu | 73.28 | 81.18 |
| Bufory CPU Surface | 11.78 | 14.33 |
| Sortowanie | 7.34 | 9.03 |
| Upload + render GPU | 76.46 | 100.11 |
| Pełna klatka | 840.84 | 917.23 |

Próg ≤1 s/klatkę: SPEŁNIONY (mediana 0.841 s, p95 0.917 s).
Czasy etapów nie sumują się dokładnie do całości (obsługa Pythona i pomiaru).
Mesh obejmuje także interpolację przecięć i końcową normalizację normalnych;
wiersz normalnych mierzy sześć ewaluacji pola na wierzchołkach każdego płata.

## Odtworzenie i weryfikacja

Pomiar uruchamia test `test_full_frame_measurement` po ustawieniu
`F2A_REPORTS=1` i `PYTEST_ADDOPTS="tests/test_gl_orbitals.py -q"`, przez `uv run pytest`.
Ten sam plik testów odtwarza cztery PNG B2. Bez `F2A_REPORTS` pomiar czasu jest pomijany.
W sandboxie cache uv i Manima oraz basetemp pytest przekierowano do nowego
katalogu tymczasowego. Użyto `uv run --no-sync python -` z `pytest.main()`;
wszystkie argumenty pytest przekazano przez `PYTEST_ADDOPTS` (sys.argv bez argumentów pytest).
Nie zmieniano konfiguracji repo ani zainstalowanych pakietów.

Testy własne sprawdzają m.in. normę na siatce i w metryce zespolonej,
przeciwne fazy, zerową normę, węzeł σ*, zachowanie tożsamości obu płatów,
koloru po opróżnieniu mesha, normalnych i indeksów oraz render po zmianie topologii.
Szerszy przebieg (orbitalne, quantum_chem, isosurface, gl, studio):
225 przeszło, 1 pominięty pomiar, 4 błędy istniejących testów etykiet GL.
Wszystkie cztery zatrzymał MiKTeX: odmowa utworzenia katalogu
`C:\Users\Franek\AppData\Roaming\MiKTeX\2.9` w sandboxie.

## Demo

`examples/f2a_orbitals.py`, scena `OrbitalDemo`: 2s + 2p → cztery sp³,
następnie σ i σ* z dwóch sp³ na C oddalonych o 1,545 Å.
Wyrenderowano offline MP4, 480×270, 12 fps, 138 klatek, 11,5 s:
`C:\Users\Franek\AppData\Local\Temp\f2a-demo-60u8u18e\OrbitalDemo.mp4`.
Sprawdzono ffprobe oraz obejrzano klatki 4 s (sp³), 8 s (σ), 11 s (σ*);
końcowa kombinacja ma widoczny węzeł między atomami. Film pozostaje poza repo,
zgodnie z ograniczeniem dopuszczonych plików. Nie sprawdzano okna interaktywnego.

## Ograniczenia API

`OrbitalSurface` przedstawia rzeczywiste pola, odrzuca niezerową część urojoną.
`ShowOrbital` zachowuje normę pola i pokazuje je przez zmianę przezroczystości:
zerowa funkcja nie może być końcem znormalizowanej interpolacji.
`Hybridize(mobject, target)` przyjmuje cel z `core.quantum_chem.hybrid`;
`CombineOrbitals(mobject, other, antibonding=True)` wybiera różnicę.
Przemieszczanie podczas remeshowania korzysta z jawnego `scale` i `origin`
z konstruktora; transformacje punktów grupy nie są przenoszone na kolejne meshe.
Nie dodano opcjonalnego upsamplingu ani nowego renderera. Przezroczystość
przecinających się płatów ma ograniczenia opisane w B2; ocena prelegenta oczekuje.
