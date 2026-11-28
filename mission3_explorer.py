"""Mission 3, exploration : connexion avec Playwright, puis relevé de l'espace client.

Enregistre toutes les requêtes faites par le navigateur (l'équivalent de l'onglet Réseau)
pour comprendre d'où viennent les données.
"""
import os
import time
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

import structure_site as S
from wouri_client import BASE, USER_AGENT, ClientWouri

client = ClientWouri()  # lit le robots.txt et le délai
requetes = []

with sync_playwright() as p:
    navigateur = p.chromium.launch()
    contexte = navigateur.new_context(user_agent=USER_AGENT)  # notre User-Agent, pas celui de Chrome
    page = contexte.new_page()
    page.on("request", lambda r: requetes.append(f"{r.resource_type:10} {r.method:4} {r.url}"))

    page.goto(urljoin(BASE, S.CONNEXION))
    time.sleep(client.delai)
    page.fill(S.CONNEXION_MATRICULE, os.environ["WOURI_MATRICULE"])
    page.fill(S.CONNEXION_MOT_DE_PASSE, os.environ["WOURI_MOT_DE_PASSE"])
    page.locator(S.CONNEXION_BOUTON).first.click()
    page.wait_for_load_state("networkidle")

    print("Page après connexion :", page.url)
    html = page.content()
    print(html)
    print("\nLiens de la page :")
    for a in BeautifulSoup(html, "lxml").select("a[href]"):
        print(f"  {a.get_text(strip=True):30} {a['href']}")

    # Espace DSI : page d'accueil, puis chaque page HTML qu'elle propose
    requetes.append("----- espace DSI -----")
    time.sleep(client.delai)
    page.goto(urljoin(BASE, "/dsi/"))
    page.wait_for_load_state("networkidle")
    html_dsi = page.content()
    print("\n=== /dsi/ ===")
    print(BeautifulSoup(html_dsi, "lxml").select_one("main"))
    for a in BeautifulSoup(html_dsi, "lxml").select("main a[href]"):
        cible = urljoin(page.url, a["href"])
        if cible.endswith((".log", ".txt", ".csv", ".gz", ".pdf", ".json")):
            continue  # un fichier à télécharger : on le récupérera avec requests
        time.sleep(client.delai)
        requetes.append(f"----- {cible} -----")
        page.goto(cible)
        page.wait_for_load_state("networkidle")
        print(f"\n=== {cible} (après exécution du JavaScript) ===")
        print(BeautifulSoup(page.content(), "lxml").select_one("main"))
    navigateur.close()

print("\nRequêtes envoyées par le navigateur :")
print("\n".join(requetes))
