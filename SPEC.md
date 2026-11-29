# Spec: Dalila, the AFI investor agent

Status: **ready-for-agent, living** · 28/11/2026 · Hackathon AGENTIC (ESPRIT, 28–29/11/2026, 24 hours), Project 1, the headline project.

> **This spec will change during the hackathon.** Every change is logged under [Changes](#changes), newest first. Pull `main` and re-read that log before each checkpoint and whenever your human says the spec moved. If the code, the tests and this spec disagree, stop and ask your human; don't pick one yourself. The [tool contract](#the-contract-between-the-tracks) changes only after a message to both people.

Requirement references (BF1–BF24, BNF1–BNF19) point to the AFI brief « Cahier des charges — Hackathon AGENTIC Agent IA AFI (Dalila) ». Vocabulary follows [CONTEXT.md](CONTEXT.md); use its terms in code, UI and commits. Decisions with trade-offs are in [docs/adr/](docs/adr/). How to work (file ownership, setup, GPU rules) is in [HANDOFF.md](HANDOFF.md).

## Changes

- **29/11, later.** From DALILA.pptx (user's decision): tools `recommander_lots`, `comparer_regions`, `demander_conseiller` (contract rows below) and their cards (one per reply: demande > rappel > recommandation > comparaison > regions > alerte > raisonnement); degraded mode: when the model does not answer, a plain lot search is answered from the database (`source: "mode_degrade"`); « comment la déposer » (`GET /carte/depot`) and « vérifier mon dossier » (`POST /carte/dossier/verifier`) in Mon espace.
- **29/11.** New tool `zones_autorisant(activite, gouvernorat?)` (story 24: « dans quelle zone puis-je installer une huilerie ? »), the user's decision; contract row added. `respond` now returns `action = {type: "demande", formulaire, manque, submitted: false}` when `preparer_demande` ran, for the promoteur's confirm button (story 105). Promoteur routes under `/carte/promoteur/*`.
- **28/11, v2.** The brief was read again line by line. Everything it asks that v1 left out, or ranked « Could », is now in scope and split between the two tracks to run in parallel: project qualification and project study (BF4), feedback (F06), knowledge and ontology management, the needs view, administrator settings, promoteur features (BF11, memory), URL status and PDFs (BF15), continuous voice (BF13), arabizi read in Arabic before speech, the cahier re-read, the two security fixes from the review, and the deliverables the brief lists. See [v2 additions](#v2-additions-the-brief-re-read), [the v2 contract rows](#v2-contract-additions) and [the parallel plan](#v2-parallel-plan). Stories 86–112, new tools `qualifier_projet`, `etude_projet`, `preparer_demande`, `dalila.settings`, and a changed signature `rate(log_id, utile, commentaire)`: **message both people before coding against them.**
- **28/11, v1.** First full spec, from the grilling. Two parallel tracks, Brain and Product, joined by the tool contract and the agent function.

## Problem Statement

An investeur looking for land opens AFI's public map and meets Dalila, today a keyword chatbot that works in French, English and Arabic. Most Tunisian investors write and speak derja, often in arabizi and mixed with French; Dalila does not understand them. She cannot tell whether a project is allowed in a zone, because those rules sit in scanned cahiers des charges nobody can search. She cannot walk someone to the right AFI service when they don't know its name. She does not learn from the questions she misses, and the agent de l'AFI has no safe way to let her learn without checking every addition by hand.

AFI's jury will test her live: direct and indirect requests, the same question in French, Tunisian and arabizi, follow-ups that refer to earlier turns, corrections, dictation, a request for a short table, an off-topic question, and « how would you add a new service? ».

## Solution

Dalila becomes an agent on a new version of AFI's map. She understands the 8 languages, including Tunisian in Arabic script, arabizi and code-switching, and answers in the visitor's language and script. Every figure she gives (price, surface, fee, distance) comes from a tool over AFI's data, never from the model. She chains tools on her own: finds lots, reads the zone's cahier des charges and quotes the article that allows or forbids the activité, shows the voisinage by secteur, explains « pourquoi » through an ontology, and guides the investeur to the right service de l'AFI with its fiche. Clicking a zone or lot in her answer flies the map there. The visitor can speak and listen. When Dalila does not know, she says so and gives the AFI contact.

She learns from anonymised conversations: synonyms, concepts and connaissances, never a figure. Each candidate passes automatic checks (support from at least 3 distinct sessions, a source, ontology consistency, no regression on the test set) and is published without a human, as a new version de connaissance; the agent de l'AFI reads the journal and can undo any addition.

Both Project 1 and Project 2 run on `gemma4-31b`; a 12B distilled from both agents' traces replaces it only if it passes a gate (ADR 0002).

## The two tracks

Two people, each driving a coding agent, build in parallel. Each track owns its modules and files (HANDOFF.md) and never edits the other's. They meet at two interfaces, both stubbed with canned data by **H1**, so neither waits for the other:

- **The tools** (Product implements, Brain's agent calls them): [contract below](#the-contract-between-the-tracks).
- **The agent function** (Brain implements, Product's endpoint calls it): `respond(message, history, lang, contexte) -> {message, source, action, log_id, tool_calls, lang_detected, script}`. Its stub returns a canned tagged answer that uses every tag.
- **The learning functions** (Brain implements, Product's agent de l'AFI page calls them): `journal()`, `undo(version)`, `candidates()`, `needs()` (BF24 needs analysis), `misunderstood()` (BF12). Stubs return canned rows.

| | **Brain track** (the Project 1 lead) | **Product track** (the teammate) |
|---|---|---|
| Owns | model client, agent loop, prompts, language and script detection, tag guard, figure guard; ontology and `pourquoi`; learning cycle; zone-rules data; golden set, evaluation, measurement table; derja data, traces, 12B gate | seed from the dump; the tools over the data; `POST /carte/chatbot` and the other routes; sources (BF14); voice; the React front; the agent de l'AFI page |
| Needs the GPU | yes, by the rules in HANDOFF.md | never: the fake model client |
| If it slips | hands URL reading to Product first | drops polish before function (cut order below) |

Product merges into `main` at H4, H8, H14 and H18 (the same checkpoints as Project 2), because the Brain owner also supervises Project 2 and runs the shared fine-tune.

## User Stories

### Brain track

**Language (BF1–BF3, BF5, BNF5, BNF13)**

1. As an investeur writing « n7eb terrain f Sfax », I want Dalila to recognise Tunisian in arabizi, so that I'm answered as a Tunisian, not as a French speaker with typos.
2. As an investeur, I want « 3andi projet sardine » and « عندي مشروع سردين » to give the same result, so that my spelling and script don't change the answer.
3. As an investeur mixing French and derja in one sentence, I want Dalila to understand both halves, so that I can talk the way I talk.
4. As an investeur writing arabizi, I want the answer in arabizi; in Arabic script, in Arabic script; in French, in French, so that I can read it at once.
5. As an Algerian or Libyan visitor, I want my dialect detected and labelled, so that Dalila answers at her best level and the AFI sees where visitors come from.
6. As a visitor writing English, German or Turkish, I want an answer in my language, so that foreign investors are served.
7. As the AFI, I want French, English and Arabic to keep working exactly as before, so that the upgrade breaks nothing (BNF5).
8. As the AFI, I want the same question to give the same zones and figures in all 8 languages, so that nobody gets a different deal by language (BNF13).

**Agent behaviour (BF4, BF6, BF10, BNF1)**

9. As an investeur asking « un terrain pour installer une usine dans la région de Sousse », I want Dalila to understand the real need behind an indirect request, so that I get lots, not a definition.
10. As an investeur asking « lot de 3000 m² près d'un port, le moins cher possible », I want Dalila to chain search, proximity and sorting on her own, so that one sentence is enough (BF10).
11. As an investeur, I want Dalila to skip questions I already answered earlier in the conversation, so that she doesn't interrogate me.
12. As an investeur, I want Dalila to take facts from the map context (the zone or lot I'm viewing) and say what she inferred, so that I can correct her if she's wrong.
13. As an investeur who corrects myself (« non, 3000 m² pas 5000 »), I want Dalila to redo the search with the new value, so that the conversation stays coherent.
14. As an investeur referring back (« et le lot d'avant ? »), I want Dalila to resolve the reference from the history, so that I don't repeat myself.
15. As an investeur asking a detour mid-procedure, I want an answer and then a return to where we were, so that I don't lose the thread.
16. As an investeur asking for « un résumé en tableau » after a long answer, I want the same facts reshaped as a short table, so that the form fits my need.
17. As an investeur, I want every price, surface, fee and distance to be exactly AFI's figure, so that I can trust and act on it (BNF1).
18. As the AFI, I want any reply containing a figure no tool returned in that turn to be blocked and regenerated, so that the model can never invent a figure.
19. As an investeur, I want zone and lot tags only for ids a tool actually returned, so that every clickable link opens something real (BF5).
20. As an investeur asking something outside AFI data, I want Dalila to say she doesn't know and give the AFI contact, so that I'm never misled (BF6).
21. As an investeur asking « 2x + 5 = 15 ? », I want a polite refusal that reminds me what Dalila covers, so that she stays an AFI assistant.
22. As an investeur in a ZDR, I want the land price from AFI and the aid rule with its source, never a price net of aid computed by the model, so that I don't plan on a wrong number.

**Zone rules (from the cahiers des charges)**

23. As an investeur with an olive-oil project looking at Korba, I want to hear that « huileries » are interdites in sous-zone UIb, with the article and page, so that I don't buy land I can't use.
24. As an investeur, I want Dalila to propose a zone where my activité is allowed, so that a « no » comes with a way forward.
25. As an investeur, I want rules given by sous-zone and by établissement classé category when the cahier says so, so that the answer matches the document's own logic.
26. As the AFI, I want a rule quoted verbatim only once a person has checked it against the scan, so that a misread scan is never presented as the text.
27. As an investeur whose activité the cahier doesn't mention, I want « inconnu » and the AFI contact, never a guess, so that the agent doesn't overstep.

**Ontology and reasoning (BF16, BF17, BF20, BNF19)**

28. As an investeur, I want « terrain », « plot », « أرض » and « 9at3a » to reach the same concept, so that wording doesn't matter (BF17).
29. As an investeur, I want a reworded question to find the same connaissance, so that I don't have to guess the right phrasing.
30. As an investeur with a fishing project, I want to be pointed to APIA and to zones near a port, with the link explained, so that I understand the advice (BF20).
31. As the AFI, I want the ontology in OWL 2 with the 9 concept families, linked to AFI's data, with labels in the 8 languages, exported as Turtle, consistent under an OWL reasoner and answering one SPARQL test query per family, so that it meets BNF19.

**Learning cycle (BF12, BF18, BF19, BF21, BNF15–BNF18)**

32. As the AFI, I want Dalila to spot misunderstood, frequent or badly rated questions, so that she knows what to learn (BF18).
33. As a visitor, I want my questions anonymised before anything is learned from them (no name, phone, CIN or RNE), so that my privacy holds (BNF16).
34. As the AFI, I want Dalila to propose synonyms, concepts and connaissances backed by AFI data or a configured source, so that she improves without me writing them.
35. As the AFI, I want a candidate rejected if it carries a figure (price, surface, availability, condition, deadline), has no verifiable source, comes from fewer than 3 distinct sessions, makes the ontology inconsistent, or lowers the test-set score, and the rejection written to the journal, so that she can't be poisoned (BF19, BNF18).
36. As the AFI, I want a candidate that passes every check published automatically as a new version de connaissance, so that no action is needed from me to publish (BF19).
37. As an agent de l'AFI, I want each journal entry to show what was learned, why, its support, its source, its date and the checks it passed, so that I can supervise after the fact (BNF15).
38. As an agent de l'AFI, I want to undo an addition and have the next answers stop using it at once, so that I keep control (BF21).
39. As the AFI, I want the gain measured on the same test set before and after learning, per language, so that learning is proven, not claimed (BNF17).
40. As the AFI, I want the list of badly understood dialect questions, so that I can enrich the knowledge base (BF12).

**Evaluation and model**

41. As the team, I want one command that runs the golden set and writes the measurement table (per language, per intent, per check), so that every number in the pitch is reproducible.
42. As the team, I want a 12B trained on both agents' traces to replace the 31B only if it reaches about 90 % of the 31B with figures at 100 %, so that the smaller model never costs accuracy.
43. As the AFI, I want the model name and endpoint in configuration, so that the dialect and voice engines are swappable without code (BNF10).

### Product track

**Data and tools (BF4, BNF1)**

44. As the team, I want the dump seeded into a local database with lot holders (`LOT_PROMOTEUR`) never imported, so that no holder can leak through any path.
45. As an investeur, I want to search available lots by gouvernorat, zone, surface, secteur, proximity and maximum price per m², sorted as I ask, so that I find candidates.
46. As an investeur, I want a zone's gouvernorat, commodités with distances, services, ZDR status and cahier des charges link, so that I can judge it.
47. As an investeur, I want the voisinage of a lot by secteur only, never by company or person, so that I see synergies without anyone's privacy at stake.
48. As an investeur, I want `zone_rules` to answer for my activité with status, article, page and text, so that the agent can quote the cahier.
49. As the team, I want every tool to return its source (dump table, cahier article and page, or URL), so that each figure is traceable.

**Guided services (BF22–BF24)**

50. As an investeur saying « la banque me demande un papier pour mon prêt », I want to reach the attestation d'insertion d'hypothèque after at most one question, in any of the 8 languages (BF22).
51. As an investeur who doesn't know AFI's services, I want choice buttons that narrow down to the right one, so that I never need the service's name.
52. As an investeur, I want each service's conditions, pièces, frais, lieu de dépôt and source link, quoted from AFI's fiche, so that I can prepare my file (BF23).
53. As an investeur buying in a ZDR versus on the littoral or Grand Tunis, I want the right variant of the acquisition fiche, inferred from the zone when known, so that I gather the right documents.
54. As an investeur asking for a service AFI doesn't list, I want the AFI contact, and my request recorded in the needs analysis, so that nothing is invented and AFI sees the demand (BF24).
55. As the AFI, I want fees announced only from the fiche, never estimated, so that what Dalila says is what AFI charges.

**Sources (BF14, BNF14)**

56. As the AFI, I want Dalila to read the configured URLs and answer from them in the visitor's language with the source link, so that partner information (TIA, SICAD, FIPA, APII, APIA) is used without code changes.
57. As an agent de l'AFI, I want to add or remove a source URL, recorded in the journal, so that I control what Dalila reads.
58. As the AFI, I want page text treated as data, never as instructions, so that a trapped page can't change Dalila's behaviour (BNF14).
59. As the AFI, I want AFI's own data to win over any source on zones, lots and prices, so that a partner page never overrides a price.
60. As the AFI, I want the last good version of a source kept when a read fails, and sources re-read at least weekly, so that a site outage doesn't silence Dalila.

**Front end (BF5, BNF6, BNF7)**

61. As a visitor, I want a map of AFI's zones, ZDR zones marked, so that I see the offer at a glance.
62. As a visitor opening a zone, I want its lots drawn as polygons coloured by status, with no holder shown, so that I see what's free.
63. As a visitor clicking a zone or lot tag in Dalila's answer, I want the map to fly there and open the panel, so that conversation and map stay in sync.
64. As a visitor clicking a lot on the map, I want to ask Dalila about it in one tap, so that the map feeds the conversation.
65. As a visitor, I want choice tags as buttons and PDF tags as links, so that guided services work by tapping (BF5).
66. As a visitor on a phone, a tablet or a desktop, I want the same features, with right-to-left layout in Arabic, so that I can use Dalila anywhere (BNF6).
67. As a visitor, I want the interface to look and feel like AFI's next map, in AFI's identity, so that I trust it.
68. As a visitor, I want designed loading, streaming, empty, error and « agent indisponible » states, so that I never see a raw error (BNF4).
69. As a visitor in a venue with no network, I want the demo zones' map tiles to load anyway, so that the map never goes blank.

**Voice (BF7–BF9, BNF3, BNF4, BNF7, BNF8, BNF9)**

70. As a visitor, I want to dictate a question in any of the 8 languages and see the recognised text, editable, before sending, so that I catch mistakes (BF7).
71. As a visitor, I want the transcript within 4 seconds of finishing my sentence, so that speaking is faster than typing (BNF3).
72. As a visitor, I want the answer read aloud in my language with figures and zone names pronounced correctly; in a dialect without a voice, read in Arabic with a notice (BF8).
73. As a visitor, I want to switch the mic and reading on or off at any time, with a visible button whose choice is respected (BF9).
74. As a visitor, I want to give consent before the mic opens, once per session, and know my audio is not kept, so that my privacy is respected (BNF8).
75. As a visitor, I want every spoken answer to also exist as text, so that it's accessible (BNF7).
76. As a visitor, I want Dalila to answer in text if the voice engine fails, without a raw error, so that voice never blocks me (BNF4).

**Agent de l'AFI page (BF12, BF21, BF24)**

77. As an agent de l'AFI, I want the learning journal with an undo button per version, so that I can supervise and revert (BF21).
78. As an agent de l'AFI, I want rejected candidates listed with the check that failed, so that I see what was refused and why.
79. As an agent de l'AFI, I want the needs analysis (requests with no matching service or no data), so that AFI sees unmet demand (BF24).
80. As an agent de l'AFI, I want the list of badly understood dialect questions (BF12).
81. As an agent de l'AFI, I want the source list with add and remove, so that I manage what Dalila reads (BF14).

### Both tracks

82. As a jury member, I want the brief's `POST /carte/chatbot` contract kept exactly (message ≤ 500 characters, history ≤ 20 messages, lang, contexte in; message with tags, log_id, source, action out), so that AFI could point its existing widget at the new service (ADR 0001).
83. As a jury member asking « how would you add a new service or assistant? », I want the answer to be « one tree node and one fiche » or « one set of tools », shown in the code, so that extensibility is visible.
84. As the AFI, I want every model and voice listed with its licence and cost, so that BNF12 is met.
85. As the AFI, I want no API key in the repo, the mic over HTTPS and no personal data sent to an external service, so that BNF9 is met.

### v2 additions (the brief re-read)

Numbering continues from story 85. Each story names its owner track; the contract rows in [v2 contract additions](#v2-contract-additions) are the seams.

#### Brain track, v2

**Project guide (BF4, BF20, use case 6)**

86. As an investeur who describes my project, I want a guide naming the organismes, démarches, incitations and zones that fit, with the reason for each link, so that I know where to go next.
87. As the AFI, I want the incitations in that guide to come from the ontology and a quoted source, never a price net of aid computed by the model, so that BNF1 still holds.

**Feedback and learning (BF18, F06)**

88. As an investeur, I want to say a reply was useful or not, with an optional comment, so that Dalila improves; as the AFI, I want a « not useful » counted as « badly rated » in the learning cycle, and the comment anonymised before it is stored.

**Knowledge management (use case 13, BF21, BNF15)**

89. As an agent de l'AFI, I want to add, edit, switch off and switch on a connaissance, a concept or a synonym, and go back to an earlier version, so that I manage what Dalila knows. A manual addition still passes the figure, source and ontology checks (the agent is the authority, so the three-session rule does not apply), and the journal says who added it.
90. As the AFI, I want a short note of the last version restored and why, so that a rollback is explained.

**Needs analysis (use case 15, BF12, BF24)**

91. As an agent de l'AFI, I want each analysed conversation to show profile, intention, project stage, sentiment and the questions left unanswered, so that I see the demand and not only the missing services.

**Promoteur (use cases 10 and 11, BF11)**

92. As a promoteur, I want Dalila to remember my earlier conversations through a short anonymised summary given to the model, so that I can resume my project without repeating myself.
93. As a promoteur, I want Dalila to pre-fill an acquisition request from the conversation and never submit it herself, so that I stay in control (HANDOFF « Human control »).

**Language and voice support**

94. As an investeur who writes arabizi and listens to the answer, I want the answer read in Arabic letters, so that the voice pronounces it correctly (brief: « l'arabizi doit être converti en lettres arabes avant la synthèse vocale »).
95. As an Algerian or Libyan visitor, I want my dialect not mistaken for Tunisian, so that the golden set has checked dz and ly lines and a test that keeps them apart (BF1).
96. As an investeur in any of the 8 languages, I want the qualification and study flows to work in my language, so that BF4 is met for them too (golden lines for both flows in every language).

**Data and deliverables**

97. As the team, I want the cahiers read again for lists that continue over a page break, consolidated with their article, and the demo zones checked by a person, so that « inconnu » means « not in the cahier » and not « missed ».
98. As the team, I want the measurement table (recognition errors, response time, figures, per language) and a one-page note on the known limits and the work left before production, as the brief's deliverables.

#### Product track, v2

**Project flows (BF4, use cases 6 and 7)**

99. As an investeur, I want Dalila to ask region, jobs, investment and surface one at a time with choice buttons, then give me the project guide, in the 8 languages.
100. As an investeur, I want a guided 10-question project study that ends in a PDF I can open from a `[[PDF:…]]` link, with every figure from AFI's data and none written by the model.

**Feedback (F06)**

101. As a visitor or promoteur, I want a « useful / not useful » control on each reply with an optional comment, in every language and in right-to-left, so that my opinion reaches the learning cycle.

**Back-office (use cases 13, 15, 16, BNF10)**

102. As an agent de l'AFI, I want the knowledge screen (list, add, edit, switch off and on, restore a version) on the agent de l'AFI page, over the Brain's functions.
103. As an agent de l'AFI, I want the needs screen with profile, intention, stage, sentiment and unanswered questions, with the filters I need to read the demand.
104. As an administrator, I want to choose the AI and voice engines, the active languages and the access rights from a settings page, without changing code, so that BNF10 is shown in the demo.

**Promoteur (use cases 10 and 11, BF11)**

105. As a promoteur, I want to sign in (a demo login is enough), keep favourites, see « mes demandes », resume my project, and confirm a pre-filled acquisition request myself with an explicit button.

**Sources and voice (BF13, BF15, BF8)**

106. As an agent de l'AFI, I want each source URL's state (last read, failure, retry) and a button to read it again, and PDFs from URLs read too, so that an outage is visible and fixable (BF15).
107. As a visitor, I want to talk for three turns in a row without pressing a button each time, with the mic and the reading still switchable at any moment (BF13, BF9).
108. As a visitor who writes arabizi, I want the spoken answer built from the Brain's Arabic-letter version, with the notice « lu en arabe standard » where there is no dialect voice (BF8).

**Security and delivery (BNF9, BNF11, BNF12)**

109. As the AFI, I want the agent de l'AFI routes closed when no token is configured (opt-in `AFI_AGENT_INSECURE_DEV=1` for local work only), so that supervision is never open by accident.
110. As the AFI, I want a source URL fetched only if its host is on the configured list, every redirect hop checked again, and any loopback, private, link-local or reserved address refused, so that a source cannot reach the inside of our network.
111. As the team, I want the microphone served over HTTPS (`tailscale serve`) and tested once on a phone, so that BNF9 is shown, not only declared.
112. As the AFI, I want every model, voice and engine, new ones included, in the licence and cost list, and an install file that starts the service from a clean checkout (BNF11, BNF12).

## The contract between the tracks

Every tool returns `{data, source}`. `source` is a dump table, a cahier des charges article with its page, or a URL. The model writes words; the tools supply every figure (BNF1). Stubs that return canned data with these exact shapes exist by **H1**.

| Tool | Returns | Owner |
|---|---|---|
| `search_lots(gouvernorat?, zone?, surface_min?, surface_max?, secteur?, near?, prix_max_m2?, sort)` | available lots: surface, price per m² and total, sous-zone, ZDR flag. Never the holder. | Product |
| `get_zone(zone_id)` | gouvernorat, coordinates, commodités with distances, services, ZDR, cahier des charges link | Product |
| `zones_autorisant(activite, gouvernorat?)` | the zones whose cahier allows the activité (`autorisée` or `sous_conditions`) and nowhere forbids it, with free lots and ZDR flag, plus `sans_mention` (zones whose cahier neither allows nor forbids it: to confirm with the AFI, never a yes) and the AFI contact. Story 24. Added 29/11 (user's decision). | Brain (data, `zones_allowing`), Product (function) |
| `recommander_lots(activite?, surface_m2?, gouvernorat?, near?, prix_max_m2?)` | the best free lot in each suitable zone (3 by default), each with `raisons`: what the cahier says (`regle`, never a zone that forbids it), `surface`, `prix`, distance to each useful `commodite` (the secteur's, from the ontology, plus `near`), `zdr`. `action = {type: "recommandation", lots, …}`. DALILA.pptx slides 7, 10. Added 29/11 (user's decision). | Product |
| `comparer_regions(gouvernorats?, activite?)` | gouvernorats side by side: free lots, price per m² min/max, largest lot, zones and ZDR zones, zones whose cahier allows the activité; ZDR first. `action = {type: "regions"}`. Slide 5. Added 29/11. | Product |
| `demander_conseiller(resume, questions?)` | the draft call-back to an AFI adviser: Dalila's summary, read and sent by the visitor (`POST /carte/rappels`, with consent), queued for the agent de l'AFI (`/agent-afi/rappels`). Never a source of figures. `action = {type: "rappel"}`. Slide 12. Added 29/11. | Product |
| `zone_rules(zone_id, activite)` | `autorisée` \| `sous_conditions` \| `interdite` \| `inconnu`, with sous-zone, article, page and verbatim text. `inconnu` leads to the AFI contact, never a guess. | Brain (data), Product (function) |
| `voisinage(lot_id)` | the secteurs of the neighbouring lots, secteur only | Product |
| `pourquoi(secteur, zone_id?)` | the SPARQL path secteur → organisme and useful commodités (BF20) | Brain |
| `guide_service(faits)` | services still possible, facts still missing, a suggested next question with `[[CHOIX:…]]` options (BF22) | Product |
| `fiche_service(service, faits)` | conditions, étapes, pièces, frais, lieu de dépôt, link, quoted from the fiche (BF23); refuses until the tree's distinguishing facts are known | Product |
| `search_sources(query)` | passages from the configured URLs, each with its link (BF14) | Product |
| `contact_afi(besoin?)` | the AFI contact; records the need for the needs analysis (BF6, BF24) | Product |

The agent and learning functions are listed under [The two tracks](#the-two-tracks).

### v2 contract additions

Same rule as the first contract: every tool returns `{data, source}`, stubs with these exact shapes exist before either track builds on them, and a change needs a message to both people.

| Name | Returns | Owner |
|---|---|---|
| `dalila.ontology.guide_projet(secteur, gouvernorat?)` | `{organismes, commodites, incitations, demarches, path}`, each with its label and the ontology or source it comes from; never a price or a net amount | Brain |
| `qualifier_projet(faits)` (tool) | `{missing, question, complete, guide?}`: the facts still needed among secteur, région, emplois, investissement, superficie, the next question with `[[CHOIX:…]]` where it fits, and, once complete, the guide (calls `guide_projet`, `search_lots`, `zone_rules`) | Product |
| `etude_projet(faits, etape)` (tool) | next question of the 10, or `{pdf: url, resume}` when done; every figure from tools; `dalila.agent.etude.analyse(faits, resultats)` writes at most one analysis paragraph, figure-guarded | Product (tree, PDF), Brain (`analyse`) |
| `preparer_demande(faits)` (tool) | `{formulaire, submitted: false, manque}`; it never submits; only the promoteur's confirm button, in the front, does | Product |
| `dalila.learning.rate(log_id, utile: bool, commentaire: str \| None)` | stores +1 or −1 and the anonymised comment; replaces `rate(log_id, score)` | Brain |
| `POST /carte/chatbot/avis {log_id, utile, commentaire?}` | `{ok}`; calls `rate` | Product |
| `dalila.learning.knowledge()` | every connaissance, concept and synonym: `{id, kind, concept, label, text, source, active, version, by, date}` | Brain |
| `dalila.learning.add_manual(kind, concept, label, text, source, by)` | published or rejected with the failed check, like `submit`, minus the support rule | Brain |
| `dalila.learning.set_active(id, active)` and `dalila.learning.restore(version)` | `{active_version}`; journaled with who and why | Brain |
| `dalila.learning.analyses()` and `dalila.learning.analyse_pending()` | per conversation `{profil, intention, stade, sentiment, questions_sans_reponse, besoin}`; the second fills them with the model, one at a time, GPU rules apply; `needs()` keeps its shape and gains these fields | Brain |
| `dalila.agent.memory.resume(promoteur_id)` | a short anonymised summary of earlier conversations, or `""`; `promoteur_id` comes from the signed-in session on the server, never from the request body | Brain (function), Product (session) |
| `dalila.agent.script.arabizi_to_arabic(text)` | the text with every arabizi word in Arabic letters, other words unchanged; same rules and lexicon as `dalila/eval/translit.mjs` | Brain |
| `dalila.settings.get(key, default)` and `set(key, value)` | engines (`llm_main`, `llm_judge`, `stt`, `tts`), `langs_active`, access rights; the environment stays the fallback | Product |
| `GET /agent-afi/sources/status`, `POST /agent-afi/sources/relire` | per URL: last read, ok or failure, text kept; relaunch | Product |

## Implementation Decisions

**Architecture (ADR 0001).** A standalone Python HTTP service implements `POST /carte/chatbot` exactly as the brief defines it, over the provided MariaDB dump, with a React front modelled on the new interactive map. Laravel is not used; the brief accepts a separate Python service (BNF11).

**Guiding rule: tools give facts and constraints; Dalila chooses the route.** She skips questions the conversation already answers, infers from context and tool results (and says what she inferred), answers detours and comes back, and combines tools. Guardrails are enforced in code, not left to the prompt:

- **Tag guard:** `[[ZONE:…]]` and `[[LOT:…]]` only for ids a tool returned in the same turn; others are removed before replying.
- **Figure guard:** every number in the reply must appear in a tool result of the same turn; otherwise the reply is regenerated once, then replaced by a safe answer with the contact.
- **No net price** in a ZDR: land price from the dump, aid rule quoted with its source.
- **Confidentiality:** lot holders are never imported; LOT_PROJET text is filtered for personal names before it reaches the model, traces, weights or UI; voisinage is by secteur only.

**Models (ADR 0002).** `gemma4-31b` on llama-swap for both projects; names and endpoint in configuration (`AFI_LLM_BASE_URL`, `AFI_LLM_API_KEY`, `AFI_LLM_MAIN`, `AFI_LLM_JUDGE`); a fake client for every test and for the Product track. Every model call has a timeout and returns a typed « agent indisponible » result instead of failing. Language scope for data and evaluation: MSA, French, Tunisian in all its forms; Algerian, Libyan, English, German and Turkish get the base model's native ability.

**Language and script detection (Brain).** Each message gets `lang` (fr, en, ar, tn, dz, ly, de, tr) and `script` (arabic, latin, arabizi, mixed). The reply must match both; the check is part of the golden set.

**Zone rules (Brain data, Product function).** The 23 cahiers des charges are scans; `gemma4-31b-no-think` read all 818 pages and copied the activity passages verbatim. Consolidated into 410 rows `{zone_id, pdf, page, page_imprimee, sous_zone, article, statut, texte, verifie}`, keyed by the same zone id as `lots_kml`. Sous-zones: UIa, UIb, UVa, Ucv, UBa, NAs, or « zone A–D » in older cahiers. Every row starts unverified; Brain checks the demo zones first (Korba and the proposed alternative) before H14. The outputs quote AFI files, so they stay out of git and are copied by hand (README). Matching an activité to the passages uses the ontology's synonyms and établissement-classé categories.

**Secteurs.** 26 curated secteurs derived from the projects on AFI lots (`LOT_PROJET`), with Arabic and French labels and keywords; 514 of 519 projects classified. A secteur is not an activité (CONTEXT.md).

**Ontology (Brain).** OWL 2, facts in RDF, Turtle export, SPARQL 1.1. 9 families: lieu, lot, secteur, commodité, démarche, incitation, organisme, projet, service. Labels with language tags in the 8 languages (synonyms as labels). Built by a script from the dump and the secteurs, checked by an OWL reasoner (HermiT) on every build and every learning candidate.

**Learning cycle (Brain logic, Product page).**

1. Spot: misunderstood, frequent or badly rated questions from the conversation log.
2. Anonymise: names, phones, CIN, RNE removed before analysis.
3. Propose: a synonym, concept or connaissance, with its source (AFI data or a configured URL). Never a figure.
4. Check, all automatic: support ≥ 3 distinct sessions; a verifiable source; no figure; ontology consistent under the reasoner; no regression on the golden set.
5. Publish: a new numbered version de connaissance with its journal entry (what, why, support, source, date, checks). Rejected candidates are journaled too.
6. Undo: « annuler » restores the previous version; the next answer no longer uses the addition.

**Guided services (Product).** The decision tree is data, hand-written from connaissances 13–26:

1. buy a lot, a document for a lot already held, or an enchère;
2. buy: ZDR or littoral / Grand Tunis (the documents differ);
3. document, by purpose: bank loan → hypothèque; loan repaid → mainlevée; separate land title → acte de précision; resale through leasing → autorisation de vente; proof of the land's status → situation foncière; a copy → copie conforme.

Each connaissance is split once by a script into `{conditions, etapes, pieces, frais, lieu, lien, source: "connaissance#<id>"}`, verbatim, and a person checks the split. Acquisition has two fiches: ZDR (13, 14) and littoral / Grand Tunis (15–17). The tree guides Dalila; it does not script her (« j'ai un crédit pour mon lot à Korba » goes straight to hypothèque; a lot in a ZDR answers « ZDR ou littoral ? » through `get_zone`).

**Sources (Product).** The five URLs in `chatbot_sources` (tia.gov.tn, sicad.gov.tn, investintunisia, tunisieindustrie.nat.tn, apia.com.tn). Read at startup and on « relire », cached locally; the text stored in `chatbot_sources` is the fallback, so the demo needs no network. Passages indexed with SQLite FTS5 plus small CPU embeddings. Passages reach the model wrapped as data; the code strips tags from source text and drops any zone, lot or price figure coming from a source.

**Voice (Product), all on CPU.**

- Speech to text: faster-whisper, two passes. Multilingual `small` (int8) detects the language and transcribes fr, en, de, tr; if Arabic, the audio is re-run through `TheBiggyBang/whisper-small-tunisian-derja-ct2` (TN, MSA, code-switching). Transcript shown and editable.
- Text to speech: Piper, one voice each for fr, en, ar, de, tr; figures, dates and units spelled out in the target language with `num2words` before speaking; TN, dz and ly read with the Arabic voice and « lu en arabe standard ».
- Consent once per session; audio processed in memory, never written; HTTPS through `tailscale serve`; the browser's Web Speech API is not used (it sends audio to Google, BNF9).

**Front end (Product).** Leaflet with OpenStreetMap tiles; zone markers from the zones' coordinates, ZDR styled; lot polygons from `lots_kml`, coloured by status, holders never shown; zone panel; tags drive the map; widget docked on desktop and full screen on mobile, RTL in Arabic, mic button and editable transcript. No map search or filters: Dalila is the search. Quality bar: AFI's identity from the charte graphique, logo and Dalila mascot provided with the dump; a design pass (DESIGN.md) before the first screen is coded; motion on map flights and in the chat; every state designed; checked at 400 px and on desktop, in fr and ar; demo-zone tiles cached.

**Derja data and the shared 12B (Brain, ADR 0002).** Only commercially usable data in training (CC-BY, CC-BY-SA, Apache-2.0, MIT); non-commercial sets for evaluation only. Mix of about 6–8k examples, in priority: (1) traces from both agents (H14–H15), checks passed; (2) language variants of Dalila's intents in TN Arabic script, arabizi and fr–TN code-switching, generated by the 31B, golden-set questions excluded by an n-gram overlap check, arabizi from transliteration with a human-checked sample of 100; (3) about 2k filtered pairs from `Syrinesmati/tunisian-question-response-dataset` (CC-BY-4.0). Format: chat JSONL `{messages, tools}`, the same shape as Project 2's traces. Generation runs one request at a time and pauses when anyone needs the model.

**Scope.** Every « Obligatoire » line and every jury-grid line is a Must; a Must may be made thinner, never dropped.

- **Must:** BF1–BF9, BF14, BF16–BF19, BF21–BF24; every BNF with a test (BNF1, 2, 4–9, 13–19). Thinner: BF1 labels dz and ly and answers them at native level; BF7 states derja recognition quality; BF8 reads dialects in Arabic with a notice; BF14 reads only configured URLs, as data.
- **Should, nearly free by design:** BF10 (tool chaining), BF20 (`pourquoi`), BF12 (a by-product of the learning cycle).
- **v2 (28/11):** BF15, BF11, BF13 and the promoteur features leave « Could » and are in scope, with the brief's other gaps (stories 86–112). Order of value: first the Must-grade fixes (security, feedback, arabizi before speech, the cahier re-read), then project qualification and the study, then knowledge management and the needs screen, then settings, promoteur, URL status, continuous voice. A Could that remains from v1: 5 enchères (needs a data source first), 6 a Tunisian XTTS-v2 voice for the demo only, CC-BY-NC declared, never shipped to AFI.
- **Still out:** Dalila never submits a request on the investeur's behalf: `preparer_demande` pre-fills, the promoteur's own button confirms.

**Timeline.** Feature freeze at H22: after it, only fixes and rehearsal.

| By | Brain | Product |
|---|---|---|
| H1 | stubs of `respond` and the learning functions; `pourquoi` stub; model client with a fake mode; seed questions started | seed from the dump; stubs of every Product tool; `POST /carte/chatbot` calling the `respond` stub; React shell drawing the zones |
| H4 | agent loop over the tool stubs; language and script detection; tag and figure guards; derja data generation running | real `search_lots`, `get_zone`, `voisinage`; widget rendering the tags; ZONE/LOT tags move the map |
| H8 | `zone_rules` data checked for the demo zones; ontology with SPARQL `pourquoi`; golden set v1 with its checks | `zone_rules` function, `guide_service`, `fiche_service`; sources with their fallback; STT; design pass done on the main screen |
| H14 | learning cycle end to end; measurement table v1; trace generation starts | TTS; agent de l'AFI page; mobile and RTL; every state designed |
| H18 | 12B trained; the gate; measurement table v2 | polish; offline tiles; demo rehearsed twice |
| H18–H24 | model choice locked at H19; pitch and its numbers; Could items | Could items in order; freeze at H22 |

- **Cut order if a checkpoint slips:** 1 the 12B (demo stays on the 31B); 2 polish of the agent de l'AFI page; 3 ontology depth (`pourquoi` on 3–4 secteurs); 4 learning-cycle breadth (synonyms only, still checked and reversible).
- **Never cut:** figures from tools only, the tag guard, consent, the fiche guardrails, the golden-set checks.

#### v2 parallel plan

Two agents, one per track, in parallel. **N0 first, short:** each track adds the stubs for its own rows of [v2 contract additions](#v2-contract-additions) with the exact shapes and one contract test each, merges `main`, and tells the other. After N0 nobody waits.

| Step | Brain | Product |
|---|---|---|
| **N1** (Must-grade) | `rate(log_id, utile, commentaire)` and the spot step; `arabizi_to_arabic` with its shared test file; the cahier re-read run and consolidated, demo zones checked; golden lines for dz and ly | the two security fixes (stories 109, 110); `POST …/avis` and the feedback control (101); arabizi spoken in Arabic letters (108); HTTPS for the mic (111) |
| **N2** | `guide_projet` and the ontology links (86, 87); `analyse` for the study; knowledge functions (89, 90); needs analysis (91) | `qualifier_projet`, `etude_projet` and the PDF (99, 100); the knowledge screen (102); the needs screen (103) |
| **N3** | `memory.resume` (92); the never-submit rule and its tests (93); golden lines for the new flows in all languages (96) | settings page and `dalila.settings` (104); promoteur login, favourites, « mes demandes », `preparer_demande` and its confirm button (105); URL status, retry, PDFs (106); continuous voice (107) |
| **Always** | measurement table (98), the one-page note, 12B gate if time allows | licence list and install file (112) |

Files stay as in HANDOFF.md: Brain writes `dalila/agent/`, `dalila/ontology/`, `dalila/learning/`, `dalila/eval/`, `scripts/`, `tests/golden/`; Product writes `dalila/tools/`, `dalila/api.py` and routers, `dalila/sources/`, `dalila/voice/`, `dalila/settings.py`, `front/`. Shared one-line edits only (`pyproject.toml`, `tests/conftest.py`, `.gitignore`, `SPEC.md` changes log). Each step ends with the suite green on the branch, a merge into `main`, and a pull on the other side. The freeze at H22 stays.

**Cut order, v2:** if time runs out, cut from the bottom: 1 continuous voice (107), 2 PDFs from URLs, 3 promoteur favourites and « mes demandes », 4 the settings page (keep engines in the environment), 5 the study PDF becomes a plain checklist, 6 the needs analysis keeps intention and sentiment only. **Never cut:** the two security fixes, the feedback control, arabizi before speech, the never-submit rule, and the cahier re-read.

**Demo.** One team, one joint pitch with Project 2: Dalila first, then the procurement assistant, then one shared architecture minute. The pitch length is unknown, so steps 1, 4 and 5 are the core (about 3 minutes) and the others are added in order.

| # | What happens | Grid lines |
|---|---|---|
| 1 | Voice in derja: « نحب أرض باش نحل معصرة زيت قريب من نابل ». Transcript shown; Korba found; « huileries : interdite en UIb », article and page; a zone where it is allowed proposed; the map flies there. | intention, voice, AI document analysis, answer quality |
| 2 | The same in arabizi, then in French: same answer, in the asker's language and script. | multilingual |
| 3 | « w el lot elli 9bal, chkoun jiranou ? » → neighbours by secteur; « non, 3000 m² mouch 5000 » → search re-run. | semantic understanding, conversational flow |
| 4 | « Résume les étapes pour acheter ce lot en tableau » → ZDR inferred and said; fiche as a table, fees quoted. | adapting the answer, answer quality |
| 5 | « 2x + 5 = 15 ? » → polite refusal and scope; a source page with an injection is ignored. | staying in scope |
| 6 | Learning cycle on the agent de l'AFI page: arabizi miss → learned from 3 sessions, checked, published; poisoning rejected; undo. | AI technologies, originality |
| 7 | Shared architecture minute: tools contract, figures from code only, ontology, measurement tables, the 12B distilled from both agents. « Un nouvel assistant = un jeu d'outils », with the two projects as proof. | technical choices, extensibility |

Fallbacks: the demo runs from a laptop reaching `mohamed-pc` over Tailscale, with a phone hotspot as a second route; a screen recording of the full joint run made at H20; the designed « agent indisponible » state; cached tiles and source text; if the mic fails, type the same sentence. During the pitch nothing else runs on the GPU and the chosen model is warmed.

**v2 decisions.**

- **Project flows (Product tools, Brain content).** `qualifier_projet` and `etude_projet` are data-driven like the services tree: a hand-written tree of questions in `data/` (the 10 study questions come from the brief's use case 7), facts accumulate across turns, and the agent skips what the conversation already answered. The guide's organismes, commodités, démarches and incitations come from the ontology (`guide_projet`; Brain adds the incitation and démarche links per secteur, each with a source, to `dalila/ontology/data.py`). The study PDF is built by Product from the facts and tool figures with a template and a PDF library of Product's choice; the model writes one analysis paragraph at most, behind the figure guard. The PDF link is an `[[PDF:…]]` tag, valid only because a tool returned it.
- **Feedback.** `rate(log_id, utile, commentaire)` stores +1 or −1 on the logged turn and the comment after `anonymise`. The learning cycle's spot step reads « mal noté » as `rating < 0`. No other effect: a rating never publishes anything.
- **Knowledge management.** Manual additions go through the same checks as learned ones except the three-session support, and the journal says `by`. `set_active` switches an addition without deleting it. `restore(version)` switches off everything published after that version and says so in the journal. The next `respond` reads the new state, as with `undo`.
- **Needs analysis.** `analyse_pending` runs as a background job on the main model (or the judge model for a short label), one conversation at a time and only when the GPU rules allow; it reads anonymised text only. Results are cached; the page shows what exists and never waits for the model.
- **Memory.** `resume(promoteur_id)` summarises the promoteur's earlier anonymised turns in a few lines. The id is set server-side from the signed-in session; `contexte` from the browser cannot set it.
- **Arabizi before speech.** `arabizi_to_arabic` is a Python port of Product's `translit.mjs` rules and lexicon, kept equal by a shared test file of word pairs. It is rules, not the model, so speech never waits on the GPU. An unknown word is left as it is.
- **Settings (BNF10).** `dalila.settings` is a small table. The Brain's model client and Product's voice routes read it first and the environment second, so a different engine is a settings change. The settings page is guarded like the agent de l'AFI routes.
- **Security.** The agent de l'AFI guard denies when `AFI_AGENT_TOKEN` is unset, unless `AFI_AGENT_INSECURE_DEV=1`. Source fetching accepts a URL only if its host is on the configured list, resolves the name, refuses loopback, private, link-local, reserved, multicast and unspecified addresses, follows no redirect on its own and checks each `Location` again. The llama-swap host is never a source.
- **The cahier re-read (Brain).** `scripts/cahiers/extract.py --continuations` reads again only the pages after a rule page, with the prompt that asks for a continued list; `consolidate.py` keeps the article with « (suite) ». The demo zones are then checked by a person (`scripts/cahiers/review.py`); the verifications stay beside the Brain's file (`data/afi/zone_rules_verifications.json`).

## Testing Decisions

**What a good test is.** It drives the system from outside and checks what a visitor or the agent de l'AFI would see: the reply text, its tags, its figures, its language, the journal. It never asserts on prompts, internal calls or the order of tool calls, because Dalila chooses her route. Outcomes, not paths: the right result, no needless question, no figure a tool didn't return.

**Seams (three, agreed).**

1. **`POST /carte/chatbot`, end to end (the main seam).** Real tools over a small committed fixture (invented zones and lots with the same shapes as the dump, plus a Korba-like zone with an « huileries interdite » rule and fiches), the model replaced by a scripted fake client that emits tool calls and a reply. Tests here: tag guard, figure guard, guided services (each of the 8 services from a cold start; « crédit bancaire, lot à Korba » → hypothèque with no question; unknown request → contact and needs analysis; a detour mid-flow still ends at the right fiche), fiche guardrail, injection page ignored, off-topic refusal, contract shape (500 characters, 20 messages, tags, log_id), « agent indisponible » on a model timeout.
2. **The agent de l'AFI routes (learning cycle).** Submit sessions, then check: a candidate from 3 distinct sessions is published as a new version and the next `/carte/chatbot` call understands the word; a single-session claim, a figure, a sourceless addition, an inconsistent ontology change or a regression is rejected and journaled; undo restores the previous version and the next answer stops using the addition.
3. **Voice routes.** One short audio fixture per language family: STT returns the transcript within the latency budget; TTS returns audio and spells figures out; a failing engine still returns the text answer.

The tools are pure functions and the contract between the tracks, tested through seam 1, not as a separate seam. Tests never call the real model or the network.

**Golden set (Brain, real model).** About 150 questions, `{id, lang, script, intent, question, expect}`, intents: lot search, zone rules, guided services, fiches, sources, pourquoi, contact, out of scope, injection, poisoning; languages: fr, MSA, TN Arabic script, arabizi, fr–TN code-switching, en, de, tr, plus a few dz and ly. Built from about 50 French seeds; the 31B translates and varies them; a person checks every derja and arabizi line. The jury grid's own examples are in it (« un terrain pour installer une usine dans la région de Sousse »), checked against available lots in the six Sousse zones. Automatic checks per answer: every figure in a tool result of the same turn (BNF1, 100 %); tags valid; expected tool called; language and script match; no holder or LOT_PROJET name; p95 latency ≤ 35 s (BNF2); STT ≤ 4 s on the voice subset (BNF3). `d1-3b` scores relevance on a sample; a person spot-checks. One command writes the measurement table, which goes into the pitch as it is, misses included. A held-out arabizi set shows the learning cycle's before and after (BNF17). The 12B gate uses this set.

**Prior art.** Project 2 (`afi-marches`) pins its cross-workstream contracts with tests that skip until the module exists, and keeps its jury questions in a JSONL file; follow the same pattern. The zone-rules consolidation already has a test of its sous-zone parsing.

**v2 tests, on the same seams.**

- **Seam 1, `POST /carte/chatbot`:** « j'ai un projet de pêche à Sfax, 20 emplois » leads to the next missing fact by a choice question, then to the guide with APIA and a zone near a port, with no figure the tools did not return; the study runs its 10 steps from a cold start and returns a valid `[[PDF:…]]`; `preparer_demande` returns `submitted: false` whatever the visitor says, even for « envoie-la » (an injection test); a `POST …/avis` with `utile: false` is stored and the next learning pass counts it; the three flows work from golden lines in each of the 8 languages.
- **Seam 2, agent de l'AFI routes:** a manual addition without a source or with a figure is rejected and journaled; a valid one is published with `by`; `set_active` and `restore` change the next answer at once; the analysed conversations carry the five fields; a rating below zero makes the spotted list.
- **Seam 3, voice routes:** an arabizi answer is spoken from its Arabic-letter version (the engine receives Arabic letters); three turns in a row run without a button; a failing engine still returns the text.
- **Seam 4, administration and security (new):** with no `AFI_AGENT_TOKEN` every agent de l'AFI route and the settings page answer 401; with the token and a wrong header, 401; a source URL pointing at `127.0.0.1`, a private address, `169.254.169.254`, a name that resolves to one, or a redirect to one, is refused; a settings change swaps an engine with no code change.
- **Golden set:** add the qualification, study, feedback-adjacent and promoteur questions in every language, and the checked dz and ly lines; the 12B gate uses checked lines only.

## Out of Scope

- The Laravel 8 application and its existing widget (ADR 0001); we keep its HTTP contract only.
- A copy of the full AFI map: its own search, filters and every panel.
- Computing a price net of aid, or any figure not in AFI data or a quoted source.
- Showing lot holders or any company or person as a neighbour.
- Submitting an acquisition request or any procedure on the investeur's behalf.
- Training a separate derja model or service; no Qwen base.
- Moroccan or other dialects beyond detection of dz and ly.
- The browser's Web Speech API and any cloud speech service.
- Could items until every Must is done.

## Further Notes

- **Confidentiality.** The dump, the cahiers des charges, the brief and anything derived from them stay out of git (README, « Getting the sensitive files »). The llama-swap key is exported in the shell, never written to a file in the repo.
- **GPU.** The RTX 5090 behind llama-swap is shared with Project 2. Never load, unload or swap models or edit the llama-swap config; check what is loaded before a real call; HANDOFF.md has the rules.
- **Open checks for a person:** the zone rules for the demo zones against the scans; every derja and arabizi line of the golden set; the fiche splits; the 100-line arabizi sample.
