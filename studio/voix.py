"""Voix off Rémy (Microsoft, fr-FR-RemyMultilingualNeural), avec l'heure exacte de chaque mot.

C'est la voix voulue par l'utilisateur pour ses vidéos (DIARRA, ABMCY, Émotion+). Le texte est envoyé
au service de synthèse de Microsoft (edge-tts) : il faut Internet.

    from studio import voix
    PHRASES = [  # ce qu'il dit, débit, hauteur, silence après (s)
        ("Est-ce que tu connais A B M C Y ?", "+10%", "+4Hz", .34),
        ("Non ? Attends… regarde ça.", "+10%", "+2Hz", .42),
    ]
    SOUS_TITRES = {0: "Est-ce que tu connais ABMCY ?"}   # quand l'écrit diffère du dit
    voix.remy(PHRASES, SOUS_TITRES)            # tout, ou voix.remy(PHRASES, SOUS_TITRES, qui=[3, 7])

Sorties (dans le dossier courant, comme les projets Remotion) : essais/remy/NN.mp3 et NN.wav,
outils/prises.json (fichier, durée, mots) et outils/textes.json (dit, texte affiché, débit, silence).
"""
import asyncio
import json
import subprocess
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from .chemins import FFMPEG

REMY = "fr-FR-RemyMultilingualNeural"
SR = 44100


async def _synthese(dit, mp3, debit, hauteur, voix, essais=6):
    import edge_tts
    for _ in range(essais):
        try:
            mots, c = [], edge_tts.Communicate(dit, voix, rate=debit, pitch=hauteur, boundary="WordBoundary")
            with open(mp3, "wb") as f:
                async for x in c.stream():
                    if x["type"] == "audio":
                        f.write(x["data"])
                    elif x["type"] == "WordBoundary":
                        mots.append([x["text"], x["offset"] / 1e7, (x["offset"] + x["duration"]) / 1e7])
            if mots:
                return mots
        except Exception as e:
            print("  nouvel essai :", str(e)[:70], flush=True)
        await asyncio.sleep(3)
    raise SystemExit(f"service de voix injoignable : {dit[:40]}")


async def en_direct(dit, mp3, debit="+10%", hauteur="+0Hz", voix=REMY):
    """Pour un direct (live) : écrit le mp3 tout de suite, sans retouche, et rend les mots [[mot, début, fin], …].

    Lève RuntimeError si le service de voix ne répond pas (un direct ne doit pas s'arrêter pour ça)."""
    Path(mp3).parent.mkdir(parents=True, exist_ok=True)
    try:
        return await _synthese(dit, mp3, debit, hauteur, voix, essais=2)
    except SystemExit as e:
        raise RuntimeError(str(e)) from None


def _intonation(phrase, i, debit, hauteur):
    """Débit et hauteur d'une phrase : une personne ne dit jamais deux phrases de suite sur le même ton. Écarts légers, toujours les mêmes pour un même texte."""
    import random
    import re
    h = random.Random(phrase)
    d, p = int(debit.strip("%")) + h.randint(-2, 2), int(hauteur.replace("Hz", "")) + h.randint(-2, 2)
    if phrase.rstrip().endswith("?"):
        p += 4
    elif phrase.rstrip().endswith("!"):
        d, p = d + 3, p + 5
    if re.search(r"\d|mille|cents?\b|francs|numéro|WhatsApp", phrase):
        d -= 6                                                    # un prix, un numéro : on ralentit pour être compris
    if len(phrase.split()) <= 3:
        d -= 3
    return f"{d:+d}%", f"{p:+d}Hz"


async def en_direct_vivant(dit, wav, debit="+6%", hauteur="+0Hz", voix=REMY):
    """Comme en_direct, en plus humain : chaque phrase a son intonation, une vraie petite pause les sépare, et l'enregistrement
    commence et finit au ras de la voix (le service laisse presque une seconde de blanc à la fin). Écrit un .wav, rend les mots."""
    import random
    import re
    import miniaudio
    sr = 24000
    morceaux = [m.strip() for m in re.split(r"(?<=[.!?…])\s+(?=[A-ZÀÂÉÈÊÎÔÇ«])", dit.strip()) if m.strip()]
    phrases = []
    for m in morceaux:                                            # « Oui ! » seul, c'est haché : on le garde avec la suite
        if phrases and (len(phrases[-1].split()) < 3 or len(m.split()) < 3):
            phrases[-1] += " " + m
        else:
            phrases.append(m)
    wav = Path(wav)
    wav.parent.mkdir(parents=True, exist_ok=True)
    tmp = [wav.with_name(f"{wav.stem}-{i}.part") for i in range(len(phrases))]
    try:
        prises = await asyncio.gather(*(_synthese(p, t, *_intonation(p, i, debit, hauteur), voix, essais=2) for i, (p, t) in enumerate(zip(phrases, tmp))))
        def monter():
            h, sortie, mots, t0 = random.Random(dit), [], [], 0.0
            for i, (t, ms) in enumerate(zip(tmp, prises)):
                d = miniaudio.decode(t.read_bytes(), output_format=miniaudio.SampleFormat.FLOAT32, nchannels=1, sample_rate=sr)
                x = np.frombuffer(d.samples, np.float32)
                fort = np.where(np.abs(x) > .006)[0]
                a, b = max(0, fort[0] - 700), min(len(x), fort[-1] + 2400)
                y = x[a:b].copy()
                y[:200] *= np.linspace(0, 1, 200); y[-1200:] *= np.linspace(1, 0, 1200)
                mots += [[m, round(max(0, u - a / sr) + t0, 3), round(max(.02, min(v, b / sr) - a / sr) + t0, 3)] for m, u, v in ms]
                sortie.append(y)
                if i < len(phrases) - 1:
                    pause = np.zeros(int(sr * (h.uniform(.16, .30) + (.10 if phrases[i].endswith(("?", "…")) else 0))), np.float32)
                    sortie.append(pause); t0 += len(pause) / sr
                t0 += len(y) / sr
            y = np.concatenate(sortie)
            wavfile.write(wav, sr, (np.clip(y, -1, 1) * 32767).astype(np.int16))
            return mots
        return await asyncio.to_thread(monter)
    except SystemExit as e:
        raise RuntimeError(str(e)) from None
    finally:
        for t in tmp:
            t.unlink(missing_ok=True)


def phrase(dit, base, debit="+10%", hauteur="+0Hz", voix=REMY, sr=SR):
    """Une phrase -> base.mp3 (brut) et base.wav (silences du début et de la fin retirés).

    Rend dict(fichier, duree, mots=[[mot, début, fin], …]) avec des heures relatives au .wav.
    """
    base = Path(base)
    base.parent.mkdir(parents=True, exist_ok=True)
    mp3, wav = base.with_suffix(".mp3"), base.with_suffix(".wav")
    mots = asyncio.run(_synthese(dit, mp3, debit, hauteur, voix))
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", str(mp3), "-f", "f32le", "-ac", "1", "-ar", str(sr), "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32)
    fort = np.where(np.abs(x) > .006)[0]
    a = max(0, min(fort[0] - 900, int(mots[0][1] * sr)))
    b = min(len(x), fort[-1] + 3500)
    y = x[a:b].copy()
    wavfile.write(wav, sr, (np.clip(y, -1, 1) * 32767).astype(np.int16))
    return dict(fichier=wav.as_posix(), duree=len(y) / sr,
                mots=[[m, round(max(0, d - a / sr), 3), round(f - a / sr, 3)] for m, d, f in mots])


def remy(phrases, sous_titres=None, qui=None, dossier="essais/remy", prises="outils/prises.json",
         textes="outils/textes.json", voix=REMY):
    """Toutes les phrases (ou seulement les numéros de qui), puis prises.json et textes.json."""
    sous_titres = sous_titres or {}
    qui = list(qui) if qui else range(len(phrases))
    P = json.load(open(prises, encoding="utf-8")) if Path(prises).exists() and qui != range(len(phrases)) else [None] * len(phrases)
    P += [None] * (len(phrases) - len(P))
    for i in qui:
        dit, debit, hauteur, _ = phrases[i]
        P[i] = phrase(dit, f"{dossier}/{i:02d}", debit, hauteur, voix)
        print(i, round(P[i]["duree"], 2), " ".join(m[0] for m in P[i]["mots"]), flush=True)
    Path(prises).parent.mkdir(parents=True, exist_ok=True)
    json.dump(P, open(prises, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump([dict(dire=l[0], texte=sous_titres.get(i, l[0]).replace("'", "’"), vitesse=l[1], apres=l[3])
               for i, l in enumerate(phrases)], open(textes, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return P
