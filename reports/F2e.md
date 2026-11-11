# F2e — raport

- Pliki: `core/config.py`, `core/quantum_chem.py`, `studio/document.py`,
  `studio/orbital_panel.py`, `tests/test_f2e.py`, `tests/test_studio_orbitals.py`,
  `tools/f2e_compare.py`.
- `radial` przechodzi przez wszystkie rekordy, centra, hybrydy, pary i kombinacje.
  Domyślna wartość konstruktorów i brak pola YAML to `hydrogenic`; zapis starych
  rekordów zachowuje dotychczasowy format. Cache uwzględnia model przez klucze rekordów
  i baz atomowych. Nowe presety Studio biorą `NEW_ORBITAL_RADIAL` z `studio/document.py`.
  Combo z podpowiedzią używa zwykłej transakcji dokumentu (jeden krok undo).
- Normalizacja analityczna: przy a = Z/(n a0),
  N = sqrt((2a)^(2n+1)/(2n)!). Całka numeryczna dla n=1..6 i trzech Z zgadza się
  z 1 do 1e-6 dla każdego l. Testy obejmują też YAML, błędy radial, wszystkie presety,
  menu, undo, cache i piksele domyślnego modelu.
- `F2e-compare.png`: 16 paneli ManimGL; 3p–3p, odległość 2,8 Å, Cl z Clementiego
  (Z=6,1161), Na z jawnym Z=2,5, izopowierzchnie 90% prawdopodobieństwa,
  wspólna skala i kamera. Obraz obejrzany po poprawieniu kadru: Slater usuwa małe
  wewnętrzne płaty radialne modelu hydrogenic; w Cl–Na płaty Na są większe, a układ
  faz asymetryczny. Rozłączenie płatów π przy tym progu nie oznacza dodatkowej
  płaszczyzny węzłowej.

**Sprzeczność w kryterium akceptacji:** dokładny wzór D30 daje R(0)=0 dla n>1,
więc 2s ma zero w punkcie jądra (bez zmiany znaku i bez radialnej powłoki węzłowej).
W σ* Cl–Cl ogon drugiego centrum daje dodatkowe dwa zera przy jądrach.
Dla powyższej geometrii zera na osi to z = −1,3866654984, 0, +1,3866654984 Å,
przy jądrach ±1,4 Å. Atomowe 3p Slatera nie ma żadnych radialnych węzłów dla r>0;
środkowa płaszczyzna molekularna jest dokładna. Test żądający jednej zmiany znaku
na całym odcinku pozostaje jawnym `xfail(strict=True)`. Nie zmieniono wzoru D30,
PLAN ani SPEC, żeby ukryć tę sprzeczność.

Wyniki pełnego pytest: w trakcie.
