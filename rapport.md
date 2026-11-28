# Rapport : observatoire du SI de la Librairie Wouri

TP individuel, Scraping de données, Master 1, KEYCE 2026-2027. Spécialité : **cybersécurité** (volet cyber
approfondi ; volets IA et ASI en version de base).

> Résultats obtenus le **28/11/2026** avec ma fiche personnelle, créée selon la consigne de l'enseignant
> (code `fe4e5092-b781-49f5-a9f6-6e54c715542d`), par une exécution complète depuis une base vide
> (`python observatoire.py --vider`), sans erreur.

## 1. Ce que fait l'observatoire

Chaque matin (cron, 6 h 30), `observatoire.py` enchaîne :

1. **catalogue** (mission 2) : 20 pages en suivant la pagination, 400 fiches, validation Pydantic, JSON Lines et SQLite ;
2. **espace client et DSI** (mission 3) : connexion avec Playwright, catégorie suivie, factures PDF, inventaire, journaux ;
3. **vulnérabilités** (volet cyber) : NVD et CERT-FR pour chaque composant de l'inventaire ;
4. **fins de support** (volet ASI) : endoflife.date ;
5. **avis du CERT-FR** (volet IA) : schéma Pydantic rempli par règles ;
6. **rapport d'une page** (mission 4) : rapprochement des factures et analyse du trafic.

Tout est stocké dans `donnees/wouri.db`, avec la date de collecte. Les jetons de contrôle (pages HTML, factures
PDF, API) sont dans la table `controles(chemin, jeton, jour)` : 430 jetons pour l'exécution du 28/11/2026.
L'observatoire repart d'une base vide sans intervention (`--vider`), et une étape en échec n'empêche pas les suivantes.

## 2. Choix techniques

| Choix | Raison |
|---|---|
| Un **client HTTP unique** pour le site (`wouri_client.py`) | User-Agent, robots.txt, délai d'1 s, gestion des 429 (`Retry-After`), comptage et jetons appliqués à chaque requête, sans possibilité d'oubli |
| Redirections suivies **une par une** | `requests` les suit sans vérifier le robots.txt ; chaque redirection est aussi une requête à espacer et à compter |
| Accès à `/compte` et `/dsi/` | interdits par le robots.txt mais indispensables à la mission 3 : **autorisation de l'enseignant** (propriétaire du site). Exception limitée à ces deux zones, testée |
| **Sélecteurs regroupés** dans `structure_site.py` | une nouvelle version du site ne demande de modifier qu'un fichier |
| **JSON-LD** prioritaire sur le HTML pour les fiches | données faites pour les machines (prix en nombre) ; HTML en secours |
| ISBN : **format** vérifié, pas la clé de contrôle | les ISBN du site sont fictifs (19 sur 20 ont une clé fausse sur un premier échantillon) ; l'ISBN sert d'identifiant de rapprochement |
| **Playwright seulement pour la connexion**, puis requests avec le même cookie | imposé par le sujet pour la connexion ; requests est plus léger et garde toutes les règles de collecte |
| **API cachée** `/dsi/api/inventaire` plutôt que la page en JavaScript | repérée en observant les requêtes du navigateur ; 1 requête au lieu de 4, pas de navigateur, JSON déjà structuré |
| Nom du client **non enregistré** | minimisation des données personnelles (loi n° 2024/017) |
| NVD : recherche par **CPE** (`virtualMatchString`) et filtre `vulnerable` | CVE de la version exacte ; écarte les CVE où le produit n'est que la plateforme d'un autre logiciel |
| CERT-FR : **index JSON** et **cache** des avis | une requête pour l'index ; seuls les avis nouveaux ou révisés sont retéléchargés |
| Notre trace : requêtes de l'observatoire **séparées** de la navigation manuelle | le journal de nos accès contient aussi nos visites dans un navigateur ; le rythme de l'observatoire se mesure sur ses seules requêtes |
| **Tests pytest** (49) sur des extraits écrits à la main | vérifier chaque fonction sans solliciter le site, et voir immédiatement ce qui casse si le site change |

## 3. Difficultés rencontrées

Le détail est dans `carnet_de_bord.md`. Les principales :

- **robots.txt contre mission 3** : `/compte` et `/dsi/` interdits ; la question a été posée à l'enseignant avant toute collecte.
- **ISBN fictifs** : la vérification de la clé rejetait 95 % du premier échantillon.
- **Mise en veille du Mac** : collectes interrompues pendant plusieurs minutes (diagnostiqué avec `pmset -g log`) ;
  les exécutions se font maintenant Mac branché, sous `caffeinate`.
- **CERT-FR** : coupures de connexion en série, puis un programme bloqué sans message ; ajout de reprises,
  d'un journal de chaque attente et d'un plafond d'attente.
- **Faux positifs de la NVD** : CVE d'Odoo et de Django rattachées à Python (et d'Apache à OpenSSL en entraînement).
- **Journal de nos accès** : il ne contient que les requêtes faites avec notre session connectée, et il mélange
  l'observatoire et notre navigation manuelle ; l'analyse les sépare par User-Agent.

## 4. Limites

- **Prix dans le temps** : les factures datent de septembre et d'octobre 2026, le catalogue est celui du jour ; un
  écart peut venir d'un changement de prix légitime.
- **Règle de détection** calibrée sur une seule journée et par minute calendaire : un robot plus lent (moins de
  30 pages par minute) ou qui change d'adresse IP passerait au travers.
- **Usurpation** vérifiée par les listes officielles d'adresses, pas par DNS inverse.
- **Notre trace** : le journal de nos accès ne montre que la partie connectée de la collecte (une dizaine de requêtes par exécution) ; les
  421 requêtes du catalogue n'y figurent pas. La question 3 s'appuie donc sur nos propres compteurs.
- **NVD** : le résultat dépend de la correspondance produit → CPE (`referentiels.py`), à compléter pour un produit inconnu.
- **CERT-FR** : la recherche par mot du titre ramène des avis voisins (« MongoDB PHP Driver » pour PHP) ; seule
  une CVE commune avec la NVD compte comme confirmation.
- **Priorités** : un serveur interne n'a jamais de vulnérabilité urgente selon notre règle, même avec 38 failles
  (PostgreSQL) ; c'est un choix à discuter.
- **endoflife.date** : API en bêta, susceptible de changer.
- Versions facultatives non faites : collecte avec Scrapy ; versions approfondies des volets IA et ASI.

## 5. Réponses aux questions

### Question 1 : quelles factures présentent des anomalies ?

Catégorie suivie : **Économie** (42 titres, prix moyen 14 065,48 FCFA, 22 en rupture de stock). Six factures,
19 lignes, toutes rapprochées du catalogue par l'ISBN.

| Facture | Ligne | Livre | Prix facturé | Prix catalogue | Écart |
|---|---|---|---|---|---|
| 2026-1889 | 3 | Le Dernier Train du Littoral (2 ex.) | 26 000 FCFA | 25 750 FCFA | +250 FCFA par exemplaire |
| 2026-9243 | 2 | Le Secret de Bonabéri (3 ex.) | 6 250 FCFA | 4 250 FCFA | +2 000 FCFA par exemplaire |
| 2026-9533 | 1 | Le Pont du Mont Cameroun, tome 3 (1 ex.) | 6 750 FCFA | 8 000 FCFA | −1 250 FCFA (facturé moins cher) |

De plus, la facture **2026-1889** affiche un total de **170 000 FCFA** alors que la somme de ses lignes fait
**166 500 FCFA** : **3 500 FCFA** de trop. Toutes les lignes sont bien calculées (quantité × prix unitaire) et tous
les ISBN facturés existent dans le catalogue. Les écarts vont dans les deux sens : ce sont des erreurs de
facturation, pas seulement des majorations.

### Question 2 : quel robot est à l'origine de l'incident du 3 novembre ?

| | Robot fautif | bingbot (indexation) | Visiteurs |
|---|---|---|---|
| Adresses IP | **102.98.251.250** (une seule) | 102 adresses, toutes dans les plages officielles de Microsoft (40.77.167.0/24) | 310 adresses |
| User-Agent | `Go-http-client/2.0` (bibliothèque Go par défaut) | `bingbot/2.0` | navigateurs (iPhone, Firefox et Chrome sous Windows, Safari sur Mac, téléphones TECNO et itel) |
| Période | **09:11:00 → 10:31:59 (81 minutes)** | toute la journée | toute la journée |
| Requêtes | **17 494** (90 % des 19 400 lignes de la journée) | 136 | 1 770 |
| Débit maximal | **4 par seconde, 232 par minute** | quelques requêtes par heure | 3 pages par minute au plus |
| Pages | uniquement les fiches `/livre/`, chacune demandée une soixantaine de fois | fiches `/livre/` | catalogue, fiches, accueil, recherche, avec CSS |
| Réponses | 13 772 × 200, **3 158 × 429** (ignorées), **564 × 503** (serveur saturé) | 200 | 200 |
| robots.txt | jamais lu | – | – |

Le robot se distingue par son **volume**, son **débit**, son **insistance malgré les 429**, son parcours qui
redemande sans cesse les mêmes fiches, et son User-Agent d'outil de programmation. Il **n'usurpe pas** l'identité
d'un robot connu : il ne se présente pas comme Googlebot ou bingbot, et les 102 adresses qui se disent bingbot
sont officielles.

**Règle de détection** : plus de 30 pages (hors CSS, scripts et images) dans une même minute. Elle détecte le
robot avec **0 faux positif sur 412 adresses légitimes**, et c'est encore vrai pour tous les seuils testés, de 3
à 120 pages par minute (visiteur le plus rapide : 3 pages par minute ; robot : 232). Le seuil de 30 garde une
marge des deux côtés ; sur le journal d'entraînement, un visiteur atteignait 4 pages par minute et un seuil de 3
faisait 2 faux positifs. Ne compter que les pages évite de bloquer un visiteur dont le navigateur charge d'un coup
une page et ses ressources.

**Trois mesures de protection** : limiter le débit par adresse IP au niveau du serveur Web (nginx `limit_req`),
avec blocage temporaire après des 429 répétés ; un cache pour les fiches des livres ; une règle de détection
comme celle-ci, branchée sur le journal en temps réel (fail2ban).

### Question 3 : combien de requêtes votre collecte envoie-t-elle au site Wouri, et combien de réponses 429 ?

Une exécution complète envoie **435 requêtes** au site Wouri : 421 pour le catalogue (robots.txt, 20 pages,
400 fiches) et 14 pour l'espace client et la DSI (robots.txt, 3 pour la connexion, 6 factures, l'API d'inventaire,
la page des journaux, 2 journaux). **Aucune réponse 429** n'a été reçue. Les chiffres de chaque exécution sont
dans la table `executions`. Dans le journal de nos accès, les 21 requêtes connectées de l'observatoire au 28/11 (deux exécutions : le journal s'accumule) sont
espacées d'au moins 1 seconde.

### Question 4 : quels composants sont en fin de vie, et dans quel ordre les mettre à jour ?

Deux composants sur six sont en fin de vie : **nginx 1.24** (depuis le 23/04/2024) et **Python 3.9** (depuis le
31/10/2025). Ordre conseillé : d'abord les composants qui ont des vulnérabilités urgentes, de la plus grave à la
moins grave, puis ceux en fin de vie, puis les autres.

| Rang | Composant | Serveur | Action | Raison |
|---|---|---|---|---|
| 1 | Redis 6.2.19 | srv-web-01 (Internet) | correctif 6.2.24 | CVE-2025-49844, note 9,9 ; 6 failles urgentes |
| 2 | PHP 8.3.25 | srv-web-01 (Internet) | correctif 8.3.37 | 14 failles urgentes (jusqu'à 9,8) |
| 3 | WordPress 6.8.2 | srv-blog (Internet) | correctif 6.8.13 | 2 failles urgentes (8,1) |
| 4 | nginx 1.24.0 | srv-web-01 (Internet) | migrer vers 1.31.10 | **fin de vie** depuis 2024 ; CVE-2023-44487 (7,5) |
| 5 | Python 3.9.21 | srv-fichiers (interne) | migrer vers 3.15.2 | **fin de vie** ; 15 failles, aucune urgente car serveur interne |
| 6 | PostgreSQL 15.13 | srv-db-01 (interne) | correctif 15.20 | 38 failles (jusqu'à 8,8), aucune urgente car serveur interne |

Au total : **91 vulnérabilités**, dont **23 urgentes** (P1 : critique, ou élevée sur un serveur exposé à
Internet), 46 importantes et 22 à planifier ; **79** sont confirmées par un avis du CERT-FR.

### Question 5 : comment la Librairie Wouri pourrait-elle détecter ou limiter votre propre collecte ?

**Détecter** : notre User-Agent nous nomme (`ObservatoireWouri/1.0 (+code; courriel)`). Même sans lui, la
collecte se voit dans le journal complet du serveur : un intervalle d'exactement 1 seconde, très régulier ; les
400 fiches parcourues dans l'ordre ; aucune feuille de style ni image chargée par requests ; pas d'en-tête
`Referer` ; tous les jours à la même heure. Le journal de nos accès, qui ne garde que les requêtes connectées,
montre au 28/11 21 requêtes de l'observatoire (deux exécutions) à 1 seconde d'intervalle, faciles à distinguer de nos 14 visites manuelles
dans un navigateur (autre User-Agent, en-tête `Referer`, page et script chargés dans la même seconde).

**Limiter** : interdire `ObservatoireWouri` dans le robots.txt, que nous respectons ; abaisser la limite de débit
(des 429) ou augmenter le `Crawl-delay` ; bloquer notre User-Agent ou notre adresse IP ; exiger une connexion pour
le catalogue ; ou plus simplement nous proposer une API ou un export du catalogue, plus économe qu'une collecte
page par page.

### Question 6 : quelles parties du code dépendent de la structure actuelle du site ?

- `structure_site.py`, regroupé exprès : sélecteurs CSS du catalogue, des fiches, de la connexion et de l'espace
  client ; expressions régulières des factures PDF ; adresse et clés JSON de l'API d'inventaire ; adresse et liens
  des journaux.
- `mission3_client.py` : l'ordre des colonnes de la liste des factures (numéro, date, total, lien) et du tableau
  des PDF (ISBN, désignation, quantité, prix unitaire, total).
- `mission2_catalogue.py` : les libellés du tableau des fiches (« ISBN », « Parution », « Disponibilité »…) et le
  format de date `JJ/MM/AAAA`.
- `volet_cyber_trafic.py` : le format des journaux (Combined Log Format) et leurs noms (`incident*.log`, `*acces*.log`).
- `wouri_client.py` : les zones autorisées (`/compte`, `/dsi/`).

Les tests (`python -m pytest`) servent de filet : après un changement du site, ils montrent ce qui casse.

## 6. Usage de l'IA

Voir `declaration_ia.md` : demandes faites, résultats conservés et vérifications effectuées.
