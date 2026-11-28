"""The curated secteurs `(id, label_fr, label_ar, keywords regex)`, read as data from scripts/secteurs.py, the one place they are written
(Product's seed reads the same file the same way, so the list lives once). First match wins, specific before general."""
import ast
from pathlib import Path


def _load() -> list[tuple[str, str, str, str]]:
    tree = ast.parse((Path(__file__).resolve().parents[2] / "scripts" / "secteurs.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == "SECTEURS":
            return ast.literal_eval(node.value)
    raise RuntimeError("SECTEURS not found in scripts/secteurs.py")


SECTEURS = _load()
