"""The agent loop: the model picks tools, the guards check the reply."""
from __future__ import annotations

import importlib
import json
import uuid
from typing import Callable

from dalila.agent import guards, memory, prompts
from dalila.agent.client import Client, Reply, Unavailable
from dalila.agent.lang import detect, reply_rule
from dalila.agent.toolspecs import TOOL_SPECS

MAX_STEPS = 6
UNTRUSTED = {"search_sources", "demander_conseiller"}  # a partner page, or the model's own summary: never a source of figures
Tools = dict[str, Callable[..., dict]]
TOOL_NAMES = [s["function"]["name"] for s in TOOL_SPECS]


def default_tools() -> Tools:
    """Product's tools from dalila.tools (when present) and Brain's `pourquoi`."""
    tools: Tools = {}
    try:
        mod = importlib.import_module("dalila.tools")
        tools = {n: getattr(mod, n) for n in TOOL_NAMES if hasattr(mod, n)}
    except ImportError:
        pass
    from dalila.ontology import pourquoi
    tools["pourquoi"] = pourquoi
    return tools


def _call(tools: Tools, name: str, args: dict) -> dict:
    fn = tools.get(name)
    if fn is None:
        return {"data": {"erreur": f"outil inconnu: {name}"}, "source": ""}
    try:
        res = fn(**args)
    except Exception as e:  # a broken tool must not break the conversation
        return {"data": {"erreur": f"outil indisponible ({type(e).__name__})"}, "source": ""}
    return guards.clean_result(res)


def _wrap(name: str, res: dict) -> str:
    body = guards.dumps(res)
    return f"<donnee_source>{body}</donnee_source>" if name == "search_sources" else body


def _safe_answer(lang: str, tools: Tools, script: str = "") -> str:
    text = prompts.by_script(prompts.SAFE, prompts.SAFE_ARABIZI, lang, script)
    res = _call(tools, "contact_afi", {}) if "contact_afi" in tools else None
    data = (res or {}).get("data") or {}
    card = data.get("contact") if isinstance(data.get("contact"), dict) else data
    # the contact text itself (or its phone), never the record's ids and flags (« connaissance#26 True False »)
    if not isinstance(card, dict):
        card = {}
    contact = card.get("texte") or " ".join(str(v) for k, v in card.items() if isinstance(v, str) and v and k != "source")
    return f"{text} : {contact}" if contact else f"{text}."


def _knowledge(message: str) -> tuple[str, str]:
    """The current version de connaissance, read on every call so an undo takes effect on the very next answer."""
    try:
        from dalila.learning import store
        from dalila.ontology import find_concepts, graph, _label
        extra = store.extra_labels()
        g, _ = graph(extra)
        from dalila.ontology.build import AFI
        concepts = ", ".join(f"{c}: {_label(g, AFI[c])}" for c in find_concepts(message, extra))
        return store.knowledge_text(), concepts
    except Exception:  # learning must never break an answer
        return "", ""


def _log(log_id, contexte, lang, script, message, understood):
    try:
        from dalila.learning import store
        store.log_turn(log_id, (contexte or {}).get("session_id", ""), lang, script, message, understood, (contexte or {}).get("promoteur_id"))
    except Exception:
        pass


def run(message: str, history: list[dict] | None, lang: str | None, contexte: dict | None, client: Client, tools: Tools | None = None) -> dict:
    out = _run(message, history, lang, contexte, client, tools)
    _log(out["log_id"], contexte, out["lang_detected"], out["script"], message, out["source"] != "agent_indisponible" and bool(out["tool_calls"]))
    return out


def _run(message, history, lang, contexte, client, tools):
    tools = default_tools() if tools is None else tools
    history = history or []
    lang_d, script = detect(message)
    if len(message.split()) <= 2 and any(h.get("role") == "user" for h in history):  # « oui », « 3000 »: keep the conversation's language
        last = next(h["content"] for h in reversed(history) if h.get("role") == "user" and h.get("content"))
        lang_d, script = detect(last)
    log_id = uuid.uuid4().hex
    knowledge, concepts = _knowledge(message)
    memoire = memory.resume((contexte or {}).get("promoteur_id"))
    msgs = [{"role": "system", "content": prompts.system_prompt(lang_d, script, contexte, knowledge, concepts, memoire)}]
    msgs += [{"role": h["role"], "content": h["content"]} for h in history if h.get("role") in ("user", "assistant") and h.get("content")]
    msgs.append({"role": "user", "content": message})
    doc = (contexte or {}).get("document")
    visitor = [message, memoire] + [h["content"] for h in history if h.get("role") == "user" and h.get("content")]
    if isinstance(doc, dict):
        visitor.append(str(doc.get("texte") or ""))  # figures written in the visitor's own document are theirs

    results: list[dict] = []
    used: list[dict] = []
    action = None  # a prepared demande goes to the front, where only the promoteur's button confirms it (story 93, 105)
    retried = lang_retried = False
    reply = None
    for _ in range(MAX_STEPS):
        r = client.chat(msgs, TOOL_SPECS)
        if isinstance(r, Unavailable):
            fb = _degraded(message, lang_d, script)  # DALILA.pptx slide 12: a plain lot search is still answered from the database
            if fb:
                return _out(fb, "mode_degrade", log_id, used, lang_d, script)
            return _out(prompts.by_script(prompts.UNAVAILABLE, prompts.UNAVAILABLE_ARABIZI, lang_d, script), "agent_indisponible", log_id, used, lang_d, script)
        if r.tool_calls:
            msgs.append({"role": "assistant", "content": r.content or None, "tool_calls": [
                {"id": tc["id"], "type": "function", "function": {"name": tc["name"], "arguments": json.dumps(tc["arguments"], ensure_ascii=False)}}
                for tc in r.tool_calls]})
            for tc in r.tool_calls:
                res = _call(tools, tc["name"], tc["arguments"])
                if tc["name"] not in UNTRUSTED:  # a partner page never supplies a figure, an id or a link the guards accept
                    results.append(res)
                used.append({"name": tc["name"], "arguments": tc["arguments"], "source": res.get("source", "")})
                action = _card(tc["name"], res, action)
                msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": _wrap(tc["name"], res)})
            continue
        bad = guards.bad_figures(r.content, results, visitor)
        if bad and not retried:
            retried = True
            msgs += [{"role": "assistant", "content": r.content}, {"role": "user", "content": prompts.RETRY.format(bad=", ".join(bad))}]
            continue
        if not bad and not lang_retried and len(message.split()) >= 4 and not _same_language(r.content, lang_d, script):  # a short question's language is a guess
            # a conversation begun in another language pulls the model along (seen live with a derja start): one rewrite
            lang_retried = True
            msgs += [{"role": "assistant", "content": r.content}, {"role": "user", "content": prompts.LANG_RETRY.format(rule=reply_rule(lang_d, script))}]
            continue
        reply = _safe_answer(lang_d, tools, script) if bad or not r.content.strip() else guards.guard_tags(r.content, results)
        break
    if reply is None:  # ran out of steps
        reply = _safe_answer(lang_d, tools, script)
    if action and action.get("type") == "rappel":  # the summary is the model's: a figure no tool returned and the visitor never said is blanked
        resume = action["resume"]
        for bad in guards.bad_figures(resume, results, visitor):
            resume = resume.replace(bad, "…")
        action = {**action, "resume": resume}
    return _out(reply, "; ".join(dict.fromkeys(u["source"] for u in used if u["source"])), log_id, used, lang_d, script, action)


def _degraded(message: str, lang: str, script: str) -> str | None:
    try:
        from dalila.tools.fallback import answer
        return answer(message, lang, script)
    except Exception:  # no database, no fallback: the usual « agent indisponible »
        return None


# one card per reply: the one the visitor must act on first
CARD_RANK = {"demande": 0, "rappel": 1, "recommandation": 2, "comparaison": 3, "regions": 4, "alerte": 5, "raisonnement": 6}


def _card(name: str, res: dict, current: dict | None) -> dict | None:
    new = _new_card(name, res, current)
    if new is None or new is current:
        return current
    if current and CARD_RANK.get(current["type"], 9) < CARD_RANK.get(new["type"], 9):
        return current
    return new


def _new_card(name: str, res: dict, current: dict | None) -> dict | None:
    """The card that goes with the answer (one `action` per reply): a prepared demande first, then a lot comparison, then the reasoning
    path of a « pourquoi ». Built from the tool's own result only, so every figure in a card is AFI's."""
    data = res.get("data") if isinstance(res, dict) else None
    if not isinstance(data, dict):
        return current
    if name == "preparer_demande" and "formulaire" in data:
        return {"type": "demande", "formulaire": data["formulaire"], "manque": data.get("manque", []), "submitted": False}
    if current and current["type"] == "demande":
        return current
    if name == "demander_conseiller" and data.get("resume"):
        return {"type": "rappel", "resume": data["resume"], "questions": data.get("questions", []), "envoye": False}
    if name == "recommander_lots" and data.get("lots"):
        return {"type": "recommandation", "lots": data["lots"], "secteur": data.get("secteur"), "commodites_utiles": data.get("commodites_utiles", []),
                "hors_gouvernorat": data.get("hors_gouvernorat", False)}
    if name == "comparer_regions" and data.get("regions"):
        return {"type": "regions", "regions": data["regions"], "aide_zdr": data.get("aide_zdr")}
    if name == "proposer_alerte" and data.get("criteres"):
        return {"type": "alerte", "criteres": data["criteres"], "correspondent_aujourdhui": data.get("correspondent_aujourdhui", 0)}
    if name == "comparer_lots" and len(data.get("lots") or []) >= 2:
        return {"type": "comparaison", "lots": data["lots"], "moins_cher": data.get("moins_cher"), "plus_grand": data.get("plus_grand"),
                "aide_zdr": data.get("aide_zdr")}
    if name == "pourquoi" and data.get("path") and not (current and current["type"] == "comparaison"):
        lab = data.get("labels") or {}
        chemin = [{"de": lab.get(p["from"], p["from"]), "lien": p["rel"], "vers": lab.get(p["to"], p["to"])} for p in data["path"]]
        try:  # the zones nearest each useful commodité close the path: secteur → organisme / commodité → zone
            from dalila.tools import zones_proches
            for x in data.get("commodites", []):
                chemin += [{"de": x["label"], "lien": "proche de", "vers": z["nom"], "zone_id": z["zone_id"], "distance_km": z["distance_km"]}
                           for z in zones_proches(x["id"])]
        except Exception:  # no database: the path alone
            pass
        # each name the card shows, in the visitor's languages (the ontology's labels): keyed by the shown French name, so the steps keep their shape
        noms = {lab.get(cid, cid): n for cid, n in (data.get("noms") or {}).items() if isinstance(n, dict)}
        return {"type": "raisonnement", "secteur": data.get("label"), "chemin": chemin, "source": res.get("source"), "noms": noms}
    return current


AR_FAMILY = {"tn", "ar", "dz", "ly"}


def _same_language(reply: str, lang: str, script: str) -> bool:
    """The reply's language matches the question's, as the golden set measures it. Very short replies are not judged."""
    if len(reply.split()) < 6:
        return True
    got_lang, got_script = detect(reply)
    same_lang = got_lang == lang or (lang in AR_FAMILY and got_lang in AR_FAMILY)
    return same_lang and (got_script == script or {got_script, script} <= {"arabic", "mixed"} or script == "latin")


def _out(message, source, log_id, used, lang, script, action=None):
    return {"message": message, "source": source, "action": action, "log_id": log_id, "tool_calls": used, "lang_detected": lang, "script": script}
