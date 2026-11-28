"""Client HTTP : robots.txt, zones autorisées par l'enseignant, en-tête Retry-After."""
from types import SimpleNamespace
from urllib.robotparser import RobotFileParser

from wouri_client import ClientWouri, duree_retry_after

ROBOTS = """User-agent: *
Disallow: /recherche
Disallow: /compte
Disallow: /dsi/
Crawl-delay: 1

User-agent: GPTBot
Disallow: /
"""


def client_hors_ligne():
    """Un client sans __init__ : aucune requête n'est envoyée."""
    client = ClientWouri.__new__(ClientWouri)
    client.robots = RobotFileParser()
    client.robots.parse(ROBOTS.splitlines())
    return client


def test_pages_publiques_autorisees():
    client = client_hors_ligne()
    assert client.autorise("/catalogue/page-1.html")
    assert client.autorise("/livre/la-nuit-d-akwa-17.html")


def test_recherche_interdite():
    assert not client_hors_ligne().autorise("/recherche?q=roman")


def test_zones_autorisees_par_l_enseignant():
    client = client_hors_ligne()
    assert client.autorise("/compte")
    assert client.autorise("/compte/factures/2026-6012.pdf")
    assert client.autorise("/dsi/api/inventaire")


def test_exception_limitee_aux_zones_prevues():
    # « /compteur » commence par « /compte » mais n'est pas l'espace client : il reste interdit
    assert not client_hors_ligne().autorise("/compteur")


def test_retry_after_en_secondes():
    assert duree_retry_after(SimpleNamespace(headers={"Retry-After": "2"})) == 2


def test_retry_after_absent_ou_en_date():
    assert duree_retry_after(SimpleNamespace(headers={})) == 5
    assert duree_retry_after(SimpleNamespace(headers={"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"})) == 5
