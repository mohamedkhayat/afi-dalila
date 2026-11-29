"""Tool schemas shown to the model: the contract table of SPEC.md. Implementations come from the registry, never from here."""


def _t(name, desc, props=None, required=()):
    return {"type": "function", "function": {"name": name, "description": desc,
            "parameters": {"type": "object", "properties": props or {}, "required": list(required)}}}


S, N = {"type": "string"}, {"type": "number"}

TOOL_SPECS = [
    _t("search_lots", "Cherche des lots disponibles de l'AFI (surface, prix au m² et total, sous-zone, ZDR). Jamais le titulaire.",
       {"gouvernorat": S, "zone": S, "surface_min": N, "surface_max": N, "secteur": S, "near": {**S, "description": "commodité proche: port, aéroport, autoroute…"},
        "prix_max_m2": N, "sort": {**S, "description": "prix_asc, prix_desc, surface_asc, surface_desc"}}),
    _t("get_zone", "Gouvernorat, coordonnées, commodités et distances, services, ZDR, lien du cahier des charges d'une zone.", {"zone_id": S}, ["zone_id"]),
    _t("zone_rules", "Une activité est-elle autorisée, sous conditions, interdite ou inconnue dans une zone ? Donne sous-zone, article, page, texte.",
       {"zone_id": S, "activite": S}, ["zone_id", "activite"]),
    _t("zones_autorisant", "Dans quelles zones une activité est-elle autorisée (ou sous conditions) d'après les cahiers des charges ? À appeler quand le visiteur demande où installer son activité sans nommer de zone. « sans_mention »: zones dont le cahier ne dit rien de cette activité, à confirmer avec l'AFI, jamais présentées comme autorisées.",
       {"activite": S, "gouvernorat": S}, ["activite"]),
    _t("comparer_lots", "Compare 2 à 4 lots côte à côte (surface, prix au m² et total, zone, ZDR, distances au port, à l'autoroute, à l'aéroport, à la gare). "
       "À appeler quand le visiteur veut comparer des lots déjà cités (prends leurs ids dans les balises [[LOT:id:nom]] de la conversation).",
       {"lot_ids": {"type": "array", "items": S, "description": "2 à 4 lot_id"}}, ["lot_ids"]),
    _t("proposer_alerte", "Propose une alerte au promoteur (« préviens-moi si un lot de 3000 m² se libère à Sousse ») : critères gardés et nombre de lots "
       "qui correspondent aujourd'hui. Tu ne crées jamais l'alerte : le promoteur la confirme avec son bouton (il doit être connecté).",
       {"criteres": {"type": "object", "description": "gouvernorat, zone, surface_min, surface_max, prix_max_m2, near"}}, ["criteres"]),
    # round 3 (Product, DALILA.pptx slides 5, 7, 10, 12)
    _t("recommander_lots", "Recommande les meilleurs lots pour un projet, un par zone, chacun avec ses raisons (ce que dit le cahier des charges sur l'activité, surface, prix, distance aux commodités utiles au secteur, ZDR). "
       "À appeler quand le visiteur décrit son projet et demande où s'installer ou quel lot choisir. Une zone qui interdit l'activité n'est jamais proposée.",
       {"activite": S, "surface_m2": N, "gouvernorat": S, "near": {"type": "array", "items": S, "description": "commodités demandées: port, aeroport, autoroute, gare, gaz, fibre"},
        "prix_max_m2": N}),
    _t("comparer_regions", "Compare des gouvernorats : lots disponibles, prix au m² (min, max), plus grand lot, zones en zone de développement régional (aide de l'État sur le terrain), et pour une activité le nombre de zones dont le cahier l'autorise. "
       "À appeler pour « quelle région ? », « où sont les meilleurs avantages ? ». Le montant de l'aide n'y est pas : il se confirme auprès de l'APII.",
       {"gouvernorats": {"type": "array", "items": S}, "activite": S}),
    _t("demander_conseiller", "Prépare la demande de rappel par un conseiller de l'AFI quand le visiteur veut parler à une personne ou quand la question te dépasse. "
       "Écris un résumé factuel de la conversation (projet, lots ou zones vus, ce qu'il cherche) et les questions restées sans réponse. Le visiteur le relit, ajoute ses coordonnées et l'envoie lui-même.",
       {"resume": S, "questions": {"type": "array", "items": S}}, ["resume"]),
    _t("voisinage", "Les secteurs des lots voisins d'un lot (secteur seulement).", {"lot_id": S}, ["lot_id"]),
    _t("pourquoi", "À appeler dès qu'un visiteur parle d'un projet ou d'un secteur (pêche, huilerie, textile…) et demande à qui s'adresser, quel organisme, quelles autorisations ou quelles commodités et quelle zone: donne le chemin secteur → organisme et commodités utiles. Ne réponds jamais à cela de mémoire.", {"secteur": S, "zone_id": S}, ["secteur"]),
    _t("guide_service", "Services de l'AFI encore possibles, faits manquants et question suivante avec [[CHOIX:…]].",
       {"faits": {"type": "object", "description": "faits connus: objet, zdr, but…"}}, ["faits"]),
    _t("fiche_service", "Fiche d'un service de l'AFI: conditions, étapes, pièces, frais, lieu de dépôt, lien. Refuse tant que les faits manquent.",
       {"service": S, "faits": {"type": "object"}}, ["service", "faits"]),
    _t("search_sources", "Passages des sites partenaires configurés (TIA, SICAD, FIPA, APII, APIA), avec lien.", {"query": S}, ["query"]),
    _t("contact_afi", "Coordonnées de l'AFI; enregistre le besoin non couvert.", {"besoin": S}),
    # v2 contract rows (Product's tools), added by Product while merging: Brain, adjust the wording if you like
    _t("qualifier_projet", "Qualifie un projet décrit par le visiteur: fait suivant à demander (secteur, région, emplois, investissement, superficie) avec [[CHOIX:…]], puis le guide (organismes, commodités, lots).",
       {"faits": {"type": "object", "description": "faits connus, dans les mots du visiteur: secteur, region, emplois, investissement, superficie"}}, ["faits"]),
    _t("etude_projet", "Étude de projet guidée en 10 questions; à la fin, le lien du PDF de l'étude (chiffres issus des données de l'AFI).",
       {"faits": {"type": "object", "description": "activite, secteur, region, superficie, emplois, investissement, proximite, demarrage, financement, export"},
        "etape": N}, ["faits"]),
    _t("preparer_demande", "Préremplit une demande d'acquisition (lot, société, activité, emplois, investissement). Ne la dépose jamais: seul le promoteur confirme.",
       {"faits": {"type": "object", "description": "lot_id, ou lot (le numéro donné par le visiteur) et zone_id si connue; societe, activite, emplois, investissement. Mets seulement ce que tu sais: l'outil dit ce qui manque."}}, ["faits"]),
]
