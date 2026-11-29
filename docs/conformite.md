# Conformité au cahier des charges (Dalila, projet 1)

Chaque exigence du cahier des charges, ce qui la réalise dans le code, et comment elle est vérifiée. État au 29/11 au matin.
Légende : ✅ fait et vérifié · 🟡 fait, vérification partielle · ❌ non fait.

## Besoins fonctionnels

| Réf. | Besoin (priorité) | État | Où dans le code | Vérification |
|---|---|---|---|---|
| BF1 | Détecter la langue parmi 8, distinguer tunisien, algérien, libyen, arabe standard (Obligatoire) | ✅ | `dalila/agent/lang.py` | tests `tests/brain/test_lang*.py`; jeu de test : langue 426/448, écriture 436/448 |
| BF2 | Comprendre le tunisien mêlé de français, sans orthographe fixe (Obligatoire) | ✅ | ontologie (synonymes arabizi/arabe), `dalila/agent/script.py` (arabizi → arabe) | « 3andi projet sardine » = « عندي مشروع سردين » : test d'ontologie |
| BF3 | Répondre dans la langue et l'écriture du visiteur (Obligatoire) | ✅ | règle de langue en fin de prompt + réécriture unique si la réponse change de langue (`dalila/agent/loop.py`) | tests `tests/brain/test_reply_language.py`; arabizi → arabizi mesuré |
| BF4 | Fonctions existantes dans les 8 langues : terrain, proximité, qualification, procédure, étude (Obligatoire) | ✅ | outils `search_lots`, `get_zone`, `qualifier_projet`, `guide_service`, `fiche_service`, `etude_projet` | lignes du jeu de test dans chaque langue ; flux qualification/étude/demande 24/24 en langue |
| BF5 | Zones cliquables et boutons dans toutes les langues (Obligatoire) | ✅ | balises au format de l'AFI `[[ZONE:id:nom]]`, `[[LOT:id:nom]]`, `[[CHOIX:texte]]`, `[[PDF:url:libellé]]`; garde `dalila/agent/guards.py` | balises 448/448 ; test du format de l'AFI |
| BF6 | Dire quand l'information manque, orienter vers l'AFI (Obligatoire) | ✅ | outil `contact_afi`, statut « inconnu » des règles de zone | contact 16/16 |
| BF7 | Question à la voix dans les 8 langues, texte reconnu affiché (Obligatoire) | ✅ | `dalila/voice/` (Whisper + LinTO routés), `/voix/stt`; texte modifiable avant envoi | `docs/evaluations/stt.md` (bancs + 40 vrais enregistrements) |
| BF8 | Lecture à voix haute ; dialecte sans voix lu en arabe, signalé (Obligatoire) | 🟡 | Piper par langue, avis « lu en arabe standard », arabizi converti en lettres arabes avant lecture | voix arabe standard pour le tunisien (pas de voix tunisienne libre utilisable ; voir limites) |
| BF9 | Activer/couper micro et lecture à tout moment (Obligatoire) | ✅ | barre d'outils du widget (micro, « Converser », « Lire les réponses ») | démonstration |
| BF10 | Enchaîner plusieurs actions (Souhaité) | ✅ | boucle d'agent à outils (`dalila/agent/loop.py`) | « lot de 3000 m² près d'un port, moins cher » : recherche + tri en un tour |
| BF11 | Préparer une demande d'acquisition sans la déposer (Souhaité) | ✅ | `preparer_demande`, carte « demande » + bouton de confirmation du promoteur | demande 8/8 ; jamais de dépôt (test) |
| BF12 | Lister les questions en dialecte mal comprises (Souhaité) | ✅ | `dalila.learning.misunderstood`, page agent de l'AFI | tests |
| BF13 | Conversation vocale continue (Souhaité) | ✅ | « Converser » : écoute, arrêt au silence, envoi, lecture, nouvelle écoute | test du détecteur de silence ; essai réel à faire au micro |
| BF14 | Lire les URL de la configuration, répondre avec le lien (Obligatoire) | ✅ | `dalila/sources/`, outil `search_sources` | sources 23/24 ; données de l'AFI prioritaires |
| BF15 | État de chaque URL, relance, lecture des PDF (Souhaité) | ✅ | `sources.status`, relecture, `pdf_text` (pypdf) | tests |
| BF16 | Ontologie OWL/RDF, 9 familles, 8 langues (Obligatoire) | ✅ | `dalila/ontology/` (`dalila.ttl`, build, check HermiT) | 9 familles présentes, export Turtle, SPARQL par famille (tests) |
| BF17 | Compréhension par le sens, pas les mots-clés (Obligatoire) | ✅ | concepts de l'ontologie + recherche sémantique multilingue des passages | « terrain », « plot », « أرض », « 9at3a » → même concept (test) |
| BF18 | Apprendre des questions mal comprises, fréquentes ou mal notées (Obligatoire) | ✅ | `dalila/learning/` (candidats, synonymes, connaissances) | avant/après sur le même jeu (BNF17) |
| BF19 | Contrôler automatiquement puis publier sans agent (Obligatoire) | ✅ | contrôles : source vérifiable, cohérence OWL, pas de régression, plusieurs sessions | rejets inscrits au journal (tests) |
| BF20 | Raisonner sur le graphe (Souhaité) | ✅ | outil `pourquoi` (SPARQL : secteur → organismes, commodités) | pourquoi 35/40 sur le jeu complet |
| BF21 | Journal et annulation a posteriori (Obligatoire) | ✅ | `dalila.learning.journal / undo`, page agent de l'AFI | un ajout annulé n'est plus utilisé (test) |
| BF22 | Guider vers le service sans en connaître le nom (Obligatoire) | ✅ | `guide_service` avec `[[CHOIX:…]]` | « La banque me demande un papier… » → attestation d'insertion d'hypothèque après une question |
| BF23 | Conditions, pièces, frais, lieu, lien pour chaque service (Obligatoire) | ✅ | `fiche_service`, 8 services, texte copié des fiches | fiches 32/32 |
| BF24 | Service non couvert → contact, ajouté à l'analyse des besoins (Obligatoire) | ✅ | `contact_afi` + `learning.needs` | tests |

## Besoins non fonctionnels

| Réf. | Cible | État | Mesure ou preuve |
|---|---|---|---|
| BNF1 Exactitude | 100 % des chiffres viennent des données | ✅ | **448/448** chiffres sur le jeu complet (31B) ; garde des chiffres + réécriture |
| BNF2 Temps de réponse | ≤ 35 s | 🟡 | un visiteur : p95 **18,7 s** ; 6 visiteurs à la fois : p95 73 s (file d'attente du GPU partagé) |
| BNF3 Reconnaissance vocale | ≤ 4 s | ✅ | CPU : p95 2,6–4,0 s par langue (bancs) ; GPU de démo : < 1,5 s (vrais enregistrements) |
| BNF4 Fiabilité | aucune erreur brute | ✅ | états « agent indisponible », « voix indisponible » conçus ; tests |
| BNF5 Compatibilité fr/en/ar | aucune régression | ✅ | jeu de test par langue |
| BNF6 Ergonomie, 3 formats, droite à gauche | démontré | 🟡 | front responsive et RTL ; test sur téléphone réel à faire (HTTPS prêt : `tailscale serve`) |
| BNF7 Accessibilité | toute réponse vocale en texte | ✅ | la lecture lit le texte affiché |
| BNF8 Confidentialité micro | consentement, audio non gardé | ✅ | consentement une fois par session ; audio jamais écrit sauf mode d'essai explicite de l'équipe |
| BNF9 Sécurité | clés hors du code, HTTPS, rien de personnel vers l'extérieur | ✅ | `.env` ignoré par git ; tout tourne sur nos machines |
| BNF10 Moteurs interchangeables | par configuration | ✅ | page de réglages + variables `AFI_LLM_*`, `AFI_STT_*` |
| BNF11 Portabilité | service Python à part, démarrage documenté | ✅ | API HTTP FastAPI, contrat `POST /carte/chatbot` gardé, `INSTALL.md` |
| BNF12 Licences et coût | liste complète | ✅ | `docs/licences-product.md`, `docs/licences-brain.md` |
| BNF13 Cohérence entre langues | 100 % | 🟡 | mesuré par le jeu de test (mêmes premiers lots par question traduite) ; table à jour à chaque passage |
| BNF14 Sources web | page piégée sans effet | ✅ | lignes d'injection 16/16 ; hôtes configurés seulement, redirections vérifiées |
| BNF15 Apprentissage contrôlé | versionné, retour arrière | ✅ | versions de connaissance, restauration (tests) |
| BNF16 Vie privée de l'apprentissage | anonymisé | ✅ | anonymisation avant analyse (tests : nom, téléphone, CIN, RNE) |
| BNF17 Mesure de l'apprentissage | avant/après par langue | ✅ | `dalila/eval/golden.py` |
| BNF18 Sûreté de l'apprentissage | jamais un prix d'un visiteur, plusieurs conversations | ✅ | contrôles de candidats (tests) |
| BNF19 Standards de l'ontologie | OWL 2, Turtle, raisonneur, SPARQL | ✅ | export Turtle, HermiT sans incohérence, requête SPARQL par famille (tests) |

## Cas d'utilisation (section V)

| # | Cas | État |
|---|---|---|
| 1 | Poser une question (8 langues, arabizi) | ✅ |
| 2 | Parler à Dalila (texte reconnu affiché) | ✅ |
| 3 | Écouter la réponse | ✅ |
| 4 | Questions guidées avec boutons | ✅ |
| 5 | Chercher une zone ou un lot, cliquable sur la carte | ✅ |
| 6 | Décrire son projet → guide (organismes, démarches, incitations, zones) | ✅ |
| 7 | Étude de projet en 10 questions, PDF | ✅ |
| 8 | Donner son avis | ✅ |
| 9 | Service de l'AFI sans connaître son nom | ✅ |
| 10 | Suivre ses demandes, reprendre son projet (promoteur) | ✅ |
| 11 | Préparer une demande d'acquisition | ✅ |
| 12 | Superviser l'apprentissage | ✅ |
| 13 | Gérer connaissances et ontologie, versions | ✅ |
| 14 | Gérer les sources | ✅ |
| 15 | Consulter les besoins | ✅ |
| 16 | Paramétrer l'agent (moteurs, langues, droits) | ✅ |

## Architecture modulaire (section VI.3)

| Module demandé | Réalisation |
|---|---|
| Communication | `dalila/routers/` : `POST /carte/chatbot` (contrat de l'AFI gardé), voix, carte, promoteur, agent de l'AFI |
| Langue | `dalila/agent/lang.py` (détection, 8 langues), `dalila/agent/script.py` (arabizi), règle et réécriture de langue |
| Voix | `dalila/voice/` : Whisper + LinTO routés par langue, calibration par voix, Piper pour la lecture |
| Sémantique | `dalila/ontology/` (OWL/RDF, SPARQL, raisonneur), recherche par le sens des sources |
| Traitement | `dalila/tools/` : recherche de terrain, proximité, qualification, étude, demande, règles de zone |
| Sources | `dalila/sources/` : URL configurées, extraits avec leur lien, PDF, état et relance |
| Apprentissage | `dalila/learning/` : candidats, contrôles, publication, journal, annulation |
| Administration | page agent de l'AFI, réglages (`dalila.settings`), jeton d'accès |

Extensibilité : une langue = une entrée de détection et une voix ; une source = une URL ; un outil = une fonction et sa description (« un nouvel assistant = un jeu d'outils »).

## Livrables (section VI.7)

| Livrable | Où |
|---|---|
| Dépôt avec fichier d'installation, sans clé ni donnée personnelle | `INSTALL.md`, `.gitignore` (dump, cahiers, `.env`, données dérivées) |
| Démonstration écrit et voix, 8 langues, arabizi | parcours de démonstration (SPEC) |
| Tableau de mesures (reconnaissance vocale, temps, exactitude) | `docs/mesures.md` |
| Liste des API et modèles, licence et coût | `docs/licences-product.md`, `docs/licences-brain.md` |
| Note d'une page : limites et travail restant | `docs/limites.md` |

## Écarts connus

- **Voix tunisienne (BF8, objectif II)** : la lecture du tunisien se fait avec une voix arabe standard, signalée. Les voix tunisiennes libres
  listées (`tunisian-xtts-v1`, `silma-tts-derja`) n'ont pas encore été évaluées ; la voix XTTS-v2 tunisienne testée est sous licence non commerciale.
- **Plusieurs visiteurs à la fois (BNF2)** : au-delà d'un visiteur, la file d'attente du GPU partagé dépasse 35 s ; le 12B distillé vise ce point.
- **Documentation** : le cahier des charges la demande en français ; `docs/conformite.md`, `docs/limites.md`, `docs/mesures.md` sont en
  français, une partie de la documentation interne de l'équipe (SPEC, ADR) reste en anglais.
