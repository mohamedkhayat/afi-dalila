"""team_tools: a tick is the person's click, applied the way dalila.seed applies it; recordings land where compare_on_recordings reads."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import team_tools as tt  # noqa: E402

RULE = {"zone_id": "990001", "pdf": "990001__x.pdf", "page": 4, "page_imprimee": "2", "sous_zone": "UIb", "article": "Article 1",
        "statut": "interdite", "texte": "les huileries", "verifie": False}


def setup(tmp_path, monkeypatch, rules=(RULE,)):
    monkeypatch.setattr(tt, "RULES", tmp_path / "zone_rules.json")
    monkeypatch.setattr(tt, "CHECKS", tmp_path / "zone_rules_verifications.json")
    monkeypatch.setattr(tt, "REC", tmp_path / "rec")
    tt.RULES.write_text(json.dumps(list(rules)), encoding="utf-8")


def test_a_tick_is_written_beside_the_rules_and_undone(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch)
    before = tt.RULES.read_text(encoding="utf-8")
    tt.mark(0, True)
    tt.mark(0, True)  # twice: one verification
    v = tt.checks()["verifications"]
    assert len(v) == 1 and v[0]["texte_lu"] == "les huileries" and v[0]["zone_id"] == "990001"
    assert tt.is_checked(RULE, tt.checks()) and tt.RULES.read_text(encoding="utf-8") == before  # the Brain's file is never modified
    tt.mark(0, False)
    assert not tt.is_checked(RULE, tt.checks())


def test_a_tick_stops_counting_when_the_rule_text_changes(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch)
    tt.mark(0, True)
    assert not tt.is_checked({**RULE, "texte": "les huileries et tanneries"}, tt.checks())


def test_the_seed_applies_the_tick(tmp_path, monkeypatch):
    from dalila import db, seed
    setup(tmp_path, monkeypatch)
    tt.mark(0, True)
    c = db.connect(":memory:")
    db.init_schema(c)
    seed.import_zone_rules(c, [RULE], tt.checks())
    assert c.execute("SELECT verifie FROM zone_rules").fetchone()[0] == 1


def test_a_recording_is_saved_with_what_was_said(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch)
    pid = tt.phrases()[0]["id"]
    tt.save(pid, b"webm")
    meta = json.loads((tt.REC / f"{pid}.json").read_text(encoding="utf-8"))
    assert (tt.REC / f"{pid}.webm").read_bytes() == b"webm" and meta["dit"] == tt.phrases()[0]["dit"] and pid in tt.saved()
