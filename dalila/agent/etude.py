"""The one analysis paragraph of the project study (story 100). The tools' facts go in, at most a short paragraph comes out, figure-guarded."""
from __future__ import annotations

import json

from dalila.agent import guards
from dalila.agent.client import Reply, get_client

PROMPT = ("Tu es Dalila, l'assistante de l'AFI. Rédige UN seul paragraphe d'analyse (4 phrases au plus) de ce projet d'investissement, en français, à partir "
          "des seuls faits fournis: organismes, zones et lots proposés, règles des cahiers des charges, démarche d'acquisition. Tout chiffre doit être "
          "recopié des faits; n'en écris aucun autre, ne calcule rien, ne donne aucun prix net d'aide. Pas de titre, pas de liste.")


def analyse(faits: dict, resultats: dict, client=None) -> str:
    """"" when the model is unavailable, silent, or wrote a figure no tool returned: the PDF then has no analysis, never a wrong one."""
    client = client or get_client()
    r = client.chat([{"role": "system", "content": PROMPT},
                     {"role": "user", "content": json.dumps({"projet": faits, "faits": resultats}, ensure_ascii=False, default=str)}])
    if not isinstance(r, Reply) or not r.content.strip():
        return ""
    text = r.content.strip()
    return "" if guards.bad_figures(text, [resultats, faits], []) else text
