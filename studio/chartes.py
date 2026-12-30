"""Les chartes graphiques, écrites une seule fois. Ne jamais mélanger deux marques.

ABMCY Core (la plateforme, cors.abmcy.com) et abmcy.com (le site de l'entreprise) sont DEUX marques
différentes : couleurs et logos à ne pas croiser (correction de l'utilisateur, 2026-12-25).

    from studio import chartes, polices
    c = chartes.ABMCY_SITE
    c.couleurs["or"], c.degrade("or"), polices.css(*c.polices), c.logo_html()

Les documents pour un client sont signés MAHU (ABMCY = département de MAHU) ; on ne cite jamais
les fournisseurs (Cloudflare, Vercel…). Signature : nom imprimé, jamais de signature manuscrite.
"""
import re
from dataclasses import dataclass, field

from .chemins import LOGOS


@dataclass(frozen=True)
class Charte:
    nom: str
    site: str
    couleurs: dict
    degrades: dict = field(default_factory=dict)
    polices: tuple = ()            # familles Google Fonts (voir polices.css)
    titre: str = ""                # police des titres (font-family CSS)
    texte: str = ""                # police du texte
    logos: dict = field(default_factory=dict)   # nom -> fichier dans ressources/logos

    def degrade(self, nom, angle=180):
        arrets = self.degrades[nom]
        pas = [round(100 * i / (len(arrets) - 1)) for i in range(len(arrets))] if len(arrets) > 1 else [0]
        return f"linear-gradient({angle}deg," + ",".join(f"{c} {p}%" for c, p in zip(arrets, pas)) + ")"

    def logo(self, nom="principal"):
        return LOGOS / self.logos[nom]

    def variables_css(self, prefixe="--"):
        """Les couleurs en variables CSS (:root{--or:#d4a64a;…})."""
        return ":root{" + "".join(f"{prefixe}{k}:{v};" for k, v in self.couleurs.items()) + "}"


# ------------------------------------------------------------------ abmcy.com (entreprise) : noir et or
ABMCY_SITE = Charte(
    nom="ABMCY", site="abmcy.com",
    couleurs={"noir": "#07070a", "noir2": "#0b0a08", "or": "#d4a64a", "or_clair": "#fbe7a6", "or_moyen": "#e0b75c",
              "or_fonce": "#a97b2c", "bronze": "#9c6f22", "ivoire": "#f4eddd"},
    degrades={"or": ("#fbe7a6", "#e0b75c", "#a97b2c")},
    polices=("Cinzel:wght@500;600;700;800", "Manrope:wght@400;500;600;700;800"),
    titre="'Cinzel',serif", texte="'Manrope',sans-serif",
    logos={"principal": "abmcy-site-afrique.svg", "or": "abmcy-or.png"},
)

# ------------------------------------------------------------------ ABMCY Core (plateforme) : clair, indigo, bleu ciel
ABMCY_CORE = Charte(
    nom="ABMCY Core", site="cors.abmcy.com",
    couleurs={"ardoise": "#0f172a", "ardoise2": "#334155", "indigo": "#4f46e5", "ciel": "#0ea5e9",
              "bleu": "#2563eb", "fond": "#f8fafc", "blanc": "#ffffff", "ambre": "#f59e0b"},
    degrades={"titre": ("#6366f1", "#4f46e5", "#0ea5e9"), "logo": ("#0F172A", "#2563EB", "#06B6D4")},
    polices=("Geist:wght@400;500;600;700;800;900",),
    titre="'Geist',sans-serif", texte="'Geist',sans-serif",
    logos={"principal": "abmcy-core.svg"},
)

# ------------------------------------------------------------------ MAHU (mahu.cards) : sarcelle sombre, menthe, jaune
MAHU = Charte(
    nom="MAHU", site="mahu.cards",
    couleurs={"menthe": "#5eead4", "jaune": "#facc15", "sarcelle": "#14848a", "sarcelle2": "#0c4a50",
              "nuit": "#062a2e", "nuit2": "#031416", "rouge": "#e31b23", "blanc": "#ffffff"},
    degrades={"fond": ("#14848a", "#0c4a50", "#062a2e", "#031416"), "titre": ("#fff7d1", "#fde68a", "#facc15")},
    polices=("Poppins:wght@400;500;600;700;800", "Inter:wght@400;600;800"),
    titre="'Poppins',sans-serif", texte="'Poppins',sans-serif",
    logos={"principal": "mahu-logo-blanc.png"},
)

# ------------------------------------------------------------------ MAHU Émotion+ : rose -> rouge -> orange
EMOTION = Charte(
    nom="MAHU Émotion+", site="mahu.cards",
    couleurs={"nuit": "#0f0a0e", "nuit2": "#1a1118", "nuit3": "#261823", "rose": "#e5007d", "rouge": "#d3062f",
              "orange": "#ff8a00", "jaune": "#ffdd00", "bleu": "#00a3e4", "rose2": "#ff7ab8", "ivoire": "#fff6ef",
              "gris": "#b9a9b2", "encre": "#221a1c", "creme": "#fff4e6", "papier": "#f4ece1"},
    degrades={"marque": ("#ff4fa3", "#ff2d55", "#ff9a1f")},
    polices=("Gabarito:wght@400;600;800;900", "Newsreader:ital,wght@0,400;0,600;1,400", "JetBrains Mono:wght@400;600"),
    titre="'Gabarito',sans-serif", texte="'Gabarito',sans-serif",
)

# ------------------------------------------------------------------ DIARRA (diarra.app) : vert, citron vert
DIARRA = Charte(
    nom="DIARRA", site="diarra.app",
    couleurs={"vert": "#0f714a", "vert_vif": "#17c26f", "citron": "#c9f22e", "nuit": "#062a1b", "nuit2": "#02110a",
              "or": "#f5c451", "blanc": "#ffffff"},
    degrades={"marque": ("#0F714A", "#17C26F"), "fond": ("#12955a", "#0b5234", "#062a1b", "#02110a")},
    polices=("Poppins:wght@400;500;600;700;800", "Archivo:wght@700;800;900", "Manrope:wght@400;500;600;700;800"),
    titre="'Archivo',sans-serif", texte="'Manrope',sans-serif",
    logos={"principal": "diarra-logo.png", "texte_blanc": "diarra-logo-white-text.png",
           "texte_sombre": "diarra-logo-dark-text.png", "icone": "diarra-icon.png"},
)

# ------------------------------------------------------------------ série « Paroles d'entrepreneur » (Brunel)
SIGNATAIRE = "Brunel ATEKOSSI Mahuzonsou"
ROLE = "Consultant principal chez ABMCY · CEO de MAHU"
PAROLES_ROUGE = {"rouge": "#D9161E", "noir": "#111114"}       # modèle « Être jeune et discipliné »

TOUTES = {c.nom: c for c in (ABMCY_SITE, ABMCY_CORE, MAHU, EMOTION, DIARRA)}


# ------------------------------------------------------------------ logos en SVG (texte compris)
def logo_abmcy_site_svg(id_degrade="orAf"):
    """Carte de l'Afrique dorée d'abmcy.com (favicon du site), en <svg> à mettre dans la page."""
    fav = (LOGOS / "abmcy-site-afrique.svg").read_text(encoding="utf-8")
    afrique = "".join(f'<path fill="url(#{id_degrade})" d="{d}"/>' for d in re.findall(r'd="([^"]+)"', fav))
    return (f'<svg viewBox="0 0 420 460" aria-hidden="true"><defs>'
            f'<linearGradient id="{id_degrade}" x1="0" y1="0" x2=".4" y2="1">'
            f'<stop offset="0" stop-color="#fbe7a6"/><stop offset=".45" stop-color="#e0b75c"/><stop offset="1" stop-color="#a97b2c"/>'
            f"</linearGradient></defs>{afrique}</svg>")


def logo_core_svg(ids=("c1", "c2")):
    """Le « A » bleu et cyan d'ABMCY Core."""
    a, b = ids
    return f"""<svg viewBox="168 112 164 214" aria-hidden="true">
    <defs>
      <linearGradient id="{a}" x1="0%" y1="100%" x2="100%" y2="0%">
        <stop offset="0%" stop-color="#0F172A"/><stop offset="50%" stop-color="#2563EB"/><stop offset="100%" stop-color="#06B6D4"/>
      </linearGradient>
      <linearGradient id="{b}" x1="0%" y1="0%" x2="100%" y2="100%">
        <stop offset="0%" stop-color="#38BDF8"/><stop offset="100%" stop-color="#3B82F6"/>
      </linearGradient>
    </defs>
    <g transform="translate(100, 80)">
      <path d="M150 40 L230 180 H180 L150 120 L120 180 H70 Z" fill="url(#{a})"/>
      <circle cx="150" cy="190" r="18" fill="url(#{b})"/>
      <path d="M150 208 V240 M110 220 H190" stroke="#0EA5E9" stroke-width="6" stroke-linecap="round"/>
    </g>
  </svg>"""
