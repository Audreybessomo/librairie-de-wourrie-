"""Observatoire du SI de la Librairie Wouri : exécution complète, à lancer chaque matin.

Étapes : catalogue (mission 2), espace client, factures, inventaire et journaux (mission 3),
vulnérabilités NVD et CERT-FR (volet cyber), fins de support (volet ASI), avis du CERT-FR (volet IA),
puis rapport quotidien (mission 4 et analyse du trafic).

L'observatoire repart d'une base vide sans intervention : les tables sont créées si besoin.
Une étape en échec n'arrête pas les suivantes ; le rapport signale ce qui manque.

Usage : python observatoire.py                # exécution complète (environ 10 à 15 minutes)
        python observatoire.py --vider        # supprime d'abord la base et les données collectées
        python observatoire.py --max-pages 2  # test rapide : catalogue limité à 2 pages
"""
import argparse
import shutil
import sys

import mission2_catalogue
import mission3_client
import rapport_quotidien
import stockage
import volet_asi_finvie
import volet_cyber_vulnerabilites
import volet_ia_certfr
from outils import journal

log = journal("observatoire")

# Données collectées : supprimées par --vider. Les caches de sources publiques
# (donnees/references, donnees/certfr) sont conservés : ils ne dépendent pas de la graine.
COLLECTE = ["wouri.db", "livres.jsonl", "rejets.jsonl", "avis_certfr.jsonl",
            "avis_certfr_rejets.jsonl", "factures", "journaux"]


def vider():
    for nom in COLLECTE:
        chemin = stockage.DOSSIER / nom
        if chemin.is_dir():
            shutil.rmtree(chemin)
        elif chemin.exists():
            chemin.unlink()
    log.info("base et données collectées supprimées")


def main():
    parametres = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parametres.add_argument("--vider", action="store_true", help="repartir d'une base vide")
    parametres.add_argument("--max-pages", type=int, help="limiter le catalogue (test)")
    args = parametres.parse_args()
    if args.vider:
        vider()

    etapes = [
        ("catalogue", lambda: mission2_catalogue.executer(args.max_pages)),
        ("espace client et inventaire", mission3_client.collecter),
        ("vulnérabilités", volet_cyber_vulnerabilites.croiser),
        ("fins de support", volet_asi_finvie.verifier),
        ("avis du CERT-FR", volet_ia_certfr.extraire),
    ]
    echecs = []
    for nom, etape in etapes:
        log.info("===== étape : %s =====", nom)
        try:
            etape()
        except Exception:
            log.exception("étape « %s » en échec", nom)
            echecs.append(nom)

    fichier = rapport_quotidien.produire(echecs)
    print(f"\nRapport : {fichier}")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
