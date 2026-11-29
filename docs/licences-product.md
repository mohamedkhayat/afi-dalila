# Models, voices and services of the Product track: licences and cost (BNF12, BNF9)

Every engine runs on CPU on our own machine (except the opt-in demo Tunisian voice, on the demo laptop's GPU). No audio, text or personal data is sent to an external service; the browser's Web Speech API is not used (it sends audio to Google). Cost: none beyond the machine. The Brain track lists the language models (`gemma4-31b`, the distilled 12B, `d1-3b`) in its own table: `docs/licences-brain.md`.

| What | Used for | Licence | Cost |
|---|---|---|---|
| faster-whisper (SYSTRAN) | speech to text, runtime | MIT | free |
| Whisper `small` (OpenAI), CTranslate2 int8 | language detection and transcription fr, en, de, tr | MIT | free |
| LinTO ASR Arabic-Tunisia 0.1 (`linagora/linto-asr-ar-tn-0.1`), Vosk/Kaldi | speech to text for derja, Arabic and derja mixed with French or English (replaces the derja Whisper, see docs/evaluations/stt.md) | Apache-2.0 | free |
| vosk | runs LinTO on CPU | Apache-2.0 | free |
| `linagora/linto-dataset-audio-ar-tn` (test splits) | evaluation only, never training | CC-BY-4.0 | free |
| PyAV 13 | audio decoding for faster-whisper (pinned < 14: later versions break faster-whisper 1.2) | BSD-3-Clause | free |
| Piper (rhasspy / OHF), piper-tts 1.8 | text to speech, runtime | GPL-3.0 since 1.3 (run as a separate library, unmodified) | free |
| Piper voice fr: `fr_FR-siwis-medium` | French | dataset CC-BY 4.0 | free |
| Piper voice en: `en_US-ljspeech-medium` | English | dataset public domain | free |
| Piper voice ar: `ar_JO-clartts-medium` | Arabic, and Tunisian / Algerian / Libyan with a notice | dataset CC-BY 4.0 (ClArTTS); classical reading style | free |
| Piper voice de: `de_DE-thorsten-medium` | German | dataset CC0 | free |
| Piper voice tr: `tr_TR-dfki-medium` | Turkish | **CC-BY-NC-SA 4.0: demo only, never shipped to AFI** (the only Turkish Piper voice); without it Turkish answers stay text | free |
| Tunisian voice `Mui17/tunisian-xtts-v1` (XTTS-v2 fine-tuned on 1990 derja samples), coqui-tts | Tunisian answers on the demo laptop's GPU, opt-in (`AFI_TTS_TN=xtts`); otherwise Piper Arabic with its notice | card says Apache-2.0, but it is a fine-tune of `coqui/XTTS-v2`, whose weights are under the **Coqui Public Model License 1.0.0 (https://coqui.ai/cpml): non-commercial, the model and its outputs. Demo only, never shipped to AFI.** coqui-tts code: MPL-2.0 | free |
| Speaker clip for that voice: one LinTO TunSwitchTO test clip (`linagora/linto-dataset-audio-ar-tn`) | the voice XTTS clones (no team member's voice is cloned) | CC-BY-4.0 (Linagora) | free |
| (not used) `Ghazouaniwala/silma-tts-derja` (F5-TTS) | was the other Tunisian candidate | card says **CC-BY-NC-4.0**, base `SWivid/F5-TTS` CC-BY-NC-4.0: not shippable either. No open Tunisian voice that AFI may ship was found; AFI's server reads Tunisian with Piper Arabic and the notice | free |
| num2words | figures and units spelled out before speaking | LGPL-2.1 (used as a library, unmodified) | free |
| fastembed + `intfloat/multilingual-e5-small` (optional) | source passages by meaning | Apache-2.0 / MIT | free |
| SQLite FTS5 | source passages by keyword | public domain | free |
| fastembed + `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | source passages by meaning (the model actually used) | Apache-2.0 | free |
| fpdf2 | the project study PDF (story 100) | LGPL-3.0 (used as a library, unmodified) | free |
| uharfbuzz (HarfBuzz) | Arabic shaping in that PDF | Apache-2.0 (HarfBuzz: MIT) | free |
| pypdf | text of PDFs read from source URLs (story 106) | BSD-3-Clause | free |
| DejaVu Sans | font of the study PDF (Latin and Arabic) | Bitstream Vera / public domain | free |
| Leaflet | map | BSD-2-Clause | free |
| KaTeX 0.16 | LaTeX formulas in Dalila's answers (front, bundled, no network) | MIT | free |
| Lucide icon paths (redrawn in `front/src/icons.jsx`) | the widget's icons | ISC | free |
| OpenStreetMap tiles | map background | ODbL data, tiles under the OSM tile usage policy (attribution shown, no bulk download; demo zones prefetched once) | free for this use; AFI production would need its own tile server or a provider |
| React, Vite | front | MIT | free |
| FastAPI, Uvicorn, httpx | service | MIT / BSD-3-Clause | free |

## The microphone over HTTPS (BNF9)

Browsers open the mic only on HTTPS or `localhost`. For the demo, the service is served over the tailnet with a certificate Tailscale issues:

```bash
uv run uvicorn dalila.api:create_app --factory --port 8000
tailscale serve --bg 8000        # https://<machine>.<tailnet>.ts.net → localhost:8000
```

Audio goes from the browser to our service only, is held in memory for the transcription and never written to disk (tested in `tests/test_voice.py`).
