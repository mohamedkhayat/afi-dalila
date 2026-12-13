"""Model client: OpenAI-compatible chat over llama-swap. Names and endpoint from env only.

No model, no crash: every failure comes back as an `Unavailable` result, never an exception.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Callable, Protocol

import httpx


@dataclass
class Reply:
    content: str = ""
    tool_calls: list[dict] = field(default_factory=list)  # [{"id", "name", "arguments": dict}]


@dataclass
class Unavailable:
    """Typed « agent indisponible » result."""
    reason: str


class Client(Protocol):
    def chat(self, messages: list[dict], tools: list[dict] | None = None, model: str | None = None) -> Reply | Unavailable: ...


def _load_dotenv(path: str = ".env") -> None:
    """Read KEY=VALUE lines from a gitignored .env into the environment, never overriding what the shell already set."""
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                k, sep, v = line.strip().partition("=")
                if sep and not k.startswith("#"):
                    os.environ.setdefault(k.strip(), v.strip())
    except OSError:
        pass


_load_dotenv()


def _setting(key: str, env: str, default: str) -> str:
    """The settings page first (BNF10), then the environment, then the default. A broken settings store never stops the agent."""
    try:
        from dalila import settings
        v = settings.get(key)
        if v:
            return str(v)
    except Exception:
        pass
    return os.environ.get(env, default)


def config() -> dict:
    """The provider and models chosen on the agent de l'AFI's « Modèles » page, else the settings page, else the environment."""
    try:
        from dalila import providers
        r = providers.resolve()
        chosen = {"base_url": r["base_url"], "api_key": r["api_key"], "main": r["main"], "judge": r["judge"], "provider": r["provider"], "kind": r["kind"]}
    except Exception:  # a broken providers file never stops the agent
        chosen = {"base_url": os.environ.get("AFI_LLM_BASE_URL", "http://100.80.43.34:8080/v1"), "api_key": os.environ.get("AFI_LLM_API_KEY", ""),
                  "main": _setting("llm_main", "AFI_LLM_MAIN", "gemma4-31b"), "judge": _setting("llm_judge", "AFI_LLM_JUDGE", "d1-3b"), "provider": "env", "kind": "llama-swap"}
    return {
        **chosen,
        "fake": os.environ.get("AFI_LLM_FAKE") == "1",
        "timeout": float(os.environ.get("AFI_LLM_TIMEOUT", "35")),
    }


class HttpClient:
    def __init__(self, cfg: dict | None = None):
        self.cfg = cfg or config()

    def chat(self, messages, tools=None, model=None):
        c = self.cfg
        if not c["api_key"]:
            return Unavailable("no API key")
        body = {"model": model or c["main"], "messages": messages}
        if tools:
            body["tools"] = tools
        try:
            r = httpx.post(f"{c['base_url']}/chat/completions", json=body, timeout=c["timeout"],
                           headers={"Authorization": f"Bearer {c['api_key']}"})
            r.raise_for_status()
            m = r.json()["choices"][0]["message"]
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as e:
            return Unavailable(f"{type(e).__name__}")
        import json
        calls = []
        for tc in m.get("tool_calls") or []:
            try:
                args = json.loads(tc["function"].get("arguments") or "{}")
            except ValueError:
                args = {}
            calls.append({"id": tc.get("id", ""), "name": tc["function"]["name"], "arguments": args})
        return Reply(m.get("content") or "", calls)


class FakeClient:
    """Scripted client for tests and for the Product track: each step is a Reply, or a callable(messages) -> Reply."""

    def __init__(self, script: list[Reply | Unavailable | Callable] | None = None):
        self.script = list(script or [])
        self.calls: list[list[dict]] = []

    def chat(self, messages, tools=None, model=None):
        self.calls.append(messages)
        if not self.script:
            return Reply("Je n'ai pas d'autre réponse prévue.")
        step = self.script.pop(0)
        return step(messages) if callable(step) else step


def get_client() -> Client:
    return FakeClient() if config()["fake"] else HttpClient()
