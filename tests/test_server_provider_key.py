"""The server's own provider: its key can be typed in the page (the case of a server started without AFI_LLM_API_KEY), and the
variables' key is never sent to another address."""
from dalila import providers


def test_server_key_can_be_set_from_the_page_and_forgotten(monkeypatch):
    monkeypatch.setenv("AFI_LLM_BASE_URL", "http://100.80.43.34:8080/v1")
    monkeypatch.delenv("AFI_LLM_API_KEY", raising=False)
    assert providers.resolve()["api_key"] == ""
    providers.upsert({"id": "env", "api_key": "sk-typed-in-page"})
    r = providers.resolve()
    assert (r["provider"], r["api_key"], r["base_url"]) == ("env", "sk-typed-in-page", "http://100.80.43.34:8080/v1")
    env = next(p for p in providers.overview()["providers"] if p["id"] == "env")
    assert env["changed"] and env["key_hint"] == "…page" and "api_key" not in env
    providers.delete("env")
    assert providers.resolve()["api_key"] == ""


def test_variables_key_never_follows_a_new_address(monkeypatch):
    monkeypatch.setenv("AFI_LLM_BASE_URL", "http://100.80.43.34:8080/v1")
    monkeypatch.setenv("AFI_LLM_API_KEY", "sk-from-variables")
    providers.upsert({"id": "env", "base_url": "http://10.0.0.9:8080/v1"})
    assert providers.resolve()["api_key"] == ""
    providers.upsert({"id": "env", "base_url": "http://100.80.43.34:8080/v1"})
    assert providers.resolve()["api_key"] == ""   # a key emptied by a move stays empty until typed again or forgotten
    providers.delete("env")
    assert providers.resolve()["api_key"] == "sk-from-variables"
