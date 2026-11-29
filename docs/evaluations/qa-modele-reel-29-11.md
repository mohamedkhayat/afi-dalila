# QA sur le vrai modèle, 29/11 (Product)

Service `uvicorn dalila.api:create_app` sur le poste Product, base réelle (`dalila.db`), modèle `gemma4-31b` sur llama-swap (seul modèle
chargé ; le juge `d1-3b` n'a pas été appelé : « Analyser les conversations » non lancé pour ne pas charger un second modèle). Parcours
dans le navigateur (widget) et, pour quatre questions, par `POST /carte/chatbot` sur le même service. Commits : `16af06a` puis la
correction ci-dessous.

| Fonction | Question | Outils appelés | Résultat |
|---|---|---|---|
| Mode dégradé | « …huile d'olive, environ 3000 m² près de Sfax » pendant le chargement du modèle (délai 35 s dépassé) | — | ✅ 3 vrais lots de Sfax, avis « mode simplifié » |
| Lots recommandés | même question, modèle chargé | `recommander_lots` (2 étapes, 19 s) | ✅ carte : Ghriba Sfax, Jbeniana, Menzel Chekir (ZDR), chiffres = base |
| Régions (anglais) | « Which region gives me the best incentives for a textile factory? » | `comparer_regions` (21 s) | ✅ carte ; « zones qui autorisent » conforme à l'outil |
| Pourquoi | « J'ai un projet de pêche, à qui m'adresser ? » | `pourquoi` (6 s) | ✅ APIA, port, assainissement, carte « raisonnement » |
| Recherche + comparaison | « Des lots de 3000 m² à Sousse ? » puis « Compare les trois premiers lots » | `search_lots`, `comparer_lots` | ✅ carte et QR ; ❌ une mention « Lot · null » → **bogue corrigé** (voir plus bas) |
| Alerte | « Préviens-moi si un lot de 3000 m² se libère à Sousse » | `proposer_alerte` (7 s) | ✅ carte, 46 lots aujourd'hui |
| Demande | « Préparez ma demande pour le lot 3 de Ras El Morj Monastir » | `preparer_demande` | ✅ carte « Demande préparée · 4 informations à compléter » |
| Rappel | « Je voudrais parler à un conseiller de l'AFI » | `demander_conseiller` | ✅ carte, résumé et questions ; remarques pour Brain ci-dessous |
| Règles de zone | « Est-ce que je peux installer une huilerie à Korba ? » | 2 étapes | ✅ interdite, page 25, texte cité ; sans sous-zone ni zone de remplacement |
| Guide des services | « La banque me demande un papier pour mon prêt, que faut-il ? » | 2 étapes | ✅ attestation d'insertion d'hypothèque, pièces, 50 DT |
| Derja (arabe) | « نحب أرض باش نحل معصرة زيت قريب من نابل » | 4 étapes, `recommander_lots` | ✅ réponse en derja, carte ; Korba (huileries interdites) écartée |
| Arabizi | « n7eb 9at3a 3000 m2 9rib mel port fi Sfax, chnowa a7sen? » | `search_lots` | 🟡 1er essai : garde des chiffres → réponse de secours (contact) ; 2e essai : ✅ lots près du port, en arabizi |
| Document joint | plan d'affaires texte (conserverie de sardines, 4000 m², Mahdia ou Monastir) | `recommander_lots` | ✅ lots de Mahdia, chiffres de la base |
| Étude de projet | « Je voudrais faire une étude de mon projet de textile » | `etude_projet` | ✅ première des 10 questions |
| Comparaison (anglais) | « …compare Bizerte and Sousse for a 5000 m2 electronics plant? » | `comparer_regions`, `search_lots` | ✅ tableau conforme à l'outil |
| Mon espace | fiche par cas, vérification de 2 documents, rappel envoyé puis traité | — (sans modèle) | ✅ ZDR 13 éléments dont 3 à payer ; 2 fournis ; contact effacé une fois traité |

**Bogue trouvé et corrigé (Product) :** la connexion SQLite unique partagée par tous les fils du service renvoyait, sous charge (les
cartes de lots d'une réponse sont chargées en parallèle), la ligne d'un autre lot ou une erreur 500 : 3 réponses fausses sur 120
requêtes parallèles. Désormais une connexion par fil pour la base sur disque (`dalila/tools/_ctx.py`, tests `tests/test_db_threads.py`) :
300 sur 300 justes.

**Pour Brain (agent, pas le front) :**
1. Arabizi : la garde des chiffres a fait échouer une réponse sur deux à la même question (intermittent).
2. Rappel : le résumé reprend la mémoire du promoteur connecté (une session précédente : « pêche », « Sousse ») ; les « questions »
   listées sont celles de Dalila au visiteur, pas les questions restées sans réponse.
3. Korba : la réponse ne donne ni la sous-zone (UIb) ni une zone où l'activité est permise (parcours de démonstration, étape 1).

**Non vérifié :** la voix (micro et lecture) sur le vrai modèle, l'analyse des conversations (juge), le téléphone.
