"""Two small pages for the team, on this machine only (http://127.0.0.1:8765):

- « Enregistrer »: phrases to read aloud in standard Arabic, French, derja, English and French mixed with derja. Each clip is saved as
  `<id>.webm` + `<id>.json` (`{"dit", "lang"}`) in data/cache/recordings/ (gitignored), the format
  docs/evaluations/stt/compare_on_recordings.py reads. Used to check the STT routing thresholds on real speech.
- « Vérifier »: a zone's rules next to the page of the scanned cahier. A person ticks a passage only after reading it on the scan; the tick
  goes to data/afi/zone_rules_verifications.json (applied by dalila.seed; reseed afterwards). Nothing here ticks anything by itself.

    uv run python -I scripts/team_tools.py      # needs pdftocairo (poppler) for the scans
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
REC = ROOT / "data" / "cache" / "recordings"
SCANS = ROOT / "data" / "cache" / "scans"
RULES = ROOT / "data" / "afi" / "zone_rules.json"
CHECKS = ROOT / "data" / "afi" / "zone_rules_verifications.json"
PDFS = ROOT / "Chatbot Dalila" / "Dalila use case 1" / "cahier_charges"
DEMO = ROOT / "data" / "demo_zones.json"

# Short and long, AFI's domain, the ways visitors really ask. Derja in Arabic letters as people say it; « mix » is French mixed with derja.
PHRASES = {
    "ar": ["أبحث عن قطعة أرض صناعية في ولاية نابل.", "ما هي الوثائق المطلوبة لطلب اقتناء قطعة؟", "هل يسمح بإنشاء معصرة زيتون في المنطقة الصناعية بقربة؟",
           "كم سعر المتر المربع في المنطقة الصناعية بسوسة؟", "أريد التحدث مع مكتب الوكالة العقارية الصناعية.", "ما هي الامتيازات في مناطق التنمية الجهوية؟",
           "شكرا.", "أحتاج قطعة مساحتها ثلاثة آلاف متر مربع قرب الميناء."],
    "fr": ["Je cherche un terrain industriel près de Sfax.", "Quels documents faut-il pour une demande d'acquisition ?", "Est-ce qu'une huilerie est autorisée à Korba ?",
           "Quel est le prix du mètre carré dans la zone de Sousse ?", "La banque me demande un papier pour mon prêt, que faut-il ?",
           "Merci.", "Je voudrais un lot de trois mille mètres carrés, le moins cher possible.", "Comment je contacte l'AFI ?"],
    "tn": ["نحب أرض باش نحل معصرة زيت قريب من نابل.", "قداش سوم المتر في سوسة؟", "شنوة الأوراق اللي لازمني باش نشري قطعة؟",
           "عندي مشروع خياطة، وين نجم نحلو؟", "البنكة طلبت مني ورقة على الكريدي، شنعمل؟", "يعيشك.", "نحب نحكي مع حد من الوكالة.",
           "فما قطعة كبيرة قريبة من البور؟"],
    "en": ["I am looking for industrial land near Tunis.", "Which documents do I need to apply for a lot?", "Is an olive oil mill allowed in Korba?",
           "How much does a square metre cost in Sousse?", "Thank you.", "I need about three thousand square metres close to a port.",
           "How can I contact the AFI?", "What are the benefits of a regional development zone?"],
    "mix": ["نحب terrain industriel قريب من Sfax.", "قداش le prix du mètre carré في Sousse؟", "عندي projet huilerie, وين نجم نحلو l'usine؟",
            "la banque طلبت مني une attestation, شنعمل؟", "نحب نعمل une demande d'acquisition للقطعة هاذي.", "c'est combien الlot هذا؟",
            "فما des lots disponibles في Nabeul؟", "merci برشا."],
}
NAMES = {"ar": "arabe standard", "fr": "français", "tn": "derja", "en": "anglais", "mix": "français + derja"}


def phrases() -> list[dict]:
    return [{"id": f"{lang}-{i:02d}", "lang": lang, "dit": t} for lang, ts in PHRASES.items() for i, t in enumerate(ts, 1)]


def saved() -> set[str]:
    return {p.stem for p in REC.glob("*.webm")} if REC.exists() else set()


def save(pid: str, audio: bytes) -> None:
    p = next(x for x in phrases() if x["id"] == pid)  # only known ids: the id names the file
    REC.mkdir(parents=True, exist_ok=True)
    (REC / f"{pid}.webm").write_bytes(audio)
    (REC / f"{pid}.json").write_text(json.dumps({"dit": p["dit"], "lang": p["lang"]}, ensure_ascii=False), encoding="utf-8")


def rules() -> list[dict]:
    return json.loads(RULES.read_text(encoding="utf-8")) if RULES.exists() else []


def checks() -> dict:
    return json.loads(CHECKS.read_text(encoding="utf-8")) if CHECKS.exists() else {"verifications": []}


def _key(r) -> tuple:
    return (str(r["zone_id"]), r.get("page"), r.get("article"))


def is_checked(r: dict, c: dict) -> bool:
    """As dalila.seed applies it: a verification counts only while the rule still has the text that was read."""
    return any(_key(v) == _key(r) and v.get("texte_lu") == r["texte"] for v in c.get("verifications", [])) or bool(r.get("verifie"))


def checked_by(r: dict, c: dict) -> str | None:
    """Who ticked it: a tick by an agent is not a person's check (HANDOFF), so the page shows it to be redone."""
    return next((v.get("par") or "?" for v in c.get("verifications", []) if _key(v) == _key(r) and v.get("texte_lu") == r["texte"]),
                "zone_rules.json" if r.get("verifie") else None)


def mark(i: int, on: bool) -> None:
    """The person's click. Adds or removes one verification; the Brain's zone_rules.json is never modified."""
    r, c = rules()[i], checks()
    c["verifications"] = [v for v in c.get("verifications", []) if not (_key(v) == _key(r) and v.get("texte_lu") == r["texte"])]
    if on:
        c["verifications"].append({"zone_id": str(r["zone_id"]), "page": r.get("page"), "article": r.get("article"), "texte_lu": r["texte"],
                                   "par": "une personne de l'équipe, comparé au scan (scripts/team_tools.py)",
                                   "quand": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    if on:
        c["rejets"] = [v for v in c.get("rejets", []) if not (_key(v) == _key(r) and v.get("texte_lu") == r["texte"])]
    CHECKS.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")


def pdf_for(name: str) -> Path | None:
    p = PDFS / name
    if p.exists():
        return p
    stem = name.split("__")[0]  # the zone id prefix: some files carry « -compressed »
    hits = sorted(PDFS.glob(f"{stem}__*.pdf"))
    return hits[0] if hits else None


def scan(i: int, delta: int = 0) -> Path | None:
    """The rule's page of the scan (or a neighbour: lists continue on the next page), sharp enough to read when zoomed."""
    r = rules()[i]
    pdf = pdf_for(r["pdf"])
    tool = shutil.which("pdftocairo")
    page = int(r["page"]) + max(-3, min(3, delta))
    if not pdf or not tool or page < 1:
        return None
    out = SCANS / f"{pdf.stem}-p{page}-r170"
    if not out.with_suffix(".png").exists():
        SCANS.mkdir(parents=True, exist_ok=True)
        subprocess.run([tool, "-png", "-r", "170", "-singlefile", "-f", str(page), "-l", str(page), str(pdf), str(out)], check=True, timeout=60)
    return out.with_suffix(".png")


def reject(i: int, raison: str) -> None:
    """The person says the rule does not match the scan: kept with the reason, for Brain to fix the extraction; any tick is removed."""
    mark(i, False)
    r, c = rules()[i], checks()
    c.setdefault("rejets", [])
    c["rejets"] = [v for v in c["rejets"] if not (_key(v) == _key(r) and v.get("texte_lu") == r["texte"])]
    c["rejets"].append({"zone_id": str(r["zone_id"]), "page": r.get("page"), "article": r.get("article"), "texte_lu": r["texte"],
                        "raison": raison[:500], "quand": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    CHECKS.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")


def rejected(r: dict, c: dict) -> str | None:
    return next((v["raison"] for v in c.get("rejets", []) if _key(v) == _key(r) and v.get("texte_lu") == r["texte"]), None)


def zones() -> list[dict]:
    demo = json.loads(DEMO.read_text(encoding="utf-8"))["zones"] if DEMO.exists() else []
    c, by = checks(), {}
    for r in rules():
        z = by.setdefault(str(r["zone_id"]), {"zone_id": str(r["zone_id"]), "pdf": r["pdf"], "n": 0, "ok": 0, "demo": str(r["zone_id"]) in demo})
        z["n"] += 1
        z["ok"] += is_checked(r, c)
    return sorted(by.values(), key=lambda z: (not z["demo"], z["zone_id"] != "932112", z["zone_id"]))


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def do_GET(self):  # noqa: N802
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == "/":
            return self._send(200, PAGE.encode(), "text/html; charset=utf-8")
        if u.path == "/api/phrases":
            return self._json({"phrases": phrases(), "saved": sorted(saved()), "names": NAMES})
        if u.path == "/api/zones":
            return self._json({"zones": zones(), "pdftocairo": bool(shutil.which("pdftocairo"))})
        if u.path == "/api/rules":
            c = checks()
            return self._json([{**r, "i": i, "ok": is_checked(r, c), "par": checked_by(r, c), "rejet": rejected(r, c), "scan": bool(pdf_for(r["pdf"]))}
                               for i, r in enumerate(rules()) if str(r["zone_id"]) == q.get("zone")])
        if u.path == "/scan" and q.get("i", "").isdigit():
            try:
                p = scan(int(q["i"]), int(q.get("d", "0")) if re.fullmatch(r"-?\d", q.get("d", "0")) else 0)
            except (subprocess.SubprocessError, OSError, IndexError):
                p = None
            return self._send(200, p.read_bytes(), "image/png") if p else self._send(404, b"scan introuvable", "text/plain")
        if u.path.startswith("/clip/") and re.fullmatch(r"[a-z]+-\d\d", u.path[6:]) and (REC / f"{u.path[6:]}.webm").exists():
            return self._send(200, (REC / f"{u.path[6:]}.webm").read_bytes(), "audio/webm")
        self._send(404, b"", "text/plain")

    def do_POST(self):  # noqa: N802
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        body = self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 20_000_000))
        if u.path == "/api/save" and q.get("id") in {p["id"] for p in phrases()}:
            save(q["id"], body)
            return self._json({"ok": True})
        if u.path == "/api/reject" and q.get("i", "").isdigit():
            reject(int(q["i"]), body.decode("utf-8", "replace"))
            return self._json({"ok": True})
        if u.path == "/api/mark" and q.get("i", "").isdigit():
            mark(int(q["i"]), q.get("on") == "1")
            return self._json({"ok": True})
        self._send(400, b"", "text/plain")

    def log_message(self, *a):
        pass


PAGE = """<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Outils de l'équipe Dalila</title>
<style>
:root{--ink:#16324f;--muted:#5b6b7c;--line:#d8dee6;--brand:#155a8a;--ok:#1d7a46;--bg:#f6f8fa}
body{font:15px/1.45 system-ui,sans-serif;color:var(--ink);background:var(--bg);margin:0}
header{background:#fff;border-bottom:1px solid var(--line);padding:12px 16px;display:flex;gap:8px;align-items:center;position:sticky;top:0;z-index:2}
header h1{font-size:17px;margin:0 16px 0 0} nav button{font:inherit;padding:6px 12px;border:1px solid var(--line);background:#fff;border-radius:8px;cursor:pointer}
nav button.on{background:var(--brand);color:#fff;border-color:var(--brand)} main{max-width:1100px;margin:0 auto;padding:16px}
h2{font-size:15px;margin:20px 0 8px;color:var(--muted);text-transform:uppercase;letter-spacing:.04em}
.row{display:flex;gap:10px;align-items:center;background:#fff;border:1px solid var(--line);border-radius:10px;padding:10px 12px;margin:6px 0}
.row .t{flex:1;font-size:17px} .row.done{border-color:var(--ok)} .row button{font:inherit;padding:6px 10px;border-radius:8px;border:1px solid var(--line);background:#fff;cursor:pointer}
.row button.rec{background:#b3261e;color:#fff;border-color:#b3261e} .badge{font-size:12px;color:var(--ok);font-weight:600}
.note{color:var(--muted)} .grid{display:grid;grid-template-columns:minmax(320px,2fr) 3fr;gap:16px} main{max-width:1500px} @media(max-width:800px){.grid{grid-template-columns:1fr}}
.how{background:#fff;border:1px solid var(--line);border-left:4px solid var(--brand);border-radius:10px;padding:10px 14px;margin:0 0 10px}
.detail{background:#fff;border:2px solid var(--brand);border-radius:12px;padding:12px 14px;margin:0 0 12px}
.where{color:var(--muted);font-size:13px} .quote{font-size:18px;line-height:1.5;background:#fffbe6;border-radius:8px;padding:10px 12px;margin:8px 0}
.steps{margin:8px 0;padding-inline-start:20px} .steps li{margin:4px 0} #why textarea{width:100%;font:inherit;box-sizing:border-box}
.viewer{position:sticky;top:64px;align-self:start} .bar{display:flex;gap:6px;align-items:center;margin:0 0 6px;flex-wrap:wrap}
.bar button{font:inherit;padding:5px 10px;border-radius:8px;border:1px solid var(--line);background:#fff;cursor:pointer} .bar span{min-width:70px;text-align:center}
.pane{height:calc(100vh - 140px);overflow:auto;border:1px solid var(--line);background:#fff} .pane img{display:block;width:100%;cursor:zoom-in}
.rule .chip{display:inline-block;font-size:12px;padding:1px 8px;border-radius:99px;background:#eef2f6;margin-inline-end:6px}
.rule .chip.interdite{background:#fde7e5;color:#9b1c13} .rule .chip.autorisée{background:#e3f4ea;color:#1d7a46} .rule .chip.sous_conditions{background:#fff3d6;color:#7a5200}
.rule.bad{border-color:#b3261e} .rule{background:#fff;border:1px solid var(--line);border-radius:10px;padding:10px 12px;margin:6px 0;cursor:pointer} .rule.sel{outline:2px solid var(--brand)}
.rule.ok{border-color:var(--ok)} .rule small b{color:#b3261e} .rule small{color:var(--muted)} .scan img{width:100%;border:1px solid var(--line);background:#fff}
select{font:inherit;padding:6px}
.act{display:flex;gap:8px;margin:8px 0} .act button{font:inherit;padding:8px 12px;border-radius:8px;border:1px solid var(--line);background:#fff;cursor:pointer}
.act .yes{background:var(--ok);color:#fff;border-color:var(--ok)}
</style>
<header><h1>Outils de l'équipe</h1><nav><button id="b-rec" class="on">Enregistrer</button> <button id="b-chk">Vérifier les règles</button></nav></header>
<main>
<section id="rec">
<p class="note">Lisez chaque phrase naturellement, comme un visiteur. Enregistrer, puis Arrêter; réécoutez; « Garder » enregistre le fichier
(data/cache/recordings/). Un ✓ vert = déjà gardé; vous pouvez refaire une phrase.</p>
<div id="phr"></div>
</section>
<section id="chk" hidden>
<div class="how"><b>Votre rôle :</b> Dalila cite ces règles mot pour mot aux investisseurs. Elles ont été lues sur les scans par un modèle,
qui peut se tromper. Pour chaque règle : trouvez l'article sur la page à droite, comparez les mots, vérifiez le statut. Seules les règles
sur les activités (autorisée, interdite, sous conditions) comptent pour la démo : commencez par Korba.</div>
<p><select id="zone"></select> <span id="zstat" class="note"></span>
<label class="note"><input type="checkbox" id="all"> montrer aussi les articles généraux</label></p>
<div class="grid">
 <div>
  <div id="detail" class="detail" hidden>
   <div class="where" id="where"></div>
   <div class="quote" id="quote" dir="auto"></div>
   <ol class="steps">
    <li>Sur la page à droite, trouvez <b id="art"></b> <span class="note" id="printed"></span>. Pas sur cette page ? Regardez la page d'avant ou d'après.</li>
    <li>Les mots du cadre ci-dessus sont-ils <b>les mêmes</b> que sur le scan ? (accents et ponctuation : peu importe)</li>
    <li>Le passage dit-il bien que l'activité est <b id="stat"></b> ?</li>
   </ol>
   <div class="act">
    <button class="yes" id="yes">✓ Oui aux trois : conforme</button>
    <button id="diff">✗ Différent…</button>
    <button id="no">Retirer la coche</button>
    <button id="skip">Passer →</button>
   </div>
   <form id="why" hidden><textarea id="raison" rows="2" placeholder="Ce qui ne va pas : mots différents, mauvais statut, passage introuvable…"></textarea>
    <button class="yes" type="submit">Enregistrer</button></form>
   <p class="note" id="state"></p>
  </div>
  <div id="rules"></div>
 </div>
 <div class="viewer">
  <div class="bar"><button id="prev">◀ page d'avant</button><span id="pg"></span><button id="next">page d'après ▶</button>
   <button id="zout">−</button><button id="zin">+</button><a id="big" target="_blank">ouvrir en grand ↗</a></div>
  <div class="pane" id="pane"><img id="img" alt=""></div>
 </div>
</div>
</section>
</main>
<script>
const $ = (s) => document.querySelector(s)
const tab = (r) => { $('#rec').hidden = !r; $('#chk').hidden = r; $('#b-rec').classList.toggle('on', r); $('#b-chk').classList.toggle('on', !r); if (!r) loadZones() }
$('#b-rec').onclick = () => tab(true); $('#b-chk').onclick = () => tab(false)

let rec = null
async function loadPhrases() {
  const d = await (await fetch('/api/phrases')).json(), saved = new Set(d.saved), box = $('#phr')
  box.innerHTML = ''
  let lang = null
  for (const p of d.phrases) {
    if (p.lang !== lang) { lang = p.lang; const h = document.createElement('h2'); h.textContent = d.names[lang]; box.append(h) }
    const row = document.createElement('div'); row.className = 'row' + (saved.has(p.id) ? ' done' : '')
    const t = document.createElement('div'); t.className = 't'; t.dir = 'auto'; t.textContent = p.dit
    const b = document.createElement('button'); b.textContent = '● Enregistrer'
    const play = document.createElement('audio'); play.controls = true; play.hidden = !saved.has(p.id); if (saved.has(p.id)) play.src = '/clip/' + p.id + '?' + Date.now()
    const keep = document.createElement('button'); keep.textContent = 'Garder'; keep.hidden = true
    const badge = document.createElement('span'); badge.className = 'badge'; badge.textContent = saved.has(p.id) ? '✓' : ''
    let blob = null
    b.onclick = async () => {
      if (rec && rec.id === p.id) { rec.r.stop(); return }
      if (rec) return
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const r = new MediaRecorder(stream), chunks = []
      r.ondataavailable = (e) => e.data.size && chunks.push(e.data)
      r.onstop = () => { stream.getTracks().forEach((x) => x.stop()); blob = new Blob(chunks, { type: r.mimeType || 'audio/webm' })
        play.src = URL.createObjectURL(blob); play.hidden = false; keep.hidden = false; b.textContent = '● Refaire'; b.classList.remove('rec'); rec = null }
      r.start(); rec = { id: p.id, r }; b.textContent = '■ Arrêter'; b.classList.add('rec')
    }
    keep.onclick = async () => { await fetch('/api/save?id=' + p.id, { method: 'POST', body: blob }); keep.hidden = true; row.classList.add('done'); badge.textContent = '✓' }
    row.append(t, b, play, keep, badge); box.append(row)
  }
}

let current = null, rows = [], delta = 0, zoom = 100
const ACT = new Set(['autorisée', 'interdite', 'sous_conditions'])
const LABEL = { 'autorisée': 'autorisée', interdite: 'interdite', sous_conditions: 'autorisée sous conditions', vocation: '(article général)' }
const byAgent = (r) => r.ok && /claude|agent/i.test(r.par || '')
const state = (r) => r.rejet ? 'bad' : r.ok && !byAgent(r) ? 'ok' : 'todo'

async function loadZones() {
  const d = await (await fetch('/api/zones')).json(), sel = $('#zone'), was = sel.value
  sel.innerHTML = d.zones.map((z) => `<option value="${z.zone_id}">${z.demo ? '★ ' : ''}${z.zone_id} · ${z.pdf.replace(/^\\d+__/, '').replace(/(-compressed)?\\.pdf$/, '')}</option>`).join('')
  if (was) sel.value = was
  if (!d.pdftocairo) $('#zstat').textContent = 'pdftocairo introuvable : pas de scan.'
  loadRules()
}
$('#zone').onchange = () => { current = null; loadRules() }
$('#all').onchange = () => loadRules()
async function loadRules() {
  rows = (await (await fetch('/api/rules?zone=' + $('#zone').value)).json()).filter((r) => $('#all').checked || ACT.has(r.statut))
  const box = $('#rules'); box.innerHTML = ''
  const done = rows.filter((r) => state(r) !== 'todo').length
  $('#zstat').textContent = `${done} / ${rows.length} faites`
  for (const r of rows) {
    const d = document.createElement('div'); d.className = 'rule ' + (state(r) === 'ok' ? 'ok' : state(r) === 'bad' ? 'bad' : '') + (current === r.i ? ' sel' : '')
    d.innerHTML = '<small></small><div dir="auto"></div>'
    const tag = state(r) === 'ok' ? '✓ conforme' : state(r) === 'bad' ? '✗ différent' : byAgent(r) ? 'cochée par un agent : à revoir' : 'à faire'
    d.querySelector('small').innerHTML = `<span class="chip ${r.statut}">${LABEL[r.statut] || r.statut}</span>`
    d.querySelector('small').append(`${r.article || '?'} · p.${r.page} · ${tag}`)
    d.querySelector('div').textContent = r.texte.length > 140 ? r.texte.slice(0, 140) + '…' : r.texte
    d.onclick = () => select(r.i)
    box.append(d)
  }
  if (current == null) { const first = rows.find((r) => state(r) === 'todo') || rows[0]; if (first) select(first.i) }
  else select(current, true)
}
function select(i, keepPage) {
  const r = rows.find((x) => x.i === i); if (!r) return
  const changed = current !== i
  current = i
  document.querySelectorAll('.rule').forEach((x, k) => x.classList.toggle('sel', rows[k].i === i))
  $('#detail').hidden = false
  $('#where').textContent = `${r.sous_zone ? 'Sous-zone ' + r.sous_zone + ' · ' : ''}page ${r.page} du PDF`
  $('#quote').textContent = r.texte
  $('#art').textContent = '« ' + (r.article || "l'article") + ' »'
  $('#printed').textContent = r.page_imprimee ? `(numéro imprimé en bas : ${r.page_imprimee})` : ''
  $('#stat').textContent = LABEL[r.statut] || r.statut
  $('#yes').hidden = state(r) === 'ok'; $('#no').hidden = !r.ok; $('#why').hidden = true
  $('#state').textContent = r.rejet ? 'Marquée différente : ' + r.rejet : r.ok ? 'Cochée par : ' + r.par : ''
  if (changed || !keepPage) { delta = 0; showPage() }
}
function showPage() {
  const r = rows.find((x) => x.i === current); if (!r) return
  const url = `/scan?i=${current}&d=${delta}`
  $('#img').src = url; $('#big').href = url; $('#pg').textContent = 'page ' + (r.page + delta)
  $('#pane').scrollTop = 0
}
$('#prev').onclick = () => { if (delta > -3) { delta--; showPage() } }
$('#next').onclick = () => { if (delta < 3) { delta++; showPage() } }
const setZoom = (z) => { zoom = Math.max(60, Math.min(300, z)); $('#img').style.width = zoom + '%' }
$('#zin').onclick = () => setZoom(zoom + 30); $('#zout').onclick = () => setZoom(zoom - 30)
$('#img').onclick = (e) => {  // click: zoom in where you clicked, click again: back to the whole page
  const pane = $('#pane'), rect = e.target.getBoundingClientRect(), fx = (e.clientX - rect.left) / rect.width, fy = (e.clientY - rect.top) / rect.height
  setZoom(zoom > 100 ? 100 : 200)
  requestAnimationFrame(() => { pane.scrollLeft = fx * pane.scrollWidth - pane.clientWidth / 2; pane.scrollTop = fy * pane.scrollHeight - pane.clientHeight / 2 })
}
const nextTodo = () => { const k = rows.findIndex((x) => x.i === current); const n = rows.slice(k + 1).find((r) => state(r) === 'todo'); current = n ? n.i : current }
$('#yes').onclick = async () => { await fetch('/api/mark?on=1&i=' + current, { method: 'POST' }); nextTodo(); loadZones() }
$('#no').onclick = async () => { await fetch('/api/mark?on=0&i=' + current, { method: 'POST' }); loadZones() }
$('#skip').onclick = () => { nextTodo(); select(current) }
$('#diff').onclick = () => { $('#why').hidden = false; $('#raison').focus() }
$('#why').onsubmit = async (e) => { e.preventDefault(); const t = $('#raison').value.trim(); if (!t) return
  await fetch('/api/reject?i=' + current, { method: 'POST', body: t }); $('#raison').value = ''; nextTodo(); loadZones() }
loadPhrases()
</script></html>"""


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print(f"http://127.0.0.1:{port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
