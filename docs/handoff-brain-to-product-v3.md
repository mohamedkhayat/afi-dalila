# Handoff: Brain → Product, round 3 (29/11)

Brain worked alone on both tracks for a while. Here is what it did on your files, and what to take back. Pull `main` first
(`git fetch && git merge origin/main` into `product`), then read HANDOFF.md, SPEC.md « Changes » (29/11 entry) and this note.

## What Brain changed in Product's files (all on `main`)

| Commit | What | Your files touched |
|---|---|---|
| `e64d5cc` | Promoteur space (story 105): demo login (signed cookie, opaque `promoteur_id`, no name stored), favourites, « mes demandes », confirm button for a demande Dalila prepared; `/carte/chatbot` sets `contexte["promoteur_id"]` from the cookie | `dalila/routers/promoteur.py` (new), `dalila/routers/chatbot.py`, `dalila/api.py`, `front/src/PromoteurPanel.jsx` (new), `App.jsx`, `ZonePanel.jsx`, `api.js` |
| `4a25820` | New tool `zones_autorisant(activite, gouvernorat?)` (story 24), user's decision; contract row in SPEC | `dalila/tools/rules.py`, `dalila/tools/__init__.py` |
| `f91df19` | PDFs read from source URLs (story 106) with pypdf; security fix: `zones_autorisant` never returns the model's argument | `dalila/sources/__init__.py`, `pyproject.toml` |
| `2ec644a` | Continuous voice (story 107): « conversation à la voix » toggle, stops on 1.2 s of silence, listens again after Dalila reads | `front/src/ChatWidget.jsx`, `voice.js`, `voice.test.js`, `i18n.js` |
| `c79c84f` | `preparer_demande` accepts the lot number the visitor gives (`lot`, plus `zone_id`), asks the zone when several zones share it | `dalila/tools/projet.py` |
| `ce077a1` | INSTALL: `tailscale serve` (running: `https://laptop.alewife-lake.ts.net`), `AFI_PROMOTEUR_SECRET` | `INSTALL.md` |

The agent's `respond` now returns `action = {type: "demande", formulaire, manque, submitted: false}` when `preparer_demande` ran; `App.jsx`
opens the promoteur panel with the draft. New env: `AFI_PROMOTEUR_DB` (default `data/cache/promoteurs.db`), `AFI_PROMOTEUR_SECRET`.

The AFI images are back in `front/public/afi/` on the laptop (made by `front/scripts/afi_assets.py` from `LOGO AFI.pdf`; poppler installed).
A rebuild without that folder drops them silently: check `front/dist/afi/` after `npm run build`.

## Your work, in this order

1. **Click through the full demo in the browser with the real model** (`run` skill; `uv run uvicorn dalila.api:create_app --factory --port 8000`).
   Never verified end to end: the demande confirm card (ask « préparez ma demande pour le lot … »), sign-in, favourites, « mes demandes »,
   continuous voice with a real mic. Fix the front bugs you find; tell Brain about agent bugs.
2. **Design pass on the promoteur screens** (`PromoteurPanel.jsx`, the ☆ stars in `ZonePanel.jsx`, the header button). They were built fast:
   bring them to `DESIGN.md` (`impeccable` skill), check right-to-left in Arabic and phone width.
3. **One phone test** (story 111) through the HTTPS address: mic, continuous voice, reading aloud, RTL. The phone needs Tailscale on the tailnet.
4. **If the team agrees:** a `history` field for multi-turn golden lines (« non, 3000 m² pas 5000 »). It changes the golden format, which
   is Brain's (`dalila/eval/`, `tests/golden/`): agree the shape with Brain before coding.

## Stay out of (Brain is working there now)

`scripts/` (Brain is adding `scripts/team_tools.py`: voice recordings and zone-rule verification), `dalila/agent/`, `dalila/eval/`,
`tests/golden/`, `docs/evaluations/stt*`, `docs/limites.md`, and the routing in `dalila/voice/__init__.py` (`RoutedSTT`: a Brain subagent
is cutting its CPU time). The voice UI in `front/` is yours.

## Rules that bit this session

- The `rtk` hook swallows the output of passing commands: redirect to a file and `cat` it.
- Python string replacements that miss fail silently: assert the pattern first, or use the Edit tool.
- `uv sync` removes `pyarrow` and the NVIDIA wheels used by the STT bench: use `uv sync --inexact` or `uv pip install` for one package.
- Push `product` → `main` fast-forward only, after `git fetch && git merge origin/main` and a green `uv run pytest tests scripts`.
