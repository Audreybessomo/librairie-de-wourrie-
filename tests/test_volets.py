"""Volets : note CVSS et priorité (cyber), branche et version conseillée (ASI), règles CERT-FR (IA)."""
import pytest
from pydantic import ValidationError

from volet_asi_finvie import branche_de, version_conseillee
from volet_cyber_vulnerabilites import note_cvss, priorite, produit_vulnerable
from volet_ia_certfr import AvisCertFR, appliquer_regles


def test_note_cvss_31_preferee():
    metriques = {
        "cvssMetricV40": [{"type": "Secondary", "cvssData": {"version": "4.0", "baseScore": 9.3,
                                                             "baseSeverity": "CRITICAL"}}],
        "cvssMetricV31": [{"type": "Secondary", "cvssData": {"version": "3.1", "baseScore": 7.0,
                                                             "baseSeverity": "HIGH"}},
                          {"type": "Primary", "cvssData": {"version": "3.1", "baseScore": 7.5,
                                                           "baseSeverity": "HIGH"}}],
    }
    assert note_cvss(metriques) == ("3.1", 7.5, "HIGH")


def test_note_cvss_2_gravite_hors_cvssdata():
    metriques = {"cvssMetricV2": [{"cvssData": {"version": "2.0", "baseScore": 5.0}, "baseSeverity": "MEDIUM"}]}
    assert note_cvss(metriques) == ("2.0", 5.0, "MEDIUM")


def test_produit_seulement_plateforme_ecarte():
    # Comme CVE-2020-29396 : Odoo est vulnérable, Python n'est que la plateforme
    cve = {"configurations": [{"nodes": [
        {"cpeMatch": [{"vulnerable": True, "criteria": "cpe:2.3:a:odoo:odoo:*:*:*:*:*:*:*:*"}]},
        {"cpeMatch": [{"vulnerable": False, "criteria": "cpe:2.3:a:python:python:*:*:*:*:*:*:*:*"}]},
    ]}]}
    assert produit_vulnerable(cve, "odoo:odoo")
    assert not produit_vulnerable(cve, "python:python")


@pytest.mark.parametrize("gravite, exposition, attendu", [
    ("CRITICAL", "interne", 1), ("HIGH", "Internet", 1), ("HIGH", "interne", 2),
    ("MEDIUM", "Internet", 2), ("MEDIUM", "interne", 3), ("LOW", "Internet", 3), (None, "Internet", 3),
])
def test_priorite_gravite_croisee_avec_exposition(gravite, exposition, attendu):
    assert priorite(gravite, exposition) == attendu


BRANCHES = [
    {"name": "3.13", "releaseDate": "2024-10-07", "isEol": False, "isMaintained": True,
     "latest": {"name": "3.13.9"}},
    {"name": "3.9", "releaseDate": "2020-10-05", "isEol": True, "eolFrom": "2025-10-31",
     "isMaintained": False, "latest": {"name": "3.9.25"}},
]


def test_branche_de_la_version():
    assert branche_de("3.9.21", BRANCHES)["name"] == "3.9"
    assert branche_de("3.91.0", BRANCHES) is None   # 3.91 n'est pas la branche 3.9


def test_version_conseillee():
    assert version_conseillee(BRANCHES) == "3.13.9"


AVIS = {
    "reference": "CERTFR-2026-AVI-1640",
    "title": "Multiples vulnérabilités dans les produits IBM",
    "revisions": [{"revision_date": "2026-11-28T00:00:00"}, {"revision_date": "2026-11-27T00:00:00"}],
    "affected_systems": [{"product": {"name": "Db2", "vendor": {"name": "IBM"}}},
                         {"product": {"name": "Db2", "vendor": {"name": "IBM"}}},
                         {"product": {"name": "IBM QRadar", "vendor": {"name": "IBM"}}}],
    "risks": [{"description": "Déni de service à distance"}],
    "cves": [{"name": "CVE-2026-91333"}],
    "content": "## Solutions\n\nSe référer au bulletin\nde l'éditeur.\n\n## Documentation\n\nlien",
}


def test_regles_certfr():
    champs = appliquer_regles(AVIS)
    assert champs["date_publication"] == "2026-11-27"           # la première révision
    assert champs["produits"] == ["IBM Db2", "IBM QRadar"]      # sans doublon ni « IBM IBM »
    assert champs["correctif"] == "Se référer au bulletin de l'éditeur."
    assert AvisCertFR(**champs).cves == ["CVE-2026-91333"]


def test_avis_choisis_selon_l_inventaire_du_jour(tmp_path, monkeypatch):
    import json
    import sqlite3

    import stockage
    import volet_ia_certfr as vi
    con = sqlite3.connect(":memory:")
    con.executescript(stockage.SCHEMA)
    for reference, nom in [("CERTFR-2026-AVI-0001", "PostgreSQL"), ("CERTFR-2026-AVI-0002", "PostgreSQL Anonymizer")]:
        con.execute("INSERT INTO avis_certfr VALUES (?, 't', '2026-11-01', 'postgresql', '', '2026-11-28')",
                    (reference,))
        (tmp_path / f"{reference}.json").write_text(json.dumps({"revision": "2026-11-01", "avis": {
            "reference": reference, "affected_systems": [{"product": {"name": nom}}]}}))
    # Un avis d'un ancien inventaire, présent dans le cache mais pas dans la table du jour
    (tmp_path / "CERTFR-2026-AVI-0003.json").write_text(json.dumps({"revision": "2026-11-20", "avis": {
        "reference": "CERTFR-2026-AVI-0003", "affected_systems": [{"product": {"name": "OpenSSL"}}]}}))
    monkeypatch.setattr(vi, "CACHE", tmp_path)
    monkeypatch.setattr(vi, "INDEX", tmp_path / "absent.json")
    assert [a["reference"] for a in vi.choisir_avis(con)] == ["CERTFR-2026-AVI-0001"]


def test_cve_mal_formee_rejetee():
    champs = appliquer_regles(AVIS) | {"cves": ["CVE-26-1"]}
    with pytest.raises(ValidationError):
        AvisCertFR(**champs)
