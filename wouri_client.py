"""Client HTTP commun de l'observatoire pour le site de la Librairie Wouri.

Toutes les requêtes vers le site passent par ce client, qui applique les règles du sujet :
- User-Agent de la fiche : ObservatoireWouri/1.0 (+MATRICULE; courriel) ;
- robots.txt respecté : pages interdites et délai entre deux requêtes ;
- réponse 429 : on attend la durée indiquée par l'en-tête Retry-After, puis on réessaie ;
- compteurs de requêtes et de réponses 429 (question 3 du rapport) ;
- jeton de contrôle de chaque page reçue, retenu pour la table controles.
"""
import os
import time
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

import structure_site

load_dotenv()  # lit le fichier .env : les identifiants restent hors du code

BASE = os.environ["WOURI_URL"]

# Zones interdites par le robots.txt. Le délai et les 429 s'y appliquent toujours.
ZONES_AUTORISEES = ("/compte", "/dsi/")
USER_AGENT = (f"ObservatoireWouri/1.0 (+{os.environ['WOURI_MATRICULE']}; "
              f"{os.environ['WOURI_COURRIEL']})")


def duree_retry_after(rep, defaut=5):
    """Durée d'attente demandée par le serveur dans l'en-tête Retry-After, en secondes."""
    try:
        return int(rep.headers.get("Retry-After", defaut))
    except ValueError:  # l'en-tête peut aussi contenir une date : on prend la valeur par défaut
        return defaut


class ClientWouri:
    def __init__(self):
        self.session = requests.Session()  # garde les cookies, donc la connexion
        self.session.headers["User-Agent"] = USER_AGENT
        self.nb_requetes = 0
        self.nb_429 = 0
        self.jetons = {}  # chemin de la page -> jeton de contrôle
        self.delai = 0.0
        self.derniere_requete = 0.0

        # Le robots.txt est lu avant toute autre page
        rep = self._envoyer("GET", urljoin(BASE, "/robots.txt"))
        self.robots_txt = rep.text
        self.robots = RobotFileParser()
        self.robots.parse(rep.text.splitlines())
        # Délai demandé par le site ; 1 seconde par prudence s'il n'en indique pas
        self.delai = self.robots.crawl_delay(USER_AGENT) or 1.0

    def autorise(self, chemin):
        """Vrai si la page peut être collectée : permise par le robots.txt, ou dans une zone
        explicitement autorisée par le propriétaire du site."""
        url = urljoin(BASE, chemin)
        page = urlparse(url).path
        if any(page == zone.rstrip("/") or page.startswith(zone.rstrip("/") + "/")
               for zone in ZONES_AUTORISEES):
            return True
        return self.robots.can_fetch(USER_AGENT, url)

    def get(self, chemin, **kwargs):
        return self._suivre("GET", chemin, **kwargs)

    def post(self, chemin, **kwargs):
        return self._suivre("POST", chemin, **kwargs)

    def _suivre(self, methode, chemin, max_redirections=5, **kwargs):
        """Envoie la requête et suit les redirections une par une, en vérifiant le
        robots.txt à chaque étape : une redirection ne doit pas mener à une page interdite."""
        for _ in range(max_redirections + 1):
            if not self.autorise(chemin):
                raise PermissionError(f"Page interdite par robots.txt : {chemin}")
            rep = self._envoyer(methode, urljoin(BASE, chemin), allow_redirects=False, **kwargs)
            if not rep.is_redirect:
                if "html" in rep.headers.get("Content-Type", ""):
                    self.noter_jeton(rep.url, rep.text)
                return rep
            chemin = urljoin(rep.url, rep.headers["Location"])
            methode, kwargs = "GET", {}  # après une redirection, le navigateur fait un simple GET
        raise RuntimeError(f"Trop de redirections depuis {chemin}")

    def noter_jeton(self, url, html):
        """Retient le jeton de contrôle d'une page HTML, à conserver avec les données.
        Appelée pour chaque page reçue par ce client, et par connexion.py pour les pages Playwright."""
        meta = BeautifulSoup(html, "lxml").select_one(structure_site.JETON)
        if meta and meta.get("content"):
            self.jetons[urlparse(url).path] = meta["content"]

    def _envoyer(self, methode, url, essais_max=5, **kwargs):
        for _ in range(essais_max):
            # 1. Attendre le délai demandé depuis la requête précédente
            attente = self.derniere_requete + self.delai - time.monotonic()
            if attente > 0:
                time.sleep(attente)

            # 2. Envoyer la requête
            rep = self.session.request(methode, url, timeout=15, **kwargs)
            self.derniere_requete = time.monotonic()
            self.nb_requetes += 1

            # 3. En cas de 429, respecter Retry-After puis réessayer
            if rep.status_code != 429:
                return rep
            self.nb_429 += 1
            pause = duree_retry_after(rep)
            print(f"  429 reçu sur {url} : nouvel essai dans {pause} s")
            time.sleep(pause)
        rep.raise_for_status()
