# physics-manim — instrukcje dla agenta

## Przeczytaj najpierw

1. **`SPEC.md`** — decyzje D-n i otwarte pytania. Nie wyprowadzaj ich od nowa, nie zmieniaj bez powodu.
2. **`docs/brief.md`** — wizja i katalog funkcji. Aspiracja, nie zakres.

## Zasady

- **Język (D2):** kod, komentarze, docstringi, README, commity — po angielsku. Po polsku tylko
  dokumenty wewnętrzne i rozmowa. (Inaczej niż w manim-cue — nie kopiować tamtej konwencji.)
- **Nie forkuj Manima.** Używamy manimgl/CE przez ich API.
- **Defect-Studio to źródło logiki do portowania, nigdy zależność (D6).** Zero `punktukas-tools`.
- **Model fizyczny nie importuje Manima, GUI ani OpenGL.**
- **Ogólność (D22):** w `src/` nic specyficznego dla jednego przykładu (NV⁻ żyje w `examples/`);
  ogólne klocki testowane także na drugim przypadku.
- Zmiana `SPEC.md`/`PLAN.md` → runda `codex exec -s read-only`, wynik w `REVIEW-LOG.md` (D9).

## Strona postępów

`docs/progress/index.html` → artifact https://claude.ai/artifact/4Xb3ykVKYhiowEGJ6xttmU (prywatny).
Cała treść w bloku JSON `#data`. Aktualizacja przy: końcu fazy, spełnionym kryterium, nowym
demie (mp4/png przez `files` publikacji, ścieżki `demos/…`, `posters/…`; mp4 nie w gicie), rzeczy
do oceny prelegenta, decyzji, rundzie recenzji. Po edycji — publikacja tej samej ścieżki.

## Środowisko

`uv sync`, `uv run pytest`. Testy tylko lokalnie (D10). Piny `audioop-lts`, `setuptools<80.10.2`,
`pillow<13` są potrzebne do współistnienia CE i manimgl na Pythonie 3.13 — nie usuwać
(powody w `pyproject.toml`).
