# Handoff: Dalila (AFI Project 1), after the Product track — continue, then push to main

Repo `mohamedkhayat/afi-dalila`, local clone `/home/najjar/Bureau/afi-dalila`. Branches `main` and `product` are both at
`2ba46f6` (pushed). The next session continues the work and pushes to `main` (fast-forward from `product`, never force).

## Read first (do not re-derive)

- `HANDOFF.md` (rules: track ownership, confidentiality, GPU), `SPEC.md` (stories, tool contract, seams), `CONTEXT.md` (glossary).
- `docs/handoff-brain-to-product.md`: the Brain's handoff, whose section 1 (merge + QA) is now done.
- `git log a60b533..2ba46f6`: every Product change since the Brain's merge, with the reasons in the commit bodies.
  Earlier Product history: `git log f52e7f7..fa7e41c`.
- `DESIGN.md` (front, AFI charte tokens), `docs/licences-product.md` (models, voices, licences; the Turkish voice is demo-only, non-commercial).
- `README.md` « Running it »: seed, service, front build, tests.

## State in one paragraph

The Brain's agent (loop, guards, learning, ontology) runs over Product's real tools on the real dump (185 zones, 6555 lots).
Tested end to end through `POST /carte/chatbot` with a scripted client (`tests/test_agent_integration.py`) and in the browser
with the real `gemma4-31b` (demo questions in derja, arabizi, French; desktop, phone 375 px, Arabic RTL). Suites:
`uv run pytest` 302 passed + 3 skipped (real voice, opt-in `AFI_VOICE_REAL=1`); `cd front && npm test` 13 passed.

## Facts the next agent would otherwise rediscover

- **Confidential data stays out of git**: `Chatbot Dalila/` (dump, cahiers, charte, logo, mascot) and `data/afi/` are local,
  copied from `mohamed@mohamed-pc:~/projects/hack/` (`Agentic hackathon/Chatbot Dalila`, `afi-dalila/data/afi`). Check
  `git status` before every commit: a `dalila.db-journal` once slipped into a commit and had to be force-removed.
- **Verifications live beside the Brain's file**, never inside it: `data/afi/zone_rules_verifications.json` (12 Korba rules
  ticked, 1 corrected to the scan's wording, plus 2 rules the extraction missed for Utique 930918 and Beni Khalled 931208),
  `data/afi/lots_sous_zones.json` (Korba lots → UIb/UIa from the cahier's own tables), `data/afi/fiches.json` (9 fiches, verbatim-checked).
  All were checked by the Product agent at the team's request, recorded as such. Copies are on mohamed-pc in `afi-dalila/data/afi/`.
- **No zone in the dump explicitly allows huileries**: every cahier that mentions them forbids them (the extraction misses
  lists continued on the next page; Utique and Beni Khalled were false positives of `zones_allowing`). The demo's « zone where it is allowed » has no quotable text.
- **The extraction drops list continuations** (pattern: `Article 1 … interdits` continued on page n+1). Likely in other cahiers too.
- **`LOT_ETAT` codes**: only 1 = disponible is known (matches the old chatbot's counts); others shown « non disponible ». Ask the team for the code table.
- **Zone documents** are relative paths (`carte/documents/...`); the base URL is unknown, so cahier links are hidden. Ask the team.
- **GPU**: the user allows requests to `gemma4-31b` even when the GPU is busy; never load/unload/swap other models.
  The API key was given in chat; it is NOT in the repo. Export `AFI_LLM_API_KEY` in the shell (or a gitignored `.env`); ask the user if needed.
- **Golden-set editor** (`uv run python -m dalila.eval.golden_ui --port 8800`): selection bubble and Yamli-style typing were
  clicked through on a copy of the seeds. The team's instance must run from an updated checkout and be restarted;
  mohamed-pc's checkout was still on `0dde9c1`. « à remplir » lines = nobody wrote them (Gemma's draft stopped; 11 seeds lack French; dz/ly never drafted).

## Left to do (suggested order)

1. Run the golden set for real and write the measurement table: `AFI_GPU_ALLOW_COLD=1 uv run python -m dalila.eval.run` (Brain's runner, `dalila/eval/run.py`).
2. Finish drafting empty golden lines: `uv run python -u -m dalila.eval.golden_draft --ui http://127.0.0.1:8800` (needs the key; fills only empty lines).
3. Editor: let it call `gemma4-31b` when the GPU is busy (user consent) — `gpu_check` in `dalila/eval/golden_ui.py` uses `dalila.eval.run.gpu_free`.
   Add place names to `BUILTIN` in `dalila/eval/translit.mjs` (Korba gives « كوربة », usual « قربة »).
4. Arabizi « maasra zit » → `zone_rules` « inconnu »: the ontology lacks that spelling (this is the learning-cycle demo case; see `dalila/learning/`).
5. Lot sous-zones for the other 22 cahiers: extend the Brain's extraction (`scripts/cahiers/`) to read the « lots visés … zone X » tables, then fill `data/afi/lots_sous_zones.json`.
6. Missing article on continuation rules (the Korba « huileries » rule has `article: None`): fix in `scripts/cahiers/consolidate.py` (carry the article across pages).
7. Story 24 (propose a zone where the activité is allowed) has no tool in the contract; `dalila.ontology.zone_rules.zones_allowing` exists. Needs a decision with the team before changing the contract.
8. Demo rehearsal (SPEC « Demo »), HTTPS for the mic on another device (`tailscale serve`, see `docs/licences-product.md`).
9. After each piece: `uv run pytest`, `cd front && npm test && npm run build`, commit on `product`, `git push origin product`, then
   `git push origin product:main` (fast-forward only; check `git merge-base --is-ancestor origin/main product` first).

## Suggested skills

- `mattpocock-skills:tdd` — every change so far went red → green at the SPEC's agreed seams (seam 1 `POST /carte/chatbot`, seam 2 agent de l'AFI routes, seam 3 voice).
- `mattpocock-skills:code-review` — after a batch of changes, fixed point = the last pushed commit.
- `mattpocock-skills:diagnosing-bugs` — for anything the browser QA turns up.
- `run` — to launch the app (service on :8000, editor on :8800) and click through in the built-in browser.
