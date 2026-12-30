"""Fabrique la démonstration de la page web : la vraie scène, de vraies réponses de Moun's, leur voix. Usage : python outils/demo_site.py"""
import asyncio, json, re, shutil, subprocess, sys
from pathlib import Path

R = Path(__file__).resolve().parent.parent
APP, SITE = R / "live/avatar-ia", R / "site"
sys.path[:0] = [str(APP), str(R)]
import serveur  # noqa: E402
from studio import chartes, levres, polices, voix  # noqa: E402

QUIZ = {"sorte": "quiz", "question": "En 1947, qu'a-t-on trouvé coincé dans un ordinateur de Harvard ?",
        "choix": ["Une pièce de monnaie", "Un papillon de nuit", "Une clé"], "duree": 40}
VERITE = "C'était un papillon de nuit ! Les ingénieurs l'ont scotché dans leur cahier, en notant : premier vrai cas de bug trouvé."
CLIPS = {
    "bonjour": ("Bonjour ! Moi, c'est Moun's. Je suis une intelligence artificielle, et j'anime des directs à la place de ceux qui ne "
                "veulent pas se montrer. Posez-moi une question, juste en dessous.", "sourire", {}),
    "avatar": ("Oui ! MAHU peut créer un avatar comme moi pour toi : ton nom, tes couleurs, une voix au choix et tes produits, "
               "pour tes directs sur TikTok, YouTube ou Facebook. C'est sur devis, sur WhatsApp.", "enthousiaste",
               {"q": "Je peux avoir un avatar comme toi ?"}),
    "humain": ("Non, je suis une intelligence artificielle, et je le dis toujours. Mon visage a été inventé par ordinateur, et ma voix "
               "est une voix de synthèse. Mais je lis vraiment les messages, et je réponds.", "sourire", {"q": "Tu es une vraie personne ?"}),
    "couture": ("La couture, quel beau métier ! Imagine tes modèles en photo sur ton propre site : la cliente choisit, elle commande, "
                "même quand ton atelier est fermé.", "coeur", {"q": "Je suis couturière", "causerie": True}),
    "bisou": ("Oh, un bisou ! Il est arrivé pile sur ma joue. Merci ! En direct, tout le monde peut m'en envoyer un.", "coeur", {"q": "Bisou 💋", "causerie": True}),
    "quiz": ("Petit quiz ! En 1947, qu'a-t-on trouvé coincé dans un ordinateur de Harvard ? Un : une pièce de monnaie. Deux : un "
             "papillon de nuit. Trois : une clé. À toi de jouer !", "enthousiaste", {"jeu": QUIZ}),
    "gagne": ("Bravo, bien joué ! " + VERITE, "enthousiaste", {}),
    "perdu": ("Raté, mais bien essayé ! " + VERITE, "sourire", {}),
}


async def main():
    c = json.loads((APP / "config.json").read_text(encoding="utf-8"))
    a = c["avatar"]
    (SITE / "audio").mkdir(parents=True, exist_ok=True)

    async def clip(cle, texte, geste, plus):
        brut = R / ".travail" / f"{cle}.wav"; brut.parent.mkdir(exist_ok=True)
        mots = await voix.en_direct_vivant(serveur.prononcer(texte, a["prononciation"]), brut, a["debit"], a["hauteur"], a["voix"])
        await asyncio.to_thread(subprocess.run, ["ffmpeg", "-v", "error", "-y", "-i", str(brut), "-b:a", "80k", str(SITE / "audio" / f"{cle}.mp3")], check=True)
        m = {"type": "parle", "id": cle, "audio": f"/audio/{cle}.mp3", "texte": texte, "geste": geste, "situation": "impose",
             "levres": levres.piste(SITE / "audio" / f"{cle}.mp3", mots), "mots": serveur.mots_affiches(texte, mots, a["prononciation"]), "duree": round(mots[-1][2] + .4, 2)}
        if "q" in plus:
            m |= {"situation": "causerie" if plus.get("causerie") else "question", "public": {"prenom": "Visiteur", "texte": plus["q"]}}
        if "jeu" in plus:
            m |= {"situation": "jeu", "jeu": plus["jeu"]}
        return cle, m

    clips = dict(await asyncio.gather(*(clip(k, *v) for k, v in CLIPS.items())))
    (SITE / "clips.json").write_text(json.dumps(clips, ensure_ascii=False), encoding="utf-8")
    (SITE / "polices.css").write_text(polices.css(*chartes.ABMCY_SITE.polices, "Chakra Petch:wght@500;600;700"), encoding="utf-8")
    (SITE / "logos").mkdir(exist_ok=True)
    for f in ("abmcy-site-afrique.svg", "mahu-logo-blanc.png"):
        shutil.copyfile(R / "ressources/logos" / f, SITE / "logos" / f)
    s = (APP / "page/scene.html").read_text(encoding="utf-8")
    pont = '''// démonstration : la page donne les messages à la place du serveur
$("#son").remove();
window.demo = m => { if (audioCtx.state === "suspended") audioCtx.resume();
  if (m.type === "parle") { lecteur.pause(); if (!m.public && active) questionFinie(); if (!m.jeu && !m.resultat) fermerJeu(); parler(m); }
  else if (m.type === "votes") votes(m.comptes); else if (m.type === "reaction") reagir(m); };
$("#marque-logo").src = "/logos/mahu-logo-blanc.png"; $("#marque-logo").classList.add("mot"); $("#marque").hidden = true;
$("#plaque em").hidden = true; $("#plaque em").style.display = "none";
$("#sujet").textContent = "Un avatar qui répond en direct"; $(".pastille.direct").lastChild.textContent = "Démo";
remplirMur(PRODUITS);
parent.postMessage("scene-prete", location.origin);'''
    produits = [p for p in json.loads((APP / "produits.json").read_text(encoding="utf-8")) if p.get("image")]
    pont = pont.replace("PRODUITS", json.dumps([{k: p.get(k, "") for k in ("nom", "image", "prix")} for p in produits], ensure_ascii=False))
    shutil.copytree(APP / "page/humain", SITE / "page/humain", dirs_exist_ok=True)
    for f in ("humain.js", "sons.js"):
        shutil.copyfile(APP / "page" / f, SITE / "page" / f)
    (SITE / "images").mkdir(exist_ok=True)
    for p in produits:
        shutil.copyfile(APP / p["image"].lstrip("/"), SITE / p["image"].lstrip("/"))
    s, n = re.subn(r"^connecter\(\);$", lambda _: pont, s, flags=re.M)
    assert n == 1
    s = s.replace('if (!new URLSearchParams(location.search).has("dessin")) import', "import")
    s = s.replace('$("#son").style.display = "grid"', "void 0").replace("<head>", '<head>\n<meta name="robots" content="noindex">', 1)
    (SITE / "scene.html").write_text(s, encoding="utf-8", newline="\n")
    print({k: v["duree"] for k, v in clips.items()})

asyncio.run(main())
