"""Routes of the agent de l'AFI page: learning journal and undo, rejected candidates, needs analysis, badly understood
questions, and the list of sources Dalila reads. Every route needs `AFI_AGENT_TOKEN` in `X-Agent-Token`; with no token
configured the routes are closed, unless `AFI_AGENT_INSECURE_DEV=1` (local work only). Supervision is never open by accident."""
from __future__ import annotations

import os
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from .. import sources, tools
from .chatbot import _answers_db


def guard(x_agent_token: str | None = Header(default=None)) -> None:
    expected = os.environ.get("AFI_AGENT_TOKEN")
    if not expected:
        if os.environ.get("AFI_AGENT_INSECURE_DEV") == "1":
            return
        raise HTTPException(401, "accès fermé : aucun jeton de l'agent de l'AFI n'est configuré")
    if not secrets.compare_digest(x_agent_token or "", expected):
        raise HTTPException(401, "jeton de l'agent de l'AFI requis")


router = APIRouter(prefix="/agent", dependencies=[Depends(guard)])
afi = APIRouter(prefix="/agent-afi", dependencies=[Depends(guard)])  # SPEC v2 contract paths


class SourceIn(BaseModel):
    url: str
    nom: str | None = None
    site: bool = False          # the whole site under this address, read politely (robots.txt, sitemap, a pause between pages)
    max_pages: int | None = None


@router.get("/journal")
def journal(request: Request):
    return request.app.state.learning.journal()


@router.post("/undo/{version}")
def undo(version: int, request: Request):
    return request.app.state.learning.undo(version)


@router.get("/candidates")
def candidates(request: Request):
    return request.app.state.learning.candidates()


@router.get("/needs")
def needs(request: Request):
    return request.app.state.learning.needs()


@router.get("/misunderstood")
def misunderstood(request: Request):
    return request.app.state.learning.misunderstood()


@router.get("/sources")
def list_sources():
    return sources.list_sources(tools.conn())


@router.post("/sources", status_code=201)
def add_source(body: SourceIn):
    """Add a page or a whole site; it is read at once in the background (a site politely, page after page), and its state shows in
    the list as soon as the read ends."""
    import threading
    try:
        r = sources.add_source(tools.conn(), body.url.strip(), body.nom, site=body.site, max_pages=body.max_pages)
    except ValueError as e:
        raise HTTPException(422, str(e))
    if os.environ.get("AFI_SOURCES_READ_ON_ADD", "1") == "1":
        threading.Thread(target=lambda: sources.refresh(tools.conn(), only_url=r["url"]), name="source", daemon=True).start()
    return r


@router.delete("/sources")
def remove_source(url: str):
    if not sources.remove_source(tools.conn(), url):
        raise HTTPException(404, "source inconnue")
    return {"retiree": url}


@router.post("/sources/relire")
async def reread():
    return await run_in_threadpool(sources.refresh, tools.conn())


@router.get("/sources/journal")
def sources_journal():
    return sources.journal(tools.conn())


@afi.get("/sources/status")
def sources_status():
    """Per configured URL: last read, ok or failure (with the reason), whether text is kept as the fallback (BF15)."""
    return sources.status(tools.conn())


@afi.post("/sources/relire")
async def sources_reread():
    return await run_in_threadpool(sources.refresh, tools.conn())


# ---- knowledge screen (story 102) and needs screen (story 103), over the Brain's functions ---------------------------

class Ajout(BaseModel):
    kind: str  # synonym | concept | connaissance
    concept: str
    label: str
    text: str | None = None
    source: str
    par: str  # who adds it: the journal says it


class Actif(BaseModel):
    active: bool


@afi.get("/connaissances")
def connaissances(request: Request):
    return request.app.state.learning.knowledge()


@afi.post("/connaissances")
def ajouter(body: Ajout, request: Request):
    if not body.par.strip() or not body.source.strip() or not body.label.strip():
        raise HTTPException(422, "qui ajoute, la source et le libellé sont obligatoires")
    # a synonym has no text: the Brain's checks concatenate it, so it goes as "" rather than None. The configured partner sources are
    # what « une source vérifiable » means: they are passed to the checks (before, none were, so a URL source could only fail).
    import inspect
    add = request.app.state.learning.add_manual
    extra = {"sources": _source_urls()} if "sources" in inspect.signature(add).parameters else {}
    return add(body.kind, body.concept, body.label, body.text or "", _source(body), body.par.strip(), **extra)


def _source_urls() -> list[str]:
    return [s["url"] for s in sources.list_sources(tools.conn())]


def _source(body) -> str:
    """« ontologie » for a synonym means the concept's own entry in the ontology."""
    src = body.source.strip()
    if src.lower() in ("ontologie", "ontology"):
        return f"ontologie:{body.concept}"
    if src.lower() in ("expert", "expertise"):  # the person adding it vouches for it: the source is their name
        return f"expert:{body.par.strip()}"
    return src


@afi.post("/connaissances/{id}/actif")
def activer(id: int, body: Actif, request: Request):
    return request.app.state.learning.set_active(id, body.active)


@afi.post("/versions/{version}/restaurer")
def restaurer(version: int, request: Request):
    return request.app.state.learning.restore(version)


@afi.get("/analyses")
def analyses(request: Request, intention: str | None = None, stade: str | None = None, sentiment: str | None = None, profil: str | None = None):
    want = {k: v for k, v in (("intention", intention), ("stade", stade), ("sentiment", sentiment), ("profil", profil)) if v}
    return [a for a in request.app.state.learning.analyses() if all((a.get(k) or "") == v for k, v in want.items())]


def _job(app) -> dict:
    if not hasattr(app.state, "analyse_job"):
        app.state.analyse_job = {"en_cours": False, "faites": 0, "total": 0, "non_lues": 0, "busy": None, "erreur": None}
    return app.state.analyse_job


@afi.post("/analyses/lancer")
def lancer_analyses(request: Request) -> dict:
    """Start the analysis of the conversations not analysed yet, in the background, one at a time (the Brain's `analyse_pending` checks
    the GPU before each one), and return at once; `GET /agent-afi/analyses/etat` follows it. A second click while it runs changes nothing."""
    import threading

    learning = request.app.state.learning
    job = _job(request.app)
    if job["en_cours"]:
        return dict(job)
    try:
        todo = sum(1 for a in learning.analyses() if not any(a.get(k) for k in ("profil", "intention", "stade", "sentiment", "besoin")))
    except Exception:
        todo = 0
    job.update(en_cours=todo > 0, faites=0, total=todo, non_lues=0, busy=None, erreur=None)

    def run():
        try:
            while job["faites"] < job["total"]:
                r = learning.analyse_pending(limit=1) or {}
                if r.get("busy"):
                    job["busy"] = str(r["busy"])[:200]
                    break
                if not r.get("analysed"):  # the model could not read the next one: it stays pending, tried again next time
                    job["non_lues"] = job["total"] - job["faites"]
                    break
                job["faites"] += 1
        except Exception as e:  # never a trace for the agent de l'AFI: the reason, in a word
            job["erreur"] = type(e).__name__
        finally:
            job["en_cours"] = False

    if job["en_cours"]:
        threading.Thread(target=run, name="analyses", daemon=True).start()
    return dict(job)


@afi.get("/analyses/etat")
def etat_analyses(request: Request) -> dict:
    return dict(_job(request.app))



# ---- settings page (story 104, BNF10) -------------------------------------------------------------------------------

@afi.get("/reglages")
def reglages():
    from dalila import settings

    return {"valeurs": settings.effective(), "choix": {**settings.CHOICES, "langs_active": settings.LANGS},
            "nombres": {k: {"min": v[0], "max": v[1], "defaut": v[2], "libelle": v[3]} for k, v in settings.NUMBERS.items()},
            "note": "Le modèle principal et le juge sont lus par le client du modèle du Brain; la voix et les langues s'appliquent tout de suite."}


@afi.post("/reglages")
def changer_reglages(body: dict):
    from dalila import settings

    try:
        settings.validate(body)
    except ValueError as e:
        raise HTTPException(422, str(e))
    for k, v in body.items():
        settings.set(k, v)
    return {"valeurs": settings.effective()}


@afi.get("/conversations/{session}")
def conversation(session: str) -> dict:
    """One conversation, turn by turn: the visitor's question (anonymised, from the learning store), Dalila's answer (anonymised, kept by
    /carte/chatbot), the steps she took, whether she understood, and the visitor's rating and comment."""
    import json
    from contextlib import closing

    from dalila.learning import store

    from .chatbot import _answers_db
    turns = store.rows("SELECT log_id, ts, lang, script, text, understood, rating, commentaire FROM turns WHERE session = ? ORDER BY ts, rowid",
                       (session,))
    if not turns:
        raise HTTPException(404, "conversation introuvable")
    ids = [t["log_id"] for t in turns]
    with closing(_answers_db()) as con:
        ans = {r[0]: r for r in con.execute(f"SELECT log_id, texte, etapes, source FROM reponses WHERE log_id IN ({','.join('?' * len(ids))})", ids)}
    tours = []
    for t in turns:
        a = ans.get(t["log_id"])
        tours.append({"log_id": t["log_id"], "quand": t["ts"], "langue": t["lang"], "ecriture": t["script"], "question": t["text"],
                      "compris": bool(t["understood"]), "avis": t["rating"], "commentaire": t["commentaire"],
                      "reponse": a[1] if a else None, "etapes": json.loads(a[2]) if a and a[2] else [], "source": a[3] if a else None})
    return {"session": session, "tours": tours}


# ---- models: providers, API keys, switching (agent de l'AFI › Modèles) --------------------------------------------------

@afi.get("/modeles")
def modeles() -> dict:
    from dalila import providers
    return providers.overview()


@afi.post("/modeles/fournisseurs")
def fournisseur(body: dict) -> dict:
    from dalila import providers
    try:
        return providers.upsert(body)
    except ValueError as e:
        raise HTTPException(422, str(e))


@afi.delete("/modeles/fournisseurs/{pid}")
def retirer_fournisseur(pid: str) -> dict:
    from dalila import providers
    try:
        providers.delete(pid)
    except KeyError:
        raise HTTPException(404, "fournisseur inconnu")
    return providers.overview()


@afi.get("/modeles/fournisseurs/{pid}/liste")
async def liste_modeles(pid: str) -> dict:
    """The models the provider serves (GET /models): checks the address and the key without loading any model."""
    from dalila import providers
    try:
        return await run_in_threadpool(providers.list_models, pid)
    except KeyError:
        raise HTTPException(404, "fournisseur inconnu")


@afi.post("/modeles/activer")
def activer_modeles(body: dict) -> dict:
    from dalila import providers
    try:
        return providers.activate(str(body.get("provider") or providers.ENV_ID), body.get("models") or {})
    except KeyError:
        raise HTTPException(404, "fournisseur inconnu")
    except ValueError as e:
        raise HTTPException(422, str(e))


@afi.post("/modeles/essai")
async def essai(body: dict | None = None) -> dict:
    """One short question to the chosen model (« réponds OK »), with the time it took. On the team's GPU it is asked only when the GPU
    rules allow, as every other call: a test never takes the GPU from someone else."""
    import time

    from dalila import providers
    from dalila.agent.client import HttpClient, Reply, config
    from dalila.eval.run import gpu_free

    cfg = config()
    role = (body or {}).get("role") or "main"
    if role not in providers.ROLES:  # never look up another config key (the API key is one)
        raise HTTPException(422, "rôle inconnu")
    model = cfg.get(role) or cfg["main"]
    free, why = await run_in_threadpool(gpu_free, cfg)
    if not free:
        return {"ok": False, "model": model, "error": f"GPU occupé : {why}"}
    t0 = time.perf_counter()
    r = await run_in_threadpool(HttpClient(cfg).chat, [{"role": "user", "content": "Réponds seulement : OK"}], None, model)
    ms = round((time.perf_counter() - t0) * 1000)
    if isinstance(r, Reply):
        return {"ok": True, "model": model, "ms": ms, "reponse": (r.content or "")[:200]}
    return {"ok": False, "model": model, "ms": ms, "error": getattr(r, "reason", "indisponible")}


# ---- learning, under the agent de l'AFI's control ----------------------------------------------------------------------

def _learn_job(app) -> dict:
    if not hasattr(app.state, "learn_job"):
        app.state.learn_job = {"en_cours": False, "resultat": None, "busy": None, "erreur": None, "fini": None, "mode": None}
    return app.state.learn_job


@afi.post("/apprentissage/lancer")
def lancer_apprentissage(request: Request) -> dict:
    """Run the learning cycle now, in the background: recurring words Dalila did not understand → the model proposes the concept →
    the automatic checks → published (with undo) or rejected. Nothing ran it before: Dalila never learned on her own."""
    import threading

    job = _learn_job(request.app)
    if job["en_cours"]:
        return dict(job)
    job.update(en_cours=True, resultat=None, busy=None, erreur=None)
    urls = _source_urls()

    def run():
        try:
            from dalila.agent.client import get_client
            from dalila.eval.run import gpu_free
            from dalila.learning.cycle import combined_proposer, model_proposer, run_cycle
            # the ontology proposes without any GPU; the model helps only with the words it cannot place, and only if the GPU is free
            free, why = gpu_free()
            job["busy"] = None if free else str(why)[:200]
            job["mode"] = "ontologie + modèle" if free else "ontologie seule (GPU occupé)"
            job["resultat"] = run_cycle(combined_proposer(model_proposer(get_client()) if free else None), sources=urls)
        except Exception as e:
            job["erreur"] = type(e).__name__
        finally:
            from dalila.learning import store
            job.update(en_cours=False, fini=store.now())

    threading.Thread(target=run, name="apprentissage", daemon=True).start()
    return dict(job)


@afi.get("/apprentissage/etat")
def etat_apprentissage(request: Request) -> dict:
    return dict(_learn_job(request.app))


@afi.get("/apprentissage/a-traiter")
def a_apprendre() -> dict:
    """What Dalila could learn from: questions she did not understand or that visitors rated badly (with their comments), and the
    recurring unknown words the cycle would propose. Each opens the « apprendre » form, prefilled."""
    from dalila.learning import store
    from dalila.ontology.build import norm
    groups: dict[str, dict] = {}
    for t in store.rows("SELECT text, lang, script, understood, rating, commentaire, ts FROM turns WHERE understood=0 OR rating<0 ORDER BY ts DESC LIMIT 400"):
        k = norm(t["text"] or "")
        if not k:
            continue
        g = groups.setdefault(k, {"question": t["text"], "lang": t["lang"], "script": t["script"], "count": 0, "non_compris": 0, "mal_note": 0, "commentaires": [], "derniere": t["ts"]})
        g["count"] += 1
        g["non_compris"] += 0 if t["understood"] else 1
        g["mal_note"] += 1 if (t["rating"] or 0) < 0 else 0
        if t["commentaire"] and len(g["commentaires"]) < 3:
            g["commentaires"].append(t["commentaire"])
    try:
        from dalila.learning.cycle import spot_terms
        mots = [{"mot": w, "questions": len(ts)} for w, ts in spot_terms(min_turns=1)]
    except Exception:
        mots = []
    mots.sort(key=lambda m: -m["questions"])
    return {"questions": sorted(groups.values(), key=lambda g: (-g["count"], g["derniere"] or ""))[:60], "mots": mots[:40]}


@afi.post("/connaissances/tester")
def tester(body: Ajout) -> dict:
    """The automatic checks on an addition, without publishing it: what would pass, and which check would stop it and why."""
    from dalila.learning.cycle import Candidate, evaluate
    c = Candidate(kind=body.kind, concept=body.concept, label=body.label, text=body.text or "", source=_source(body), why="essai")
    r = evaluate(c, _source_urls(), manual=True)
    return {"ok": r["ok"], "passed": r["passed"], "failed": r["failed"], "detail": r["detail"], "support": r["support"]}


@afi.get("/concepts")
def concepts() -> list[dict]:
    """The ontology's concepts (id and French label), to pick from instead of typing an id."""
    from rdflib import RDFS

    from dalila.ontology import graph
    from dalila.ontology.build import AFI
    g, _ = graph()
    out = {}
    for s, o in g.subject_objects(RDFS.label):
        cid = str(s).removeprefix(str(AFI))
        if cid != str(s) and (o.language == "fr" or cid not in out):
            out[cid] = str(o)
    return sorted(({"id": k, "label": v} for k, v in out.items()), key=lambda c: c["label"].lower())


@afi.get("/activite")
def activite() -> dict:
    """Visitors' questions per day (understood or not, rated up or down) and per language, for the overview."""
    from dalila.learning import store
    days = store.rows("SELECT substr(ts,1,10) AS jour, COUNT(*) AS questions, SUM(CASE WHEN understood=0 THEN 1 ELSE 0 END) AS non_comprises, "
                      "SUM(CASE WHEN rating>0 THEN 1 ELSE 0 END) AS utiles, SUM(CASE WHEN rating<0 THEN 1 ELSE 0 END) AS pas_utiles "
                      "FROM turns GROUP BY jour ORDER BY jour DESC LIMIT 21")
    langs = store.rows("SELECT lang, COUNT(*) AS n FROM turns GROUP BY lang ORDER BY n DESC")
    tot = store.rows("SELECT COUNT(*) AS q, COUNT(DISTINCT session) AS s, SUM(CASE WHEN understood=0 THEN 1 ELSE 0 END) AS nc, "
                     "SUM(CASE WHEN rating>0 THEN 1 ELSE 0 END) AS up, SUM(CASE WHEN rating<0 THEN 1 ELSE 0 END) AS down FROM turns")[0]
    return {"jours": list(reversed(days)), "langues": langs, "total": {k: v or 0 for k, v in tot.items()}}


# ---- the AFI's contact (shown to visitors when Dalila cannot help) ------------------------------------------------------

CONTACT_KEYS = ("nom", "telephone", "email", "adresse", "url", "horaires")


@afi.get("/contact")
def lire_contact() -> dict:
    return {k: (tools.contact_afi()["data"]["contact"] or {}).get(k, "") for k in CONTACT_KEYS}


@afi.post("/contact")
def changer_contact(body: dict) -> dict:
    import json
    import re
    c = {k: str(body.get(k) or "").strip()[:200] for k in CONTACT_KEYS}
    if c["url"] and not re.match(r"^https?://\S+$", c["url"]):
        raise HTTPException(422, "le site doit commencer par http:// ou https://")
    if c["email"] and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", c["email"]):
        raise HTTPException(422, "adresse e-mail invalide")
    conn = tools.conn()
    conn.execute("INSERT OR REPLACE INTO config(cle, valeur) VALUES ('contact', ?)", (json.dumps({k: v for k, v in c.items() if v}, ensure_ascii=False),))
    conn.commit()
    return c


# ---- health and alerts (the overview's « État de Dalila ») ------------------------------------------------------------------

def _since(days: int) -> str:
    from datetime import datetime, timedelta, timezone
    return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")


@afi.get("/sante")
async def sante(request: Request) -> dict:
    """Every part Dalila needs, checked now, in words a non-specialist reads: the model (reachable, the chosen one served, the shared
    GPU), the data, the sources, the answers of the last 7 days (simplified mode, unavailable, not understood, rated « pas utile »).
    Each problem becomes an alert with what to do and where. Reads only: nothing is loaded on the GPU."""
    from contextlib import closing

    import httpx

    from dalila import providers, settings
    from dalila.agent.client import config
    from dalila.learning import store

    checks, alertes = [], []

    def add(cle, titre, etat, detail, action=None, onglet=None):
        checks.append({"cle": cle, "titre": titre, "etat": etat, "detail": detail})
        if etat != "ok":
            alertes.append({"cle": cle, "niveau": "critique" if etat == "panne" else "attention", "titre": titre, "detail": detail,
                            "action": action, "onglet": onglet})

    cfg = config()
    if cfg.get("fake"):
        add("modele", "Modèle", "ok", "mode démonstration : réponses préparées, aucun modèle appelé")
    else:
        lst = await run_in_threadpool(providers.list_models, cfg["provider"], 4.0)
        if not lst["ok"]:
            add("modele", "Modèle", "panne", f"le fournisseur « {providers.resolve()['nom']} » ne répond pas ({lst['error']}) : Dalila répond en mode simplifié",
                "Vérifier le fournisseur ou en choisir un autre", "modeles")
        elif lst["models"] and cfg["main"] not in lst["models"]:
            add("modele", "Modèle", "panne", f"le modèle « {cfg['main']} » n'existe plus chez ce fournisseur", "Choisir un modèle disponible", "modeles")
        else:
            gpu = ""
            if cfg.get("kind") == "llama-swap":
                try:
                    r = await run_in_threadpool(lambda: httpx.get(cfg["base_url"].removesuffix("/v1") + "/running", headers={"Authorization": f"Bearer {cfg['api_key']}"}, timeout=4))
                    names = sorted({m.get("model") for m in r.json().get("running", []) if isinstance(m, dict)} - {None})
                    other = [n for n in names if n not in (cfg["main"], cfg["judge"], cfg["main"] + "-no-think")]
                    gpu = f" · GPU : {', '.join(names) if names else 'libre'}"
                    if other:
                        add("gpu", "GPU partagé", "attention", f"occupé par {', '.join(other)} : Dalila attend son tour (réponses plus lentes ou simplifiées)")
                except Exception:
                    pass
            add("modele", "Modèle", "ok", f"« {cfg['main']} » chez {providers.resolve()['nom']} ({lst['ms']} ms){gpu}")
            if lst["models"] and cfg.get("judge") and cfg["judge"] not in lst["models"]:
                add("juge", "Modèle juge", "attention", f"« {cfg['judge']} » n'est pas servi par ce fournisseur : l'analyse des conversations et les vérifications de l'apprentissage ne peuvent pas tourner",
                    "Choisir un modèle juge disponible", "modeles")

    c = tools.conn()
    lots = c.execute("SELECT COUNT(*) n, SUM(statut='disponible') d FROM lots").fetchone()
    add("donnees", "Base de l'AFI", "ok" if lots["n"] else "panne", f"{lots['n']} lots, dont {lots['d'] or 0} disponibles" if lots["n"] else "aucun lot : la base n'est pas chargée",
        "Recharger la base (seed)")

    st = sources.status(c)
    ko = [s for s in st if s["etat"] == "échec"]
    if not st:
        add("sources", "Sources partenaires", "attention", "aucune source configurée : Dalila ne cite que la base de l'AFI", "Ajouter une source", "sources")
    elif ko:
        kept = all(s["texte_garde"] for s in ko)
        add("sources", "Sources partenaires", "attention", f"{len(ko)} sur {len(st)} n'ont pas pu être relues" + (" (Dalila cite leur dernier texte gardé)" if kept else ""),
            "Voir les sources en échec", "sources")
    else:
        add("sources", "Sources partenaires", "ok", f"{len(st)} source(s) lue(s)")

    since = _since(7)
    with closing(_answers_db()) as con:
        modes = dict(con.execute("SELECT source, COUNT(*) FROM reponses WHERE ts >= ? GROUP BY source", (since,)).fetchall())
    total = sum(modes.values())
    down, simple = modes.get("agent_indisponible", 0), modes.get("mode_degrade", 0)
    if total and (down + simple) / total > 0.1:
        add("reponses", "Réponses", "panne" if down / total > 0.25 else "attention",
            f"sur 7 jours : {down} réponse(s) « indisponible » et {simple} en mode simplifié, sur {total}", "Vérifier le modèle", "modeles")
    else:
        add("reponses", "Réponses", "ok", f"{total} réponse(s) sur 7 jours" + (f", dont {down + simple} dégradée(s)" if down + simple else ""))

    t = store.rows("SELECT COUNT(*) q, SUM(CASE WHEN understood=0 THEN 1 ELSE 0 END) nc, SUM(CASE WHEN rating>0 THEN 1 ELSE 0 END) up, "
                   "SUM(CASE WHEN rating<0 THEN 1 ELSE 0 END) down FROM turns WHERE ts >= ?", (since,))[0]
    q, nc, up, dn = t["q"] or 0, t["nc"] or 0, t["up"] or 0, t["down"] or 0
    if q >= 5 and 100 * nc / q > settings.number("seuil_non_compris"):
        add("compris", "Compréhension", "attention", f"{round(100 * nc / q)} % des questions de la semaine non comprises ({nc} sur {q})",
            "Lui apprendre les mots qui manquent", "apprendre")
    else:
        add("compris", "Compréhension", "ok", f"{q - nc} question(s) comprise(s) sur {q} cette semaine" if q else "aucune question cette semaine")
    if up + dn >= 5 and 100 * dn / (up + dn) > settings.number("seuil_pas_utile"):
        add("avis", "Avis des visiteurs", "attention", f"{round(100 * dn / (up + dn))} % d'avis « pas utile » cette semaine", "Lire les conversations mal notées", "apprendre")
    else:
        add("avis", "Avis des visiteurs", "ok", f"{up} utile(s), {dn} pas utile(s) cette semaine" if up + dn else "aucun avis cette semaine")

    order = {"critique": 0, "attention": 1}
    return {"etat": "panne" if any(a["niveau"] == "critique" for a in alertes) else "attention" if alertes else "ok",
            "verifie_le": store.now(), "checks": checks, "alertes": sorted(alertes, key=lambda a: order[a["niveau"]])}
