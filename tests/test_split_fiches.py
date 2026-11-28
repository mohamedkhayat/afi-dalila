import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("split_fiches", Path(__file__).parent.parent / "scripts" / "split_fiches.py")
sf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sf)

TEXT = """Attestation d'insertion d'hypothèque
Conditions : être titulaire du lot.
Pièces à fournir :
- demande
- contrat de vente
Frais : 50 dinars
Lieu de dépôt : bureau régional
Plus d'informations : https://example.test/h.pdf."""


def test_split_is_verbatim_between_headings():
    f = sf.split(TEXT)
    assert f["conditions"] == "être titulaire du lot."
    assert f["pieces"] == "- demande\n- contrat de vente"
    assert f["frais"] == "50 dinars" and f["lieu"] == "bureau régional"
    assert f["lien"] == "https://example.test/h.pdf."


def test_missing_fields_stay_none_never_invented():
    f = sf.split("Conditions : x")
    assert f["conditions"] == "x" and f["frais"] is None and f["pieces"] is None


AFI_SHAPE = """Attestation X — frais : 40 DT.
Étapes : 1) demande écrite ; 2) vérification ; 3) remise.
Documents requis : demande écrite ; copie du contrat ; quittance.

(Source : site officiel, rubrique « Services » — www.example.test/fr/services/)"""


def test_inline_headings_after_a_dash_and_documents_requis():
    f = sf.split(AFI_SHAPE)
    assert f["frais"] == "40 DT."
    assert f["etapes"] == "1) demande écrite ; 2) vérification ; 3) remise."
    assert f["pieces"] == "demande écrite ; copie du contrat ; quittance."
    assert f["lien"] == "www.example.test/fr/services/"
    assert f["lieu"] is None


def test_conditions_title_line_keeps_the_numbered_list():
    f = sf.split("Vente des lots — conditions :\n1) Dépôt d'une demande.\n2) Approbation.\n\n(Source : x — www.example.test/a/)")
    assert f["conditions"] == "1) Dépôt d'une demande.\n2) Approbation."


def test_every_field_of_a_split_is_a_verbatim_substring_of_the_connaissance():
    f = sf.split(AFI_SHAPE)
    assert sf.not_verbatim(f, AFI_SHAPE) == []
    f["frais"] = "45 DT."  # a reworded or invented field is caught
    assert sf.not_verbatim(f, AFI_SHAPE) == ["frais"]


def test_a_heading_may_carry_a_qualifier_before_its_colon():
    f = sf.split("Documents requis — zones X :\nI. Phase A : demande ; étude.\n\nÉtapes d'acquisition d'un lot (zones Y) :\n1) Dépôt.\n2) Contrat.")
    assert f["pieces"] == "I. Phase A : demande ; étude."
    assert f["etapes"] == "1) Dépôt.\n2) Contrat."


def test_an_inline_title_heading_stops_at_the_end_of_its_line():
    f = sf.split("Acte Y — frais : 150 DT.\nIl sert à isoler le lot.\nDocuments requis : demande.")
    assert f["frais"] == "150 DT."


def test_deroulement_is_the_steps():
    assert sf.split("Conditions : a.\nDéroulement : 1) b ; 2) c.")["etapes"] == "1) b ; 2) c."


def test_the_zdr_fiche_never_takes_the_littoral_steps():
    zdr = next(ids for s, v, ids in sf.FICHES if s == "acquisition" and v == "zdr")
    assert 16 not in zdr  # connaissance 16 is « Étapes d'acquisition (zones littorales / Grand Tunis) »


def test_several_connaissances_joined_keep_every_part():
    text = "Titre — conditions :\n1) a.\n\n(Source : x — www.example.test/a/)\n\nDocuments requis — zones Y :\nI. b.\n\n(Source : x — www.example.test/a/)"
    f = sf.split(text)
    assert f["conditions"] == "1) a." and f["pieces"] == "I. b." and f["lien"] == "www.example.test/a/"
    assert sf.not_verbatim(f, text) == []
