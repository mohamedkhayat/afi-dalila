"""Run every engine once on every clip and cache what each one heard, so routing rules can be compared offline in seconds.

    uv run python -I docs/evaluations/stt/bench_route.py data/cache/asr data/cache/asr/cache.json 25

Per clip it keeps: Whisper's language probabilities (small and large-v3-turbo), LinTO's text, Whisper's text in Arabic and in the
expected language, and the time of each step. `route_eval.py` then scores routing rules on this cache.
Data (docs/evaluations/stt.md): FLEURS test (google/fleurs, CC-BY-4.0; ar_eg = Modern Standard Arabic read aloud), MINDS-14 (PolyAI/minds14,
CC-BY-4.0; real phone requests to a bank, 8 kHz, fr-FR, en-US, de-DE) and the LinTO
Tunisian test sets (linagora/linto-dataset-audio-ar-tn, CC-BY-4.0). Resumes: clips already in the cache are skipped.
"""
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
import numpy as np
import pyarrow.parquet as pq

from dalila.voice import STT_LANGS, RoutedSTT, decode_16k

data, out = sys.argv[1], sys.argv[2]
N = int(sys.argv[3]) if len(sys.argv) > 3 else 25
SETS = [("fleurs_ar_eg", "ar"), ("minds_fr_fr", "fr"), ("minds_en_us", "en"), ("minds_de_de", "de"), ("linto_TunSwitchCS", "tn"), ("linto_TunSwitchTO", "tn")]
TEXT_COLS = ("transcription", "transcript", "text", "sentence", "raw_transcription")

from faster_whisper import WhisperModel

DEVICE = os.environ.get("AFI_BENCH_DEVICE", "cpu")  # timings are per device: the runtime budget is CPU
if DEVICE == "cuda" and os.name == "nt":  # pip wheels nvidia-cublas-cu12 / nvidia-cudnn-cu12: preload, PATH is not searched
    import ctypes, glob, site
    for dll in ("cublasLt64_12", "cublas64_12", "cudnn64_9"):
        for p in glob.glob(os.path.join(site.getsitepackages()[-1], "nvidia", "*", "bin", dll + ".dll")):
            ctypes.WinDLL(p)
models = {n: WhisperModel(n, device=DEVICE, compute_type="int8" if DEVICE == "cpu" else "float16") for n in ("small", "large-v3-turbo")}
linto = RoutedSTT()


def f32(pcm):
    return np.frombuffer(pcm, np.int16).astype(np.float32) / 32768


def detect(name, pcm):
    _, _, allp = models[name].detect_language(f32(pcm))
    d = dict(allp)
    return {k: round(d.get(k, 0.0), 4) for k in STT_LANGS}


def whisper(name, pcm, lang):
    segs, _ = models[name].transcribe(f32(pcm), language=lang, beam_size=1, vad_filter=True)
    return " ".join(s.text.strip() for s in segs).strip()


def timed(fn, *a):
    t = time.perf_counter()
    r = fn(*a)
    return r, round(time.perf_counter() - t, 2)


cache = json.load(open(out, encoding="utf-8")) if os.path.exists(out) else {}
for name, lang in SETS:
    path = os.path.join(data, name + ".parquet")
    if not os.path.exists(path):
        print("missing", path, flush=True)
        continue
    t = pq.read_table(path)
    col = next(c for c in TEXT_COLS if c in t.column_names)
    rows = list(range(t.num_rows))
    random.Random(7).shuffle(rows)
    for i in rows[:N]:
        key = f"{name}:{i}"
        if key in cache:
            continue
        audio = t.column("audio")[i].as_py()
        pcm = decode_16k(audio["bytes"])
        rec = {"set": name, "lang": lang, "ref": t.column(col)[i].as_py(), "seconds": round(len(pcm) / 32000, 1), "device": DEVICE}
        for m in models:
            rec[f"p_{m}"], rec[f"t_detect_{m}"] = timed(detect, m, pcm)
            rec[f"ar_{m}"], rec[f"t_ar_{m}"] = timed(whisper, m, pcm, "ar")
            if lang != "tn" and lang != "ar":
                rec[f"{lang}_{m}"], rec[f"t_{lang}_{m}"] = timed(whisper, m, pcm, lang)
        rec["linto"], rec["t_linto"] = timed(lambda x: linto._linto(x)[0], pcm)
        cache[key] = rec
        json.dump(cache, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(key, rec["seconds"], "s", flush=True)
print("done", len(cache), flush=True)
