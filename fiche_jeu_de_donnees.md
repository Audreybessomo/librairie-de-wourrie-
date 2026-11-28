# Fiche du jeu de données : avis du CERT-FR

| Élément | Valeur |
|---|---|
| Provenance | CERT-FR (cert.cyber.gouv.fr), export JSON de chaque avis (`/avis/<référence>/json/`) |
| Licence | Licence Ouverte / Etalab 2.0 : réutilisation libre, y compris commerciale, en citant la source et la date de mise à jour |
| Date de collecte | 2026-11-28 |
| Contenu | 10 avis validés (0 rejetés), les plus récents parmi ceux qui concernent l'inventaire du SI |
| Champs | référence, titre, date de publication, produits, risques, CVE, correctif, adresse de l'avis |
| Méthode | remplissage par règles (correspondance de champs, expression régulière pour la section « Solutions »), validation Pydantic |
| Fichier | `donnees/avis_certfr.jsonl` |
| Limites | petit échantillon ; le correctif renvoie souvent au bulletin de l'éditeur sans numéro de version |

*Source : CERT-FR, avis de sécurité, consultés le 2026-11-28.*
