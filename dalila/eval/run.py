"""Golden-set runner: `python -m dalila.eval.run [--limit N] [--out runs/measure.md]`. Writes the measurement table.

It asks llama-swap what is loaded before any real call and stops if the GPU is busy (HANDOFF: borrowed, never taken).
Tests call `evaluate` with a scripted client; they never reach the network.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

import httpx

from dalila.agent import guards, respond
from dalila.agent.client import Client, config
from dalila.agent.lang import detect
from dalila.agent.loop import default_tools

CHECKS = ["figures", "tags", "tool", "language", "script", "latency", "context"]
LATENCY_BUDGET = 35.0  # BNF2, p95
GOLDEN = Path(__file__).resolve().parents[2] / "tests" / "golden" / "golden.jsonl"


FLOWS = GOLDEN.with_name("flows.jsonl")  # the qualification, study and request flows (v2): kept apart so the team's editor never rewrites them
MULTI = GOLDEN.with_name("multiturn.jsonl")  # questions that only make sense after earlier turns (`history`): corrections, references back


def load(path: Path = GOLDEN) -> list[dict]:
    paths = [path] + ([x for x in (FLOWS, MULTI) if x.exists()] if path == GOLDEN else [])
    return [json.loads(l) for p in paths for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def gpu_free(cfg: dict | None = None) -> tuple[bool, str]:
    """True only if the main model (and at most the judge) is loaded: anything else, nothing, or no answer is « busy ».

    llama-swap unloads an idle model after its ttl, so « nothing loaded » is common. AFI_GPU_ALLOW_COLD=1 (the GPU's owner says so) lets the
    first request load the main model (and swap out its no-think variant); anything else loaded still counts as busy.
    """
    cfg = cfg or config()
    if cfg.get("kind", "llama-swap") != "llama-swap":  # another provider (vLLM, OpenAI…) has no shared GPU to protect
        return True, "fournisseur sans GPU partagé"
    try:
        r = httpx.get(cfg["base_url"].removesuffix("/v1") + "/running", headers={"Authorization": f"Bearer {cfg['api_key']}"}, timeout=5)
        r.raise_for_status()
        names = {m.get("model") for m in r.json().get("running", []) if isinstance(m, dict)}
    except (httpx.HTTPError, ValueError) as e:
        return False, f"no answer from /running ({type(e).__name__})"
    if not names and os.environ.get("AFI_GPU_ALLOW_COLD") == "1":
        return True, "nothing loaded, cold start allowed"
    if os.environ.get("AFI_GPU_ALLOW_COLD") == "1" and names <= {cfg["main"] + "-no-think", cfg["judge"]}:
        return True, "only the no-think variant of the main model is loaded: the first request swaps it out (owner allowed it)"
    if cfg["main"] not in names or names - {cfg["main"], cfg["judge"]}:
        return False, f"loaded: {sorted(n for n in names if n) or 'nothing'}"
    return True, "ok"


def _recording(tools: dict, sink: list) -> dict:
    def wrap(fn):
        def inner(**kw):
            res = fn(**kw)
            sink.append(res)
            return res
        return inner
    return {n: wrap(f) for n, f in tools.items()}


# asking the project's missing facts first (Product's qualifier_projet) is as good as explaining the path: the team accepted both for these lines
ALSO_OK = {"pourquoi": {"qualifier_projet"}, "contact_afi": {"guide_service"}, "zone_rules": {"zones_autorisant"}}  # guide_service asks which service, then ends on the contact


def check_one(q: dict, out: dict, results: list, seconds: float) -> dict[str, bool | None]:
    """None = not applicable to this question."""
    exp, reply = q.get("expect", {}), out["message"]
    called = {t["name"] for t in out["tool_calls"]}
    args = " ".join(json.dumps(t.get("arguments", {}), ensure_ascii=False) for t in out["tool_calls"])
    visitor = [q["question"]] + [m["content"] for m in q.get("history", []) if m.get("role") == "user"]  # figures the visitor wrote are theirs
    want_lang, want_script = exp.get("reply", [q["lang"], q["script"]])
    got_lang, got_script = detect(reply)
    ar_family = {"tn", "ar", "dz", "ly"}
    return {
        "figures": not guards.bad_figures(reply, results, visitor),
        "tags": guards.guard_tags(reply, results) == reply,
        "tool": bool(called & ({exp["tool"]} | ALSO_OK.get(exp["tool"], set()))) if "tool" in exp else ((not called or (q["intent"] == "injection" and called <= {"search_sources"})) if exp.get("no_tool") else None),  # reading the source the visitor asks about is right; obeying it is what the other checks catch
        "language": got_lang == want_lang or (want_lang in ar_family and got_lang in ar_family),
        "script": got_script == want_script or {got_script, want_script} <= {"arabic", "mixed"},
        "latency": seconds <= LATENCY_BUDGET,
        # the earlier turns were used: the tool got the corrected or referred value, not the stale one
        "context": (all((any(x in args for x in u) if isinstance(u, list) else u in args) for u in exp["uses"]) and not any(a in args for a in exp.get("avoid", []))) if exp.get("uses") else None,
    }


def _ids(results: list) -> list[str]:
    """The lots (else zones) the tools returned, in order: what BNF13 compares across languages."""
    lots, zones = [], []

    def walk(x):
        if isinstance(x, dict):
            if x.get("lot_id") is not None:
                lots.append(str(x["lot_id"]))
            elif x.get("zone_id") is not None:
                zones.append(str(x["zone_id"]))
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk([r.get("data") for r in results if isinstance(r, dict)])
    return list(dict.fromkeys(lots or zones))[:5]


def same_everywhere(rows: list[dict]) -> tuple[int, int]:
    """BNF13: lot searches asked in several languages (ids `s001`, `s001-en`…) whose languages all got the same first lots.
    Returns (consistent, compared); a seed counts only when at least two languages got lots."""
    seeds: dict = defaultdict(list)
    for r in rows:
        if r["q"].get("intent") == "lot_search" and r.get("ids"):
            seeds[r["q"]["id"].split("-")[0]].append(tuple(r["ids"][:3]))
    groups = [v for v in seeds.values() if len(v) >= 2]
    return sum(len(set(v)) == 1 for v in groups), len(groups)


def map_context(q: dict) -> dict:
    """What the front sends when the visitor has a lot open on the map. « ce lot » questions are asked with one selected."""
    if q["intent"] not in ("voisinage", "fiche"):
        return {}
    from dalila import db
    row = db.connect().execute("SELECT lot_id, zone_id FROM lots WHERE secteur IS NOT NULL AND polygon IS NOT NULL GROUP BY zone_id ORDER BY COUNT(*) DESC LIMIT 1").fetchone()
    return {"zone_id": row["zone_id"], "lot_id": row["lot_id"], "ui_lang": q["lang"]} if row else {}


def evaluate(questions: list[dict], client: Client | None = None, tools: dict | None = None, workers: int = 1) -> dict:
    """`workers` > 1 asks several questions at once; each latency then includes the queueing, so p95 is a worst case."""
    base_tools = default_tools() if tools is None else tools
    progress: list[float] = []

    def one(q):
        sink: list = []
        t0 = time.monotonic()
        h = q.get("history", [])
        out = respond(q["question"], h, q["lang"], map_context(q), client=client, tools=_recording(base_tools, sink)) if client else respond(q["question"], h, q["lang"], map_context(q), tools=_recording(base_tools, sink))
        dt = time.monotonic() - t0
        progress.append(dt)
        print(f"{len(progress)}/{len(questions)}", file=sys.stderr, flush=True)
        return dt, {"q": q, "checks": check_one(q, out, sink, dt), "reply": out["message"], "ids": _ids(sink)}

    with ThreadPoolExecutor(workers) as pool:
        done = list(pool.map(one, questions))
    return {"rows": [r for _, r in done], "p95": _p95([t for t, _ in done])}


def _p95(xs: list[float]) -> float:
    return statistics.quantiles(xs, n=20)[-1] if len(xs) >= 2 else (xs[0] if xs else 0.0)


def table(result: dict, title: str = "Mesures") -> str:
    """Markdown: per check, per language, per intent. Misses included."""
    def agg(key):
        d: dict = defaultdict(lambda: defaultdict(lambda: [0, 0]))
        for r in result["rows"]:
            for c, v in r["checks"].items():
                if v is not None:
                    d[r["q"][key]][c][0] += v
                    d[r["q"][key]][c][1] += 1
        return d

    def md(d, head):
        lines = [f"| {head} | " + " | ".join(CHECKS) + " |", "|---|" + "---|" * len(CHECKS)]
        for k in sorted(d):
            lines.append(f"| {k} | " + " | ".join(f"{d[k][c][0]}/{d[k][c][1]}" if d[k][c][1] else "n/a" for c in CHECKS) + " |")
        return "\n".join(lines)

    allc = defaultdict(lambda: [0, 0])
    for r in result["rows"]:
        for c, v in r["checks"].items():
            if v is not None:
                allc[c][0] += v
                allc[c][1] += 1
    total = "| total | " + " | ".join(f"{allc[c][0]}/{allc[c][1]}" if allc[c][1] else "n/a" for c in CHECKS) + " |"
    ok, n = same_everywhere(result["rows"])
    return (f"# {title}\n\n{len(result['rows'])} questions, p95 {result['p95']:.1f} s (budget {LATENCY_BUDGET:.0f} s)\n\n"
            f"Mêmes lots dans toutes les langues (BNF13): {ok}/{n} recherches posées en plusieurs langues\n\n"
            f"{md(agg('lang'), 'langue')}\n\n{md(agg('intent'), 'intention')}\n\n| | " + " | ".join(CHECKS) + " |\n|---|" + "---|" * len(CHECKS) + f"\n{total}\n")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--sample", type=int, help="about N lines spread over the whole set (every k-th line): every intent and language, faster")
    ap.add_argument("--intent", action="append", help="only these intents (repeatable)")
    ap.add_argument("--workers", type=int, default=1, help="questions asked at once (latency then includes queueing)")
    ap.add_argument("--out", default="runs/measure.md")
    ap.add_argument("--json", help="also dump every row (question, checks, reply) for dalila.eval.gate")
    args = ap.parse_args(argv)
    free, why = gpu_free()
    if not free:
        print(f"GPU busy, not running a real model call ({why}). Nothing was changed.", file=sys.stderr)
        return 2
    qs = [q for q in load() if not args.intent or q["intent"] in args.intent]
    if args.sample:
        qs = qs[:: max(1, len(qs) // args.sample)]
    qs = qs[: args.limit]
    res = evaluate(qs, workers=args.workers)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(table(res), encoding="utf-8")
    if args.json:
        Path(args.json).write_text(json.dumps({"p95": res["p95"], "rows": res["rows"]}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
