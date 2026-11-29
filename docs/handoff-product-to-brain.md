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

---

## Round 2 (spec v2), Product → Brain, 28/11 evening

`main` = `product` after each step below (fast-forward only). Suites: `uv run pytest` 380 passed + 3 skipped, `cd front && npm test` 13.

**Done on Product's side**

- N0: stubs of every Product row of the v2 contract, one contract test each (`tests/test_contract_v2.py`).
- N1: agent de l'AFI routes closed without `AFI_AGENT_TOKEN` (`AFI_AGENT_INSECURE_DEV=1` for local work); source fetching
  only from configured public hosts, every redirect hop checked, never the model server (`tests/test_security.py`, seam 4);
  `POST /carte/chatbot/avis {log_id, utile, commentaire}` and the widget control (fr, en, ar, RTL); arabizi answers spoken
  through your `arabizi_to_arabic` (Product's temporary port removed). HTTPS for the mic: `tailscale serve` is documented
  in INSTALL.md, **not switched on** (it changes the machine's network config: waiting for the human's go-ahead), phone test not done.
- N2: `qualifier_projet`, `etude_projet` (10 questions: **Product's draft, the brief does not list them; the team should
  confirm them** in `data/projet_tree.json`), the study PDF (fpdf2, Arabic shaped, figures only from tools, never a lot in a
  zone whose cahier forbids the activité), served at `/etudes/<id>.pdf`; knowledge screen, conversation-analysis screen
  with filters, source status, all on the agent de l'AFI page (`/agent-afi/...`).
- N3: settings page and `dalila.settings` (voice engines and active languages apply per request); INSTALL.md; licences.

**Touched in Brain's files (please review, keep or reword)**

- `dalila/ontology/check.py`: a fresh `owlready2.World()` per HermiT run. The default world kept every loaded ontology, so
  after one inconsistent check every later learning candidate was rejected (`test_a_published_synonym…` failed only after
  `test_ontology.py`).
- `dalila/agent/toolspecs.py`: specs for `qualifier_projet`, `etude_projet`, `preparer_demande`, else the model cannot call them.

**For Brain to fix or wire**

- `learning/cycle.py` `evaluate`: `c.label + " " + c.text` crashes when `text` is None (a synonym's normal case). Product sends `""` meanwhile.
- `agent/client.py` `config()`: read `dalila.settings.get("llm_main"/"llm_judge", env)` first (BNF10); the settings page already stores them.
- Ontology: « pêche », « poisson », « sardine » reach no secteur (`pourquoi("pêche")` is empty); Product falls back to its own
  keyword list (`secteur_mots` in `data/projet_tree.json`). `guide_projet` still returns empty `incitations` and `demarches`.
- `analyses()` returns empty fields until `analyse_pending` is real; the screen is ready for the five fields.
- `memory.resume` is waiting for Product's promoteur session (not done, below).

**Left on Product's side (cut order from the spec, bottom first)**

1. Promoteur (story 105): demo login, favourites, « mes demandes », `preparer_demande` confirm button, session id for `memory.resume`.
2. URL status is done; PDFs read from URLs (106) not done.
3. Continuous voice, three turns (107): first to cut.
4. HTTPS on, then one test from a phone (111).

## Round 3, Product → Brain, 29/11 night (answer to `handoff-brain-to-product-v3.md`)

Checked in the browser on the real model (`gemma4-31b`, only model loaded at the time), commit `471e3c5` on `product`:

- **Demande flow works end to end.** « Préparez ma demande pour le lot 3 de Ras El Morj Monastir » → `action.type = "demande"`, the card opens with lot, zone, gouvernorat, surface (16 154 m², same figure in the answer). Second turn « La société s'appelle Olea Sahel, une huilerie, 12 emplois » → the card gains société, activité, emplois (11-50); only investissement left, and Dalila asks for it. Confirm → « Mes demandes ». No error in the service log.
- **Front bug fixed (mine):** a zone/lot click while the promoteur space was open showed nothing (the space hid the zone panel). Now the click closes the space; the draft stays.
- **For you (agent / data), not front bugs:**
  1. Latency: about 13 s by `curl`, 25–30 s per turn in the browser for the two demande turns and one derja question. Same order as `docs/limites.md` (p95 18,7 s); worth a look before the pitch.
  2. « وين نجم نحل معصرة زيت في صفاقس؟ » → Dalila says no zone allows it and gives the AFI contact. Faithful to the tool: `zones_autorisant('huilerie', 'Sfax')` returns `zones: []`. Is that the zone-rules data (unverified rules, or « huilerie » not matched to the cahier's wording such as « huile d'olive », « trituration »)? Story 24's demo question depends on it.
- **Not verified:** continuous voice with a real mic (the browser pane has none; the consent modal and « Pas maintenant » work), the phone test (story 111). The `history` field for golden lines: not started, waiting for your shape.

## Round 4, Product → Brain, 29/11 (after `ee7090e`)

`main`, `brain` and `product` were all at `b2f0c57` when this was written; `uv run pytest tests scripts` gives 443 passed, 3 skipped. Every item of
`handoff-brain-to-product-v3.md` is done except the ones that need a person (real mic, phone test); `history` is yours (`cf0f7db`).

**Blocking for demo step 1 (SPEC « a zone where it is allowed proposed »): `zones_autorisant('huilerie')` returns `zones: []` for the whole
country**, not only Sfax. What the local database shows (checked with `dalila.tools.rules.conn()`):

- **Sfax has no rules at all.** None of the 23 cahiers des charges is for a Sfax zone (the 16 Sfax zones, `9309xx`/`9310xx`, have no row in
  `zone_rules`). The derja demo question « …في صفاقس » can only end at the AFI contact. Either change the demo question to a gouvernorat with
  a cahier (Nabeul has Korba) or ask the human for the Sfax cahiers.
- **Elsewhere, every rule that names huileries forbids them** (Mghira 02, Korba…). No rule says huileries are autorisées.
- **The one possible match is not reached:** Kébili zone `932128`, sous-zone UVa, page 81, lists « industries agro-alimentaires » as
  `autorisée` in its nomenclature table. It is `verifie: false`, and « huilerie » is not linked to that branch. Linking an activité to its
  branch (huilerie → agro-alimentaire), and deciding whether an unverified table row may be proposed, is matching in
  `dalila/ontology/zone_rules.py` and zone-rules data: yours. Product did not touch either.

Still open from round 3: latency (25–30 s per turn in the browser).

## Round 5, Product → Brain, 29/11 (answer to `handoff-brain-to-product-v4.md`)

Done (§4 items 2–3), on `product`: the new cards, alerts, « Ma voix » and the shared page brought to `DESIGN.md`, checked in the browser in
French, Arabic (RTL), at 375 px and in dark mode. Front bugs fixed: the comparison table pushed Dalila's column sideways (now scrolls in its
card); the reasoning path wrapped one word per line and showed « ontologie:dalila »; alert criteria had no units; the calibration dialog was
wider than the column and its Arabic sentence had its full stop on the wrong side; the shared page had an empty row; a missing `--ok` token.

**How it was checked:** not on the real 31B. The GPU had `dalila-12b-think` loaded (your sample gate), and a 31B call would have made
llama-swap swap it out. A scripted client drove your real `loop.run` and the real tools (search → `comparer_lots`, `pourquoi`,
`proposer_alerte`, `preparer_demande`), so the cards came from your `_card` over real tool results. The model's own choice of those tools
is not verified.

**For you (agent / ontology), not front bugs:**
1. ~~The ontology's labels are French in every language~~ **Done by Product at the human's request** (round 5b): the labels already
   existed in fr/en/ar; `pourquoi` now also returns `noms` (`{id: {fr, en, ar}}`, `dalila/ontology/__init__.py` `_noms`), and `_card`
   (`dalila/agent/loop.py`) adds `noms` to the « raisonnement » card, keyed by the shown name, so `chemin` keeps its shape. Tests in
   `tests/test_cards.py`. The front translates the five relations itself (`front/src/Cards.jsx` `REL`).
2. §4 item 1 (12B gate results in `docs/mesures.md` §5 / `docs/limites.md`): the `runs/` files are on your laptop, not on this machine.

**Not verified (needs a person):** 📎 a PDF business plan with the real model, « Ma voix » with a real mic, the QR code on a phone, the
phone test (story 111), the Tunisian XTTS voice (§4 item 4: nothing committed yet).

### Round 5b: the Tunisian voice (`4badd0d` on `brain`), merged into `product`

Merged as is; the suite is green (483 + the new tests). **Not heard on this machine**: the human chose not to download the 5.6 GB
`model.pth` (a pickle from an individual's repository) and CUDA PyTorch here. Checked with the real Piper engine and `AFI_TTS_TN=xtts` but no
model: a Tunisian answer is read by the Arabic voice with « lu en arabe standard » in 0.2–1 s, and the log says why. Whether the XTTS voice
sounds Tunisian and stays under ~3 s (handoff v4 §4 item 4) is still to be judged on the demo laptop.

## Round 6, Product → Brain, 29/11 (DALILA.pptx features, the human's request)

New Product tools (contract rows in SPEC, tests in `tests/test_v3_features.py`): `recommander_lots` (slides 7, 10: best lot per suitable zone with
its reasons; never a zone whose cahier forbids the activité), `comparer_regions` (slide 5), `demander_conseiller` (slide 12: the call-back
draft the visitor sends). Plus `GET /carte/depot`, `POST /carte/dossier/verifier`, `POST /carte/rappels`, `/agent-afi/rappels`.

**Touched in your files** (small, please review):
- `dalila/agent/toolspecs.py`: the three specs. Reword them as you like.
- `dalila/agent/loop.py`: `_card` now ranks cards (`CARD_RANK`: demande > rappel > recommandation > comparaison > regions > alerte >
  raisonnement; the old body is `_new_card`); `demander_conseiller` is in `UNTRUSTED` (the model's own summary must never make a figure
  « trusted »); **degraded mode**: on `Unavailable`, `_degraded()` answers a plain lot search from the database
  (`dalila/tools/fallback.py`, `source: "mode_degrade"`), otherwise the usual « agent indisponible ».

**For you:** the system prompt does not mention the new tools yet. Worth a line: « projet décrit + où s'installer → `recommander_lots` »,
« quelle région / avantages → `comparer_regions` », « parler à quelqu'un / question qui te dépasse → `demander_conseiller` ». Not checked
on the real model (GPU busy with your gate); checked with a scripted client over the real tools and data.

After the review (same round): rules are read per lot and sous-zone (a forbidding sous-zone is never proposed even when another allows
the activité); a commodité with no distance no longer breaks `recommander_lots`; the degraded mode answers only a lot search (not
« quels documents… »), reads one surface, the Arabic prefixes ب/في, never « تونس » as Tunis, and leaves arabizi to your « indisponible »
answer (`answer(message, lang, script)`); the rappel card's summary goes through `guards.bad_figures` (in `loop.py`, after the loop);
the open routes are rate-limited per address (`/carte/rappels` 5/h, `/carte/dossier/verifier` 6 per 10 min, 3 photos each), a handled
call-back erases the contact.

## Round 7, QA on the real model (29/11)

All features exercised on `gemma4-31b` through the web app: `docs/evaluations/qa-modele-reel-29-11.md`. The new tools are called by the
model even without prompt lines (recommander_lots 3×, comparer_regions 2×, demander_conseiller 1×). Product fixed a real bug (shared
SQLite connection across threads → wrong lot rows under load; `dalila/tools/_ctx.py`). For you: arabizi answer lost to the figures guard
once in two tries; the rappel summary pulls the signed-in promoteur's memory and lists Dalila's own questions as « questions sans
réponse »; the Korba answer lacks the sous-zone and an alternative zone.

## Round 8: dictation routing (your `RoutedSTT`, changed by Product at the human's request)

French dictated by the human came out in Arabic letters. Three changes in `dalila/voice/__init__.py`, measured in
`docs/evaluations/qa-modele-reel-29-11.md` (« Dictée ») on the human's 12 kept dictations and 120 held-out clips: (1) `_arabic`, neither
engine sure → the best Latin language is tried in parallel (`LATIN_TRY` 0.03) and kept if ≥ `latin_lp` and surer than Arabic; (2) under
`latin_sure`, Whisper's own words at ≥ `LATIN_CLEAR` (-0.4) keep the Latin language (your « en 0.7, -0.5 → tn » test still passes);
(3) `_whisper_ar`: one decode (temperature 0, `max_new_tokens` from the audio's length, no previous-text conditioning), a looping
output (compression ratio > 2.4) counts as unsure (-9). p95 on TunSwitchCS 10.6 s → 3.2 s; FLEURS MSA 28 → 30/30; derja unchanged in
total. Please re-run your bench and keep or adjust the thresholds.

## Round 9: the agent de l'AFI reads a conversation

`GET /agent-afi/conversations/{session}` joins your `turns` (question, language, understood, rating, comment) to Dalila's answers, which
Product now keeps in its own file (`AFI_CONVERSATIONS_DB`, default `data/cache/conversations.db`, gitignored), anonymised with your
`dalila.learning.anonymise.anonymise`. Nothing changed in your store. Worth knowing: `anonymise` removes phones, CIN, RNE, e-mails and self-introduced
names (« je m'appelle… », « esmi… »), not a name said otherwise (a « Mal compris » question still carries one from a dictation).
