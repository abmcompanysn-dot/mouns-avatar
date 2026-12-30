"""Avatar IA en direct : accueille les gens par leur prénom, répond au chat, parle du sujet et des produits.

    python serveur.py                     # répétition avec un faux public (simulation)
    python serveur.py --tiktok monpseudo  # lit le vrai direct TikTok de @monpseudo
    python serveur.py --youtube VIDEO_ID  # lit le chat d'un direct YouTube
    python serveur.py --sans-simulation --tiktok monpseudo --youtube VIDEO_ID   # les deux à la fois

Puis ouvrir :
    http://localhost:8765/        la régie (toi) : chat, ce que dit l'avatar, pause, faire dire, sujet, produits
    http://localhost:8765/scene   l'image du direct (1080 x 1920) : à mettre dans OBS en « Navigateur »

Voir LISEZ-MOI.md (OBS, TikTok, YouTube, règles des plateformes).
"""
import argparse
import asyncio
import base64
import hashlib
import hmac
import io
import random
import json
import mimetypes
import os
import re
import sys
import time
import uuid
from collections import deque
from pathlib import Path

from aiohttp import ClientSession, ClientTimeout, WSMsgType, web

ICI = Path(__file__).resolve().parent
sys.path[:0] = [str(ICI), str(ICI.parents[1])]            # le dossier studio/ est deux niveaux plus haut
from cerveau import Cerveau, _sans_accents, contient_interdit, prenom  # noqa: E402
import conversation  # noqa: E402
import sources  # noqa: E402
from studio import chartes, chemins, levres, polices, voix  # noqa: E402

mimetypes.add_type("text/javascript", ".js")           # modules de la scène 3D (Windows peut dire text/plain)
mimetypes.add_type("model/gltf-binary", ".glb")

AUDIO = chemins.TRAVAIL / "live" / "audio"
NUMERO_RE = re.compile(r"(?:\+?\d[\s.\-]?){8,}")         # un numéro de téléphone écrit dans le chat
MOTS_QUESTION_STRICTS = ("combien", "comment", "pourquoi", "quand", "quel", "quelle", "est-ce", "c'est quoi", "prix", "tarif",
                         "info", "je veux", "j'aimerais", "je voudrais", "possible", "vous faites", "vous livrez")
MOTS_QUESTION = ("combien", "comment", "pourquoi", "quand", "où", "ou ", "quel", "quelle", "est-ce", "c'est quoi",
                 "tu ", "vous ", "peut", "prix", "payer", "wave", "orange", "livr", "commander", "acheter", "marche",
                 "info", "avatar", "carte", "site", "appli")


def _mot_entier(mot, texte):
    import re
    return re.search(r"(?<!\w)" + re.escape(mot.lower()) + r"(?!\w)", texte) is not None


def prononcer(texte, regles):
    """Le texte donné à la voix : « Moun's » devient « Mouns », « MAHU » devient « Mahou »… (l'écran garde l'orthographe)."""
    import re
    for ecrit, dit in sorted(regles.items(), key=lambda x: -len(x[0])):
        texte = re.sub(r"(?<![\w.])" + re.escape(ecrit) + r"(?![\w])", dit, texte)
    return texte


def offre_valable(p):
    """Une offre datée (« valable_jusqu_au ») disparaît d'elle-même le lendemain de sa date."""
    fin = p.get("valable_jusqu_au")
    return not fin or time.strftime("%Y-%m-%d") <= fin


def _norm(t):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if c.isalnum())


def _jetons(texte, regles):
    """Les mots affichés. Une expression de plusieurs mots qui se prononce autrement (le numéro) reste d'un seul tenant."""
    groupes = sorted((k for k in (regles or {}) if " " in k), key=len, reverse=True)
    for k in groupes:
        texte = texte.replace(k, k.replace(" ", "\x00"))
    return [t.replace("\x00", " ") for t in texte.split()]


def mots_affiches(texte, mots, regles=None):
    """Les mots du texte (avec leur ponctuation) calés sur les heures de la voix (qui les rend sans ponctuation)."""
    if not mots:
        return None
    sortie, j, fin, rates = [], 0, 0.0, 0
    for tok in _jetons(texte, regles):
        debut = None
        for part in prononcer(tok, regles or {}).split():     # « ABMCY » se dit en 5 mots, le numéro en 12
            n = _norm(part)
            if not n:
                continue
            k = j
            while k < len(mots) and k < j + 4 + 3 * rates:      # cherche le mot de la voix qui correspond
                m = _norm(mots[k][0])
                if m and (m in n or n in m):
                    debut = mots[k][1] if debut is None else debut
                    fin, j = mots[k][2], k + 1
                    break
                k += 1
        rates = 0 if debut is not None else rates + 1
        sortie.append([tok, debut if debut is not None else fin, fin])
    return sortie


def qr_svg(lien):
    import qrcode
    import qrcode.image.svg
    img = qrcode.make(lien, image_factory=qrcode.image.svg.SvgPathImage, border=1)
    b = io.BytesIO()
    img.save(b)
    return "data:image/svg+xml;base64," + base64.b64encode(b.getvalue()).decode()


async def produits_abmcy_core(c, journal):
    """Produits d'une boutique ABMCY Core (clé publique pk_live_ dans une variable d'environnement), sinon rien."""
    cle = os.environ.get(c["abmcy_core"]["cle_publique_env"], "")
    if not cle:
        return []
    try:
        async with ClientSession() as s, s.get(f"{c['abmcy_core']['api']}/products", headers={"X-API-Key": cle},
                                                timeout=ClientTimeout(total=15)) as r:
            d = await r.json()
    except Exception as e:
        journal(f"ABMCY Core injoignable : {e.__class__.__name__}")
        return []
    liste = d if isinstance(d, list) else d.get("products") or d.get("items") or d.get("data") or []
    lien = c["abmcy_core"].get("lien_boutique") or c["marque"]["lien"]
    sortie = []
    for p in liste:
        if not p.get("is_active", True):
            continue
        prix = p.get("sale_price") or p.get("price")
        images = p.get("images") or []
        sortie.append({"id": str(p["id"])[:8], "nom": p["name"], "prix": f"{prix:,} FCFA".replace(",", " ") if prix else "Sur devis",
                       "prix_dit": f"{prix} francs CFA" if prix else "", "en_plus": "",
                       "points": [p.get("description", "")[:140]] if p.get("description") else [],
                       "lien": lien, "image": images[0]["url"] if images else ""})
    journal(f"ABMCY Core : {len(sortie)} produits chargés")
    return sortie


def conversation_affichable(texte):
    """Message du public montré à l'écran : court, sans lien, adresse ni numéro."""
    if re.search(r"https?:|www\.|@|\.(com|net|org|sn|me)\b", texte, re.I) or NUMERO_RE.search(texte):
        return ""
    t = re.sub(r"\s+", " ", texte).strip()
    return t if len(t) <= 110 else t[:107].rsplit(" ", 1)[0] + "…"


class Live:
    def __init__(self, c, produits):
        self.c, self.r = c, c["rythme"]
        self.produits = produits
        self.cerveau = Cerveau(c, produits)
        self.arrivees, self.mercis = [], []          # [(prénom, heure)], [(prénom, sorte, quoi)]
        self.questions = deque(maxlen=20)            # (prénom, texte, heure)
        self.chat = deque(maxlen=10)                 # (prénom, texte) récents, donnés à l'IA comme contexte
        self.accueillis = {}
        self.impose = deque()                        # textes que la régie fait dire tels quels
        self.produit_demande = None
        self.q = c.get("questions", {})
        self.pause = False
        self.reponses_auto = self.q.get("mode", "garder") == "repondre"   # sinon il garde les questions pour la régie
        self.gardees, self.notes, self.n_gardee = [], [], 0           # questions gardées ; prénoms à remercier de leur question
        self.a_suivre = deque()                                        # présentation du début, que les bienvenues peuvent couper
        self.invalide = False                                          # la régie a demandé autre chose : la phrase préparée saute
        self.regles = dict(c["avatar"].get("prononciation", {}))
        if c["marque"].get("whatsapp") and c["marque"].get("whatsapp_dit"):
            self.regles[c["marque"]["whatsapp"]] = c["marque"]["whatsapp_dit"]
        self.fichier_questions = chemins.TRAVAIL / "live" / "questions" / f"{time.strftime('%Y-%m-%d')}.txt"
        self.theme_i = self.point_i = self.produit_i = 0
        maintenant = time.time()
        self.fin_parole = self.dernier_produit = self.dernier_rappel = maintenant
        self.dernier_numero = self.dernier_engagement = self.dernier_regles = maintenant
        self.parle = False
        self.dernier_type, self.dernier_accueil = None, 0.0
        self.coupures = 0                       # accueils / mercis / questions dits de suite, sans reprendre la présentation
        self.tache_facebook = None              # lecture des commentaires Facebook (branchée depuis la régie)
        self.eteindre = False
        self.retours, self.speciaux = [], deque()
        self.ouvert = False
        self.dernier_troll = self.dernier_hors_sujet = self.dernier_vide = 0.0
        self.derniere_activite = maintenant
        self.palier_jaime = self.points_dits = 0
        self.clients = {"scene": set(), "regie": set()}
        self.bisous = {}                                              # prénom -> heure de son dernier bisou
        self.reserve, self.derniere_liaison = [], 0.0                 # phrases courtes déjà enregistrées : elles comblent un retard
        m = c.get("musique", {})
        self.musique = {"morceau": m.get("morceau", ""), "volume": m.get("volume", 45)}
        self.qualite, self.mesures = "auto", {}                       # fluidité de chaque affichage de la scène
        self.fini = {}
        self.vus = 0
        self.jeux, self.dernier_jeu = conversation.Jeux(), maintenant       # quiz et votes
        self.causeries = deque(maxlen=6)                                    # (prénom, texte, sens, heure)
        self.derniere_causerie, self.memoire = {}, {}                       # prénom -> heure ; prénom -> ses derniers messages
        self.produit_de, self.dernier_montre = {}, (None, 0.0)              # de quel produit on parle, et avec qui

    # -------------------------------------------------------------- envoi aux pages
    async def envoyer(self, role, msg):
        for ws in list(self.clients[role]):
            try:
                await ws.send_json(msg)
            except Exception:
                self.clients[role].discard(ws)

    def journal(self, texte):
        print(time.strftime("%H:%M:%S"), texte, flush=True)
        asyncio.get_event_loop().create_task(self.envoyer("regie", {"type": "journal", "texte": texte, "h": time.strftime("%H:%M:%S")}))

    def theme(self):
        return self.c["themes"][self.theme_i % len(self.c["themes"])]

    def etat(self):
        return {"type": "etat", "avatar": self.c["avatar"]["nom"], "marque": self.c["marque"], "theme": self.theme()["titre"],
                "themes": [t["titre"] for t in self.c["themes"]], "theme_i": self.theme_i % len(self.c["themes"]),
                "produits": [self.produit_public(p["id"]) for p in self.produits], "pause": self.pause,
                "reponses_auto": self.reponses_auto, "ia": self.cerveau.modele if self.cerveau.ia_ok else None,
                "ia_erreur": self.cerveau.derniere_erreur, "vus": self.vus, "accueillis": len(self.accueillis),
                "avatar_role": self.c["avatar"].get("role", "IA du direct"), "gardees": self.gardees[-80:],
                "repondant": self.q.get("pour", "l'équipe"), "qualite": self.qualite, "musique": self.musique, "morceaux": self.morceaux()}

    def morceaux(self):
        """Les fichiers de musique/ (sans l'extension) : ceux du studio, et ceux que l'on y dépose."""
        return sorted(f.name for f in (ICI / "musique").glob("*") if f.suffix.lower() in (".ogg", ".mp3", ".m4a", ".wav"))

    def affichages(self):
        return {"type": "affichages", "liste": [self.mesures[w] for w in self.clients["scene"] if w in self.mesures]}

    def produit_public(self, pid):
        p = next((x for x in self.produits if x["id"] == pid), None)
        if not p:
            return None
        return {k: p.get(k) for k in ("id", "nom", "prix", "en_plus", "points", "lien", "image", "logo", "pour")} | {"qr": p.get("_qr")}

    # -------------------------------------------------------------- ce qui arrive du direct
    async def recevoir(self, ev):
        t, nom = ev["type"], ev.get("nom", "")
        p = prenom(nom)
        maintenant = time.time()
        if t != "jaime":                                              # les j'aime n'encombrent pas le chat de la régie
            await self.envoyer("regie", {"type": "chat", "ev": ev, "prenom": p, "h": time.strftime("%H:%M:%S")})
        if t != "jaime":
            self.derniere_activite = maintenant
        if t == "arrivee":
            self.vus += 1
            if not p or p in [a for a, _ in self.arrivees] or p in self.retours:
                return
            vu = self.accueillis.get(p)
            if vu is None:
                self.arrivees.append((p, maintenant))                # chaque nouvelle personne est saluée par son prénom
            elif maintenant - vu > self.r["accueil_oubli_min"] * 60:
                self.retours.append(p)                                # elle revient après un moment : « re-bonjour »
            else:
                return
            await self.envoyer("scene", {"type": "arrivee", "prenom": p, "nb": len(self.accueillis) + len(self.arrivees)})
        elif t == "message":
            texte = ev.get("texte", "").strip()
            if not texte:
                return
            if contient_interdit(texte) or contient_interdit(nom):
                if maintenant - self.dernier_troll > 60:              # on recadre, sans citer ni répéter
                    self.dernier_troll = maintenant
                    self.speciaux.append("troll")
                return
            if p and p not in self.accueillis and p not in [a for a, _ in self.arrivees]:
                self.arrivees.append((p, maintenant))                # YouTube : le premier message vaut arrivée
                await self.envoyer("scene", {"type": "arrivee", "prenom": p, "nb": len(self.accueillis) + len(self.arrivees)})
            self.chat.append((p or "quelqu'un", texte))
            if self.jeux.voter(nom, p, texte):                        # 1, 2 ou 3 pendant un quiz ou un vote
                if self.jeux.actuel:
                    await self.envoyer("scene", {"type": "votes", "comptes": self.jeux.comptes(), "prenom": p})
                return
            avant = list(self.memoire.get(p, [])) if p else []
            if p:
                self.memoire.setdefault(p, deque(maxlen=4)).append(texte)
            bas = texte.lower()
            if any(_mot_entier(m, bas) for m in self.c.get("mots_hors_sujet", [])):
                if maintenant - self.dernier_hors_sujet > 90:
                    self.dernier_hors_sujet = maintenant
                    self.speciaux.append("hors_sujet")
                return
            sa = _sans_accents(texte)
            if NUMERO_RE.search(texte):                               # un numéro laissé : jamais lu, gardé pour l'équipe
                await self.garder(p, texte, "numero", ev.get("plateforme", ""))
                return
            identite = any(_sans_accents(m) in sa for m in self.q.get("toujours_repondre", []))
            if self.reponses_auto or identite:                        # « tu es une IA ? » : il répond toujours lui-même
                await self.ecouter(p, texte, avant, identite, maintenant)
                return
            question = ("?" in texte or any(m in sa for m in MOTS_QUESTION_STRICTS)) and len(texte) > 6
            conseil = any(_sans_accents(m) in sa for m in self.q.get("mots_conseil", []))
            if question or conseil:
                await self.garder(p, texte, "question" if question else "conseil", ev.get("plateforme", ""))
        elif t in ("cadeau", "abonne", "partage") and p:
            self.mercis.append((p, t, ev.get("texte") or "le cadeau"))
            await self.envoyer("scene", {"type": "reaction", "sorte": t, "prenom": p})
        elif t == "jaime":
            total, palier = int(ev.get("total") or 0), self.r.get("jaime_palier", 500)
            avant_, self.total_jaime = getattr(self, "total_jaime", total), max(total, getattr(self, "total_jaime", 0))
            if total > avant_ and maintenant - getattr(self, "coeurs_envoyes", 0) > 0.7:     # des cœurs montent à l'écran
                self.coeurs_envoyes = maintenant
                await self.envoyer("scene", {"type": "reaction", "sorte": "jaime", "nb": min(14, total - avant_)})
            if total // palier > self.palier_jaime:
                self.palier_jaime = total // palier
                self.mercis.append(("", "jaime", str(self.palier_jaime * palier)))

    async def ecouter(self, p, texte, avant, identite, maintenant):
        """Moun's répond elle-même : une question passe devant tout le reste, un message simple devient une causerie."""
        sa = _sans_accents(texte)
        sens = conversation.comprendre(texte)
        forte = "?" in texte or any(conversation._mot_exact(m, sa) for m in MOTS_QUESTION_STRICTS)
        question = (forte and len(texte) > 6) or (identite and not (sens and sens[0] in ("compliment", "rire", "metier", "bisou")))
        if not question and not sens and conversation.meilleure_faq(texte, self.c.get("faq", [])):
            question = True                                           # « je veux un site » sans point d'interrogation
        if question:
            if any(n == p and t == texte for n, t, *_ in self.questions):
                return
            self.questions.append((p, texte, maintenant, avant))
            self.invalide = True                                      # la phrase préparée saute : on répond tout de suite
            if self.ouvert and not self.pause:
                await self.envoyer("scene", {"type": "question", "prenom": p, "texte": conversation_affichable(texte)})
            return
        if not sens and self.cerveau.ia_ok and len(texte) > 5:        # l'IA sait rebondir sur n'importe quel message
            sens = ("libre", None)
        if sens and sens[0] == "bisou" and p and maintenant - self.bisous.get(p, 0) > 8:      # il se pose tout de suite sur sa joue
            self.bisous[p] = maintenant
            await self.envoyer("scene", {"type": "reaction", "sorte": "bisou", "prenom": p})
        cle = p or "?"
        attente = 45 if sens and sens[0] in ("salut", "moi", "merci", "rire") else 12
        if not p or not sens or maintenant - self.derniere_causerie.get(cle, 0) < attente:
            return
        self.derniere_causerie[cle] = maintenant
        self.arrivees = [a for a in self.arrivees if a[0] != p]       # elle lui parle : pas besoin d'une bienvenue en plus
        self.accueillis.setdefault(p, maintenant)
        self.causeries.append((p, texte, sens, maintenant, avant))

    async def garder(self, p, texte, sorte, plateforme, remercier=True):
        """Question, conseil ou numéro : noté pour la régie (et dans un fichier du jour), remercié à voix haute par son prénom."""
        self.n_gardee += 1
        g = {"id": self.n_gardee, "h": time.strftime("%H:%M"), "nom": p or "", "texte": texte[:500], "sorte": sorte,
             "plateforme": plateforme, "repondue": False}
        self.gardees.append(g)
        try:
            self.fichier_questions.parent.mkdir(parents=True, exist_ok=True)
            with open(self.fichier_questions, "a", encoding="utf-8") as f:
                f.write(f"{g['h']} | {plateforme} | {sorte} | {p or '?'} | {texte}\n")
        except OSError as e:
            self.journal(f"questions : fichier impossible à écrire ({e.__class__.__name__})")
        if remercier and p and (sorte, p) not in self.notes and len(self.notes) < 12:
            self.notes.append((sorte, p))
        await self.envoyer("regie", {"type": "gardee", "g": g})
        if remercier:
            await self.envoyer("scene", {"type": "note", "prenom": p, "sorte": sorte})

    # -------------------------------------------------------------- que dire maintenant ?
    PUBLIC = {"accueil", "merci", "note", "question", "causerie"}
    INTERRUPTIONS = {"accueil", "merci", "note", "question", "troll", "hors_sujet", "numero", "engagement", "produit",
                     "rappel", "comment_ca_marche", "relance", "silence_vide", "impose", "causerie", "jeu", "jeu_resultat"}

    def choisir(self):
        maintenant = time.time()
        base = {"theme": self.theme()["titre"], "chat": list(self.chat)[-6:]}
        if self.impose:
            x = self.impose.popleft()
            return {"type": "impose", "dire": x} if isinstance(x, str) else base | x
        if not self.ouvert:                                           # le direct commence : il se présente bien
            self.ouvert = True
            self.a_suivre.extend([{"type": "qui_je_suis"}, {"type": "comment_ca_marche"}])
            self.dernier_regles = maintenant
            self.dernier_jeu = maintenant - (self.r.get("jeu_toutes_les_min", 4) - 1.5) * 60    # premier jeu après 1 min 30
            return base | {"type": "ouverture"}
        if self.produit_demande:
            pid, self.produit_demande = self.produit_demande, None
            self.dernier_produit = maintenant
            return base | {"type": "produit", "produit": pid}
        if self.speciaux:
            return base | {"type": self.speciaux.popleft()}
        while self.questions and maintenant - self.questions[0][2] > 180:      # trop ancienne : on laisse
            self.questions.popleft()
        if self.questions:                                            # une question passe avant tout, dans l'ordre d'arrivée
            n, texte, _, avant = self.questions.popleft()
            montre, h = self.dernier_montre
            return base | {"type": "question", "nom": n, "texte": texte, "avant": avant,
                           "produit_contexte": self.produit_de.get(n) or (montre if maintenant - h < 120 else None)}
        if self.jeux.fini():
            r = self.jeux.resultat()
            self.dernier_jeu = maintenant
            suite = next((i for i, th in enumerate(self.c["themes"]) if th["titre"] == r.get("theme")), None)
            if suite is not None:                                     # le thème choisi par le vote commence tout de suite
                self.theme_i, self.point_i = suite, 0
            return base | {"type": "jeu_resultat", "resultat": r}
        # Beaucoup de monde : il accueille, puis il reprend sa présentation, puis il accueille les suivants (regroupés).
        public_ok = self.coupures < self.r.get("coupures_de_suite_max", 1)
        if self.mercis and public_ok:
            nom, sorte, quoi = self.mercis.pop(0)
            meme = [m for m in self.mercis if m[1] == sorte and m[2] == quoi][:3]   # mêmes cadeaux : un seul merci
            for m in meme:
                self.mercis.remove(m)
            noms = list(dict.fromkeys([n for n in [nom] + [m[0] for m in meme] if n]))
            quoi = {"abonne": "l'abonnement", "partage": "le partage"}.get(sorte, quoi)
            return base | {"type": "merci", "sorte": sorte, "noms": noms, "quoi": quoi, "nb": quoi if sorte == "jaime" else ""}
        if self.causeries and public_ok:
            while self.causeries:
                n, texte, sens, h, avant = self.causeries.popleft()
                if maintenant - h < 60:                                # plus vieux : le moment est passé
                    return base | {"type": "causerie", "nom": n, "texte": texte, "sens": sens, "avant": avant}
        accueil_pret = (self.arrivees or self.retours) and \
            maintenant - (self.arrivees[0][1] if self.arrivees else 0) >= self.r["regroupement_accueil_s"]
        tour = not accueil_pret or self.dernier_type == "accueil"    # chacun son tour avec les bienvenues
        if self.notes and tour and public_ok:                                       # « ta question est notée pour Brunel »
            sorte = self.notes[0][0]
            lot = [n for s_, n in self.notes if s_ == sorte][:4 if sorte == "question" else 1]
            self.notes = [x for x in self.notes if not (x[0] == sorte and x[1] in lot)]
            return base | {"type": "note", "sorte": sorte, "noms": lot}
        if accueil_pret and public_ok:
            nb = self.r["accueil_max_noms"]
            lot = [n for n, _ in self.arrivees[:nb]]
            reste = self.arrivees[nb:]
            autres = 0
            if len(reste) > 2 * nb:                                   # une foule : on nomme les premiers, on salue le reste
                autres, reste = len(reste), []
            self.arrivees = reste
            retours, self.retours = self.retours[:3], self.retours[3:]
            for n in lot + retours:
                self.accueillis[n] = maintenant
            return base | {"type": "accueil", "noms": lot, "retours": retours, "autres": autres}
        if self.a_suivre:
            return base | self.a_suivre.popleft()
        if not self.jeux.actuel and maintenant - self.dernier_jeu > self.r.get("jeu_toutes_les_min", 4) * 60:
            self.dernier_jeu = maintenant
            self.jeux.suivant()
            return base | {"type": "jeu", "jeu": self.jeux.public()}
        if not self.jeux.actuel and (self.dernier_type == "sujet" or self.dernier_type in self.PUBLIC):   # un seul « à côté » à la fois (numéro, liker, produit…)
            for cle, attr, sorte in (("rappel_ia_toutes_les_min", "dernier_rappel", "rappel"),
                                     ("regles_toutes_les_min", "dernier_regles", "comment_ca_marche"),
                                     ("numero_toutes_les_min", "dernier_numero", "numero"),
                                     ("produit_toutes_les_min", "dernier_produit", "produit"),
                                     ("engagement_toutes_les_min", "dernier_engagement", "engagement")):
                minutes = self.r.get(cle)
                if not minutes or maintenant - getattr(self, attr) <= minutes * 60:
                    continue
                setattr(self, attr, maintenant)
                if sorte != "produit":
                    return base | {"type": sorte}
                if self.produits:
                    self.produit_i += 1
                    return base | {"type": "produit", "produit": self.produits[(self.produit_i - 1) % len(self.produits)]["id"]}
            vide = self.r.get("silence_vide_min", 3) * 60
            if maintenant - self.derniere_activite > vide and maintenant - self.dernier_vide > vide:
                self.dernier_vide = maintenant
                return base | {"type": "silence_vide"}
            n = self.r.get("relance_tous_les_n_points", 4)
            if self.points_dits and self.points_dits % n == 0:
                self.points_dits += 1                                 # une relance pour faire réagir le public
                return base | {"type": "relance"}
        th = self.theme()
        nouveau = self.point_i == 0
        if self.point_i >= len(th["points"]):
            self.theme_i, self.point_i, nouveau = self.theme_i + 1, 0, True
            th = self.theme()
            base["theme"] = th["titre"]
        if nouveau:
            asyncio.get_event_loop().create_task(self.envoyer("scene", {"type": "theme", "theme": th["titre"]}))
        self.point_i += 1
        self.points_dits += 1
        reprise = not nouveau and self.dernier_type in self.INTERRUPTIONS
        return base | {"type": "sujet", "point": th["points"][self.point_i - 1], "nouveau": nouveau, "reprise": reprise}

    async def preparer(self, session):
        """Choisit la prochaine phrase et fabrique sa voix (pendant que la précédente se dit encore)."""
        s = self.choisir()
        if not s:
            return None
        self.dernier_type = s["type"]
        self.coupures = self.coupures + 1 if s["type"] in self.PUBLIC else 0
        if s["type"] == "impose":
            rep = {"dire": s["dire"], "produit": None, "geste": "neutre", "source": "régie"}
        else:
            rep = await self.cerveau.decider(session, s)
        if s["type"] == "question" and rep.get("inconnue"):            # elle ne sait pas : gardée pour la régie
            await self.garder(s["nom"], s["texte"], "question", "chat", remercier=False)
        if rep.get("produit"):
            self.dernier_montre = (rep["produit"], time.time())
            if s.get("nom"):
                self.produit_de[s["nom"]] = rep["produit"]
        return await self.enregistrer(s, rep)

    async def remplir_reserve(self):
        """Cinq phrases de liaison enregistrées d'avance, pour qu'il n'y ait jamais de blanc si Internet ralentit."""
        while len(self.reserve) < 5:
            try:
                m = await self.enregistrer({"type": "liaison"}, {"dire": self.cerveau.banque.tirer("en_attendant"), "produit": None, "geste": "sourire", "source": "prête"})
            except Exception:
                return
            if not m["audio"]:
                return
            self.reserve.append(m)

    async def enregistrer(self, s, rep):
        """La phrase choisie -> le message complet pour la scène : la voix, les lèvres, les mots."""
        a = self.c["avatar"]
        ident = uuid.uuid4().hex[:10]
        try:
            mots = await voix.en_direct_vivant(prononcer(rep["dire"], self.regles), AUDIO / f"{ident}.wav", a["debit"], a["hauteur"], a["voix"])
        except RuntimeError as e:
            self.journal(f"voix : {e}")
            mots = None
        bouche = None
        if mots:                                                          # le mouvement des lèvres, calculé en écoutant la voix
            try:
                bouche = await asyncio.to_thread(levres.piste, AUDIO / f"{ident}.wav", mots)
            except Exception as e:                                        # sans lui, la page se débrouille avec les heures des mots
                self.journal(f"lèvres : {e.__class__.__name__}")
        duree = (mots[-1][2] + 0.1) if mots else 0.38 * len(rep["dire"].split())
        extra = {}
        if s["type"] in ("question", "causerie"):
            extra["public"] = {"prenom": s.get("nom"), "texte": conversation_affichable(s["texte"])}
        elif s["type"] == "jeu":
            extra["jeu"] = s["jeu"] | {"duree": round(duree + self.r.get("jeu_duree_s", 30), 1)}
        elif s["type"] == "jeu_resultat":
            extra["resultat"] = s["resultat"]
        return extra | {"type": "parle", "id": ident, "audio": f"/audio/{ident}.wav" if mots else None, "texte": rep["dire"],
                "levres": bouche, "mots": mots_affiches(rep["dire"], mots, self.regles), "produit": self.produit_public(rep.get("produit")),
                "geste": rep.get("geste", "neutre"), "situation": s["type"], "source": rep.get("source"), "duree": duree,
                "numero": self.c["marque"].get("whatsapp", "")}

    async def jouer(self, msg):
        self.parle = True
        if msg.get("jeu"):
            self.jeux.ouvrir(msg["jeu"]["duree"])
        await self.envoyer("scene", msg)
        await self.envoyer("regie", msg | {"h": time.strftime("%H:%M:%S")})
        if self.clients["scene"]:
            ev = self.fini[msg["id"]] = asyncio.Event()
            try:
                await asyncio.wait_for(ev.wait(), timeout=msg["duree"] + 5)
            except asyncio.TimeoutError:
                pass
            self.fini.pop(msg["id"], None)
        else:
            await asyncio.sleep(msg["duree"])
        self.parle = False
        self.fin_parole = time.time()
        if msg["situation"] == "fin":                                 # « Terminer le direct » : il se tait après au revoir
            self.pause = True
            await self.envoyer("regie", self.etat())
            if self.eteindre:
                self.arreter()
        garder = {m["audio"].rsplit("/", 1)[-1] for m in self.reserve}
        for f in sorted((f for f in AUDIO.glob("*.*") if f.name not in garder), key=lambda f: f.stat().st_mtime)[:-40]:   # garde les 40 derniers sons
            f.unlink(missing_ok=True)

    async def boucle(self):
        """Il ne s'arrête jamais de parler : la phrase suivante se prépare pendant que la phrase en cours se dit."""
        A_SAUTER = {"sujet", "relance", "engagement", "numero", "rappel", "comment_ca_marche", "silence_vide"}
        async with ClientSession() as session:
            await self.cerveau.verifier_modele(session)
            self.journal(f"IA : {self.cerveau.modele}" if self.cerveau.ia_ok else f"IA coupée ({self.cerveau.derniere_erreur})")
            suivant = None
            remplit = asyncio.create_task(self.remplir_reserve())
            while True:
                if self.pause:
                    if suivant:
                        suivant.cancel()
                        suivant = None
                    if self.jeux.actuel:                              # en pause : le jeu en cours est annulé
                        self.jeux.actuel = None
                        await self.envoyer("scene", {"type": "jeu_annule"})
                    await asyncio.sleep(0.25)
                    continue
                if suivant is None:
                    suivant = asyncio.create_task(self.preparer(session))
                try:
                    msg = await suivant
                except Exception as e:                                # une erreur ne coupe jamais le direct
                    self.journal(f"erreur : {e.__class__.__name__} {str(e)[:100]}")
                    msg = None
                suivant = None
                if not msg or self.pause:
                    await asyncio.sleep(0.3)
                    continue
                if self.invalide and msg["situation"] in A_SAUTER:   # la régie a demandé autre chose : on le dit tout de suite
                    self.invalide = False
                    if msg["situation"] == "sujet" and self.point_i:  # ce point n'a pas été dit : il reviendra après
                        self.point_i -= 1
                    continue
                self.invalide = False
                lecture = asyncio.create_task(self.jouer(msg))
                if msg["duree"] > 9 and remplit.done():              # une longue phrase laisse le temps de refaire des réserves
                    remplit = asyncio.create_task(self.remplir_reserve())
                avance = self.r.get("preparer_avant_fin_s", 3.5)
                fait, _ = await asyncio.wait({lecture}, timeout=max(0.0, msg["duree"] - avance))
                if not fait and not self.pause:
                    suivant = asyncio.create_task(self.preparer(session))
                await lecture
                p = self.r.get("pause_entre_phrases_s", 0.3)
                await asyncio.sleep(random.uniform(0.6, 1.3) * p)            # jamais deux fois le même souffle
                if suivant and not suivant.done() and not self.pause and msg["situation"] != "fin":
                    await asyncio.wait({suivant}, timeout=0.15)
                    if not suivant.done() and self.reserve and time.time() - self.derniere_liaison > 9:
                        self.derniere_liaison = time.time()                 # la suite tarde : une phrase courte, déjà prête
                        await self.jouer(self.reserve.pop(0))
                        await asyncio.sleep(random.uniform(0.6, 1.3) * p)

    def arreter(self):
        print("Moun's s'éteint. À bientôt !", flush=True)
        asyncio.get_event_loop().call_later(0.5, os._exit, 0)

    # -------------------------------------------------------------- ordres de la régie
    async def ordre(self, d):
        o = d.get("ordre")
        if o == "pause":
            self.pause = bool(d.get("valeur"))
        elif o == "reponses_auto":
            self.reponses_auto = bool(d.get("valeur"))
        elif o == "dire" and d.get("texte", "").strip():
            self.impose.append(d["texte"].strip()[:400])
            self.invalide = True
        elif o == "theme":
            self.theme_i, self.point_i = int(d.get("valeur", 0)), 0
            self.invalide = True
            await self.envoyer("scene", {"type": "theme", "theme": self.theme()["titre"]})
        elif o == "jeu":                                              # lancer un quiz ou un vote tout de suite
            if not self.jeux.actuel:
                self.dernier_jeu, self.invalide = 0.0, True
        elif o == "produit":
            self.produit_demande = d.get("valeur")
            self.invalide = True
        elif o == "test":
            await self.recevoir({"type": d.get("sorte", "arrivee"), "nom": d.get("nom", ""), "texte": d.get("texte", ""), "plateforme": "régie"})
        elif o in ("ouverture", "fin", "pause_annonce", "relance", "rappel", "qui_je_suis", "comment_ca_marche", "numero", "engagement"):
            self.impose.append({"type": {"pause_annonce": "pause"}.get(o, o)})
            self.invalide = True
        elif o in ("repondre", "repondue"):
            g = next((x for x in self.gardees if x["id"] == d.get("id")), None)
            if not g:
                return
            texte = d.get("texte", "").strip()[:400]
            if o == "repondre" and texte:                             # ta réponse, dite par Moun's
                qui = f"{g['nom']}, " if g["nom"] else ""
                self.impose.append(f"{qui}voici la réponse de {self.q.get('pour', 'l’équipe')} : {texte}")
                self.invalide, g["repondue"] = True, True
            elif o == "repondue":
                g["repondue"] = not g["repondue"]
            await self.envoyer("regie", {"type": "gardee", "g": g})
            return
        elif o == "facebook":                                         # jeton collé dans la régie : gardé en mémoire seulement
            jeton, video = d.get("jeton", "").strip(), "".join(ch for ch in str(d.get("video", "")) if ch.isdigit())
            if self.tache_facebook:
                self.tache_facebook.cancel()
                self.tache_facebook = None
            if jeton:
                self.journal("Facebook : branchement…")
                self.tache_facebook = asyncio.create_task(sources.facebook(jeton, self.recevoir, self.journal, video))
            else:
                self.journal("Facebook : débranché")
        elif o == "eteindre":                                         # bouton « Éteindre Moun's » : au revoir, puis arrêt
            if self.pause or not self.ouvert:
                self.arreter()
            else:
                self.eteindre = True
                self.impose.append({"type": "fin"})
                self.invalide = True
                self.journal("Moun's dit au revoir puis s'éteint…")
                asyncio.get_event_loop().call_later(40, self.arreter)    # au cas où l'au revoir ne passe pas
        elif o == "musique":
            if "morceau" in d and (d["morceau"] == "" or d["morceau"] in self.morceaux()):
                self.musique["morceau"] = d["morceau"]
            if "volume" in d:
                self.musique["volume"] = max(0, min(100, int(d["volume"])))
            await self.envoyer("scene", {"type": "musique", "musique": self.musique})
        elif o == "qualite" and d.get("valeur") in ("auto", "belle", "legere"):
            self.qualite = d["valeur"]
            await self.envoyer("scene", {"type": "qualite", "qualite": self.qualite})
        elif o == "vider":
            self.arrivees.clear(); self.questions.clear(); self.mercis.clear()
        await self.envoyer("regie", self.etat())


# ------------------------------------------------------------------ serveur web
PAGE_CONNEXION = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Régie de Moun's</title>
<style>
:root{color-scheme:dark}body{margin:0;min-height:100vh;display:grid;place-items:center;background:#0d1117;color:#e6edf3;
font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}form{display:grid;gap:14px;width:min(340px,88vw);padding:28px;
border:1px solid #30363d;border-radius:14px;background:#161b22}h1{margin:0;font-size:20px}p{margin:0;color:#8b949e;font-size:14px}
input{font:inherit;padding:11px 12px;border-radius:9px;border:1px solid #30363d;background:#0d1117;color:inherit}
input:focus,button:focus{outline:2px solid #58a6ff;outline-offset:2px}button{font:inherit;font-weight:600;padding:11px;border:0;
border-radius:9px;background:#238636;color:#fff;cursor:pointer}.err{color:#ff7b72}</style></head><body>
<form method="post" action="/connexion"><h1>Régie de Moun's</h1><p>Entrez le mot de passe de la régie.</p>__ERREUR__
<input type="password" name="mot_de_passe" autocomplete="current-password" required autofocus aria-label="Mot de passe">
<button type="submit">Ouvrir la régie</button></form></body></html>"""


def application(live):
    app = web.Application()
    page = ICI / "page"
    css_polices = polices.css(*chartes.ABMCY_SITE.polices, "Chakra Petch:wght@500;600;700")

    # Sur le serveur, MOUNS_MOT_DE_PASSE protège la régie (sinon n'importe qui ferait parler Moun's) et la
    # scène ne s'ouvre qu'avec sa clé (?k=…). Sans cette variable (le PC), rien ne change.
    secret = os.environ.get("MOUNS_MOT_DE_PASSE", "")
    signe = lambda quoi: hmac.new(secret.encode(), quoi.encode(), hashlib.sha256).hexdigest()
    cle_scene = signe("scene")[:32] if secret else ""
    jeton_regie = signe("regie") if secret else ""
    echecs = {}

    def adresse_ip(request):
        return request.headers.get("CF-Connecting-IP") or request.remote or "?"

    def regie_ok(request):
        return not secret or hmac.compare_digest(request.cookies.get("mouns_regie", "").encode(), jeton_regie.encode())

    def scene_ok(request):
        return not secret or hmac.compare_digest(request.query.get("k", "").encode(), cle_scene.encode())

    def meme_origine(request):
        o = request.headers.get("Origin", "")
        return not secret or (o.split("://", 1)[-1] == request.host)

    def adresse_scene(request):
        sch = "https" if secret else request.scheme         # sur le serveur, Caddy fait le https devant
        return f"{sch}://{request.host}/scene" + (f"?k={cle_scene}" if secret else "")

    def page_connexion(erreur="", statut=200):
        bloc = f'<p class="err" role="alert">{erreur}</p>' if erreur else ""
        return web.Response(text=PAGE_CONNEXION.replace("__ERREUR__", bloc), content_type="text/html", status=statut,
                            headers={"Cache-Control": "no-store"})

    async def connexion(request):
        if not secret:
            raise web.HTTPFound("/")
        if request.method != "POST":
            return page_connexion()
        qui, maintenant = adresse_ip(request), time.time()
        essais = echecs[qui] = [t for t in echecs.get(qui, []) if maintenant - t < 900]
        if len(essais) >= 5:
            return page_connexion("Trop d'essais. Réessayez dans 15 minutes.", 429)
        form = await request.post()
        if hmac.compare_digest(str(form.get("mot_de_passe", "")).encode(), secret.encode()):
            echecs.pop(qui, None)
            r = web.HTTPFound("/")
            r.set_cookie("mouns_regie", jeton_regie, max_age=14 * 86400, httponly=True, secure=True, samesite="Lax", path="/")
            return r
        essais.append(maintenant)
        live.journal(f"Régie : mauvais mot de passe depuis {qui}")
        return page_connexion("Mot de passe incorrect.", 401)

    async def deconnexion(request):
        r = web.HTTPFound("/connexion")
        r.del_cookie("mouns_regie", path="/")
        return r

    async def regie(request):
        if not regie_ok(request):
            raise web.HTTPFound("/connexion")
        return web.FileResponse(page / "regie.html", headers={"Cache-Control": "no-store"})

    async def scene(request):
        if not scene_ok(request):
            raise web.HTTPNotFound()
        return web.FileResponse(page / "scene.html", headers={"Cache-Control": "no-store"})

    async def ws(request):
        role = request.query.get("role", "scene")
        if role not in ("scene", "regie"):
            raise web.HTTPForbidden()
        if (role == "regie" and not (regie_ok(request) and meme_origine(request))) or (role == "scene" and not scene_ok(request)):
            raise web.HTTPForbidden()
        w = web.WebSocketResponse(heartbeat=20)
        await w.prepare(request)
        live.clients[role].add(w)
        etat = live.etat()
        if role != "regie":
            etat.pop("gardees", None)                 # questions gardées (prénoms, numéros) : pour la régie seulement
        await w.send_json(etat)
        if role == "scene":
            ua = request.headers.get("User-Agent", "")
            live.mesures[w] = {"ou": "OBS" if "OBS/" in ua else "TikTok LIVE Studio" if "tiktok" in ua.lower() else "un navigateur", "ips": None, "legere": False}
        await live.envoyer("regie", live.affichages())
        if role == "regie":
            await w.send_json({"type": "journal", "h": time.strftime("%H:%M:%S"),
                               "texte": f"Adresse de la scène (LIVE Studio « Lien » ou OBS « Navigateur ») : {adresse_scene(request)}"})
        async for m in w:
            if m.type != WSMsgType.TEXT:
                continue
            d = json.loads(m.data)
            if d.get("type") == "fini" and d.get("id") in live.fini:
                live.fini[d["id"]].set()
            elif role == "scene" and d.get("type") == "mesure":
                live.mesures[w].update(ips=int(d.get("ips") or 0), legere=bool(d.get("legere")))
                await live.envoyer("regie", live.affichages())
            elif role == "regie" and d.get("type") == "ordre":
                await live.ordre(d)
        live.clients[role].discard(w)
        live.mesures.pop(w, None)
        await live.envoyer("regie", live.affichages())
        return w

    def fichier(f):
        async def servir(request):
            return web.FileResponse(f, headers={"Cache-Control": "no-store"})
        return servir

    async def css(request):
        return web.Response(text=css_polices, content_type="text/css")

    app.router.add_get("/", regie)
    app.router.add_get("/scene", scene)
    app.router.add_route("*", "/connexion", connexion)
    app.router.add_get("/deconnexion", deconnexion)
    async def sante(request):
        return web.Response(text="ok", headers={"Cache-Control": "no-store"})
    app.router.add_get("/sante", sante)
    app.router.add_get("/ws", ws)
    app.router.add_get("/polices.css", css)

    async def rien(request):
        return web.Response(status=204)
    app.router.add_get("/favicon.ico", rien)
    app.router.add_static("/audio", AUDIO)
    (ICI / "musique").mkdir(exist_ok=True)
    app.router.add_static("/musique", ICI / "musique")
    app.router.add_static("/logos", chemins.LOGOS)
    app.router.add_static("/images", ICI / "images")
    app.router.add_static("/page", page)
    return app


def _silence_windows(loop, ctx):
    if isinstance(ctx.get("exception"), (ConnectionResetError, ConnectionAbortedError)):
        return                                  # un navigateur fermé : rien de grave
    loop.default_exception_handler(ctx)


async def principal(a):
    asyncio.get_running_loop().set_exception_handler(_silence_windows)
    c = json.loads((ICI / "config.json").read_text(encoding="utf-8"))
    AUDIO.mkdir(parents=True, exist_ok=True)
    produits = json.loads((ICI / c["produits_fichier"]).read_text(encoding="utf-8"))
    produits += await produits_abmcy_core(c, lambda t: print(t, flush=True))
    perimes = [p["nom"] for p in produits if not offre_valable(p)]
    produits = [p for p in produits if offre_valable(p)]
    if perimes:
        print("Offres terminées, plus présentées : " + ", ".join(perimes), flush=True)
    for p in produits:
        if p.get("lien"):
            p["_qr"] = qr_svg(p["lien"])
    live = Live(c, produits)
    if a.sans_ia:
        live.cerveau.ia_ok, live.cerveau.derniere_erreur = False, "coupée à la main (--sans-ia)"

    runner = web.AppRunner(application(live))
    await runner.setup()
    c["port"] = int(os.environ.get("MOUNS_PORT", c["port"]))
    await web.TCPSite(runner, None, c["port"]).start()             # IPv4 et IPv6 : OBS cherche « localhost » en IPv6
    print(f"Régie : http://localhost:{c['port']}/   Scène (OBS) : http://localhost:{c['port']}/scene", flush=True)

    taches = [live.boucle()]
    if a.simulation and not a.sans_simulation:
        taches.append(sources.simulation(live.recevoir, a.rythme))
        live.journal("Simulation : faux public activé")
    if a.tiktok or a.youtube:                                         # TikTok / YouTube : il attend ton clic pour dire bonjour
        live.pause = True
        print("Moun's attend : quand ton direct est lancé, clique sur « Reprendre » dans la régie.", flush=True)
        live.journal("Moun's attend : quand ton direct est lancé, clique sur « Reprendre ».")
    if os.environ.get("FACEBOOK_PAGE_TOKEN"):
        live.tache_facebook = asyncio.create_task(sources.facebook(os.environ["FACEBOOK_PAGE_TOKEN"], live.recevoir, live.journal))
    if a.tiktok:
        taches.append(sources.tiktok(a.tiktok, live.recevoir, live.journal))
    if a.youtube:
        taches.append(sources.youtube(a.youtube, c["sources"]["youtube_cle_env"], live.recevoir, live.journal))
    await asyncio.gather(*taches)


def main():
    c = json.loads((ICI / "config.json").read_text(encoding="utf-8"))
    p = argparse.ArgumentParser(description="Avatar IA en direct")
    p.add_argument("--tiktok", default=c["sources"].get("tiktok_pseudo"), help="pseudo TikTok dont on lit le direct")
    p.add_argument("--youtube", default=c["sources"].get("youtube_video_id"), help="identifiant de la vidéo du direct YouTube")
    p.add_argument("--sans-simulation", action="store_true", help="pas de faux public")
    p.add_argument("--sans-ia", action="store_true", help="phrases toutes prêtes seulement")
    p.add_argument("--rythme", type=float, default=1.0, help="vitesse du faux public (2 = deux fois plus de monde)")
    a = p.parse_args()
    a.simulation = c["sources"].get("simulation", True) and not (a.tiktok or a.youtube)
    try:
        asyncio.run(principal(a))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
