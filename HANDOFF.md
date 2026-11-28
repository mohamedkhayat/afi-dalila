# Handoff: Dalila, the AFI investor agent

You are one of two coding agents building this app during a 24-hour hackathon (ESPRIT, 28–29/11/2026, AFI Project 1, the headline project). The other agent works on the same repo at the same time, on its own branch and its own files. The team's other two people build Project 2 (the procurement assistant, repo `afi-marches`); both projects share one GPU and one joint pitch.

**What wins points:** the jury grid (`Guide d'évaluation_AgenticHack.xlsx`, in the Project 2 repo root, untracked). The jury types or speaks its questions live. SPEC.md maps the grid to the demo path. When a feature and a grid line compete for time, the grid line wins.

**The spec is living.** Pull `main` and read SPEC.md « Changes » before each checkpoint and whenever your human says the spec moved. If code, tests and spec disagree, ask your human; don't pick one yourself.

**Your track:** ask your human whether you are **Brain** or **Product** before writing code.

## Read first, in this order

1. `SPEC.md`: « The two tracks », your track's user stories, « The contract between the tracks », then the decisions and tests for your modules.
2. `CONTEXT.md`: the domain glossary. Use its terms in code, UI and commits (zone, sous-zone, lot, activité, secteur, voisinage, fiche de service, version de connaissance…).
3. `docs/adr/`: 0001 (standalone service, React front), 0002 (one distilled 12B for both projects).
4. `README.md`: how to get the sensitive files.

## Files each track owns

Write only your own files. Python package `dalila/`, managed with uv (Python 3.12+); React front in `front/`.

| Brain | Product |
|---|---|
| `dalila/agent/` (model client, loop, prompts, language and script detection, tag and figure guards, `respond`) | `dalila/seed.py`, `dalila/db.py` (dump → local SQLite, holders never imported) |
| `dalila/ontology/` (build script, Turtle, SPARQL, reasoner check, `pourquoi`) | `dalila/tools/` (every tool except `pourquoi`; the services tree and fiches) |
| `dalila/learning/` (candidates, anonymisation, checks, versions, journal, undo, `needs`, `misunderstood`) | `dalila/api.py` and its routers (`/carte/chatbot`, voice, agent de l'AFI routes) |
| `dalila/eval/`, `tests/golden/` | `dalila/sources/`, `dalila/voice/` |
| `scripts/` (cahiers des charges, secteurs), `distill/` | `front/` (map, widget, agent de l'AFI page), `DESIGN.md` |
| zone-rules data in `data/afi/` (gitignored) | `data/services_tree.json`, the fiche-split script |

Shared, one-line additions only: `pyproject.toml` (a dependency), `tests/conftest.py` (a fixture), `.gitignore` (a path).

## Stubs by H1

Every function the other track calls exists and returns canned data with the exact shape in SPEC.md:

- **Brain:** `dalila.agent.respond(message, history, lang, contexte) -> {message, source, action, log_id, tool_calls, lang_detected, script}` (a canned answer using every tag); `dalila.learning.journal / undo / candidates / needs / misunderstood`; `dalila.ontology.pourquoi`.
- **Product:** every tool in `dalila.tools` with canned `{data, source}`; the fixture database (invented zones and lots with the dump's shapes) the tests and the fake client run on.

Each stub gets a contract test that keeps passing when the real code replaces it.

## Setup on a new machine

**The human does these first:**

1. Get collaborator access to `mohamedkhayat/afi-dalila` and clone it.
2. Join the team's Tailscale network.
3. Copy the sensitive files with scp from `mohamed-pc` (README, « Getting the sensitive files »): the `Chatbot Dalila/` folder (dump, cahiers des charges, charte graphique, logo, mascot) and `data/afi/` (zone rules, projects list).
4. **Brain only:** get the llama-swap API key by hand and `export AFI_LLM_API_KEY=…` in the shell the agent starts from. Never put it in a file in the repo. Product doesn't need it.
5. Tell your agent whether it is Brain or Product.

Then: `uv sync`; seed with `uv run python -m dalila.seed "Chatbot Dalila/Dalila use case 1/afi.sql"` (`dalila.db` is generated, never committed); run the tests with `uv run pytest`.

## Models (Brain owns the client; Product uses the fake client)

- **Endpoint:** llama-swap at `http://100.80.43.34:8080/v1` over Tailscale (host `mohamed-pc`).
- **Env:** `AFI_LLM_BASE_URL`, `AFI_LLM_API_KEY`, `AFI_LLM_MAIN` (`gemma4-31b`; `gemma4-31b-no-think` for extraction and vision), `AFI_LLM_JUDGE` (`d1-3b`, `POST /v1/systemone`), `AFI_LLM_FAKE=1` for the fake client. Model names live in config, never in code.
- **No model, no crash:** every call has a timeout and returns a typed « agent indisponible » result.
- **Speech** runs on CPU (faster-whisper, Piper); no GPU.

## GPU: shared with Project 2, borrowed, never taken

- **Never take it.** Do not load, unload, swap or stop models, edit the llama-swap config, kill or pause host processes, or start training or long jobs outside the windows in SPEC.md.
- **Check first.** Before any real model call (tests never make one), `GET http://100.80.43.34:8080/running` with `Authorization: Bearer $AFI_LLM_API_KEY`. Only `gemma4-31b` loaded (plus `d1-3b` once grouped): short calls are fine. Anything else, nothing loaded, or no answer: busy.
- **Busy: do something else** on the fake client. No polling, no retry loops.
- **Bulk work** (derja data generation, golden-set runs): one request at a time, paused when anyone needs the model.
- **Plan:** H1–H14 shared serving; H14–H15 traces; H15–H18 training the shared 12B; H18–H19 gate; H19–H24 the chosen model, nothing else on the GPU during the pitch.

## Team rules

- **Branches:** `brain`, `product`. Product merges into `main` at H4, H8, H14 and H18; pull `main` into your branch after each merge.
- **Keep the suite green** on your branch before every checkpoint.
- **Confidentiality:** the dump, the cahiers des charges and anything derived from them stay out of git. No lot holder (`LOT_PROMOTEUR`) or personal name in code, tests, fixtures, commits, prompts sent off-machine, traces, weights or screenshots. LOT_PROJET can hold a person's name: filter it.
- **Figures come from tools.** The model never writes a price, surface, fee or distance a tool didn't return in the same turn.
- **The cahier text is copied, never generated.** A zone rule is quoted as verbatim only once a person has checked it (`verifie: true`).
- **Human control:** Dalila never submits a request or procedure for the investeur. Learning publishes on its own only after the automatic checks, and the agent de l'AFI can undo it.

## When you finish a piece

Run `uv run pytest`, commit on your branch with a message in the project's words, and tell your human what changed and what was not verified.
