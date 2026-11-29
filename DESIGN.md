# DESIGN: Dalila on AFI's next map

The design pass SPEC asks for before the first screen. The tokens below come from AFI's charte graphique; they live in `front/src/tokens.css`.

## Feel

Institutional and calm, like a land registry that has been redesigned by someone who cares: a lot of white, one strong brand colour, data in tabular figures, and one warm accent kept for what the visitor can act on (a zone, a lot, a choice). The map is the page; Dalila is a guest who knows the way, not a chat window that owns the screen.

## Layout

- **Desktop (≥ 960 px):** the map fills the viewport. A slim AFI banner on top (logo, « Agent de l'AFI » link, language switch). The zone panel slides in from the left over the map. Dalila is docked on the right (400 px), collapsible to a round button.
- **Tablet (600–959 px):** same, the dock is 360 px and the zone panel is a bottom sheet.
- **Phone (< 600 px):** the map, a floating Dalila button bottom-right; the widget opens full screen with a close button; the zone panel is a bottom sheet at 45 % height. Checked at 400 px.
- **Arabic:** `dir="rtl"` on the app, the dock moves to the left, the zone panel to the right, icons that point (arrows, send) mirror. Messages use `dir="auto"` so a French figure inside Arabic text stays readable.

## Tokens (from AFI's « Charte Graphique AFI »)

| Role | Token | Value (charte) |
|---|---|---|
| Brand, titles, Dalila's header | `--afi-brand` | bleu `#17598B` (C093 M062 J023 N005) |
| Brand light surface | `--afi-brand-50` | gris d'accompagnement `#E6E8F0` |
| Highlight line, Dalila button ring | `--afi-cyan` | `#04B4E3` |
| Action accent (tags, choices) | `--afi-accent` | orange `#E94E1B` |
| Lot disponible / non disponible | `--lot-*` | vert `#008D36` / gris `#A4B3B9`; réservé ocre `#CE651B`, enchères bleu `#0A6FA9` if the codes become known |
| Lines | `--line` | `#D4DFE4` |
| Titles | `--font-title` | Arial (« AFI », titles); Monotype Koufi Bold for Arabic titles when installed, Noto Kufi Arabic otherwise |
| Body | `--font` | system UI stack, Noto Naskh Arabic for Arabic |

The logo stays on white, unchanged and uncropped (charte « Les interdits »): on the banner it sits in a white box, also in dark mode. AFI's logo and the Dalila illustration come from the confidential folder through `front/scripts/afi_assets.py` and are never committed; placeholders show without them.

## Motion

- Map flights: `flyTo` 0.9 s with an ease-out; the arrived zone's marker pulses once.
- Chat: a message rises 6 px and fades in (180 ms); the answer is revealed progressively (about 60 characters per second, instant for `prefers-reduced-motion`); typing dots while the agent works.
- Panels: 220 ms slide. Everything respects `prefers-reduced-motion: reduce`.

## Tags in answers

| Tag | Looks like | Does |
|---|---|---|
| `[[ZONE:id]]` | a chip with the zone's name and a pin | flies the map there and opens the panel |
| `[[LOT:id]]` | a chip « Lot 12 » with a square | flies to the lot, outlines it, opens the panel on it |
| `[[CHOIX:label]]` | an outlined button | sends the label as the visitor's next message |
| `[[PDF:url]]` | a chip with a document icon | opens the file in a new tab |

An unknown id never becomes a chip: the guard is on the server, and the widget also shows plain text for a tag it cannot resolve.

## States (every one designed, none a raw error)

| State | What the visitor sees |
|---|---|
| Empty chat | the mascot, one welcome line, three suggested questions (one per demo intent) |
| Waiting | three pulsing dots in Dalila's bubble |
| Streaming | the answer revealed progressively, send disabled |
| Agent indisponible | a soft card: « Dalila est momentanément indisponible », the AFI contact, a Retry button |
| Network error | the same card with « Connexion perdue » and Retry |
| Voice unavailable | a one-line notice under the field; the typed path stays open |
| Mic consent | a modal, once per session: what is recorded, that audio is not kept, Allow / Not now |
| Empty map zone (no free lot) | « Aucun lot disponible pour le moment » with the AFI contact |
| Agent de l'AFI, empty tables | a neutral line per table (« Rien à signaler ») |

## Promoteur space (story 105)

- **Header button:** a person icon and « Se connecter » / « Mon espace promoteur »; filled icon once signed in, brand-tinted while the space is open (`aria-expanded`). Under 600 px only the round 44 px icon shows, named by its `aria-label`, so the banner keeps one line.
- **The space takes the zone panel's place** (same side, same sheet on phone). Opening a zone or lot from the map, a chat chip or a favourite closes it; a demande draft stays and is there again when the space reopens.
- **Demande draft card:** the brand-light card, figures in tabular digits (« 16 154 »), « À compléter » for what is missing, the « never submits » line, then **Confirmer ma demande** (primary, full width) above **Ignorer** (ghost). Signed out: a soft card asks to sign in instead of the confirm button.
- **Favourites:** rows like the lot list (44 px), an accent ★, the type in muted text, then the name. The ☆/★ toggle on the zone header and on the lot card's title line is named in words (« Ajouter aux favoris » / « Retirer des favoris ») with `aria-pressed`; accent when on.
- **Mes demandes:** each confirmed demande in a card, « ✓ Confirmée par vous » in the disponible green with the time in the visitor's own time zone and language (the service stores UTC).
- **Phone:** the sheet keeps 96 px at its end so the Dalila button never covers the last action.

## Accessibility

Real buttons with labels, focus rings in the accent, `aria-live="polite"` on the chat log, the transcript field editable, every spoken answer also text, 44 px touch targets, keyboard path for map markers (they are buttons in the panel list too).
