# Speech to text: evaluation and the language-first routing (28/11)

Why: the team reported that dictation « does not work well ». Question: is Whisper the right engine for derja, and should the
language be detected first so each language gets the engine that suits it (the human's design)?

## Data

- **Tunisian**: 60 held-out clips from `linagora/linto-dataset-audio-ar-tn` (CC-BY-4.0), test splits only: 30 from
  **TunSwitchCS** (derja mixed with French and English) and 30 from **TunSwitchTO** (derja only), 1.5 to 12 s, shuffled with
  seed 7. Both derja models below were trained on this dataset's train split, so the test split is fair to both.
- **Other languages**: 10 short Dalila-style sentences (3 fr, 3 en, 2 de, 2 tr) spoken by our Piper voices. Synthetic,
  so only a check of the routing and a rough quality signal, not a measure of real French or English speech.
- Not yet: real recordings of the team or of visitors (none collected; see « To do »).

Scoring: word and character error rates after normalising Arabic spelling (diacritics, alef forms, ta marbuta, alif maqsura)
and punctuation; time per clip on this laptop's CPU (int8), models already loaded.

## Candidates looked at (Hugging Face, 28/11)

| Model | What | Licence | Retained? |
|---|---|---|---|
| `TheBiggyBang/whisper-small-tunisian-derja-ct2` | Whisper small fine-tuned on derja (what we used) | Apache-2.0 | replaced |
| `linagora/linto-asr-ar-tn-0.1` (LinTO) | Kaldi TDNN + derja/French language model, Vosk; built for code-switching | Apache-2.0 | **yes, derja** |
| `oddadmix/Whisperv3-tunisian-codeswitch` | Whisper large-v3, best announced score (blind test WER 15.2 %) | **none stated** | no: cannot ship to AFI; large-v3 too slow on CPU |
| `montachouig/whisper-large-v3-tunisian` | LoRA on Whisper large-v3 | Apache-2.0 | not tried: large-v3 too slow on CPU for the 4 s budget |
| Whisper `small` (OpenAI) | multilingual | MIT | **yes, fr/en/de/tr and language detection** |

## Results

**1. Before (Whisper small detects, then the derja Whisper), 60 Tunisian clips** (`bench_first.py`)

| | WER | CER | time median / p95 |
|---|---|---|---|
| Whisper small → derja Whisper (old chain) | **51.8 %** | 31.2 % | 3.7 s / 9.3 s (over the 4 s budget) |
| LinTO alone | **26.1 %** | 16.7 % | 0.6 s / 1.4 s |

Per set: TunSwitchCS 57.5 % → 23.7 %, TunSwitchTO 41.2 % → 30.5 % (WER, old → LinTO).
Language detection by Whisper small on these 60 derja clips: ar 41, fr 11, en 2, nl/pt/ro/he/fa/es 1 each. So 19 of 60 never
reached the derja model in the old chain.

**2. Calibrating the detection** (`lid_calibration.py`): Whisper's probability of Arabic, restricted to Dalila's languages.

| rule | Tunisian → derja engine | other languages kept out |
|---|---|---|
| p(ar) ≥ 0.05 | 47/60 | 10/10 |
| p(ar) ≥ 0.10 / 0.15 / 0.20 / 0.30 | 47 / 45 / 44 / 42 of 60 | 10/10 |
| argmax over Dalila's languages | 44/60 | 10/10 |

The 13 derja clips still missed were all derja mixed with French or English (Whisper: « fr » up to 0.988) or heard as another
language. LinTO transcribes those well (« des situations مختلفين و شوفوا رواحكم كيفاش تتفاعلوا », exact), but LinTO is poor on
plain French (« terrain industriel près de Sfax » → « produce fixed »). Hence the second check below.

**3. The routing now in `dalila/voice` (`RoutedSTT`), same clips** (`bench_routed.py`)

1. Detect with Whisper small among ar, fr, en, de, tr.
2. Arabic at least 5 % likely, or none of Dalila's languages, or a Tunisian/Arabic interface → **LinTO**.
3. German or Turkish, or French/English heard with ≥ 99 % certainty → **Whisper** in that language.
4. French or English below that: LinTO runs too (0.6 s); if ≥ 30 % of its words are in Arabic letters it is derja mixed with
   French/English → LinTO, else → Whisper.

| | routed correctly | WER | CER | time median / max |
|---|---|---|---|---|
| Tunisian (60) | **60/60** | **26.2 %** | 16.8 % | 1.6 s / 2.8 s |
| — TunSwitchCS (derja + fr/en) | 30/30 | 23.7 % | 14.5 % | 1.7 s / 2.5 s |
| — TunSwitchTO (derja) | 30/30 | 31.0 % | 20.9 % | 1.6 s / 2.8 s |
| French (Piper, 3) | 3/3 | 14.8 % (figures written as digits: « 3000 » for « trois mille ») | 16.2 % | 2.3 s |
| English (Piper, 3) | 3/3 | 7.1 % | 6.9 % | 2.3 s |
| German (Piper, 2) / Turkish (Piper, 2) | 2/2, 2/2 | 0 % | 0 % | 2.3 s |

A first version without step 3's certainty rule sent 2 of the 6 French/English sentences to LinTO; the 0.99 rule fixed both
(no derja clip went above 0.988). All raw figures: `docs/evaluations/stt/results.json`.

## MSA or derja (29/11): Modern Standard Arabic goes to Whisper

Why: the user reported standard Arabic (MSA) transcribed badly, and asked that MSA never go to LinTO (a derja model). Step 2 of
the routing above sent every clip that sounds Arabic to LinTO, and an Arabic or Tunisian interface hint forced LinTO too.

**Data** (`bench_route.py`, cache `data/cache/asr/cache.json`, not in git): 120 clips, 20 per set, shuffled with seed 7.
- `fleurs_ar_eg`: FLEURS test (google/fleurs, CC-BY-4.0), MSA read aloud.
- `minds_fr_fr`, `minds_en_us`, `minds_de_de`: MINDS-14 (PolyAI/minds14, CC-BY-4.0), real phone requests to a bank, 8 kHz.
  These replace the 10 Piper sentences as the check on French, English and German.
- `linto_TunSwitchCS`, `linto_TunSwitchTO`: the LinTO Tunisian test sets, as above.

Per clip, the cache keeps Whisper small's and large-v3-turbo's language probabilities, Whisper's text forced to `ar` and to
the expected language, LinTO's text, and each step's time. `bench_conf.py` adds each engine's own confidence:
- Whisper small forced to `ar`: the mean token log-probability (`lp`, weighted by tokens).
- LinTO: the mean Kaldi word confidence (`conf`, 0 to 1).

It computes both features with `RoutedSTT`'s own methods, so the thresholds mean the same thing at runtime. It ran once on
the laptop GPU (RTX 4070, float16, all 120 clips) and once on CPU int8, the runtime setting, for the 60 MSA and derja clips
(keys ending in `_cpu`, with the detection and LinTO timed). `route_eval.py` scores every rule offline. Its output is in
`runs/route_eval.txt`.

    uv pip install pyarrow   # test parquets in data/cache/asr (sources in bench_route.py's docstring)
    AFI_BENCH_DEVICE=cuda uv run python -I docs/evaluations/stt/bench_route.py data/cache/asr data/cache/asr/cache.json 20
    AFI_BENCH_DEVICE=cuda uv run python -I docs/evaluations/stt/bench_conf.py data/cache/asr data/cache/asr/cache.json
    AFI_BENCH_DEVICE=cpu  uv run python -I docs/evaluations/stt/bench_conf.py data/cache/asr data/cache/asr/cache.json ar,tn
    uv run python -I docs/evaluations/stt/route_eval.py data/cache/asr/cache.json

**Each engine alone, WER %**

| | MSA | derja CS | derja TO | fr (phone) | en (phone) | de (phone) |
|---|---|---|---|---|---|---|
| LinTO | 73.6 | **15.5** | **20.9** | 95.9 | 94.0 | 100 |
| Whisper small, `ar` | **25.4** | 77.8 | 69.1 | | | |
| Whisper large-v3-turbo, `ar` | 8.8 | 62.9 | 69.8 | | | |

Turbo is the best MSA engine, but on CPU it takes 13 to 20 s at p95 (budget 4 s, BNF3). Whisper small is the realistic MSA
engine on CPU.

**What does not separate MSA from derja**, on the clips the old rule sends to LinTO:
- Whisper's probability of Arabic: 0.96 to 0.998 on MSA, mostly 0.9 to 0.99 on derja.
- MSA function words (« الذي », « التي », « إلى »…) in Whisper's Arabic text: at least one in 12 of 20 MSA clips, but also
  in 9 of 40 derja clips.
- Derja marker words (« باش », « برشا », « توا »…) in either text: 0 to 5 per clip, on both.
- Word overlap between the LinTO and Whisper texts: low on both.
- The `new` rule, which reads derja from LinTO's text with `dalila.agent.lang.detect`, did worse than the old rule on every
  set except MSA: derja routed 5/20 and 9/20, fr 14/20, de 11/20.

**What does separate them: each engine's own confidence.** Whisper small knows MSA and not derja; LinTO knows derja and not MSA.

| feature | MSA (20) | derja (40) |
|---|---|---|
| Whisper small `ar`, `lp`, GPU | −0.413 to −0.161 | −1.378 to −0.259; 6 clips ≥ −0.42 |
| Whisper small `ar`, `lp`, CPU int8 | −0.400 to −0.167 | −1.387 to −0.264; 6 clips ≥ −0.42 |
| LinTO `conf` | 0.662 to **0.926** | 0.276 to 1.0; 21 of 40 ≥ 0.95 |

The derja clips Whisper reads confidently are mostly short (0.5 to 4 s), and LinTO is sure of most of them (`conf` 0.94 to 1.0).

**Rule chosen** (`RoutedSTT._arabic`, used when the old rule's step 2 would have picked LinTO):
1. LinTO first. If `conf` ≥ **0.95** (`LINTO_SURE`), it is derja and Whisper is not run.
2. Otherwise Whisper small in `ar`. If `lp` ≥ **−0.42** (`MSA_LP`), it is MSA and Whisper's text is kept, with lang `ar`.
3. Otherwise derja, with LinTO's text.

Interface hint: `tn`, `dz` or `ly` still forces LinTO. `ar` no longer does: it goes through the three checks above. The front
sends no hint today.

Thresholds tried (GPU `lp`; routed correctly / WER %):

| rule | MSA | derja CS | derja TO |
|---|---|---|---|
| old | 0/20, 73.6 | 19/20, 19.9 | 20/20, 20.9 |
| `lp` ≥ −0.30 only | 12/20, 41.6 | 18/20, 23.0 | 20/20, 20.9 |
| `lp` ≥ −0.42 only | 20/20, 25.4 | 15/20, 31.9 | 17/20, 22.9 |
| **`conf` < 0.95 and `lp` ≥ −0.42** | **20/20, 25.4** | **18/20, 23.8** | **19/20, 21.3** |
| `conf` < 0.93 and `lp` ≥ −0.42 | 20/20, 25.4 | 19/20, 19.9 | 19/20, 21.3 |
| `conf` < 0.95 and `lp` ≥ −0.38 | 18/20, 30.4 | 19/20, 19.9 | 20/20, 20.9 |
| `conf` < 0.95 and `lp` ≥ −0.45 | 20/20, 25.4 | 17/20, 27.1 | 19/20, 21.3 |

**Before and after, routed correctly / WER %**

| | MSA | derja CS | derja TO | fr | en | de |
|---|---|---|---|---|---|---|
| before | 0/20, 73.6 | 19/20, 19.9 | 20/20, 20.9 | 18/20, 31.2 | 16/20, 39.5 | 20/20, 31.0 |
| after, GPU features | **20/20, 25.4** | 18/20, 23.8 | 19/20, 21.3 | unchanged | unchanged | unchanged |
| after, CPU int8 features | **20/20, 25.4** | 18/20, 23.8 | 19/20, 21.3 | | | |

French, English and German phone speech are untouched, because the change applies only to clips heard as Arabic.

The cost is 2 derja clips lost out of 40, against 20 of 20 MSA clips gained. A 0.93 threshold would keep one more derja clip,
but its margin to the surest MSA clip for LinTO (0.926) is 0.004. I took 0.95, a round value between 0.926 and the derja clips
at 0.938 and 0.975.

**Margins are thin. These thresholds are tuned on 40 clips.**
- `lp`: the least sure MSA clip is at −0.413 on GPU and −0.400 on CPU, against a threshold of −0.42.
- `conf`: the surest MSA clip for LinTO is at 0.926, against 0.95.
- Between GPU float16 and CPU int8, `lp` moves by up to 0.03 on MSA and up to 0.17 on derja. Routing was identical on both.

FLEURS is clean MSA read aloud. A visitor's phone MSA will probably score a lower `lp` and fall back to LinTO. LinTO's `conf` is
measured on the test split of its own dataset.

**CPU time** in seconds (int8, this laptop, models loaded; detection + LinTO + Whisper `ar` when it runs):

| | audio median / max | before: median / p95 | after: median / p95 / max | Whisper `ar` runs on |
|---|---|---|---|---|
| MSA | 9.8 / 15.9 s | 3.5 / 4.4 | 6.3 / **7.6** / 8.0 | 20 of 20 |
| derja CS | 2.1 / 13.6 s | 2.3 / 3.1 | 3.5 / **5.1** / 7.4 | 10 of 20 |
| derja TO | 5.2 / 8.6 s | 2.7 / 3.1 | 3.6 / **5.4** / 5.7 | 10 of 20 |

The fr/en/de times in `route_eval.txt` were taken with detection on the GPU and are not CPU figures.

**The 4 s budget is missed** for MSA and for derja clips LinTO is not sure of (fixed below, in « CPU time under the 4 s budget »). Whisper small costs about 2 s per pass on CPU
even on a 2 s clip, because it encodes a fixed 30 s window, and the route makes two passes: detection, then `ar`.

Upgrade path, not measured: detect and transcribe in one Whisper call. `transcribe(language=None)` returns the language
probabilities and, when Arabic wins, the Arabic text. That saves about 2 s, but detection then runs on VAD-filtered audio, so
`AR_MIN` and `MSA_LP` would have to be measured again.

**`AR_MIN` and `SURE` on real phone speech**: no change.
- `AR_MIN` (0.05): on the 60 MINDS clips, Arabic is at most 0.003 likely.
- `SURE` (0.99): 4 en clips and 2 fr clips sit between 0.92 and 0.989 and go to LinTO when it writes Arabic letters. Lowering
  `SURE` to 0.98 would fix most of them, but derja mixed with French reached 0.988 on the earlier 60 clips. Deciding needs
  real mixed recordings.

## CPU time under the 4 s budget (29/11)

Why: the MSA route above made two Whisper passes plus LinTO, one after the other, at 7.6 s p95 on CPU. Each Whisper small pass
on CPU is about 1.5 to 1.9 s of encoder (a fixed 30 s window, whatever the clip's length) plus 0.3 to 1.5 s of decoding.
Detection and the Arabic transcription encoded the same window twice.

**Microbenchmark** (3 MSA clips of 10 to 12 s, CPU int8; seconds):

| CPU threads | detection | `ar` pass | `ar` pass, `without_timestamps` |
|---|---|---|---|
| 4 (faster-whisper default) | 1.84–1.91 | 2.59–2.95 | 2.50–2.98 |
| 8 | 1.42–1.50 | 2.17–2.59 | 2.16–2.58 |
| 12 | 1.09–1.14 | 1.91–2.28 | 1.86–2.24 |

`without_timestamps` gains less than 0.1 s and would change the decoding, so it is not used.

**What `RoutedSTT` does now:**
1. **One encoder pass per clip.** `WhisperModel.encode` is wrapped. It keeps the encoder output of the last 4 windows, keyed by
   their content and shared across threads, so a later pass on the same window only decodes. `transcribe(language=None)`
   does not help in faster-whisper 1.2.1, because its detection encodes the window separately.
2. **Detection on the VAD-cut audio.** Silero VAD runs once per clip. Detection then encodes the window exactly as the
   transcription will, which is what makes the cache hit. Before, detection heard the raw audio.
3. **LinTO and Whisper's `ar` pass run side by side** on the Arabic route (a pool of 2 threads). An MSA clip waits for the
   longer of the two, not their sum. When LinTO is sure (derja), the answer does not wait for Whisper, whose pass finishes
   unread.
4. **8 CPU threads for Whisper** (`AFI_STT_THREADS`; default half the logical cores, at least 4).

Detection changed (step 2), so the thresholds were measured again. `bench_fast.py` runs the real `RoutedSTT` end to end on CPU
on all 120 clips. It records the wall time, the routed result and each step's output under `fast` in the cache, and
`route_eval.py` re-runs the rule offline on those features (`fast`):
- `AR_MIN` 0.05: unchanged. On VAD-cut audio, MINDS reaches at most 0.0042 for Arabic. A TunSwitchCS clip heard as French is at
  0.082 for Arabic, so 0.1 would lose it (CS 18/20, 23.8). 0.02 gives the same routing as 0.05.
- `MSA_LP` −0.42 and `LINTO_SURE` 0.95: unchanged. Whisper's `ar` decoding and LinTO are the same as before.
- `SURE` 0.99: unchanged. On the new detection, 0.98 would route en 20/20 (21.8) and fr 19/20 (29.0) with no derja clip lost on
  these 40. Derja mixed with French reached 0.988 on the earlier set (raw-audio detection), so this needs real mixed
  recordings before it moves.

    uv run python -I docs/evaluations/stt/bench_fast.py data/cache/asr data/cache/asr/cache.json --redo
    uv run python -I docs/evaluations/stt/route_eval.py data/cache/asr/cache.json

**Measured end to end on CPU** (this laptop, `RoutedSTT.transcribe_pcm` on 16 kHz PCM, models loaded). "Before" is commit
781f000 run with the same script from a worktree. Routed correctly / WER % / wall time median and p95, in seconds:

| set (audio median) | before (781f000) | after, 8 threads | after, 12 threads |
|---|---|---|---|
| MSA (9.8 s) | 20/20, 25.6, 5.8 / 7.3 | 20/20, 25.6, **3.3 / 4.4** | 3.5 / 4.7 |
| derja CS (2.1 s) | 19/20, 19.4, 3.5 / 7.0 | 19/20, 19.4, **2.0 / 3.8** | 1.9 / 3.3 |
| derja TO (5.2 s) | 19/20, 22.6, 3.6 / 5.2 | 19/20, 21.6, **2.3 / 2.7** | 2.2 / 2.5 |
| de, phone | 20/20, 30.8, 4.2 / 5.0 | 20/20, 30.8, **2.1 / 2.6** | 1.8 / 2.9 |
| en, phone | 16/20, 39.5, 4.1 / 5.5 | 18/20, 30.6, **1.8 / 3.1** | 1.6 / 2.8 |
| fr, phone | 18/20, 33.8, 4.6 / 8.8 | 17/20, 37.7, **2.1 / 4.0** | 1.8 / 3.9 |

Notes on this table:
- WER here is from the CPU int8 texts, so it differs slightly from the GPU texts in the tables above.
- The en and fr routing changed with VAD detection: en gained 2 clips, fr lost 1.
- 12 threads makes the MSA p95 worse, because LinTO competes with Whisper for the cores. 8 is the default.
- The 8- and 12-thread figures are in `runs/route_eval.txt` and `runs/route_eval_t12.txt`; the baseline is in
  `runs/route_eval_before.txt`.

**Budget**: 8 of the 120 clips are over 4 s:
- 5 MSA clips of 14 to 16 s, at 4.1 to 4.4 s.
- A French call of 18.3 s, at 8.4 s.
- A German call of 16.6 s, at 4.2 s.
- A 0.6 s derja clip, at 4.6 s. Whisper heard it as Turkish or nothing, then decoded at length. Clips of 10 s or less (93 of 120): p95 3.2 s, and 1 over 4 s. MSA clips up to 13 s take 2.4 to 3.8 s.

Not measured:
- Two dictations at once. The shared encoder memo and the side-by-side pass are thread-safe, but they share the cores.
- An unread Whisper pass (derja that LinTO is sure of) still uses the CPU until it ends, about 1 s, and can slow the next
  request.

## Limits and to do

- The 0.99 and 0.05 thresholds come from 60 derja clips and 10 synthetic sentences: calibrate on real recordings (the team,
  phones, noisy rooms) before the demo. Record 20 phrases per person in derja, French and mixed, and rerun `bench_routed.py`.
- LinTO writes derja the way its training data does; spelling varies (« قربة » vs « كوربة »).
- MSA: `LINTO_SURE` and `MSA_LP` come from 20 FLEURS and 40 LinTO clips, with thin margins (see above). Record MSA questions
  dictated by the team and rerun `bench_conf.py` and `route_eval.py`. CPU time: see « CPU time under the 4 s budget »; MSA
  clips over 13 s are still over 4 s.
- `montachouig/whisper-large-v3-tunisian` was not evaluated: large-v3 is too slow on CPU for the budget.
- Algerian and Libyan speech: not measured; they go to LinTO like derja.
- The models: LinTO (541 MB zip, 1.4 GB unpacked) in `models/linto-asr-ar-tn` (gitignored), Whisper small downloaded on first use.

Reproduce: `uv pip install pyarrow`, download the two test parquets of `linagora/linto-dataset-audio-ar-tn`
(`data/TunSwitchCS/test`, `data/TunSwitchTO/test`), then
`python -I docs/evaluations/stt/bench_routed.py <parquet dir> <out.json>` (needs `voices/` for the Piper sentences).

## Real voices (29/11): the team's own recordings

**Why.** The thresholds above were tuned on native phone speech (MINDS-14, FLEURS) and on TunSwitch. On a Tunisian speaking French or
English, Whisper hears « a little Arabic » or is less than 99 % sure, and the old rule sent the clip to LinTO, which writes Arabic letters:
French came back as Arabic gibberish (the user's first complaint).

**Data.** 40 clips recorded with `scripts/team_tools.py` (« Enregistrer »), 8 each in standard Arabic, French, English, derja, and French
mixed with derja; read sentences of the AFI domain, one speaker. `data/cache/recordings/` (gitignored).

**Method.** `docs/evaluations/stt/real_features.py` keeps per clip Whisper's language probabilities, LinTO's text and confidence, and
Whisper's text and mean log-probability in the detected language and in Arabic; rules are compared offline on these features, then the
live `RoutedSTT` is measured end to end with `docs/evaluations/stt/real_recordings.py` (same normalisation as the earlier benches).

**Rule added.** A Latin language at least 0.8 likely whose own words Whisper writes with a mean log-probability of at least -0.7 is that
language (French 0.94-0.99 at -0.2..-0.5 on these clips; derja mixed with French at -0.84..-1.0). The Arabic branch is unchanged: on these
read sentences LinTO and Whisper are close on derja, while on natural derja (TunSwitch) LinTO is far better.

**Word error rate, live service, before → after** (CPU = Whisper small int8, AFI's server; GPU = large-v3-turbo float16 on the demo laptop's RTX 4070):

| Clips | before (CPU) | after (CPU) | after (GPU, turbo) | p95 time GPU |
|---|---|---|---|---|
| French | 76.8 % | 36.2 % | 15.9 % | 0.42 s |
| English | 90.5 % | 33.3 % | 19.0 % | 0.46 s |
| Standard Arabic | 87.5 % | 87.5 % | 53.6 % | 1.35 s |
| Derja | 68.1 % | 68.1 % | 68.1 % | 0.86 s |
| French + derja | 76.0 % | 70.0 % | 68.0 % | 0.93 s |

**Limits.** One speaker, 8 clips per language: the margins are thin. Derja stays the weakest; a per-speaker calibration is the next step.
Demo setting: `AFI_STT_DEVICE=cuda`, `AFI_STT_MODEL=large-v3-turbo` (needs the NVIDIA cuBLAS/cuDNN wheels, see INSTALL.md).
