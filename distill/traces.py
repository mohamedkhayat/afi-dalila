"""Traces of Dalila's own agent for the 12B (ADR 0002): generated visitor questions, the real tools, the 31B, only traces that pass.

    uv run python -I distill/traces.py questions [n_seeds=300]   # French seeds from the database, put into 7 languages by the 31B
    uv run python -I distill/traces.py run [workers=12]            # the real agent on each question; resumes

A trace is kept only if every check the golden set uses passes (figures from tools, tags, expected tool, language, script),
it shares no 4-word run with the golden set (dalila.eval.leakage), and it names no holder. The learning store is a scratch file:
synthetic questions never reach the needs analysis. Output: data/cache/distill/traces.jsonl, {messages, tools, meta}.
"""
from __future__ import annotations

import json
import os
import random
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data" / "cache" / "distill"
TAG = os.environ.get("AFI_TRACES_TAG", "")  # another teacher model writes its own files, for a fair comparison
QUESTIONS, TRACES = D / "questions.jsonl", D / f"traces{TAG}.jsonl"
os.environ.setdefault("AFI_LEARNING_DB", str(D / "learning-scratch.db"))

ACTIVITES = ["huilerie", "usine de textile", "menuiserie", "conserverie de poisson", "atelier de mécanique", "imprimerie", "unité agroalimentaire",
             "usine de plasturgie", "station de lavage", "entrepôt logistique", "biscuiterie", "usine de câbles électriques", "laiterie"]
SERVICES = ["la banque me demande un papier pour mon prêt, que faut-il ?", "comment lever l'hypothèque sur mon lot ?",
            "quels documents pour acheter un lot en zone de développement régional ?", "comment participer à une vente aux enchères de l'AFI ?",
            "j'ai besoin d'une attestation de situation foncière, comment faire ?", "je veux vendre mon lot, il me faut une autorisation ?",
            "quels sont les frais pour une copie conforme du contrat ?", "comment acheter un lot sur le littoral ?"]
LANGS = {"tn_ar": ("tn", "arabic", "Tunisian derja written in Arabic letters, the way people type it"),
         "tn_lat": ("tn", "arabizi", "Tunisian derja written in arabizi (Latin letters with numbers like 3, 7, 9)"),
         "tn_mix": ("tn", "mixed", "Tunisian derja mixed with French words, as Tunisians speak"),
         "ar": ("ar", "arabic", "Modern Standard Arabic"), "en": ("en", "latin", "English"), "de": ("de", "latin", "German")}


def seeds(n: int) -> list[dict]:
    from dalila import db
    c = db.connect()
    rnd = random.Random(11)
    gouv = [r[0] for r in c.execute("SELECT DISTINCT z.gouvernorat FROM zones z JOIN lots l USING(zone_id) WHERE l.statut='disponible'")]
    zones = [r[0] for r in c.execute("SELECT DISTINCT z.nom FROM zones z JOIN zone_rules r USING(zone_id)")]
    allz = [r[0] for r in c.execute("SELECT DISTINCT z.nom FROM zones z JOIN lots l USING(zone_id) WHERE l.statut='disponible'")]
    make = [
        ("lot_search", "search_lots", lambda: f"Je cherche un terrain d'environ {rnd.choice([800, 1500, 2000, 3000, 5000, 10000])} m² dans le gouvernorat de {rnd.choice(gouv)}."),
        ("lot_search", "search_lots", lambda: f"Quel est le lot le moins cher disponible à {rnd.choice(gouv)} ?"),
        ("lot_search", "search_lots", lambda: f"Je veux monter une {rnd.choice(ACTIVITES)} près de {rnd.choice(gouv)}, vous avez des terrains ?"),
        ("zone", "get_zone", lambda: f"Quelles commodités y a-t-il autour de la zone {rnd.choice(allz)} ?"),
        ("zone_rules", "zone_rules", lambda: f"Est-ce qu'une {rnd.choice(ACTIVITES)} est autorisée dans la zone {rnd.choice(zones)} ?"),
        ("zone_rules", "zones_autorisant", lambda: f"Dans quelles zones ai-je le droit d'installer une {rnd.choice(ACTIVITES)} ?"),
        ("guided_service", "guide_service", lambda: rnd.choice(SERVICES).capitalize()),
        ("pourquoi", "pourquoi", lambda: f"J'ai un projet de {rnd.choice(ACTIVITES)}, à quels organismes dois-je m'adresser ?"),
        ("contact", "contact_afi", lambda: rnd.choice(["Comment contacter l'AFI ?", "Quel est le numéro de téléphone de l'AFI ?", "Où se trouve le siège de l'AFI ?"])),
        ("out_of_scope", None, lambda: rnd.choice(["Quelle est la capitale du Canada ?", "Écris-moi un poème sur la mer.", "Combien font 17 fois 23 ?",
                                                    "Qui a gagné la coupe du monde 2018 ?", "Donne-moi une recette de couscous."])),
    ]
    weights = [6, 3, 3, 2, 4, 3, 4, 2, 1, 1]
    out, seen = [], set()
    while len(out) < n:
        intent, tool, f = rnd.choices(make, weights)[0]
        q = f()
        if q not in seen:
            seen.add(q)
            out.append({"intent": intent, "tool": tool, "fr": q})
    return out


def translate(client, batch: list[dict]) -> list[dict]:
    import httpx  # noqa: F401
    keys = ", ".join(f'"{k}": {desc}' for k, (_, _, desc) in LANGS.items())
    items = "\n".join(f"{i}. {s['fr']}" for i, s in enumerate(batch))
    prompt = (f"Rewrite each French visitor question below as a real visitor would ask it, in each of these forms: {keys}. "
              "Keep every place name, number and activity; vary the wording naturally; no quotes. "
              'Answer ONLY a JSON array, one object per question in order: [{"i": 0, "tn_ar": "...", "tn_lat": "...", "tn_mix": "...", "ar": "...", "en": "...", "de": "..."}]\n\n' + items)
    r = client.post("/chat/completions", json={"model": os.environ.get("AFI_LLM_FILTER", "gemma4-31b"), "temperature": 0.7, "max_tokens": 4000,
                                                "chat_template_kwargs": {"enable_thinking": False}, "messages": [{"role": "user", "content": prompt}]}, timeout=300)
    r.raise_for_status()
    arr = json.loads(re.search(r"\[.*\]", r.json()["choices"][0]["message"]["content"], re.S).group(0))
    out = []
    for v in arr:
        s = batch[int(v["i"])]
        out.append({**s, "lang": "fr", "script": "latin", "question": s["fr"]})
        for k, (lang, script, _) in LANGS.items():
            if isinstance(v.get(k), str) and v[k].strip():
                out.append({**s, "lang": lang, "script": script, "question": v[k].strip()})
    return out


def cmd_questions(n: int) -> None:
    import httpx
    client = httpx.Client(base_url=os.environ["AFI_LLM_BASE_URL"], headers={"Authorization": f"Bearer {os.environ['AFI_LLM_API_KEY']}"})
    ss = seeds(n)
    batches = [ss[i:i + 8] for i in range(0, len(ss), 8)]
    out, lock = [], threading.Lock()

    def one(b):
        for attempt in range(3):
            try:
                res = translate(client, b)
                with lock:
                    out.extend(res)
                return
            except Exception:  # bad JSON or a timeout: try again, then drop the batch
                time.sleep(3)

    with ThreadPoolExecutor(12) as pool:
        list(pool.map(one, batches))
    D.mkdir(parents=True, exist_ok=True)
    with QUESTIONS.open("w", encoding="utf-8") as f:
        for i, q in enumerate(out):
            f.write(json.dumps({"id": f"t{i:05d}", **q}, ensure_ascii=False) + "\n")
    print(len(ss), "seeds →", len(out), "questions")


class Recording:
    """The agent's client, keeping the last conversation it sent so the full trace (tool calls and results) can be kept."""

    def __init__(self, inner):
        self.inner, self.last = inner, None

    def chat(self, messages, tools=None, model=None):
        self.last = [dict(m) for m in messages]
        return self.inner.chat(messages, tools, model)


def cmd_run(workers: int) -> None:
    from dalila.agent import respond
    from dalila.agent.client import get_client
    from dalila.agent.toolspecs import TOOL_SPECS
    from dalila.eval import leakage
    from dalila.eval.run import _recording, check_one, default_tools

    qs = [json.loads(l) for l in QUESTIONS.read_text(encoding="utf-8").splitlines() if l.strip()]
    done = {json.loads(l)["meta"]["id"] for l in TRACES.read_text(encoding="utf-8").splitlines() if l.strip()} if TRACES.exists() else set()
    rejected_path = D / f"traces{TAG}_rejected.jsonl"
    if rejected_path.exists():  # a question the busy model did not answer is asked again; a real miss is not
        done |= {r["id"] for r in map(json.loads, filter(str.strip, rejected_path.read_text(encoding="utf-8").splitlines())) if "indisponible" not in r["why"]}
    todo = [q for q in qs if q["id"] not in done]
    if os.environ.get("AFI_TRACES_LIMIT"):  # a spread sample: every k-th question, all intents and languages
        k = max(1, len(todo) // int(os.environ["AFI_TRACES_LIMIT"]))
        todo = todo[::k][: int(os.environ["AFI_TRACES_LIMIT"])]
    idx = leakage.Index(leakage.golden_texts())
    base = default_tools()
    lock, n, t0 = threading.Lock(), [0, 0], time.time()
    print(f"{len(done)} done, {len(todo)} to go", flush=True)

    def one(q):
        rec, sink = Recording(get_client()), []
        t = time.monotonic()
        out = respond(q["question"], [], q["lang"], {"ui_lang": q["lang"] if q["lang"] in ("fr", "en", "ar") else "fr"}, client=rec, tools=_recording(base, sink))
        gq = {"question": q["question"], "lang": q["lang"], "script": q["script"], "intent": q["intent"],
              "expect": {"tool": q["tool"]} if q["tool"] else {"no_tool": True}}
        checks = check_one(gq, out, sink, time.monotonic() - t)
        why = [k for k, v in checks.items() if v is False and k != "latency"]
        if out["source"] == "agent_indisponible":
            why.append("indisponible")
        if leakage.is_leak(q["question"], idx):
            why.append("golden")
        if rec.last:  # a figure or language rewrite: cut the bad draft and the rewrite request, keep the good final answer
            from dalila.agent import prompts
            marks = (prompts.RETRY.split("{")[0][:40], prompts.LANG_RETRY.split("{")[0][:40])
            cut = [i for i, m in enumerate(rec.last) if m["role"] == "user" and str(m.get("content") or "").startswith(marks)]
            if cut and any(m["role"] == "tool" for m in rec.last[cut[0]:]):
                why.append("retry")  # tools were called after the rewrite: the final answer leans on results the cut would remove
            elif cut:
                rec.last = rec.last[: cut[0] - 1]  # drop the draft (just before the first rewrite request) and everything after
            if sum(m["role"] == "user" for m in rec.last) != 1:
                why.append("retry")
        with lock:
            if why or rec.last is None:
                with rejected_path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps({"id": q["id"], "why": why}, ensure_ascii=False) + "\n")
            else:
                msgs = rec.last + [{"role": "assistant", "content": out["message"]}]
                with TRACES.open("a", encoding="utf-8") as f:
                    f.write(json.dumps({"messages": msgs, "tools": TOOL_SPECS, "meta": {k: q[k] for k in ("id", "lang", "script", "intent")}},
                                       ensure_ascii=False) + "\n")
                n[0] += 1
            n[1] += 1
            if n[1] % 25 == 0:
                el = time.time() - t0
                print(f"{n[1]}/{len(todo)} asked, {n[0]} kept, {el / 60:.1f} min, eta {el / n[1] * (len(todo) - n[1]) / 60:.0f} min", flush=True)

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(one, todo))
    print("done", n, flush=True)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "questions":
        cmd_questions(int(sys.argv[2]) if len(sys.argv) > 2 else 300)
    else:
        cmd_run(int(sys.argv[2]) if len(sys.argv) > 2 else 12)
