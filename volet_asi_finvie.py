"""Volet ASI (version de base) : fins de support et plan de mise à jour.

1. Interroge endoflife.date (API v1, en version bêta) pour chaque composant de l'inventaire.
2. Trouve la branche de la version installée (3.9.21 -> branche 3.9) et sa date de fin de support.
3. Propose un plan de mise à jour ordonné : d'abord les composants qui ont des vulnérabilités
   urgentes (volet cyber), de la plus grave à la moins grave ; puis ceux en fin de vie ; puis les autres.
L'exécution quotidienne est planifiée avec cron : voir crontab.txt.

Usage : python volet_asi_finvie.py
"""
from datetime import date, datetime

import requests

import referentiels
import stockage
from outils import journal
from sources_publiques import ClientPublic

log = journal("asi")
API = "https://endoflife.date/api/v1/products/{produit}/"


def branche_de(version, branches):
    """La branche dont le nom est le plus long début de la version : 3.9.21 -> 3.9."""
    candidates = [b for b in branches if version == b["name"] or version.startswith(b["name"] + ".")]
    return max(candidates, key=lambda b: len(b["name"]), default=None)


def version_conseillee(branches):
    """Dernière version publiée de la branche maintenue la plus récente."""
    maintenues = [b for b in branches if b.get("isMaintained")]
    if not maintenues:
        return None
    recente = max(maintenues, key=lambda b: b.get("releaseDate") or "")
    return (recente.get("latest") or {}).get("name") or recente["name"]


def verifier(con=None):
    jour = date.today().isoformat()
    debut = datetime.now().isoformat(timespec="seconds")
    con = con or stockage.connexion()
    composants = con.execute("""SELECT produit, version, serveur, exposition FROM inventaire
                                WHERE date_collecte = (SELECT MAX(date_collecte) FROM inventaire)""").fetchall()
    if not composants:
        raise RuntimeError("Inventaire vide : lancer d'abord mission3_client.py")
    client = ClientPublic()
    con.execute("DELETE FROM fin_de_vie WHERE date_collecte = ?", (jour,))
    for produit, version, serveur, exposition in composants:
        try:
            branches = client.get(API.format(produit=referentiels.endoflife(produit))).json()["result"]["releases"]
        except (requests.RequestException, KeyError) as erreur:
            log.warning("endoflife.date : %s inconnu ou indisponible (%s)", produit, erreur)
            branches = []
        b = branche_de(version, branches)
        con.execute("INSERT INTO fin_de_vie VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (
            produit, version, serveur, exposition,
            b["name"] if b else None,
            int(bool(b["isEol"])) if b else None,
            b.get("eolFrom") if b else None,
            (b.get("latest") or {}).get("name") if b else None,
            version_conseillee(branches),
            jour))
        log.info("%s %s : branche %s, %s", produit, version, b["name"] if b else "?",
                 ("en fin de vie depuis " + str(b.get("eolFrom"))) if b and b["isEol"]
                 else ("maintenue" if b else "inconnue"))
    con.commit()
    for site, n in client.nb_requetes.items():
        con.execute("INSERT INTO executions VALUES (?, ?, ?, ?)",
                    (debut, f"asi ({site})", n, client.nb_refus[site]))
    con.commit()
    return con


def plan_de_mise_a_jour(con):
    """Composants dans l'ordre où les mettre à jour, avec l'action conseillée."""
    lignes = con.execute("""
        SELECT f.produit, f.version, f.serveur, f.exposition, f.branche, f.en_fin_de_vie, f.date_fin,
               f.derniere_version, f.version_conseillee,
               (SELECT COUNT(*) FROM vulnerabilites v WHERE v.produit = f.produit AND v.serveur = f.serveur
                  AND v.priorite = 1 AND v.date_collecte = (SELECT MAX(date_collecte) FROM vulnerabilites)),
               (SELECT COUNT(*) FROM vulnerabilites v WHERE v.produit = f.produit AND v.serveur = f.serveur
                  AND v.date_collecte = (SELECT MAX(date_collecte) FROM vulnerabilites)),
               (SELECT MAX(score) FROM vulnerabilites v WHERE v.produit = f.produit AND v.serveur = f.serveur
                  AND v.priorite = 1 AND v.date_collecte = (SELECT MAX(date_collecte) FROM vulnerabilites))
        FROM fin_de_vie f WHERE f.date_collecte = (SELECT MAX(date_collecte) FROM fin_de_vie)""").fetchall()
    plan = []
    for (produit, version, serveur, exposition, branche, eol, date_fin,
         derniere, conseillee, urgentes, total, score_max) in lignes:
        if eol:
            action = f"migrer vers {conseillee} (branche {branche} sans support depuis {date_fin})"
        elif derniere and derniere != version:
            action = f"appliquer le correctif {derniere} (branche {branche} maintenue)"
        elif branche:
            action = "à jour : surveiller"
        else:
            action = "branche inconnue : vérifier à la main"
        plan.append({"produit": produit, "version": version, "serveur": serveur, "exposition": exposition,
                     "en_fin_de_vie": eol, "vulns_urgentes": urgentes, "vulns": total,
                     "score_max": score_max or 0, "action": action})
    # 1. composants avec des vulnérabilités urgentes, de la plus grave à la moins grave ;
    # 2. puis composants en fin de vie (exposés à Internet d'abord) ; 3. puis les autres.
    plan.sort(key=lambda p: (0 if p["vulns_urgentes"] else 1,
                             -p["score_max"],
                             0 if p["en_fin_de_vie"] else 1,
                             0 if p["exposition"].lower() == "internet" else 1,
                             -p["vulns_urgentes"], -p["vulns"]))
    return plan


def afficher(con):
    print("=== Plan de mise à jour ordonné ===")
    for rang, p in enumerate(plan_de_mise_a_jour(con), 1):
        print(f"{rang}. {p['produit']} {p['version']} sur {p['serveur']} ({p['exposition']}) : {p['action']} "
              f"[{p['vulns_urgentes']} vulnérabilité(s) urgente(s) sur {p['vulns']}]")


if __name__ == "__main__":
    afficher(verifier())
