"""Mission 3 : espace client et factures PDF."""
import re
from datetime import date

import pytest

import stockage
import structure_site as S
from mission3_client import lire_compte, lire_facture

COMPTE = """<main><p class="mission">Catégorie suivie : <strong class="categorie-suivie">Jeunesse</strong></p>
<table class="factures"><tbody>
  <tr><th>Facture</th><th>Date</th><th>Total</th><th>Document</th></tr>
  <tr><td>2026-6012</td><td>02/11/2026</td><td>142 750 FCFA</td>
      <td><a href="/compte/factures/2026-6012.pdf">PDF</a></td></tr>
</tbody></table></main>"""

TEXTE_PDF = """Librairie Wouri, Douala
Facture n° 2026-6012 du 02/11/2026
Total TTC : 142 750 FCFA
Contrôle : f9c97b1c97c2fd33"""


def test_lire_compte():
    categorie, factures = lire_compte("http://127.0.0.1:8000/compte", COMPTE)
    assert categorie == "Jeunesse"
    assert factures == [{"numero": "2026-6012", "date_facture": date(2026, 11, 2), "total_compte": 142750,
                         "chemin_pdf": "/compte/factures/2026-6012.pdf"}]


def test_expressions_regulieres_du_pdf():
    assert re.search(S.PDF_NUMERO_DATE, TEXTE_PDF).groups() == ("2026-6012", "02/11/2026")
    assert re.search(S.PDF_TOTAL, TEXTE_PDF).group(1).strip() == "142 750"
    assert re.search(S.PDF_CONTROLE, TEXTE_PDF).group(1) == "f9c97b1c97c2fd33"


FACTURES = sorted((stockage.DOSSIER / "factures").glob("*.pdf"))


@pytest.mark.skipif(not FACTURES, reason="aucune facture téléchargée (lancer mission3_client.py)")
@pytest.mark.parametrize("fichier", FACTURES, ids=lambda f: f.name)
def test_factures_telechargees_lisibles(fichier):
    lignes, total, jeton = lire_facture(fichier.read_bytes())
    assert lignes, "aucune ligne extraite"
    assert total and total > 0
    assert jeton and re.fullmatch(r"\w+", jeton)
    for ligne in lignes:
        assert re.fullmatch(r"97[89][\d-]{10,14}", ligne["isbn"])
        assert ligne["quantite"] > 0 and ligne["prix_unitaire"] > 0
