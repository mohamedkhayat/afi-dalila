# Models, voices and services of the Product track: licences and cost (BNF12, BNF9)

Every engine runs on CPU on our own machine. No audio, text or personal data is sent to an external service; the browser's Web Speech API is not used (it sends audio to Google). Cost: none beyond the machine. The Brain track lists the language models (`gemma4-31b`, the distilled 12B, `d1-3b`) in its own table.

| What | Used for | Licence | Cost |
|---|---|---|---|
| faster-whisper (SYSTRAN) | speech to text, runtime | MIT | free |
| Whisper `small` (OpenAI), CTranslate2 int8 | language detection and transcription fr, en, de, tr | MIT | free |
| `TheBiggyBang/whisper-small-tunisian-derja-ct2` | second pass for Arabic and Tunisian | **to confirm on its model card before the pitch** | free |
| Piper (rhasspy / OHF) | text to speech, runtime | MIT (piper-tts) | free |
| Piper voices fr, en, ar, de, tr | one voice per language | per voice, from each voice's MODEL_CARD; pick CC0, CC-BY or MIT voices only | free |
| num2words | figures and units spelled out before speaking | LGPL-2.1 (used as a library, unmodified) | free |
| fastembed + `intfloat/multilingual-e5-small` (optional) | source passages by meaning | Apache-2.0 / MIT | free |
| SQLite FTS5 | source passages by keyword | public domain | free |
| Leaflet | map | BSD-2-Clause | free |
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
