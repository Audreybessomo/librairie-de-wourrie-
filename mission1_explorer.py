"""Mission 1 : première exploration du site Wouri.

Lit le robots.txt, repère le jeton de contrôle, visite une seule fois chaque lien de
l'accueil (pas plus loin), puis teste la connexion pour savoir où mène l'espace client.
Aucune page interdite par le robots.txt n'est chargée.
"""
import os
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from wouri_client import BASE, USER_AGENT, ClientWouri


def jeton(html):
    """Jeton de contrôle de la page : <meta name="wouri-controle" content="...">."""
    meta = BeautifulSoup(html, "lxml").select_one('meta[name="wouri-controle"]')
    return meta["content"] if meta else None


def liens_internes(rep):
    """Chemins des liens d'une page qui restent sur le site Wouri."""
    chemins = {}
    for a in BeautifulSoup(rep.text, "lxml").select("a[href]"):
        url = urlparse(urljoin(rep.url, a["href"]))
        if url.netloc == urlparse(BASE).netloc:
            chemins[url.path] = a.get_text(strip=True)
    return chemins


client = ClientWouri()
print("User-Agent utilisé :", USER_AGENT)
print("\n=== robots.txt ===")
print(client.robots_txt)
print(f"Délai retenu entre deux requêtes : {client.delai} s")

accueil = client.get("/")
print("\nJeton de contrôle de l'accueil :", jeton(accueil.text))

print("\n=== Visite des liens de l'accueil ===")
for chemin in sorted(liens_internes(accueil)):
    if chemin == "/":
        continue
    if not client.autorise(chemin):
        print(f"{chemin:25} interdit par robots.txt : non visité")
        continue
    rep = client.get(chemin)
    page = BeautifulSoup(rep.text, "lxml")
    arrivee = urlparse(rep.url).path
    redirection = f" -> redirigé vers {arrivee}" if arrivee != chemin else ""
    titre = page.title.get_text(strip=True) if page.title else "-"
    scripts = [s.get("src", "script en ligne") for s in page.find_all("script")]
    print(f"{chemin:25} {rep.status_code}{redirection} | {titre} | "
          f"scripts : {scripts or 'aucun'} | jeton : {jeton(rep.text)}")

print("\n=== Formulaire de connexion ===")
page_connexion = client.get("/connexion")
form = BeautifulSoup(page_connexion.text, "lxml").find("form")
print(f"action={form.get('action')!r}  method={form.get('method')!r}")
donnees = {}
for champ in form.find_all("input"):
    nom, type_ = champ.get("name"), champ.get("type", "text")
    print(f"  champ {nom!r} de type {type_!r}")
    if type_ == "hidden":
        donnees[nom] = champ.get("value", "")  # par exemple un jeton anti-CSRF
    elif type_ == "password":
        donnees[nom] = os.environ["WOURI_MOT_DE_PASSE"]
    elif nom:
        donnees[nom] = os.environ["WOURI_MATRICULE"]

print("\n=== Test de connexion ===")
try:
    rep = client.post(urljoin(page_connexion.url, form.get("action") or ""), data=donnees)
    print(f"Arrivée sur {urlparse(rep.url).path} (code {rep.status_code}), "
          f"cookies reçus : {list(client.session.cookies.keys())}")
    print("Liens visibles une fois connecté (non visités) :")
    for chemin, texte in sorted(liens_internes(rep).items()):
        etat = "autorisé" if client.autorise(chemin) else "INTERDIT par robots.txt"
        print(f"  {texte:20} {chemin:30} {etat}")
except PermissionError as erreur:
    print(f"Connexion envoyée, cookies reçus : {list(client.session.cookies.keys())}")
    print("Redirection non suivie :", erreur)

print(f"\nRequêtes envoyées : {client.nb_requetes}, réponses 429 : {client.nb_429}")
