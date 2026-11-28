"""Mission 3 : espace client, factures, inventaire et journaux.

1. Connexion avec Playwright (connexion.py) ; la suite se fait avec requests et la même session.
2. Espace client : catégorie suivie et liste des factures.
3. Factures PDF : téléchargement, puis extraction des lignes et du total affiché (pdfplumber).
4. Inventaire : appel direct de l'API que la page /dsi/inventaire appelle en JavaScript.
5. Journaux : téléchargement du journal du 3 novembre et du journal de nos propres accès.
Tout est enregistré dans SQLite avec la date de collecte et les jetons de contrôle.

Usage : python mission3_client.py
"""
import io
import re
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse

import pdfplumber
from bs4 import BeautifulSoup

import stockage
import structure_site as S
from connexion import se_connecter
from outils import journal, nombre
from wouri_client import ClientWouri

log = journal("mission3")
DOSSIER_FACTURES = stockage.DOSSIER / "factures"
DOSSIER_JOURNAUX = stockage.DOSSIER / "journaux"


def lire_compte(url, html):
    """Catégorie suivie et liste des factures de l'espace client."""
    soup = BeautifulSoup(html, "lxml")
    categorie = soup.select_one(S.COMPTE_CATEGORIE).get_text(strip=True)
    factures = []
    for ligne in soup.select(S.COMPTE_FACTURES):
        cellules = ligne.find_all("td")
        lien = ligne.select_one("a[href]")
        if len(cellules) < 3 or not lien:
            continue  # ligne d'en-tête
        factures.append({
            "numero": cellules[0].get_text(strip=True),
            "date_facture": datetime.strptime(cellules[1].get_text(strip=True), "%d/%m/%Y").date(),
            "total_compte": nombre(cellules[2].get_text()),
            "chemin_pdf": urlparse(urljoin(url, lien["href"])).path,
        })
    return categorie, factures


def lire_facture(contenu):
    """Lignes, total affiché et jeton de contrôle d'une facture PDF."""
    with pdfplumber.open(io.BytesIO(contenu)) as pdf:
        texte = "\n".join(page.extract_text() or "" for page in pdf.pages)
        tableaux = [tableau for page in pdf.pages for tableau in page.extract_tables()]

    lignes = []
    for tableau in tableaux:
        for cellules in tableau[1:]:  # la première ligne de chaque tableau est l'en-tête
            if len(cellules) < 5:
                continue
            isbn, titre, quantite, prix_unitaire, total = cellules[:5]
            ligne = {"isbn": (isbn or "").strip(), "titre": (titre or "").strip(),
                     "quantite": nombre(quantite), "prix_unitaire": nombre(prix_unitaire),
                     "total": nombre(total)}
            if None in ligne.values() or not ligne["isbn"]:
                log.warning("ligne de facture illisible, ignorée : %s", cellules)
                continue
            lignes.append(ligne)

    total = re.search(S.PDF_TOTAL, texte)
    controle = re.search(S.PDF_CONTROLE, texte)
    return lignes, nombre(total.group(1)) if total else None, controle.group(1) if controle else None


def collecter():
    jour = date.today().isoformat()
    debut = datetime.now().isoformat(timespec="seconds")
    client = ClientWouri()
    con = stockage.connexion()

    # 1 et 2. Connexion et espace client
    url, html = se_connecter(client)
    categorie, factures = lire_compte(url, html)
    con.execute("INSERT OR REPLACE INTO compte VALUES (?, ?, ?)",
                (jour, categorie, client.jetons.get(urlparse(url).path)))
    log.info("connectée : catégorie suivie « %s », %d factures", categorie, len(factures))

    # 3. Factures PDF
    DOSSIER_FACTURES.mkdir(parents=True, exist_ok=True)
    for facture in factures:
        rep = client.get(facture["chemin_pdf"])
        rep.raise_for_status()
        fichier = DOSSIER_FACTURES / Path(facture["chemin_pdf"]).name
        fichier.write_bytes(rep.content)
        lignes, total_pdf, jeton = lire_facture(rep.content)
        if jeton:
            client.jetons[facture["chemin_pdf"]] = jeton
        con.execute("INSERT OR REPLACE INTO factures VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (facture["numero"], facture["date_facture"].isoformat(), facture["total_compte"],
                     total_pdf, f"donnees/factures/{fichier.name}", jeton, jour))
        con.execute("DELETE FROM lignes_facture WHERE numero = ? AND date_collecte = ?",
                    (facture["numero"], jour))
        con.executemany("INSERT INTO lignes_facture VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        [(facture["numero"], rang, l["isbn"], l["titre"], l["quantite"],
                          l["prix_unitaire"], l["total"], jour) for rang, l in enumerate(lignes, 1)])
        log.info("facture %s : %d lignes, total affiché %s FCFA", facture["numero"], len(lignes), total_pdf)

    # 4. Inventaire : un seul appel à l'API, au lieu d'un navigateur qui exécute le JavaScript
    rep = client.get(S.DSI_API_INVENTAIRE)
    rep.raise_for_status()
    donnees = rep.json()
    jeton = donnees.get(S.API_INVENTAIRE_CONTROLE)
    if jeton:
        client.jetons[S.DSI_API_INVENTAIRE] = jeton
    composants = [{colonne: c.get(cle) for colonne, cle in S.API_INVENTAIRE_CHAMPS.items()}
                  for c in donnees[S.API_INVENTAIRE_LISTE]]
    con.execute("DELETE FROM inventaire WHERE date_collecte = ?", (jour,))
    con.executemany("INSERT INTO inventaire VALUES (:produit, :libelle, :version, :serveur, "
                    ":exposition, :jeton, :jour)",
                    [dict(c, jeton=jeton, jour=jour) for c in composants])
    log.info("inventaire : %d composants", len(composants))

    # 5. Journaux : tous les fichiers proposés par la page des journaux
    DOSSIER_JOURNAUX.mkdir(parents=True, exist_ok=True)
    page = client.get(S.DSI_JOURNAUX)
    for lien in BeautifulSoup(page.text, "lxml").select(S.DSI_LIENS_JOURNAUX):
        chemin = urlparse(urljoin(page.url, lien["href"])).path
        rep = client.get(chemin)
        rep.raise_for_status()
        (DOSSIER_JOURNAUX / Path(chemin).name).write_bytes(rep.content)
        log.info("journal %s : %d lignes", Path(chemin).name, rep.text.count("\n"))

    con.commit()
    stockage.enregistrer_controles(con, client.jetons, jour)
    stockage.enregistrer_execution(con, debut, "mission3", client)
    log.info("mission 3 terminée : %d requêtes, %d réponses 429", client.nb_requetes, client.nb_429)
    return con


if __name__ == "__main__":
    collecter()
