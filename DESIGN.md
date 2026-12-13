# DESIGN: Dalila on AFI's next map

The design pass SPEC asks for before the first screen. The colours come from AFI's charte graphique; they live in `front/src/index.css` as shadcn/ui tokens.

## Stack (12/12: shadcn redesign)

React 19, Vite 5, **Tailwind CSS v4** (`@tailwindcss/vite`) and **shadcn/ui** (new-york, JS, the unified `radix-ui` package), lucide-react icons, self-hosted IBM Plex Sans + IBM Plex Sans Arabic (`@fontsource`). Leaflet and KaTeX are unchanged. The shadcn primitives live in `front/src/components/ui/` (the same set as AFI Marchés, so the two apps of the joint pitch read as one family); Dalila's own small pieces (card with a head, folded section, facts list, soft notice, state pill, lot status, native select) are in `front/src/components/bits.jsx`; the AFI banner is `front/src/components/banner.jsx`. The staff page is loaded on demand (`#/agent`), so a visitor never downloads it. Dark mode follows the system (`prefers-color-scheme` toggles the `.dark` class); there is no switch to look for on a phone.

## Feel

Institutional and calm, like a land registry that has been redesigned by someone who cares: a lot of white, one strong brand colour (navy), data in tabular figures, and one warm accent (the charte orange, `action`) kept for what the visitor can act on or must not miss (a prepared demande, a ZDR, an unread tab, something to handle on the staff page). Cyan means Dalila is working. The map is the page; Dalila works beside it in her own column, showing what she did (her steps, the places she names as cards, the demande she prepared) rather than talking from a pop-up.

## Layout (29/11: the agent column)

- **Desktop (≥ 1024 px):** a slim AFI banner (56 px: logo on white, title, the language as a shadcn select, « Agent de l'AFI » as a ghost button). Under it, **Dalila's column** (440 px) on the inline-start side, and the map in all the rest, with its tools (basemap, 3D, recenter, legend) floating in the map's end corner. The column has four tabs: **Explorer** (the default: the investor's own search tool, see below), **Dalila** (the conversation, always mounted, so switching never loses a recording or an answer on its way), **the open zone** (appears once a zone is open; a lot opens its full sheet there) and **Mon espace**. On a phone only the active tab keeps its name; the others are icons. A tab that changed while the visitor looked elsewhere gets an orange dot. No floating button, no pop-up, no second panel over the map.
- **Tablet (640–1023 px):** the same, column 360 px.
- **Phone (< 640 px):** the map fills the screen; the column becomes a **sheet with three heights** (peek 188 px: tabs and composer; half 58 % of the space under the banner; full), rounded on top, with a drawn handle. The handle cycles them, a drag snaps them. A place opened from the map opens its tab at half height; a place named in Dalila's answer drops the sheet to peek so the map is seen moving. Map flights centre the place in what the sheet leaves visible. Checked at 375 px.
- **Who moves what:** a click on the map opens the zone tab. A click on a place in Dalila's answer moves the map and keeps the conversation (the zone tab gets its dot). « Demander à Dalila » in the zone tab returns to the conversation with the question sent.
- **Arabic:** `dir="rtl"`: the column is on the right, arrows mirror, messages and names use `dir="auto"` / `<bdi>`. No italic and no letter-spacing on Arabic (the letters join).

## Tokens (from AFI's « Charte Graphique AFI »)

Every colour is a CSS variable in `:root` and `.dark` (`front/src/index.css`), mapped to Tailwind with `@theme inline` (`bg-action`, `text-ok`, `bg-lot-free`…).

| Role | Token | Light (dark) |
|---|---|---|
| Brand, titles, primary buttons, the visitor's bubble | `--primary` | bleu charte `#17598B` (`#2F7BB6`) |
| Ground / cards | `--background` / `--card` | `#F3F6F9` / white (`#08131C` / `#0F1D28`) |
| Hover, selected row, toggles on | `--accent` / `--accent-foreground` | `#E8F1F8` / `#0F3F66` |
| Lines | `--border` | `#D4DFE4` (accompagnement C020 M008 J010) |
| Action accent: prepared demande, ZDR, unread dot, « à traiter » | `--action` / `--action-fg` / `--action-tint` | orange `#E94E1B` / `#B83E12` (AA as text) / `#FCE9E2` |
| Dalila at work (live step, sweep), cluster ring | `--cyan` | `#04B4E3` |
| Done (created, confirmed, « le moins cher ») | `--ok` / `--ok-tint` | `#17733A` (AA on white) / `#E3F1E7`; `#6FCF97` in dark |
| Lot disponible / réservé / enchères / attribué | `--lot-free` / `--lot-reserved` / `--lot-auction` / `--lot-taken` | vert `#008D36` / ocre `#CE651B` / bleu `#0A6FA9` / gris `#A4B3B9` |
| Recording | `--rec` | `#D92D20` |
| Staff sidebar | `--sidebar*` | deep navy `#0D2436`, white active text, orange active bar (as in AFI Marchés) |
| Type | `--font-sans` | IBM Plex Sans Variable + IBM Plex Sans Arabic, tabular figures on the whole body |

Radius 12 px for controls (`--radius`), 16 px for cards; pills and chips fully round. Cards are flat on a 1 px border; only what floats (popovers, dialogs, the phone sheet, the map key) casts `--shadow-float`. On dark, map tiles are dimmed (brightness 0.72) so the pins and lots stay the brightest thing.

Plex replaces the charte's Arial / Monotype Koufi on purpose: one matched Latin/Arabic family with real tabular figures, shared with AFI Marchés. The logo stays on white, unchanged and uncropped (charte « Les interdits »): on the banner it sits in a white box, also in dark mode. AFI's logo and the Dalila illustration come from the confidential folder through `front/scripts/afi_assets.py` and are never committed; placeholders show without them.

## Motion

- Map flights: MapLibre `flyTo` 1.8 s; the first view is the globe, then a 3.2 s flight onto Tunisia's zones (skipped with reduced motion). The open zone's point gets an orange ring.
- Conversation: each turn rises 6 px and fades in (240 ms, one authored ease-out). The whole answer appears at once (it arrives in one piece after 10–30 s: revealing it letter by letter only delayed it).
- While Dalila works: « Dalila travaille » with a running clock, the **steps she takes, live** (« Recherche des lots » ✓ → « Choix des meilleurs lots » ● …, from `POST /carte/chatbot/flux`), and a cyan line sweeping under it. The sheet: 300 ms height change. Everything respects `prefers-reduced-motion: reduce`.

## Icons

Lucide (ISC) through `front/src/icons.jsx`, which re-exports them under Dalila's own names (`Plot`, `Talk`, `Steps`, `Call`…), so every component reads in the product's words. Shadcn's default stroke (2 px). No emoji and no Unicode glyph stands for an icon: emoji render differently on every phone and could not be told apart (🗣 vs 🔊). Directional icons (arrows, « Tous les lots ») mirror in Arabic with the `flip` utility.

## The conversation (an agent at work, not a chat bubble)

- **Visitor turns:** a navy bubble (white text) on the end side, its end-bottom corner squared. **Dalila's turns:** no bubble; a reading column (`.answer`: 15 px, line height 1.62, at most 64 characters per line) under a small header: avatar, « Dalila », and **« 3 étapes »** (a round outlined chip with a chevron), which unfolds the tools she used in plain words (« Recherche des lots », « Règles du cahier des charges »…). The service sends tool names only (`etapes` in `/carte/chatbot`), never their arguments.
- **Rendering** (`front/src/markdown.js`, then `Rich.jsx`, no `innerHTML` except KaTeX's own escaped output): headings, bold, italic, inline code, safe `http(s)` links, bullet and numbered lists, tables with figure columns aligned on the end edge in tabular digits, and **LaTeX** inline (`$…$`, `\(…\)`) and on its own lines (`$$…$$`, `\[…\]`) through KaTeX (MIT, trust off). « $5 et $6 » is never read as math.

| Tag | Looks like | Does |
|---|---|---|
| `[[ZONE:id]]` | an underlined name with a pin, in the sentence; plus a card under the answer (name, governorate, free lots) | moves the map there; the zone tab gets its dot |
| `[[LOT:id]]` | an underlined « Lot 3 · Zone » with a plot icon; plus a card with the database's status, surface and price per m² | moves the map to the lot and outlines it |
| `[[CHOIX:a|b]]` | taken out of the sentence: a row of outlined reply buttons under the answer | sends the label as the visitor's next message (only on the last answer) |
| `[[PDF:url|label]]` | a file name with a document icon | opens the file in a new tab |

At most three cards per answer. A lot the service no longer knows is plain text, never a dead button.
- **A prepared demande** (`action.type = "demande"`) adds an orange-tinted card under the answer: « Demande préparée · 2 informations à compléter · Vérifier et confirmer ». It opens Mon espace; the conversation is never taken away while Dalila asks her next question.
- **Other answer cards** (one `action` per reply, all `CardBox`: a bordered card with a tinted head row (icon, title), never nested):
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

## Explorer (12/12: an investor's tool, not only a chatbot)

Every figure comes from the service's tools (`dalila.tools`), the same ones Dalila calls, through read-only routes: `/api/stats`, `/api/lots` (search_lots, with a ZDR filter), `/api/recommander` (recommander_lots), `/api/regions` (comparer_regions), `/api/lots/{id}/fiche`. No secteur and no holder reaches the map routes.

- **Hero:** a navy card with drawn contour lines: « Trouvez le terrain de votre usine », and four national figures (zones, free lots, free hectares, lowest price per m²).
- **Rechercher:** gouvernorat, sort, surface as chips (< 1 000 m² … > 2 ha), « près de » a port / highway / airport / station with a distance (10–80 km), max price per m², « ZDR seulement » (orange switch, with the APII note). Results as lot cards (lot and zone, ZDR tag, surface, price per m², total, the distance asked for) with a compare toggle; 30 at a time, « Afficher plus ». Unfiltered, the map stays clusters only; once filtered the results are orange points, and « Voir sur la carte » frames them. Without filters, « Zones avec le plus de lots disponibles » scroll sideways as cards with an availability bar.
- **Trouver mon lot:** activity (free text or chips), surface, budget per m², region, useful proximities; the answer is Dalila's own recommendation card (the zones whose cahier allows the activity, the best lot in each, its reasons), with the count of zones set aside because their cahier forbids it, « Comparer ces lots » and « Demander à Dalila ».
- **Régions:** the gouvernorats ranked (ZDR first), free lots as a green-to-cyan bar, price range, largest lot; a click searches that region.
- **Comparison tray:** up to 4 lots picked anywhere (explorer, zone list, lot sheet) float over the map (bottom on a desktop, under the map tools on a phone); « Comparer n lots » opens the comparison card in a dialog. Kept for the browser tab.

## Map (MapLibre GL)

- **Basemaps:** « Plan » (OpenFreeMap Positron, vector, no key), « Nuit » (OpenFreeMap Dark; the default in dark mode), « Satellite » (Esri World Imagery with place names), and an offline OpenStreetMap basemap chosen automatically without a network (the demo zones' prefetched tiles first). Vector labels follow the visitor's language (name:fr / name:en / name:ar, Arabic shaped by the RTL text plugin). Globe projection at low zoom. The service worker caches the tiles and fonts of every basemap.
- **Zones:** clustered navy points (white ring, cyan halo); a single zone has a translucent green bubble sized by its free lots, an orange ring when ZDR, its name from zoom 7. Hover card: name, gouvernorat, free lots. A cluster click zooms in.
- **Lots of the open zone:** filled in the charte's status colours, hover brightens, the selected lot has a heavy outline, numbers from zoom 15. **Relief 3D** (orange when on): available lots rise with their total price (scaled within the zone), the others stay flat; the camera tilts 55°.
- Dalila's recommendations and comparisons stay numbered orange marks; search results are orange points.

## Zone tab

- Header: the zone's name (brand, 24 px), governorate, ZDR badge, favourite star, share (link + QR, `#/zone/ID`).
- Three stat tiles (free / total lots, free hectares, lowest price per m²), « Demander à Dalila », « Cahier des charges » and « Plan de lotissement » when the database has them.
- A card with the status mix (stacked bar and counts), the sizes of the free lots (six-bucket histogram), and the access bars (port, highway, airport, station; green under 15 km, cyan under 40).
- **Lots:** « Disponibles | Tous », sort by number, surface or price, rows of 48 px with the compare toggle on free lots.
- **À proximité** and **Services** fold away with their count.

## Lot sheet

Opened from the map, a list, a result or a shared link (`#/lot/ID`): « Retour à la zone », star, share; zone, gouvernorat, sous-zone; « Lot 30 » with its status and ZDR; a navy price card (land price = surface × price per m², both from the AFI; « Prix non publié : à demander à l'AFI » when missing) with the surface (m² and ha) and the price per m²; the ZDR note; « Demander à Dalila », « Préparer ma demande », « Comparer »; the distances; the **budget simulator** (built footprint 10–80 %, the visitor's construction cost per m²; land from the AFI, construction labelled as the visitor's hypothesis, fees and aid excluded and said so); comparable free lots in the same gouvernorat (0.6–1.6 × the surface); « Comment la déposer » (the AFI fiche's pièces) folded.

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

Written for AFI staff who are not technicians, often older: plain words (no codes, no ids on screen), one task per page, every page says what it is for, every alert says what to do and has the button that does it. Small print is 13 px at least.

- **Access:** no code field in the page. When the server asks for one, a single sign-in screen (once per device; « Se déconnecter » in the sidebar forgets it). Without a code configured on the server, the screen says supervision is closed and how to open it.
- **Layout:** the navy sidebar of AFI Marchés, grouped as: Vue d'ensemble, Guide; **Ce que Dalila sait** (Connaissances, Contrôles); **Ce que disent les visiteurs** (Demandes de rappel, Conversations, Besoins, Mal compris); **Configuration** (Modèles, Sources, Réglages). One entry per job: no duplicate action in the header; a page with two views uses a switch inside the page, not two menu entries. Old links (« apprendre », « journal », « rejetes ») open the matching view of the page that took them over.
- **Vue d'ensemble:** first the **État de Dalila** card (checked now and every minute): « Tout fonctionne » (green), « N points à vérifier » (orange) or « Dalila ne répond plus normalement » (red), then each alert in words (what visitors get) with one button to the fixing page; « Détail des vérifications » unfolds every check (model and its provider, shared GPU, AFI data, sources, degraded answers over 7 days, understanding and ratings against the thresholds in Réglages). Then four figures, the visitors' activity (questions per day with the not-understood share, languages, ratings), and « À traiter ».
- **Every list and table:** a search box once it is longer than a page (accents, capitals and word order ignored; close spellings found, exact words first) and pages of 10–15 rows with « Précédent / Suivant ». No list scrolls forever.
- **Connaissances:** one page, two views. « Ce qu'elle sait » (the words and facts in use, deactivate or restore) and « Ce qui lui manque » (questions not understood or rated badly, unknown words that come back, each with « Apprendre », then the automatic learning: run now; the ontology proposes first without GPU, the model only for what is left and only if the GPU is free). Opens on « Ce qui lui manque » while she knows nothing yet. One primary action: « Lui apprendre quelque chose ». **Contrôles:** the five checks in plain words with how many additions each one stopped, then « Publié » (undo per version) and « Refusé » (the check that blocked it); a refusal appears once, under Refusé.
- **Apprendre (side sheet):** a word or a fact; the concept picked with the hybrid search (accents and close spellings forgiven); « D'où vient cette information ? » as three plain choices (du concept lui-même, de mon expertise signed with the person's name, d'une page partenaire found by search, never a menu of every page); « Vérifier » shows the five checks passed or blocked with the reason, and « Publier » stays off while a check blocks. Opened from « Connaissances », an inbox row, or a conversation turn.
- **Modèles:** the active provider and, for each role (principal: answers; juge: re-reads conversations and checks what is learned), its model, with « Essayer »; the providers (team llama-swap, Ollama, vLLM, OpenAI, OpenRouter…) with « Tester », « Utiliser », « Modifier », « Retirer ». Keys are typed once and never shown again (last four characters only).
- **Sources:** add « Tout le site » (read politely: robots.txt and its pause, sitemap first, same section only, a page budget) or « Une seule page ». The list shows each site's pages read; the log says in words what happened (Lue, Lecture impossible: the site is unreachable / the page no longer exists…).
- **Réglages:** four sections saved on their own: the AFI's contact details, voice and languages (choices in words), learning and sources (visitors needed before Dalila learns a word alone, how often sources are re-read, pages per site), alert thresholds.
- **Lire la conversation:** a side sheet, latest exchange first; a not-understood or badly rated turn offers « Apprendre de cette question ».

## Accessibility

Real buttons with labels, focus rings in the charte blue (`--ring`, 3 px, 50 %), `aria-live="polite"` on the chat log, the transcript field editable, every spoken answer also text, 44 px touch targets, keyboard path for map markers (they are buttons in the panel list too).
