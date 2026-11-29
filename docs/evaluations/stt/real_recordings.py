"""The live STT (RoutedSTT, CPU) on the team's own recordings (scripts/team_tools.py « Enregistrer »): word error rate and time per clip.

    uv run python -I docs/evaluations/stt/real_recordings.py data/cache/recordings runs/stt_real.json

Same normalisation as the earlier benches (NFKC, lower case, Arabic letter variants folded, diacritics and punctuation removed).
For mixed lines, French and Arabic words are compared as written in the prompt.
"""
import glob
import json
import os
import re
import sys
import time
import unicodedata
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
from dalila.voice import RoutedSTT, decode_16k  # noqa: E402

AR = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"})


def norm(t):
    t = unicodedata.normalize("NFKC", t or "").lower()
    t = re.sub("[ً-ْـ]", "", t).translate(AR)
    return re.sub(r"[^\w\s]", " ", t).split()


def ed(a, b):
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, y in enumerate(b, 1):
            p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (x != y))
    return d[len(b)]


def main():
    src, out = sys.argv[1], sys.argv[2]
    stt = RoutedSTT()
    rows = []
    for f in sorted(glob.glob(f"{src}/*.webm")):
        meta = json.load(open(f[:-5] + ".json", encoding="utf-8"))
        pcm = decode_16k(open(f, "rb").read())
        t0 = time.perf_counter()
        tr = stt.transcribe_pcm(pcm)
        dt = time.perf_counter() - t0
        ref, hyp = norm(meta["dit"]), norm(tr.texte)
        rows.append({"id": os.path.basename(f)[:-5], "lang": meta["lang"], "seconds_audio": round(len(pcm) / 32000, 1), "stt_s": round(dt, 2),
                     "said": meta["dit"], "heard": tr.texte, "detected": tr.lang, "engine": tr.modele, "errors": ed(ref, hyp), "words": len(ref)})
        print(f"{rows[-1]['id']:8} {dt:5.2f}s {rows[-1]['errors']}/{rows[-1]['words']} | {tr.texte}", flush=True)
    by = defaultdict(lambda: [0, 0, []])
    for r in rows:
        by[r["lang"]][0] += r["errors"]
        by[r["lang"]][1] += r["words"]
        by[r["lang"]][2].append(r["stt_s"])
    summary = {k: {"wer": round(100 * e / w, 1), "clips": len(ts), "p95_s": sorted(ts)[max(0, int(len(ts) * 0.95) - 1)], "max_s": max(ts)}
               for k, (e, w, ts) in by.items()}
    json.dump({"summary": summary, "rows": rows}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
