from consolidate import consolidate, norm_sz

def test_ocr_sous_zone_and_carry_forward():
    assert norm_sz("Ula") == "UIa" and norm_sz("zone UVa") == "UVa" and norm_sz("Article 3") is None
    assert norm_sz("ZONE « B » ZONE DE MOYENS LOTS") == "B" and norm_sz("ZONE D’ACTIVITES INDUSTRIELLES") is None and norm_sz("zone d'activités") is None
    assert norm_sz("ZONE AFFECTEE AU CENTRE DE VIE (UCv)") == "Ucv" and norm_sz("ZONE DE SERVITUDE: (NAS)") == "NAs"
    pages = {
        ("932112__korba.pdf", 24): {"data": {"zone": "Uib", "extraits": [{"article": "Article 1 - Types d'activités interdites", "type": "interdites", "texte": "les huileries"}]}},
        ("932112__korba.pdf", 25): {"data": {"zone": None, "extraits": [
            {"article": "Article 2 - Types d'activités autorisées sous conditions", "type": "sous_conditions", "texte": "établissements de 3ème catégorie"},
            {"article": "Article 2 - Morcellement", "type": "interdites", "texte": "Il est interdit de morceler son lot."}]}},
    }
    rows = consolidate(pages)
    assert [(r["zone_id"], r["sous_zone"], r["statut"]) for r in rows] == [("932112", "UIb", "interdite"), ("932112", "UIb", "sous_conditions")]


def test_a_list_continued_on_the_next_page_keeps_its_article_and_is_a_page_to_read_again():
    from consolidate import continuation_targets
    pages = {
        ("931208__bk.pdf", 26): {"data": {"zone": "UIa", "extraits": [{"article": "Article 1 - Types d'activités interdites", "type": "interdites", "texte": "les campings"}]}},
        ("931208__bk.pdf", 27): {"data": {"zone": "UIb", "extraits": [
            {"article": "(suite)", "type": "interdites", "texte": "les forages et les puits, les centrales à béton, tannerie et huileries."},
            {"article": "Article 2 - Types d'activités autorisées sous conditions", "type": "sous_conditions", "texte": "établissements industriels de 1ère, 2ème et 3ème catégorie"}]}},
        ("931208__bk.pdf", 28): {"data": {"zone": None, "extraits": []}},
    }
    rows = consolidate(pages)
    cont = [r for r in rows if "huileries" in r["texte"]][0]
    assert cont["article"] == "Article 1 - Types d'activités interdites (suite)" and cont["sous_zone"] == "UIb" and cont["page"] == 27
    assert continuation_targets(pages) == [("931208__bk.pdf", 27), ("931208__bk.pdf", 28)]
