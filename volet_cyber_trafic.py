"""Volet cybersécurité : analyse des journaux d'accès du site Wouri.

1. Identifier le robot responsable du ralentissement du 3 novembre (version de base).
2. Règle de détection : isoler ce robot sans bloquer les visiteurs ni le robot d'indexation,
   et mesurer ses faux positifs pour plusieurs seuils.
3. Vérifier si un robot usurpe l'identité d'un robot connu : on compare l'adresse IP aux
   listes officielles publiées par Bing et Google (donnees/references/).
4. Analyser notre propre trace dans le journal de nos accès.

Usage : python volet_cyber_trafic.py
"""
import ipaddress
import json
import re
from collections import Counter, defaultdict
from datetime import datetime

import stockage
from wouri_client import USER_AGENT

JOURNAUX = stockage.DOSSIER / "journaux"   # rempli par mission3_client.py
REFERENCES = stockage.DOSSIER / "references"


def trouver_journal(motif):
    """Le journal téléchargé dont le nom correspond au motif (le nom exact peut changer)."""
    trouves = sorted(JOURNAUX.glob(motif))
    if not trouves:
        raise FileNotFoundError(f"Aucun journal {motif} dans {JOURNAUX} : lancer mission3_client.py")
    return trouves[-1]

# Format « Combined Log Format » : IP - - [date] "MÉTHODE chemin PROTOCOLE" code taille "referer" "UA"
FORMAT_LIGNE = re.compile(
    r'(?P<ip>\S+) \S+ \S+ \[(?P<quand>[^\]]+)\] "(?P<methode>\S+) (?P<chemin>\S+)[^"]*" '
    r'(?P<code>\d{3}) (?P<taille>\d+|-) "[^"]*" "(?P<ua>[^"]*)"')

# Robots connus : mot du User-Agent -> fichier des adresses officielles
ROBOTS_CONNUS = {"bingbot": "bingbot.json", "Googlebot": "googlebot.json"}
# Listes officielles publiées par Microsoft et Google (autorisées par leur robots.txt)
ADRESSES_OFFICIELLES = {
    "bingbot.json": "https://www.bing.com/toolbox/bingbot.json",
    "googlebot.json": "https://developers.google.com/static/search/apis/ipranges/googlebot.json",
}


def telecharger_references(age_max_jours=7):
    """Télécharge les listes officielles d'adresses si elles manquent ou datent de plus d'une semaine."""
    import time

    from sources_publiques import ClientPublic
    REFERENCES.mkdir(parents=True, exist_ok=True)
    client = None
    for fichier, url in ADRESSES_OFFICIELLES.items():
        chemin = REFERENCES / fichier
        if chemin.exists() and time.time() - chemin.stat().st_mtime < age_max_jours * 86400:
            continue
        client = client or ClientPublic()
        chemin.write_bytes(client.get(url).content)

# Règle de détection retenue : plus de SEUIL pages (hors CSS, images…) dans une même minute
SEUIL_PAGES_MINUTE = 30
SEUILS_TESTES = [3, 5, 10, 20, 30, 60, 120]


def lire_journal(chemin):
    lignes, illisibles = [], 0
    for brut in open(chemin, encoding="utf-8"):
        m = FORMAT_LIGNE.match(brut)
        if not m:
            illisibles += 1
            continue
        l = m.groupdict()
        l["quand"] = datetime.strptime(l["quand"], "%d/%b/%Y:%H:%M:%S %z")
        l["code"] = int(l["code"])
        lignes.append(l)
    return lignes, illisibles


def est_ressource(chemin):
    """CSS, scripts, images… : un navigateur les charge par rafales avec chaque page."""
    return chemin.startswith("/static/") or chemin.endswith((".css", ".js", ".png", ".jpg", ".ico", ".svg"))


def zone(chemin):
    """/livre/la-nuit-d-akwa-17.html -> /livre/ : pour résumer les pages visées."""
    chemin = chemin.split("?")[0]
    return chemin if chemin.count("/") <= 1 else "/" + chemin.split("/")[1] + "/"


def profils(lignes):
    """Résumé du comportement de chaque adresse IP."""
    par_ip = defaultdict(list)
    for l in lignes:
        par_ip[l["ip"]].append(l)
    resultat = {}
    for ip, ls in par_ip.items():
        pages = [l for l in ls if not est_ressource(l["chemin"])]
        resultat[ip] = {
            "ip": ip,
            "requetes": len(ls),
            "debut": min(l["quand"] for l in ls),
            "fin": max(l["quand"] for l in ls),
            "max_seconde": max(Counter(l["quand"] for l in ls).values()),
            "max_minute": max(Counter(l["quand"].replace(second=0) for l in ls).values()),
            "max_pages_minute": max(Counter(l["quand"].replace(second=0) for l in pages).values(), default=0),
            "codes": Counter(l["code"] for l in ls),
            "user_agents": Counter(l["ua"] for l in ls),
            "zones": Counter(zone(l["chemin"]) for l in ls),
            "robots_lu": any(l["chemin"] == "/robots.txt" for l in ls),
        }
    return resultat


def identifier_robot(profils_ip):
    """Le robot du ralentissement : l'adresse au plus fort débit de pages par minute."""
    return max(profils_ip.values(), key=lambda p: (p["max_pages_minute"], p["requetes"]))


def evaluer_regle(profils_ip, robot_ip, seuil):
    """Adresses signalées par la règle ; faux positifs = adresses légitimes signalées."""
    signalees = {ip for ip, p in profils_ip.items() if p["max_pages_minute"] > seuil}
    faux_positifs = signalees - {robot_ip}
    legitimes = len(profils_ip) - 1
    return {"seuil": seuil, "signalees": len(signalees), "faux_positifs": len(faux_positifs),
            "taux_faux_positifs": len(faux_positifs) / legitimes if legitimes else 0.0,
            "robot_detecte": robot_ip in signalees}


def plages_officielles(fichier):
    donnees = json.load(open(REFERENCES / fichier, encoding="utf-8"))
    return [ipaddress.ip_network(p.get("ipv4Prefix") or p.get("ipv6Prefix")) for p in donnees["prefixes"]]


def verifier_identites(profils_ip):
    """Pour chaque adresse qui se dit robot connu : son adresse est-elle dans la liste officielle ?"""
    plages = {nom: plages_officielles(f) for nom, f in ROBOTS_CONNUS.items() if (REFERENCES / f).exists()}
    verdicts = []
    for ip, p in profils_ip.items():
        for ua in p["user_agents"]:
            for nom, reseaux in plages.items():
                if nom.lower() in ua.lower():
                    authentique = any(ipaddress.ip_address(ip) in r for r in reseaux)
                    verdicts.append({"ip": ip, "robot_annonce": nom, "authentique": authentique,
                                     "requetes": p["requetes"]})
    return verdicts


def rafales_de(lignes):
    """Secondes pendant lesquelles plusieurs requêtes ont été envoyées."""
    par_seconde = defaultdict(list)
    for l in lignes:
        par_seconde[l["quand"]].append(f"{l['methode']} {l['chemin']}")
    return {quand: requetes for quand, requetes in par_seconde.items() if len(requetes) > 1}


def analyser_ma_trace(chemin=None):
    """Notre trace. Le journal de nos accès peut aussi contenir notre navigation manuelle
    (autre User-Agent) : le rythme est mesuré sur les seules requêtes de l'observatoire."""
    lignes, _ = lire_journal(chemin or trouver_journal("*acces*.log"))
    notre = [l for l in lignes if l["ua"] == USER_AGENT]
    intervalles = [(b["quand"] - a["quand"]).total_seconds() for a, b in zip(notre, notre[1:])]
    return {
        "requetes": len(lignes),
        "debut": lignes[0]["quand"] if lignes else None,
        "fin": lignes[-1]["quand"] if lignes else None,
        "user_agents": Counter(l["ua"] for l in lignes),
        "avec_notre_ua": len(notre),
        "navigation_manuelle": len(lignes) - len(notre),
        # Rythme de l'observatoire seul. Une rafale peut venir du navigateur (Playwright), qui suit
        # une redirection ou charge les ressources d'une page sans attendre le délai du robots.txt.
        "max_seconde": max(Counter(l["quand"] for l in notre).values(), default=0),
        "intervalle_median": sorted(intervalles)[len(intervalles) // 2] if intervalles else None,
        "rafales": rafales_de(notre),
        "rafales_manuelles": rafales_de([l for l in lignes if l["ua"] != USER_AGENT]),
        "codes": Counter(l["code"] for l in notre),
        "zones": Counter(zone(l["chemin"]) for l in notre),
    }


def analyser():
    telecharger_references()
    lignes, illisibles = lire_journal(trouver_journal("incident*.log"))
    profils_ip = profils(lignes)
    robot = identifier_robot(profils_ip)
    return {
        "lignes": len(lignes), "illisibles": illisibles, "adresses": len(profils_ip),
        "robot": robot,
        "pages_robot": Counter(l["chemin"] for l in lignes if l["ip"] == robot["ip"]).most_common(5),
        "regle": evaluer_regle(profils_ip, robot["ip"], SEUIL_PAGES_MINUTE),
        "sensibilite": [evaluer_regle(profils_ip, robot["ip"], s) for s in SEUILS_TESTES],
        "max_legitimes": sorted((p["max_pages_minute"] for ip, p in profils_ip.items()
                                 if ip != robot["ip"]), reverse=True)[:3],
        "identites": verifier_identites(profils_ip),
        "ma_trace": analyser_ma_trace(),
    }


def afficher(a):
    r = a["robot"]
    print(f"Journal du 3 novembre : {a['lignes']} lignes ({a['illisibles']} illisibles), "
          f"{a['adresses']} adresses IP\n")
    print("=== 1. Robot responsable du ralentissement ===")
    print(f"Adresse IP     : {r['ip']}")
    print(f"User-Agent     : {', '.join(r['user_agents'])}")
    print(f"Période        : {r['debut']:%d/%m/%Y %H:%M:%S} -> {r['fin']:%H:%M:%S} "
          f"({(r['fin'] - r['debut']).total_seconds() / 60:.0f} minutes)")
    print(f"Requêtes       : {r['requetes']}")
    print(f"Débit maximal  : {r['max_seconde']} requêtes/seconde, {r['max_minute']} requêtes/minute")
    print(f"Codes reçus    : {dict(r['codes'])}")
    print(f"Pages visées   : {dict(r['zones'])} ; les plus demandées : {a['pages_robot']}")
    print(f"robots.txt lu  : {'oui' if r['robots_lu'] else 'non'}")

    print(f"\n=== 2. Règle de détection : plus de {SEUIL_PAGES_MINUTE} pages dans une même minute ===")
    g = a["regle"]
    print(f"Robot détecté : {'oui' if g['robot_detecte'] else 'NON'} ; "
          f"faux positifs : {g['faux_positifs']} sur {a['adresses'] - 1} adresses légitimes "
          f"({g['taux_faux_positifs']:.1%})")
    print(f"Débits légitimes les plus élevés (pages/minute) : {a['max_legitimes']}")
    print("Sensibilité au seuil :")
    for s in a["sensibilite"]:
        print(f"  seuil {s['seuil']:>4} pages/min : robot {'détecté' if s['robot_detecte'] else 'manqué '}, "
              f"{s['faux_positifs']:>3} faux positifs ({s['taux_faux_positifs']:.1%})")

    print("\n=== 3. Usurpation d'identité de robots connus ===")
    if not a["identites"]:
        print("Aucune adresse ne se présente comme un robot connu.")
    resume = Counter((v["robot_annonce"], v["authentique"]) for v in a["identites"])
    for (nom, authentique), n in resume.items():
        print(f"  {n} adresse(s) se disant {nom} : {'adresse officielle' if authentique else 'USURPATION'}")
    for ua in r["user_agents"]:
        connu = [nom for nom in ROBOTS_CONNUS if nom.lower() in ua.lower()]
        print(f"  Le robot du ralentissement annonce « {ua} » : "
              + (f"il se fait passer pour {connu[0]}" if connu else "il ne se fait passer pour aucun robot connu"))

    print("\n=== 4. Notre propre trace (journal de nos accès) ===")
    t = a["ma_trace"]
    print(f"Lignes : {t['requetes']}, du {t['debut']:%d/%m %H:%M} au {t['fin']:%d/%m %H:%M}")
    print(f"Requêtes de l'observatoire : {t['avec_notre_ua']} ; navigation manuelle (autre User-Agent) : "
          f"{t['navigation_manuelle']}")
    print(f"User-Agents vus : {dict(t['user_agents'])}")
    print(f"Observatoire : au plus {t['max_seconde']} requête(s)/seconde, intervalle médian "
          f"{t['intervalle_median']} s, codes {dict(t['codes'])}")
    print(f"Zones visitées par l'observatoire : {dict(t['zones'].most_common(8))}")
    print(f"Secondes avec plusieurs requêtes de l'observatoire : {len(t['rafales'])}")
    for quand, requetes in t["rafales"].items():
        print(f"  {quand:%d/%m %H:%M:%S} : {', '.join(requetes)}")
    print(f"Secondes avec plusieurs requêtes de la navigation manuelle : {len(t['rafales_manuelles'])}")


if __name__ == "__main__":
    afficher(analyser())
