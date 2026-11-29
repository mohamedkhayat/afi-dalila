# DESIGN: Dalila on AFI's next map

The design pass SPEC asks for before the first screen. The tokens below come from AFI's charte graphique; they live in `front/src/tokens.css`.

## Feel

Institutional and calm, like a land registry that has been redesigned by someone who cares: a lot of white, one strong brand colour, data in tabular figures, and one warm accent kept for what the visitor can act on (a zone, a lot, a choice). The map is the page; Dalila works beside it in her own column, showing what she did (her steps, the places she names as cards, the demande she prepared) rather than talking from a pop-up.

## Layout (29/11: the agent column)

- **Desktop (≥ 960 px):** a slim AFI banner (logo, title, language, « Agent de l'AFI »). Under it, **Dalila's column** (440 px, `--col-w`) on the inline-start side, and the map in all the rest. The column has three tabs: **Dalila** (the conversation, always mounted, so switching never loses a recording or an answer on its way), **the open zone** (appears once a zone is open) and **Mon espace**. A tab that changed while the visitor looked elsewhere gets an orange dot. No floating button, no pop-up, no second panel over the map.
- **Tablet (600–959 px):** the same, column 360 px.
- **Phone (< 600 px):** the map fills the screen; the column becomes a **sheet with three heights** (peek 188 px: tabs and composer; half 58 %; full). The handle cycles them, a drag snaps them. A place opened from the map opens its tab at half height; a place named in Dalila's answer drops the sheet to peek so the map is seen moving. Map flights centre the place in what the sheet leaves visible. Checked at 375 px.
- **Who moves what:** a click on the map opens the zone tab. A click on a place in Dalila's answer moves the map and keeps the conversation (the zone tab gets its dot). « Demander à Dalila » in the zone tab returns to the conversation with the question sent.
- **Arabic:** `dir="rtl"`: the column is on the right, arrows mirror, messages and names use `dir="auto"` / `<bdi>`. No italic and no letter-spacing on Arabic (the letters join).

## Tokens (from AFI's « Charte Graphique AFI »)

| Role | Token | Value (charte) |
|---|---|---|
| Brand, titles, Dalila's header | `--afi-brand` | bleu `#17598B` (C093 M062 J023 N005) |
| Brand light surface | `--afi-brand-50` | gris d'accompagnement `#E6E8F0` |
| Highlight line, cluster ring, « working » sweep | `--afi-cyan` | `#04B4E3` |
| Action accent (stars, demande card, unread dot) | `--afi-accent` | orange `#E94E1B` |
| Accent as text | `--accent-text` | `#B83E12`, the charte orange darkened to pass 4.5:1 on white and on `--afi-accent-50` |
| Lot disponible / non disponible | `--lot-*` | vert `#008D36` / gris `#A4B3B9`; réservé ocre `#CE651B`, enchères bleu `#0A6FA9` if the codes become known |
| Done (created, confirmed) | `--ok` | `#17733A`, the charte green darkened for text (AA on white); `#6FCF97` in dark mode |
| Lines | `--line` | `#D4DFE4` |
| Titles | `--font-title` | Arial (« AFI », titles); Monotype Koufi Bold for Arabic titles when installed, Noto Kufi Arabic otherwise |
| Body | `--font` | system UI stack, Noto Naskh Arabic for Arabic |

The logo stays on white, unchanged and uncropped (charte « Les interdits »): on the banner it sits in a white box, also in dark mode. AFI's logo and the Dalila illustration come from the confidential folder through `front/scripts/afi_assets.py` and are never committed; placeholders show without them.

## Motion

- Map flights: `flyTo` 0.9 s with an ease-out; the open zone's pin becomes a ring so it never hides the lot picked.
- Conversation: each turn rises 6 px and fades in (240 ms, one authored ease-out). The whole answer appears at once (it arrives in one piece after 10–30 s: revealing it letter by letter only delayed it).
- While Dalila works: « Dalila travaille » with a running clock, the **steps she takes, live** (« Recherche des lots » ✓ → « Choix des meilleurs lots » ● …, from `POST /carte/chatbot/flux`), and a cyan line sweeping under it. The sheet: 300 ms height change. Everything respects `prefers-reduced-motion: reduce`.

## Icons

One drawn set in `front/src/icons.jsx` (Lucide paths, ISC; 24 px grid, 1.75 stroke). No emoji and no Unicode glyph stands for an icon: emoji render differently on every phone and could not be told apart (🗣 vs 🔊).

## The conversation (an agent at work, not a chat bubble)

- **Visitor turns:** a brand-light bubble on the end side. **Dalila's turns:** no bubble; a reading column (15 px, line height 1.6, at most 64 characters per line) under a small header: avatar, « Dalila », and **« 3 étapes »**, which unfolds the tools she used in plain words (« Recherche des lots », « Règles du cahier des charges »…). The service sends tool names only (`etapes` in `/carte/chatbot`), never their arguments.
- **Rendering** (`front/src/markdown.js`, then `Rich.jsx`, no `innerHTML` except KaTeX's own escaped output): headings, bold, italic, inline code, safe `http(s)` links, bullet and numbered lists, tables with figure columns aligned on the end edge in tabular digits, and **LaTeX** inline (`$…$`, `\(…\)`) and on its own lines (`$$…$$`, `\[…\]`) through KaTeX (MIT, trust off). « $5 et $6 » is never read as math.

| Tag | Looks like | Does |
|---|---|---|
| `[[ZONE:id]]` | an underlined name with a pin, in the sentence; plus a card under the answer (name, governorate, free lots) | moves the map there; the zone tab gets its dot |
| `[[LOT:id]]` | an underlined « Lot 3 · Zone » with a plot icon; plus a card with the database's status, surface and price per m² | moves the map to the lot and outlines it |
| `[[CHOIX:a|b]]` | taken out of the sentence: a row of outlined reply buttons under the answer | sends the label as the visitor's next message (only on the last answer) |
| `[[PDF:url|label]]` | a file name with a document icon | opens the file in a new tab |

At most three cards per answer. A lot the service no longer knows is plain text, never a dead button.
- **A prepared demande** (`action.type = "demande"`) adds an orange-tinted card under the answer: « Demande préparée · 2 informations à compléter · Vérifier et confirmer ». It opens Mon espace; the conversation is never taken away while Dalila asks her next question.
- **Other answer cards** (one `action` per reply, all bordered `.card` on the surface, never nested):
  - **Lot comparison** (`comparaison`): a table of 2–4 lots; it scrolls sideways inside the card, never pushes the column, and the row labels stay put while the lots scroll. « le moins cher » in `--ok`, « le plus grand » muted. « Ouvrir sur la carte » per lot; « Emporter sur mon téléphone » (phone icon) unfolds a QR code on a white quiet zone, also in dark mode. The shared page (`#/comparer`) is the same table under the AFI banner, without the map buttons, and « Ouvrir la carte ».
  - **« Pourquoi ce conseil »** (`raisonnement`): folded; open, one tinted row per step: **from** · arrow + relation (muted, cyan arrow, mirrored in Arabic) · **to**; a zone is a link with its distance. Every name (secteur, organisme, commodité) and relation reads in the visitor's language, from the ontology's own labels (« منتوجات البحر ← يتبع ← وكالة النهوض بالاستثمارات الفلاحية »); zone names stay as the database writes them; the source reads « l'ontologie des secteurs de Dalila », and an unknown source id is not shown.
  - **Proposed alert** (`alerte`): a bell, the criteria with their units (« Surface min. : 3 000 m² »), how many lots match today, « Créer l'alerte ». Done: « ✓ Alerte créée » in `--ok`.
- **Lots recommandés** (`recommandation`): numbered zones (rank in a brand disc), zone and gouvernorat, lot and sous-zone, surface and price on the end side; under each, its reasons as a list: a check (`--ok`) for what fits, an alert (accent) for what partly fits, a grey dot for what is unknown (« le cahier ne dit rien : à confirmer avec l'AFI »). « Voir sur la carte », « Préparer ma demande » (on the last answer only).
  - **Régions comparées** (`regions`): the comparison table's style; ZDR as « oui · 5/7 » in `--ok`; the ZDR aid sentence under it, its amount always « à confirmer auprès de l'APII ».
  - **Être rappelé** (`rappel`): Dalila's summary in an editable field, the unanswered questions, a phone or e-mail field, a consent checkbox the visitor ticks; nothing is sent without it. Sent: « ✓ Envoyé ».
- **Et ensuite ?** Under the last answer only, round outlined buttons decided from its card, never by the model: after recommended lots « Comparer ces lots » (answered by the service at once, with its comparison card) · « Pièces à fournir » (the acquisition fiche's checklist, at once) · « Préparer ma demande (lot n) » (asked to Dalila); after a comparison, the request and the pièces for the cheapest; after regions, their lots; after « pourquoi », lots for that project.
- **On the map:** the zones of a recommendation or a comparison get numbered accent marks (the card's numbers), the map frames them (above the phone's sheet); a mark opens its lot.
- **Mode simplifié** (model down): the answer starts with « Dalila répond en mode simplifié… », lists real lots as lot mentions (cards under it), and ends with « réessayez dans un instant ».
- **« Ma voix »** (calibration): a dialog inside the column (never wider than it); language chips (44 px, brand when chosen); per language its name, then the sentence to read isolated in its own direction (`<bdi dir>`), then « Lire ».
- **Context:** the open zone or lot shows above the field as « À propos de Lot 3 · Ras El Morj ✕ »; ✕ stops sending it to Dalila.

## Composer and voice

- One card: the field on top (grows to six lines), a toolbar under it in two groups: on the start side **Converser** and **Lecture** as labelled toggles (on: brand tint) and **Ma voix** as an icon (sliders, never a second microphone); on the end side, never wrapped and never out of the frame, the **document**, the **mic** and the **send** button (44 px, brand, an up arrow that never needs mirroring). Under 400 px of composer width the toggles keep only their icons (names in the tooltip and for screen readers).
- **The conversation is kept:** a reload finds it again (this browser tab); a signed-in promoteur finds it on another device (server, last 60 messages). « Nouvelle conversation » at the top of the log starts over and deletes it.
- **Dictation:** the field becomes a recording bar: ✕ Annuler (the audio is dropped, never sent), a red dot, « Je vous écoute », a level meter that follows the voice, a timer, ✓ Terminer. Then « Transcription… » in the field with a sweeping line, then the text in the field, caret at its end, and « Vérifiez le texte reconnu, corrigez-le si besoin, puis envoyez. »
- **Conversation (story 107):** the same bar without ✓ (silence ends the turn). The recognised text waits in the field for 3 s: « Envoi dans 3 s · Modifier ». Typing or Modifier stops the countdown; the visitor sends it themself and listening resumes after Dalila's answer. This keeps the consent's promise that the text can be read and corrected.
- **Consent:** a dialog once per session; focus on Autoriser, Esc and a click outside close it.

## States (every one designed, none a raw error)

| State | What the visitor sees |
|---|---|
| Empty conversation | the mascot, « Dalila », one welcome line, three starter questions as full-width rows with an arrow |
| Working | « Dalila travaille » with a running clock and a sweeping line |
| Agent indisponible | a soft card: « Dalila est momentanément indisponible », Retry, the AFI contact |
| Network error | the same card with « Connexion perdue » |
| Voice unavailable | a one-line notice above the composer; the typed path stays open |
| Empty map zone (no free lot) | « Aucun lot disponible pour le moment » with the AFI contact |
| Lot without a price in the dump | « — », never « 0 DT » |
| Agent de l'AFI, empty tables | a neutral line per table (« Rien à signaler ») |

## Zone tab

- Header: the zone's name (brand, 21 px), governorate, a ZDR badge, the favourite star; « 75 disponibles sur 80 »; one **Demander à Dalila**.
- A selected lot sits on top: « ‹ Tous les lots », « Lot 3 », its status, the star, surface / price per m² / total, **Demander à Dalila** and, for a free lot, **Préparer ma demande** (sends « Préparez ma demande pour le lot 3 de … » to Dalila).
- **Lots:** « Disponibles | Tous » (free lots first when there are any), sort by number, surface or price, the status legend, rows of 44 px with surface and price per m².
- **À proximité** and **Services** fold away with their count; facility types are translated; names are isolated (`<bdi>`) so « 0.8 km » stays after an Arabic name. The cahier des charges as a document row.

## Promoteur space (story 105)

- A tab of the column (« Se connecter » / « Mon espace »). Signed out: one sentence on what it is for (favourites, demandes Dalila prepares, confirmed by you), the demo identifier, the « no password, no personal data » note.
- **Demande draft:** an orange-tinted card titled « Lot 3 · Zone », what Dalila filled in, « À compléter » for the rest, the « never submits » line, **Confirmer ma demande** (primary) over **Ignorer**. Confirming the same content twice keeps one demande (server side).
- **Mes demandes:** one compact row each (lot and zone, « ✓ Confirmée par vous », local date and time); it unfolds to the fields and « Comment la déposer » (the AFI contact).
- **Préparer mon dossier** (Mon espace, before any demande): the promoteur picks the case (ZDR, or coast and Grand Tunis, as 40 px pill buttons), then the same fiche, checklist and dossier check as « Comment la déposer ».
- **Nouvelle alerte** (in Mes alertes): a small form (gouvernorat, surface min/max, price max per m², near a port/airport/highway/station); at least one criterion.
- **Comment la déposer** (in each confirmed demande), short on purpose: « 10 pièces à réunir · 3 montants à payer » with **Vérifier mes documents** (primary) beside it, one hint line, the pièces as a compact checklist by phase (a dot; after the check ✓ with the file's name, or ✕), the payments on one line, the fiche's conditions folded (« Conditions de l'AFI (7) »), then « Fiche officielle de l'AFI » and « Être rappelé par un conseiller » as two small links. All text is AFI's fiche, never rewritten.
- **Mes alertes:** one bordered row each, like a demande: bell, criteria with units, ✕ to delete; under it « Rien de nouveau » or the new lots as rows (number, zone, surface).
- **Favourites:** rows with a plot or pin icon, the type, the name, an accent star. The star on the zone header and the lot card is a drawn icon named in words (« Ajouter aux favoris » / « Retirer des favoris ») with `aria-pressed`.

## Agent de l'AFI (`#/agent`, staff only, French)

- **Layout:** the AFI banner (jeton field on the end side), then a side navigation (232 px) grouped by what the staff watch: **Vue d'ensemble**, **Guide de Dalila**; « Ce que Dalila apprend » (Journal, Connaissances, Candidats rejetés); « Ce que disent les visiteurs » (Conversations, Besoins, Mal compris); « Configuration » (Sources, Réglages). Each entry has a drawn icon and its count; the overview's count is the « à traiter » number, in the accent. Under 900 px the navigation becomes one scrolling row under the banner.
- **Vue d'ensemble** (the landing tab): « À traiter » lists only what waits for a person, most urgent first (sources in échec, questions mal comprises, besoins, conversations not analysed with an « Analyser » button, candidats rejetés), each with « Voir »; « Dalila en ce moment » (conversations, connaissances, sources, model, voice, languages) as a definition list; « Dernières publications »; a brand-tinted invitation to the guide.
- **Guide de Dalila:** what she does for an investisseur (eight capabilities, each with an example question that opens the map and asks it: `#/?q=…`), what she never does, what she consults, and how she learns in five steps under the staff's control. Only what is built is described.
- **Demandes de rappel:** one panel per request: « À rappeler » / « Traitée », date, the contact on the end side, Dalila's summary as the visitor sent it, the unanswered questions, « Marquer comme traitée ». A waiting call-back is the first « à traiter » item.
- **Every tab:** a title with its icon, one line saying what it is and when to act, then the content; an empty list is a dashed panel saying why it is empty and what fills it, never « Rien à signaler » alone. States are pills (`ok` green, `warn` accent, `off` grey); dates are local (« 29 nov. 2026, 05:30 »); ids in `code`.
- **Lire la conversation:** a side panel (560 px, full width on a phone) over the page, opened on the latest exchange: per exchange the time, language and script, « non comprise » when Dalila did not understand, the visitor's question in a brand-tinted bubble, Dalila's steps as pills, her answer as plain text (tags shown as the names behind them, markdown dropped), the visitor's 👍/👎 and comment. Esc or a click outside closes it.
- **Conversations:** a count line (« 4 conversations · 0 analysée · 4 en attente »), the analyse button in primary while some wait, filters only once values exist, « Pas encore analysée » instead of a row of dashes.
- **Sources:** failures first; name and address in one cell (address cut with an ellipsis, full on hover); a failure shows its last attempt and error under the date.

## Accessibility

Real buttons with labels, focus rings in the accent, `aria-live="polite"` on the chat log, the transcript field editable, every spoken answer also text, 44 px touch targets, keyboard path for map markers (they are buttons in the panel list too).
