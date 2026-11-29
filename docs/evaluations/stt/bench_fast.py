"""Time the real RoutedSTT end to end on CPU (the runtime setting) on every clip of the cache, and keep what each step heard,
so thresholds can be re-tuned offline on the same detection the runtime uses.

    uv run python -I docs/evaluations/stt/bench_fast.py data/cache/asr data/cache/asr/cache.json

Per clip, under `fast`: the routed result and its wall time (`t`), the detection probabilities (`p`, VAD-cut audio, shared
encoder), each step's time, Whisper small's Arabic text and log-probability (`ar`, `lp_ar`; computed after the timed call when
the route did not need it) and LinTO's confidence. `AFI_STT_THREADS` sets the CPU threads (default: half the logical cores).
Clips already measured are skipped; `--redo` measures them again.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
import pyarrow.parquet as pq

from dalila import voice
from dalila.voice import RoutedSTT, decode_16k

data, out = sys.argv[1], sys.argv[2]
redo = "--redo" in sys.argv
routed = RoutedSTT()
rec_now: dict = {}
THREADS = int(os.environ.get("AFI_STT_THREADS", 0)) or max(4, (os.cpu_count() or 8) // 2)  # as RoutedSTT


def timed(name, fn):
    def run(*a):
        d, t = rec_now, time.perf_counter()  # the clip's own record: Whisper's Arabic pass may end after the clip is done
        r = fn(*a)
        d[f"t_{name}"] = round(d.get(f"t_{name}", 0) + time.perf_counter() - t, 2)
        d[name] = r
        return r
    return run


stt = RoutedSTT(detect=timed("detect", routed._detect), linto=timed("linto", routed._linto), whisper=timed("whisper", routed._whisper),
                whisper_ar=timed("whisper_ar", routed._whisper_ar), decode=lambda b: b)
routed.transcribe_pcm(b"\0\0" * 16000)  # loads both models

cache = json.load(open(out, encoding="utf-8"))
tables = {}
for key, rec in cache.items():
    if "fast" in rec and not redo:
        continue
    name, i = key.rsplit(":", 1)
    if name not in tables:
        tables[name] = pq.read_table(os.path.join(data, name + ".parquet"), columns=["audio"])
    pcm = decode_16k(tables[name].column("audio")[int(i)].as_py()["bytes"])
    rec_now = {}
    t = time.perf_counter()
    tr = stt.transcribe_pcm(pcm)
    f = {"t": round(time.perf_counter() - t, 2), "modele": tr.modele, "lang": tr.lang, "texte": tr.texte, "threads": THREADS}
    f["p"] = {k: round(v, 4) for k, v in rec_now["detect"].items()}
    f.update({k: v for k, v in rec_now.items() if k.startswith("t_")})
    if "sûr" in tr.modele and hasattr(voice, "_PASSES"):  # Whisper's Arabic pass started alongside LinTO and was not awaited: let it end, untimed
        while "whisper_ar" not in rec_now:
            time.sleep(0.05)
    if "whisper_ar" not in rec_now:
        t = time.perf_counter()
        rec_now["whisper_ar"] = routed._whisper_ar(pcm)
        f["t_whisper_ar_after"] = round(time.perf_counter() - t, 2)
    f["ar"], f["lp_ar"] = rec_now["whisper_ar"][0], round(rec_now["whisper_ar"][1], 3)
    if "linto" in rec_now:
        f["conf_linto"] = round(rec_now["linto"][1], 3)
    rec["fast"] = f
    json.dump(cache, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(key, f["t"], f["lang"], f.get("t_detect"), f.get("t_whisper_ar", f.get("t_whisper_ar_after")), flush=True)
print("done", flush=True)
