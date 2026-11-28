"""Mission 2 : collecte du catalogue de la Librairie Wouri.

1. Parcourt les pages du catalogue en suivant le lien « suivant ».
2. Visite la fiche de chaque livre.
3. Valide chaque livre avec un modèle Pydantic ; les rejets sont journalisés.
4. Enregistre les livres valides en JSON Lines et dans SQLite, avec la date de collecte et le jeton.
5. Affiche les statistiques par catégorie.

Usage : python mission2_catalogue.py               (catalogue complet, environ 7 minutes)
        python mission2_catalogue.py --max-pages 1  (test rapide sur une page)
"""
import argparse
import json
import re
from datetime import date, datetime
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

import stockage
import structure_site as S
from outils import fcfa, journal, nombre
from wouri_client import ClientWouri

log = journal("mission2")


# ---------------------------------------------------------------- Modèle de validation

class Livre(BaseModel):
    id: int = Field(gt=0)
    isbn: str
    titre: str = Field(min_length=1)
    auteur: str = Field(min_length=1)
    categorie: str = Field(min_length=1)
    prix: int = Field(gt=0, description="prix en FCFA")
    note: int = Field(ge=0, le=5)
    en_stock: bool
    quantite: int = Field(ge=0)
    parution: date
    url: str
    jeton: str = Field(min_length=1)
    date_collecte: date

    @field_validator("isbn")
    @classmethod
    def isbn13_valide(cls, isbn):
        """Format ISBN-13 : 13 chiffres commençant par 978 ou 979 (tirets autorisés).

        La clé de contrôle n'est pas vérifiée : les ISBN du site sont fictifs et ne la respectent
        pas (19 sur 20 en page 1). L'ISBN sert ici d'identifiant pour relier factures et catalogue.
        """
        if not re.fullmatch(r"97[89]\d{10}", isbn.replace("-", "")):
            raise ValueError("format ISBN-13 attendu : 13 chiffres commençant par 978 ou 979")
        return isbn

    @model_validator(mode="after")
    def stock_coherent(self):
        if self.en_stock != (self.quantite > 0):
            raise ValueError("disponibilité incohérente avec la quantité en stock")
        return self


# ---------------------------------------------------------------- Extraction

def texte(element, selecteur):
    trouve = element.select_one(selecteur)
    return trouve.get_text(strip=True) if trouve else None


def lire_carte(carte):
    """Données d'un livre visibles sur une page du catalogue."""
    lien = carte.select_one(S.CARTE_LIEN)
    note = carte.select_one(S.CARTE_NOTE)
    classes = [c for c in (note.get("class", []) if note else []) if c.startswith("note-")]
    return {
        "id": carte.get("data-id"),
        "url": lien["href"] if lien else None,
        "titre": lien.get_text(strip=True) if lien else None,
        "auteur": texte(carte, S.CARTE_AUTEUR),
        "categorie": texte(carte, S.CARTE_CATEGORIE),
        "note": classes[0].removeprefix("note-") if classes else None,
        "prix_catalogue": nombre(texte(carte, S.CARTE_PRIX)),
    }


def lire_fiche(html):
    """Données de la fiche d'un livre : tableau HTML, puis bloc JSON-LD s'il est présent."""
    soup = BeautifulSoup(html, "lxml")
    infos = {}
    for ligne in soup.select(S.FICHE_INFOS):
        th, td = ligne.find("th"), ligne.find("td")
        if th and td:
            infos[th.get_text(strip=True)] = td.get_text(strip=True)

    parution = re.search(r"\d{2}/\d{2}/\d{4}", infos.get("Parution", ""))
    disponibilite = infos.get("Disponibilité", "")
    donnees = {
        "titre": texte(soup, S.FICHE_TITRE),
        "isbn": infos.get("ISBN"),
        "auteur": infos.get("Auteur"),
        "categorie": infos.get("Catégorie"),
        "prix": nombre(texte(soup, S.FICHE_PRIX)),
        "en_stock": disponibilite.startswith("En stock"),
        "quantite": nombre(disponibilite) or 0,
        "parution": datetime.strptime(parution.group(), "%d/%m/%Y").date() if parution else None,
    }

    # Le JSON-LD est structuré (prix déjà en nombre) : il a priorité sur le HTML
    script = soup.select_one(S.FICHE_JSONLD)
    try:
        ld = json.loads(script.string) if script else {}
    except json.JSONDecodeError:
        log.warning("JSON-LD illisible, seul le HTML est utilisé")
        ld = {}
    offre = ld.get("offers") or {}
    for cle, valeur in {
        "titre": ld.get("name"),
        "isbn": ld.get("isbn"),
        "auteur": (ld.get("author") or {}).get("name"),
        "categorie": ld.get("genre"),
        "prix": offre.get("price"),
        "en_stock": offre["availability"].endswith("InStock") if "availability" in offre else None,
    }.items():
        if valeur is not None:
            donnees[cle] = valeur
    return donnees


# ---------------------------------------------------------------- Collecte

def collecter(client, max_pages=None):
    jour = date.today()

    # 1. Pages du catalogue, en suivant la pagination
    cartes, chemin, nb_pages = [], S.CATALOGUE_DEBUT, 0
    while chemin and (max_pages is None or nb_pages < max_pages):
        rep = client.get(chemin)
        rep.raise_for_status()
        soup = BeautifulSoup(rep.text, "lxml")
        cartes += [lire_carte(carte) for carte in soup.select(S.CARTE_LIVRE)]
        nb_pages += 1
        log.info("page %d du catalogue lue (%s), %d livres en tout", nb_pages, rep.url, len(cartes))
        suivant = soup.select_one(S.PAGE_SUIVANTE)
        chemin = urljoin(rep.url, suivant["href"]) if suivant else None

    # 2. Fiche de chaque livre, puis validation
    livres, rejets, vus = [], [], set()
    for i, carte in enumerate(cartes, 1):
        if i % 50 == 0:
            log.info("%d fiches sur %d", i, len(cartes))
        if carte["id"] in vus:
            log.warning("livre %s présent deux fois dans le catalogue : doublon ignoré", carte["id"])
            continue
        vus.add(carte["id"])

        brut = dict(carte, date_collecte=jour)
        try:
            if not carte["url"]:
                raise ValueError("lien vers la fiche absent")
            rep = client.get(carte["url"])
            rep.raise_for_status()
            chemin = urlparse(rep.url).path
            brut |= lire_fiche(rep.text) | {"url": chemin, "jeton": client.jetons.get(chemin)}
            if brut["prix_catalogue"] != brut.get("prix"):
                log.warning("prix différent entre le catalogue (%s) et la fiche (%s) : %s",
                            brut["prix_catalogue"], brut.get("prix"), chemin)
            livres.append(Livre(**brut))
        except ValidationError as erreur:
            motifs = [f"{'.'.join(map(str, e['loc'])) or 'livre'} : {e['msg']}" for e in erreur.errors()]
            rejets.append({"url": brut.get("url"), "motifs": motifs, "donnees": brut})
            log.warning("livre rejeté %s : %s", brut.get("url"), " ; ".join(motifs))
        except Exception as erreur:  # page absente, page interdite, réponse inattendue…
            rejets.append({"url": brut.get("url"), "motifs": [str(erreur)], "donnees": brut})
            log.warning("livre rejeté %s : %s", brut.get("url"), erreur)
    return livres, rejets


def enregistrer(livres, rejets, client, debut):
    jour = date.today().isoformat()
    with open(stockage.DOSSIER / "livres.jsonl", "w", encoding="utf-8") as f:
        for livre in livres:
            f.write(livre.model_dump_json() + "\n")
    with open(stockage.DOSSIER / "rejets.jsonl", "w", encoding="utf-8") as f:
        for rejet in rejets:
            f.write(json.dumps(rejet, ensure_ascii=False, default=str) + "\n")

    con = stockage.connexion()
    colonnes = list(Livre.model_fields)
    con.executemany(
        f"INSERT OR REPLACE INTO livres ({', '.join(colonnes)}) "
        f"VALUES ({', '.join(':' + c for c in colonnes)})",
        [livre.model_dump(mode="json") for livre in livres],
    )
    con.commit()
    stockage.enregistrer_controles(con, client.jetons, jour)
    stockage.enregistrer_execution(con, debut, "mission2", client)
    return con


def statistiques(con):
    """Par catégorie : nombre de titres, prix moyen, ruptures de stock, trois livres les mieux notés."""
    jour = date.today().isoformat()
    print(f"\n=== Statistiques par catégorie ({jour}) ===")
    requete = """SELECT categorie, COUNT(*), AVG(prix), SUM(NOT en_stock)
                 FROM livres WHERE date_collecte = ? GROUP BY categorie ORDER BY categorie"""
    for categorie, nb, prix_moyen, ruptures in con.execute(requete, (jour,)).fetchall():
        print(f"\n{categorie} : {nb} titres, prix moyen {fcfa(prix_moyen, 2)}, "
              f"{ruptures} en rupture de stock")
        meilleurs = con.execute(
            """SELECT titre, note, prix FROM livres WHERE date_collecte = ? AND categorie = ?
               ORDER BY note DESC, prix ASC LIMIT 3""", (jour, categorie))
        for rang, (titre, note, prix) in enumerate(meilleurs, 1):
            print(f"   {rang}. {titre} ({note}/5, {fcfa(prix)})")


def executer(max_pages=None):
    """Collecte complète du catalogue ; appelée par observatoire.py."""
    debut = datetime.now().isoformat(timespec="seconds")
    client = ClientWouri()
    livres, rejets = collecter(client, max_pages)
    con = enregistrer(livres, rejets, client, debut)
    log.info("%d livres valides, %d rejets, %d requêtes, %d réponses 429",
             len(livres), len(rejets), client.nb_requetes, client.nb_429)
    return con


if __name__ == "__main__":
    parametres = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parametres.add_argument("--max-pages", type=int, help="nombre maximal de pages (pour tester)")
    statistiques(executer(parametres.parse_args().max_pages))
