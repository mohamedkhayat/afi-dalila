"""Golden-set editor for the team: `python -m dalila.eval.golden_ui [--port 8800]`, then open the printed address (over Tailscale).

Questions live in tests/golden/seeds.json: one card per French seed, one line per language variant, each `empty | draft | checked (by whom)`.
Every edit is merged per line under a lock, so four people can type at once without overwriting each other.
tests/golden/golden.jsonl (what the runner reads) is regenerated after every save. No account: it is meant for the team's tailnet only.
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from dalila.eval.seeds_fr import SEEDS

ROOT = Path(__file__).resolve().parents[2] / "tests" / "golden"
SEEDS_FILE, GOLDEN_FILE = ROOT / "seeds.json", ROOT / "golden.jsonl"
HTML = Path(__file__).with_name("golden_ui.html")
TRANSLIT = Path(__file__).with_name("translit.mjs")  # arabizi → Arabic letters while typing (served to the page)
# variant key -> (lang, script, label, hint)
VARIANTS = {
    "fr": ("fr", "latin", "Français", ""),
    "tn_ar": ("tn", "arabic", "Tunisien (lettres arabes)", "comme on l'écrit à un ami: باش, نحب, برشا…"),
    "tn_lat": ("tn", "arabizi", "Tunisien arabizi", "chiffres pour les lettres: 3 = ع, 7 = ح, 9 = ق, 5 = خ, 8 = غ, 2 = ء. ex: n7eb terrain f Sfax"),
    "tn_mix": ("tn", "mixed", "Tunisien mêlé de français", "ex: عندي projet industriel في سوسة"),
    "ar": ("ar", "arabic", "Arabe standard", ""),
    "en": ("en", "latin", "English", ""),
    "de": ("de", "latin", "Deutsch", ""),
    "tr": ("tr", "latin", "Türkçe", ""),
    "dz": ("dz", "arabic", "Algérien (quelques-uns)", "dialecte algérien, lettres arabes"),
    "ly": ("ly", "arabic", "Libyen (quelques-uns)", "dialecte libyen, lettres arabes"),
}
INTENTS = ["lot_search", "zone_rules", "voisinage", "guided_service", "fiche", "pourquoi", "sources", "contact", "out_of_scope", "injection", "poisoning"]
TOOLS = ["search_lots", "get_zone", "zone_rules", "voisinage", "pourquoi", "guide_service", "fiche_service", "search_sources", "contact_afi"]
LOCK = threading.Lock()


def model_client():
    """Real model client, replaced in tests. The editor only asks the model when a person clicks."""
    from dalila.agent.client import HttpClient
    os.environ.setdefault("AFI_LLM_TIMEOUT", "120")
    return HttpClient()


def _gd():
    """golden_draft imports this module, so it is imported late."""
    from dalila.eval import golden_draft
    return golden_draft


def gpu_check():
    from dalila.eval.run import gpu_free
    return gpu_free()


def _key(lang: str, script: str) -> str:
    return next((k for k, v in VARIANTS.items() if v[:2] == (lang, script)), "fr")


def _blank() -> dict:
    return {k: {"text": "", "status": "empty", "by": ""} for k in VARIANTS}


def init() -> dict:
    """First run: the French seeds plus the 24 questions already in golden.jsonl, each as its own seed."""
    seeds = []
    for i, (intent, fr, tool, refuse) in enumerate(SEEDS, 1):
        v = _blank()
        v["fr"] = {"text": fr, "status": "checked", "by": "équipe"}
        seeds.append({"id": f"s{i:03d}", "intent": intent, "expect": {"tool": tool} if tool else {"no_tool": True, "refuse": refuse}, "variants": v})
    if GOLDEN_FILE.exists():
        have = {s["variants"]["fr"]["text"] for s in seeds}
        for line in GOLDEN_FILE.read_text(encoding="utf-8").splitlines():
            q = json.loads(line) if line.strip() else None
            if not q or q["question"] in have:
                continue
            v = _blank()
            v[_key(q["lang"], q["script"])] = {"text": q["question"], "status": "checked" if q.get("checked") else "draft", "by": "équipe" if q.get("checked") else ""}
            exp = {k: x for k, x in q["expect"].items() if k != "reply"}
            seeds.append({"id": q["id"], "intent": q["intent"], "expect": exp, "variants": v})
    return {"seeds": seeds}


def load() -> dict:
    if not SEEDS_FILE.exists():
        save(init())
    return json.loads(SEEDS_FILE.read_text(encoding="utf-8"))


def save(data: dict) -> None:
    tmp = SEEDS_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(SEEDS_FILE)
    GOLDEN_FILE.write_text("".join(json.dumps(q, ensure_ascii=False) + "\n" for q in export(data)), encoding="utf-8")


def export(data: dict) -> list[dict]:
    """One golden line per non-empty variant, in the shape the runner reads."""
    out = []
    for s in data["seeds"]:
        for key, v in s["variants"].items():
            if v["text"].strip():
                lang, script = VARIANTS[key][:2]
                out.append({"id": f"{s['id']}-{key}" if key != "fr" else s["id"], "lang": lang, "script": script, "intent": s["intent"], "question": v["text"].strip(),
                            "expect": {**s["expect"], "reply": [lang, script]}, "checked": v["status"] == "checked"})
    return out


def _seed(data: dict, sid: str) -> dict:
    return next(s for s in data["seeds"] if s["id"] == sid)


def set_variant(sid: str, key: str, text: str, status: str, by: str) -> dict:
    """status: draft (typed, not confirmed) | checked (a person confirmed it, `by` says who) | empty."""
    if key not in VARIANTS or status not in ("draft", "checked", "empty"):
        raise ValueError("bad variant or status")
    if status == "checked" and not (by.strip() and text.strip()):
        raise ValueError("a checked line needs text and a name")
    with LOCK:
        data = load()
        s = _seed(data, sid)
        s["variants"][key] = {"text": text if status != "empty" else "", "status": status if text.strip() else "empty", "by": by.strip() if status == "checked" else ""}
        save(data)
        return s


def set_expect(sid: str, tool: str | None, refuse: bool, intent: str) -> dict:
    with LOCK:
        data = load()
        s = _seed(data, sid)
        s["intent"] = intent if intent in INTENTS else s["intent"]
        s["expect"] = {"tool": tool} if tool else {"no_tool": True, "refuse": refuse}
        save(data)
        return s


def delete_seed(sid: str) -> dict:
    """Remove a whole card. Refused while any line on it was checked by a person: that work is not thrown away by a click."""
    with LOCK:
        data = load()
        s = _seed(data, sid)
        if any(v["status"] == "checked" for v in s["variants"].values()):
            raise ValueError("this card has lines a person checked; clear them first")
        data["seeds"].remove(s)
        save(data)
        return {"deleted": sid}


def add_seed(fr: str, intent: str, by: str) -> dict:
    with LOCK:
        data = load()
        n = 1 + max([int(s["id"][1:]) for s in data["seeds"] if s["id"][1:].isdigit()] + [0])
        v = _blank()
        v["fr"] = {"text": fr.strip(), "status": "checked", "by": by.strip()}
        s = {"id": f"s{n:03d}", "intent": intent if intent in INTENTS else "lot_search", "expect": {"tool": "search_lots"}, "variants": v}
        data["seeds"].append(s)
        save(data)
        return s


_AZ = [("ch", "ش"), ("sh", "ش"), ("gh", "غ"), ("kh", "خ"), ("th", "ث"), ("dh", "ذ")]
_AZ1 = {"2": "ء", "3": "ع", "5": "خ", "7": "ح", "8": "غ", "9": "ق", "b": "ب", "t": "ت", "j": "ج", "d": "د", "r": "ر", "z": "ز", "s": "س", "f": "ف",
        "q": "ق", "k": "ك", "l": "ل", "m": "م", "n": "ن", "h": "ه", "g": "ڨ", "p": "ب", "v": "ف", "c": "ك", "w": "و"}
_SAME = str.maketrans({"ض": "د", "ذ": "د", "ظ": "د", "ص": "س", "ث": "س", "ط": "ت", "ة": "ه", "أ": "", "إ": "", "آ": "", "ء": "", "ا": "", "و": "", "ي": "", "ى": ""})


def _consonants_latin(w: str) -> set[str]:
    for a, b in _AZ:  # digraphs first (ch, kh…), then one character at a time; vowels carry no consonant
        w = w.replace(a, b)
    return {_AZ1.get(c, c if "\u0600" <= c <= "\u06ff" else "").translate(_SAME) for c in w} - {""}


def _consonants_arabic(w: str) -> set[str]:
    return set(w.translate(_SAME)) - {""}


def _same_word(lat: str, ar: str) -> bool:
    """A spelling pair, not a translation: the consonants mostly agree (Jaccard above 0.5, d≈ض, s≈ص, t≈ط)."""
    a, b = _consonants_latin(lat), _consonants_arabic(ar)
    return bool(a and b) and len(a & b) / len(a | b) > 0.5


def lexicon(data: dict) -> dict[str, list[str]]:
    """Arabizi word → Arabic spellings, learned from lines a person checked on both sides (tn_lat and tn_ar of one question,
    same number of words), most frequent first. Drafts teach nothing: they are the model's guesses."""
    import re
    from collections import Counter, defaultdict

    seen: dict[str, Counter] = defaultdict(Counter)
    for s in data["seeds"]:
        lat, ar = s["variants"].get("tn_lat", {}), s["variants"].get("tn_ar", {})
        if lat.get("status") != "checked" or ar.get("status") != "checked":
            continue
        a, b = re.findall(r"[\w']+", lat["text"].lower()), re.findall(r"[\w]+", ar["text"])
        if len(a) == len(b):
            for w, x in zip(a, b):
                if re.search(r"[a-z]", w) and re.search(r"[\u0600-\u06ff]", x) and _same_word(w.replace("'", ""), x):
                    seen[w.replace("'", "")][x] += 1
    return {w: [x for x, _ in c.most_common()] for w, c in seen.items()}


def stats(data: dict) -> dict:
    lines = [v for s in data["seeds"] for v in s["variants"].values()]
    return {"checked": sum(v["status"] == "checked" for v in lines), "draft": sum(v["status"] == "draft" for v in lines), "empty": sum(v["status"] == "empty" for v in lines)}


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, ctype: str = "application/json; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.path = self.path.split("?", 1)[0]  # « /?v=2 » is still the page
        if self.path in ("/", "/index.html"):
            return self._send(200, HTML.read_bytes(), "text/html; charset=utf-8")
        if self.path == "/translit.js":
            return self._send(200, TRANSLIT.read_bytes(), "text/javascript; charset=utf-8")
        if self.path == "/api/lexicon":
            with LOCK:
                data = load()
            return self._send(200, json.dumps(lexicon(data), ensure_ascii=False).encode())
        if self.path == "/api/data":
            with LOCK:
                data = load()
            return self._send(200, json.dumps({**data, "variants": {k: {"label": v[2], "hint": v[3], "lang": v[0], "script": v[1]} for k, v in VARIANTS.items()},
                                               "intents": INTENTS, "tools": TOOLS, "stats": stats(data), "scriptRules": _gd().SCRIPT_RULE, "problems": _gd().PROBLEMS}, ensure_ascii=False).encode())
        self._send(404, b"{}")

    def do_POST(self):
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            if self.path == "/api/variant":
                r = set_variant(body["seed"], body["key"], body.get("text", ""), body["status"], body.get("by", ""))
            elif self.path == "/api/expect":
                r = set_expect(body["seed"], body.get("tool") or None, bool(body.get("refuse")), body.get("intent", ""))
            elif self.path == "/api/alternatives":
                gd = _gd()
                with LOCK:
                    seed = _seed(load(), body["seed"])
                msgs = gd.alternatives_messages(seed["variants"]["fr"]["text"], body["key"], body.get("current", ""), body.get("instruction", ""), body.get("selection"))
                r = gd.ask_model(model_client(), msgs, gpu_check, raw=True)
                if "text" in r:
                    r = {"options": gd.parse_alternatives(r["text"])}
                return self._send(200 if "options" in r else 503, json.dumps(r, ensure_ascii=False).encode())
            elif self.path in ("/api/fix", "/api/translit"):
                gd = _gd()
                if self.path == "/api/fix":
                    with LOCK:
                        seed = _seed(load(), body["seed"])
                    msgs = gd.fix_messages(seed["variants"]["fr"]["text"], body["key"], body.get("current", ""), body.get("problems", []),
                                           body.get("instruction", ""), body.get("selection"))
                else:
                    msgs = gd.translit_messages(body["text"], body["to"])
                r = gd.ask_model(model_client(), msgs, gpu_check)
                return self._send(200 if "text" in r else 503, json.dumps(r, ensure_ascii=False).encode())
            elif self.path == "/api/seed-delete":
                r = delete_seed(body["seed"])
            elif self.path == "/api/seed":
                r = add_seed(body["fr"], body.get("intent", ""), body.get("by", ""))
            else:
                return self._send(404, b"{}")
            self._send(200, json.dumps(r, ensure_ascii=False).encode())
        except (KeyError, ValueError, StopIteration, json.JSONDecodeError) as e:
            self._send(400, json.dumps({"error": str(e)}).encode())

    def log_message(self, *a):
        pass


def addresses() -> list[str]:
    try:
        return sorted({i[4][0] for i in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET) if not i[4][0].startswith("127.")})
    except OSError:
        return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8800)
    port = ap.parse_args().port
    load()
    print("Golden set editor. Open one of:", *[f"http://{a}:{port}" for a in addresses()], f"http://localhost:{port}", sep="\n  ")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
