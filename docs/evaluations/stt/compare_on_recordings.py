"""Every candidate engine on the team's own recordings (AFI_STT_DEBUG_DIR). Usage: python -I compare_on_recordings.py <dir> [engines]"""
import glob, io, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
import numpy as np
from dalila.voice import RoutedSTT, decode_16k

d = sys.argv[1]
want = sys.argv[2].split(",") if len(sys.argv) > 2 else ["linto", "whisper-small", "whisper-derja", "whisper-medium", "whisper-turbo"]
r = RoutedSTT()
_models = {}
def wmodel(name):
    from faster_whisper import WhisperModel
    if name not in _models:
        _models[name] = WhisperModel(name, device="cpu", compute_type="int8")
    return _models[name]
def whisper(name, lang="ar"):
    def run(pcm):
        segs, _ = wmodel(name).transcribe(np.frombuffer(pcm, np.int16).astype(np.float32) / 32768, language=lang, beam_size=5, vad_filter=True)
        return " ".join(s.text.strip() for s in segs)
    return run
ENGINES = {"linto": r.linto, "whisper-small": whisper("small"), "whisper-derja": whisper("TheBiggyBang/whisper-small-tunisian-derja-ct2"),
           "whisper-medium": whisper("medium"), "whisper-turbo": whisper("large-v3-turbo")}
out = []
for f in sorted(glob.glob(f"{d}/*.webm")):
    pcm = decode_16k(open(f, "rb").read())
    row = {"file": os.path.basename(f), "said": json.load(open(f[:-5] + ".json")).get("dit")}
    for name in want:
        ENGINES[name](pcm[:16000])  # load
        t = time.perf_counter(); txt = ENGINES[name](pcm); row[name] = {"text": txt, "s": round(time.perf_counter() - t, 2)}
        print(f"{row['file']} | {name:15} {row[name]['s']:5.2f}s | {txt}", flush=True)
    out.append(row)
json.dump(out, open(f"{d}/compare.json", "w"), ensure_ascii=False, indent=1)
