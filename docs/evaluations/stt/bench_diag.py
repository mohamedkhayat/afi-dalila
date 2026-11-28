"""Diagnose speech to text per language: is a bad transcript a routing error (the right model exists, the clip went
elsewhere) or a model error (the clip went where it should and that model is weak)?

    python -I docs/evaluations/stt/bench_diag.py <parquet dir> <out.json> [clips per set] [engines]

Data (see docs/evaluations/stt.md): FLEURS test (google/fleurs, CC-BY-4.0: ar_eg = Modern Standard Arabic read by Egyptian
speakers, fr_fr, en_us, de_de, tr_tr) and the LinTO Tunisian test sets (linagora/linto-dataset-audio-ar-tn, CC-BY-4.0).
"""
import json, os, random, re, sys, time, unicodedata
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
import numpy as np
import pyarrow.parquet as pq

from dalila.voice import RoutedSTT, decode_16k

data, out = sys.argv[1], sys.argv[2]
N = int(sys.argv[3]) if len(sys.argv) > 3 else 20
ENGINES = (sys.argv[4] if len(sys.argv) > 4 else "linto,whisper-small,whisper-derja,whisper-turbo").split(",")

SETS = [("fleurs_ar_eg", "ar"), ("fleurs_fr_fr", "fr"), ("fleurs_en_us", "en"), ("fleurs_de_de", "de"), ("fleurs_tr_tr", "tr"),
        ("TunSwitchCS", "tn"), ("TunSwitchTO", "tn"), ("Youtube_TNScrapped_V1", "tn"), ("ApprendreLeTunisien", "tn"), ("OneStory", "tn"),
        ("AmenyKH", "tn")]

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


def load(name, n):
    path = f"{data}/{name}.parquet"
    if not os.path.exists(path):
        return []
    rows = pq.read_table(path).to_pylist()
    random.Random(7).shuffle(rows)
    out = []
    for r in rows:
        ref = r.get("transcription") if "transcription" in r else r.get("transcript")
        if not (ref or "").strip():
            continue
        pcm = decode_16k(r["audio"]["bytes"])
        if 1.5 <= len(pcm) / 32000 <= 15:
            out.append({"ref": ref, "pcm": pcm})
        if len(out) >= n:
            break
    return out


r = RoutedSTT()
models = {}


def wmodel(name):
    from faster_whisper import WhisperModel
    if name not in models:
        models[name] = WhisperModel(name, device="cpu", compute_type="int8")
    return models[name]


def whisper(name):
    def run(pcm, lang):
        segs, _ = wmodel(name).transcribe(np.frombuffer(pcm, np.int16).astype(np.float32) / 32768, language="ar" if lang == "tn" else lang,
                                          beam_size=1, vad_filter=True)
        return " ".join(s.text.strip() for s in segs)
    return run


_w2v = {}


def wav2vec2(name):
    """A CTC model through transformers (no remote code): greedy decoding."""
    def run(pcm, lang):
        import torch
        from transformers import AutoModelForCTC, AutoProcessor
        if name not in _w2v:
            _w2v[name] = (AutoProcessor.from_pretrained(name), AutoModelForCTC.from_pretrained(name).eval())
        proc, model = _w2v[name]
        x = proc(np.frombuffer(pcm, np.int16).astype(np.float32) / 32768, sampling_rate=16000, return_tensors="pt")
        with torch.inference_mode():
            ids = model(**x).logits.argmax(-1)
        return proc.batch_decode(ids)[0]
    return run


DIRECT = {"linto": lambda pcm, lang: r.linto(pcm), "whisper-small": whisper("small"),
          "whisper-derja": whisper("TheBiggyBang/whisper-small-tunisian-derja-ct2"), "whisper-turbo": whisper("large-v3-turbo"),
          "whisper-medium": whisper("medium"), "w2v-ar": wav2vec2("jonatasgrosman/wav2vec2-large-xlsr-53-arabic")}
EXPECTED = {"tn": "linto", "fr": "whisper", "en": "whisper", "de": "whisper", "tr": "whisper", "ar": None}  # MSA: measured, not assumed

rows = []
for name, lang in SETS:
    clips = load(name, N)
    print(f"{name}: {len(clips)} clips", flush=True)
    for c in clips:
        row = {"set": name, "truth": lang, "ref": c["ref"]}
        p = r.detect(c["pcm"])
        row["p"] = {k: round(v, 3) for k, v in p.items()}
        t = time.perf_counter(); tr = r.transcribe_pcm(c["pcm"]); row["routed"] = {"text": tr.texte, "lang": tr.lang, "modele": tr.modele, "s": round(time.perf_counter() - t, 2)}
        for e in ENGINES:
            t = time.perf_counter(); txt = DIRECT[e](c["pcm"], lang); row[e] = {"text": txt, "s": round(time.perf_counter() - t, 2)}
        rows.append(row)
        print(".", end="", flush=True)
    print(flush=True)


def wer(rs, key):
    W = sum(ed(norm(x[key]["text"]), norm(x["ref"])) for x in rs); M = sum(len(norm(x["ref"])) for x in rs)
    C = sum(ed(list("".join(norm(x[key]["text"]))), list("".join(norm(x["ref"])))) for x in rs); K = sum(len("".join(norm(x["ref"]))) for x in rs)
    return {"wer": round(100 * W / max(M, 1), 1), "cer": round(100 * C / max(K, 1), 1), "s_median": sorted(x[key]["s"] for x in rs)[len(rs) // 2]}


summary = {}
by = defaultdict(list)
for x in rows:
    by[x["truth"]].append(x)
    by[x["set"]].append(x)
for k, rs in by.items():
    s = {"n": len(rs), "routed": wer(rs, "routed"), **{e: wer(rs, e) for e in ENGINES}}
    s["routed_to"] = dict(Counter(x["routed"]["modele"].split(" ")[0] for x in rs))
    s["routed_lang"] = dict(Counter(x["routed"]["lang"] for x in rs))
    exp = EXPECTED.get(rs[0]["truth"])
    if exp:
        s["routing_ok"] = sum(1 for x in rs if x["routed"]["modele"].startswith(exp))
    s["whisper_top_language"] = dict(Counter(max(x["p"], key=x["p"].get) for x in rs))
    summary[k] = s
json.dump({"summary": summary, "rows": rows}, open(out, "w"), ensure_ascii=False, indent=1)
print(json.dumps(summary, ensure_ascii=False, indent=1))
