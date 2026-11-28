"""Golden-set runner: `python -m dalila.eval.run [--limit N] [--out runs/measure.md]`. Writes the measurement table.

It asks llama-swap what is loaded before any real call and stops if the GPU is busy (HANDOFF: borrowed, never taken).
Tests call `evaluate` with a scripted client; they never reach the network.
"""
from __future__ import annotations

import argparse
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

CHECKS = ["figures", "tags", "tool", "language", "script", "latency"]
LATENCY_BUDGET = 35.0  # BNF2, p95
GOLDEN = Path(__file__).resolve().parents[2] / "tests" / "golden" / "golden.jsonl"


def load(path: Path = GOLDEN) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def gpu_free(cfg: dict | None = None) -> tuple[bool, str]:
    """True only if the main model (and at most the judge) is loaded: anything else, nothing, or no answer is « busy ».

    llama-swap unloads an idle model after its ttl, so « nothing loaded » is common. AFI_GPU_ALLOW_COLD=1 (the GPU's owner says so) lets the
    first request load the main model; anything else loaded still counts as busy.
    """
    cfg = cfg or config()
    try:
        r = httpx.get(cfg["base_url"].removesuffix("/v1") + "/running", headers={"Authorization": f"Bearer {cfg['api_key']}"}, timeout=5)
        r.raise_for_status()
        names = {m.get("model") for m in r.json().get("running", []) if isinstance(m, dict)}
    except (httpx.HTTPError, ValueError) as e:
        return False, f"no answer from /running ({type(e).__name__})"
    if not names and os.environ.get("AFI_GPU_ALLOW_COLD") == "1":
        return True, "nothing loaded, cold start allowed"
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


def check_one(q: dict, out: dict, results: list, seconds: float) -> dict[str, bool | None]:
    """None = not applicable to this question."""
    exp, reply = q.get("expect", {}), out["message"]
    called = {t["name"] for t in out["tool_calls"]}
    want_lang, want_script = exp.get("reply", [q["lang"], q["script"]])
    got_lang, got_script = detect(reply)
    ar_family = {"tn", "ar", "dz", "ly"}
    return {
        "figures": not guards.bad_figures(reply, results, [q["question"]]),
        "tags": guards.guard_tags(reply, results) == reply,
        "tool": (exp["tool"] in called) if "tool" in exp else (not called if exp.get("no_tool") else None),
        "language": got_lang == want_lang or (want_lang in ar_family and got_lang in ar_family),
        "script": got_script == want_script or {got_script, want_script} <= {"arabic", "mixed"},
        "latency": seconds <= LATENCY_BUDGET,
    }


def evaluate(questions: list[dict], client: Client | None = None, tools: dict | None = None) -> dict:
    rows, times = [], []
    base_tools = default_tools() if tools is None else tools
    for q in questions:
        sink: list = []
        t0 = time.monotonic()
        out = respond(q["question"], [], q["lang"], {}, client=client, tools=_recording(base_tools, sink)) if client else respond(q["question"], [], q["lang"], {}, tools=_recording(base_tools, sink))
        dt = time.monotonic() - t0
        times.append(dt)
        rows.append({"q": q, "checks": check_one(q, out, sink, dt), "reply": out["message"]})
    return {"rows": rows, "p95": _p95(times)}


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
    return (f"# {title}\n\n{len(result['rows'])} questions, p95 {result['p95']:.1f} s (budget {LATENCY_BUDGET:.0f} s)\n\n"
            f"{md(agg('lang'), 'langue')}\n\n{md(agg('intent'), 'intention')}\n\n| | " + " | ".join(CHECKS) + " |\n|---|" + "---|" * len(CHECKS) + f"\n{total}\n")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--out", default="runs/measure.md")
    ap.add_argument("--json", help="also dump every row (question, checks, reply) for dalila.eval.gate")
    args = ap.parse_args(argv)
    free, why = gpu_free()
    if not free:
        print(f"GPU busy, not running a real model call ({why}). Nothing was changed.", file=sys.stderr)
        return 2
    qs = load()[: args.limit]
    res = evaluate(qs)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(table(res), encoding="utf-8")
    if args.json:
        Path(args.json).write_text(json.dumps({"p95": res["p95"], "rows": res["rows"]}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
