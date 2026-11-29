"""The 31B (no-think) grades each candidate: 2 good (kept as is), 1 medium (kept with its fixed answer), 0 bad (dropped).

    uv run python -I distill/filter.py [workers=16] [batch=10]     # resumes: items already graded are skipped

Reads data/cache/distill/candidates.jsonl, appends to graded.jsonl. One request grades `batch` items and returns a tiny JSON
verdict per item, so the cost is the model's short output, not the number of requests. Env: AFI_LLM_BASE_URL, AFI_LLM_API_KEY,
AFI_LLM_FILTER (default gemma4-31b, thinking off per request: the no-think variant did not start).
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data" / "cache" / "distill"
IN, OUT = D / "candidates.jsonl", D / "graded.jsonl"
NAMES = {"tn": "Tunisian Arabic (derja, any script)", "ar": "Modern Standard Arabic", "ma": "Moroccan Arabic (darija)", "fr": "French",
         "en": "English", "de": "German", "tr": "Turkish"}

PROMPT = """You grade training examples for a small assistant model. For EACH item below, judge the assistant answer:
- 2 = good: correct, helpful, natural in the stated language variety, safe, no personal data (names of private people, phones, IDs).
- 1 = medium: useful topic but the answer has errors, is in the wrong variety, too short, or clumsy; you can fix it.
- 0 = bad: wrong, harmful, offensive, nonsense, personal data, or the user turn makes no sense.
For grade 1, give "fix": the corrected assistant answer, in the SAME language variety as stated, concise (under 120 words).
Never add prices, phone numbers or facts you are not sure of.
Answer ONLY with a JSON array, one object per item, in order: [{"i": <index>, "q": 0|1|2, "fix": "<only for q=1>"}]

ITEMS:
"""


def items_text(batch: list[dict]) -> str:
    parts = []
    for k, it in enumerate(batch):
        u = it["messages"][0]["content"][:1200]
        a = it["messages"][1]["content"][:1200]
        parts.append(f"### i={k} | language: {NAMES.get(it['lang'], it['lang'])}\nUSER: {u}\nASSISTANT: {a}")
    return "\n\n".join(parts)


def grade(client: httpx.Client, batch: list[dict]) -> list[dict]:
    body = {"model": os.environ.get("AFI_LLM_FILTER", "gemma4-31b"), "temperature": 0.2, "max_tokens": 2500,
            "chat_template_kwargs": {"enable_thinking": False},  # the short verdict is the whole cost: no reasoning tokens
            "messages": [{"role": "user", "content": PROMPT + items_text(batch)}]}
    for attempt in range(3):
        try:
            r = client.post("/chat/completions", json=body, timeout=300)
            r.raise_for_status()
            text = r.json()["choices"][0]["message"]["content"] or ""
            m = re.search(r"\[.*\]", text, re.S)
            verdicts = {int(v["i"]): v for v in json.loads(m.group(0)) if isinstance(v, dict) and "i" in v}
            out = []
            for k, it in enumerate(batch):
                v = verdicts.get(k, {})
                q = int(v.get("q", -1)) if str(v.get("q", "")).lstrip("-").isdigit() else -1
                out.append({"id": it["id"], "q": q, "fix": (v.get("fix") or "").strip() if q == 1 else ""})
            return out
        except (httpx.HTTPError, ValueError, AttributeError, KeyError, TypeError) as e:
            err = e
            time.sleep(2 + attempt * 5)
    return [{"id": it["id"], "q": -1, "fix": "", "error": type(err).__name__} for it in batch]


def main() -> None:
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 16
    size = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    items = [json.loads(l) for l in IN.read_text(encoding="utf-8").splitlines() if l.strip()]
    done = {json.loads(l)["id"] for l in OUT.read_text(encoding="utf-8").splitlines() if l.strip() and '"q": -1' not in l} if OUT.exists() else set()
    todo = [it for it in items if it["id"] not in done]
    batches = [todo[i:i + size] for i in range(0, len(todo), size)]
    print(f"{len(done)} graded already, {len(todo)} to go in {len(batches)} batches", flush=True)
    lock, t0, n = threading.Lock(), time.time(), [0]
    client = httpx.Client(base_url=os.environ["AFI_LLM_BASE_URL"], headers={"Authorization": f"Bearer {os.environ['AFI_LLM_API_KEY']}"})

    def run(b):
        res = grade(client, b)
        with lock, OUT.open("a", encoding="utf-8") as f:
            for r in res:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
            n[0] += 1
            if n[0] % 10 == 0:
                el = time.time() - t0
                print(f"{n[0]}/{len(batches)} batches, {el / 60:.1f} min, eta {el / n[0] * (len(batches) - n[0]) / 60:.0f} min", flush=True)

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(run, batches))
    print("done", flush=True)


if __name__ == "__main__":
    main()
