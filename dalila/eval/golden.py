"""Deterministic probes: does a wording reach its concept? No model. Used by the learning cycle's « no regression » check
and by the before/after measurement (BNF17). The real-model golden set (answers, figures, languages) is dalila.eval.run.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from dalila.ontology import find_concepts, graph
from dalila.ontology.build import AFI

ROOT = Path(__file__).resolve().parents[2] / "tests" / "golden"


def load(name: str = "probes.jsonl") -> list[dict]:
    return [json.loads(l) for l in (ROOT / name).read_text(encoding="utf-8").splitlines() if l.strip()]


def _reached(text: str, extra) -> set[str]:
    g, _ = graph(extra)
    out = set(find_concepts(text, extra))
    for c in list(out):  # a project word reaches its secteur too
        out |= {str(o).removeprefix(str(AFI)) for o in g.objects(AFI[c], AFI.pourSecteur)}
    return out


def score(extra=None, name: str = "probes.jsonl") -> dict:
    """{'all': 0..1, 'by_lang': {lang: 0..1}, 'passed': n, 'total': n}"""
    probes = load(name)
    hit, by = 0, defaultdict(lambda: [0, 0])
    for p in probes:
        ok = p["concept"] in _reached(p["text"], extra)
        hit += ok
        by[p["lang"]][0] += ok
        by[p["lang"]][1] += 1
    return {"all": hit / len(probes) if probes else 1.0, "passed": hit, "total": len(probes), "by_lang": {l: a / b for l, (a, b) in by.items()}}
