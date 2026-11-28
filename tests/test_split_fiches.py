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
