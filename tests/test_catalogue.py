"""Mission 2 : lecture des cartes du catalogue, des fiches et validation Pydantic."""
from datetime import date

import pytest
from bs4 import BeautifulSoup
from pydantic import ValidationError

from mission2_catalogue import Livre, lire_carte, lire_fiche

CARTE = """<article class="livre" data-id="7">
  <h3><a href="/livre/le-titre-7.html" title="Le Titre, tome 2">Le Titre, tome 2</a></h3>
  <p class="auteur">Carine Owona</p>
  <p class="categorie">Roman</p>
  <p class="note note-4" aria-label="4 sur 5"></p>
  <p class="prix">17 500 FCFA</p>
  <p class="stock">En stock</p>
</article>"""

FICHE = """<html><head>
<script type="application/ld+json">{"@type": "Book", "name": "Le Titre, tome 2",
 "author": {"name": "Carine Owona"}, "isbn": "978-2-6188-4514-3", "genre": "Roman",
 "offers": {"price": 17500, "availability": "https://schema.org/InStock"}}</script></head>
<body><article class="fiche"><h1>Le Titre, tome 2</h1><p class="prix">99 999 FCFA</p>
<table class="infos">
  <tr><th>ISBN</th><td>978-2-6188-4514-3</td></tr>
  <tr><th>Auteur</th><td>Carine Owona</td></tr>
  <tr><th>Catégorie</th><td>Roman</td></tr>
  <tr><th>Parution</th><td>Publié le 27/06/2025</td></tr>
  <tr><th>Disponibilité</th><td>En stock (2 disponibles)</td></tr>
</table></article></body></html>"""


def livre(**changements):
    donnees = {"id": 7, "isbn": "978-2-6188-4514-3", "titre": "T", "auteur": "A", "categorie": "Roman",
               "prix": 17500, "note": 4, "en_stock": True, "quantite": 2, "parution": date(2025, 6, 27),
               "url": "/livre/t-7.html", "jeton": "abc", "date_collecte": date(2026, 11, 28)}
    return Livre(**(donnees | changements))


def test_lire_carte():
    carte = lire_carte(BeautifulSoup(CARTE, "lxml").select_one("article.livre"))
    assert carte == {"id": "7", "url": "/livre/le-titre-7.html", "titre": "Le Titre, tome 2",
                     "auteur": "Carine Owona", "categorie": "Roman", "note": "4", "prix_catalogue": 17500}


def test_le_json_ld_a_priorite_sur_le_html():
    fiche = lire_fiche(FICHE)
    assert fiche["prix"] == 17500            # JSON-LD, et non les 99 999 FCFA du HTML
    assert fiche["isbn"] == "978-2-6188-4514-3"
    assert fiche["quantite"] == 2
    assert fiche["parution"] == date(2025, 6, 27)
    assert fiche["en_stock"] is True


def test_fiche_sans_json_ld_lue_dans_le_html():
    sans_json_ld = FICHE.split("<script")[0] + FICHE.split("</script>")[1]
    fiche = lire_fiche(sans_json_ld)
    assert fiche["prix"] == 99999
    assert fiche["auteur"] == "Carine Owona"


def test_livre_valide():
    assert livre().prix == 17500


@pytest.mark.parametrize("isbn", ["978-2-6188", "123-2-6188-4514-3", "978-2-6188-4514-X"])
def test_isbn_mal_forme_rejete(isbn):
    with pytest.raises(ValidationError):
        livre(isbn=isbn)


def test_cle_isbn_non_verifiee_car_fictive():
    assert livre(isbn="978-2-1681-4643-7")  # clé fausse, mais format correct : accepté


def test_stock_incoherent_rejete():
    with pytest.raises(ValidationError):
        livre(en_stock=True, quantite=0)


def test_prix_et_note_hors_limites_rejetes():
    with pytest.raises(ValidationError):
        livre(prix=0)
    with pytest.raises(ValidationError):
        livre(note=6)
