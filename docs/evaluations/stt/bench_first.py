"""Compare STT engines on held-out LinTO Tunisian test clips. Usage: python -I bench.py <data_dir> <model_dir> <out.json> [n]"""
import io, json, re, sys, time, wave, random, unicodedata
import numpy as np
import pyarrow.parquet as pq

sys.path.insert(0, "/home/najjar/Bureau/afi-dalila")
data_dir, model_dir, out, n = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 30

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

def pcm16k(wav_bytes):
    """Any audio (float or int WAV) to 16 kHz mono 16-bit PCM, with PyAV."""
    import av
    c = av.open(io.BytesIO(wav_bytes))
    rs = av.AudioResampler(format="s16", layout="mono", rate=16000)
    out = b"".join(bytes(f.planes[0])[: f.samples * 2] for fr in c.decode(audio=0) for f in rs.resample(fr))
    out += b"".join(bytes(f.planes[0])[: f.samples * 2] for f in rs.resample(None))
    return out, len(out) / 2 / 16000


clips = []
for s in ("TunSwitchCS", "TunSwitchTO"):
    rows = pq.read_table(f"{data_dir}/{s}.parquet").to_pylist()
    random.Random(7).shuffle(rows)
    k = 0
    for r in rows:
        pcm, dur = pcm16k(r["audio"]["bytes"])
        if 1.5 <= dur <= 12 and r["transcript"].strip():
            clips.append({"set": s, "id": r["audio_id"], "ref": r["transcript"], "wav": r["audio"]["bytes"], "pcm": pcm, "dur": dur}); k += 1
        if k >= n: break
print(len(clips), "clips", flush=True)

from vosk import Model, KaldiRecognizer, SetLogLevel
SetLogLevel(-1)
vm = Model(model_dir)
def linto(c):
    rec = KaldiRecognizer(vm, 16000)
    rec.AcceptWaveform(c["pcm"])
    return json.loads(rec.FinalResult()).get("text", "")

from dalila.voice import FasterWhisperSTT
fw = FasterWhisperSTT()
def current(c):
    tr = fw.transcribe(c["wav"])
    return tr.texte, tr.lang, tr.modele

def detect(c):
    m = fw._model(fw.multilingual)
    _, info = m.transcribe(io.BytesIO(c["wav"]), beam_size=1, without_timestamps=True, max_new_tokens=1)
    return info.language, round(info.language_probability, 2)

current(clips[0]); linto(clips[0]); detect(clips[0])  # warm
res = []
for c in clips:
    row = {"set": c["set"], "id": c["id"], "dur": round(c["dur"], 1), "ref": c["ref"]}
    t = time.perf_counter(); row["lid"] = detect(c); row["t_lid"] = round(time.perf_counter() - t, 2)
    t = time.perf_counter(); txt, lang, model = current(c); row["current"] = {"text": txt, "lang": lang, "model": model, "t": round(time.perf_counter() - t, 2)}
    t = time.perf_counter(); row["linto"] = {"text": linto(c), "t": round(time.perf_counter() - t, 2)}
    res.append(row); print(len(res), end=" ", flush=True)

def score(key):
    W = sum(ed(norm(r[key]["text"]), norm(r["ref"])) for r in res); N = sum(len(norm(r["ref"])) for r in res)
    C = sum(ed(list("".join(norm(r[key]["text"]))), list("".join(norm(r["ref"])))) for r in res); M = sum(len("".join(norm(r["ref"]))) for r in res)
    ts = sorted(r[key]["t"] for r in res)
    return {"wer": round(100 * W / N, 1), "cer": round(100 * C / M, 1), "t_median": ts[len(ts) // 2], "t_p95": ts[int(len(ts) * .95)]}

summary = {"clips": len(res), "current": score("current"), "linto": score("linto"),
           "lid": dict(__import__("collections").Counter(r["lid"][0] for r in res)),
           "current_routed_to_derja": sum(1 for r in res if "derja" in r["current"]["model"])}
for s in ("TunSwitchCS", "TunSwitchTO"):
    sub = [r for r in res if r["set"] == s]; keep = res; res = sub
    summary[s] = {"current": score("current"), "linto": score("linto")}; res = keep
json.dump({"summary": summary, "rows": res}, open(out, "w"), ensure_ascii=False, indent=1)
print("\n" + json.dumps(summary, ensure_ascii=False, indent=1))
