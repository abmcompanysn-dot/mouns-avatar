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
