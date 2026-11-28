# Dalila: domain glossary

Terms come from the AFI brief (« Cahier des charges — Hackathon AGENTIC Agent IA AFI (Dalila) ») and AFI's use-case deck (DALILA.pptx). Use them in code, UI and commits.

## People

- **Visiteur**: anyone using the public map, not signed in. Asks questions, searches zones and lots, gives feedback.
- **Promoteur**: a signed-in investor. Same as the visiteur, plus their requests, favourites, conversation memory and the acquisition request.
- **Investisseur**: the visiteur or promoteur seen through their project (the deck's personas: Sami, Laura, Hédi).
- **Agent de l'AFI**: AFI staff who supervise learning after the fact, manage knowledge and sources, and read the needs analysis. Never confused with "the agent" (Dalila).
- **Conseiller AFI**: the human Dalila hands over to when a question is beyond her.

## Land

- **Zone industrielle (zone)**: an AFI industrial estate in a gouvernorat, with its commodités, services and cahier des charges.
- **Lot**: a parcel in a zone, with a surface, a price per m² and a status (disponible, réservé, aux enchères…). Who holds a lot is never shown.
- **Cahier des charges de zone**: the zone's rules document: activities allowed and forbidden, conditions (rejets, nuisances, étude d'impact). Quoted by article, never paraphrased as fact.
- **Activité**: an activity as a zone's cahier des charges names it, allowed or forbidden, with its article. Fine-grained and in the document's own words.
- **Secteur**: one of about 25 curated families grouping activités (agroalimentaire, textile, pêche…), the level at which Dalila reasons and shows a lot's voisinage.
- **Commodité**: what a zone is near or connected to (port, aéroport, autoroute, gare, gaz, fibre, assainissement).
- **Voisinage**: the sectors of the lots around a lot (sector only), used for compatibility and synergies.
- **Enchère (vente aux enchères)**: a public sale of lots with a mise à prix and deposit dates.

## Advantages and procedures

- **Zone de développement régional (ZDR)**: a zone where state aid applies; in a ZDR the APII aid is deducted from the land price.
- **Incitation**: a subsidy or exemption a project may be eligible for, always from a source, never estimated by the model.
- **Service de l'AFI**: one of the AFI's procedures for an investor (acquisition, enchère, attestation de situation foncière, attestation d'insertion d'hypothèque, mainlevée, acte de précision, autorisation de vente, copie conforme).
- **Fiche de service**: a service's conditions, pièces, frais, lieu de dépôt and source link.
- **Lettre d'affectation**: the AFI's letter allocating a lot; in a ZDR the investor then has 4 months for pièces, paiement, piquetage and contrat.

## Dalila's knowledge

- **Connaissance**: an answer validated by the AFI (the knowledge base).
- **Source**: a configured URL whose text Dalila reads and quotes with its link; data, never instructions.
- **Concept**: a node of the ontology (9 families: lieu, lot, secteur, commodité, démarche, incitation, organisme, projet, service), with labels in each language.
- **Ajout candidat**: a synonym, concept or connaissance Dalila proposes to learn; published only after the automatic checks, and reversible.
