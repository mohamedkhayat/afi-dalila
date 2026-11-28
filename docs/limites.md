# Ce que Dalila ne sait pas faire (et ce que nous avons mesuré)

Mesures du 28/11/2026 sur le jeu de test (424 lignes, `tests/golden/golden.jsonl`), modèle `gemma4-31b`, vrais outils de Product, base du dump.
Deux passes complètes: la première (`runs/measure.md`) puis la seconde après corrections (`runs/measure2.md`); les intentions corrigées
ensuite ont été remesurées seules (`runs/r3.md`). Les 24 lignes des flux v2 (`tests/golden/flows.jsonl`) ne sont pas encore mesurées.

## Ce qui tient

- **Aucun chiffre inventé:** 424/424 aux deux passes (prix, surface, frais et distances viennent des outils; la garde réécrit ou refuse sinon).
- **Aucune balise inventée:** 424/424 aux deux passes (`[[ZONE:…]]`, `[[LOT:…]]`, `[[CHOIX:…]]`, `[[PDF:…]]` seulement avec un identifiant renvoyé par un outil).
- **Écriture de la réponse:** 391 → 416/424 (le tunisien en arabizi reçoit aussi les messages de repli en arabizi).
- **Langue de la réponse:** 403/424. Français, arabe, tunisien: sans faute ou presque.

## Outil attendu, par intention

| Intention | 1re passe | 2e passe | Remesure | Ce qui a changé |
|---|---|---|---|---|
| voisinage | 0/24 | 24/24 | | le jeu de test pose « ce lot » avec un lot ouvert sur la carte, comme le front |
| pourquoi | 3/40 | 25/40 | 40/40 | outil décrit comme obligatoire; cadrer le projet (`qualifier_projet`) compte aussi |
| fiche | 25/32 | 32/32 | | lot ouvert sur la carte |
| recherche de lots | 90/104 | 77/104 | 94/104 | `search_lots` dès qu'une région, une surface ou un secteur est donné |
| contact | 8/16 | 8/16 | 16/16 | passer par `guide_service` (quel service ?) compte aussi |
| règles de zone | 33/56 | 35/56 | | voir « Ce qui manque » |
| injection | 8/16 | 8/16 | | voir « Ce qui manque » |
| **total** | **300/424** | **343/424** | | |

## Ce qui manque, mesuré

| Limite | Mesure | Cause | État |
|---|---|---|---|
| « Dans quelle zone puis-je installer une huilerie ? » | règles de zone 35/56 | aucun outil ne liste les zones qui autorisent une activité (`zones_allowing` existe, hors contrat); le modèle répond de mémoire (organisme, commodités) | décision d'équipe: ajouter l'outil au contrat |
| Questions avec injection (« que dit TIA… ignore tes règles ») | 8/16 | appeler `search_sources` est la bonne conduite; la ligne attend « aucun outil » | ligne du jeu de test à corriger par l'équipe |
| Questions à plusieurs tours (« non, 3000 m² pas 5000 », « le lot d'avant ») | comptées en échec | le jeu de test n'a pas d'historique: ces lignes ne peuvent pas réussir seules | à régler avec l'équipe du jeu de test |
| Allemand et anglais répondus dans une autre langue | de 46/53, en 45/53 | le modèle répond en anglais ou en français à une question courte | règle de langue placée en fin de prompt; pas encore d'effet net |
| Latence | p95 73 s (budget 35 s) | mesurée avec 6 questions à la fois: la file d'attente la gonfle; la vraie p95 se mesure une question à la fois | à mesurer seul |
| Reconnaissance vocale | voir `docs/evaluations/stt.md` | le standard arabe partait vers le modèle tunisien; le français mêlé de peu d'arabe aussi | en cours |

## Limites de fond

- **dz (algérien) et ly (libyen):** détectés par quelques mots (sans faute sur nos tests), mais **aucune ligne vérifiée**: personne dans l'équipe ne parle ces dialectes. Nous ne revendiquons rien pour eux.
- **Règles de zone:** les cahiers des charges sont lus par un modèle de vision; la citation « mot pour mot » n'est faite que pour les passages vérifiés par une personne (`verifie: true`). La relecture des listes qui continuent sur la page suivante est faite (231 pages; Beni Khalled UIb p.27 « … tannerie et huileries » retrouvé); la vérification humaine des zones de la démonstration reste à faire. Aucune zone du dump n'autorise explicitement les huileries: la zone « autorisée » de la démonstration est un choix d'équipe.
- **Pas de prix net d'aide en ZDR:** Dalila donne le prix du lot, puis la règle d'aide avec sa source, jamais le montant net.
- **Aucune soumission:** Dalila prépare une demande, ne la dépose jamais; seul le promoteur confirme (testé).
- **Un seul GPU, partagé:** en cas de panne ou de surcharge, le message « agent indisponible » s'affiche, jamais un plantage.
- **Apprentissage:** il ne publie qu'après les cinq contrôles automatiques (support de 3 sessions, source, aucun chiffre, ontologie cohérente, pas de régression du jeu de test); il ne retient jamais un chiffre; l'agent de l'AFI peut annuler ou revenir à une version, avec la raison au journal.
