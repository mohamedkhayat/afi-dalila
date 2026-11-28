"""Needs analysis (story 91): what each conversation was about, read by the model from anonymised text only, one conversation at a time.

Results are cached in the learning store; the page shows what exists and never waits for the model.
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict

from dalila.agent.client import Client, Reply, get_client
from dalila.learning import store

KEYS = ("profil", "intention", "stade", "sentiment", "questions_sans_reponse", "besoin")
PROMPT = ("Tu lis une conversation anonymisée entre un visiteur et Dalila, l'assistante de l'AFI. Réponds seulement par du JSON avec ces clés: "
          '"profil" (investisseur, promoteur, étudiant, autre), "intention" (recherche_lot, règle_de_zone, service_afi, projet, autre), '
          '"stade" (découverte, comparaison, décision), "sentiment" (positif, neutre, négatif), "questions_sans_reponse" (liste de courtes phrases, '
          'les demandes restées sans réponse utile), "besoin" (un besoin non couvert en quelques mots, ou null). Ne cite aucun nom ni chiffre personnel.')


def _parse(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, re.S)
    try:
        d = json.loads(m.group(0)) if m else None
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def pending() -> list[str]:
    """Sessions with turns the cache has not seen (new, or more turns since)."""
    rows = store.rows("SELECT t.session AS session FROM turns t LEFT JOIN analyses a ON a.session = t.session WHERE t.session != '' "
                      "GROUP BY t.session HAVING a.nb_turns IS NULL OR a.nb_turns != COUNT(*)")
    return [r["session"] for r in rows]


def analyse_pending(client: Client | None = None, limit: int | None = None) -> dict:
    """Analyse the sessions that need it, one at a time. Without a client the real model is used, and only when the GPU rules allow."""
    todo = pending()[:limit]
    if not todo:
        return {"analysed": 0}
    if client is None:
        from dalila.eval.run import gpu_free
        free, why = gpu_free()
        if not free:
            return {"analysed": 0, "busy": why}
        client = get_client()
    done = 0
    for session in todo:
        turns = store.rows("SELECT text, understood, rating FROM turns WHERE session=? ORDER BY ts, log_id", (session,))
        lines = "\n".join(f"- {t['text']}" + ("  [non compris]" if not t["understood"] else "") + ("  [mal noté]" if (t["rating"] or 0) < 0 else "") for t in turns)
        r = client.chat([{"role": "system", "content": PROMPT}, {"role": "user", "content": lines}])
        d = _parse(r.content) if isinstance(r, Reply) else None
        if d is None:  # unavailable or unreadable: it stays pending and is tried again next time
            continue
        qs = d.get("questions_sans_reponse")
        store.run("INSERT OR REPLACE INTO analyses VALUES(?,?,?,?,?,?,?,?,?)",
                  (session, len(turns), *(str(d.get(k) or "")[:80] for k in ("profil", "intention", "stade", "sentiment")),
                   json.dumps([str(q)[:160] for q in qs][:5] if isinstance(qs, list) else [], ensure_ascii=False), str(d.get("besoin") or "")[:120], store.now()))
        done += 1
    return {"analysed": done}


def analyses() -> list[dict]:
    """Every conversation with what is known of it: the six fields are None until `analyse_pending` has read it."""
    known = {r["session"]: r for r in store.rows("SELECT * FROM analyses")}
    out = []
    for s in store.rows("SELECT DISTINCT session FROM turns WHERE session != '' ORDER BY session"):
        a = known.get(s["session"])
        row = {"session": s["session"]}
        for k in KEYS:
            row[k] = None if not a else (json.loads(a[k] or "[]") if k == "questions_sans_reponse" else a[k] or None)
        out.append(row)
    return out


def by_need() -> dict[str, dict]:
    """For `needs()`: per besoin the most common profil, intention, stade and sentiment of the conversations that expressed it."""
    groups: dict[str, list[dict]] = defaultdict(list)
    for a in store.rows("SELECT * FROM analyses WHERE besoin != ''"):
        groups[a["besoin"].lower()].append(a)
    out = {}
    for besoin, rows in groups.items():
        common = {k: (Counter(a[k] for a in rows if a[k]).most_common(1) or [(None, 0)])[0][0] for k in ("profil", "intention", "stade", "sentiment")}
        out[besoin] = {**common, "questions_sans_reponse": sorted({q for a in rows for q in json.loads(a["questions_sans_reponse"] or "[]")})}
    return out
