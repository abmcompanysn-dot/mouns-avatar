// Découpe un mot français en sons, pour choisir la forme de bouche.
const PRONONCE = { abmcy: "abéèmcéigrec", mahu: "mahou", whatsapp: "ouatsap", "moun's": "moun", mouns: "moun", core: "kor",
  "c'est": "cé", et: "é", pas: "pa", tous: "tou", diarra: "diara", pilote: "pilot", caisnir: "kesnir" };
const DIGRAMMES = [["eau", "O"], ["ou", "U"], ["oi", "U"], ["au", "O"], ["ai", "E"], ["ei", "E"], ["eu", "O"], ["ch", "CH"],
  ["on", "O"], ["om", "O"], ["an", "A"], ["am", "A"], ["en", "A"], ["em", "A"], ["in", "E"], ["qu", "N"]];
const LETTRES = {};
for (const [l, f] of [["aàâ", "A"], ["eéèêë", "E"], ["iîïy", "I"], ["oô", "O"], ["uûùw", "U"], ["mbp", "M"], ["fv", "F"],
  ["szcçjgx", "S"], ["lndtrkq", "N"]]) for (const c of l) LETTRES[c] = f;

export function sons(mot) {
  let m = mot.toLowerCase().replace(/[!?.,;:«»"()]/g, "").trim();
  m = PRONONCE[m] || m;
  if (m.length > 3 && "stx".includes(m.at(-1))) m = m.slice(0, -1);
  if (m.length > 3 && m.at(-1) === "e" && !"aeiouy".includes(m.at(-2))) m = m.slice(0, -1);
  const out = [];
  for (let i = 0; i < m.length;) {
    const dg = DIGRAMMES.find(([d]) => m.startsWith(d, i) && !("nm".includes(d.at(-1)) && "aeiouyéè".includes(m[i + d.length] || "")));
    if (dg) { out.push(dg[1]); i += dg[0].length; continue; }
    if (LETTRES[m[i]]) out.push(LETTRES[m[i]]);
    i++;
  }
  return out.length ? out : ["N"];
}
