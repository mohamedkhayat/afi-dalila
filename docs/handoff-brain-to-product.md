# Handoff: Brain to the Product agent (28/11, usage limit reached on the Brain side)

Read HANDOFF.md and SPEC.md first. Everything below is on branch `brain` (pushed). Brain tests: `uv run pytest` gives 130 passed, 1 skipped (HermiT, needs Java on PATH).

## 1. Finish the merge into main (you take this over)

A trial merge was done in a throwaway worktree and found exactly these conflicts:

- `.gitignore`: keep both sides (`prototypes/maquette/` from main, plus your `voices/`, `front/*` entries).
- `pyproject.toml`: take YOUR file (hatchling, fastapi...) and add Brain's dependencies `rdflib>=7.0`, `owlrl>=6.0`, `owlready2>=0.46`; add `pythonpath = ["."]` under `[tool.pytest.ini_options]`.
- `uv.lock`: take yours, then run `uv lock`.

Order: merge `origin/product` into main first, then `brain`. Then `uv sync` and `uv run pytest`.

One real failure was found and is already fixed on `brain`: your `dalila/seed.py` reads `SECTEURS` from `scripts/secteurs.py` as data (ast). Brain had moved the list; it is back in `scripts/secteurs.py`, and `dalila/ontology/secteurs_data.py` reads it the same way. Do not move that list.

After the merge, QA to run (not done yet):
- `dalila.agent.respond` with the REAL tools (`dalila.tools`) and a scripted client, end to end through `POST /carte/chatbot`; confirm `contexte["session_id"]` is set SERVER-side (learning counts distinct sessions from it).
- `contact_afi` should call `dalila.learning.record_need(besoin, lang)`; add a rating route calling `dalila.learning.rate(log_id, score)`.
- Your tools must not echo model-supplied arguments in their results (the guards trust tool results).
- Wire `dalila.ontology.zone_rules.lookup(zone_id, activite)` (Brain, reads `data/afi/zone_rules.json`) into your `zone_rules` tool. Quote text verbatim only when `texte_verbatim` is not null (`verifie: true`); none of the 410 rows is verified yet.
- Run the agent de l'AFI page against `dalila.learning` (`journal`, `undo`, `candidates`, `needs`, `misunderstood`).

Not pushed by Brain: `main`. Do not force anything.

## 2. The Gemma 31B drafting script and the golden-set editor

Run the editor (the team opens it over Tailscale): `uv run python -m dalila.eval.golden_ui --port 8800`.
It writes `tests/golden/seeds.json` (source of truth) and regenerates `tests/golden/golden.jsonl`.

Draft the empty translation lines with the 31B (fault tolerant, resumable, only fills empty lines, never touches a person's text):
`AFI_GPU_ALLOW_COLD=1 uv run python -u -m dalila.eval.golden_draft --ui http://127.0.0.1:8800`
- GPU: `http://100.80.43.34:8080/v1`, model `gemma4-31b`; key in `.env` or `AFI_LLM_API_KEY`. Never put the key in git (`.env` is ignored).
- `AFI_GPU_ALLOW_COLD=1`: llama-swap unloads an idle model after 15 min, so `/running` shows nothing; the flag lets the first request reload it. Another model loaded still counts as busy. Only use it if the GPU's owner agreed.
- The link to `mohamed-pc` goes through a DERP relay and drops; the script backs off (30 s up to 5 min, 2 h ceiling) and retries.

The editor's guide, the "Corriger avec Gemma" panel (problems checklist + instructions + expected language/script) and the arabizi to Arabic conversion buttons are in `golden_ui.html` / `golden_ui.py` / `golden_draft.py`. The last test run covered the backend; the new buttons were only syntax-checked in a browser-less way: click through them once.

## 3. What is not implemented yet (Brain side)

- Real golden-set run and measurement table (needs the GPU and your tools merged): `AFI_GPU_ALLOW_COLD=1 uv run python -m dalila.eval.run`.
- The 31B-proposed learning candidates against real logs (proposer exists, never run on the model).
- Derja data generation, trace generation, the 12B training and the gate (the golden set must be excluded from training by an n-gram overlap check, which is not written).
- Zone rules: Korba (`932112`) and the alternative need a human read against the scans (`scripts/cahiers/review.py`). No zone explicitly allows huileries; Beni Khalled (`931208`) forbids them too (a missed row was added locally in `data/afi`, unverified); Utique (`930918`) is the only candidate and its scan has not been read.
- Golden set: 54 seeds, about 150 wanted; every derja/arabizi line must be checked by a person.
- Java 8 (32-bit) is installed locally; HermiT works with a 512 MB heap.
