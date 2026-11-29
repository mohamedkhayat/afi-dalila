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


def msa(r, m="small", lp_min=-0.35):
    """Old rule, but a clip it sends to LinTO for sounding Arabic is first transcribed by Whisper small in Arabic: when
    Whisper is sure of its words (mean token log-probability ≥ lp_min, `bench_conf.py`) it is MSA and Whisper's text is kept;
    otherwise derja, LinTO. Whisper small knows MSA well and derja badly, so its own confidence tells them apart."""
    eng, lang, text, sec = old(r, m)
    p = r[f"p_{m}"]
    if eng == "linto" and (p.get("ar", 0) >= 0.05 or p[max(p, key=p.get)] < 0.1):
        t_ar = r["t_lp_ar_small"]
        if r["lp_ar_small"] >= lp_min:
            return "whisper-ar", "ar", r["ar_small"], sec - r["t_linto"] + t_ar
        return eng, lang, text, sec + t_ar
    return eng, lang, text, sec


def msa_sure_cpu(r, lp_min=-0.42, linto_sure=0.95):
    """`msa_sure` on what the CPU (int8, the runtime setting) measured: Whisper's log-probability and every step's time
    (bench_conf.py with AFI_BENCH_DEVICE=cpu, Arabic and derja clips only)."""
    p = r["p_small"]
    if not (p.get("ar", 0) >= 0.05 or p[max(p, key=p.get)] < 0.1):  # not heard as Arabic: the old rule (time not on CPU)
        return old(r)
    t = r["t_detect_small_cpu"] + r["t_linto_cpu"]
    if r["conf_linto"] >= linto_sure:
        return "linto", "tn", r["linto"], t
    t += r["t_lp_ar_small_cpu"]
    if r["lp_ar_small_cpu"] >= lp_min:
        return "whisper-ar", "ar", r["ar_small"], t
    return "linto", "tn", r["linto"], t


def msa_sure(r, m="small", lp_min=-0.42, linto_sure=0.95):
    """`msa` with LinTO asked first: when LinTO is sure of its words (mean Kaldi word confidence ≥ linto_sure) the clip is
    derja and Whisper is not run; otherwise Whisper small in Arabic decides as in `msa`. Short derja clips that Whisper also
    reads confidently stay with LinTO, and half the derja clips skip the Whisper pass."""
    eng, lang, text, sec = old(r, m)
    p = r[f"p_{m}"]
    if eng == "linto" and (p.get("ar", 0) >= 0.05 or p[max(p, key=p.get)] < 0.1) and r["conf_linto"] < linto_sure:
        sec += r["t_lp_ar_small"]
        if r["lp_ar_small"] >= lp_min:
            return "whisper-ar", "ar", r["ar_small"], sec
    return eng, lang, text, sec


def measured(r):
    """What the real RoutedSTT returned on CPU, and its wall time (bench_fast.py)."""
    f = r["fast"]
    eng = "whisper-ar" if f["modele"].startswith("whisper ar") else f["modele"].split()[0]
    return eng, f["lang"], f["texte"], f["t"]


def fast(r, ar_min=0.05, lp_min=-0.42, linto_sure=0.95, sure=0.99, share=0.3):
    """The shipped rule re-run offline on bench_fast.py's features (detection on VAD-cut audio, shared encoder), to try other
    thresholds. Times are the CPU step times of bench_fast.py; a step the route did not run there is estimated from a similar one."""
    f = r["fast"]
    p = f["p"]
    best = max(p, key=p.get)
    t_l = f.get("t_linto", r.get("t_linto_cpu", r["t_linto"]))
    t_ar = f.get("t_whisper_ar", f.get("t_whisper_ar_after", 0))
    t_w = f.get("t_whisper", t_ar)
    latin = f["texte"] if f["lang"] == best else r.get(f"{best}_small", "")
    t = f["t_detect"]
    if p.get("ar", 0) >= ar_min or p[best] < 0.1:  # LinTO and Whisper's Arabic pass side by side; LinTO sure: no wait for Whisper
        if r["conf_linto"] >= linto_sure:
            return "linto", "tn", r["linto"], t + t_l
        t += max(t_l, t_ar)
        if f["lp_ar"] >= lp_min:
            return "whisper-ar", "ar", f["ar"], t
        return "linto", "tn", r["linto"], t
    if best in ("de", "tr") or p[best] >= sure:
        return "whisper", best, latin, t + t_w
    if arabic_share(r["linto"]) >= share:
        return "linto", "tn", r["linto"], t + t_l
    return "whisper", best, latin, t + t_l + t_w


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
    rules = [("old (small)", old, {}), ("new small/turbo-ar", new, {}), ("new turbo/turbo-ar", new, {"m": "large-v3-turbo"}),
             ("new small/small-ar", new, {"ar_model": "small"})]
    if all("lp_ar_small" in r for r in cache.values()):  # bench_conf.py has run
        rules += [(f"msa lp>={x}", msa, {"lp_min": x}) for x in (-0.30, -0.35, -0.42, -0.50)]
        rules += [(f"msa_sure lp>={x} linto<{y}", msa_sure, {"lp_min": x, "linto_sure": y}) for x, y in ((-0.42, 0.95), (-0.42, 0.93), (-0.42, 0.97), (-0.38, 0.95), (-0.45, 0.95))]
    arabic = {k: r for k, r in cache.items() if "lp_ar_small_cpu" in r}
    rules += [("msa_sure on CPU (Arabic and derja clips)", msa_sure_cpu, {})]
    if all("fast" in r for r in cache.values()):  # bench_fast.py has run
        rules += [("measured: RoutedSTT on CPU, shared encoder (bench_fast)", measured, {}), ("fast, offline", fast, {})]
        rules += [(f"fast {kw}", fast, kw) for kw in ({"ar_min": 0.02}, {"ar_min": 0.1}, {"lp_min": -0.38}, {"lp_min": -0.45}, {"sure": 0.98}, {"sure": 0.995})]
    for name, rule, kw in rules:
        print(f"\n{name}")
        for k, v in score(arabic if rule is msa_sure_cpu else cache, rule, **kw).items():
            print(f"  {k:20} route {v['route']:7} WER {v['wer']:5}  p95 {v['t_p95']} s")
