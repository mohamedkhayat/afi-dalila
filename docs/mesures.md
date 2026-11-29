# Tableau de mesures (livrable du cahier des charges, section VI.7)

Erreurs de reconnaissance vocale, temps de réponse et exactitude des chiffres, sur le jeu de test. Chaque nombre vient d'une commande
du dépôt ; les ratés sont gardés. Mesures du 29/11, modèle `gemma4-31b` (llama.cpp, GPU RTX 5090 partagé), sauf mention contraire.

## 1. Agent : exactitude, langues, outils (jeu de test complet, 448 questions)

Commande : `uv run python -m dalila.eval.run --workers 6 --out runs/measure3.md --json runs/measure3.json`

| Langue | Chiffres (BNF1) | Balises (BF5) | Bon outil | Langue de la réponse | Écriture | ≤ 35 s |
|---|---|---|---|---|---|---|
| Arabe standard | 56/56 | 56/56 | 50/56 | 56/56 | 56/56 | 24/56 |
| Allemand | 56/56 | 56/56 | 47/56 | 47/56 | 54/56 | 32/56 |
| Anglais | 56/56 | 56/56 | 51/56 | 50/56 | 55/56 | 37/56 |
| Français | 56/56 | 56/56 | 52/56 | 55/56 | 55/56 | 35/56 |
| Tunisien (lettres arabes, arabizi, mêlé) | 168/168 | 168/168 | 147/168 | 164/168 | 160/168 | 74/168 |
| Turc | 56/56 | 56/56 | 52/56 | 54/56 | 56/56 | 25/56 |
| **Total** | **448/448** | **448/448** | **399/448** | **426/448** | **436/448** | 227/448 |

La colonne « ≤ 35 s » de ce passage mesure 6 questions posées en même temps (file d'attente du GPU partagé) : voir la section 2.
Depuis ce passage : réécriture de la réponse quand elle change de langue, balises au format de l'AFI, outil `zones_autorisant`.

Par intention (même passage) : contact 16/16, injection 16/16, fiches 32/32 (bon outil), services guidés 67/72, hors périmètre 24/24,
recherche de lots 87/104, règles de zone 45/56 (47/56 une question à la fois avec `zones_autorisant`), `pourquoi` 35/40.

## 2. Temps de réponse (BNF2, budget 35 s)

| Mesure | p95 |
|---|---|
| Un visiteur à la fois, 30 questions | **18,7 s** |
| Flux qualification / étude / demande, 24 questions, un à la fois | 25,4 s |
| Règles de zone, 56 questions, un à la fois | 30,5 s |
| Six visiteurs en même temps, 448 questions | 73,2 s |

Au-delà d'un visiteur, l'attente vient de la file du GPU partagé avec le projet 2 ; le 12B distillé (ADR 0002) vise ce point.

## 3. Reconnaissance vocale (BNF3 : ≤ 4 s ; erreurs de mots)

**Vrais enregistrements** (un locuteur tunisien, 8 phrases par langue, `docs/evaluations/stt/real_recordings.py`) :

| Phrases | CPU (serveur de l'AFI, Whisper small) | GPU de démonstration (Whisper large-v3-turbo) | Temps p95 (GPU) |
|---|---|---|---|
| Français | 36,2 % | 15,9 % | 0,42 s |
| Anglais | 33,3 % | 19,0 % | 0,46 s |
| Arabe standard | 87,5 % | 53,6 % | 1,35 s |
| Tunisien | 68,1 % | 68,1 % | 0,86 s |
| Tunisien mêlé de français | 70,0 % | 68,0 % | 0,93 s |

**Corpus publics** (120 extraits : FLEURS arabe, MINDS-14 téléphone fr/en/de, TunSwitch tunisien ; CPU) : arabe standard 25,6 %,
tunisien 19,4 % et 21,6 %, allemand 30,8 %, anglais 30,6 %, français 37,7 % ; p95 2,6 à 4,4 s selon la langue
(`docs/evaluations/stt.md`).

Calibration par voix : le visiteur lit une phrase par langue (« Ma voix »), les seuils de sa session suivent sa voix.

## 4. Cohérence entre langues (BNF13) et conversation à plusieurs tours

- Même question traduite → mêmes premiers lots : mesuré à chaque passage du jeu de test (ligne « Mêmes lots dans toutes les langues »).
- 10 questions à plusieurs tours (corrections « non, 3000 m² pas 5000 », renvois « et à Sfax ? ») : contrôle « contexte » du jeu de test.

## 5. Modèle distillé 12B (ADR 0002)

Gemma 4 12B affiné en QLoRA sur 6 963 exemples (questions-réponses filtrées par le 31B en tunisien, arabe standard, marocain, français,
anglais, allemand, turc, et 234 traces réelles de l'agent). Porte : au moins 90 % du 31B sur les lignes vérifiées, chiffres et balises à
100 %. Résultat (29/11) : **échec, la démo garde le 31B.**

| Modèle | Lignes | Chiffres | Balises | Outil attendu | Langue | ≤ 35 s | Qualité (porte) |
|---|---|---|---|---|---|---|---|
| 31B (référence, réflexion) | 448 | 448/448 | 448/448 | 399/448 | 426/448 | 227/448 (p95 73 s, 6 à la fois) | 0,86 |
| 12B affiné, sans réflexion | 458 | 458/458 | 458/458 | 60/458 | 440/458 | 440/458 (p95 8,7 s) | 0,13 |
| 12B affiné, sans réflexion (153 lignes échantillon) | 153 | 153/153 | 153/153 | 20/153 | 147/153 | 146/153 | |
| 12B affiné, réflexion ≤ 2 048 jetons (mêmes 153 lignes) | 153 | 153/153 | 153/153 | 29/153 | 146/153 | 51/153 (p95 131 s) | 0,18 |

Le 12B ne s'invente rien (chiffres et balises à 100 %) mais n'appelle presque jamais d'outil : il répond de mémoire au lieu des données
de l'AFI. Cause : 234 traces d'outils contre 6 729 questions-réponses sans outil, et des traces sans le raisonnement du 31B.
