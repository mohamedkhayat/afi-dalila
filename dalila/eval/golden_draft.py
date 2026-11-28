"""Draft the empty language lines of the golden set with the main model: `python -m dalila.eval.golden_draft [--limit N]`.

Drafts land as `draft` (« à vérifier »): a person confirms or fixes every line in the editor (SPEC: the 31B translates, a person checks).
One request at a time; stops as soon as the GPU is not just the main model (HANDOFF: borrowed, never taken).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request

from dalila.agent.client import HttpClient, Reply, config
from dalila.eval import golden_ui as ui
from dalila.eval.run import gpu_free

STYLES = {
    "tn_ar": ("dialecte tunisien (derja) écrit en lettres arabes, comme un Tunisien l'écrit à un ami sur WhatsApp (mots usuels: نحب, باش, برشا, توا, عندي, شنوة)",
              "نحب أرض باش نحل معصرة زيت قريب من نابل | عندي مشروع سردين"),
    "tn_lat": ("arabizi tunisien: derja en lettres latines et chiffres (3=ع, 7=ح, 9=ق, 5=خ, 8=غ, 2=ء), style SMS, sans accents",
               "n7eb terrain f Sfax | 3andi projet sardine | w el lot elli 9bal, chkoun jiranou ? | non, 3000 m² mouch 5000"),
    "tn_mix": ("mélange naturel de derja (lettres arabes) et de français comme parlent les Tunisiens; termes techniques (projet, lot, zone, attestation) en français",
               "عندي projet industriel في سوسة | نحب lot قريب من port"),
    "ar": ("arabe standard moderne, lettres arabes", ""),
    "en": ("anglais courant", ""),
    "de": ("allemand courant", ""),
    "tr": ("turc courant", ""),
}


def prompt(fr: str, key: str) -> list[dict]:
    style, shots = STYLES[key]
    ex = f"\nExemples du style (autres questions): {shots}" if shots else ""
    return [{"role": "system", "content": "Tu aides à construire le jeu de test d'un chatbot de l'agence foncière industrielle tunisienne (AFI). "
             "On te donne la question d'un investisseur en français; réécris-la fidèlement dans le style demandé. Garde les chiffres (en chiffres occidentaux), les unités et les noms "
             "de lieux, d'organismes et de services (AFI, APII, ZDR, Korba…) tels quels. N'ajoute rien, ne commente pas, réponds par la seule phrase."},
            {"role": "user", "content": f"Question: {fr}\nStyle: {style}.{ex}"}]


def clean(text: str) -> str:
    t = text.strip().strip('"«» ').splitlines()[0].strip() if text.strip() else ""
    return re.sub(r"^(Question|Réponse)\s*:\s*", "", t).strip('"«» ')


def _remote(base: str):
    """Read and write through a running editor, so a person's edit is never lost to a write race between two processes."""
    def get():
        return json.load(urllib.request.urlopen(base + "/api/data", timeout=10))["seeds"]

    def put(sid, key, text):
        req = urllib.request.Request(base + "/api/variant", json.dumps({"seed": sid, "key": key, "text": text, "status": "draft", "by": ""}).encode(), {"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=10).read()
    return get, put


def run(client, limit: int | None = None, keys=tuple(STYLES), check_gpu=lambda: (True, "ok"), ui_url: str | None = None) -> dict:
    get, put = _remote(ui_url) if ui_url else (lambda: ui.load()["seeds"], lambda sid, key, text: ui.set_variant(sid, key, text, "draft", ""))
    done = skipped = 0
    for s in get():
        fr = s["variants"]["fr"]["text"].strip()
        for key in keys:
            if not fr or s["variants"][key]["text"].strip():
                continue
            if limit is not None and done >= limit:
                return {"drafted": done, "stopped": "limit"}
            ok, why = check_gpu()
            if not ok:
                return {"drafted": done, "stopped": f"GPU busy ({why})"}
            r = client.chat(prompt(fr, key))
            text = clean(r.content) if isinstance(r, Reply) else ""
            if not text:
                skipped += 1
                continue
            now = next(x for x in get() if x["id"] == s["id"])["variants"][key]["text"].strip()
            if now:  # a person typed this line while the model was thinking: theirs wins
                continue
            put(s["id"], key, text)  # draft: a person still has to confirm it
            done += 1
    return {"drafted": done, "skipped": skipped, "stopped": None}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--ui", help="running editor to write through, e.g. http://127.0.0.1:8800")
    args = ap.parse_args(argv)
    os.environ.setdefault("AFI_LLM_TIMEOUT", "180")  # the main model thinks: give it time
    cfg = config()
    free, why = gpu_free(cfg)
    if not free:
        print(f"GPU busy, nothing drafted ({why}).", file=sys.stderr)
        return 2
    print(run(HttpClient(cfg), args.limit, check_gpu=lambda: gpu_free(cfg), ui_url=args.ui))
    return 0


if __name__ == "__main__":
    sys.exit(main())
