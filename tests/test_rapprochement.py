"""Mission 4 : rapprochement des factures avec le catalogue, sur une petite base en mémoire."""
import sqlite3

import pytest

import mission4_rapprochement as m4
import stockage


@pytest.fixture
def con():
    con = sqlite3.connect(":memory:")
    con.executescript(stockage.SCHEMA)
    livres = [(1, "978-2-0000-0000-1", "Livre A", 10000), (2, "978-2-0000-0000-2", "Livre B", 5000)]
    con.executemany("INSERT INTO livres VALUES (?, ?, ?, 'X', 'Roman', ?, 4, 1, 3, '2025-01-01', '/l', 'j', "
                    "'2026-11-27')", livres)
    con.execute("INSERT INTO factures VALUES ('F1', '2026-11-01', 32000, 32000, 'f.pdf', 'j', '2026-11-28')")
    lignes = [
        ("F1", 1, "978-2-0000-0000-1", "Livre A", 2, 10000, 20000),  # correcte
        ("F1", 2, "9782000000002", "Livre B", 1, 6000, 5000),        # ISBN sans tirets, prix +1000, total faux
        ("F1", 3, "978-2-9999-9999-9", "Livre Z", 1, 3000, 3000),    # absent du catalogue
    ]
    con.executemany("INSERT INTO lignes_facture VALUES (?, ?, ?, ?, ?, ?, ?, '2026-11-28')", lignes)
    return con


def test_ecart_de_prix_trouve_malgre_les_tirets(con):
    assert [(e[0], e[1], e[7]) for e in m4.ecarts_prix(con)] == [("F1", 2, 1000)]


def test_ligne_mal_calculee(con):
    assert [(l[0], l[1]) for l in m4.lignes_mal_calculees(con)] == [("F1", 2)]


def test_total_different_de_la_somme_des_lignes(con):
    # somme des lignes : 20 000 + 5 000 + 3 000 = 28 000 ; total affiché : 32 000
    assert m4.totaux_faux(con) == [("F1", 32000, 28000, 4000)]


def test_isbn_inconnu(con):
    assert [(i[0], i[1], i[2]) for i in m4.isbn_inconnus(con)] == [("F1", 3, "978-2-9999-9999-9")]
