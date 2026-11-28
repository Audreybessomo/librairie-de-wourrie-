"""Petites fonctions communes à toutes les missions."""
import logging
import re

import stockage


def nombre(texte):
    """'17 500 FCFA' -> 17500 ; None s'il n'y a aucun chiffre."""
    chiffres = re.sub(r"\D", "", texte or "")
    return int(chiffres) if chiffres else None


def fcfa(x, decimales=0):
    """17500 -> '17 500 FCFA' (espace comme séparateur des milliers)."""
    return f"{x:,.{decimales}f} FCFA".replace(",", " ")


def ecart_fcfa(x):
    """1000 -> '+1 000 FCFA' : un écart, toujours avec son signe."""
    return f"{x:+,} FCFA".replace(",", " ")


def journal(nom):
    """Journal de l'observatoire : affiché à l'écran et écrit dans donnees/collecte.log."""
    stockage.DOSSIER.mkdir(exist_ok=True)
    logging.basicConfig(  # ne configure qu'une fois, même si plusieurs missions l'appellent
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        handlers=[logging.FileHandler(stockage.DOSSIER / "collecte.log", encoding="utf-8"),
                  logging.StreamHandler()],
    )
    return logging.getLogger(nom)
