"""Write ``src/physics_manim/core/data/zeff.yaml``: Clementi–Raimondi effective charges.

Run: ``uvx --with mendeleev python tools/zeff_table.py``. The mendeleev package (used only
here, not a dependency) carries the published tables; ``method="clementi"`` is explicit
because its default is Slater's rules. Every occupied subshell of the ground configuration of
H–Rn (Z = 1–86) is written, rounded to 4 decimals.
"""

import json
from pathlib import Path

from mendeleev import element

HEADER = """\
# Clementi & Raimondi, J. Chem. Phys. 38, 2686 (1963) for H-Kr, and Clementi, Raimondi &
# Reinhardt, J. Chem. Phys. 47, 1300 (1967) for Rb-Rn: every occupied subshell of the ground
# configuration. Written by tools/zeff_table.py from the mendeleev package (method="clementi").
"""


def main() -> None:
    table = {}
    for number in range(1, 87):
        atom = element(number)
        shells = {}
        for (n, letter), _ in sorted(atom.ec.conf.items()):
            charge = atom.zeff(n=n, o=letter, method="clementi")
            if charge is not None:
                shells[f"{n}{letter}"] = round(float(charge), 4)
        table[atom.symbol] = shells
    out = Path(__file__).parents[1] / "src/physics_manim/core/data/zeff.yaml"
    out.write_text(HEADER + json.dumps(table, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
