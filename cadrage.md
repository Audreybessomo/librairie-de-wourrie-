# Mission 1 : cadrage

*Relevés faits du 27 au 28/11/2026 en mode entraînement (compte E0000), puis vérifiés avec ma fiche personnelle :
robots.txt et structure du site identiques. Avec ma fiche, l'inventaire comprend aussi PostgreSQL (`srv-db-01`, interne).*

## Synthèse par source

| | Site Wouri | NVD (NIST) | CERT-FR | endoflife.date |
|---|---|---|---|---|
| **Type de collecte** | pages Web (catalogue, fiches), documents (factures PDF, journaux), API JSON (inventaire) | API JSON paginée (`/rest/json/cves/2.0`) | index JSON des avis, puis export JSON de chaque avis | API JSON v1, en version bêta |
| **robots.txt** | interdit `/recherche`, `/compte`, `/dsi/` ; `Crawl-delay: 1` ; GPTBot interdit partout | aucun (`services.nvd.nist.gov/robots.txt` répond 404) | interdit `/pdf`, `/tar`, `/js`, `/fonts`, `/fiche/` ; les avis sont autorisés | `Allow: /` |
| **Conditions ou licence** | site fictif d'évaluation ; règles de la section 4 du sujet ; accès à `/compte` et `/dsi/` autorisé par l'enseignant | conditions d'utilisation de la NVD : mention obligatoire « This product uses the NVD API but is not endorsed or certified by the NVD. » | Licence Ouverte / Etalab 2.0 : réutilisation libre en citant la source et la date | projet communautaire ouvert ; API en bêta, sans garantie de stabilité |
| **Limite de débit** | réponses 429 avec `Retry-After` ; aucune reçue à 1 requête par seconde | 5 requêtes par 30 s sans clé (50 avec clé) ; 6 s recommandées entre deux requêtes | non publiée ; coupures de connexion observées en enchaînant les requêtes | non publiée |
| **Données personnelles** | nom du client dans l'espace client ; adresses IP et User-Agents des visiteurs dans les journaux | aucune (logiciels) | aucune (logiciels) | aucune (logiciels) |
| **Rythme retenu** | 1 requête par seconde, une seule à la fois ; environ 440 requêtes par jour | 6 s entre deux requêtes ; 7 requêtes par jour | 2 s entre deux requêtes ; l'index chaque jour, puis seulement les avis nouveaux ou révisés (cache) | 1 s entre deux requêtes ; 6 requêtes par jour |

Les requêtes vers le site Wouri portent le User-Agent de la fiche, `ObservatoireWouri/1.0 (+MATRICULE; courriel)`.
Celles vers les sources publiques portent `ObservatoireWouri/1.0 (TP de scraping)`, sans matricule ni courriel,
puisque ce sont des services extérieurs.

## Site de la Librairie Wouri

### Pages : statiques, rendues en JavaScript, protégées par connexion

| Page | Type | Accès | Contenu |
|---|---|---|---|
| `/` | statique | libre | liens vers le catalogue et la connexion |
| `/catalogue/page-N.html` | statique | libre | 20 livres par page, lien « suivant » |
| `/livre/<slug>.html` | statique, avec un bloc JSON-LD | libre | ISBN, auteur, catégorie, prix, parution, stock |
| `/connexion` | statique, formulaire POST | libre | champs `csrf` (caché), `matricule`, `mot_de_passe` |
| `/compte` | statique | connexion (cookie `session_wouri`) | catégorie suivie, liste des factures |
| `/compte/factures/<numéro>.pdf` | document PDF | connexion | lignes de la facture, total, ligne « Contrôle » |
| `/dsi/` | statique | connexion | liens vers l'inventaire et les journaux |
| `/dsi/inventaire` | **rendue en JavaScript** : `inventaire.js` appelle `/dsi/api/inventaire` | connexion | logiciels, versions, serveur, exposition |
| `/dsi/api/inventaire` | API JSON | connexion | même contenu, plus le champ `controle` |
| `/dsi/journaux/*.log` | documents texte | connexion | journal du 3 novembre, journal de nos accès |
| `/recherche` | – | interdite par le robots.txt | inutile pour l'observatoire, jamais visitée |

### Jetons de contrôle

| Où | Forme |
|---|---|
| pages HTML | `<meta name="wouri-controle" content="…" data-matricule="E0000">`, différent pour chaque page |
| factures PDF | ligne `Contrôle : …` |
| API d'inventaire | clé `controle` du JSON |

Tous sont enregistrés dans la table `controles(chemin, jeton, jour)`.

### Le conflit entre le robots.txt et la mission 3

Le robots.txt interdit `/compte` et `/dsi/` à tous les robots, alors que la mission 3 en a besoin. La question a été
posée à l'enseignant, qui joue le rôle du propriétaire du site et a **autorisé** la collecte de ces deux
zones. L'exception est limitée à ces deux zones et documentée dans `wouri_client.py` (`ZONES_AUTORISEES`).
Le délai et la gestion des 429 s'y appliquent comme ailleurs.

### Méthode retenue pour l'inventaire

La page `/dsi/inventaire` est vide à la réception : le script `inventaire.js` va chercher les données ensuite.
En observant les requêtes du navigateur (`mission3_explorer.py`, l'équivalent de l'onglet Réseau), on a trouvé
l'appel `GET /dsi/api/inventaire`. L'observatoire appelle **directement cette API** avec requests :
- une seule requête au lieu de quatre (page, feuille de style, script, API) ;
- pas de navigateur à lancer, donc moins de mémoire et de temps ;
- des données déjà structurées en JSON, sans HTML à analyser.

Si l'API change, `mission3_explorer.py` permet de retrouver la nouvelle adresse.

## Données personnelles (loi n° 2024/017)

*À confronter au texte de la loi : définitions et principes de finalité, de minimisation et de conservation.*

- **Espace client :** le nom du client est affiché, mais l'observatoire **ne l'enregistre pas**. Il n'est utile à
  aucune question : c'est le principe de minimisation. Les factures sont conservées pour le rapprochement.
- **Journaux d'accès :** chaque ligne contient l'**adresse IP** et le **User-Agent** d'un visiteur. Une adresse IP
  peut permettre d'identifier indirectement une personne : c'est donc une donnée personnelle. Le traitement est
  limité à la finalité de sécurité (analyse de l'incident). Le rapport ne cite que l'adresse du robot fautif, et
  les journaux restent sur le poste de la DSI.
- **Notre User-Agent :** il contient le matricule et le courriel de l'étudiante, communiqués volontairement au
  propriétaire du site pour qu'il puisse identifier et contacter l'auteur de la collecte.
- **NVD, CERT-FR, endoflife.date :** ces sources ne décrivent que des logiciels.

## Rythme de collecte retenu

Une exécution complète par jour, à 6 h 30 (cron), séquentielle :
- **site Wouri :** 1 requête par seconde (`Crawl-delay: 1`). Le catalogue (20 pages et 400 fiches) en représente
  l'essentiel : de 7 à 15 minutes ;
- **sources publiques :** un délai propre à chaque site, un cache pour les avis du CERT-FR, et des reprises
  limitées en cas de 429, de 503 ou de coupure.
