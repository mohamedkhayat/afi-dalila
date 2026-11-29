# Handoff: Brain → Product, round 4 (29/11, ~05:00) — pick up exactly here

Brain worked through the night on both tracks and the 12B. Pull `main` first (`git fetch && git merge origin/main`), then read this note,
`docs/conformite.md` (the brief, requirement by requirement), `docs/mesures.md` (the measurement table) and `docs/limites.md`.
Suite: `uv run pytest tests scripts` = 482 passed, 4 skipped. Front: `cd front && npm ci && npm test && npm run build` (25 tests).
**Never `uv sync`**: it removes `pyarrow`, the NVIDIA wheels (STT on GPU), `segno`, and the XTTS packages; use `uv pip install` or `uv sync --inexact`.

## 1. Running right now

| What | Where | How to check | When it ends |
|---|---|---|---|
| **12B gate**: golden set (458 lines) on `dalila-12b`, then on `gemma4-12b-base` | laptop, background shell, `bash distill/gate.sh dalila-12b gemma4-12b-base` | `tail -2 runs/gate.log`; progress `tail -1 runs/gate_dalila-12b.log` (n/458) | ~06:00 for the tuned 12B, ~07:00 for the plain one |
| **Tunisian voice (XTTS)**: a Brain subagent | laptop GPU (RTX 4070); files below | its files are uncommitted until it finishes | when it reports |

The gate writes `runs/gate_<model>.md` (table), `.json` (rows), `.decision.txt` (`python -m dalila.eval.gate runs/measure3.json runs/gate_<model>.json`:
the 12B replaces the 31B only at ≥ 90 % of the 31B on checked lines with figures and tags at 100 %). `runs/measure3.json` is the 31B reference
(6 at a time, thinking on). If the gate shell died, rerun the same command; it unloads llama-swap first.

**Uncommitted files belong to the XTTS subagent** (do not commit them half done): `INSTALL.md`, `dalila/routers/voice.py`, `dalila/voice/__init__.py`,
`docs/licences-product.md`, `tests/test_voice_tunisian.py`. It was told to commit them itself on `brain` with explicit paths, report the
licence verdict of `tunisian-xtts-v1` (the base XTTS-v2 weights are CPML, non-commercial: demo-only unless the card says otherwise), its GPU
time per sentence, and wavs in `data/cache/xtts/`. If it never commits: run the suite, read its diff, then decide.

## 2. The 12B (ADR 0002), what was done

- **Data** (`distill/`, data in `data/cache/distill/`, gitignored): `fetch.py` (Syrinesmati derja Q&A CC-BY-4.0, tunis-ai derja↔MSA CC-BY-4.0,
  CohereLabs Aya Apache-2.0 for ar/ary/fr/en/de/tr) → `sample.py` (9,937 candidates) → `filter.py` (the 31B grades 10 per request, thinking off
  per request: 4,742 good, 1,933 medium kept with the 31B's fix, 462 bad; 2,800 failed batches were never redone) → `traces.py` (the real agent on
  1,428 generated questions in 7 languages, thinking on; kept only if every golden check passes, golden overlap excluded, a rewritten draft cut
  out: 234 traces; an Inkling 2 Mini A/B was not better) → `build.py` (6,963 train with traces ×3, 344 val).
- **Training** (`distill/train.py`, on mohamed-pc in `~/projects/hack/dalila-ft`, venv there): Unsloth 2026.11.12, `unsloth/gemma-4-12b-it` 4-bit,
  LoRA r=16, 2 epochs, 48 min, eval loss 1.43 → 1.25. Tool results are masked from the loss (Gemma 4 puts them in the model's turn).
- **Files**: `~/models/dalila-12b/dalila-12b-Q8_0.gguf` (12.7 GB) and `dalila-12b-Q4_K_M.gguf` (7.4 GB), symlinks into `~/projects/hack/dalila-ft/out/`.
  LoRA in `out/lora`.
- **llama-swap** (mohamed-pc, `/home/mohamed/Apps/llama-swap/config.yaml`, `--watch-config` reloads it by itself; backup
  `config.yaml.bak-before-dalila-12b`): entries `dalila-12b` (Q4_K_M), `dalila-12b-q8`, `gemma4-12b-base` (plain 12B Q4_K_M, for the before/after).
  All start `~/scripts/start_dalila-12b.sh <gguf>`: 8 slots × 12k context, q8 KV cache, `--chat-template-kwargs '{"enable_thinking":false}'
  --reasoning-budget 0`. **Why no thinking**: see §6.
- **Use the 12B in the app**: `AFI_LLM_MAIN=dalila-12b` (or the settings page). Only after the gate says so.

## 3. Product-side work Brain did tonight (all on `main`)

| Commit | What |
|---|---|
| `ce45697` + `e549733` | 📎 document analysis (grid « exploitation de l'IA »): `POST /carte/chatbot/document` (PDF/image/text, 5 MB, session only, never logged), DELETE; the agent reads it as data |
| `9af7da8` | **Contract fix**: tags in the brief's format `[[ZONE:id:nom]]`, `[[LOT:id:nom]]`, `[[CHOIX:texte]]`, `[[PDF:url:libellé]]` (the guard used to delete them) |
| `3a20c3b`, `0fef250` | Cards: **lot comparison** (tool `comparer_lots`, `action.type = "comparaison"`) and **« pourquoi ce conseil »** (`action.type = "raisonnement"`, secteur → organisme / commodité → nearest zone); `front/src/Cards.jsx`; share page `#/comparer?lots=…` (`/api/comparer`), QR codes (`/api/qr`, segno) on the comparison and at the end of the study PDF |
| `6f3063b` | **Promoteur alerts**: tool `proposer_alerte` (`action.type = "alerte"`), « Créer l'alerte » button, `/carte/promoteur/alertes`, « Mes alertes » in the promoteur space with the lots that appeared since (`front/src/Alerts.jsx`) |
| `a511c93`, `1848177`, `545fc5a` | **STT on real voices**: French/English of a Tunisian speaker no longer sent to LinTO (WER fr 77 → 36 % CPU, 16 % on GPU turbo); `AFI_STT_DEVICE=cuda` + `AFI_STT_MODEL=large-v3-turbo` set in the laptop's `.env`; **« Ma voix »** calibration (`/voix/calibrer`, `front/src/VoiceCalibration.jsx`) |
| `3fb0005` | the reply is rewritten once when it comes back in another language than the question (was: derja history pulled French questions into derja) |
| `b6d2ae5` | `docs/conformite.md`, `docs/mesures.md` (French, as the brief asks) |

One `action` per reply (contract): demande > comparaison > alerte > raisonnement (`_card` in `dalila/agent/loop.py`).

## 4. Your work, in order

1. **When the gate ends**: put both decisions in `docs/mesures.md` §5 and `docs/limites.md` (12B row), commit, push. If the tuned 12B passes,
   tell the human before switching `AFI_LLM_MAIN` (the demo default stays the 31B until they say).
2. **Click through the new features in the browser on the real 31B** (none of them was seen with the real model): « compare ces 3 lots »
   after a search, « j'ai un projet de pêche, à qui m'adresser ? » (reasoning card), signed in as promoteur « préviens-moi si un lot de
   3000 m² se libère à Sousse » then « Créer l'alerte » then « Mes alertes », 📎 a PDF business plan, « Ma voix » with a real mic, the QR code
   on a phone through `https://laptop.alewife-lake.ts.net`. Fix front bugs; tell Brain (or fix with tests) agent bugs.
3. **Design pass** (`impeccable`) on `Cards.jsx`, `Alerts.jsx`, `VoiceCalibration.jsx`, `SharedComparison.jsx`: they were built fast with
   plain CSS at the end of `front/src/app.css`; bring them to `DESIGN.md`, RTL and phone width.
4. **XTTS**: when the subagent reports, try the Tunisian voice in the widget (`AFI_TTS_TN=xtts` or what it documents) and keep it only if it
   sounds Tunisian and stays under ~3 s.
5. **Phone test (story 111)** and **continuous voice with a real mic**: still need a person.

## 5. Known limits worth fixing (not started)

- The tuned 12B wrote one unsupported figure in a smoke test (blocked by the guard → AFI contact). The gate will tell how often.
- `zones_autorisant('huilerie')` is empty nationwide: 17 cahiers forbid huileries, none allows them, Sfax has no cahier. Faithful; the demo
  should ask about an activité some cahier allows, or show the « interdite + zones sans mention + contact » answer.
- 2,800 filter items were never re-graded (`uv run python distill/filter.py 8 10` resumes; then `build.py`) — only matters for a 2nd training.
- The tuned 12B learned the short tag form `[[ZONE:id]]` (traces predate the brief-format fix); the guard and the front accept both.

## 6. Why the 12B runs without thinking (the human asked)

The traces kept only the 31B's tool calls and final answers (its reasoning is not returned by the client), and the training used Gemma 4's
non-thinking template, so the 12B learned to call tools directly. Served by llama.cpp with thinking on, it spent its whole budget thinking
(1,200–1,600 characters on a two-sentence question) and returned no answer at all under the gate's load. To test thinking fairly, add an
entry with a bounded budget (copy `dalila-12b`, replace `--reasoning-budget 0` by `--reasoning-budget 512`, drop the `enable_thinking` kwarg)
and run `bash distill/gate.sh dalila-12b-think`; keep whichever scores higher on the « tool » column.

## 7. Rules that bit tonight

- GPU: the human allowed managing llama-swap (`/unload`, entries). Training kills nothing, but any llama-swap request during training waits
  for VRAM. Never take the GPU from Project 2 without asking.
- `rtk` swallows output of passing commands: redirect to a file and `cat` it. Heredocs eat backslashes: write Python with the Write tool.
- Push `brain`/`product` → `main` fast-forward only, after `git fetch && git merge origin/main` and a green suite.
