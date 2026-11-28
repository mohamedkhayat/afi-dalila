"""`respond`: the agent function Product's endpoint calls. H1 stub: canned answer using every tag."""
from dalila.agent.lang import detect


def respond(message: str, history: list[dict] | None = None, lang: str | None = None, contexte: dict | None = None) -> dict:
    lang_detected, script = detect(message)
    return {
        "message": ("Voici une zone et un lot [[ZONE:stub-zone]] [[LOT:stub-lot]]. "
                    "Pour avancer : [[CHOIX:Acheter un lot|Un document|Une enchère]] "
                    "Fiche : [[PDF:https://example.org/fiche.pdf|Fiche de service]]"),
        "source": "stub",
        "action": None,
        "log_id": "stub-log-1",
        "tool_calls": [],
        "lang_detected": lang_detected,
        "script": script,
    }
