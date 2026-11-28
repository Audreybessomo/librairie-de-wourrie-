"""Correspondance entre les produits de l'inventaire et les identifiants des sources publiques.

Avec une nouvelle graine, l'inventaire peut contenir d'autres produits : les plus courants sont
déjà prévus. Pour un produit absent, on essaie son nom tel quel et le journal le signale.
"""

# Produit de l'inventaire -> « éditeur:produit » dans la nomenclature CPE de la NVD
CPE = {
    "nginx": ["f5:nginx", "nginx:nginx"],   # nginx est passé de nginx:nginx à f5:nginx en 2022
    "apache": ["apache:http_server"],
    "httpd": ["apache:http_server"],
    "tomcat": ["apache:tomcat"],
    "php": ["php:php"],
    "python": ["python:python"],
    "nodejs": ["nodejs:node.js"],
    "openssl": ["openssl:openssl"],
    "openssh": ["openbsd:openssh"],
    "redis": ["redis:redis"],
    "mysql": ["oracle:mysql"],
    "mariadb": ["mariadb:mariadb"],
    "postgresql": ["postgresql:postgresql"],
    "mongodb": ["mongodb:mongodb"],
    "wordpress": ["wordpress:wordpress"],
    "drupal": ["drupal:drupal"],
    "jquery": ["jquery:jquery"],
    "elasticsearch": ["elastic:elasticsearch"],
}

# Produit de l'inventaire -> identifiant sur endoflife.date (par défaut : le même nom)
ENDOFLIFE = {
    "apache": "apache-http-server",
    "httpd": "apache-http-server",
}

# Produit de l'inventaire -> mot cherché dans les titres des avis du CERT-FR (par défaut : le nom)
CERTFR = {
    "apache": "Apache HTTP Server",
    "httpd": "Apache HTTP Server",
    "nodejs": "Node.js",
}


def cpe(produit):
    return CPE.get(produit, [f"{produit}:{produit}"])


def endoflife(produit):
    return ENDOFLIFE.get(produit, produit)


def mot_certfr(produit):
    return CERTFR.get(produit, produit)
