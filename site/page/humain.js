// Moun's en présentatrice réaliste : une photo (visage inventé par IA) dont la bouche, les paupières et la tête bougent.
// Chaque forme de bouche est une photo ; un maillage du visage passe de l'une à l'autre sans fondu visible. WebGL, 30 images/s.
import { sons } from "/page/sons.js";
const cv = document.getElementById("humain"), scene = document.getElementById("scene");
const gl = cv.getContext("webgl", { premultipliedAlpha: true, alpha: true, antialias: false });
const D = "/page/humain/";
//        a    o    e       (le reste = bouche fermée)
const FORMES = { "-": [0, 0, 0], M: [0, 0, 0], A: [.85, 0, .1], E: [.32, 0, .5], I: [.08, 0, .8], O: [.4, .6, 0], U: [0, 1, 0], F: [0, .1, .3], S: [.06, 0, .55], N: [.22, 0, .35], CH: [0, .7, .15] };

const DEFORME = `
uniform vec2 taille; uniform vec3 tete; uniform vec4 mouv; // mouv : inclinaison, tourner, hocher, respiration
vec2 deforme(vec2 p) {
  float h = 1. - smoothstep(tete.z - 30., tete.z + 190., p.y);              // 1 = tête, 0 = buste
  vec2 pivot = vec2(tete.x, tete.z + 110.), r = p - pivot; float a = mouv.x * h;
  p = pivot + mat2(cos(a), sin(a), -sin(a), cos(a)) * r;
  vec2 d = (p - tete.xy) / vec2(190., 250.); float relief = exp(-dot(d, d)) * h; // le centre du visage avance plus que les bords
  p += vec2(mouv.y, mouv.z) * (relief + .35 * h);
  float buste = smoothstep(tete.z + 60., tete.z + 330., p.y);
  p.y -= mouv.w * (.55 + .45 * h); p.x += (p.x - tete.x) * buste * mouv.w * .0011;
  return p; }
vec4 ecran(vec2 p) { vec2 q = p / taille * 2. - 1.; return vec4(q.x, -q.y, 0., 1.); }`;
const prog = (vs, fs) => {
  const p = gl.createProgram();
  for (const [t, s] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, "precision mediump float;" + fs]]) {
    const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o);
    if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(o)); gl.attachShader(p, o); }
  gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(p));
  return new Proxy({}, { get: (_, n) => n === "p" ? p : n[0] === "$" ? gl.getAttribLocation(p, n.slice(1)) : gl.getUniformLocation(p, n) });
};
const CORPS = prog(`attribute vec2 pos; varying vec2 uv; ${DEFORME} void main(){ uv = pos / taille; gl_Position = ecran(deforme(pos)); }`,
  `varying vec2 uv; uniform sampler2D photo; void main(){ vec4 c = texture2D(photo, uv); gl_FragColor = c; }`);
const VISAGE = prog(`attribute vec2 pf, pa, po, pe, pp, ps, pb; attribute vec3 al; varying vec2 uf, ua, uo, ue, v; uniform vec2 expr; // expr : sourire, sourcils
  uniform mediump vec3 w; uniform float clin; uniform vec4 boite; ${DEFORME}
  void main(){ uf = pf / taille; ua = (pa - boite.xy) / boite.zw; uo = (po - boite.xy) / boite.zw; ue = (pe - boite.xy) / boite.zw;
    vec2 p = pf * (1. - w.x - w.y - w.z) + pa * w.x + po * w.y + pe * w.z + pp * clin + ps * expr.x * (1. - clin) + pb * expr.y;
    v = vec2(max(al.z, al.y * step(.001, clin)), al.x);   // v.x : ce qui est dessiné ; v.y : part des photos de bouche
    gl_Position = ecran(deforme(p)); }`,
  `varying vec2 uf, ua, uo, ue, v; uniform vec3 w; uniform sampler2D photo, ta, to_, te; uniform vec4 iris; uniform float rayon, ferme; uniform vec2 taille2, regard;
  float oeil(vec2 c){ vec2 d = (uf * taille2 - c) / vec2(rayon * .92, rayon * .42); return 1. - smoothstep(.25, 1., dot(d, d)); }
  void main(){ float s = w.x + w.y + w.z; vec3 k = v.y * w * smoothstep(.12, .5, s) / max(s, .001);
    vec2 uf2 = uf - regard / taille2 * max(oeil(iris.xy), oeil(iris.zw));   // l'iris glisse, les paupières restent en place
       // les dents n'apparaissent que si la bouche s'ouvre vraiment
    vec3 c = texture2D(photo, uf2).rgb * (1. - k.x - k.y - k.z) + texture2D(ta, ua).rgb * k.x + texture2D(to_, uo).rgb * k.y + texture2D(te, ue).rgb * k.z;
    c = mix(c, min(c, vec3(.11, .06, .045)), smoothstep(.55, .95, ferme) * max(oeil(iris.xy), oeil(iris.zw)));   // œil fermé : plus de blanc entre les cils
    gl_FragColor = vec4(c * v.x, v.x); }`);

const image = src => new Promise((ok, non) => { const i = new Image(); i.onload = () => ok(i); i.onerror = non; i.src = src; });
const texture = (i, n) => { gl.activeTexture(gl.TEXTURE0 + n); gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
  gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, i);
  for (const [k, v] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, gl.LINEAR]]) gl.texParameteri(gl.TEXTURE_2D, k, v); };
const tampon = (d, t = gl.ARRAY_BUFFER) => { const b = gl.createBuffer(); gl.bindBuffer(t, b); gl.bufferData(t, d, gl.STATIC_DRAW); return b; };
const lier = (loc, b, n) => { gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, n, gl.FLOAT, false, 0, 0); };

const [M, ...photos] = await Promise.all([fetch(D + "maillage.json").then(r => r.json()), ...["personne.webp", "a.jpg", "o.jpg", "e.jpg"].map(f => image(D + f))]);
photos.forEach(texture);
const GX = 36, GY = 64, grille = [], gi = [];
for (let y = 0; y <= GY; y++) for (let x = 0; x <= GX; x++) { grille.push(x / GX * 1080, y / GY * 1920);
  if (x < GX && y < GY) { const i = y * (GX + 1) + x; gi.push(i, i + 1, i + GX + 1, i + 1, i + GX + 2, i + GX + 1); } }
const bG = tampon(new Float32Array(grille)), bGi = tampon(new Uint16Array(gi), gl.ELEMENT_ARRAY_BUFFER), bTri = tampon(new Uint16Array(M.tri), gl.ELEMENT_ARRAY_BUFFER);
const bP = {}; for (const n of ["ferme", "a", "o", "e"]) bP[n] = tampon(new Float32Array(M.points[n]));
const bPau = tampon(new Float32Array(M.paupieres)), bAl = tampon(new Float32Array(M.alpha.flatMap((v, i) => [v, M.alphaYeux[i], M.alphaPeau[i]]))),
  bSou = tampon(new Float32Array(M.sourire)), bSrc = tampon(new Float32Array(M.sourcils));

/* ---------- la bouche : quelle forme à quelle heure ---------- */
let bouche = null, piste = null, geste = "neutre", finGeste = 0;
addEventListener("moun-parle", e => {
  const m = e.detail, P = [[0, "-"]]; piste = m.levres || null;   // piste : calculée par studio/levres.py en écoutant la voix
  (m.mots || []).forEach(([w, d, f], i) => {
    const s = sons(w), poids = s.map(x => "AEIOU".includes(x) ? 1.6 : 1), total = poids.reduce((a, b) => a + b, 0); let acc = 0;
    s.forEach((x, k) => { P.push([d + (f - d) * (acc + poids[k] / 2) / total, x]); acc += poids[k]; });
    const n = m.mots[i + 1]; if (!n || n[1] - f > .18) P.push([f + .06, "-"]);
  });
  bouche = P.sort((a, b) => a[0] - b[0]); geste = m.geste || "neutre"; finGeste = performance.now() + (m.duree || 4) * 1000;
});
function forme(t) {
  if (piste) { const x = Math.max(0, t) * piste.ips, i = Math.floor(x), k = x - i, v = piste.v;
    return [0, 1, 2].map(j => ((v[i * 3 + j] || 0) * (1 - k) + (v[i * 3 + 3 + j] || 0) * k) / 100); }
  if (!bouche || t <= 0 || t >= bouche.at(-1)[0]) return FORMES["-"];
  let i = 1; while (bouche[i][0] < t) i++;
  const [t0, a] = bouche[i - 1], [t1, b] = bouche[i], x = Math.min(1, (t - t0) / Math.max(.001, t1 - t0)), k = x * x * (3 - 2 * x);
  return FORMES[a].map((v, j) => v * (1 - k) + FORMES[b][j] * k);
}

/* ---------- image par image ---------- */
/* l'expression : le sourire vient du sens de la phrase, les sourcils des mots appuyés et des questions, le regard va vers ce qu'elle montre */
const X = { sourire: .25, sourcils: 0, rx: 0, ry: 0 };
let fond = 0, elan = 0, cx = 0, cy = 0, prochainOeil = 0, question = false, dernierAppui = 0, parlait = false;
addEventListener("moun-parle", e => { question = /\?/.test(e.detail.texte || ""); });
function expression(t, parle, niv) {
  if (window.moun.essaiX) return Object.assign(X, window.moun.essaiX);
  const g = t < finGeste ? geste : "neutre", joie = { sourire: .85, enthousiaste: 1, coeur: 1, reflechir: .05 }[g] ?? .35;
  X.sourire += (joie * (parle ? .62 : 1) - X.sourire) * .06;
  fond += (niv - fond) * .04;                                // volume moyen : un mot appuyé dépasse nettement
  if (parle && niv > fond * 1.45 + .08 && t - dernierAppui > 900) { dernierAppui = t; elan = .45 + Math.random() * .5; if (Math.random() < .5) cible.y += 7; }
  elan *= .93;
  const base = g === "reflechir" ? .55 : g === "enthousiaste" ? .35 : parle && question ? .3 : 0;
  X.sourcils += (Math.min(1, base + elan) - X.sourcils) * .28;
  if (parlait && !parle && Math.random() < .6) prochainClin = t + 60;   // on cligne souvent en finissant une phrase
  parlait = parle;
  if (t > prochainOeil) {                                    // les yeux bougent par petits sauts, et reviennent surtout vers le public
    prochainOeil = t + 500 + Math.random() * 2000; const loin = Math.random() < .28;
    cx = (Math.random() - .5) * (loin ? 7 : 1.6); cy = (Math.random() - .5) * (loin ? 2.4 : .8);
    if (g === "reflechir") { cx = 4; cy = -2; }
    else if (scene.classList.contains("avec-question") && Math.random() < .5) { cx = 1; cy = 2.2; }
    else if ((scene.classList.contains("avec-produit") || scene.classList.contains("avec-jeu")) && Math.random() < .4) cx = 4.5; }
  X.rx += (cx - X.rx) * .5; X.ry += (cy - X.ry) * .5;
}
const w = [0, 0, 0], cible = { a: 0, x: 0, y: 0 }, tete = { a: 0, x: 0, y: 0 };
let clin = 0, prochainClin = 1500, prochainRegard = 0, voix = 0;
window.moun.redimensionner = () => { const e = window.moun.legere ? 2 / 3 : 1; cv.width = 1080 * e; cv.height = 1920 * e; };   // légère : 720 × 1280
window.moun.redimensionner();
export function image_(t) {
  const { lecteur, niveau } = window.moun, parle = !lecteur.paused, n = parle ? Math.min(1, niveau() * 8) : 0;
  voix += (n - voix) * (n > voix ? .6 : .25);
  const f = window.moun.essai || (!parle ? [0, 0, 0] : piste ? forme(lecteur.currentTime) : forme(lecteur.currentTime + .03).map(v => v * (.45 + .55 * Math.min(1, voix * 1.6))));
  for (let i = 0; i < 3; i++) w[i] += (f[i] - w[i]) * (piste && parle ? .88 : .62);
  expression(t, parle, n);
  if (t > prochainClin) { clin = 1; prochainClin = t + (Math.random() < .15 ? 380 : 2300 + Math.random() * 3600); }
  clin = Math.max(0, clin - .2);
  if (t > prochainRegard) {                                  // de petits mouvements de tête, plus vifs quand elle parle
    const v = parle ? 1 : .55; prochainRegard = t + (parle ? 700 : 1700) + Math.random() * 1500;
    cible.a = (Math.random() - .5) * .05 * v; cible.x = (Math.random() - .5) * 17 * v; cible.y = (Math.random() - .5) * 9 * v;
    if (scene.classList.contains("avec-produit") || scene.classList.contains("avec-jeu")) cible.x = 5 + Math.random() * 7; // vers la fiche
    if (geste === "reflechir" && t < finGeste) { cible.a = .03; cible.y = -6; } }
  for (const k in tete) tete[k] += (cible[k] - tete[k]) * .075;
  const mouv = [tete.a + Math.sin(t / 2300) * .006, tete.x + Math.sin(t / 1900) * 1.6, tete.y + voix * 5 * Math.sin(t / 210), 2.4 + Math.sin(t / 1150) * 2.4];

  mouvIci = mouv;
  gl.viewport(0, 0, cv.width, cv.height); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
  gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
  const commun = P => { gl.useProgram(P.p); gl.uniform2f(P.taille, 1080, 1920); gl.uniform3f(P.tete, ...M.tete); gl.uniform4f(P.mouv, ...mouv); gl.uniform1i(P.photo, 0); };
  commun(CORPS); lier(CORPS.$pos, bG, 2); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, bGi); gl.drawElements(gl.TRIANGLES, gi.length, gl.UNSIGNED_SHORT, 0);
  const c = window.moun.essaiClin ?? Math.sin(clin * Math.PI);
  commun(VISAGE); gl.uniform3f(VISAGE.w, ...w); gl.uniform1f(VISAGE.clin, c < .01 ? 0 : c); gl.uniform4f(VISAGE.boite, ...M.boite);
  gl.uniform2f(VISAGE.expr, X.sourire, X.sourcils); gl.uniform2f(VISAGE.regard, X.rx, X.ry); gl.uniform2f(VISAGE.taille2, 1080, 1920);
  gl.uniform4f(VISAGE.iris, ...M.iris.slice(0, 4)); gl.uniform1f(VISAGE.rayon, M.iris[4]); gl.uniform1f(VISAGE.ferme, c);
  gl.uniform1i(VISAGE.ta, 1); gl.uniform1i(VISAGE.to_, 2); gl.uniform1i(VISAGE.te, 3);
  for (const [l, b] of [["$pf", bP.ferme], ["$pa", bP.a], ["$po", bP.o], ["$pe", bP.e], ["$pp", bPau], ["$ps", bSou], ["$pb", bSrc]]) lier(VISAGE[l], b, 2);
  lier(VISAGE.$al, bAl, 3);
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, bTri); gl.drawElements(gl.TRIANGLES, M.tri.length, gl.UNSIGNED_SHORT, 0);
}
// un point de la photo -> où il est à l'écran en ce moment (même calcul que « deforme » dans la carte graphique)
let mouvIci = [0, 0, 0, 0];
const doux = (a, b, x) => { const k = Math.max(0, Math.min(1, (x - a) / (b - a))); return k * k * (3 - 2 * k); };
window.moun.suivre = (x, y) => {
  const [cx, cy, cm] = M.tete, [a, dx, dy, res] = mouvIci, h = 1 - doux(cm - 30, cm + 190, y), py = cm + 110, r = a * h, X0 = x - cx, Y0 = y - py;
  let px = cx + Math.cos(r) * X0 - Math.sin(r) * Y0, qy = py + Math.sin(r) * X0 + Math.cos(r) * Y0;
  const relief = Math.exp(-(((px - cx) / 190) ** 2 + ((qy - cy) / 250) ** 2)) * h, b = doux(cm + 60, cm + 330, qy);
  px += dx * (relief + .35 * h); qy += dy * (relief + .35 * h) - res * (.55 + .45 * h);
  return [px, qy];
};
const pt = i => [M.points.ferme[i * 2], M.points.ferme[i * 2 + 1]];
window.moun.joues = [pt(50), pt(280), pt(108)];                 // une joue, l'autre, le front
window.moun.image = image_; scene.classList.add("humaine");   // la boucle de scene.html dessine
