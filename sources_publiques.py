"""Client HTTP pour les sources publiques : NVD, CERT-FR et endoflife.date.

- User-Agent sans matricule ni courriel : ce sont des services extérieurs.
- robots.txt lu une fois par site et respecté.
- Délai propre à chaque site entre deux requêtes (6 secondes pour la NVD sans clé).
- Réponses 429 et 503 réessayées après la durée de Retry-After.
- La clé d'API NVD (facultative, dans .env) n'est envoyée qu'à la NVD.
"""
import logging
import os
import time
from collections import Counter
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests
from dotenv import load_dotenv

from wouri_client import duree_retry_after

load_dotenv()
log = logging.getLogger("sources")

ATTENTE_MAX = 120  # au-delà, on abandonne la requête au lieu d'attendre (secondes)
USER_AGENT_PUBLIC = "ObservatoireWouri/1.0 (TP de scraping)"
NVD = "services.nvd.nist.gov"
CLE_NVD = os.environ.get("NVD_API_KEY") or None

# Secondes entre deux requêtes vers un même site
DELAIS = {
    NVD: 0.6 if CLE_NVD else 6.0,  # NIST : 5 requêtes par 30 s sans clé, 6 s recommandées
    "cert.cyber.gouv.fr": 2.0,
    "endoflife.date": 1.0,
}


class ClientPublic:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT_PUBLIC
        self.derniere = {}            # site -> heure de la dernière requête
        self.robots = {}              # site -> règles du robots.txt (None : pas de robots.txt)
        self.nb_requetes = Counter()  # site -> nombre de requêtes
        self.nb_refus = Counter()     # site -> nombre de réponses 429 ou 503

    def get(self, url, essais_max=4, **kwargs):
        site = urlparse(url).hostname
        if not self._autorise(url):
            raise PermissionError(f"Interdit par le robots.txt de {site} : {url}")
        if site == NVD and CLE_NVD:
            kwargs.setdefault("headers", {})["apiKey"] = CLE_NVD
        for essai in range(1, essais_max + 1):
            try:
                rep = self._envoyer(site, url, **kwargs)
            except (requests.ConnectionError, requests.Timeout) as erreur:
                if essai == essais_max:
                    raise
                log.warning("%s : connexion interrompue (%s), nouvel essai dans %d s",
                            site, type(erreur).__name__, 5 * essai)
                time.sleep(5 * essai)  # on attend un peu plus à chaque essai
                continue
            if rep.status_code not in (429, 503):
                rep.raise_for_status()
                return rep
            self.nb_refus[site] += 1
            pause = duree_retry_after(rep, defaut=30)
            if pause > ATTENTE_MAX or essai == essais_max:
                # On n'insiste pas : on abandonne cette requête plutôt que de bloquer l'observatoire
                log.warning("%s : réponse %d, attente demandée %d s : requête abandonnée (%s)",
                            site, rep.status_code, pause, url)
                break
            log.warning("%s : réponse %d, nouvel essai dans %d s", site, rep.status_code, pause)
            time.sleep(pause)
        rep.raise_for_status()

    def _envoyer(self, site, url, **kwargs):
        attente = self.derniere.get(site, 0) + DELAIS.get(site, 1.0) - time.monotonic()
        if attente > 0:
            time.sleep(attente)
        rep = self.session.get(url, timeout=90, **kwargs)
        self.derniere[site] = time.monotonic()
        self.nb_requetes[site] += 1
        return rep

    def _autorise(self, url):
        site = urlparse(url).hostname
        if site not in self.robots:
            rep = self._envoyer(site, f"https://{site}/robots.txt")
            if rep.ok and "text/plain" in rep.headers.get("Content-Type", ""):
                regles = RobotFileParser()
                regles.parse(rep.text.splitlines())
                self.robots[site] = regles
            else:
                self.robots[site] = None  # pas de robots.txt (la NVD répond 404) : rien d'interdit
        regles = self.robots[site]
        return regles is None or regles.can_fetch(USER_AGENT_PUBLIC, url)
