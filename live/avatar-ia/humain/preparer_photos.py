"""Étape 1 : prépare vos quatre photos (même personne, même cadrage) avant construire_humain.py.

source/ferme, a, o, e (.png ou .jpg) -> mises en 1080 x 1920, points du visage (reperes.npz), détourage (masque.png).
Usage : python preparer_photos.py
"""
import sys
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

ICI = Path(__file__).resolve().parent
S, MODELE = ICI / "source", ICI / ".modeles/face_landmarker.task"
URL = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"


def photo(nom):
    f = next((S / f"{nom}{x}" for x in (".png", ".jpg", ".jpeg", ".webp") if (S / f"{nom}{x}").exists()), None)
    if f is None:
        sys.exit(f"Il manque la photo « {nom} » dans {S}")
    im = ImageOps.exif_transpose(Image.open(f)).convert("RGB")
    if im.size != (1080, 1920) or f.suffix != ".png":
        im = ImageOps.fit(im, (1080, 1920), Image.LANCZOS)
        im.save(S / f"{nom}.png")
    return im


def main():
    import mediapipe as mp
    from mediapipe.tasks import python as base
    from mediapipe.tasks.python import vision
    from rembg import new_session, remove
    images = {n: photo(n) for n in ("ferme", "a", "o", "e")}
    if not MODELE.exists():
        MODELE.parent.mkdir(exist_ok=True)
        print("Téléchargement du modèle de visage…")
        urllib.request.urlretrieve(URL, MODELE)
    d = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
        base_options=base.BaseOptions(model_asset_buffer=MODELE.read_bytes()), num_faces=1))
    points = {}
    for n, im in images.items():
        visages = d.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.array(im))).face_landmarks
        if not visages:
            sys.exit(f"Aucun visage trouvé sur la photo « {n} » : prenez-la de face, bien éclairée.")
        points[n] = np.array([[p.x * im.width, p.y * im.height] for p in visages[0]])
    fixe = [33, 263, 168, 6, 197]                       # yeux et nez : ils ne doivent presque pas bouger d'une photo à l'autre
    for n in "aoe":
        ecart = np.abs(points[n][fixe] - points["ferme"][fixe]).mean()
        print(f"photo {n} : décalage {ecart:.0f} px", "(bon)" if ecart < 25 else "(TROP GRAND : refaites-la avec le même cadrage)")
    np.savez(S / "reperes.npz", **points)
    remove(images["ferme"], session=new_session("isnet-general-use"), only_mask=True).save(S / "masque.png")
    print("Prêt. Lancez maintenant : construire_humain.py")


if __name__ == "__main__":
    main()
