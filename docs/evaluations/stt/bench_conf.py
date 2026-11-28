"""Add each engine's own confidence to the cache written by bench_route.py, to test whether it tells MSA from derja.

    AFI_BENCH_DEVICE=cuda uv run python -I docs/evaluations/stt/bench_conf.py data/cache/asr data/cache/asr/cache.json
    AFI_BENCH_DEVICE=cpu uv run python -I docs/evaluations/stt/bench_conf.py data/cache/asr data/cache/asr/cache.json ar,tn

Per clip: Whisper small forced to Arabic, mean token log-probability (`lp_ar_small`, weighted by segment length) and the
time it took; LinTO's mean word confidence (`conf_linto`, Kaldi, 0..1). Clips already scored are skipped.
On CPU (int8, the runtime setting) the keys end in `_cpu` and the detection and LinTO are timed too; the optional third
argument limits the run to those expected languages.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
import numpy as np
import pyarrow.parquet as pq

from dalila.voice import RoutedSTT, decode_16k

data, out = sys.argv[1], sys.argv[2]
LANGS = sys.argv[3].split(",") if len(sys.argv) > 3 else None
DEVICE = os.environ.get("AFI_BENCH_DEVICE", "cpu")
SUF = "_cpu" if DEVICE == "cpu" else ""
if DEVICE == "cuda" and os.name == "nt":  # same preload as bench_route.py
    import ctypes, glob, site
    for dll in ("cublasLt64_12", "cublas64_12", "cudnn64_9"):
        for p in glob.glob(os.path.join(site.getsitepackages()[-1], "nvidia", "*", "bin", dll + ".dll")):
            ctypes.WinDLL(p)
from faster_whisper import WhisperModel

small = WhisperModel("small", device=DEVICE, compute_type="int8" if DEVICE == "cpu" else "float16")
routed = RoutedSTT()
routed._w = small
routed._linto(b"\0\0" * 1600)  # loads the model


def f32(pcm):
    return np.frombuffer(pcm, np.int16).astype(np.float32) / 32768


def whisper_ar(pcm):
    return round(routed._whisper_ar(pcm)[1], 3)  # what RoutedSTT computes at runtime, on `small` loaded for DEVICE


def linto_conf(pcm):
    return round(routed._linto(pcm)[1], 3)  # what RoutedSTT computes at runtime


cache = json.load(open(out, encoding="utf-8"))
tables = {}
for key, rec in cache.items():
    if "lp_ar_small" + SUF in rec or (LANGS and rec["lang"] not in LANGS):
        continue
    name, i = key.rsplit(":", 1)
    if name not in tables:
        tables[name] = pq.read_table(os.path.join(data, name + ".parquet"), columns=["audio"])
    pcm = decode_16k(tables[name].column("audio")[int(i)].as_py()["bytes"])
    t = time.perf_counter()
    rec["lp_ar_small" + SUF] = whisper_ar(pcm)
    rec["t_lp_ar_small" + SUF] = round(time.perf_counter() - t, 2)
    if SUF:
        t = time.perf_counter()
        small.detect_language(f32(pcm))
        rec["t_detect_small_cpu"] = round(time.perf_counter() - t, 2)
    else:
        rec["lp_device"] = DEVICE
    t = time.perf_counter()
    rec["conf_linto"] = linto_conf(pcm)
    rec["t_linto_cpu"] = round(time.perf_counter() - t, 2)  # Vosk runs on CPU whatever the device
    print(key, rec["lp_ar_small" + SUF], rec["conf_linto"], flush=True)
json.dump(cache, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("done", flush=True)
