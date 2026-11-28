# Install Dalila from a clean checkout (BNF11)

Linux or macOS, Python 3.12+, Node 20+. The AFI files are confidential and never in git: copy them first (README, « Getting the sensitive files »).

```bash
git clone git@github.com:mohamedkhayat/afi-dalila.git && cd afi-dalila
pip install uv                                   # or your system's uv
uv sync --extra voice --extra search            # Python deps; drop the extras for a text-only service
# the AFI files, by hand: « Chatbot Dalila/ » and « data/afi/ » at the repo root (README)
uv run python -m dalila.seed "Chatbot Dalila/Dalila use case 1/afi.sql"      # builds dalila.db
python3 -I front/scripts/afi_assets.py "Chatbot Dalila/Dalila use case 1"    # AFI logo and Dalila (gitignored copy)
cd front && npm ci && npm run build && cd ..                                   # the web app, served by the service
```

Secrets and settings, in the shell or a gitignored `.env` (never in git):

```bash
export AFI_LLM_API_KEY=…                 # llama-swap key (ask the team)
export AFI_AGENT_TOKEN=…                 # the agent de l'AFI page is closed without it
export AFI_PUBLIC_URL=https://<host>     # the address visitors use (study PDF links)
export AFI_PROMOTEUR_SECRET=…            # signs the promoteur demo login; without it sign-ins end when the service restarts
```

Run, then open the printed address:

```bash
uv run uvicorn dalila.api:create_app --factory --host 127.0.0.1 --port 8000
tailscale serve --bg 8000                # HTTPS for the microphone over the tailnet (BNF9)
```

`tailscale serve status` prints the address (`https://<machine>.<tailnet>.ts.net`, tailnet only); the first request waits a few seconds for the certificate. Turn it off with `tailscale serve --https=443 off`. Phones need the Tailscale app on the same tailnet.

Speech to text for derja (LinTO, 541 MB, Apache-2.0), once:

```bash
mkdir -p models && curl -L -o /tmp/linto.zip https://huggingface.co/linagora/linto-asr-ar-tn-0.1/resolve/main/vosk-model.zip
unzip -q /tmp/linto.zip -d /tmp/linto && mv /tmp/linto/vosk-model models/linto-asr-ar-tn   # or AFI_STT_LINTO_MODEL=<path>
```

Optional, once online: Piper voices in `voices/<lang>.onnx` (see `docs/licences-product.md`), map tiles for the demo zones (`cd front && npm run tiles`).
Checks: `uv run pytest` and `cd front && npm test`. Engines and active languages can then be changed from the agent de l'AFI page, « Réglages ».
