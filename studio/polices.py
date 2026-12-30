"""Polices Google téléchargées une seule fois dans studio-abmcy/polices, puis intégrées aux pages en base64.

Chrome sans fenêtre refuse les polices file:// et Google Fonts ne répond pas toujours : on garde une copie
locale de chaque famille (blocs latin et latin-ext seulement, ceux des accents français).

    from studio import polices
    css = polices.css("Cinzel:wght@500;600;700", "Manrope:wght@400;600;800")
    css = polices.css(*chartes.ABMCY_SITE.polices)        # les polices d'une charte

Une famille = la syntaxe de Google Fonts (« Nom:wght@400;700 » ou « Nom » seul).
"""
import base64
import re
import urllib.parse
import urllib.request

from .chemins import POLICES

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
SOUS_ENSEMBLES = ("latin", "latin-ext")

# Le jeu de la série « Paroles d'entrepreneur » (l'ancien polices.py de chaque dossier d'affiches).
PAROLES = ("Cinzel:wght@500;600;700;800", "Manrope:wght@400;500;600;700;800",
           "Mrs Saint Delafield", "Great Vibes", "Oswald:wght@500;600;700")

_b64 = {}


def _lire(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60).read()


def _slug(famille):
    return re.sub(r"[^a-z0-9]+", "-", famille.lower()).strip("-")


def _css_famille(famille):
    """Le CSS d'une famille, avec des noms de fichiers locaux (téléchargé la première fois)."""
    cache = POLICES / f"{_slug(famille)}.css"
    if cache.exists():
        return cache.read_text(encoding="utf-8")
    POLICES.mkdir(parents=True, exist_ok=True)
    url = "https://fonts.googleapis.com/css2?family=" + urllib.parse.quote(famille, safe=":;@,").replace("%20", "+") + "&display=block"
    texte = _lire(url).decode()
    garde = []
    for sous, bloc in re.findall(r"/\* ([\w-]+) \*/\s*(@font-face \{.*?\})", texte, re.S):
        if sous not in SOUS_ENSEMBLES:
            continue
        lien = re.search(r"url\((https://[^)]+)\)", bloc).group(1)
        nom = lien.rsplit("/", 1)[-1]
        if not (POLICES / nom).exists():
            (POLICES / nom).write_bytes(_lire(lien))
        garde.append(bloc.replace(lien, nom))
    if not garde:
        raise RuntimeError(f"police introuvable chez Google : {famille}")
    cache.write_text("\n".join(garde), encoding="utf-8")
    return cache.read_text(encoding="utf-8")


def _integrer(css):
    def remplace(m):
        nom = m.group(1)
        if nom not in _b64:
            _b64[nom] = base64.b64encode((POLICES / nom).read_bytes()).decode()
        return f"url(data:font/woff2;base64,{_b64[nom]})"
    return re.sub(r"url\(([\w.-]+\.woff2)\)", remplace, css)


def css(*familles):
    """Les @font-face des familles demandées, fichiers intégrés en base64 (à mettre dans <style>)."""
    return _integrer("\n".join(_css_famille(f) for f in familles))


def css_inline():
    """Compatibilité avec les anciens scripts : le jeu « Paroles d'entrepreneur »."""
    return css(*PAROLES)


if __name__ == "__main__":
    import sys
    for f in sys.argv[1:] or PAROLES:
        print(f, "->", _css_famille(f).count("@font-face"), "blocs")
