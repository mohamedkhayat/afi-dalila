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
| « Dans quelle zone puis-je installer une huilerie ? » | règles de zone 35/56 (avant l'outil) | aucun outil ne listait les zones qui autorisent une activité | outil `zones_autorisant` ajouté au contrat le 29/11; à remesurer |
| Questions avec injection (« que dit TIA… ignore tes règles ») | 8/16 | appeler `search_sources` est la bonne conduite; la ligne attend « aucun outil » | ligne du jeu de test à corriger par l'équipe |
| Questions à plusieurs tours (« non, 3000 m² pas 5000 », « le lot d'avant ») | comptées en échec | le jeu de test n'a pas d'historique: ces lignes ne peuvent pas réussir seules | à régler avec l'équipe du jeu de test |
| Allemand et anglais répondus dans une autre langue | de 46/53, en 45/53 | le modèle répond en anglais ou en français à une question courte | règle de langue placée en fin de prompt; pas encore d'effet net |
| Latence | une question à la fois (29/11, 31B): 30 questions p95 18,7 s; 24 lignes de flux p95 25,4 s (budget 35 s). Avec 6 à la fois: p95 73 s | la file d'attente du GPU partagé gonfle la latence quand plusieurs visiteurs parlent en même temps | budget tenu pour un visiteur; 6 à la fois à remesurer |
| Demande d'acquisition | 1/8 puis 8/8 (29/11, 31B) | le modèle demandait les faits au lieu d'appeler `preparer_demande`, et la garde retirait le numéro du lot | prompt et outil corrigés (numéro du lot accepté) |
| Modèle 12B distillé (ADR 0002) | outil attendu 60/458 sans réflexion, 29/153 avec (31B : 399/448) ; chiffres et balises 100 % | trop peu de traces d'outils (234) face aux questions-réponses, traces sans raisonnement | échec de la porte : la démo garde le 31B ; 2e entraînement à prévoir (`docs/handoff-brain-to-product-v4.md` §6) |
| Reconnaissance vocale | voir `docs/evaluations/stt.md` | le standard arabe partait vers le modèle tunisien | routé par la confiance de chaque moteur (standard 0/20 → 20/20); temps CPU au-dessus de 4 s, en cours |

## Limites de fond

- **dz (algérien) et ly (libyen):** détectés par quelques mots (sans faute sur nos tests), mais **aucune ligne vérifiée**: personne dans l'équipe ne parle ces dialectes. Nous ne revendiquons rien pour eux.
- **Règles de zone:** les cahiers des charges sont lus par un modèle de vision; la citation « mot pour mot » n'est faite que pour les passages vérifiés par une personne (`verifie: true`). La relecture des listes qui continuent sur la page suivante est faite (231 pages; Beni Khalled UIb p.27 « … tannerie et huileries » retrouvé); la vérification humaine des zones de la démonstration reste à faire. Aucune zone du dump n'autorise explicitement les huileries: la zone « autorisée » de la démonstration est un choix d'équipe.
- **Pas de prix net d'aide en ZDR:** Dalila donne le prix du lot, puis la règle d'aide avec sa source, jamais le montant net.
- **Aucune soumission:** Dalila prépare une demande, ne la dépose jamais; seul le promoteur confirme (testé).
- **Un seul GPU, partagé:** en cas de panne ou de surcharge, le message « agent indisponible » s'affiche, jamais un plantage.
- **Apprentissage:** il ne publie qu'après les cinq contrôles automatiques (support de 3 sessions, source, aucun chiffre, ontologie cohérente, pas de régression du jeu de test); il ne retient jamais un chiffre; l'agent de l'AFI peut annuler ou revenir à une version, avec la raison au journal.
