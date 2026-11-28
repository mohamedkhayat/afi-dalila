import io, json, sys, random
import numpy as np, pyarrow.parquet as pq, av
sys.path.insert(0, "/home/najjar/Bureau/afi-dalila")
from faster_whisper import WhisperModel
from dalila.voice import PiperTTS
data = sys.argv[1]
m = WhisperModel("small", device="cpu", compute_type="int8")
def f32(b):
    c = av.open(io.BytesIO(b)); rs = av.AudioResampler(format="s16", layout="mono", rate=16000)
    pcm = b"".join(bytes(f.planes[0])[: f.samples * 2] for fr in c.decode(audio=0) for f in rs.resample(fr))
    return np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
CAND = ("ar", "fr", "en", "de", "tr")
def probs(b):
    lang, p, allp = m.detect_language(f32(b))
    d = dict(allp)
    return {k: round(d.get(k, 0), 3) for k in CAND}, lang
rows = []
for s in ("TunSwitchCS", "TunSwitchTO"):
    t = pq.read_table(f"{data}/{s}.parquet").to_pylist(); random.Random(7).shuffle(t)
    for r in t[:30]:
        p, top = probs(r["audio"]["bytes"]); rows.append({"truth": "tn", "set": s, "p": p, "top": top})
tts = PiperTTS("voices")
SENT = {"fr": ["Je cherche un terrain industriel près de Sfax.", "Quels sont les frais pour une attestation d'hypothèque ?", "Bonjour, je voudrais un lot de trois mille mètres carrés."],
        "en": ["I am looking for an industrial plot near the port.", "What documents do I need to buy a lot?", "Hello, how much does a lot cost in Sousse?"],
        "de": ["Ich suche ein Industriegrundstück in der Nähe von Tunis.", "Welche Unterlagen brauche ich?"],
        "tr": ["Sfaks yakınında bir sanayi arsası arıyorum.", "Hangi belgelere ihtiyacım var?"]}
for lang, ss in SENT.items():
    for s in ss:
        p, top = probs(tts.synthesize(s, lang)); rows.append({"truth": lang, "p": p, "top": top})
json.dump(rows, open(sys.argv[2], "w"), indent=0)
for th in (0.05, 0.1, 0.15, 0.2, 0.3):
    tn_ok = sum(1 for r in rows if r["truth"] == "tn" and r["p"]["ar"] >= th)
    other_ok = sum(1 for r in rows if r["truth"] != "tn" and r["p"]["ar"] < th)
    print(f"seuil p(ar)>={th}: tunisien vers LinTO {tn_ok}/60, autres langues hors LinTO {other_ok}/{len(rows)-60}")
print("restricted argmax:", sum(1 for r in rows if r["truth"]=="tn" and max(r["p"], key=r["p"].get)=="ar"), "/60 tn;",
      sum(1 for r in rows if r["truth"]!="tn" and max(r["p"], key=r["p"].get)==r["truth"]), "/", len(rows)-60, "others")
print("tn clips: lowest p(ar):", sorted(r["p"]["ar"] for r in rows if r["truth"]=="tn")[:8])
print("others: highest p(ar):", sorted((r["p"]["ar"] for r in rows if r["truth"]!="tn"), reverse=True)[:4])
