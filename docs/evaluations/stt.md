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

## Limits and to do

- The 0.99 and 0.05 thresholds come from 60 derja clips and 10 synthetic sentences: calibrate on real recordings (the team,
  phones, noisy rooms) before the demo. Record 20 phrases per person in derja, French and mixed, and rerun `bench_routed.py`.
- LinTO writes derja the way its training data does; spelling varies (« قربة » vs « كوربة »).
- MSA speech goes to LinTO (derja model). Not measured: an MSA test set (e.g. FLEURS ar) would tell whether MSA needs Whisper.
- Algerian and Libyan speech: not measured; they go to LinTO like derja.
- The models: LinTO (541 MB zip, 1.4 GB unpacked) in `models/linto-asr-ar-tn` (gitignored), Whisper small downloaded on first use.

Reproduce: `uv pip install pyarrow`, download the two test parquets of `linagora/linto-dataset-audio-ar-tn`
(`data/TunSwitchCS/test`, `data/TunSwitchTO/test`), then
`python -I docs/evaluations/stt/bench_routed.py <parquet dir> <out.json>` (needs `voices/` for the Piper sentences).
