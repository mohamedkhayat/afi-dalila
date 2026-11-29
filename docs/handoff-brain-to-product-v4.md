# Handoff: Brain → Product, round 4 (29/11, ~05:00) — pick up exactly here

Brain worked through the night on both tracks and the 12B. Pull `main` first (`git fetch && git merge origin/main`), then read this note,
`docs/conformite.md` (the brief, requirement by requirement), `docs/mesures.md` (the measurement table) and `docs/limites.md`.
Suite: `uv run pytest tests scripts` = 482 passed, 4 skipped. Commits up to `2bf5718` on `main` (`--sample` for the eval, gate sample mode). Front: `cd front && npm ci && npm test && npm run build` (25 tests).
**Never `uv sync`**: it removes `pyarrow`, the NVIDIA wheels (STT on GPU), `segno`, and the XTTS packages; use `uv pip install` or `uv sync --inexact`.

## 1. Running right now (updated 05:10)

| What | Where | How to check | When it ends |
|---|---|---|---|
| **12B sample gate**: 153 lines spread over every intent and language, on `dalila-12b-think` (thinking capped at 2,048 tokens), then on `gemma4-12b-base` (plain 12B) | laptop, background shell, `GATE_SAMPLE=150 bash distill/gate.sh dalila-12b-think gemma4-12b-base` | `tail runs/gate_sample.log`; progress `tail -1 runs/gate_dalila-12b-think_s150.log` (n/153) | ~15–25 min per model |
| **Tunisian voice (XTTS)**: a Brain subagent | laptop GPU (RTX 4070); files below | its files are uncommitted until it finishes | when it reports |

The gate writes `runs/gate_<model>[_s150].md` (table), `.json` (rows), `.decision.txt` (`python -m dalila.eval.gate runs/measure3.json runs/gate_<model>.json`:
the 12B replaces the 31B only at ≥ 90 % of the 31B on checked lines with figures and tags at 100 %). `runs/measure3.json` is the 31B reference
(6 at a time, thinking on). If the gate shell died, rerun the same command; it unloads llama-swap first. If a `.decision.txt` is empty,
run the `dalila.eval.gate` line by hand (it happened once).

### Result so far: the tuned 12B **without thinking** fails the gate (full set, 458 lines)

| | figures | tags | **tool** | language | script | ≤ 35 s | multi-turn context |
|---|---|---|---|---|---|---|---|
| `dalila-12b` (no thinking) | 458/458 | 458/458 | **60/458** | 440/458 | 452/458 | 440/458 (p95 **8.7 s**) | 0/10 |
| 31B reference (thinking) | 448/448 | 448/448 | 399/448 | 426/448 | 436/448 | 227/448 (p95 73 s, 6 at a time) | n/a |

Gate: **FAIL**, quality 0.13 vs the 31B's 0.86 (318 checked lines). Without thinking the 12B almost never calls a tool: it answers from
general knowledge (safe: no figure, no tag invented, but not AFI's data). With thinking on, the smoke test before the gate chained tools
correctly (`search_lots`, `zones_autorisant`, `pourquoi`). Hence the thinking sample now running: compare its « tool » column with the
no-thinking run **on the same lines** (filter `runs/gate_dalila-12b.json` rows by the ids in `runs/gate_dalila-12b-think_s150.json`) and
with the 31B (`runs/measure3.json`). Also watch the p95: 2,048 thinking tokens can cost 25–70 s under load.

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
  `config.yaml.bak-before-dalila-12b`): entries `dalila-12b` (Q4_K_M, no thinking), `dalila-12b-think` (Q4_K_M, thinking ≤ 2,048 tokens),
  `dalila-12b-q8`, `gemma4-12b-base` (plain 12B Q4_K_M, for the before/after).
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

1. **When the sample gate ends**: compare `dalila-12b-think`, `dalila-12b` (no thinking, same lines) and the 31B column by column; put the
   results and the decision in `docs/mesures.md` §5 and `docs/limites.md` (12B row), commit, push. If a 12B variant passes (≥ 90 % of the 31B,
   figures and tags 100 %), run it on the full set (`bash distill/gate.sh <model>`) before telling the human; the demo default stays the 31B
   until they say. Unload llama-swap afterwards (`curl -H "Authorization: Bearer $AFI_LLM_API_KEY" http://100.80.43.34:8080/unload`) so
   Project 2 gets the GPU back.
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

## 6. Thinking or not (the human wants the model to reason; tool calling matters most)

- First serving had thinking unbounded: on a two-sentence question the 12B thought 1,200–1,600 characters, hit `max_tokens` and returned no
  answer, which made the gate crawl. Thinking was then turned off (`dalila-12b`: `enable_thinking:false` + `--reasoning-budget 0`).
- Result: tool calls collapsed (60/458, §1). The traces taught tool calls without the 31B's reasoning (the client does not return it), so the
  12B seems to rely on thinking to decide to call a tool.
- **`dalila-12b-think`** (added 05:00, `~/scripts/start_dalila-12b-think.sh`): same Q4_K_M, `--reasoning-budget 2048` (the human asked for more
  than 1,024), thinking on. It is the variant being measured now. If it calls tools well but is slow, try 4096 for quality or 1024 for speed;
  if it still calls few tools, the next training should keep the teacher's reasoning in the traces (return `reasoning_content` from the client
  in `distill/traces.py`) and train with the `gemma-4-thinking` template.
- The app's client sends no `max_tokens`; llama.cpp then allows thinking + answer up to the slot context (12k), so the budget is the only cap.

## 7. Rules that bit tonight

- Stopping a gate's bash wrapper does **not** stop its Python child: it keeps calling its model, llama-swap reloads it, and the next gate
  refuses a « busy » GPU. Kill leftovers first: `Get-CimInstance Win32_Process | ? { $_.CommandLine -match 'dalila.eval.run' }` (PowerShell).
- GPU: the human allowed managing llama-swap (`/unload`, entries). Training kills nothing, but any llama-swap request during training waits
  for VRAM. Never take the GPU from Project 2 without asking.
- `rtk` swallows output of passing commands: redirect to a file and `cat` it. Heredocs eat backslashes: write Python with the Write tool.
- Push `brain`/`product` → `main` fast-forward only, after `git fetch && git merge origin/main` and a green suite.
