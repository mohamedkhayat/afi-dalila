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

## Dictée : du français écrit en arabe (29/11, 07:00–07:30)

**Symptôme (l'humain) :** « j'ai parlé en français mais il écrit le texte entendu en arabe ». Journal : trois dictées parties vers LinTO
(`linto (arabe 0.80…)`, `linto (arabe 0.93…)`, `linto (derja mêlé de fr)`).

**Causes, trouvées en rejouant les 12 dictées gardées (`AFI_STT_DEBUG_DIR`, local) :**
1. Français entendu comme de l'arabe (0,80–0,93), ni LinTO ni Whisper en arabe sûrs : la branche arabe retombait toujours sur LinTO.
2. Français entendu à 0,73–0,76 seulement (sous `latin_sure`), alors que Whisper en français était très sûr de ses mots (-0,19 à -0,25) :
   la confiance de Whisper n'était pas demandée, LinTO écrivait « je change آمنه … بوسيبل ».
3. Lenteur : Whisper, quand sa sortie boucle, refaisait jusqu'à 6 décodages à températures croissantes (10–14 s sur CPU).

**Corrections (`dalila/voice/__init__.py`, tests `tests/test_stt_routing.py`) :** (1) branche arabe incertaine : le français (ou l'anglais)
est essayé en parallèle et gardé s'il passe `latin_lp` et bat l'arabe ; (2) sous `latin_sure`, Whisper très sûr de ses mots
(`LATIN_CLEAR` = -0,4 ; derja mêlé de français mesuré à -0,84…-1,0) garde la langue latine ; (3) un seul décodage (température 0, longueur
plafonnée à la durée de l'audio), et une sortie qui boucle (taux de compression > 2,4) compte comme « pas sûre ».

| Mesure | Avant | Après |
|---|---|---|
| Vos 4 dictées en français | 2 en arabe (LinTO), 2 justes avec calibration | 4 justes, même sans calibration |
| Vos 6 dictées en derja | LinTO | LinTO |
| Temps sur vos 12 dictées (CPU) | jusqu'à 14,1 s | 3,0–3,5 s au plus |
| TunSwitchCS (30 clips, derja mêlé de français) | LinTO 27, fr 3 ; p95 10,6 s | LinTO 25, MSA 1, fr 4 ; p95 3,2 s |
| TunSwitchTO (30) | LinTO 25, MSA 4, en 1 | LinTO 25, MSA 5 |
| FLEURS fr (30) | fr 30 | fr 30 |
| FLEURS ar, MSA (30) | MSA 28, LinTO 2 | MSA 30 |

Les 4 clips TunSwitchCS envoyés en français contiennent beaucoup de français (2 à 9 mots latins dans la référence) et passent par la règle
existante (`latin_sure` 0,8, `latin_lp` -0,7), pas par la nouvelle : cas limite du derja mêlé de français, inchangé en nature.
Scripts (hors dépôt, dans le brouillon de la session) : rejouer les dictées gardées, minuter, compter le routage par jeu.

## Balayage avant la démo (29/11, matin)

- **« Analyser les nouvelles conversations »** : fonctionnait, mais bloquait la requête jusqu'à la fin (≈ 10 × 5–20 s) en affichant « lancée »,
  et un refus « GPU occupé » était perdu. Désormais en arrière-plan, une conversation à la fois (la règle GPU de Brain avant chacune), suivi
  sur la page (« Analyse en cours : 0 / 1 », barre, message de fin). Vérifié sur le vrai modèle : 11 conversations analysées.
- **Toutes les routes GET** du service (carte, lots, comparaison, QR, dépôt, voix, agent de l'AFI) : 200, < 0,02 s.
- **Les 11 onglets de l'agent de l'AFI** et **la carte en fr / en / ar** : aucune erreur dans la console, pas de défilement horizontal,
  droite-à-gauche juste en arabe.
- **Ajouté** : après une réponse en mode simplifié, « Réessayer avec l'assistant complet ».
- **Non vérifié** : le service worker des tuiles hors ligne ne s'enregistre pas dans le navigateur intégré de l'application (le serveur sert
  `sw.js` correctement) ; à vérifier dans Chrome ou sur le téléphone.
