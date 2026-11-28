"""The routed STT (language first) on the same 60 LinTO test clips, plus fr/en/de/tr sentences spoken by Piper."""
import io, json, random, sys, time
import pyarrow.parquet as pq
sys.path.insert(0, "/home/najjar/Bureau/afi-dalila")
import re, unicodedata
AR = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"})
def norm(t):  # same normalisation as the first run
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
from dalila.voice import PiperTTS, RoutedSTT

data, out = sys.argv[1], sys.argv[2]
stt = RoutedSTT()
clips = []
for s in ("TunSwitchCS", "TunSwitchTO"):
    rows = pq.read_table(f"{data}/{s}.parquet").to_pylist(); random.Random(7).shuffle(rows)
    k = 0
    for r in rows:
        dur = len(stt.decode(r["audio"]["bytes"])) / 32000
        if 1.5 <= dur <= 12 and r["transcript"].strip():
            clips.append({"set": s, "truth": "tn", "ref": r["transcript"], "audio": r["audio"]["bytes"]}); k += 1
        if k >= 30: break
tts = PiperTTS("voices")
SENT = {"fr": ["Je cherche un terrain industriel près de Sfax.", "Quels sont les frais pour une attestation d'hypothèque ?", "Bonjour, je voudrais un lot de trois mille mètres carrés."],
        "en": ["I am looking for an industrial plot near the port.", "What documents do I need to buy a lot?", "Hello, how much does a lot cost in Sousse?"],
        "de": ["Ich suche ein Industriegrundstück in der Nähe von Tunis.", "Welche Unterlagen brauche ich?"],
        "tr": ["Sfaks yakınında bir sanayi arsası arıyorum.", "Hangi belgelere ihtiyacım var?"]}
for lang, ss in SENT.items():
    for s in ss:
        clips.append({"set": "piper", "truth": lang, "ref": s, "audio": tts.synthesize(s, lang)})
stt.transcribe(clips[0]["audio"])  # warm both engines
res = []
for c in clips:
    t = time.perf_counter(); tr = stt.transcribe(c["audio"]); dt = time.perf_counter() - t
    res.append({"set": c["set"], "truth": c["truth"], "ref": c["ref"], "text": tr.texte, "lang": tr.lang, "modele": tr.modele, "t": round(dt, 2)})
def score(rows):
    W = sum(ed(norm(r["text"]), norm(r["ref"])) for r in rows); N = sum(len(norm(r["ref"])) for r in rows)
    C = sum(ed(list("".join(norm(r["text"]))), list("".join(norm(r["ref"])))) for r in rows); M = sum(len("".join(norm(r["ref"]))) for r in rows)
    ts = sorted(r["t"] for r in rows)
    return {"n": len(rows), "wer": round(100 * W / N, 1), "cer": round(100 * C / M, 1), "t_median": ts[len(ts) // 2], "t_max": ts[-1],
            "lang_ok": sum(1 for r in rows if r["lang"] == r["truth"])}
summary = {"tunisien (60)": score([r for r in res if r["truth"] == "tn"]), "TunSwitchCS": score([r for r in res if r["set"] == "TunSwitchCS"]),
           "TunSwitchTO": score([r for r in res if r["set"] == "TunSwitchTO"])}
for lang in SENT:
    summary[f"{lang} (Piper)"] = score([r for r in res if r["truth"] == lang])
json.dump({"summary": summary, "rows": res}, open(out, "w"), ensure_ascii=False, indent=1)
print(json.dumps(summary, ensure_ascii=False, indent=1))
for r in res:
    if r["truth"] != "tn": print(r["truth"], "->", r["lang"], "|", r["text"])
