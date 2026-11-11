# F6e E5 — próba obrysu

Werdykt: **działa bez forka Manima** (manimgl 1.7.2, NVIDIA GeForce RTX 4060).
Próba wykonana przed integracją ze Studio: `uv run --no-sync python tools/e5_outline_trial.py`.

- `Surface.replace_shader_code`: przesunięcie normalnej w płaszczyźnie prostopadłej do
  kierunku kamery jak w DS `isosurface.vert`; wielkość `2 * pixel_size * gl_Position.w`.
  `pixel_size` kamery uwzględnia zoom i rozdzielczość viewportu. Powłoka ma kolor (.91,.52,.02).
- Trójkąty Sphere, Cylinder i MeshSurface mają zewnętrzne normalne i nawinięcie CCW
  (sprawdzenie iloczynu wektorowego w skrypcie). Fragment shader odrzuca `gl_FrontFacing`.
- Osobne `Group.render()` przed ciałami; `ctx.fbo.depth_mask = False` w `try/finally`.
  Odczyt `GL_DEPTH_WRITEMASK` potwierdza wyłączenie podczas renderowania i przywrócenie po nim.
  Samo opacity=0 nie byłoby poprawnym zastępstwem.
- PNG: `F6e-E5-trial-1.png`, `F6e-E5-trial-0.65.png` (1200×675).
  Pełne złote piksele na przekroju kuli: odpowiednio [1,1] i [2,2]; reszta brzegu to MSAA.
  Całka pokrycia MSAA względem obrazu bez zaznaczenia: 2,00/2,00 px oraz 2,25/2,25 px.
  Orbital 2p ma obie fazy i płaszczyznę węzłową; fioletowe ciało zasłania jego obrys.
  Sprawdzenie pikseli wnętrza zasłaniającej kuli przechodzi dla obu kolejności rysowania
  (tolerancja 1/255 na zaokrąglenie MSAA).
  Obejrzano oba obrazy. Nie jest to pierścień ekranowy.
- Ograniczenie zgodne z kolejnością DS: przez półprzezroczyste ciało widać również powłokę
  za nim (mieszanie kolorów); dane kolorów ciała nie są zmieniane. Nie naprawiamy tutaj
  ogólnego sortowania przezroczystości Manima.

Źródła DS przeczytane: `RendererLayer.cpp` (obecne okolice 2183 dotyczą już pomiarów),
`RendererConfig.hpp`, `OpenGlRendererBackend.cpp` (atomy 1529+, wiązania 1733+,
powierzchnie 2583+), `OpenGlOrbitalRenderer.cpp`, shadery `atoms.vert`, `isosurface.vert`,
`isosurface.frag`, `labels.frag`. Powłoka przed ciałem, zapis głębi wyłączony, front faces
odrzucane; etykiety mają obrys glifów i mieszanie 45% koloru zaznaczenia.

Cienka pozioma linia: `OverlaysMixin.film_frame()` rysuje prostokąt 16:9 (biały, alpha .35,
podpis „film”) wewnątrz wyższego/szerszego widoku. To wyjaśnia poziome linie na wysokości
granic kadru; bez wcześniejszego zrzutu nie można potwierdzić konkretnego piksela.

W tym sandboxie cache domyślny Manima i uv jest poza dozwolonym katalogiem. Do uruchomień
użyto tymczasowego lokalnego `custom_config.yml` z cache w `media/manim-cache` oraz
`UV_CACHE_DIR=media/uv-cache` i `--no-sync` (zależności są już w `.venv`).

## Integracja i pomiary

Powłoki są własnością `Viewport`, poza `Structure`. Cache po zaznaczeniu i tożsamości
geometrii współdzieli tablice powierzchni; zmiana krycia nie tworzy nowej siatki.
PNG eksportowany z widoku wyłącza znaczniki. Usunięto kółka/linie zaznaczenia i hover ciał.
Etykiety zachowują swój kolor w 55%, dostają 45% złotego oraz obrys glifów (16 przesuniętych
rysowań tekstu ImGui zamiast shadera MSDF DS). Pozostałe nakładki bez zmian.

Prawdziwe okno, 1600×960, viewport 943×626, vsync/idling wyłączone. Poniżej ms klatki:
mediana / p95; FPS = 1000 / mediana. `all selected` wyłącza maskę demo, zaznacza wszystkie
64/512 site'y i obraca kamerę, więc mierzy ponowne renderowanie wszystkich ciał, nie cache
jednego obrazu. Pozostałe fazy używają oryginalnej konfiguracji.

| Faza | NaCl 64: ms | FPS | NaCl 512: ms | FPS |
|---|---:|---:|---:|---:|
| hover | 1,62 / 3,17 | 617 | 2,27 / 4,70 | 441 |
| orbit | 2,02 / 4,84 | 495 | 2,91 / 5,99 | 343 |
| keys | 4,95 / 5,74 | 202 | 6,14 / 6,90 | 163 |
| overlays | 2,22 / 5,15 | 450 | 3,34 / 6,75 | 299 |
| selected | 1,64 / 2,06 | 610 | 2,49 / 3,24 | 402 |
| all selected | 9,12 / 15,79 | 110 | 15,70 / 77,16 | 64 |
| volume | 1,71 / 2,07 | 586 | 2,31 / 2,83 | 432 |
| volume radius | 3,52 / 5,25 | 284 | 5,77 / 17,40 | 173 |
| species radius | 3,26 / 13,15 | 307 | 5,30 / 29,41 | 189 |
| species colour | 3,22 / 11,37 | 310 | 5,16 / 27,51 | 194 |
| bond scale | 3,48 / 13,74 | 287 | 5,99 / 95,99 | 167 |

Końcowy pomiar wykonano po zakończeniu pytest. NaCl 64 spełnia cel we wszystkich fazach;
pierwsza klatka `all selected` 29,66 ms, najdłuższa 35,10 ms.
512: nie spełnia własnego progu p95 ≤ 66,7 ms w `all selected` i `bond scale`;
pierwsza klatka pełnego zaznaczenia 225,23 ms. Nie rozszerzano E5 o optymalizację dużej sceny.
Surowe wyniki: `F6e-E5-profile.txt`, `F6e-E5-profile-big.txt`.

Zrzuty rzeczywistego Studio, obejrzane: `F6e-E5-atom.png`, `F6e-E5-bond.png`,
`F6e-E5-orbital.png`; odtwarzanie: `tools/e5_outline_acceptance.py atom|bond|orbital`.
Na zrzutach widać również poziome granice kadru filmu z podpisem „film”.

Testy E5: **14/14** (NaCl i molekuła XYZ, utworzenie/usunięcie i cache powłok,
przebudowa/ukrycie, brak znaczników w `Structure` i eksporcie, przywracanie depth mask także
po wyjątku, nawinięcie wielościanów, wireframe/line, 45% odcienia i obrys glifów).
Cały `uv run --no-sync pytest -q`: **988 passed, 3 skipped, 5 failed**; pełny zapis w
`F6e-E5-pytest.txt`. Pięć błędów pochodzi z niedostępnej konfiguracji MiKTeX poza worktree:
`test_nv_example_provenance_and_six_electrons`, `test_vacancy_site_has_outline_and_label`,
`test_billboards_follow_their_own_copy`, `test_billboards_keep_the_body_scale`,
`test_morphing_vacancy_keeps_its_outline_facing_the_camera`. LaTeX zgłasza brak setupu lub
odmowę dostępu do `AppData/Roaming/MiKTeX/2.9`; nie zmieniano instalacji ani tych testów.
`ruff check` i `git diff --check` przechodzą.

Nie sprawdzono obrazu przy 150% DPI ani wizualnej zgodności wszystkich stylów wireframe.
Wnętrze obrysu może być widoczne przez przezroczysty/wireframe materiał; nie jest on maskowany
dwuwymiarową nakładką. Obrys glifów ImGui jest aproksymacją MSDF DS, opisaną komentarzem
`shortcut:`. Nie zmieniano PLAN/SPEC ani zależności; bez commita, tylko worktree `f6e-e5`.

Pliki kodu: `studio/{selection,viewport,app,overlays,measure}.py`,
`tools/{e5_outline_trial,e5_outline_acceptance,studio_profile}.py`,
`tests/test_studio_selection.py`, `pyproject.toml` (wyjątek reguły importów dla warstwy GL).
Artefakty: ten raport, pięć PNG oraz logi pomiarów/testów `reports/F6e-E5-*`.
