"""Per clip of the team's recordings: Whisper's language probabilities, LinTO's text and confidence, Whisper's text and mean
log-probability in the detected language and in Arabic. Used to re-tune RoutedSTT on real speakers (Tunisians speaking French,
English and standard Arabic), where the thresholds tuned on native phone speech failed.

    uv run python docs/evaluations/stt/real_features.py data/cache/recordings runs/stt_real_features.json
"""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
from dalila.voice import RoutedSTT, decode_16k  # noqa: E402

src, out = sys.argv[1], sys.argv[2]
stt = RoutedSTT()
rows = []
for f in sorted(glob.glob(f"{src}/*.webm")):
    meta = json.load(open(f[:-5] + ".json", encoding="utf-8"))
    pcm = decode_16k(open(f, "rb").read())
    p = stt.detect(pcm)
    best = max(p, key=p.get)
    lt, lc = stt.linto(pcm)
    wt, wl = stt.whisper_ar(pcm, best if best != "ar" else "fr")
    at, al = stt.whisper_ar(pcm, "ar")
    rows.append({"id": os.path.basename(f)[:-5], "lang": meta["lang"], "said": meta["dit"], "p": {k: round(v, 3) for k, v in p.items()},
                 "linto": lt, "linto_conf": round(lc, 3), "whisper_lang": best if best != "ar" else "fr", "whisper": wt, "whisper_lp": round(wl, 3),
                 "whisper_ar": at, "whisper_ar_lp": round(al, 3)})
    r = rows[-1]
    print(f"{r['id']:7} p={r['p']} linto={r['linto_conf']} w[{r['whisper_lang']}]={r['whisper_lp']} w[ar]={r['whisper_ar_lp']}", flush=True)
json.dump(rows, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
