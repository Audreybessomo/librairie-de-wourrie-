"""Configuration des tests : les modules de l'observatoire sont à la racine du dépôt.

Les tests n'envoient aucune requête : ils travaillent sur de petits extraits écrits à la main.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Valeurs par défaut si le fichier .env est absent (les tests ne se connectent jamais)
os.environ.setdefault("WOURI_URL", "http://127.0.0.1:8000")
os.environ.setdefault("WOURI_MATRICULE", "E0000")
os.environ.setdefault("WOURI_MOT_DE_PASSE", "test")
os.environ.setdefault("WOURI_COURRIEL", "test@example.com")
