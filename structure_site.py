"""Tout ce qui dépend de la structure HTML du site Wouri est regroupé ici.

Si le site change de version (épreuve 2 de la soutenance), c'est ce fichier qu'on adapte en premier.
"""

# Jeton de contrôle, présent dans l'en-tête de chaque page :
# <meta name="wouri-controle" content="f096d12534f5a581" data-matricule="E0000">
JETON = 'meta[name="wouri-controle"]'

# Catalogue : /catalogue/page-1.html, puis le lien « suivant »
CATALOGUE_DEBUT = "/catalogue/page-1.html"
PAGE_SUIVANTE = "ul.pagination li.suivant a[href]"
CARTE_LIVRE = "article.livre"          # identifiant du livre dans l'attribut data-id
CARTE_LIEN = "h3 a[href]"              # lien vers la fiche, texte = titre
CARTE_AUTEUR = "p.auteur"
CARTE_CATEGORIE = "p.categorie"
CARTE_NOTE = "p.note"                  # note dans la classe : note-0 à note-5
CARTE_PRIX = "p.prix"                  # « 17 500 FCFA »

# Connexion : /connexion (formulaire POST avec un jeton anti-CSRF caché)
CONNEXION = "/connexion"
CONNEXION_MATRICULE = 'input[name="matricule"]'
CONNEXION_MOT_DE_PASSE = 'input[name="mot_de_passe"]'
CONNEXION_BOUTON = 'form button, form [type="submit"]'

# Espace client : /compte (après connexion)
COMPTE_CATEGORIE = "strong.categorie-suivie"
COMPTE_FACTURES = "table.factures tr"  # colonnes : numéro, date, total, lien vers le PDF

# Facture PDF : texte lu avec pdfplumber
PDF_NUMERO_DATE = r"Facture n°\s*(\S+)\s+du\s+(\d{2}/\d{2}/\d{4})"
PDF_TOTAL = r"Total TTC\s*:\s*([\d\s  ]+)FCFA"
PDF_CONTROLE = r"Contrôle\s*:\s*(\w+)"

# Espace DSI
# L'inventaire (/dsi/inventaire) est rempli par JavaScript : le script inventaire.js appelle
# cette API, repérée en observant les requêtes du navigateur (mission3_explorer.py).
DSI_API_INVENTAIRE = "/dsi/api/inventaire"
API_INVENTAIRE_LISTE = "composants"     # clé de la liste des logiciels dans le JSON
API_INVENTAIRE_CONTROLE = "controle"    # clé du jeton de contrôle dans le JSON
API_INVENTAIRE_CHAMPS = {               # notre colonne -> clé du JSON
    "produit": "produit", "libelle": "libelle", "version": "version",
    "serveur": "serveur", "exposition": "exposition",
}
DSI_JOURNAUX = "/dsi/journaux/"
DSI_LIENS_JOURNAUX = "ul.journaux a[href]"

# Fiche d'un livre : /livre/<slug>.html
FICHE_JSONLD = 'script[type="application/ld+json"]'
FICHE_TITRE = "article.fiche h1"
FICHE_PRIX = "article.fiche p.prix"
FICHE_INFOS = "table.infos tr"         # lignes <th>libellé</th><td>valeur</td>
