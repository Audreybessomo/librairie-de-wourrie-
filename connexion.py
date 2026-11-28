"""Connexion à l'espace client avec Playwright, comme l'impose le sujet (mission 3).

Playwright ne sert qu'à se connecter. Le cookie de session est ensuite transmis au client HTTP
(requests), qui fait le reste de la collecte : c'est plus léger qu'un navigateur, et le délai,
le User-Agent, le comptage des requêtes et les jetons restent gérés au même endroit.
"""
import os
import time
from urllib.parse import urljoin, urlparse

from playwright.sync_api import sync_playwright

import structure_site as S
from wouri_client import BASE, USER_AGENT

# Ressources inutiles pour les données : on ne les télécharge pas (moins de requêtes pour le site)
RESSOURCES_INUTILES = {"image", "font", "stylesheet", "media"}


def se_connecter(client):
    """Se connecte avec Playwright, transmet la session à `client` et renvoie la page d'arrivée
    (adresse, HTML), c'est-à-dire l'espace client."""
    if not client.autorise(S.CONNEXION):
        raise PermissionError(f"Page interdite par robots.txt : {S.CONNEXION}")

    def filtrer(route):
        if route.request.resource_type in RESSOURCES_INUTILES:
            route.abort()
        else:
            route.continue_()

    def compter(requete):
        if requete.resource_type not in RESSOURCES_INUTILES:
            client.nb_requetes += 1

    with sync_playwright() as p:
        navigateur = p.chromium.launch()
        contexte = navigateur.new_context(user_agent=USER_AGENT)  # notre User-Agent, pas celui de Chrome
        page = contexte.new_page()
        page.route("**/*", filtrer)
        page.on("request", compter)

        time.sleep(client.delai)
        page.goto(urljoin(BASE, S.CONNEXION))
        client.noter_jeton(page.url, page.content())

        time.sleep(client.delai)
        page.fill(S.CONNEXION_MATRICULE, os.environ["WOURI_MATRICULE"])
        page.fill(S.CONNEXION_MOT_DE_PASSE, os.environ["WOURI_MOT_DE_PASSE"])
        page.locator(S.CONNEXION_BOUTON).first.click()
        page.wait_for_load_state()
        if urlparse(page.url).path == S.CONNEXION:
            raise RuntimeError("Connexion refusée : vérifier WOURI_MATRICULE et WOURI_MOT_DE_PASSE dans .env")

        url, html = page.url, page.content()
        client.noter_jeton(url, html)
        for cookie in contexte.cookies():  # la session passe du navigateur à requests
            client.session.cookies.set(cookie["name"], cookie["value"],
                                       domain=cookie["domain"], path=cookie["path"])
        navigateur.close()

    client.derniere_requete = time.monotonic()  # le délai repart de la dernière requête du navigateur
    return url, html
