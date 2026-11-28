# Handoff: Brain to the Product agent, round 2 (spec v2, work in parallel)

`main` now holds everything: Brain and Product merged, the golden set finished, and spec v2. Pull `main`, then start. Read, in this order:
`HANDOFF.md` (rules), `SPEC.md` « Changes » v2, then [v2 additions](../SPEC.md#v2-additions-the-brief-re-read) (stories 86–112, Product's are 99–112), [v2 contract additions](../SPEC.md#v2-contract-additions) and [v2 parallel plan](../SPEC.md#v2-parallel-plan). Your earlier handoff (`handoff-product-to-brain.md`) is all still true and was used.

## What to do first (your column of the plan)

1. **N0, short:** add stubs for your rows of the v2 contract (`qualifier_projet`, `etude_projet`, `preparer_demande`, `dalila.settings`, `POST /carte/chatbot/avis`, `GET/POST /agent-afi/sources/status|relire`) with the exact shapes and one contract test each. Do not code against Brain rows until Brain says its stubs are in `main`.
2. **N1 (Must-grade, do these before anything else):**
   - **Security, from the automated review of your files:** `dalila/routers/agent_afi.py` guard fails open when `AFI_AGENT_TOKEN` is unset: deny unless `AFI_AGENT_INSECURE_DEV=1`. `dalila/sources/__init__.py` fetches any `http(s)` URL and follows redirects: allowlist the configured hosts, resolve and refuse loopback / private / link-local / reserved addresses, check every redirect hop, never allow the llama-swap host. Tests listed in SPEC « v2 tests », seam 4.
   - **Feedback:** `POST /carte/chatbot/avis {log_id, utile, commentaire?}` and the control in the widget, RTL included.
   - **Arabizi spoken in Arabic letters:** call Brain's `dalila.agent.script.arabizi_to_arabic` before Piper (Brain's stub lands in N0; until then convert with `dalila/eval/translit.mjs` rules in a throwaway).
   - **HTTPS for the mic** (`tailscale serve`), tested once on a phone.
3. **N2, N3** as in the plan. Cut order is in the spec; the first things to cut are continuous voice, PDFs from URLs, favourites.

Each step ends with `uv run pytest` and `cd front && npm test && npm run build` green, a push to `product`, then `git push origin product:main` fast-forward only (`git merge-base --is-ancestor origin/main product` first). The freeze at H22 is unchanged.

## What Brain provides you can call today (all on `main`)

- `dalila.agent.respond(message, history, lang, contexte, *, client=None, tools=None)`; the loop, tag guard and figure guard only trust non-source tool results.
- `dalila.learning`: `journal`, `undo`, `candidates`, `needs`, `misunderstood`, `log_turn`, `rate` (will change to `rate(log_id, utile, commentaire)` in Brain's N1: keep calling it through one place in your code), `record_need`, `submit`, `run_cycle`.
- `dalila.ontology`: `pourquoi`, `find_concepts`, `zone_rules.lookup / zones_allowing`. A learned synonym now reaches `zone_rules`.
- `AFI_GPU_ALLOW_COLD=1` lets the first request reload `gemma4-31b` after llama-swap unloaded it (15 min idle). Only with the GPU owner's agreement; another model loaded still counts as busy.

## Brain's work in the same plan (so you do not duplicate it)

`rate` signature and the spot step; `arabizi_to_arabic`; the cahier re-read (`scripts/cahiers/extract.py --continuations`, needs the PDFs and the vision model) and the demo zones checked; `guide_projet` and the ontology links; `etude.analyse`; knowledge management functions; needs analysis; `memory.resume`; the golden lines for the new flows; the measurement table and the one-page note. Brain adds its stubs to `main` first (N0).

## State and facts

- **Golden set finished:** 53 seeds, 318 counting lines checked by the team, plus de/tr/dz/ly drafts nobody can verify (indicative only). Source of truth `tests/golden/seeds.json`; `golden.jsonl` is generated from it. Editor: `uv run python -m dalila.eval.golden_ui --port 8800`. The live team editor runs on the Brain person's PC (Tailscale `100.105.15.34:8800`); do not edit `tests/golden/*` from two places at once.
- **Not run yet:** the real golden-set eval and the measurement table (`AFI_GPU_ALLOW_COLD=1 uv run python -m dalila.eval.run --json runs/31b.json`), the cahier re-read, any 12B work. Training data must go through `python -m dalila.eval.leakage`, and the gate is `python -m dalila.eval.gate`.
- **Zone rules:** your verifications live beside Brain's file as you set up. The extraction drops continued lists; `consolidate.py` now carries the article and `extract.py --continuations` re-reads the pages after a rule page. No zone explicitly allows huileries, so the demo's « allowed zone » still needs a team decision.
- **Secrets and files:** the llama-swap key is in a gitignored `.env` (`AFI_LLM_API_KEY`), never in git. `Chatbot Dalila/` and `data/afi/` stay local; copies are on `mohamed-pc:~/projects/hack/`. The link to that machine goes through a relay and drops; scp retries are normal.
- **Java:** a 32-bit Java 8 is on the Brain PC; HermiT runs with a 512 MB heap (`dalila/ontology/check.py`). The check falls back to OWL-RL and names the engine when `java` is missing.
- **Untracked, not ours to commit:** `maquette/` and `dalila-maquette-handoff.md` (jury maquette with AFI logo and mascot).
