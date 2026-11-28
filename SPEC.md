# Spec: Dalila, the AFI investor agent

Status: **draft, grilling in progress** · 28/11/2026 · Hackathon AGENTIC (ESPRIT, 28–29/11/2026, 24 hours), Project 1, the headline project.

Requirement references (BF1–BF24, BNF1–BNF19) point to the AFI brief « Cahier des charges — Hackathon AGENTIC Agent IA AFI (Dalila) ». Vocabulary follows [CONTEXT.md](CONTEXT.md). Decisions with trade-offs are in [docs/adr/](docs/adr/). The rest of this spec is written once the grilling ends; until then only the sections below are agreed.

## Scope (agreed 28/11)

Two people, 24 hours. Every « Obligatoire » line of the brief and every line of the jury grid is a Must. A Must may be made thinner, never dropped.

- **Must:**
  - BF1–BF9;
  - BF14;
  - BF16–BF19 and BF21;
  - BF22–BF24;
  - every BNF that has a test (BNF1, 2, 4–9, 13–19);
  - the jury grid lines.

  How the thinner Musts are scoped:
  - **BF1:** detects and labels Algerian and Libyan. Dalila answers them only at the base model's native level (ADR 0002).
  - **BF7:** dictation in the 8 languages, with the recognised text shown before sending. Derja recognition quality is stated, not hidden.
  - **BF8:** answers read aloud in the visitor's language. A dialect without its own voice is read in Arabic, with a notice, as the brief allows.
  - **BF14:** only configured URLs are read, as data, never as instructions. AFI data wins on zones, lots and prices.
- **Should, kept because the design makes them nearly free:**
  - BF10, chaining tools for one request;
  - BF20, the « pourquoi » path from SPARQL, e.g. pêche → APIA and zones near a port;
  - BF12, the list of badly understood dialect questions, a by-product of the learning cycle.
- **Could, if time is left.** These stay on the list on purpose. Whoever finishes their Musts early picks from here, in this order, before polishing anything else:
  1. BF15: URL status for the agent de l'AFI (last read, failure, re-read) and reading PDFs from URLs.
  2. BF11: an acquisition request pre-filled from the conversation, never submitted without the promoteur's confirmation.
  3. BF13: continuous voice conversation, three turns without pressing the button.
  4. Promoteur features: favourites, « mes demandes », resuming a project.
  5. Enchères on the map and in answers. The dump has no enchère data, so this needs a source first.
