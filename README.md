# Observatoire du SI de la Librairie Wouri

TP individuel du cours « Scraping de données », Master 1, KEYCE 2026-2027.

L'observatoire est lancé chaque matin. Il collecte, uniquement par HTTP :

- le catalogue, l'espace client (factures), l'inventaire et les journaux du site de la Librairie Wouri ;
- les vulnérabilités de la NVD, les avis du CERT-FR et les fins de support d'endoflife.date.

Il produit ensuite un **rapport quotidien d'une page** (`rapports/rapport_AAAA-MM-JJ.md`) : état de la catégorie
suivie, écarts de facturation, composants en fin de vie, vulnérabilités prioritaires et anomalies de trafic.

## Installation

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    playwright install chromium
    cp .env.exemple .env        # puis remplir .env avec les valeurs de sa fiche

## Utilisation

Le site Wouri doit tourner (dans son dossier : `python serveur.py`, sur http://127.0.0.1:8000).

| Commande | Effet |
|---|---|
| `python observatoire.py` | exécution complète et rapport du jour (10 à 15 minutes) |
| `python observatoire.py --vider` | supprime d'abord la base et les données collectées, puis repart de zéro |
| `python observatoire.py --max-pages 2` | test rapide : catalogue limité à 2 pages |
| `python -m pytest` | tests automatiques (aucune requête envoyée) |

Chaque étape se lance aussi seule : `python mission2_catalogue.py`, `python mission3_client.py`,
`python mission4_rapprochement.py`, `python volet_cyber_trafic.py`, `python volet_cyber_vulnerabilites.py`,
`python volet_asi_finvie.py`, `python volet_ia_certfr.py`, `python rapport_quotidien.py`.

### Planification quotidienne

La ligne cron est dans `crontab.txt` (exécution à 6 h 30). Pour l'installer : `crontab -e`, puis coller la ligne.

### Changer de fiche ou de version du site

- **Nouvelle graine :** placer la nouvelle `fiche.env` dans le dossier du site, relancer le site, recopier le
  matricule et le mot de passe dans `.env`, puis lancer `python observatoire.py --vider`.
- **Nouvelle version du site :** adapter d'abord `structure_site.py` (sélecteurs, adresses, clés JSON).
  Si l'API d'inventaire change, `python mission3_explorer.py` affiche les requêtes du navigateur.
  Lancer `python -m pytest` pour voir ce qui casse.

## Organisation

| Fichier | Rôle |
|---|---|
| `observatoire.py` | programme principal : enchaîne toutes les étapes, puis écrit le rapport |
| `wouri_client.py` | client HTTP du site Wouri : User-Agent, robots.txt (et zones autorisées), délai, 429, jetons |
| `connexion.py` | connexion avec Playwright, puis session transmise à requests |
| `structure_site.py` | **tout ce qui dépend de la structure du site** : sélecteurs CSS, adresses, clés JSON |
| `stockage.py` | base SQLite `donnees/wouri.db` et création des tables |
| `outils.py` | fonctions communes : montants, journal |
| `mission1_explorer.py` | exploration du site pour le cadrage |
| `mission2_catalogue.py` | catalogue : pagination, fiches, validation Pydantic, JSON Lines, statistiques |
| `mission3_explorer.py` | observation des requêtes du navigateur (repérage de l'API d'inventaire) |
| `mission3_client.py` | espace client, factures PDF, inventaire, journaux |
| `mission4_rapprochement.py` | écarts entre les factures et le catalogue |
| `volet_cyber_trafic.py` | robot du 3 novembre, règle de détection, usurpation, notre propre trace |
| `volet_cyber_vulnerabilites.py` | croisement de l'inventaire avec la NVD et le CERT-FR, priorités |
| `volet_asi_finvie.py` | fins de support (endoflife.date) et plan de mise à jour |
| `volet_ia_certfr.py` | schéma Pydantic des avis du CERT-FR, rempli par règles |
| `sources_publiques.py` | client HTTP des sources publiques : robots.txt, délais, reprises |
| `referentiels.py` | noms des produits pour la NVD, endoflife.date et le CERT-FR |
| `rapport_quotidien.py` | rapport d'une page |
| `tests/` | tests pytest |
| `crontab.txt` | planification quotidienne |
| `cadrage.md` | mission 1 : analyse des sources |
| `rapport.md` | rapport écrit : choix, difficultés, limites, réponses aux questions |
| `fiche_jeu_de_donnees.md` | fiche du jeu de données des avis du CERT-FR (volet IA) |
| `carnet_de_bord.md` | erreurs rencontrées et corrections |
| `declaration_ia.md` | usage des outils d'IA |

### Données produites (`donnees/`)

| Fichier | Contenu |
|---|---|
| `wouri.db` | base SQLite : `livres`, `controles`, `compte`, `factures`, `lignes_facture`, `inventaire`, `vulnerabilites`, `avis_certfr`, `fin_de_vie`, `executions` |
| `livres.jsonl`, `rejets.jsonl` | livres validés et rejetés |
| `avis_certfr.jsonl` | avis du CERT-FR au format du schéma Pydantic |
| `factures/`, `journaux/` | factures PDF et journaux d'accès téléchargés |
| `references/` | listes officielles d'adresses de bingbot et Googlebot |
| `collecte.log` | journal de l'observatoire |

## Règles de collecte respectées

- User-Agent `ObservatoireWouri/1.0 (+MATRICULE; courriel)` sur toutes les requêtes vers le site Wouri
- robots.txt, délai demandé, limite de débit et en-tête `Retry-After` respectés ; `/compte` et `/dsi/` collectés
  avec l'autorisation de l'enseignant
- identifiants et clés d'API dans `.env`, exclu de Git
- jetons de contrôle conservés dans la table `controles(chemin, jeton, jour)`
- aucun fichier du site n'est lu ni importé : collecte uniquement par HTTP

*This product uses the NVD API but is not endorsed or certified by the NVD.*
