# Handoff: Dalila (AFI Project 1), Product track — speech-to-text investigation in progress

Repo `mohamedkhayat/afi-dalila`, clone `/home/najjar/Bureau/afi-dalila`, branch `product`. The user asked to continue the
work, then commit, push and hand off. Push `product`, then `main` fast-forward only
(`git merge-base --is-ancestor origin/main product && git push origin product:main`); the Brain pushes to `main` too: when
the check fails, `git merge origin/main` into `product` first (it has merged cleanly every time so far).

## Read first

- `HANDOFF.md`, `SPEC.md` (v2: « v2 additions », « v2 contract additions », « v2 parallel plan », « v2 tests »), `CONTEXT.md`.
- `docs/handoff-brain-to-product-v2.md` (Brain → Product) and `docs/handoff-product-to-brain.md` (Product → Brain, round 1
  and round 2 sections: what is done, Brain files touched, what Brain must wire, what is left).
- **`docs/evaluations/stt.md`**: the speech-to-text evaluation so far (method, candidates and licences, results, limits).
  Scripts in `docs/evaluations/stt/`. The user wants **every evaluation recorded there** (method, commands, figures).
- `git log --oneline 9090b4e..HEAD` for everything since the last handoff (STT routing, debug mode, diagnosis tools).

## Where the STT work stands

- The user reported dictation « not working well ». Measured: the old chain (Whisper small detects → derja Whisper) made
  51.8 % word errors on LinTO test clips and misrouted 19/60. Now `RoutedSTT` (`dalila/voice/__init__.py`): detect among
  ar/fr/en/de/tr with Whisper small, then LinTO (`linagora/linto-asr-ar-tn-0.1`, Vosk, in `models/linto-asr-ar-tn`,
  gitignored) for derja, Whisper for fr/en/de/tr. 26.2 % WER on those clips. Thresholds `AR_MIN`, `ARABIC_SHARE`, `SURE`.
- On the user's **real** recording (`data/cache/stt-debug/`, kept with `AFI_STT_DEBUG_DIR`, local only) every engine misses
  « معصرة زيت » and « نابل »; the table of engines on it is in the conversation, not yet in `stt.md`: add it.
- **The user's instruction now: standard Arabic (MSA) must NOT go to LinTO** (their dictated « Lintel » = LinTO). Find and
  measure MSA models, then route MSA elsewhere. How to tell MSA from derja is open: interface language, or derja marker
  words in LinTO's output (« باش », « نحب », « برشا », « شنوة », « موش », « فما »…), to measure.
- Candidates checked (licence, size): Whisper small and large-v3-turbo (MIT, via faster-whisper, cached),
  `jonatasgrosman/wav2vec2-large-xlsr-53-arabic` (Apache-2.0, wired as `w2v-ar` in `bench_diag.py`),
  `lemuralabs/lemura-arabic-asr-lite` (CC-BY-4.0, NeMo), `sayedM/cohere-transcribe-arabic-cpu-friendly` (Apache-2.0,
  2B params, **ships custom Python code by an individual: read it before running**; the official Cohere model is gated).
  Rejected: `oddadmix/*` (no licence), `MohamedRashad/*` (GPL-3.0), Quran-Lab (licence other, gated).

## Data and installs (not in git; may be wiped with the scratchpad)

- Test sets in `/tmp/claude-1000/-home-najjar-Bureau-afi-dalila/84ad02e0-6e83-4e5a-b49d-597e1012a0f7/scratchpad/asr_data/`:
  FLEURS test (google/fleurs, CC-BY-4.0) fr/en/de/tr done; **`fleurs_ar_eg.parquet` was truncated (10 MB)**, a re-download
  to `fleurs_ar_eg.parquet.part` (297 MB expected) was in progress: check its size, then rename. LinTO TunSwitchCS/TO done;
  Youtube_TNScrapped_V1, ApprendreLeTunisien, OneStory, AmenyKH not downloaded (URLs in `bench_diag.py`'s docstring pattern:
  `https://huggingface.co/datasets/linagora/linto-dataset-audio-ar-tn/resolve/main/data/<set>/test/test-00000-of-00001.parquet`;
  FLEURS: `https://huggingface.co/datasets/google/fleurs/resolve/refs%2Fconvert%2Fparquet/<lang>/test/0000.parquet`).
- In `.venv` only, not in `pyproject.toml`: `pyarrow` (re-install with `uv pip install pyarrow`: `uv sync` removes it),
  CPU `torch` + `transformers` (an install was running: check `python -c "import torch, transformers"`).
- Large Whisper models in `~/.cache/huggingface` (large-v3-turbo, medium).

## Next steps

1. Finish the FLEURS Arabic download; run `python -I docs/evaluations/stt/bench_diag.py <asr_data> <out.json> 20 linto,whisper-small,whisper-turbo,w2v-ar`
   on `fleurs_ar_eg` first (MSA), then all sets: it reports, per language, routing accuracy vs each engine's own WER.
2. Pick the MSA engine (accuracy and CPU time under the 4 s budget, SPEC BNF3), add a routing rule MSA ≠ derja, TDD in
   `tests/test_stt_routing.py` (fakes; never real models or network in tests), remeasure, write it all in `stt.md`.
3. Ask the user for more real recordings (debug mode command is in the conversation: `AFI_STT_DEBUG_DIR=data/cache/stt-debug`
   plus `AFI_AGENT_TOKEN` and `AFI_PUBLIC_URL=https://kousay.alewife-lake.ts.net`) and run `compare_on_recordings.py` on them.
4. Update licences (`docs/licences-product.md`) and INSTALL.md for any new engine; commit, push `product` then `main`.

## Running things

- The user's service runs on port 8000 (`uvicorn dalila.api:create_app --factory`), behind `tailscale serve` (HTTPS on the
  tailnet). Restart it after voice changes; it was started with the debug dir and a token. Do not leave the agent routes
  open (they 401 without `AFI_AGENT_TOKEN`).
- GPU: the user allows requests to `gemma4-31b` on llama-swap even when busy; never load/unload other models. The key is
  not in the repo: ask the user or use their gitignored `.env`.
- Ask the user when a file is missing (AFI files on `mohamed@mohamed-pc:~/projects/hack`).

## Suggested skills

- `mattpocock-skills:tdd` for the routing change (seam: `RoutedSTT` with injected fake engines).
- `mattpocock-skills:diagnosing-bugs` for the STT accuracy investigation.
- `mattpocock-skills:research` if more ASR models need vetting (licence, CPU cost).
- `mattpocock-skills:code-review` before pushing to `main`.
