"""Base SQLite de l'observatoire : création des tables et enregistrements communs."""
import sqlite3
from pathlib import Path

DOSSIER = Path(__file__).parent / "donnees"
FICHIER_BASE = DOSSIER / "wouri.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS controles (
    chemin TEXT NOT NULL,
    jeton  TEXT NOT NULL,
    jour   TEXT NOT NULL,
    PRIMARY KEY (chemin, jour)
);
CREATE TABLE IF NOT EXISTS livres (
    id            INTEGER NOT NULL,
    isbn          TEXT    NOT NULL,
    titre         TEXT    NOT NULL,
    auteur        TEXT    NOT NULL,
    categorie     TEXT    NOT NULL,
    prix          INTEGER NOT NULL,
    note          INTEGER NOT NULL,
    en_stock      INTEGER NOT NULL,
    quantite      INTEGER NOT NULL,
    parution      TEXT    NOT NULL,
    url           TEXT    NOT NULL,
    jeton         TEXT    NOT NULL,
    date_collecte TEXT    NOT NULL,
    PRIMARY KEY (id, date_collecte)
);
CREATE TABLE IF NOT EXISTS compte (
    date_collecte   TEXT PRIMARY KEY,
    categorie_suivie TEXT NOT NULL,
    jeton           TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS factures (
    numero        TEXT NOT NULL,
    date_facture  TEXT NOT NULL,
    total_compte  INTEGER,          -- total affiché dans la liste de l'espace client
    total_pdf     INTEGER,          -- total affiché dans la facture PDF
    fichier       TEXT NOT NULL,
    jeton         TEXT,             -- ligne « Contrôle » de la facture PDF
    date_collecte TEXT NOT NULL,
    PRIMARY KEY (numero, date_collecte)
);
CREATE TABLE IF NOT EXISTS lignes_facture (
    numero        TEXT NOT NULL,
    rang          INTEGER NOT NULL,
    isbn          TEXT NOT NULL,
    titre         TEXT NOT NULL,
    quantite      INTEGER NOT NULL,
    prix_unitaire INTEGER NOT NULL,
    total         INTEGER NOT NULL,
    date_collecte TEXT NOT NULL,
    PRIMARY KEY (numero, rang, date_collecte)
);
CREATE TABLE IF NOT EXISTS inventaire (
    produit       TEXT NOT NULL,
    libelle       TEXT NOT NULL,
    version       TEXT NOT NULL,
    serveur       TEXT NOT NULL,
    exposition    TEXT NOT NULL,
    jeton         TEXT,
    date_collecte TEXT NOT NULL,
    PRIMARY KEY (produit, serveur, date_collecte)
);
CREATE TABLE IF NOT EXISTS vulnerabilites (
    produit       TEXT NOT NULL,
    version       TEXT NOT NULL,
    serveur       TEXT NOT NULL,
    exposition    TEXT NOT NULL,
    cve           TEXT NOT NULL,
    publiee       TEXT,
    cvss_version  TEXT,
    score         REAL,
    gravite       TEXT,             -- CRITICAL, HIGH, MEDIUM, LOW (NVD)
    priorite      INTEGER,          -- 1 urgent, 2 important, 3 à planifier (gravité x exposition)
    avis_certfr   TEXT,             -- avis du CERT-FR qui citent cette CVE
    description   TEXT,
    date_collecte TEXT NOT NULL,
    PRIMARY KEY (produit, serveur, cve, date_collecte)
);
CREATE TABLE IF NOT EXISTS avis_certfr (
    reference     TEXT NOT NULL,
    titre         TEXT NOT NULL,
    date_revision TEXT,
    produit       TEXT NOT NULL,    -- produit de l'inventaire cité dans le titre
    cves          TEXT,
    date_collecte TEXT NOT NULL,
    PRIMARY KEY (reference, produit, date_collecte)
);
CREATE TABLE IF NOT EXISTS fin_de_vie (
    produit            TEXT NOT NULL,
    version            TEXT NOT NULL,
    serveur            TEXT NOT NULL,
    exposition         TEXT NOT NULL,
    branche            TEXT,
    en_fin_de_vie      INTEGER,     -- 1 oui, 0 non, NULL inconnu
    date_fin           TEXT,
    derniere_version   TEXT,        -- dernière version publiée de la même branche
    version_conseillee TEXT,        -- dernière version de la branche maintenue la plus récente
    date_collecte      TEXT NOT NULL,
    PRIMARY KEY (produit, serveur, date_collecte)
);
CREATE TABLE IF NOT EXISTS executions (
    debut       TEXT    NOT NULL,
    mission     TEXT    NOT NULL,
    nb_requetes INTEGER NOT NULL,
    nb_429      INTEGER NOT NULL
);
"""


def connexion():
    """Ouvre la base (et la crée si elle n'existe pas : l'observatoire repart d'une base vide)."""
    DOSSIER.mkdir(exist_ok=True)
    con = sqlite3.connect(FICHIER_BASE)
    con.executescript(SCHEMA)
    return con


def enregistrer_controles(con, jetons, jour):
    """Table controles(chemin, jeton, jour) demandée par le sujet."""
    con.executemany("INSERT OR REPLACE INTO controles (chemin, jeton, jour) VALUES (?, ?, ?)",
                    [(chemin, jeton, jour) for chemin, jeton in jetons.items()])
    con.commit()


def enregistrer_execution(con, debut, mission, client):
    """Nombre de requêtes et de réponses 429 de chaque exécution (question 3 du rapport)."""
    con.execute("INSERT INTO executions VALUES (?, ?, ?, ?)",
                (debut, mission, client.nb_requetes, client.nb_429))
    con.commit()
