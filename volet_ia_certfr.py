"""Volet IA (version de base) : schéma Pydantic d'un avis du CERT-FR, rempli par des règles.

Les avis viennent de l'export JSON du CERT-FR, sous licence Etalab 2.0. On prend les NB_AVIS avis
les plus récents parmi ceux qui concernent l'inventaire (déjà en cache grâce au volet cyber) ;
s'il en manque, les plus récents de l'index sont téléchargés.
Le remplissage se fait par règles (correspondance de champs, expressions régulières), sans LLM.

Produit : donnees/avis_certfr.jsonl, donnees/avis_certfr_rejets.jsonl et fiche_jeu_de_donnees.md.
Usage : python volet_ia_certfr.py
"""
import json
import re
from datetime import date

from pydantic import BaseModel, Field, ValidationError, field_validator

import referentiels
import stockage
from outils import journal
from sources_publiques import ClientPublic

log = journal("ia")
NB_AVIS = 10
CACHE = stockage.DOSSIER / "certfr"
INDEX = stockage.DOSSIER / "references" / "certfr_avis.json"
URL_AVIS = "https://cert.cyber.gouv.fr/avis/{reference}/"
FICHE = stockage.DOSSIER.parent / "fiche_jeu_de_donnees.md"


class AvisCertFR(BaseModel):
    reference: str = Field(pattern=r"^CERTFR-\d{4}-AVI-\d{3,4}$")
    titre: str = Field(min_length=1)
    date_publication: date
    produits: list[str] = Field(min_length=1)
    risques: list[str]
    cves: list[str]
    correctif: str | None
    source: str

    @field_validator("cves")
    @classmethod
    def format_cve(cls, cves):
        mauvaises = [c for c in cves if not re.fullmatch(r"CVE-\d{4}-\d{4,}", c)]
        if mauvaises:
            raise ValueError(f"identifiants CVE mal formés : {mauvaises}")
        return cves


def appliquer_regles(avis):
    """Les règles qui remplissent le schéma à partir de l'export JSON d'un avis."""
    produits = []
    for systeme in avis.get("affected_systems", []):
        nom = systeme["product"]["name"]
        editeur = systeme["product"]["vendor"]["name"]
        libelle = nom if nom.lower().startswith(editeur.lower()) else f"{editeur} {nom}"
        if libelle not in produits:
            produits.append(libelle)
    # Le correctif est la section « Solutions » du texte, jusqu'au titre suivant
    solutions = re.search(r"##\s*Solutions?\s*\n+(.*?)(?=\n##\s|\Z)", avis.get("content", ""), re.S)
    return {
        "reference": avis["reference"],
        "titre": avis["title"],
        "date_publication": min(r["revision_date"] for r in avis["revisions"])[:10],
        "produits": produits,
        "risques": [r["description"] for r in avis.get("risks", [])],
        "cves": [c["name"] for c in avis.get("cves", [])],
        "correctif": " ".join(solutions.group(1).split()) if solutions else None,
        "source": URL_AVIS.format(reference=avis["reference"]),
    }


def choisir_avis(con=None):
    """Les NB_AVIS avis les plus récents qui concernent l'inventaire du jour : ceux retenus par le
    volet cyber (table avis_certfr), dont un système affecté porte exactement le nom du produit
    (« PostgreSQL Anonymizer » n'est pas PostgreSQL). Complétés par l'index si besoin."""
    con = con or stockage.connexion()
    retenus = con.execute("""SELECT reference, produit FROM avis_certfr
                             WHERE date_collecte = (SELECT MAX(date_collecte) FROM avis_certfr)
                             ORDER BY date_revision DESC, reference DESC""").fetchall()
    avis, vus = [], set()
    for reference, produit in retenus:
        cache = CACHE / f"{reference}.json"
        if reference in vus or not cache.exists():
            continue
        contenu = json.loads(cache.read_text(encoding="utf-8"))["avis"]
        noms = {s["product"]["name"].lower() for s in contenu.get("affected_systems", [])}
        if referentiels.mot_certfr(produit).lower() in noms:
            vus.add(reference)
            avis.append(contenu)
        if len(avis) == NB_AVIS:
            break
    if len(avis) < NB_AVIS and INDEX.exists():
        client = ClientPublic()
        deja = {a["reference"] for a in avis}
        index = sorted(json.loads(INDEX.read_text(encoding="utf-8")),
                       key=lambda e: e["last_revision_date"], reverse=True)
        for entree in index:
            if len(avis) >= NB_AVIS:
                break
            if entree["reference"] not in deja:
                avis.append(client.get(f"https://cert.cyber.gouv.fr{entree['json_url']}").json())
    return avis


def ecrire_fiche(nb_valides, nb_rejets, jour):
    FICHE.write_text(f"""# Fiche du jeu de données : avis du CERT-FR

| Élément | Valeur |
|---|---|
| Provenance | CERT-FR (cert.cyber.gouv.fr), export JSON de chaque avis (`/avis/<référence>/json/`) |
| Licence | Licence Ouverte / Etalab 2.0 : réutilisation libre, y compris commerciale, en citant la source et la date de mise à jour |
| Date de collecte | {jour} |
| Contenu | {nb_valides} avis validés ({nb_rejets} rejetés), les plus récents parmi ceux qui concernent l'inventaire du SI |
| Champs | référence, titre, date de publication, produits, risques, CVE, correctif, adresse de l'avis |
| Méthode | remplissage par règles (correspondance de champs, expression régulière pour la section « Solutions »), validation Pydantic |
| Fichier | `donnees/avis_certfr.jsonl` |
| Limites | petit échantillon ; le correctif renvoie souvent au bulletin de l'éditeur sans numéro de version |

*Source : CERT-FR, avis de sécurité, consultés le {jour}.*
""", encoding="utf-8")


def extraire():
    jour = date.today().isoformat()
    valides, rejets = [], []
    for avis in choisir_avis():
        try:
            valides.append(AvisCertFR(**appliquer_regles(avis)))
        except (ValidationError, KeyError, ValueError) as erreur:
            rejets.append({"reference": avis.get("reference"), "erreur": str(erreur)})
            log.warning("avis %s rejeté : %s", avis.get("reference"), erreur)
    with open(stockage.DOSSIER / "avis_certfr.jsonl", "w", encoding="utf-8") as f:
        for a in valides:
            f.write(a.model_dump_json() + "\n")
    with open(stockage.DOSSIER / "avis_certfr_rejets.jsonl", "w", encoding="utf-8") as f:
        for r in rejets:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    ecrire_fiche(len(valides), len(rejets), jour)
    log.info("CERT-FR : %d avis validés, %d rejetés", len(valides), len(rejets))
    return valides, rejets


if __name__ == "__main__":
    valides, _ = extraire()
    for a in valides:
        print(f"{a.reference} ({a.date_publication}) {a.titre}\n   produits : {', '.join(a.produits)[:100]}"
              f"\n   {len(a.risques)} risques, {len(a.cves)} CVE ; correctif : {(a.correctif or '-')[:90]}")
