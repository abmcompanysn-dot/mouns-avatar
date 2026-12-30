"""La conversation de Moun's : comprendre ce que les gens écrivent (question, ville, métier, bonjour…) et les jeux du direct.

Tout marche sans IA : ce sont des règles simples. Avec l'IA (clé Groq), les mêmes situations lui sont confiées.
Les résultats des votes et du quiz viennent seulement des vrais messages du chat : jamais de faux votes.
"""
import json
import re
import time
from collections import Counter
from pathlib import Path

from cerveau import _sans_accents

ICI = Path(__file__).resolve().parent
DONNEES = json.loads((ICI / "conversation.json").read_text(encoding="utf-8"))
VOTE_RE = re.compile(r"^\W*(?:reponse|je dis|c'?est|la|le|numero)?\W*([1-3]|[abc])\W*$")
VOTE_MOTS = {"un": 0, "une": 0, "deux": 1, "trois": 2}


def _mot(m, bas):
    """Le mot (ou son début : « livr » pour « livraison ») est dans le texte, pas au milieu d'un autre mot."""
    return re.search(r"(?<![a-z0-9])" + re.escape(_sans_accents(m)), bas) is not None


def _mot_exact(m, bas):
    return re.search(r"(?<![a-z0-9])" + re.escape(_sans_accents(m)) + r"(?![a-z0-9])", bas) is not None


def comprendre(texte):
    """Message qui n'est pas une question -> (intention, détail), ou None s'il n'y a rien à dire."""
    bas = _sans_accents(texte).replace("’", "'")
    for metier, d in DONNEES["metiers"].items():
        if any(_mot(m, bas) for m in d["mots"]):
            return "metier", metier
    for ville in DONNEES["villes"]:
        if _mot_exact(ville, bas):
            return "ville", ville
    for sorte, mots in DONNEES["intentions"].items():
        if any(m in texte if not m.isascii() and not m.isalpha() else _mot_exact(m, bas) for m in mots):
            return sorte, None
    return None


def meilleure_faq(texte, faq):
    """La réponse toute prête qui colle le mieux : le plus de mots reconnus, les plus longs d'abord."""
    bas = _sans_accents(texte).replace("’", "'")
    notes = [(sum(len(m) for m in f["mots"] if _mot(m, bas)), -i, f) for i, f in enumerate(faq)]
    note, _, f = max(notes, key=lambda x: x[:2], default=(0, 0, None))
    return f if note else None


class Jeux:
    """Quiz et sondages : le public répond 1, 2 ou 3 dans le chat."""

    def __init__(self):
        self.liste, self.i = DONNEES["jeux"], 0
        self.actuel, self.scores = None, Counter()

    def suivant(self):
        j = self.liste[self.i % len(self.liste)]
        self.i += 1
        self.actuel = j | {"votes": {}, "ordre": [], "ouvert": False, "fin": None}
        return self.actuel

    def public(self):
        j = self.actuel
        return {"sorte": "quiz" if "bonne" in j else "sondage", "question": j["question"], "choix": j["choix"]}

    def ouvrir(self, secondes):
        """Appelé quand la question commence à se dire : le vote dure `secondes`."""
        if self.actuel:
            self.actuel["ouvert"], self.actuel["fin"] = True, time.time() + secondes

    def fini(self):
        return bool(self.actuel and self.actuel["fin"] and time.time() >= self.actuel["fin"])

    def voter(self, pseudo, prenom, texte):
        """True si le message est un vote. Un vote par personne ; au quiz, seule la première réponse compte."""
        j = self.actuel
        if not j or not j["ouvert"]:
            return False
        bas = _sans_accents(texte).strip()
        m = VOTE_RE.match(bas)
        if m:
            c = m.group(1)
            n = int(c) - 1 if c.isdigit() else "abc".index(c)
        elif bas in VOTE_MOTS:
            n = VOTE_MOTS[bas]
        else:
            return False
        if n >= len(j["choix"]) or ("bonne" in j and pseudo in j["votes"]):
            return True
        if pseudo not in j["votes"]:
            j["ordre"].append((pseudo, prenom))
        j["votes"][pseudo] = n
        return True

    def comptes(self):
        c = Counter(self.actuel["votes"].values())
        return [c.get(i, 0) for i in range(len(self.actuel["choix"]))]

    def resultat(self):
        """Ferme le jeu et rend le résultat (gagnants dans l'ordre d'arrivée des réponses)."""
        j, comptes = self.actuel, self.comptes()
        r = self.public() | {"comptes": comptes, "total": sum(comptes), "explication": j.get("explication", "")}
        if "bonne" in j:
            r["bonne"] = j["bonne"]
            bons = [(ps, p) for ps, p in j["ordre"] if j["votes"][ps] == j["bonne"]]
            for ps, p in bons:
                if p:
                    self.scores[(ps, p)] += 1
            r["gagnants"] = [p for _, p in bons if p][:3]
            r["podium"] = [[p, n] for (_, p), n in self.scores.most_common(3)]
        elif j.get("themes") and r["total"] and comptes.count(max(comptes)) == 1:
            r["theme"] = j["themes"][comptes.index(max(comptes))]         # le public a choisi la suite
        self.actuel = None
        return r
