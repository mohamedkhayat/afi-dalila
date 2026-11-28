"""`respond`: the agent function Product's endpoint calls.

With AFI_LLM_FAKE=1 and no injected client it returns a canned answer using every tag (the stub Product builds against).
Otherwise it runs the real loop; tests inject a scripted client and tools.
"""
from dalila.agent import loop
from dalila.agent.client import config, get_client
from dalila.agent.lang import detect

CANNED = ("Voici une zone et un lot [[ZONE:stub-zone]] [[LOT:stub-lot]]. "
          "Pour avancer : [[CHOIX:Acheter un lot|Un document|Une enchère]] "
          "Fiche : [[PDF:https://example.org/fiche.pdf|Fiche de service]]")


def respond(message: str, history: list[dict] | None = None, lang: str | None = None, contexte: dict | None = None,
            *, client=None, tools=None) -> dict:
    if client is None and config()["fake"]:
        lang_d, script = detect(message)
        return {"message": CANNED, "source": "stub", "action": None, "log_id": "stub-log-1", "tool_calls": [],
                "lang_detected": lang_d, "script": script}
    return loop.run(message, history, lang, contexte, client or get_client(), tools)
