"""Candidate pool for the 12B (before the 31B filter): chat pairs from the open datasets fetched by distill/fetch.py.

    uv run python -I distill/sample.py      # writes data/cache/distill/candidates.jsonl

Each line: {id, source, licence, lang, kind, messages:[{role, content}…]}. Long items are skipped (short examples train fast and
match Dalila's turns). Golden-set questions never enter (dalila.eval.leakage, checked again in distill/build.py).
"""
from __future__ import annotations

import json
import random
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "cache" / "distill" / "raw"
OUT = ROOT / "data" / "cache" / "distill" / "candidates.jsonl"
MAX_CHARS = 2500
AYA = {"arb": ("ar", 1500), "ary": ("ma", 800), "fra": ("fr", 1200), "eng": ("en", 800), "deu": ("de", 800), "tur": ("tr", 400)}
TN_QA, TN_MSA = 4000, 1000


def rows(name: str) -> list[dict]:
    return pq.read_table(next((RAW / name).rglob("*.parquet"))).to_pylist()


def pair(user: str, assistant: str) -> list[dict] | None:
    user, assistant = (user or "").strip(), (assistant or "").strip()
    if not user or not assistant or len(user) + len(assistant) > MAX_CHARS:
        return None
    return [{"role": "user", "content": user}, {"role": "assistant", "content": assistant}]


def main() -> None:
    rnd = random.Random(7)
    out = []

    def add(i, source, lic, lang, kind, msgs):
        if msgs:
            out.append({"id": f"{source}-{i}", "source": source, "licence": lic, "lang": lang, "kind": kind, "messages": msgs})

    qa = rows("tn_qa")
    rnd.shuffle(qa)
    for i, r in enumerate(qa[: TN_QA * 2]):
        if sum(1 for o in out if o["source"] == "tn_qa") >= TN_QA:
            break
        add(i, "tn_qa", "CC-BY-4.0", "tn", "qa", pair(r["instruction"], r["response"]))

    for i, r in enumerate(rows("tn_msa")[:TN_MSA]):
        tn, msa = r.get("chunk_text"), r.get("cleaned_msa_translation") or r.get("msa_translation")
        if i % 2:
            add(i, "tn_msa", "CC-BY-4.0", "tn", "tn2msa", pair(f"ترجم إلى العربية الفصحى:\n{tn}", msa))
        else:
            add(i, "tn_msa", "CC-BY-4.0", "tn", "msa2tn", pair(f"قولها بالتونسي:\n{msa}", tn))

    aya = rows("aya")
    rnd.shuffle(aya)
    for code, (lang, n) in AYA.items():
        picked = [r for r in aya if r["language_code"] == code][: n * 2]
        k = 0
        for i, r in enumerate(picked):
            if k >= n:
                break
            m = pair(r["inputs"], r["targets"])
            if m:
                add(f"{code}{i}", "aya", "Apache-2.0", lang, "qa", m)
                k += 1

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as f:
        for o in out:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
    from collections import Counter
    print(len(out), dict(Counter((o["source"], o["lang"]) for o in out)))


if __name__ == "__main__":
    main()
