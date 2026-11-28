"""Memory across conversations (story 92): a short anonymised summary of what a promoteur asked before, given to the model as context.

`promoteur_id` comes from the signed-in session on the server (Product sets `contexte["promoteur_id"]` after overwriting whatever the browser sent),
never from the request body. Turns are anonymised when they are logged, so nothing personal is stored or summarised here. No model call:
the summary is the promoteur's last questions, shortened, so it costs nothing and never waits on the GPU.
"""
from __future__ import annotations

MAX_TURNS = 5
MAX_CHARS = 140


def resume(promoteur_id: str | None) -> str:
    """The last questions of this promoteur's earlier conversations, or "" (no id, nothing yet, or any store problem)."""
    if not promoteur_id:
        return ""
    try:
        from dalila.learning import store
        rows = store.rows("SELECT text FROM turns WHERE promoteur=? ORDER BY ts DESC, log_id DESC LIMIT ?", (str(promoteur_id), MAX_TURNS))
    except Exception:  # memory must never break an answer
        return ""
    lines = [f"- {r['text'][:MAX_CHARS]}" for r in reversed(rows) if r["text"].strip()]
    return "Ce que ce promoteur a déjà demandé (résumé anonymisé de ses conversations précédentes):\n" + "\n".join(lines) if lines else ""
