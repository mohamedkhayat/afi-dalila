# DESIGN: Dalila on AFI's next map

The design pass SPEC asks for before the first screen. **Open item:** the charte graphique, logo and mascot are in `Chatbot Dalila/` (confidential, not on the machine that wrote this). Everything below is built on tokens in `front/src/tokens.css`; when the charte is at hand, change that one file and swap `front/public/mascot.svg` and `front/public/logo.svg` (placeholders today).

## Feel

Institutional and calm, like a land registry that has been redesigned by someone who cares: a lot of white, one strong brand colour, data in tabular figures, and one warm accent kept for what the visitor can act on (a zone, a lot, a choice). The map is the page; Dalila is a guest who knows the way, not a chat window that owns the screen.

## Layout

- **Desktop (≥ 960 px):** the map fills the viewport. A slim AFI banner on top (logo, « Agent de l'AFI » link, language switch). The zone panel slides in from the left over the map. Dalila is docked on the right (400 px), collapsible to a round button.
- **Tablet (600–959 px):** same, the dock is 360 px and the zone panel is a bottom sheet.
- **Phone (< 600 px):** the map, a floating Dalila button bottom-right; the widget opens full screen with a close button; the zone panel is a bottom sheet at 45 % height. Checked at 400 px.
- **Arabic:** `dir="rtl"` on the app, the dock moves to the left, the zone panel to the right, icons that point (arrows, send) mirror. Messages use `dir="auto"` so a French figure inside Arabic text stays readable.

## Tokens (placeholders until the charte)

| Role | Token | Value |
|---|---|---|
| Brand | `--afi-brand` | deep teal `#0f5c63` |
| Brand, light surface | `--afi-brand-50` | `#e8f2f3` |
| Action accent (tags, choices) | `--afi-accent` | amber `#d9822b` |
| Lot disponible / réservé / aux enchères / attribué | `--lot-*` | green `#2e9d5b`, amber `#e0a82e`, violet `#7a5cc7`, grey `#8b95a1` |
| ZDR marker | `--zdr` | a double ring in the accent colour |
| Text, muted, line, surface | `--text`, `--muted`, `--line`, `--surface` | neutral greys; dark mode swaps them |
| Type | `--font` | system UI stack, Arabic falls to `Noto Naskh Arabic`/system; figures `font-variant-numeric: tabular-nums` |
| Radius, shadow | `--r`, `--shadow` | 14 px, one soft layered shadow |

Contrast: text on surface ≥ 7:1, accent used only on dark text or as an outline, never as text on white. Lot status is never colour alone: the panel list adds a text label.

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

## Accessibility

Real buttons with labels, focus rings in the accent, `aria-live="polite"` on the chat log, the transcript field editable, every spoken answer also text, 44 px touch targets, keyboard path for map markers (they are buttons in the panel list too).
