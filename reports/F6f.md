# F6f — próba prelegenta, 2026-11-11

Zmiany bez commita, wyłącznie w worktree `f6f`. Źródłem sceny był publiczny `examples/data/nacl.vasp`.

| Punkt | Zmiana i regresja |
|---|---|
| 1. Ustawienia | `studio/preferences.py:13`: Tools → Preferences, skala UI, ikony osi i narzędzi, font etykiet, obrys, projekcja, kroki obrotu i panoramowania. Zapis atomowy do `studio.yaml` obok globalnego stylu, według `GLOBAL_STYLE_ENV` / `XDG_CONFIG_HOME`; bez zmian YAML sceny. Testy walidacji, zapisu/odczytu, izolacji użytkownika i rzeczywistego suwaka w oknie. |
| 2. Rozmiary | `studio/toolbars.py:22`, `studio/measure.py:225`, `studio/overlays.py:192`: ikony DS 18/20 px, bez dzielenia skali przez 2,34; etykiety domyślnie 20 px. Skala UI × DPI. Gizmo nawigacji poniżej paska. Testy rozmiaru etykiety, DPI, wąskiego paska i położenia gizma. |
| 3. Projekcja | `studio/viewport.py:114,270,348,361`, `studio/toolbars.py:207`: domyślna ortografia, przełącznik na pasku i w ustawieniach. ManimGL 1.7.2 pozwala podmienić shader przez `replace_shader_code`: rzeczywiste stałe `w=1`, zachowana składowa głębokości; bez dużej ogniskowej i bez forka. Zgodne promienie pickingu i obrys. Testy promieni i transformacji w obu projekcjach, także woda i komórka skośna; test kadru obrazu o innych proporcjach. Kamera filmowa pozostaje perspektywiczna; eksport PNG Studio używa bieżącej projekcji. |
| 4. R/S atomów | `studio/gizmo.py:141,267`: usunięte dwa ograniczenia do samego „move”; wspólny wzór pivot + R·S·(p−pivot) + przesunięcie. S zmienia pozycje, nie promienie atomów, jak DS. Regresje dla NaCl, wody i komórki skośnej: zadany kąt/oś, pivot, snap 5°, anulowanie, skala i jedno undo. |
| 5. Obrys | `studio/viewport.py:293`, `studio/selection.py:15`: najpierw głębokość ciał, potem powłoka z testem głębokości, bez zapisu głębokości i dodatkowego offsetu z. Poprzednia kolejność pozwalała później rysowanym ciałom ZA zaznaczeniem wymazywać brzeg. Regresja najpierw oblała 4/4 przypadki: zachowane 80,8% / 87,2% brzegu atomu i 68,8% / 66,1% brzegu wiązania. Po poprawce wszystkie przechodzą; odsłonięty obrys przy dołączonych sąsiadach: 100% w obu projekcjach. Testy szerokości: około 3 px przy dwóch powiększeniach. |
| 6. Z | `studio/orbital_panel.py:197`, `gl/structure.py:843`, `gl/orbitals.py:249`: wspólny podgląd Z/iso, próbkowanie do 24 zamiast pełnych 48 próbek na oś, pełna jakość po puszczeniu, jeden krok undo. Początkowy zasięg zwartego orbitalu maleje jak n²/Z; liczba próbek nie rośnie z Z. Testy kontrolują liczbę próbek, przywrócenie jakości, undo i skalowanie siatki dla Z do 100. |
| 7. Pomoc | `studio/orbital_panel.py:211`, `studio/preferences.py:67`: widoczne `(?)` przy n/l/m, Z, kotwiczeniu, fazie, trybach iso, izowartości, kryciu, rozdzielczości i ustawieniach; krótkie tooltipy. Test helpera i istniejące testy edytora parametrów. |

## Pomiary i akceptacja

- `F6f-profile.txt`: NaCl 64, trzy orbitale, przeciąganie Z = mediana **3,62 ms (277 FPS)**, **p95 23,90 ms**, najdłuższa klatka 37,13 ms; próg p95 ≤33 ms spełniony. Pomiar bez vsync i idlingu, 121 klatek fazy z rozgrzewką według istniejącego profilera.
- Inne suwaki nadal przekraczają próg: promień/kolor gatunku oraz skala wiązań (p95 około 63–101 ms). Profiler dlatego kończy całościowo kodem 1; faza Z przechodzi. Nie rozszerzałem F6f o optymalizację tych suwaków.
- `F6f-rim.txt`: cztery testy pikselowe atom/wiązanie × obie projekcje, z sąsiadami i osobnym ciałem z tyłu.
- `F6f-acceptance.txt`: cały scenariusz ImGui przechodzi. Zaktualizowane stare odwołania do wyników pickingu i usuniętego edytora orbitali; porównanie z kamerą filmu jawnie w perspektywie.
- `F6f-acceptance-water.txt`: drugi przypadek D22, woda XYZ, przechodzi (część orbitali jest pomijana po edycjach pierwiastków, zgodnie z dotychczasowym warunkiem scenariusza).
- `F6f-targeted.txt`: 426 testów zmienianych obszarów przechodzi; dodatkowy test odsunięcia gizma oraz test fontu 24 px przechodzą osobno.
- Końcowe `uv run pytest -q`: **1059 passed, 3 skipped, 5 failed**, 257,64 s (`F6f-pytest.txt`). Wszystkie błędy dotyczą MiKTeX: odmowa dostępu do `C:\Users\Franek\AppData\Roaming\MiKTeX\2.9`:
  - `test_ce_levels.py::test_nv_example_provenance_and_six_electrons`;
  - `test_gl.py::test_vacancy_site_has_outline_and_label`;
  - `test_gl.py::test_billboards_follow_their_own_copy`;
  - `test_gl.py::test_billboards_keep_the_body_scale`;
  - `test_gl.py::test_morphing_vacancy_keeps_its_outline_facing_the_camera`.
  Izolacja cache uniformów ManimGL między kontekstami testów w `tests/conftest.py` usunęła trzy zależne od kolejności błędy porównań obrazu; brak regresji Studio w pełnym przebiegu.
- `ruff check src tests tools` i `git diff --check`: bez błędów.

## Zrzuty obejrzane po renderze

- `F6f-toolbar-orthographic.png`, `F6f-toolbar-orthographic-150dpi.png`.
- `F6f-settings-orthographic.png`.
- `F6f-atom-orthographic.png`, `F6f-atom-perspective.png`.
- `F6f-bond-orthographic.png`, `F6f-bond-perspective.png`.
- `F6f-pixel-{atom,bond}-{orthographic,perspective}.png`: sceny regresji pikselowej.

## Wzorzec DS przeczytany przed implementacją

`Presentation/Panels/Settings.cpp`, `SettingsViewport.cpp`, `EditorLayerMenus.cpp` (Tools → Preferences), `App/Serialization/YamlRendererConfigSection.cpp`, `RendererConfig.hpp`, `ViewportToolbars.cpp`, `ViewportVerticalToolbar.cpp`, `Renderer/Scene/ModalTransform.cpp`, `SceneTransform.cpp`, `ViewportModalTransform.cpp`, `OpenGlRendererBackend.cpp`, `OpenGl/Shaders/isosurface.vert` i kod etykiet. DS: ikony 18/20, outline 2, domyślna ortografia; outline 3 tutaj zgodnie z prośbą prelegenta. DS pozostaje wyłącznie wzorcem.

## Do sprawdzenia przez prelegenta

Na swoim monitorze: dobrać skalę UI/font, zrestartować Studio i sprawdzić trwałość ustawień; R i S na 2–3 atomach, X/Y/Z, liczba i Ctrl; widoczność brzegu wiązania między atomami oraz picking i pomiary po przełączeniu projekcji. Kamera filmu i kształty σ*/π* poza zakresem.

Powtórzenie GUI: `uv run python tools/f6f_acceptance.py atom orthographic`, analogicznie `bond perspective`, `settings orthographic`, `toolbar orthographic 1.5`; profil: `uv run python tools/studio_profile.py examples/data/nacl.vasp`.

Cache uv/Manima i pliki tymczasowe były pod `media/`; nie należą do zmian do commita. W sandboxie użyto `UV_NO_SYNC=1`, bo zmiana wyłącznie reguły lintowania w pyproject uruchamiała niedozwolone pobranie hatchling przy ponownej instalacji projektu.
