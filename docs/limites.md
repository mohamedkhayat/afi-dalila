# Ce que Dalila ne sait pas faire (et ce que nous avons mesuré)

Mesures du 28/11/2026 sur le jeu de test (424 lignes, `tests/golden/golden.jsonl`), modèle `gemma4-31b`, vrais outils de Product, base du dump. Table complète: `runs/measure.md`. Les chiffres ci-dessous sont ceux de la **première** passe; les corrections faites depuis sont dites comme telles et ne sont pas encore remesurées.

## Ce qui tient

- **Aucun chiffre inventé:** 424/424 (prix, surface, frais et distances viennent des outils, la garde réécrit ou refuse sinon).
- **Aucune balise inventée:** 424/424 (`[[ZONE:…]]`, `[[LOT:…]]`, `[[CHOIX:…]]`, `[[PDF:…]]` seulement avec un identifiant renvoyé par un outil).
- **Langue de réponse:** 402/424. Français, arabe, tunisien en lettres arabes: sans faute.

## Ce qui manque, mesuré

| Limite | Mesure | Cause connue | État |
|---|---|---|---|
| Outil non appelé | 300/424 | « ce lot » sans lot choisi sur la carte; questions de suite sans historique; `pourquoi` répondu de mémoire | carte et description d'outil corrigées, à remesurer |
| Texte de repli dans la mauvaise écriture (tunisien en arabizi) | script 391/424 | les messages « indisponible » et « chiffre non vérifiable » étaient en lettres arabes | corrigé (versions arabizi), à remesurer |
| Allemand et anglais répondus dans une autre langue | de 44/53, en 46/53 | le modèle répond en anglais ou en français à une question courte ou à une correction | non corrigé |
| Latence | p95 61 s (budget 35 s) | mesurée avec 6 questions à la fois: la file d'attente la gonfle; la vraie p95 se mesure une question à la fois | à remesurer |
| Questions à plusieurs tours (« non, 3000 m² pas 5000 », « le lot d'avant ») | comptées en échec | le jeu de test n'a pas d'historique: ces lignes ne peuvent pas réussir seules | à régler avec l'équipe du jeu de test |

## Limites de fond

- **dz (algérien) et ly (libyen):** détectés par quelques mots (sans faute sur nos tests), mais **aucune ligne vérifiée**: personne dans l'équipe ne parle ces dialectes. Les chiffres par langue pour dz et ly sont indicatifs, nous ne revendiquons rien.
- **Règles de zone:** l'extraction des cahiers des charges est lue par un modèle de vision; la citation « mot pour mot » n'est faite que pour les passages vérifiés par une personne (`verifie: true`). La relecture des suites de listes (fin des listes d'activités interdites, sur la page suivante) est en cours; aucune zone du dump n'autorise explicitement les huileries, la zone « autorisée » de la démonstration est un choix d'équipe.
- **Pas de prix net d'aide en ZDR:** Dalila donne le prix du lot, puis la règle d'aide avec sa source, jamais le montant net.
- **Aucune soumission:** Dalila ne dépose aucune demande à la place de l'investisseur.
- **Un seul GPU, partagé:** le modèle principal et les mesures passent par la même machine; en cas de panne, le message « agent indisponible » s'affiche, jamais un plantage.
- **Apprentissage:** il ne publie qu'après les cinq contrôles automatiques (support de 3 sessions, source, aucun chiffre, ontologie cohérente, pas de régression du jeu de test); il ne retient jamais un chiffre; l'agent de l'AFI peut annuler.
