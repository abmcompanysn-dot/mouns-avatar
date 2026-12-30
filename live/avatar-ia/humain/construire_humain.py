"""Fabrique la présentatrice réaliste (visage inventé par IA, n'appartient à personne) pour page/humain.js.

source/ferme.png, a.png, o.png, e.png : la même personne, bouche fermée puis « A », « OU », « É ».
source/reperes.npz : les points du visage de chaque photo (MediaPipe). source/masque.png : le détourage (rembg).
Sortie : page/humain/personne.webp (détourée), a|o|e.jpg (visages alignés), maillage.json.
"""
import json
from pathlib import Path
import cv2, numpy as np
from scipy.spatial import Delaunay

ICI = Path(__file__).resolve().parent
S, OUT = ICI / "source", ICI.parent / "page/humain"
OUT.mkdir(parents=True, exist_ok=True)
R = np.load(S / "reperes.npz")
base = cv2.imread(str(S / "ferme.png"))
STABLES = [33, 133, 263, 362, 159, 386, 145, 374, 168, 6, 197, 195, 127, 356, 93, 323]
OVALE = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
# paupières : (haut, bas) de chaque œil, du coin extérieur au coin intérieur
YEUX = [[(246, 7), (161, 163), (160, 144), (159, 145), (158, 153), (157, 154), (173, 155)],
        [(466, 249), (388, 390), (387, 373), (386, 374), (385, 380), (384, 381), (398, 382)]]

pts, imgs = {"ferme": R["ferme"][:468]}, {}
for n in "aoe":
    M, _ = cv2.estimateAffinePartial2D(R[n][STABLES].astype(np.float32), R["ferme"][STABLES].astype(np.float32), method=cv2.LMEDS)
    pts[n] = (R[n][:468] @ M[:, :2].T) + M[:, 2]
    imgs[n] = cv2.warpAffine(cv2.imread(str(S / f"{n}.png")), M, (1080, 1920), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)

# le haut du visage reste celui de la photo de base : seuls la bouche, les joues et le menton bougent
nez, menton = pts["ferme"][4][1], pts["ferme"][152][1]
poids = np.clip((pts["ferme"][:, 1] - (nez - 40)) / 50, 0, 1)[:, None]
for n in "aoe":
    pts[n] = pts["ferme"] + (pts[n] - pts["ferme"]) * poids
centre = pts["ferme"][OVALE].mean(0)
anneau = centre + (pts["ferme"][OVALE] - centre) * [1.10, 1.17]
tous = {n: np.vstack([p, anneau]) for n, p in pts.items()}
tri = Delaunay(tous["ferme"]).simplices
alpha = np.r_[poids[:, 0], np.zeros(len(OVALE))]
alpha[[i for i in OVALE if pts["ferme"][i][1] < nez + 30]] = 0

x0, y0, x1, y1 = [int(v) for v in (*np.min([t.min(0) for t in tous.values()], 0) - 6, *np.max([t.max(0) for t in tous.values()], 0) + 6)]
# mêmes couleurs que la photo de base (mesurées sur le nez et les joues)
zone = np.zeros(base.shape[:2], np.uint8)
cv2.fillConvexPoly(zone, cv2.convexHull(pts["ferme"][[50, 280, 4, 6]].astype(np.int32)), 255)
for n in "aoe":
    ecart = np.array(cv2.mean(base, zone)[:3]) - np.array(cv2.mean(imgs[n], zone)[:3])
    im = np.clip(imgs[n].astype(np.float32) + ecart, 0, 255).astype(np.uint8)
    cv2.imwrite(str(OUT / f"{n}.jpg"), im[y0:y1, x0:x1], [cv2.IMWRITE_JPEG_QUALITY, 92])
    print(n, "écart de couleur", ecart.round(1))
masque = cv2.GaussianBlur(cv2.imread(str(S / "masque.png"), 0), (0, 0), 1.0).astype(np.float32)
masque = np.clip((masque - 40) / 190 * 255, 0, 255).astype(np.uint8)
cv2.imwrite(str(OUT / "personne.webp"), np.dstack([base, masque]), [cv2.IMWRITE_WEBP_QUALITY, 90])

paupieres = np.zeros((len(alpha), 2))
for oeil in YEUX:
    for h, b in oeil:
        paupieres[h] = (pts["ferme"][b] - pts["ferme"][h]) * .94
alpha_yeux = np.zeros(len(alpha))
for oeil in YEUX:                                       # la zone des yeux devient visible au clignement
    c = pts["ferme"][[h for h, _ in oeil]].mean(0)
    d = np.linalg.norm((tous["ferme"] - c) / [1.0, .8], axis=1)
    alpha_yeux = np.maximum(alpha_yeux, np.clip(1.5 - d / 44, 0, 1))
    pli = (d < 50) & (tous["ferme"][:, 1] < c[1] - 5) & (np.abs(paupieres).sum(1) == 0)
    paupieres[pli, 1] += 6 * np.clip(1 - d[pli] / 50, 0, 1)
# expressions, sans autre photo : de petits déplacements de la peau autour des sourcils et de la bouche (en pixels, à force 1)
T, D = tous["ferme"], np.linalg.norm
def autour(points, sigma): return np.exp(-(np.min([D(T - T[i], axis=1) for i in points], 0) / sigma) ** 2)
SOURCILS = [70, 63, 105, 66, 107, 46, 53, 52, 65, 55, 300, 293, 334, 296, 336, 276, 283, 282, 295, 285]
PAUPIERES = [i for o in YEUX for h, b in o for i in (h, b)] + [33, 133, 362, 263]
sourcils = np.zeros((len(T), 2)); sourcils[:, 1] = -13 * autour(SOURCILS, 24)
sourcils[PAUPIERES] *= .25                                     # l'œil s'ouvre à peine quand le sourcil monte
sourire = np.zeros((len(T), 2))
for coin, sens in ((61, -1), (291, 1)):
    g = autour([coin], 30); sourire += np.stack([sens * 9 * g, -8 * g], 1)
sourire[:, 1] -= 5 * autour([50, 205, 280, 425], 32)          # les pommettes montent
for h, b in [p for o in YEUX for p in o]: sourire[b] = [0, -2.2]   # et l'œil sourit aussi
bord = np.min([D(T - T[i], axis=1) for i in OVALE], 0)
fige = np.clip(bord / 30, 0, 1); fige[OVALE] = 0; fige[468:] = 0
sourcils *= fige[:, None]; sourire *= fige[:, None]
alpha_peau = np.maximum(alpha, fige)                          # tout l'intérieur du visage est dessiné, le bord reste celui de la photo
iris = R["ferme"][[468, 473]]
rayon = float(np.mean([D(R["ferme"][33] - R["ferme"][133]), D(R["ferme"][362] - R["ferme"][263])]) / 2)
json.dump({"sourcils": sourcils.round(2).ravel().tolist(), "sourire": sourire.round(2).ravel().tolist(), "alphaPeau": alpha_peau.round(3).tolist(),
           "iris": [*iris.ravel().round(1).tolist(), round(rayon, 1)], "boite": [x0, y0, x1 - x0, y1 - y0], "tri": tri.ravel().tolist(),
           "points": {n: t.round(2).ravel().tolist() for n, t in tous.items()},
           "alpha": alpha.round(3).tolist(), "alphaYeux": alpha_yeux.round(3).tolist(), "paupieres": paupieres.round(2).ravel().tolist(),
           "tete": [float(centre[0]), float(centre[1]), float(menton)]},
          open(OUT / "maillage.json", "w"), separators=(",", ":"))
for f in OUT.iterdir(): print(f.name, f.stat().st_size // 1024, "Ko")
