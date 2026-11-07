"""Refresh the scene code shown under each demo on the progress page.

Each demo in the page's ``#data`` block may name a ``source`` file and the top-level ``names``
(constants, functions, classes) its scene uses; this copies their current source, with the
file's imports, into the demo's ``code`` field.

Run: ``uv run python tools/progress_code.py``
"""

import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "progress" / "index.html"
BLOCK = re.compile(r'(<script type="application/json" id="data">)(.*?)(</script>)', re.DOTALL)


def snippet(path: Path, names: list[str]) -> str:
    text = path.read_text(encoding="utf-8")
    tree = ast.parse(text)
    imports, parts = [], {}
    for node in tree.body:
        source = ast.get_source_segment(text, node)
        if isinstance(node, ast.Import | ast.ImportFrom):
            imports.append(source)
        elif isinstance(node, ast.FunctionDef | ast.ClassDef):
            parts[node.name] = source
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    parts[target.id] = source
    missing = [name for name in names if name not in parts]
    if missing:
        raise SystemExit(f"{path}: no top-level {missing}")
    return "\n".join(imports) + "\n\n\n" + "\n\n\n".join(parts[name] for name in names) + "\n"


def main() -> None:
    page = PAGE.read_text(encoding="utf-8")
    match = BLOCK.search(page)
    data = json.loads(match.group(2))
    for demo in data["demos"]:
        if "source" in demo:
            demo["code"] = snippet(ROOT / demo["source"], demo["names"])
    block = "\n" + json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    PAGE.write_text(page[: match.start(2)] + block + page[match.end(2) :], encoding="utf-8")


if __name__ == "__main__":
    main()
