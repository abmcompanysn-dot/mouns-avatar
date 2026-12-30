"""Copie depuis le studio uniquement ce qui est public (liste blanche). Usage : python outils/exporter.py <dossier studio-abmcy>"""
import re, shutil, sys
from pathlib import Path

STUDIO, ICI = Path(sys.argv[1]), Path(__file__).resolve().parent.parent
APP = "live/avatar-ia"
FICHIERS = ["studio/__init__.py", "studio/chartes.py", "studio/chemins.py", "studio/polices.py", "studio/voix.py", "studio/levres.py"] + [
    f"{APP}/{f}" for f in ("serveur.py", "cerveau.py", "conversation.py", "sources.py", "conversation.json", "phrases.json",
                           "config.json", "produits.json", "prompt.md", "mots-interdits.txt", "page/scene.html", "page/regie.html",
                           "page/humain.js", "page/sons.js", "humain/construire_humain.py", "humain/preparer_photos.py", "humain/requirements.txt",
                           "tests/conversation_test.py", "tests/flux_test.py", "tests/bisou_test.py")]
LOGOS = ["abmcy-site-afrique.svg", "mahu-logo-blanc.png", "abmcy-core.svg", "abmcy-or.png"]
POLICES = r"chakra-petch|cinzel|manrope|poppins|geist"

for f in FICHIERS + [f"ressources/logos/{x}" for x in LOGOS]:
    (ICI / f).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(STUDIO / f, ICI / f)
for f in (STUDIO / APP / "images").iterdir():
    (ICI / APP / "images").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(f, ICI / APP / "images" / f.name)
for d, garde in (("page/humain", "*"), ("humain/source", "*.*"), ("musique", "*.ogg")):          # la présentatrice réaliste (visage inventé par IA)
    (ICI / APP / d).mkdir(parents=True, exist_ok=True)
    for f in (STUDIO / APP / d).glob(garde):
        shutil.copyfile(f, ICI / APP / d / f.name)
(ICI / "polices").mkdir(exist_ok=True)
for css in (STUDIO / "polices").glob("*.css"):
    if re.match(POLICES, css.name):
        shutil.copyfile(css, ICI / "polices" / css.name)
        for w in re.findall(r"[\w-]+\.woff2", css.read_text(encoding="utf-8")):
            shutil.copyfile(STUDIO / "polices" / w, ICI / "polices" / w)
# la version 3D n'est pas publiée
p = ICI / APP / "page/scene.html"
s = p.read_text(encoding="utf-8")
s, n = re.subn(r'<script type="importmap">.*?</script>\s*<script type="module">.*?</script>\s*',
               '<script type="module">\n  // la présentatrice réaliste (photo animée, lèvres) ; ?dessin dans l\'adresse : la version dessinée, plus légère\n'
               '  if (!new URLSearchParams(location.search).has("dessin")) import("/page/humain.js");\n</script>\n', s, flags=re.S)
assert n == 1
p.write_text(s, encoding="utf-8", newline="\n")
print("copié")
