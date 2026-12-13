"""Model providers and model switching (agent de l'AFI › Modèles).

A provider is an OpenAI-compatible endpoint: llama-swap (the team's GPU), vLLM, Ollama, OpenAI, OpenRouter… One provider is active;
each role (`main` answers visitors, `judge` analyses conversations and checks what Dalila learns) names a model of it. Nothing set:
the environment applies, as before (AFI_LLM_BASE_URL, AFI_LLM_API_KEY, AFI_LLM_MAIN, AFI_LLM_JUDGE).

API keys are secrets: kept in a file outside the repository (`AFI_PROVIDERS_FILE`, default ~/.afi/dalila-providers.json, owner-only
permissions), never written to git, and never sent back to the page whole: only whether one is set and its last four characters.
"""
from __future__ import annotations

import json
import os
import re
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

import httpx

APP = "dalila"
ROLES = {"main": "Modèle principal", "judge": "Modèle juge"}
KINDS = {"llama-swap": "llama-swap (GPU de l'équipe)", "openai": "Compatible OpenAI (vLLM, Ollama, OpenAI, OpenRouter…)"}
ENV_ID = "env"
MODEL = re.compile(r"[A-Za-z0-9._:/@+-]{1,96}")


def path() -> Path:
    return Path(os.environ.get("AFI_PROVIDERS_FILE") or Path.home() / ".afi" / f"{APP}-providers.json")


def load() -> dict:
    try:
        d = json.loads(path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    return {"providers": d.get("providers") or {}, "active": d.get("active"), "models": d.get("models") or {}, "env": d.get("env") or {}}


def save(d: dict) -> None:
    p = path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    tmp.replace(p)


def endpoint_allowed(url: str) -> bool:
    """http(s), a host, no credentials or query in the address (the key goes in its own field)."""
    u = urlsplit(url or "")
    return u.scheme in ("http", "https") and bool(u.hostname) and not (u.username or u.password or u.query or u.fragment)


def env_provider(d: dict | None = None) -> dict:
    """The server's own provider (AFI_LLM_BASE_URL, AFI_LLM_API_KEY), with what was changed from the page on top: its key and its
    address can be set here, without touching the server's variables. The variables' key is only ever sent to the variables' address."""
    o = (d or load())["env"]
    env_url = os.environ.get("AFI_LLM_BASE_URL", "http://100.80.43.34:8080/v1").rstrip("/")
    url = o.get("base_url") or env_url
    key = o["api_key"] if o.get("api_key") is not None else (os.environ.get("AFI_LLM_API_KEY", "") if url == env_url else "")
    return {"id": ENV_ID, "nom": "Serveur (réglage par défaut)", "kind": o.get("kind") or "llama-swap", "base_url": url, "api_key": key,
            "builtin": True, "changed": bool(o)}


def all_providers(d: dict | None = None) -> list[dict]:
    d = d or load()
    return [env_provider(d), *({**p, "id": k, "builtin": False} for k, p in d["providers"].items())]


def get(pid: str | None, d: dict | None = None) -> dict | None:
    return next((p for p in all_providers(d) if p["id"] == pid), None)


def public(p: dict, active: str | None) -> dict:
    key = p.get("api_key") or ""
    return {"id": p["id"], "nom": p["nom"], "kind": p.get("kind", "openai"), "base_url": p["base_url"], "builtin": p.get("builtin", False),
            "changed": p.get("changed", False), "has_key": bool(key), "key_hint": f"…{key[-4:]}" if len(key) >= 8 else ("…" if key else None), "active": p["id"] == (active or ENV_ID)}


def env_models() -> dict:
    return {"main": os.environ.get("AFI_LLM_MAIN", "gemma4-31b"), "judge": os.environ.get("AFI_LLM_JUDGE", "d1-3b")}


def legacy_models() -> dict:
    """The model names the older settings page stored (llm_main, llm_judge), kept until a model is chosen here."""
    try:
        from dalila import settings
        s = settings.all_settings()
        return {k: s[f"llm_{k}"] for k in ROLES if s.get(f"llm_{k}")}
    except Exception:
        return {}


def resolve() -> dict:
    """What the model client uses now: the active provider's address and key, and each role's model."""
    d = load()
    p = get(d["active"], d) or env_provider()
    models = {**env_models(), **legacy_models(), **{k: v for k, v in d["models"].items() if k in ROLES and v}}
    return {"provider": p["id"], "nom": p["nom"], "kind": p.get("kind", "openai"), "base_url": p["base_url"].rstrip("/"),
            "api_key": p.get("api_key") or "", **models}


def overview() -> dict:
    d = load()
    r = resolve()
    return {"providers": [public(p, d["active"]) for p in all_providers(d)], "active": d["active"] or ENV_ID,
            "models": {k: r[k] for k in ROLES}, "roles": ROLES, "kinds": KINDS, "file": str(path())}


def upsert(body: dict) -> dict:
    d = load()
    pid = body.get("id") or uuid.uuid4().hex[:8]
    if pid == ENV_ID:
        return _upsert_env(d, body)
    cur = d["providers"].get(pid, {})
    nom = (body.get("nom") or cur.get("nom") or "").strip()
    url = (body.get("base_url") or cur.get("base_url") or "").strip().rstrip("/")
    kind = body.get("kind") or cur.get("kind") or "openai"
    if not nom or len(nom) > 60:
        raise ValueError("un nom de 60 caractères au plus")
    if kind not in KINDS:
        raise ValueError("type de fournisseur inconnu")
    if not endpoint_allowed(url):
        raise ValueError("adresse http(s) attendue, sans identifiants ni paramètres (la clé a son propre champ)")
    key = cur.get("api_key", "")
    if cur and url != cur.get("base_url"):  # a new address never inherits the old key: it would be sent to whoever answers there
        key = ""
    if body.get("api_key") is not None:   # absent: keep (same address only); "" : remove; text: replace
        key = str(body["api_key"]).strip()
    d["providers"][pid] = {"nom": nom, "kind": kind, "base_url": url, "api_key": key}
    save(d)
    return {"id": pid}


def _upsert_env(d: dict, body: dict) -> dict:
    cur = env_provider(d)
    url = (body.get("base_url") or cur["base_url"]).strip().rstrip("/")
    kind = body.get("kind") or cur["kind"]
    if kind not in KINDS:
        raise ValueError("type de fournisseur inconnu")
    if not endpoint_allowed(url):
        raise ValueError("adresse refusée (http ou https, sans identifiants ni paramètres)")
    o = dict(d["env"])
    if url != cur["base_url"]:  # a new address never inherits the old key
        o["api_key"] = ""
    o.update(base_url=url, kind=kind)
    if body.get("api_key") is not None:
        o["api_key"] = str(body["api_key"]).strip()
    d["env"] = o
    save(d)
    return {"id": ENV_ID}


def delete(pid: str) -> None:
    """Remove a provider; for the server's own one, forget what the page changed and go back to the server's variables."""
    d = load()
    if pid == ENV_ID:
        d["env"] = {}
        save(d)
        return
    if pid not in d["providers"]:
        raise KeyError(pid)
    del d["providers"][pid]
    if d["active"] == pid:
        d["active"], d["models"] = None, {}
    save(d)


def activate(pid: str, models: dict | None = None) -> dict:
    """Switch the provider and/or the models; the next answer uses them (nothing to restart)."""
    d = load()
    if get(pid, d) is None:
        raise KeyError(pid)
    if pid != (d["active"] or ENV_ID):
        d["models"] = {}
    d["active"] = None if pid == ENV_ID else pid
    for role, name in (models or {}).items():
        if role not in ROLES:
            raise ValueError(f"rôle inconnu : {role}")
        if name and not MODEL.fullmatch(str(name)):
            raise ValueError(f"{ROLES[role]} : un nom de modèle")
        d["models"][role] = name or None
    save(d)
    return overview()


def list_models(pid: str, timeout: float = 8.0) -> dict:
    """Ask the provider which models it serves (GET /models): a check of the address and the key that loads no model."""
    p = get(pid)
    if p is None:
        raise KeyError(pid)
    t0 = time.perf_counter()
    try:
        r = httpx.get(f"{p['base_url'].rstrip('/')}/models", headers={"Authorization": f"Bearer {p['api_key']}"} if p.get("api_key") else {},
                      timeout=timeout, follow_redirects=False, trust_env=False)
        ms = round((time.perf_counter() - t0) * 1000)
        if r.status_code in (401, 403):
            return {"ok": False, "ms": ms, "error": "clé refusée par le fournisseur", "models": []}
        r.raise_for_status()
        body = r.json()
        items = body.get("data", body) if isinstance(body, dict) else body
        names = sorted({(m.get("id") or m.get("name")) if isinstance(m, dict) else str(m) for m in items or []} - {None, ""})
        return {"ok": True, "ms": ms, "models": names, "error": None}
    except httpx.TimeoutException:
        return {"ok": False, "ms": None, "error": "délai dépassé", "models": []}
    except (httpx.HTTPError, ValueError, TypeError, AttributeError) as e:
        return {"ok": False, "ms": None, "error": f"injoignable ({type(e).__name__})", "models": []}


def unserved(timeout: float = 5.0) -> list[dict] | None:
    """The roles whose model the active provider does not serve (one GET /models, nothing loaded on the GPU). None when the list
    cannot be read: the model check reports that, not this one."""
    r = resolve()
    listed = list_models(r["provider"], timeout=timeout)
    if not listed["ok"]:
        return None
    return [{"role": k, "label": ROLES[k], "model": r[k]} for k in ROLES if r.get(k) and r[k] not in listed["models"]]
