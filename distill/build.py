"""The training mix for the 12B: graded language data (2 as is, 1 with the 31B's fix, 0 dropped) + the agent's traces.

    uv run python -I distill/build.py      # writes data/cache/distill/train.jsonl and val.jsonl, prints the mix

Every user turn is checked against the golden set (dalila.eval.leakage) once more: a test question is never trained on.
"""
from __future__ import annotations

import json
import random
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data" / "cache" / "distill"
TRACE_WEIGHT = 3


def lines(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []


def main() -> None:
    from dalila.eval import leakage
    idx = leakage.Index(leakage.golden_texts())
    cands = {c["id"]: c for c in lines(D / "candidates.jsonl")}
    grades = {}
    for g in lines(D / "graded.jsonl"):
        if g["q"] >= 0:
            grades[g["id"]] = g  # the last valid grade wins (reruns of failed batches)
    out, why = [], Counter()
    for cid, g in grades.items():
        c = cands.get(cid)
        if not c or g["q"] == 0:
            why["bad"] += 1
            continue
        msgs = [dict(m) for m in c["messages"]]
        if g["q"] == 1:
            if not g["fix"]:
                why["medium_no_fix"] += 1
                continue
            msgs[-1]["content"] = g["fix"]
        if any(m["role"] == "user" and leakage.is_leak(m["content"], idx) for m in msgs):
            why["golden"] += 1
            continue
        out.append({"messages": msgs, "meta": {"source": c["source"], "lang": c["lang"], "grade": g["q"]}})
    for t in (t for p in sorted(D.glob("traces*.jsonl")) if "rejected" not in p.name for t in lines(p)):  # every teacher's kept traces
        out.append({"messages": t["messages"], "tools": t["tools"], "meta": {"source": "traces", **t["meta"]}})
    rnd = random.Random(5)
    rnd.shuffle(out)
    n_val = max(50, len(out) // 20)
    train = out[n_val:]
    train += [o for o in train if o["meta"]["source"] == "traces"] * (TRACE_WEIGHT - 1)  # few agent traces among much Q&A: count them more
    rnd.shuffle(train)
    for name, part in (("val.jsonl", out[:n_val]), ("train.jsonl", train)):
        with (D / name).open("w", encoding="utf-8") as f:
            for o in part:
                f.write(json.dumps(o, ensure_ascii=False) + "\n")
    print(len(train), "train (traces x", TRACE_WEIGHT, "),", n_val, "val; dropped", dict(why))
    print(dict(Counter((o["meta"]["source"], o["meta"].get("lang")) for o in out)))


if __name__ == "__main__":
    main()
