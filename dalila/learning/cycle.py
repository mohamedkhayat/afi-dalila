"""The learning cycle: spot, propose, check (all automatic), publish or reject, undo. Never learns a figure."""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Callable

from rdflib import RDF, RDFS

from dalila.agent import lang as L
from dalila.agent.client import Client, Reply, Unavailable
from dalila.agent.guards import _ARABIC_DIGITS
from dalila.eval import golden
from dalila.learning import store
from dalila.ontology import graph
from dalila.ontology.build import AFI, build_graph, norm
from dalila.ontology.check import check as ontology_check

MIN_SUPPORT = 3
FIGURE = re.compile(r"(?<![\w])\d+(?:[.,]\d+)?(?![\w])|(?i:\b(?:dt|tnd|dinars?|euros?|m2|m²|ha|hectares?|jours?|mois|days?|months?)\b)|%")
KNOWN = set().union(L.TN_LAT, L.DZ_LAT, L.LY_LAT, L.FR, L.EN, L.DE, L.TR, L.TN_AR, L.DZ_AR, L.LY_AR)


@dataclass
class Candidate:
    kind: str                 # "synonym" | "connaissance"
    concept: str
    label: str                # the word or phrase learned (for a connaissance: its trigger phrase)
    lang: str = "aeb-Latn"
    text: str = ""            # connaissance only
    source: str = ""
    why: str = ""


def min_support() -> int:
    """The Réglages page's value (1–10), the constant otherwise."""
    try:
        from dalila import settings
        return settings.number("learn_min_support") if settings.get("learn_min_support") is not None else MIN_SUPPORT
    except Exception:
        return MIN_SUPPORT


def _sessions_with(label: str) -> set[str]:
    key = f" {norm(label)} "
    return {t["session"] for t in store.rows("SELECT session, text FROM turns WHERE session != ''") if key in f" {norm(t['text'])} "}


def support(c: Candidate) -> int:
    """Distinct sessions that used the wording, counted from the log itself: a proposer cannot inflate it."""
    return len(_sessions_with(c.label))


def evaluate(c: Candidate, sources=(), regression: Callable[[list], float] | None = None, manual: bool = False) -> dict:
    """Run the automatic checks in order. {'ok', 'passed': [...], 'failed': name|None, 'detail', 'support', 'engine'}"""
    regression = regression or (lambda extra: golden.score(extra)["all"])
    n = support(c)
    passed: list[str] = []
    res = {"ok": False, "passed": passed, "failed": None, "detail": "", "support": n, "engine": None}

    def fail(name, detail):
        res.update(failed=name, detail=detail)
        return res

    need = min_support()
    if n < need and not manual:  # a person's addition needs no support, every other check stays
        return fail("support", f"{n} session(s) distincte(s), {need} requises")
    passed.append("support")

    g, _ = graph()
    known_concept = (AFI[c.concept], RDF.type, None) in g
    url_ok = c.source.startswith(("https://", "http://")) and c.source in set(sources)
    # a person of the AFI vouches for it: accepted for a manual addition only (never for what Dalila learns alone), signed with their name
    expert_ok = manual and c.source.startswith("expert:") and len(c.source.removeprefix("expert:").strip()) >= 2
    if not (url_ok or expert_ok or (c.kind == "synonym" and c.source == f"ontologie:{c.concept}" and known_concept)):
        return fail("source", "aucune source vérifiable (ontologie, source configurée, ou expert de l'AFI pour un ajout manuel)")
    passed.append("source")

    body = (c.label + " " + (c.text or "")).translate(_ARABIC_DIGITS)
    if FIGURE.search(body):
        return fail("no_figure", "contient un chiffre (prix, surface, délai…)")
    passed.append("no_figure")

    if not known_concept:
        return fail("ontology", f"concept inconnu: {c.concept}")
    before = store.extra_labels()
    after = before + [(c.concept, c.label, c.lang)] if c.kind == "synonym" else before
    _, idx = graph(before)
    owners = idx.get(norm(c.label), set()) - {c.concept}
    if c.kind == "synonym" and owners:
        return fail("ontology", f"« {c.label} » désigne déjà {', '.join(sorted(owners))}")
    extra: dict[str, list] = defaultdict(list)
    for cid, label, lg in after:
        extra[cid].append((label, lg))
    verdict = ontology_check(build_graph(extra))
    res["engine"] = verdict["engine"]
    if not verdict["consistent"]:
        return fail("ontology", "; ".join(verdict["issues"])[:300])
    passed.append("ontology")

    score_before = regression(before)
    if regression(after) < score_before:
        return fail("regression", "le score du jeu de test baisse")
    passed.append("regression")
    res["ok"] = True
    return res


def submit(c: Candidate, sources=(), regression=None, by: str | None = None) -> dict:
    """Check a candidate and journal it: published as a new version, or rejected with the check that failed.

    `by` names the person for a manual addition: it skips the three-session support rule only.
    """
    r = evaluate(c, sources, regression, manual=by is not None)
    base = (c.kind, c.concept, c.label, c.lang, c.text, c.why, r["support"], c.source, store.now())
    if r["ok"]:
        cur = store.run("INSERT INTO additions(kind,concept,label,lang,text,why,support,source,ts,checks,engine,par) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                        base + (json.dumps(r["passed"]), r["engine"], by))
        return {"status": "publiée", "version": cur.lastrowid, **r}
    store.run("INSERT INTO rejected(kind,concept,label,lang,text,why,support,source,ts,failed_check,detail) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
              base + (r["failed"], r["detail"]))
    return {"status": "rejetée", **r}


# ---- spot and propose ------------------------------------------------------------------------------------------------------------------

def spot_terms(min_turns: int = 2) -> list[tuple[str, list[dict]]]:
    """Words that recur in questions Dalila did not understand and that the ontology does not know."""
    _, idx = graph(store.extra_labels())
    known_words = {w for label in idx for w in label.split()}
    by_term: dict[str, list[dict]] = defaultdict(list)
    for t in store.rows("SELECT * FROM turns WHERE understood=0 OR (rating<0)"):
        for w in dict.fromkeys(norm(t["text"]).split()):
            if len(w) >= 3 and not w.isdigit() and w not in KNOWN and w not in known_words and not w.startswith("["):
                by_term[w].append(t)
    return [(w, ts) for w, ts in by_term.items() if len(ts) >= min_turns]


def model_proposer(client: Client) -> Callable[[str, list[dict]], Candidate | None]:
    g, _ = graph()
    concepts = "\n".join(f"{str(s).removeprefix(str(AFI))}: {o}" for s, o in g.subject_objects(RDFS.label) if o.language == "fr")

    def propose(term: str, turns: list[dict]) -> Candidate | None:
        ex = "\n".join(f"- {t['text']}" for t in turns[:5])
        r = client.chat([{"role": "system", "content": "Tu relies un mot inconnu à un concept de l'ontologie de l'AFI. Réponds seulement par du JSON: "
                          '{"concept": "<id>"} ou {"concept": null} si tu n\'es pas sûr. Jamais de chiffre.'},
                         {"role": "user", "content": f"Mot: {term}\nExemples de questions (anonymisées):\n{ex}\n\nConcepts:\n{concepts}"}])
        if isinstance(r, Unavailable) or not isinstance(r, Reply):
            return None
        m = re.search(r"\{.*\}", r.content, re.S)
        try:
            cid = json.loads(m.group(0)).get("concept") if m else None
        except ValueError:
            return None
        if not cid or (AFI[cid], RDF.type, None) not in g:
            return None
        lang_tag = {"arabizi": "aeb-Latn", "arabic": "aeb"}.get(Counter(t["script"] for t in turns).most_common(1)[0][0], "fr")
        return Candidate("synonym", cid, term, lang_tag, source=f"ontologie:{cid}", why=f"mot récurrent non compris ({len(turns)} questions)")
    return propose


def ontology_proposer(min_ratio: float = 0.84, min_share: float = 0.6) -> Callable[[str, list[dict]], Candidate | None]:
    """Propose a concept for an unknown word from the ontology alone, no model and no GPU:
    1. spelling: the word is a close variant of a label the ontology knows (« huilrie » ↔ « huilerie », « 9at3a » ↔ « 9ataa »);
    2. context: in the questions where it appears, the words Dalila does understand point, most of the time, to one concept.
    Unsure (two concepts close, or too little context): no proposal. The automatic checks still decide; nothing is published here."""
    from difflib import SequenceMatcher

    from dalila.ontology import find_concepts
    _, idx = graph(store.extra_labels())
    labels = [(lab, cs) for lab, cs in idx.items() if lab and len(lab) >= 3]

    def by_spelling(term: str) -> str | None:
        scored = sorted(((SequenceMatcher(None, term, lab).ratio(), cs) for lab, cs in labels if abs(len(lab) - len(term)) <= 3), key=lambda x: -x[0])
        if not scored or scored[0][0] < min_ratio or len(scored[0][1]) != 1:
            return None
        best = next(iter(scored[0][1]))
        rival = next((r for r, cs in scored[1:] if best not in cs), 0)
        return best if scored[0][0] - rival >= 0.05 else None

    def by_context(turns: list[dict]) -> str | None:
        votes: Counter = Counter()
        for t in turns:
            for c in set(find_concepts(t["text"], store.extra_labels())):
                votes[c] += 1
        if not votes:
            return None
        (best, n), = votes.most_common(1)
        return best if n >= 2 and n / len(turns) >= min_share else None

    def propose(term: str, turns: list[dict]) -> Candidate | None:
        cid, how = by_spelling(norm(term)), "orthographe proche d'un libellé connu"
        if not cid:
            cid, how = by_context(turns), "contexte des questions où il apparaît"
        if not cid:
            return None
        lang_tag = {"arabizi": "aeb-Latn", "arabic": "aeb"}.get(Counter(t["script"] for t in turns).most_common(1)[0][0], "fr")
        return Candidate("synonym", cid, term, lang_tag, source=f"ontologie:{cid}", why=f"mot récurrent non compris ({len(turns)} questions), {how}")
    return propose


def combined_proposer(model: Callable[[str, list[dict]], Candidate | None] | None = None):
    """The ontology first (no GPU); the model only for the words the ontology cannot place, and only when it is given."""
    onto = ontology_proposer()

    def propose(term, turns):
        return onto(term, turns) or (model(term, turns) if model else None)
    return propose


def run_cycle(propose: Callable[[str, list[dict]], Candidate | None], sources=(), regression=None) -> dict:
    done = {(r["label"], r["concept"]) for r in store.rows("SELECT label, concept FROM rejected")} | {(a["label"], a["concept"]) for a in store.active()}
    out = {"published": 0, "rejected": 0, "skipped": 0}
    for term, turns in spot_terms():
        c = propose(term, turns)
        if c is None or (c.label, c.concept) in done:
            out["skipped"] += 1
            continue
        out["published" if submit(c, sources, regression)["status"] == "publiée" else "rejected"] += 1
    return out


def active_version() -> int:
    act = store.active()
    return act[-1]["version"] if act else 0


def undo(version: int) -> dict:
    store.run("UPDATE additions SET status='undone' WHERE version=?", (version,))
    return {"undone": version, "active_version": active_version()}


def set_active(version: int, active: bool, par: str | None = None, why: str | None = None) -> dict:
    """Switch one addition on or off without deleting it; the journal says who and why."""
    store.run("UPDATE additions SET status=? WHERE version=?", ("active" if active else "undone", version))
    store.note("set_active", version, active, par, why)
    return {"active_version": active_version()}


def restore(version: int, par: str | None = None, why: str | None = None) -> dict:
    """Switch off everything published after `version`; the journal says who and why."""
    store.run("UPDATE additions SET status='undone' WHERE version>? AND status='active'", (version,))
    store.note("restore", version, None, par, why)
    return {"active_version": active_version()}


