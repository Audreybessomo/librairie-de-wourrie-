"""Volet cybersécurité : croiser l'inventaire du SI avec la NVD et le CERT-FR.

1. NVD : pour chaque composant, les CVE qui touchent exactement sa version
   (recherche par CPE avec le paramètre virtualMatchString, qui tient compte des plages de versions).
2. CERT-FR : les avis dont le titre cite un produit de l'inventaire (depuis DEPUIS), puis les CVE
   de ces avis. Une CVE de la NVD citée par un avis est ainsi confirmée par le CERT-FR.
3. Classement : la gravité (note CVSS) croisée avec l'exposition du serveur (Internet ou interne).

Usage : python volet_cyber_vulnerabilites.py
« This product uses the NVD API but is not endorsed or certified by the NVD. »
"""
import json
import re
from datetime import date, datetime

import requests

import referentiels
import stockage
from outils import journal
from sources_publiques import ClientPublic

log = journal("cyber")
API_NVD = "https://services.nvd.nist.gov/rest/json/cves/2.0"
INDEX_CERTFR = "https://cert.cyber.gouv.fr/avis/json/"
AVIS_CERTFR = "https://cert.cyber.gouv.fr/avis/{reference}/json/"
CACHE_CERTFR = stockage.DOSSIER / "certfr"
DEPUIS = "2023-01-01"  # avis du CERT-FR pris en compte : révisés depuis cette date
GRAVITES = {"CRITICAL": "critique", "HIGH": "élevée", "MEDIUM": "moyenne", "LOW": "faible"}


def note_cvss(metriques):
    """(version CVSS, score, gravité) : CVSS 3.1 de préférence, sinon 4.0, 3.0 ou 2."""
    for cle in ("cvssMetricV31", "cvssMetricV40", "cvssMetricV30", "cvssMetricV2"):
        liste = metriques.get(cle)
        if liste:
            m = next((x for x in liste if x.get("type") == "Primary"), liste[0])
            d = m["cvssData"]
            return d.get("version"), d.get("baseScore"), d.get("baseSeverity") or m.get("baseSeverity")
    return None, None, None


def priorite(gravite, exposition):
    """1 urgent, 2 important, 3 à planifier : la gravité croisée avec l'exposition du serveur."""
    expose = exposition.lower() == "internet"
    if gravite == "CRITICAL" or (gravite == "HIGH" and expose):
        return 1
    if gravite == "HIGH" or (gravite == "MEDIUM" and expose):
        return 2
    return 3


def produit_vulnerable(cve, cpe):
    """Vrai si le produit est marqué « vulnérable » dans la configuration de la CVE, et pas seulement
    cité comme plateforme d'un autre logiciel (par exemple « Odoo fonctionnant sous Python »)."""
    return any(m.get("vulnerable") and f":{cpe}:" in m.get("criteria", "")
               for configuration in cve.get("configurations", [])
               for noeud in configuration.get("nodes", [])
               for m in noeud.get("cpeMatch", []))


def cves_nvd(client, produit, version):
    """CVE de la NVD qui touchent cette version du produit, toutes pages de résultats confondues."""
    trouvees, ecartees = {}, set()
    for cpe in referentiels.cpe(produit):
        debut = 0
        while True:
            try:
                rep = client.get(API_NVD, params={"virtualMatchString": f"cpe:2.3:a:{cpe}:{version}",
                                                  "resultsPerPage": 2000, "startIndex": debut})
            except requests.HTTPError as erreur:
                log.warning("NVD : recherche impossible pour %s %s (%s)", cpe, version, erreur)
                break
            page = rep.json()
            for v in page["vulnerabilities"]:
                cve = v["cve"]
                if not produit_vulnerable(cve, cpe):
                    ecartees.add(cve["id"])
                    continue
                cvss_version, score, gravite = note_cvss(cve.get("metrics", {}))
                description = next((d["value"] for d in cve["descriptions"] if d["lang"] == "en"), "")
                trouvees[cve["id"]] = {"cve": cve["id"], "publiee": cve.get("published", "")[:10],
                                       "cvss_version": cvss_version, "score": score,
                                       "gravite": gravite, "description": description}
            debut += page["resultsPerPage"]
            if page["resultsPerPage"] == 0 or debut >= page["totalResults"]:
                break
    if ecartees - trouvees.keys():
        log.info("NVD : %s %s : CVE écartées (produit seulement plateforme) : %s",
                 produit, version, ", ".join(sorted(ecartees - trouvees.keys())))
    return list(trouvees.values())


def avis_du_certfr(client, produits):
    """Avis du CERT-FR dont le titre cite un produit de l'inventaire, avec leurs CVE.
    Chaque avis est gardé en cache et n'est retéléchargé que s'il a été révisé."""
    index = client.get(INDEX_CERTFR).json()
    (stockage.DOSSIER / "references").mkdir(exist_ok=True)
    (stockage.DOSSIER / "references" / "certfr_avis.json").write_text(
        json.dumps(index, ensure_ascii=False), encoding="utf-8")
    CACHE_CERTFR.mkdir(parents=True, exist_ok=True)

    resultats = []
    for produit in produits:
        motif = re.compile(rf"\b{re.escape(referentiels.mot_certfr(produit))}\b", re.IGNORECASE)
        for entree in index:
            if entree["last_revision_date"][:10] < DEPUIS or not motif.search(entree["title"]):
                continue
            cache = CACHE_CERTFR / f"{entree['reference']}.json"
            if cache.exists() and json.loads(cache.read_text(encoding="utf-8"))["revision"] == entree["last_revision_date"]:
                avis = json.loads(cache.read_text(encoding="utf-8"))["avis"]
            else:
                try:
                    avis = client.get(AVIS_CERTFR.format(reference=entree["reference"])).json()
                except requests.RequestException as erreur:
                    log.warning("CERT-FR : avis %s ignoré (%s)", entree["reference"], erreur)
                    continue
                cache.write_text(json.dumps({"revision": entree["last_revision_date"], "avis": avis},
                                            ensure_ascii=False), encoding="utf-8")
            resultats.append({"reference": entree["reference"], "titre": entree["title"],
                              "date_revision": entree["last_revision_date"][:10], "produit": produit,
                              "cves": sorted({c["name"] for c in avis.get("cves", [])})})
    return resultats


def croiser(con=None):
    jour = date.today().isoformat()
    debut = datetime.now().isoformat(timespec="seconds")
    con = con or stockage.connexion()
    composants = [dict(zip(("produit", "version", "serveur", "exposition"), ligne)) for ligne in con.execute(
        """SELECT produit, version, serveur, exposition FROM inventaire
           WHERE date_collecte = (SELECT MAX(date_collecte) FROM inventaire)""")]
    if not composants:
        raise RuntimeError("Inventaire vide : lancer d'abord mission3_client.py")
    client = ClientPublic()

    avis = avis_du_certfr(client, sorted({c["produit"] for c in composants}))
    con.execute("DELETE FROM avis_certfr WHERE date_collecte = ?", (jour,))
    con.executemany("INSERT INTO avis_certfr VALUES (?, ?, ?, ?, ?, ?)",
                    [(a["reference"], a["titre"], a["date_revision"], a["produit"],
                      ", ".join(a["cves"]), jour) for a in avis])
    log.info("CERT-FR : %d avis citent un produit de l'inventaire depuis %s", len(avis), DEPUIS)

    con.execute("DELETE FROM vulnerabilites WHERE date_collecte = ?", (jour,))
    for c in composants:
        cves = cves_nvd(client, c["produit"], c["version"])
        for v in cves:
            cites = [a["reference"] for a in avis if a["produit"] == c["produit"] and v["cve"] in a["cves"]]
            con.execute("INSERT OR REPLACE INTO vulnerabilites VALUES "
                        "(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (c["produit"], c["version"], c["serveur"], c["exposition"], v["cve"],
                         v["publiee"], v["cvss_version"], v["score"], v["gravite"],
                         priorite(v["gravite"], c["exposition"]), ", ".join(cites),
                         v["description"], jour))
        log.info("NVD : %s %s (%s, %s) : %d CVE", c["produit"], c["version"], c["serveur"],
                 c["exposition"], len(cves))
    con.commit()
    for site, n in client.nb_requetes.items():
        con.execute("INSERT INTO executions VALUES (?, ?, ?, ?)",
                    (debut, f"cyber ({site})", n, client.nb_refus[site]))
    con.commit()
    return con


def afficher(con):
    print("=== Vulnérabilités par priorité (gravité x exposition) ===")
    for prio, produit, version, serveur, exposition, cve, score, gravite, avis in con.execute(
            """SELECT priorite, produit, version, serveur, exposition, cve, score, gravite, avis_certfr
               FROM vulnerabilites WHERE date_collecte = (SELECT MAX(date_collecte) FROM vulnerabilites)
               ORDER BY priorite, score DESC"""):
        print(f"P{prio}  {cve:16} {score or '-':>4} {GRAVITES.get(gravite, '?'):8} {produit} {version} "
              f"sur {serveur} ({exposition}){'  CERT-FR : ' + avis if avis else ''}")


if __name__ == "__main__":
    afficher(croiser())
