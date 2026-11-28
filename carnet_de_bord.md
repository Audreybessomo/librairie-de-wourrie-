# Carnet de bord

Erreurs rencontrées pendant le travail et leur correction.

## 27/11/2026 : mise en place de l'environnement

### pip installait hors de l'environnement virtuel
- **Symptôme :** `pip install --upgrade pip` affichait « Defaulting to user installation » et un chemin
  `.../Python/3.9/...`.
- **Cause :** l'environnement virtuel était créé mais pas activé. pip utilisait le Python 3.9 du système.
- **Correction :** `source .venv/bin/activate`, puis vérifier que `(.venv)` s'affiche et que pip pointe vers
  `.venv/lib/python3.12`.

### requirements.txt introuvable
- **Symptôme :** `ERROR: Could not open requirements file`.
- **Cause :** le fichier n'existait pas encore dans le dossier.
- **Correction :** installer les bibliothèques, puis écrire `requirements.txt`.

### Dossier introuvable avec `cd`
- **Symptôme :** `no such file or directory` en tapant le chemin complet.
- **Cause :** le nom du dossier « scrapping des données » se termine par un espace.
- **Correction :** mettre le chemin entre guillemets en gardant l'espace final.

### Le serveur du site semble bloqué
- **Symptôme :** après `python server.py`, le terminal n'affiche rien.
- **Cause :** le serveur n'écrit rien au démarrage ; il tourne normalement.
- **Correction :** vérifier dans le navigateur (http://127.0.0.1:8000) et laisser le terminal ouvert.

### Deux sites sur le même port
- **Constat :** le site d'exemples du cours et le site du TP utilisent tous les deux le port 8000.
- **Correction :** arrêter l'un (`Ctrl+C`) avant de lancer l'autre.

### `OSError: [Errno 48] error while attempting to bind on address`
- **Symptôme :** `python serveur.py` plante au démarrage.
- **Cause :** le port 8000 était déjà occupé par une autre copie du serveur, lancée ailleurs.
- **Correction :** arrêter l'autre copie. Pour savoir qui occupe le port : `lsof -nP -iTCP:8000 -sTCP:LISTEN`.

## 27/11/2026 : mission 1, exploration du site

### Les redirections contournaient le robots.txt
- **Constat :** `requests` suit les redirections tout seul. Après la connexion, le site redirige vers `/compte`,
  que le robots.txt interdit : la page aurait été chargée sans vérification.
- **Correction :** dans `wouri_client.py`, les redirections sont suivies une par une
  (`allow_redirects=False`), avec vérification du robots.txt, délai et comptage à chaque étape.

### Conflit entre le robots.txt et la mission 3
- **Constat :** le robots.txt interdit `/compte` et `/dsi/`, nécessaires à la mission 3.
- **Décision :** question posée à l'enseignant ; en attendant, ces pages ne sont pas collectées.

## 27/11/2026 : mission 2, catalogue

### 19 livres sur 20 rejetés à cause de l'ISBN
- **Symptôme :** premier test sur une page : 1 livre valide, 19 rejets « clé de contrôle de l'ISBN incorrecte ».
- **Vérification :** recalcul de la clé ISBN-13 (somme pondérée 1, 3, 1, 3…) pour chaque rejet : l'algorithme
  est juste, mais le dernier chiffre des ISBN du site est aléatoire. Les ISBN sont fictifs.
- **Décision :** vérifier seulement le format (13 chiffres commençant par 978 ou 979). Vérifier la clé
  rejetterait environ 90 % du catalogue, alors que l'ISBN sert d'identifiant pour relier factures et catalogue.

### Collecte anormalement lente
- **Symptôme :** le test sur une page (22 requêtes) a pris 10 minutes au lieu de 20 secondes, sans réponse 429.
- **Vérification :** requêtes chronométrées : le site répond immédiatement (1 seconde par requête, soit le délai
  du robots.txt). Le journal montre une pause de 10 minutes juste après la page 1.
- **Cause probable :** mise en veille du Mac pendant l'exécution. Non reproduit.

## 28/11/2026 : mission 3, mission 4 et volets

### Conflit robots.txt résolu
- **Décision de l'enseignant :** la collecte de `/compte` et `/dsi/` est autorisée.
- **Mise en œuvre :** exception limitée à ces deux zones (`ZONES_AUTORISEES` dans `wouri_client.py`), testée :
  `/compteur` reste interdit.

### Plusieurs requêtes dans la même seconde dans notre propre trace
- **Constat :** le journal de nos accès montre jusqu'à 3 requêtes dans la même seconde.
- **Cause :** après l'envoi du formulaire de connexion, le navigateur (Playwright) suit la redirection vers
  `/compte` immédiatement ; pendant l'exploration, il charge aussi la page, son script et l'API d'un coup.
  Playwright n'intercepte que la première requête d'une chaîne de redirections : impossible de la retarder.
- **Décision :** les images, polices et feuilles de style sont bloquées dans `connexion.py`, et ces rafales sont
  listées par l'analyse de notre trace et signalées dans le rapport, au lieu d'affirmer « jamais plus d'une
  requête par seconde ».

### Virgules effacées dans les titres
- **Symptôme :** « La Route de Bonabéri, tome 3 » affiché « La Route de Bonabéri  tome 3 ».
- **Cause :** `.replace(",", " ")` (pour les séparateurs de milliers) appliqué à toute la phrase.
- **Correction :** fonctions `fcfa()` et `ecart_fcfa()` qui ne mettent en forme que le montant.

### Le CERT-FR coupe les connexions, puis le programme reste bloqué
- **Symptôme :** `RemoteDisconnected` après une dizaine d'avis ; au lancement suivant, plus de 10 minutes sans
  rien dans le journal.
- **Diagnostic :** aucune connexion ouverte (`lsof`) : le programme dormait, probablement après un refus assorti
  d'un très long `Retry-After`, sans le signaler.
- **Correction :** reprises après une coupure (5, 10 puis 15 s), chaque attente écrite dans le journal, requête
  abandonnée si l'attente demandée dépasse 2 minutes, délai porté à 2 s pour le CERT-FR, avis gardés en cache.

### Faux positifs de la NVD
- **Constat :** CVE-2019-0190 (Apache httpd) pour OpenSSL 3.0.17, CVE-2020-29396 (Odoo) et CVE-2021-32052
  (Django) pour Python 3.9.21.
- **Cause :** la recherche par CPE renvoie aussi les CVE où notre produit n'est que la plateforme d'un autre
  logiciel (indicateur `vulnerable: false`).
- **Correction :** on ne garde que les CVE où le produit est marqué vulnérable (`produit_vulnerable()`).

### Ordre du plan de mise à jour peu logique
- **Constat :** Redis (faille à 9,9 sur un serveur exposé à Internet) arrivait 5ᵉ, derrière Python, interne et
  sans faille urgente, parce que le tri plaçait la fin de vie avant tout.
- **Correction :** d'abord les composants avec des failles urgentes, de la plus grave à la moins grave, puis
  ceux en fin de vie, puis les autres.

### Noms de fichiers écrits en dur
- **Constat :** le nom du journal de l'incident (`incident-2026-11-03.log`) et les listes d'adresses de Bing et
  Google, téléchargées à la main, auraient manqué après `--vider` ou avec une nouvelle graine.
- **Correction :** les journaux sont cherchés par motif (`incident*.log`) et les listes d'adresses sont
  téléchargées par l'observatoire lui-même.

## 28/11/2026 : collecte avec ma fiche personnelle

### Création de la fiche
- **Consigne de l'enseignant :** pas de fiche fournie ; chacun crée `fiche.env` avec un code unique (matricule ou UUID).
- **Fait :** UUID `fe4e5092-b781-49f5-a9f6-6e54c715542d` dans `Librairie_Wouri/fiche.env` et `.env` (mot de passe gardé dans `.env`, hors du dépôt),
  site relancé. La catégorie suivie passe de Jeunesse à Économie, l'inventaire contient PostgreSQL :
  le code a tout traité sans modification.

### Le journal de nos accès ne contient pas tout
- **Constat :** 21 lignes seulement, alors que l'observatoire venait d'envoyer 435 requêtes ; 11 lignes viennent de
  ma navigation manuelle (navigateur de VS Code).
- **Cause :** avec une fiche, ce journal ne garde que les requêtes faites avec la session connectée ; les requêtes
  du catalogue (sans cookie) n'y sont pas.
- **Correction :** l'analyse de notre trace sépare l'observatoire (notre User-Agent) de la navigation manuelle,
  et mesure le rythme sur l'observatoire seul : 10 requêtes, 1 par seconde au plus. La question 3 s'appuie sur
  nos propres compteurs (table `executions`).

### Jeu de données du CERT-FR : des avis hors inventaire
- **Constat :** en relisant les 10 avis, 3 portaient sur OpenSSL (absent de mon inventaire, présent dans celui de
  l'entraînement) et un sur « PostgreSQL Anonymizer », un autre logiciel que PostgreSQL.
- **Cause :** les avis étaient choisis parmi tout le cache, qui garde les avis des exécutions précédentes, et le
  mot du titre ne suffit pas à reconnaître le produit.
- **Correction :** choix parmi les avis de l'inventaire du jour (table `avis_certfr`), en exigeant qu'un système
  affecté porte exactement le nom du produit ; test ajouté.
