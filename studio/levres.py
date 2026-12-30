"""Les lèvres : écoute la voix, retrouve chaque son du texte et l'heure exacte où il est dit, puis dessine le mouvement de la bouche.

    from studio import levres
    piste = levres.piste("voix.mp3", [["Bonjour", 0.10, 0.62], …])    # les mots DITS et leurs heures
    -> {"ips": 50, "v": [a, o, e, a, o, e, …]}                         # 0 à 100, une ligne de 3 valeurs toutes les 20 ms

1. sons() : le mot écrit devient une suite de sons du français (« beaucoup » -> B O K OU).
2. aligner() : dans chaque mot, on cherche où tombe chaque son en écoutant l'enregistrement (silence de la bouche fermée
   pour M B P, souffle aigu pour S CH F, timbre pour les voyelles), avec l'algorithme de Viterbi.
3. piste() : une bouche réelle prépare le son d'après. Chaque son tire la bouche vers sa forme avec plus ou moins de force ;
   M, B et P la ferment toujours complètement.
a, o, e = part de chaque photo (A, OU, É) ; tout à zéro = bouche fermée. Aucun service en ligne, environ 20 ms par phrase.
"""
import re
import subprocess
import unicodedata

import numpy as np

SR, PAS = 16000, 160                     # 16 kHz, une mesure toutes les 10 ms
#        forme (a, o, e)     force  durée mini (en mesures)
SONS = {
    "A":  ((.92, .00, .08), 1.0, 5), "AN": ((.72, .22, .00), 1.0, 6), "È":  ((.42, .00, .48), 1.0, 5), "É": ((.12, .00, .74), 1.0, 5),
    "I":  ((.00, .00, .78), 1.0, 5), "IN": ((.50, .00, .42), 1.0, 6), "O":  ((.34, .56, .00), 1.0, 5), "ON": ((.12, .78, .00), 1.0, 6),
    "OU": ((.00, .92, .00), 1.0, 5), "U":  ((.00, .88, .00), 1.0, 5), "EU": ((.16, .50, .00), .9, 4),  "E":  ((.16, .24, .06), .5, 2),
    "P":  ((.00, .00, .00), 3.0, 4), "M":  ((.00, .00, .00), 3.0, 4), "F":  ((.00, .06, .20), 1.6, 5), "S":  ((.03, .00, .46), .9, 5),
    "CH": ((.04, .56, .12), 1.2, 5), "T":  ((.08, .00, .30), .45, 3), "L":  ((.18, .00, .24), .4, 3),  "K":  ((.20, .02, .14), .3, 3),
    "R":  ((.22, .04, .12), .3, 3),  "Y":  ((.00, .00, .60), .5, 3),  "W":  ((.00, .84, .00), 1.0, 3),
}
VOYELLES = {"A", "AN", "È", "É", "I", "IN", "O", "ON", "OU", "U", "EU", "E"}

EXCEPTIONS = {  # les mots courants qui ne se lisent pas comme ils s'écrivent
    "et": "É", "est": "È", "es": "È", "les": "L É", "des": "T É", "mes": "M É", "tes": "T É", "ses": "S É", "ces": "S É", "monsieur": "M E S Y EU",
    "messieurs": "M É S Y EU", "femme": "F A M", "femmes": "F A M", "eu": "U", "un": "IN", "ou": "OU", "où": "OU", "y": "I", "a": "A", "à": "A", "as": "A",
    "six": "S I S", "dix": "T I S", "huit": "W I T", "sept": "S È T", "cent": "S AN", "vingt": "F IN", "mille": "M I L", "ville": "F I L", "villes": "F I L",
    "tranquille": "T R AN K I L", "plus": "P L U", "tous": "T OU", "tout": "T OU", "bus": "P U S", "ok": "O K È", "live": "L A Y F", "lives": "L A Y F",
    "web": "W È P", "site": "S I T", "sites": "S I T", "whatsapp": "W A T S A P", "facebook": "F È S P OU K", "tiktok": "T I K T O K", "youtube": "Y OU T U P",
    "code": "K O T", "quiz": "K W I S", "chat": "T CH A T", "mouns": "M OU T S", "moun's": "M OU T S", "mahou": "M A OU", "mahu": "M A OU", "awa": "A W A",
    "ils": "I L", "elles": "È L", "elle": "È L", "qui": "K I", "que": "K E", "quoi": "K W A", "c'est": "S È", "d'accord": "T A K O R", "hier": "Y È R", "mer": "M È R",
    "cher": "CH È R", "hiver": "I F È R", "fils": "F I S", "second": "S E K ON", "aujourd'hui": "O CH OU R T W I", "pays": "P É I", "wax": "W A K S", "wolof": "W O L O F"}
LETTRES = dict(a="A", b="P É", c="S É", d="T É", e="E", f="È F", g="CH É", h="A CH", i="I", j="CH I", k="K A", l="È L", m="È M", n="È T", o="O", p="P É", q="K U",
               r="È R", s="È S", t="T É", u="U", v="F É", w="T OU P L E F É", x="I K S", y="I K R È K", z="S È T")

V = "aàâeéèêëiîïoôöuùûüyœæ"
REGLES = [(re.compile(m), s) for m, s in (  # la première qui convient gagne ; (?=) regarde la suite, (?<=) ce qui précède
    (r"eaux?|aux?(?![mn])", "O"), (r"œu|oeu", "EU"), (r"œ", "É"), (r"oin", "W IN"), (r"oi[sxt]?$|oi|oî", "W A"), (r"oy(?=[" + V + "])", "W A Y"),
    (r"ouill?(?=[" + V + "])", "OU Y"), (r"ou(?=[aeiéèê])", "W"), (r"où|oû|ou", "OU"),
    (r"eill?(?:e|es|ent)?$|eill", "È Y"), (r"aill?(?:e|es|ent)?$|aill", "A Y"), (r"euill?e?s?$|euill|ueill?e?s?$|ueill", "EU Y"),
    (r"(?<=[^aeou])ill(?=[" + V + "])", "I Y"),
    (r"tion", "S Y ON"), (r"ien(?![" + V + "nm])", "Y IN"),
    (r"(?:ain|aim|ein|eim|în|yn|ym|in|im)(?![" + V + "nmh])", "IN"), (r"(?:an|am|en|em|ân)(?![" + V + "nmh])", "AN"), (r"(?:on|om)(?![" + V + "nmh])", "ON"),
    (r"(?:un|um)(?![" + V + "nmh])", "IN"),
    (r"(?:ent)$", "E"), (r"(?<=.)(?:er|ez)$", "É"), (r"(?<=.)et$", "È"), (r"ais?$|ait$|aient$|ai|aî|ei", "È"), (r"ay(?=[" + V + "])", "È Y"), (r"ey$|ay$", "È"), (r"eû|eu", "EU"),
    (r"é", "É"), (r"[èêë]", "È"), (r"e(?=(?:ll|tt|ss|rr|nn|mm|cc|ff|pp|x))", "È"), (r"e(?=[rlcfstpbdgkmn][bcdfgjklmnpqstvz])", "È"), (r"e(?=[rlcf]$)", "È"),
    (r"(?<=.)e(?:s|nt)?$", ""), (r"e", "E"),
    (r"i(?=[" + V + "])", "Y"), (r"y(?=[" + V + "])", "Y"), (r"[iîïy]", "I"), (r"[aàâæ]", "A"), (r"[oôö]", "O"), (r"u(?=i)", "W"), (r"[uùûü]", "U"),
    (r"ch|sch|sh", "CH"), (r"ph", "F"), (r"gn", "L Y"), (r"qu|q", "K"), (r"gu(?=[eiéèêy])", "K"), (r"ge(?=[aou])", "CH"), (r"g(?=[eiéèêy])", "CH"), (r"j", "CH"), (r"g+", "K"),
    (r"cc(?=[eiéè])", "K S"), (r"sc(?=[eiéèy])", "S"), (r"c(?=[eiéèêy])|ç", "S"), (r"c+", "K"), (r"k+", "K"), (r"x$", ""), (r"x", "K S"), (r"th", "T"), (r"h", ""),
    (r"[sz]+$|[tdp]+s?$", ""), (r"ss|s|z", "S"), (r"[td]+", "T"), (r"m+", "M"), (r"[pb]+", "P"), (r"[fv]+", "F"), (r"w", "W"), (r"l+", "L"), (r"n+", "T"), (r"r+", "R"))]

_U = "zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize".split()
_D = {20: "vingt", 30: "trente", 40: "quarante", 50: "cinquante", 60: "soixante"}


def nombre(n):
    """25000 -> « vingt cinq mille »."""
    if n < 17: return _U[n]
    if n < 20: return "dix " + _U[n - 10]
    if n < 70:
        d, u = n // 10 * 10, n % 10
        return _D[d] + (" et un" if u == 1 else " " + _U[u] if u else "")
    if n < 80: return "soixante " + ("et onze" if n == 71 else nombre(n - 60))
    if n < 100: return "quatre vingt" + (" " + nombre(n - 80) if n > 80 else "")
    if n < 1000: return ("" if n < 200 else _U[n // 100] + " ") + "cent" + (" " + nombre(n % 100) if n % 100 else "")
    if n < 10 ** 6: return ("" if n < 2000 else nombre(n // 1000) + " ") + "mille" + (" " + nombre(n % 1000) if n % 1000 else "")
    return nombre(n // 10 ** 6) + " million" + (" " + nombre(n % 10 ** 6) if n % 10 ** 6 else "")


def sons(texte):
    """Les sons d'un mot (ou de plusieurs) : « Bienvenue » -> ['P', 'Y', 'IN', 'F', 'E', 'T', 'U']."""
    t = unicodedata.normalize("NFC", texte).lower().replace("’", "'")
    t = re.sub(r"(?<=\d)[\s\u00a0\u202f](?=\d{3}\b)", "", t)
    t = re.sub(r"\d{1,9}", lambda m: " " + nombre(int(m[0])) + " ", t)
    out = []
    for mot in re.findall(r"[a-zàâäçéèêëîïôöùûüÿœæ']+", t):
        mot = mot.strip("'")
        if not mot:
            continue
        if mot in EXCEPTIONS:
            out += EXCEPTIONS[mot].split(); continue
        brut = texte.strip(" .,!?:;«»")
        if (len(mot) == 1 and mot not in "ayà") or (brut.isupper() and 1 < len(brut) <= 5 and not re.search("[aeiouy]", mot)):
            out += " ".join(LETTRES.get(c, "") for c in mot).split(); continue
        if "'" in mot:                                    # l'eau, j'anime, qu'elle
            a, b = mot.split("'", 1)
            out += {"qu": ["K"], "j": ["CH"], "c": ["S"], "s": ["S"], "l": ["L"], "d": ["T"], "n": ["T"], "m": ["M"], "t": ["T"]}.get(a) or sons(a)
            out += sons(b); continue
        i, avant = 0, len(out)
        while i < len(mot):
            for r, s in REGLES:
                m = r.match(mot, i)
                if m and m.end() > i:
                    out += s.split(); i = m.end(); break
            else:
                i += 1
        if len(out) == avant:
            out.append("E")
    return out


def decoder(chemin):
    """Un mp3 ou un wav -> le son en 16 kHz, une seule voie."""
    try:
        import miniaudio
        d = miniaudio.decode_file(str(chemin), output_format=miniaudio.SampleFormat.FLOAT32, nchannels=1, sample_rate=SR)
        return np.frombuffer(d.samples, np.float32).copy()
    except ImportError:
        brut = subprocess.run(["ffmpeg", "-v", "error", "-i", str(chemin), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
        return np.frombuffer(brut, np.float32).copy()


def ecouter(x):
    """Toutes les 10 ms : volume (0 à 1) et part de chaque bande de fréquences."""
    n = len(x) // PAS + 1
    y = np.pad(np.append(x[:1], x[1:] - .9 * x[:-1]), (200, 600))
    T = y[np.arange(400)[None] + PAS * np.arange(n)[:, None]] * np.hanning(400)
    S = np.abs(np.fft.rfft(T, 512)) ** 2
    f = np.fft.rfftfreq(512, 1 / SR)
    B = np.stack([S[:, (f >= a) & (f < b)].sum(1) for a, b in ((80, 450), (450, 900), (900, 1500), (1500, 2700), (2700, 4200), (4200, 8000))], 1) + 1e-9
    db = 10 * np.log10(B.sum(1))
    haut = np.percentile(db, 95)
    return np.clip((db - haut + 42) / 42, 0, 1), B / B.sum(1, keepdims=True)


def _couts(vol, B):
    """Combien chaque mesure ressemble mal à chaque son (0 = parfait)."""
    aigu, grave, ouvert, medium, devant = B[:, 4] + B[:, 5], B[:, 0], B[:, 1] + B[:, 2], B[:, 2] + B[:, 1] * .5, B[:, 3] + B[:, 4]
    voise = 1 - aigu
    c = {"P": 1.7 * vol, "M": .9 * np.abs(vol - .62) + 1.1 * (1 - grave) * .8, "S": 1.5 * (1 - aigu), "CH": 1.2 * (1 - (devant + B[:, 5])), "F": .8 * (1 - aigu) + .7 * np.abs(vol - .45)}
    base = .9 * (1 - vol) + .7 * aigu * (1 - B[:, 3]) - .08
    c["A"] = c["AN"] = base + .9 * (1 - ouvert); c["O"] = c["ON"] = base + .7 * (1 - (grave + B[:, 1])); c["È"] = c["IN"] = base + .6 * (1 - (ouvert + devant))
    c["É"] = base + .7 * (1 - (grave + devant)); c["I"] = c["Y"] = base + .7 * (1 - (grave + devant)) + .4 * B[:, 1]; c["OU"] = c["W"] = base + .8 * (1 - (grave + B[:, 1])) + .5 * devant
    c["U"] = base + .6 * (1 - (grave + B[:, 3])); c["EU"] = c["E"] = base + .5 * (1 - (grave + ouvert)); c["T"] = .8 * vol + .4; c["K"] = .8 * vol + .4
    c["L"] = .5 * np.abs(vol - .7) + .5 * (1 - voise) + .38; c["R"] = .5 * np.abs(vol - .6) + .45
    return c


def aligner(x, mots):
    """[(son, début, fin, volume)] sur tout l'enregistrement, dans l'ordre."""
    vol, B = ecouter(x)
    C, out = _couts(vol, B), []
    for i, (mot, d, f, *_) in enumerate(mots):
        L = sons(mot)
        a = int(d * 100); b = max(int(round(f * 100)), a + 2)
        if i + 1 < len(mots): b = min(b, max(int(mots[i + 1][1] * 100), a + 2))
        b = min(b, len(vol)); n, k = b - a, len(L)
        if not L or n < 2:
            continue
        mini = [SONS[s][2] for s in L]
        if sum(mini) > n:                                 # mot dit très vite : tout se resserre
            q = n / sum(mini); mini = [max(1, int(m * q)) for m in mini]
        if k > n:
            L, mini, k = L[:n], [1] * n, n
        cum = np.vstack([np.zeros(k), np.cumsum(np.stack([C[s][a:b] for s in L], 1), 0)])
        cible = np.array([(1.6 if s in VOYELLES and s != "E" else .7 if s not in ("E", "L", "R", "T", "K", "Y", "W") else .55) for s in L]); cible = cible / cible.sum() * n
        D = np.full((k + 1, n + 1), np.inf); D[0, 0] = 0; P = np.zeros((k + 1, n + 1), int)
        for j in range(1, k + 1):
            for t in range(sum(mini[:j]), n - sum(mini[j:]) + 1):
                u = np.arange(0, t - mini[j - 1] + 1)     # le son j va de u à t
                c = D[j - 1, u] + cum[t, j - 1] - cum[u, j - 1] + .035 * (t - u - cible[j - 1]) ** 2 / cible[j - 1]
                m = int(np.argmin(c)); D[j, t], P[j, t] = c[m], u[m]
        t, morceaux = n, []
        if not np.isfinite(D[k, n]):
            bornes = np.linspace(0, n, k + 1).astype(int)
            morceaux = list(zip(L, bornes[:-1], bornes[1:]))
        else:
            for j in range(k, 0, -1):
                morceaux.append((L[j - 1], P[j, t], t)); t = P[j, t]
            morceaux.reverse()
        out += [(s, (a + u) / 100, (a + w) / 100, float(vol[a + u:a + max(w, u + 1)].max())) for s, u, w in morceaux]
    return out


def mouvement(S, duree, ips=50, avance=.035):
    """La bouche tous les 1/ips s. avance : les lèvres se placent un peu avant le son, comme chez une vraie personne."""
    t = np.arange(int(duree * ips) + 1) / ips + avance
    num, den = np.zeros((len(t), 3)), np.full(len(t), .02)
    ferme = np.zeros(len(t))
    # silences : la bouche se referme
    bords = [(0., S[0][1])] + [(p[2], q[1]) for p, q in zip(S, S[1:]) if q[1] - p[2] > .13] + [(S[-1][2], duree + 1)] if S else [(0., duree + 1)]
    for a, b in bords:
        den += 1.3 / (1 + np.exp(-(t - a - .06) / .022)) / (1 + np.exp((t - b + .03) / .022))
    for i, (s, a, b, v) in enumerate(S):
        forme, force, _ = SONS[s]
        c, l = (a + b) / 2, max(b - a, .03) / 2
        g = force * np.exp(-np.maximum(np.abs(t - c) - l * .45, 0) / (.036 if s in VOYELLES else .026))
        ampleur = 1. if s not in VOYELLES else .62 + .48 * v    # une voyelle dite fort ouvre plus grand
        if s in VOYELLES and b - a < .06: ampleur *= .82          # pas le temps d'ouvrir en grand
        num += g[:, None] * np.array(forme) * ampleur; den += g
        if s in "PM":
            ferme = np.maximum(ferme, np.clip(1.35 - np.abs(t - c) / max(l, .022), 0, 1))
    y = num / den[:, None]
    k = np.exp(-.5 * (np.arange(-3, 4) / 1.0) ** 2); k /= k.sum()
    y = np.stack([np.convolve(np.pad(y[:, j], 3, "edge"), k, "valid") for j in range(3)], 1)
    y *= (1 - ferme)[:, None]
    return np.clip(y, 0, 1)


def piste(chemin, mots, ips=50):
    """Le mouvement complet de la bouche pour un enregistrement, prêt à envoyer à la page."""
    x = decoder(chemin)
    y = mouvement(aligner(x, mots), len(x) / SR, ips)
    return {"ips": ips, "v": np.rint(y * 100).astype(int).ravel().tolist()}
