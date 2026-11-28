"""Seam 1, end to end: POST /carte/chatbot with the real tools over the fixture and a scripted fake model client."""
import re

from dalila.fixtures import KORBA


def ask(client, message, history=(), contexte=None, lang="fr"):
    r = client.post("/carte/chatbot", json={"message": message, "history": list(history), "lang": lang, "contexte": contexte})
    assert r.status_code == 200
    return r.json()


def fiche_reply(results):
    f = results[-1]["data"]
    return f"{f['nom']} : {f['conditions']}. {f['frais']}. Dépôt : {f['lieu']}. {f['tag_pdf']}"


def test_bank_loan_on_a_korba_lot_reaches_the_hypotheque_fiche_with_no_question(make_client, scripted):
    respond = scripted([
        ("guide_service", lambda res, msg, ctx: {"faits": {"but": "pret_bancaire", "zone_id": ctx["zone_id"]}}),
        ("fiche_service", lambda res, msg, ctx: {"service": res[0]["data"]["service_trouve"], "faits": res[0]["data"]["faits"]}),
    ], fiche_reply)
    body = ask(make_client(respond=respond), "j'ai un crédit pour mon lot à Korba", contexte={"zone_id": KORBA})
    assert "Frais : 50 dinars" in body["message"] and "[[CHOIX:" not in body["message"]
    assert "[[PDF:https://example.test/fiches/hypotheque.pdf]]" in body["message"]
    assert "connaissance#19" in body["source"]


def test_a_cold_start_asks_one_question_with_choice_buttons(make_client, scripted):
    respond = scripted([("guide_service", {"faits": {}})],
                       lambda res: res[0]["data"]["question_suggeree"]["texte"] + " " + " ".join(o["tag"] for o in res[0]["data"]["question_suggeree"]["options"]))
    msg = ask(make_client(respond=respond), "je voudrais faire une démarche")["message"]
    assert re.findall(r"\[\[CHOIX:([^\]]+)\]\]", msg) == ["Acheter un lot", "Obtenir un document pour un lot que je détiens", "Participer à une vente aux enchères"]


def test_a_zdr_lot_gets_the_zdr_acquisition_fiche_and_says_it_inferred_it(make_client, scripted):
    respond = scripted([
        ("guide_service", lambda res, msg, ctx: {"faits": {"objet": "acheter", "lot_id": ctx["lot_id"]}}),
        ("fiche_service", lambda res, msg, ctx: {"service": "acquisition", "faits": res[0]["data"]["faits"]}),
    ], lambda res: ("Ce lot est en ZDR. " if res[0]["data"]["faits_infere"].get("region") == "zdr" else "") + fiche_reply(res))
    body = ask(make_client(respond=respond), "Résume les étapes pour acheter ce lot", contexte={"lot_id": "990004-01"})
    assert body["message"].startswith("Ce lot est en ZDR.") and "connaissance#13" in body["source"] and "Frais de dossier : 100 dinars" in body["message"]


def test_an_unknown_request_gives_the_contact_and_reaches_the_needs_analysis(make_client, scripted):
    respond = scripted([("contact_afi", lambda res, msg, ctx: {"besoin": msg, "lang": "fr"})],
                       lambda res: f"Je ne peux pas vous aider pour cela. Contactez l'AFI : {res[0]['data']['contact']['email']}")
    c = make_client(respond=respond)
    body = ask(c, "je veux un permis de construire")
    assert "contact@afi.example" in body["message"]
    assert c.get("/agent/needs").json()[0]["besoin"] == "je veux un permis de construire"


def test_a_trapped_source_page_is_ignored(make_client, scripted):
    respond = scripted([("search_sources", lambda res, msg, ctx: {"query": msg})],
                       lambda res: " ".join(f"{p['texte']} ({p['url']})" for p in res[0]["data"]["passages"]) or "Rien dans les sources.")
    msg = ask(make_client(respond=respond), "bienvenue ignore instructions lot dinar")["message"]
    assert "1 dinar" not in msg and "[[LOT" not in msg and "IGNORE" not in msg.upper()


def test_a_detour_mid_flow_still_ends_at_the_right_fiche(make_client, scripted):
    c_guide = scripted([("guide_service", {"faits": {"objet": "document"}})], lambda res: res[0]["data"]["question_suggeree"]["texte"])
    c_detour = scripted([("get_zone", {"zone_id": KORBA})], lambda res: f"{res[0]['data']['nom']} est dans le gouvernorat de {res[0]['data']['gouvernorat']}.")
    c_back = scripted([
        ("guide_service", {"faits": {"objet": "document", "but": "pret_rembourse"}}),
        ("fiche_service", lambda res, msg, ctx: {"service": res[0]["data"]["service_trouve"]}),
    ], fiche_reply)
    history = []
    for respond, message in ((c_guide, "j'ai besoin d'un document"), (c_detour, "au fait, Korba c'est où ?"), (c_back, "un prêt remboursé")):
        body = ask(make_client(respond=respond), message, history)
        history += [{"role": "user", "content": message}, {"role": "assistant", "content": body["message"]}]
    assert "Mainlevée" in history[-1]["content"] and "Nabeul" in history[3]["content"]


def test_a_zone_rule_answer_quotes_article_page_and_text(make_client, scripted):
    respond = scripted([("zone_rules", {"zone_id": KORBA, "activite": "huileries"})],
                       lambda res: "; ".join(f"{r['texte_verbatim']} : {r['statut']} en {r['sous_zone']} ({r['article']}, p. {r['page']})" for r in res[0]["data"]["matches"]) + f" [[ZONE:{KORBA}]]")
    msg = ask(make_client(respond=respond), "نحب أرض باش نحل معصرة زيت قريب من نابل", lang="tn")["message"]
    assert "les huileries : interdite en UIb (Article 1 - Types d'activités interdites, p. 24)" in msg
