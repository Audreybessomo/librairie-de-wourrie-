"""Mission 4 : rapprochement des factures avec le catalogue.

Chaque ligne de facture est reliée au catalogue par l'ISBN (tirets ignorés). On cherche :
- les écarts de prix : prix unitaire facturé différent du prix du catalogue ;
- les lignes mal calculées : total de la ligne différent de quantité × prix unitaire ;
- les factures dont le total affiché diffère de la somme des lignes ;
- les ISBN facturés absents du catalogue.

On compare avec la dernière collecte du catalogue et la dernière collecte des factures.
Limite : les factures ont plusieurs mois ; un écart peut venir d'un changement de prix légitime.

Usage : python mission4_rapprochement.py
"""
import stockage
from outils import ecart_fcfa, fcfa

DERNIERES = """
WITH cat AS (SELECT * FROM livres WHERE date_collecte = (SELECT MAX(date_collecte) FROM livres)),
     lig AS (SELECT * FROM lignes_facture
             WHERE date_collecte = (SELECT MAX(date_collecte) FROM lignes_facture))
"""


def ecarts_prix(con):
    return con.execute(DERNIERES + """
        SELECT lig.numero, lig.rang, lig.isbn, lig.titre, lig.quantite,
               lig.prix_unitaire, cat.prix, lig.prix_unitaire - cat.prix AS ecart
        FROM lig JOIN cat ON REPLACE(cat.isbn, '-', '') = REPLACE(lig.isbn, '-', '')
        WHERE lig.prix_unitaire <> cat.prix
        ORDER BY lig.numero, lig.rang""").fetchall()


def isbn_inconnus(con):
    return con.execute(DERNIERES + """
        SELECT lig.numero, lig.rang, lig.isbn, lig.titre
        FROM lig LEFT JOIN cat ON REPLACE(cat.isbn, '-', '') = REPLACE(lig.isbn, '-', '')
        WHERE cat.isbn IS NULL
        ORDER BY lig.numero, lig.rang""").fetchall()


def lignes_mal_calculees(con):
    return con.execute(DERNIERES + """
        SELECT numero, rang, titre, quantite, prix_unitaire, total
        FROM lig WHERE total <> quantite * prix_unitaire
        ORDER BY numero, rang""").fetchall()


def totaux_faux(con):
    return con.execute("""
        SELECT f.numero, f.total_pdf, SUM(l.total) AS somme, f.total_pdf - SUM(l.total) AS ecart
        FROM factures f JOIN lignes_facture l USING (numero, date_collecte)
        WHERE f.date_collecte = (SELECT MAX(date_collecte) FROM factures)
        GROUP BY f.numero
        HAVING f.total_pdf IS NULL OR f.total_pdf <> SUM(l.total)
        ORDER BY f.numero""").fetchall()


def afficher(con):
    print("=== Écarts de prix (facture / catalogue) ===")
    for numero, rang, isbn, titre, quantite, facture, catalogue, ecart in ecarts_prix(con):
        print(f"Facture {numero}, ligne {rang} : {titre} ({isbn}), {quantite} ex. : "
              f"facturé {fcfa(facture)}, catalogue {fcfa(catalogue)}, "
              f"écart {ecart_fcfa(ecart)} par exemplaire")
    print("\n=== Factures dont le total diffère de la somme des lignes ===")
    for numero, total, somme, ecart in totaux_faux(con):
        print(f"Facture {numero} : total affiché {fcfa(total)}, somme des lignes {fcfa(somme)}, "
              f"écart {ecart_fcfa(ecart)}")
    print("\n=== Lignes mal calculées ===")
    for numero, rang, titre, quantite, prix, total in lignes_mal_calculees(con):
        print(f"Facture {numero}, ligne {rang} : {quantite} × {fcfa(prix)} ≠ {fcfa(total)}")
    print("\n=== ISBN facturés absents du catalogue ===")
    for numero, rang, isbn, titre in isbn_inconnus(con):
        print(f"Facture {numero}, ligne {rang} : {isbn} {titre}")


if __name__ == "__main__":
    afficher(stockage.connexion())
