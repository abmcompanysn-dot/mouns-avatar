"""Où se trouvent les choses : le studio, ses ressources, les navigateurs, ffmpeg, le dossier Téléchargements."""
import os
import shutil
from pathlib import Path

STUDIO = Path(__file__).resolve().parent.parent
RESSOURCES = STUDIO / "ressources"
PHOTOS = RESSOURCES / "photos"
LOGOS = RESSOURCES / "logos"
MODELES = RESSOURCES / "modeles"
POLICES = STUDIO / "polices"
TRAVAIL = STUDIO / ".travail"          # pages HTML de chaque rendu, gardées pour les ouvrir en cas de doute
TELECHARGEMENTS = Path.home() / "Downloads"


def _premier(*chemins):
    for c in chemins:
        if Path(c).exists():
            return str(c)
    return str(chemins[0])


CHROME = _premier(r"C:/Program Files/Google/Chrome/Application/chrome.exe",
                  r"C:/Program Files (x86)/Google/Chrome/Application/chrome.exe")
EDGE = _premier(r"C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
                r"C:/Program Files/Microsoft/Edge/Application/msedge.exe")
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"


def sortie(nom):
    """Dossier de livraison dans Téléchargements (créé s'il manque).

    Avec la variable d'environnement STUDIO_SORTIE, tout part dans ce dossier à la place
    (pour un essai, sans toucher aux fichiers livrés).
    """
    essai = os.environ.get("STUDIO_SORTIE")
    d = Path(essai) / nom if essai else TELECHARGEMENTS / nom
    d.mkdir(parents=True, exist_ok=True)
    return d
