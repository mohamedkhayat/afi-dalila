"""Score routing rules on the cache written by bench_route.py: per set, how often the clip reached the right engine, the word
error of what the rule returns, and the CPU time it costs.

    uv run python -I docs/evaluations/stt/route_eval.py data/cache/asr/cache.json
"""
import json
import os
import re
import sys
import unicodedata
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
from dalila.agent.lang import detect as text_lang

AR = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"})
ARABIC = re.compile("[؀-ۿ]")


def norm(t):
    t = unicodedata.normalize("NFKC", t or "").lower()
    t = re.sub("[ً-ْـ]", "", t).translate(AR)
    return re.sub(r"[^\w\s]", " ", t).split()


def wer(ref, hyp):
    a, b = norm(ref), norm(hyp)
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, y in enumerate(b, 1):
            p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (x != y))
    return d[len(b)] / max(1, len(a))


def arabic_share(text):
    w = text.split()
    return sum(1 for x in w if ARABIC.search(x)) / len(w) if w else 0.0


# ---- rules: each returns (engine, lang, text, seconds) ------------------------------------------------------------------------------------

def old(r, m="small"):
    """The rule in dalila/voice before 29/11 (no interface hint)."""
    p = r[f"p_{m}"]
    best = max(p, key=p.get)
    t = r[f"t_detect_{m}"]
    if p.get("ar", 0) >= 0.05 or p[best] < 0.1:
        return "linto", "tn", r["linto"], t + r["t_linto"]
    if best in ("de", "tr") or p[best] >= 0.99:
        return "whisper", best, r.get(f"{best}_{m}", ""), t + r.get(f"t_{best}_{m}", 0)
    if arabic_share(r["linto"]) >= 0.3:
        return "linto", "tn", r["linto"], t + 2 * r["t_linto"]
    return "whisper", best, r.get(f"{best}_{m}", ""), t + r["t_linto"] + r.get(f"t_{best}_{m}", 0)


def new(r, m="small", ar_model="large-v3-turbo", latin_sure=0.5):
    """Latin languages when Whisper is fairly sure and the clip does not read as derja; otherwise derja vs MSA by the words LinTO heard."""
    p = r[f"p_{m}"]
    best = max(p, key=p.get)
    t = r[f"t_detect_{m}"]
    derja = text_lang(r["linto"])[0] in ("tn", "dz", "ly") and arabic_share(r["linto"]) >= 0.5
    t_l = r["t_linto"]
    if best != "ar" and p[best] >= latin_sure and not derja:
        return "whisper", best, r.get(f"{best}_{m}", ""), t + t_l + r.get(f"t_{best}_{m}", 0)
    if derja:
        return "linto", "tn", r["linto"], t + t_l
    if best != "ar" and p[best] >= 0.3:  # not derja, not clearly Arabic: the Latin language after all
        return "whisper", best, r.get(f"{best}_{m}", ""), t + t_l + r.get(f"t_{best}_{m}", 0)
    return "whisper-ar", "ar", r[f"ar_{ar_model}"], t + t_l + r[f"t_ar_{ar_model}"]


RIGHT = {"ar": {"whisper-ar"}, "tn": {"linto"}, "fr": {"whisper"}, "en": {"whisper"}, "de": {"whisper"}, "tr": {"whisper"}}


def score(cache, rule, **kw):
    by = defaultdict(lambda: {"n": 0, "ok": 0, "wer": 0.0, "t": []})
    for r in cache.values():
        eng, lang, text, sec = rule(r, **kw)
        s = by[r["set"]]
        s["n"] += 1
        s["ok"] += eng in RIGHT[r["lang"]] and (lang == r["lang"] or r["lang"] == "tn")
        s["wer"] += wer(r["ref"], text)
        s["t"].append(sec)
    return {k: {"route": f"{v['ok']}/{v['n']}", "wer": round(100 * v["wer"] / v["n"], 1), "t_p95": round(sorted(v["t"])[int(0.95 * (len(v["t"]) - 1))], 2)}
            for k, v in sorted(by.items())}


if __name__ == "__main__":
    cache = json.load(open(sys.argv[1], encoding="utf-8"))
    print(len(cache), "clips")
    # each engine alone, for reference
    for eng in ("linto", "ar_small", "ar_large-v3-turbo"):
        by = defaultdict(list)
        for r in cache.values():
            by[r["set"]].append(wer(r["ref"], r[eng]))
        print(f"{eng:22}", {k: round(100 * sum(v) / len(v), 1) for k, v in sorted(by.items())})
    for name, rule, kw in [("old (small)", old, {}), ("new small/turbo-ar", new, {}), ("new turbo/turbo-ar", new, {"m": "large-v3-turbo"}),
                           ("new small/small-ar", new, {"ar_model": "small"})]:
        print(f"\n{name}")
        for k, v in score(cache, rule, **kw).items():
            print(f"  {k:20} route {v['route']:7} WER {v['wer']:5}  p95 {v['t_p95']} s")
