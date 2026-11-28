"""Volet cyber : lecture du journal, règle de détection, faux positifs et usurpation."""
import json

import pytest

import volet_cyber_trafic as vc


def ligne(ip, seconde, chemin, ua, code=200, minute=23):
    return (f'{ip} - - [03/Nov/2026:12:{minute:02d}:{seconde:02d} +0100] "GET {chemin} HTTP/1.1" '
            f'{code} 1000 "-" "{ua}"')


NAVIGATEUR = "Mozilla/5.0 (Linux; Android 14; itel S665L) Chrome/151.0.0.0 Mobile Safari/537.36"
BINGBOT = "Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)"
GOOGLEBOT = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"


@pytest.fixture
def journal(tmp_path):
    lignes = [ligne("102.64.136.167", s % 60, f"/catalogue/page-{s % 20 + 1}.html", "Go-http-client/2.0",
                    code=429 if s % 5 == 0 else 200) for s in range(40)]          # 40 pages en 1 minute
    lignes.append(ligne("41.202.70.214", 10, "/", NAVIGATEUR))                     # un humain : 1 page…
    lignes += [ligne("41.202.70.214", 10, f"/static/couverture-{i}.png", NAVIGATEUR) for i in range(20)]
    lignes += [ligne("40.77.167.97", 5, "/livre/a-1.html", BINGBOT),               # vrai bingbot
               ligne("66.6.6.6", 7, "/livre/b-2.html", GOOGLEBOT)]                 # faux Googlebot
    fichier = tmp_path / "incident.log"
    fichier.write_text("\n".join(lignes) + "\nligne illisible\n", encoding="utf-8")
    return fichier


def test_lecture_du_journal(journal):
    lignes, illisibles = vc.lire_journal(journal)
    assert len(lignes) == 63 and illisibles == 1
    assert lignes[0]["ip"] == "102.64.136.167" and lignes[0]["code"] == 429


def test_les_ressources_ne_comptent_pas_comme_des_pages(journal):
    profils = vc.profils(vc.lire_journal(journal)[0])
    humain = profils["41.202.70.214"]
    assert humain["max_seconde"] == 21          # 21 requêtes dans la même seconde…
    assert humain["max_pages_minute"] == 1      # … mais une seule page


def test_regle_isole_le_robot_sans_faux_positif(journal):
    profils = vc.profils(vc.lire_journal(journal)[0])
    robot = vc.identifier_robot(profils)
    assert robot["ip"] == "102.64.136.167"
    resultat = vc.evaluer_regle(profils, robot["ip"], seuil=30)
    assert resultat["robot_detecte"] and resultat["faux_positifs"] == 0


def test_seuil_trop_haut_manque_le_robot(journal):
    profils = vc.profils(vc.lire_journal(journal)[0])
    assert not vc.evaluer_regle(profils, "102.64.136.167", seuil=60)["robot_detecte"]


def test_trace_separe_observatoire_et_navigation_manuelle(tmp_path):
    lignes = [ligne("127.0.0.1", s, f"/compte/factures/{s}.pdf", vc.USER_AGENT) for s in range(5)]
    lignes += [ligne("127.0.0.1", 9, "/dsi/inventaire", NAVIGATEUR),               # le navigateur charge
               ligne("127.0.0.1", 9, "/static/inventaire.js", NAVIGATEUR)]         # page et script d'un coup
    fichier = tmp_path / "mes-acces.log"
    fichier.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    trace = vc.analyser_ma_trace(fichier)
    assert trace["avec_notre_ua"] == 5 and trace["navigation_manuelle"] == 2
    assert trace["max_seconde"] == 1 and trace["rafales"] == {}   # l'observatoire respecte le délai
    assert len(trace["rafales_manuelles"]) == 1                    # la rafale vient du navigateur


def test_usurpation_detectee(journal, tmp_path, monkeypatch):
    references = tmp_path / "references"
    references.mkdir()
    (references / "bingbot.json").write_text(json.dumps({"prefixes": [{"ipv4Prefix": "40.77.167.0/24"}]}))
    (references / "googlebot.json").write_text(json.dumps({"prefixes": [{"ipv4Prefix": "66.249.64.0/27"}]}))
    monkeypatch.setattr(vc, "REFERENCES", references)
    verdicts = {v["ip"]: v for v in vc.verifier_identites(vc.profils(vc.lire_journal(journal)[0]))}
    assert verdicts["40.77.167.97"]["authentique"] is True
    assert verdicts["66.6.6.6"]["authentique"] is False
    assert "102.64.136.167" not in verdicts     # Go-http-client ne se dit pas robot connu
