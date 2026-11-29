"""Keep the golden set out of the 12B's training data (SPEC: « golden-set questions excluded by an n-gram overlap check »).

`python -m dalila.eval.leakage train.jsonl clean.jsonl` writes the examples that share nothing with a golden question and reports what it dropped.
Every golden line counts, drafts and unchecked ones included: the test set must stay unseen whatever its status.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from dalila.ontology.build import norm

N = 4  # a shared run of 4 words is a copy, in any language
GOLDEN = Path(__file__).resolve().parents[2] / "tests" / "golden" / "golden.jsonl"


def _tokens(text: str) -> list[str]:
    return norm(text).split()


def _grams(tokens: list[str]) -> set[tuple]:
    return {tuple(tokens[i:i + N]) for i in range(len(tokens) - N + 1)}


class Index:
    def __init__(self, texts):
        self.full: set[str] = set()
        self.grams: set[tuple] = set()
        for t in texts:
            tok = _tokens(t)
            if tok:
                self.full.add(" ".join(tok))
                self.grams |= _grams(tok)


def golden_texts(path: Path = GOLDEN) -> list[str]:
    # the v2 flow lines and the multi-turn lines are test questions too: never trained on, their earlier turns included
    extra = [path.with_name(n) for n in ("flows.jsonl", "multiturn.jsonl")]
    paths = [path] + ([x for x in extra if x.exists()] if path == GOLDEN else [])
    rows = [json.loads(l) for p in paths for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    return [q["question"] for q in rows] + [m["content"] for q in rows for m in q.get("history", []) if m.get("role") == "user"]


def is_leak(text: str, idx: Index) -> str | None:
    """Why this text must not be trained on, or None."""
    tok = _tokens(text)
    if not tok:
        return None
    s = " ".join(tok)
    if s in idx.full:
        return "same_as_golden"
    if any(len(g.split()) >= 3 and f" {g} " in f" {s} " for g in idx.full):
        return "contains_golden"
    if _grams(tok) & idx.grams:
        return "shares_4gram"
    return None


def user_texts(example: dict) -> list[str]:
    return [m["content"] for m in example.get("messages", []) if m.get("role") == "user" and isinstance(m.get("content"), str)]


def filter_training(examples: list[dict], golden: list[str] | None = None) -> tuple[list[dict], list[tuple[int, str]]]:
    """(kept, dropped as (position, reason)) for chat examples `{messages, tools}`."""
    idx = Index(golden_texts() if golden is None else golden)
    kept, dropped = [], []
    for i, ex in enumerate(examples):
        why = next((r for t in user_texts(ex) if (r := is_leak(t, idx))), None)
        (dropped.append((i, why)) if why else kept.append(ex))
    return kept, dropped


def main(argv=None):
    src, dst = (argv or sys.argv[1:])[:2]
    examples = [json.loads(l) for l in Path(src).read_text(encoding="utf-8").splitlines() if l.strip()]
    kept, dropped = filter_training(examples)
    Path(dst).write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in kept), encoding="utf-8")
    print(f"kept {len(kept)} of {len(examples)}; dropped {len(dropped)}: " + ", ".join(f"#{i} {why}" for i, why in dropped[:10]))


if __name__ == "__main__":
    main()
