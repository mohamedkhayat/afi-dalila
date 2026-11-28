"""Hand-curated ontology data. Labels carry language tags: fr, en, ar (MSA), aeb (Tunisian, Arabic script), aeb-Latn (arabizi), de, tr.
Algerian and Libyan visitors read the Arabic labels (SPEC: native ability only, no data of ours).

ponytail: organisme and commodité links below are curated by hand, a person should check them against AFI/APII/APIA before the demo.
"""

# id -> {lang: [labels]}
COMMODITES = {
    "port": {"fr": ["port"], "en": ["port", "harbour"], "ar": ["ميناء"], "aeb": ["ميناء", "بور"], "aeb-Latn": ["port", "mina"], "de": ["Hafen"], "tr": ["liman"]},
    "aeroport": {"fr": ["aéroport"], "en": ["airport"], "ar": ["مطار"], "aeb": ["مطار"], "aeb-Latn": ["aeroport", "matar"], "de": ["Flughafen"], "tr": ["havalimanı"]},
    "autoroute": {"fr": ["autoroute"], "en": ["motorway", "highway"], "ar": ["طريق سيارة"], "aeb": ["طريق سيارة", "أوتوروت"], "aeb-Latn": ["otoroute", "autoroute"], "de": ["Autobahn"], "tr": ["otoyol"]},
    "gare": {"fr": ["gare"], "en": ["railway station", "train station"], "ar": ["محطة قطار"], "aeb": ["محطة قطار", "قار"], "aeb-Latn": ["gare", "mo7atet train"], "de": ["Bahnhof"], "tr": ["tren istasyonu"]},
    "gaz": {"fr": ["gaz", "gaz naturel"], "en": ["gas", "natural gas"], "ar": ["غاز"], "aeb": ["غاز"], "aeb-Latn": ["gaz"], "de": ["Erdgas", "Gas"], "tr": ["doğalgaz"]},
    "fibre": {"fr": ["fibre optique", "fibre"], "en": ["fibre optic", "fiber"], "ar": ["ألياف بصرية"], "aeb": ["ألياف بصرية", "فيبر"], "aeb-Latn": ["fibre", "fibre optique"], "de": ["Glasfaser"], "tr": ["fiber optik"]},
    "assainissement": {"fr": ["assainissement"], "en": ["sanitation", "sewage"], "ar": ["تطهير"], "aeb": ["تطهير", "صرف صحي"], "aeb-Latn": ["assainissement", "tat'hir"], "de": ["Abwasser", "Kanalisation"], "tr": ["kanalizasyon"]},
}

ORGANISMES = {
    "afi": {"fr": ["AFI", "Agence Foncière Industrielle"], "en": ["AFI", "Industrial Land Agency"], "ar": ["الوكالة العقارية الصناعية"], "aeb-Latn": ["AFI"], "de": ["AFI"], "tr": ["AFI"]},
    "apii": {"fr": ["APII", "Agence de Promotion de l'Industrie et de l'Innovation"], "en": ["APII", "Industry and Innovation Promotion Agency"], "ar": ["وكالة النهوض بالصناعة والتجديد"], "aeb-Latn": ["APII"], "de": ["APII"], "tr": ["APII"]},
    "apia": {"fr": ["APIA", "Agence de Promotion des Investissements Agricoles"], "en": ["APIA", "Agricultural Investment Promotion Agency"], "ar": ["وكالة النهوض بالاستثمارات الفلاحية"], "aeb-Latn": ["APIA"], "de": ["APIA"], "tr": ["APIA"]},
    "fipa": {"fr": ["FIPA", "Agence de Promotion de l'Investissement Extérieur"], "en": ["FIPA", "Foreign Investment Promotion Agency"], "ar": ["وكالة النهوض بالاستثمار الخارجي"], "aeb-Latn": ["FIPA"], "de": ["FIPA"], "tr": ["FIPA"]},
    "tia": {"fr": ["TIA", "Instance Tunisienne de l'Investissement"], "en": ["TIA", "Tunisia Investment Authority"], "ar": ["الهيئة التونسية للاستثمار"], "aeb-Latn": ["TIA"], "de": ["TIA"], "tr": ["TIA"]},
}

SERVICES = {
    "acquisition": {"fr": ["acquisition d'un lot", "acheter un lot"], "en": ["lot acquisition", "buy a lot"], "ar": ["اقتناء قطعة أرض"], "aeb": ["شراء قطعة", "نشري لوط"], "aeb-Latn": ["nechri lot", "chraa lot"], "de": ["Erwerb eines Grundstücks"], "tr": ["parsel satın alma"]},
    "enchere": {"fr": ["vente aux enchères", "enchère"], "en": ["auction"], "ar": ["بيع بالمزاد العلني", "مزاد"], "aeb": ["مزاد"], "aeb-Latn": ["mazad", "enchère"], "de": ["Versteigerung"], "tr": ["açık artırma"]},
    "situation_fonciere": {"fr": ["attestation de situation foncière", "situation foncière"], "en": ["land status certificate"], "ar": ["شهادة في الوضعية العقارية"], "aeb-Latn": ["attestation situation fonciere"], "de": ["Bescheinigung über den Grundstücksstatus"], "tr": ["arazi durumu belgesi"]},
    "hypotheque": {"fr": ["attestation d'insertion d'hypothèque", "hypothèque"], "en": ["mortgage registration certificate", "mortgage"], "ar": ["شهادة في ترسيم رهن"], "aeb": ["رهن", "شهادة رهن"], "aeb-Latn": ["rahn", "hypothèque", "credit bancaire"], "de": ["Hypothekenbescheinigung", "Hypothek"], "tr": ["ipotek belgesi", "ipotek"]},
    "mainlevee": {"fr": ["mainlevée"], "en": ["mortgage release", "lien release"], "ar": ["رفع اليد"], "aeb-Latn": ["main levée", "raf3 el yed"], "de": ["Löschungsbewilligung"], "tr": ["ipotek fekki"]},
    "acte_precision": {"fr": ["acte de précision"], "en": ["clarification deed"], "ar": ["عقد توضيحي"], "aeb-Latn": ["acte de précision"], "de": ["Klarstellungsurkunde"], "tr": ["açıklama senedi"]},
    "autorisation_vente": {"fr": ["autorisation de vente"], "en": ["sale authorisation"], "ar": ["رخصة بيع"], "aeb-Latn": ["autorisation de vente", "trakhis bay3"], "de": ["Verkaufsgenehmigung"], "tr": ["satış izni"]},
    "copie_conforme": {"fr": ["copie conforme"], "en": ["certified copy"], "ar": ["نسخة مطابقة للأصل"], "aeb-Latn": ["copie conforme"], "de": ["beglaubigte Kopie"], "tr": ["onaylı suret"]},
}

DEMARCHES = {
    "lettre_affectation": {"fr": ["lettre d'affectation"], "en": ["allocation letter"], "ar": ["رسالة إسناد"], "aeb-Latn": ["lettre d'affectation"], "de": ["Zuteilungsschreiben"], "tr": ["tahsis mektubu"]},
    "piquetage": {"fr": ["piquetage"], "en": ["staking out"], "ar": ["تحديد الحدود"], "aeb-Latn": ["piquetage"], "de": ["Absteckung"], "tr": ["aplikasyon"]},
    "contrat_vente": {"fr": ["contrat de vente"], "en": ["sale contract"], "ar": ["عقد بيع"], "aeb-Latn": ["contrat"], "de": ["Kaufvertrag"], "tr": ["satış sözleşmesi"]},
}

INCITATIONS = {
    "aide_zdr": {"fr": ["aide ZDR", "zone de développement régional", "ZDR"], "en": ["regional development zone aid", "ZDR"], "ar": ["مناطق التنمية الجهوية"], "aeb-Latn": ["ZDR"], "de": ["Regionalentwicklungszone", "ZDR"], "tr": ["bölgesel kalkınma bölgesi", "ZDR"]},
}

# Every secteur buys its lot through the same AFI démarches (above) and can claim the ZDR aid when its lot is in a ZDR; the aid rule itself
# (conditions, amounts) is never in the ontology, it comes from the source the agent quotes.
CONDITION = {"aide_zdr": "si le lot est en ZDR"}

# the terminology that makes « terrain », « plot », « أرض » and « 9at3a » one concept (BF17)
LOTS = {
    "lot_generique": {"fr": ["lot", "terrain", "parcelle"], "en": ["lot", "plot", "land", "parcel"], "ar": ["قطعة أرض", "أرض", "قطعة"], "aeb": ["أرض", "قطعة", "لوط"], "aeb-Latn": ["9at3a", "ard", "lot", "terrain"], "de": ["Grundstück", "Parzelle"], "tr": ["arsa", "parsel"]},
    "lot_disponible": {"fr": ["lot disponible"], "en": ["available lot"], "ar": ["قطعة متاحة"], "aeb-Latn": ["lot disponible"], "de": ["verfügbares Grundstück"], "tr": ["mevcut arsa"]},
    "lot_encheres": {"fr": ["lot aux enchères"], "en": ["auction lot"], "ar": ["قطعة بالمزاد"], "aeb-Latn": ["lot mazad"], "de": ["Auktionsgrundstück"], "tr": ["açık artırma parseli"]},
}

GOUVERNORATS = [("tunis", "Tunis", "تونس"), ("ariana", "Ariana", "أريانة"), ("ben_arous", "Ben Arous", "بن عروس"), ("manouba", "Manouba", "منوبة"),
                ("nabeul", "Nabeul", "نابل"), ("zaghouan", "Zaghouan", "زغوان"), ("bizerte", "Bizerte", "بنزرت"), ("beja", "Béja", "باجة"),
                ("jendouba", "Jendouba", "جندوبة"), ("kef", "Le Kef", "الكاف"), ("siliana", "Siliana", "سليانة"), ("sousse", "Sousse", "سوسة"),
                ("monastir", "Monastir", "المنستير"), ("mahdia", "Mahdia", "المهدية"), ("sfax", "Sfax", "صفاقس"), ("kairouan", "Kairouan", "القيروان"),
                ("kasserine", "Kasserine", "القصرين"), ("sidi_bouzid", "Sidi Bouzid", "سيدي بوزيد"), ("gabes", "Gabès", "قابس"),
                ("medenine", "Médenine", "مدنين"), ("tataouine", "Tataouine", "تطاوين"), ("gafsa", "Gafsa", "قفصة"), ("tozeur", "Tozeur", "توزر"),
                ("kebili", "Kébili", "قبلي")]
DELEGATIONS = [("korba", "Korba", "قربة", "nabeul")]

# secteur -> organisme
APIA_SECTEURS = {"dattes", "huiles", "mer", "viandes", "lait", "aliments_animaux", "fruits_legumes"}

# secteur -> commodités it typically needs (default: autoroute)
BESOINS = {"mer": ["port", "assainissement"], "dattes": ["port", "autoroute"], "huiles": ["port", "assainissement"], "viandes": ["assainissement", "gaz"],
           "lait": ["assainissement", "autoroute"], "froid_stockage": ["autoroute", "gaz"], "chimie": ["port", "gaz", "assainissement"], "energie": ["gaz"],
           "auto": ["port", "autoroute"], "electrique": ["aeroport", "fibre"], "pharma_medical": ["aeroport", "fibre"], "metallurgie": ["port", "gaz"],
           "materiaux": ["autoroute", "gare"], "plasturgie": ["autoroute", "gaz"], "recyclage": ["autoroute"], "services": ["fibre"],
           "textile": ["port", "autoroute"], "cuir": ["port", "autoroute"], "mecanique": ["autoroute", "gaz"], "marbre_ceramique": ["port", "autoroute"]}
DEFAULT_BESOIN = ["autoroute"]

# secteur English labels (fr and ar come from secteurs_data)
SECTEURS_EN = {"dattes": "Dates: packing and export", "huiles": "Olive oil and vegetable oils", "mer": "Seafood and fishing", "viandes": "Meat and poultry",
               "lait": "Milk and cheese", "aliments_animaux": "Animal feed", "fruits_legumes": "Fruit, vegetables and preserves",
               "cereales_confiserie": "Cereals, biscuits, confectionery, coffee and spices", "froid_stockage": "Storage, cold chain and distribution",
               "pharma_medical": "Pharmaceuticals, medical devices and cosmetics", "recyclage": "Recycling and waste treatment", "plasturgie": "Plastics and rubber",
               "chimie": "Chemicals: detergents, paints, fertilisers", "energie": "Energy and gas", "auto": "Automotive components",
               "electrique": "Electrical, electronics and appliances", "marbre_ceramique": "Marble, stone and ceramics", "materiaux": "Building materials: concrete, cement",
               "metallurgie": "Metallurgy and metal structures", "bois": "Wood and furniture", "mecanique": "Mechanics and industrial equipment",
               "textile": "Textile and clothing", "cuir": "Leather and footwear", "papier": "Paper, cardboard, packaging and printing",
               "services": "Business services and life centres"}

# project concepts: words an investor actually says, each pointing to a secteur
PROJETS = {
    "projet_sardine": ("mer", {"fr": ["sardine", "conserverie de poisson"], "en": ["sardine", "fish cannery"], "ar": ["سردين"], "aeb": ["سردين"], "aeb-Latn": ["sardine", "sardin", "7out"], "de": ["Sardine"], "tr": ["sardalya"]}),
    "projet_peche": ("mer", {"fr": ["pêche", "pêcheur", "poisson", "poissons", "produits de la mer"], "en": ["fishing", "fish", "seafood"], "ar": ["صيد", "الصيد البحري", "سمك", "أسماك"],
                             "aeb": ["صيد", "حوت"], "aeb-Latn": ["peche", "7out", "se9ya"], "de": ["Fischerei", "Fisch"], "tr": ["balıkçılık", "balık"]}),
    "projet_huilerie": ("huiles", {"fr": ["huilerie", "huileries", "moulin à huile", "huile d'olive"], "en": ["oil mill", "olive oil mill"], "ar": ["معصرة زيت", "معصرة"], "aeb": ["معصرة زيت", "معصرة"], "aeb-Latn": ["ma3sra", "ma3sret zit", "zit zitoun"], "de": ["Ölmühle"], "tr": ["zeytinyağı fabrikası"]}),
    "projet_crevettes": ("mer", {"fr": ["crevettes", "aquaculture"], "en": ["shrimp", "aquaculture"], "ar": ["جمبري", "تربية الأحياء المائية"], "aeb-Latn": ["jmbri", "crevettes"], "de": ["Garnelen"], "tr": ["karides"]}),
    "projet_abattoir": ("viandes", {"fr": ["abattoir", "volaille"], "en": ["slaughterhouse", "poultry"], "ar": ["مذبح", "مسلخ"], "aeb-Latn": ["abattoir", "mad'ba7", "djej"], "de": ["Schlachthof"], "tr": ["mezbaha"]}),
    "projet_couture": ("textile", {"fr": ["usine de textile", "confection", "couture"], "en": ["textile factory", "garment factory"], "ar": ["مصنع نسيج", "خياطة"], "aeb-Latn": ["khyata", "couture", "confection"], "de": ["Textilfabrik"], "tr": ["tekstil fabrikası"]}),
    "projet_recyclage": ("recyclage", {"fr": ["recyclage", "traitement des déchets"], "en": ["recycling"], "ar": ["رسكلة", "تدوير"], "aeb-Latn": ["raskala", "recyclage"], "de": ["Recycling"], "tr": ["geri dönüşüm"]}),
}
