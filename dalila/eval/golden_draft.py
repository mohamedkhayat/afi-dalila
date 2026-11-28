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
import time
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


# ---- fix a line with human guidance, and convert between scripts (used by the editor) ---------------------------------------------------
PROBLEMS = {
    "langue": "Ce n'est pas la bonne langue ou le bon dialecte",
    "ecriture": "Ce n'est pas la bonne écriture (lettres arabes / lettres latines / chiffres arabizi)",
    "sens": "Le sens n'est pas celui de la question en français",
    "naturel": "Ce n'est pas naturel, ce n'est pas comme on parle ou écrit vraiment",
    "chiffres": "Un chiffre, un lieu ou un nom propre a été changé",
    "formel": "Trop formel ou trop long: un investisseur écrirait plus court",
    "autre": "Autre chose (voir mes instructions)",
}
SCRIPT_RULE = {
    "fr": "français, lettres latines",
    "tn_ar": "dialecte tunisien (derja), UNIQUEMENT des lettres arabes (aucune lettre latine, sauf sigles comme AFI, ZDR)",
    "tn_lat": "arabizi tunisien: dialecte tunisien en lettres LATINES et chiffres (3=ع 7=ح 9=ق 5=خ 8=غ 2=ء), AUCUNE lettre arabe",
    "tn_mix": "mélange de derja en lettres arabes et de mots français en lettres latines",
    "ar": "arabe standard moderne, UNIQUEMENT des lettres arabes",
    "en": "anglais, lettres latines", "de": "allemand, lettres latines", "tr": "turc, lettres latines",
    "dz": "dialecte algérien, lettres arabes", "ly": "dialecte libyen, lettres arabes",
}


def _passage(current: str, selection: dict | None) -> str | None:
    """The words the reviewer selected in the line, or None for the whole line."""
    if not selection:
        return None
    a, b = int(selection.get("start", 0)), int(selection.get("end", 0))
    part = current[max(0, a):max(0, b)].strip()
    return part or None


def fix_messages(fr: str, key: str, current: str, problems: list[str], instruction: str, selection: dict | None = None) -> list[dict]:
    style = STYLES.get(key, (SCRIPT_RULE.get(key, ""), ""))[0]
    part = _passage(current, selection)
    wrong = "\n".join(f"- {PROBLEMS[p]}" for p in problems if p in PROBLEMS) or "- (non précisé)"
    system = ("Tu corriges une ligne du jeu de test d'un chatbot de l'agence foncière industrielle tunisienne (AFI). Un relecteur humain te dit ce qui ne va pas; "
              "suis ses indications à la lettre. Garde les chiffres, unités, lieux et noms d'organismes (AFI, APII, ZDR, Korba…) tels quels. "
              "Réponds par la seule phrase corrigée, sans commentaire.")
    user = (f"Question d'origine en français: {fr}\n"
            f"Langue et écriture OBLIGATOIRES: {SCRIPT_RULE.get(key, style)}\n"
            f"Style: {style}\n"
            f"Version actuelle: {current or '(vide)'}\n"
            f"Ce qui ne va pas:\n{wrong}\n"
            f"Instructions du relecteur: {instruction.strip() or '(aucune)'}")
    if part:
        user += (f"\nLe relecteur a sélectionné ce passage: «{part}». Corrige ce passage seulement et ne change rien d'autre dans la ligne; "
                 "réponds par la ligne entière.")
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def alternatives_messages(fr: str, key: str, current: str, instruction: str, selection: dict | None = None, n: int = 3) -> list[dict]:
    """N other ways to write the line (or only the selected passage), one per line, for the reviewer to pick from."""
    msgs = fix_messages(fr, key, current, [], instruction, selection)
    msgs[0]["content"] = msgs[0]["content"].replace("Réponds par la seule phrase corrigée, sans commentaire.",
                                                    f"Propose exactement {n} versions différentes, une par ligne, sans numéro ni commentaire.")
    msgs[1]["content"] += f"\nDonne {n} versions différentes de la ligne entière, une par ligne."
    return msgs


def parse_alternatives(text: str, n: int = 3) -> list[str]:
    import re

    out = [re.sub(r"^\s*(?:\d+[.)]|[-*•])\s*", "", l).strip() for l in (text or "").splitlines()]
    return list(dict.fromkeys(o for o in out if o))[:n]


def translit_messages(text: str, to: str) -> list[dict]:
    """to: `arabic` (arabizi → lettres arabes) or `arabizi` (lettres arabes → arabizi)."""
    if to == "arabic":
        task = "Transcris cet arabizi tunisien en lettres arabes, mot à mot (3=ع 7=ح 9=ق 5=خ 8=غ 2=ء), en orthographe tunisienne usuelle. Garde les mots français en lettres latines."
    else:
        task = "Transcris ce tunisien écrit en lettres arabes en arabizi (lettres latines et chiffres 3 7 9 5 8 2), comme on l'écrit en SMS. Garde les mots français tels quels."
    return [{"role": "system", "content": task + " Ne traduis pas, ne change pas le sens, ne commente pas: réponds par la seule transcription."}, {"role": "user", "content": text}]


def ask_model(client, messages, check_gpu=lambda: (True, "ok"), raw: bool = False) -> dict:
    """One interactive call for the editor: {"text"} or {"error"}. Never waits: a person is looking at the screen.
    `raw` keeps every line of the reply (a list of variants), instead of the single cleaned sentence."""
    ok, why = check_gpu()
    if not ok:
        return {"error": f"Gemma n'est pas disponible pour le moment ({why})"}
    r = client.chat(messages)
    text = ((r.content or "").strip() if raw else clean(r.content)) if isinstance(r, Reply) else ""
    return {"text": text} if text else {"error": "Gemma n'a pas répondu, réessaie dans un instant"}


FR_SOURCES = ("tn_lat", "tn_ar", "tn_mix", "ar", "en", "de", "tr", "dz", "ly")


def french_messages(text: str, label: str) -> list[dict]:
    return [{"role": "system", "content": "Tu aides à construire le jeu de test d'un chatbot de l'agence foncière industrielle tunisienne (AFI). On te donne la question d'un investisseur "
             "écrite dans une autre langue ou écriture; traduis-la fidèlement en français courant. Garde les chiffres, unités, lieux et noms d'organismes (AFI, APII, ZDR, Korba…) tels quels. "
             "Réponds par la seule phrase, sans commentaire."},
            {"role": "user", "content": f"Question ({label}): {text}"}]


def _wait_gpu(check_gpu, sleep, max_wait: float, log) -> tuple[bool, str]:
    """Wait for the GPU instead of dying: an unreachable link retries soon, another model loaded retries slowly (we are borrowing the card),
    both with a ceiling on the total wait. HANDOFF: the model is borrowed, never taken, so nothing here loads or evicts anything."""
    waited, n = 0.0, 0
    while True:
        ok, why = check_gpu()
        if ok:
            return True, "ok"
        delay = min(30 * 2 ** n, 300) if "no answer" in why else 300
        if waited + delay > max_wait:
            return False, why
        log(f"GPU not available ({why}); waiting {delay:.0f}s")
        sleep(delay)
        waited, n = waited + delay, n + 1


def _retry(fn, sleep, log, tries: int = 4):
    """Run a flaky call (editor API, model request), backing off 10s, 30s, 90s; None when it never worked."""
    for i in range(tries):
        try:
            r = fn()
            if r is not None:
                return r
            why = "empty reply"
        except (OSError, ValueError) as e:  # URLError, timeouts, bad JSON
            why = type(e).__name__
        if i < tries - 1:
            log(f"  retry {i + 1}/{tries - 1} after {why}")
            sleep(10 * 3 ** i)
    return None


def run(client, limit: int | None = None, keys=tuple(STYLES), check_gpu=lambda: (True, "ok"), ui_url: str | None = None,
        sleep=time.sleep, max_wait: float = 7200, log=lambda m: print(m, flush=True)) -> dict:
    """Fill every empty line, resuming wherever the last run stopped (it only ever writes empty lines, one at a time)."""
    get, put = _remote(ui_url) if ui_url else (lambda: ui.load()["seeds"], lambda sid, key, text: ui.set_variant(sid, key, text, "draft", ""))
    seeds = _retry(get, sleep, log)
    if seeds is None:
        return {"drafted": 0, "stopped": "editor unreachable"}
    done = skipped = 0
    for s in seeds:  # seeds born from an old golden line have no French: translate one back, so the others can be drafted from it
        if s["variants"]["fr"]["text"].strip():
            continue
        src = next(((k, s["variants"][k]["text"].strip()) for k in FR_SOURCES if s["variants"][k]["text"].strip()), None)
        if not src or (limit is not None and done >= limit):
            continue
        ok, why = _wait_gpu(check_gpu, sleep, max_wait, log)
        if not ok:
            return {"drafted": done, "skipped": skipped, "stopped": f"GPU busy ({why})"}
        text = _retry(lambda: (lambda r: clean(r.content) if isinstance(r, Reply) and clean(r.content) else None)(client.chat(french_messages(src[1], ui.VARIANTS[src[0]][2]))), sleep, log)
        if text and _retry(lambda: put(s["id"], "fr", text) or True, sleep, log):
            done += 1
            log(f"french {s['id']} from {src[0]}")
        else:
            skipped += 1
    seeds = _retry(get, sleep, log) or seeds
    for s in seeds:
        fr = s["variants"]["fr"]["text"].strip()
        for key in keys:
            if not fr or s["variants"][key]["text"].strip():
                continue
            if limit is not None and done >= limit:
                return {"drafted": done, "skipped": skipped, "stopped": "limit"}
            ok, why = _wait_gpu(check_gpu, sleep, max_wait, log)
            if not ok:
                return {"drafted": done, "skipped": skipped, "stopped": f"GPU busy ({why})"}

            def ask():
                r = client.chat(prompt(fr, key))
                return clean(r.content) if isinstance(r, Reply) and clean(r.content) else None
            text = _retry(ask, sleep, log)
            if not text:
                skipped += 1
                log(f"skipped {s['id']} {key}")
                continue
            fresh = _retry(get, sleep, log)
            if fresh and next(x for x in fresh if x["id"] == s["id"])["variants"][key]["text"].strip():
                continue  # a person typed this line while the model was thinking: theirs wins
            if _retry(lambda: put(s["id"], key, text) or True, sleep, log) is None:
                skipped += 1
                continue
            done += 1
            log(f"drafted {s['id']} {key} ({done})")
    return {"drafted": done, "skipped": skipped, "stopped": None}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--ui", help="running editor to write through, e.g. http://127.0.0.1:8800")
    args = ap.parse_args(argv)
    os.environ.setdefault("AFI_LLM_TIMEOUT", "180")  # the main model thinks: give it time
    cfg = config()
    print(run(HttpClient(cfg), args.limit, check_gpu=lambda: gpu_free(cfg), ui_url=args.ui))
    return 0


if __name__ == "__main__":
    sys.exit(main())
