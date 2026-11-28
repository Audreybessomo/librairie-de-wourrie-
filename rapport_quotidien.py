"""Rapport quotidien d'une page (mission 4).

Rassemble : état de la catégorie suivie, écarts de facturation, composants en fin de vie,
vulnérabilités prioritaires et anomalies de trafic. Écrit rapports/rapport_AAAA-MM-JJ.md.

Usage : python rapport_quotidien.py
"""
import os
from datetime import date

import mission4_rapprochement as m4
import stockage
import volet_asi_finvie
import volet_cyber_trafic
from outils import ecart_fcfa, fcfa, journal
from volet_cyber_vulnerabilites import GRAVITES

log = journal("rapport")
DOSSIER_RAPPORTS = stockage.DOSSIER.parent / "rapports"


def derniere(con, table):
    return con.execute(f"SELECT MAX(date_collecte) FROM {table}").fetchone()[0]


def section_categorie(con):
    ligne = con.execute("SELECT categorie_suivie FROM compte ORDER BY date_collecte DESC LIMIT 1").fetchone()
    if not ligne:
        return ["## 1. Catégorie suivie", "Non disponible : espace client non collecté."]
    categorie, jour = ligne[0], derniere(con, "livres")
    nb, moyenne, ruptures = con.execute(
        """SELECT COUNT(*), AVG(prix), SUM(NOT en_stock) FROM livres
           WHERE date_collecte = ? AND categorie = ?""", (jour, categorie)).fetchone()
    lignes = [f"## 1. Catégorie suivie : {categorie}",
              f"**{nb} titres**, prix moyen **{fcfa(moyenne or 0, 2)}**, **{ruptures or 0}** en rupture de stock "
              f"(catalogue collecté le {jour}). Les mieux notés :"]
    for rang, (titre, note, prix) in enumerate(con.execute(
            """SELECT titre, note, prix FROM livres WHERE date_collecte = ? AND categorie = ?
               ORDER BY note DESC, prix ASC LIMIT 3""", (jour, categorie)), 1):
        lignes.append(f"{rang}. {titre} ({note}/5, {fcfa(prix)})")
    return lignes


def section_factures(con):
    lignes = ["## 2. Écarts de facturation"]
    ecarts, totaux = m4.ecarts_prix(con), m4.totaux_faux(con)
    mal_calculees, inconnus = m4.lignes_mal_calculees(con), m4.isbn_inconnus(con)
    for numero, rang, isbn, titre, quantite, facture, catalogue, ecart in ecarts:
        lignes.append(f"- Facture {numero}, ligne {rang} ({titre}, {quantite} ex.) : facturé {fcfa(facture)}, "
                      f"catalogue {fcfa(catalogue)}, écart **{ecart_fcfa(ecart)}** par exemplaire")
    for numero, total, somme, ecart in totaux:
        lignes.append(f"- Facture {numero} : total affiché {fcfa(total)} pour une somme des lignes de "
                      f"{fcfa(somme)}, écart **{ecart_fcfa(ecart)}**")
    for numero, rang, titre, quantite, prix, total in mal_calculees:
        lignes.append(f"- Facture {numero}, ligne {rang} : {quantite} × {fcfa(prix)} ≠ {fcfa(total)}")
    for numero, rang, isbn, titre in inconnus:
        lignes.append(f"- Facture {numero}, ligne {rang} : ISBN {isbn} absent du catalogue")
    if len(lignes) == 1:
        lignes.append("Aucun écart.")
    return lignes


def section_fin_de_vie(con):
    plan = volet_asi_finvie.plan_de_mise_a_jour(con)
    lignes = ["## 3. Composants en fin de vie et plan de mise à jour"]
    if not plan:
        return lignes + ["Non disponible : endoflife.date non interrogé."]
    nb_eol = sum(1 for p in plan if p["en_fin_de_vie"])
    lignes.append(f"**{nb_eol} composant(s) sur {len(plan)} en fin de vie.** Ordre conseillé :")
    for rang, p in enumerate(plan, 1):
        marque = "**fin de vie**, " if p["en_fin_de_vie"] else ""
        lignes.append(f"{rang}. {p['produit']} {p['version']} ({p['serveur']}, {p['exposition']}) : "
                      f"{marque}{p['action']}")
    return lignes


def section_vulnerabilites(con, nb_max=6):
    jour = derniere(con, "vulnerabilites")
    lignes = ["## 4. Vulnérabilités prioritaires (NVD et CERT-FR)"]
    if not jour:
        return lignes + ["Non disponible : NVD non interrogée."]
    compte = dict(con.execute("SELECT priorite, COUNT(*) FROM vulnerabilites WHERE date_collecte = ? "
                              "GROUP BY priorite", (jour,)).fetchall())
    lignes.append(f"**{compte.get(1, 0)} urgentes (P1)**, {compte.get(2, 0)} importantes (P2), "
                  f"{compte.get(3, 0)} à planifier (P3). P1 : gravité critique, ou élevée sur un serveur "
                  f"exposé à Internet.")
    for cve, score, gravite, produit, version, serveur, exposition, avis in con.execute(
            """SELECT cve, score, gravite, produit, version, serveur, exposition, avis_certfr
               FROM vulnerabilites WHERE date_collecte = ? AND priorite = 1
               ORDER BY score DESC LIMIT ?""", (jour, nb_max)):
        lignes.append(f"- {cve} ({score}, {GRAVITES.get(gravite, '?')}) : {produit} {version} sur {serveur} "
                      f"({exposition})"
                      + (f", avis {avis}" if avis else ""))
    if compte.get(1, 0) > nb_max:
        lignes.append(f"- … et {compte[1] - nb_max} autres (table `vulnerabilites`).")
    return lignes


def section_trafic():
    lignes = ["## 5. Anomalies de trafic"]
    try:
        a = volet_cyber_trafic.analyser()
    except FileNotFoundError as erreur:
        return lignes + [f"Non disponible : {erreur}"]
    r, g, t = a["robot"], a["regle"], a["ma_trace"]
    usurpations = [v for v in a["identites"] if not v["authentique"]]
    lignes += [
        f"- **Incident du {r['debut']:%d/%m/%Y}** : {r['ip']} (« {', '.join(r['user_agents'])} »), "
        f"{r['debut']:%H:%M}-{r['fin']:%H:%M}, **{r['requetes']} requêtes**, jusqu'à {r['max_seconde']}/s "
        f"et {r['max_minute']}/min, pages {', '.join(r['zones'])}, robots.txt "
        f"{'lu' if r['robots_lu'] else 'ignoré'}, réponses {dict(r['codes'])}.",
        f"- Règle « plus de {volet_cyber_trafic.SEUIL_PAGES_MINUTE} pages par minute » : robot "
        f"{'détecté' if g['robot_detecte'] else 'manqué'}, {g['faux_positifs']} faux positif(s) sur "
        f"{a['adresses'] - 1} adresses légitimes.",
        f"- Robots connus : {len(a['identites'])} adresse(s) vérifiée(s), "
        + (f"**{len(usurpations)} usurpation(s)**." if usurpations else "aucune usurpation."),
        f"- Journal de nos accès : {t['avec_notre_ua']} requêtes de l'observatoire (au plus "
        f"{t['max_seconde']} par seconde, {t['codes'].get(429, 0)} réponse 429) et "
        f"{t['navigation_manuelle']} requêtes de navigation manuelle (autre User-Agent).",
    ]
    return lignes


def section_collecte(con, jour):
    requetes, refus = con.execute(
        """SELECT COALESCE(SUM(nb_requetes), 0), COALESCE(SUM(nb_429), 0) FROM executions
           WHERE debut LIKE ? AND mission IN ('mission2', 'mission3')""", (jour + "%",)).fetchone()
    jetons = con.execute("SELECT COUNT(*) FROM controles WHERE jour = ?", (jour,)).fetchone()[0]
    return [f"*Collecte du {jour}, matricule {os.environ.get('WOURI_MATRICULE', '?')} : {requetes} requêtes vers "
            f"le site Wouri, {refus} réponse(s) 429, {jetons} jetons de contrôle enregistrés.*"]


def produire(etapes_en_echec=()):
    jour = date.today().isoformat()
    con = stockage.connexion()
    lignes = [f"# Observatoire du SI de la Librairie Wouri : rapport du {jour}", ""]
    lignes += section_collecte(con, jour) + [""]
    if etapes_en_echec:
        lignes += [f"⚠️ Étapes en échec ce matin : {', '.join(etapes_en_echec)}. Voir donnees/collecte.log.", ""]
    for section in (section_categorie(con), section_factures(con), section_fin_de_vie(con),
                    section_vulnerabilites(con), section_trafic()):
        lignes += section + [""]
    lignes.append("*Sources : site Wouri ; NVD (« This product uses the NVD API but is not endorsed or "
                  "certified by the NVD. ») ; CERT-FR (Licence Ouverte Etalab 2.0) ; endoflife.date.*")
    DOSSIER_RAPPORTS.mkdir(exist_ok=True)
    fichier = DOSSIER_RAPPORTS / f"rapport_{jour}.md"
    fichier.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    log.info("rapport écrit : %s", fichier)
    return fichier


if __name__ == "__main__":
    print(produire().read_text(encoding="utf-8"))
