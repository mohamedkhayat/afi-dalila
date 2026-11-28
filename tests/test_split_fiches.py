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
