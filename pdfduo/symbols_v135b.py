"""Bibliothèques 1.3.5 (suite) : relais et contacts temporisés, alimentations à bornes, bornier réglable, frein à manque de
courant, résistances de four, variateurs, démarreurs progressifs, relais de sécurité, repères de conducteurs.
Dessins originaux d'après les repères de bornes des appareils ; la référence affichée est modifiable."""
from .i18n import T
from .symbols import SYMBOLS, _pole, add, t

E = "Électricité – schémas"
TRI = "Électricité – triphasé / puissance"
CONTACTS = "Électricité – contacts et commande"
PROTECTIONS = "Électricité – protections"
SOURCES = "Électricité – alimentations et transformateurs"
BORNIERS = "Électricité – borniers et plaques à bornes"
LABELS = {"bobine_travail": "KT1", "bobine_repos": "KT1", "contact_tempo": "KT1", "contact_tempo_nf": "KT1",
          "contact_tempo_repos": "KT1", "contact_tempo_repos_nf": "KT1", "frein_mc": "YB1", "res_four": "R1",
          "res_four3": "R1", "var_mono": "U1", "var_tri": "U1", "ats_n1": "A1", "ats_n2": "A1", "relais_secu": "KA1",
          "alim_24": "G1", "inter_sect_3c": "QG", "inter_sect_4c": "QG"}


def _esc(s, n=22):
    return str(s).strip().replace("&", "&amp;").replace("<", "&lt;")[:n]


# ---------------------------------------------------------------- temporisations
# Dessin horizontal (comme les autres contacts) ; tourné à la verticale, la temporisation est à gauche du contact.
#   travail (retard à l'enclenchement)  : l'arc est creux du côté du contact   ⊂=
#   repos   (retard au déclenchement)   : l'arc est creux du côté opposé       ⊃=
_NO = '<path d="M0 10 H14 M26 10 H40 M26 10 L12 17"/>'
_NF = '<path d="M0 10 H14 V3 M26 10 H40 M26 10 L12 3.5"/>'


def _tempo(nf, repos):
    y1, y2 = (5.8, 7.7) if nf else (14.5, 12.5)
    if repos:
        arc, bas = '<path d="M12 31.5 A8 8 0 0 1 26 31.5"/>', 27.6
    else:
        arc, bas = '<path d="M12 27 A8 8 0 0 0 26 27"/>', 30.9
    return (_NF if nf else _NO) + f'<path d="M17 {y1} V{bas} M21 {y2} V{bas}"/>' + arc


def _duree(p):
    s = str(p.get("duree", "")).strip()[:10]
    return [(4.5, 30, s, 6.5, False)] if s else []


_P_TEMPO = [("duree", "Temporisation affichée", "T(s)", "texte")]


def _contact(sid, name, nf, repos, nums):
    s = next((x for x in SYMBOLS if x.id == sid), None)
    if s is None:
        s = add(sid, name, CONTACTS, 40, 40)
    s.name, s.body, s.pins, s.pin_names = name, _tempo(nf, repos), [(0, 10), (40, 10)], nums
    s.params, s.texts = list(_P_TEMPO), _duree


_contact("contact_tempo", "Contact temporisé travail (NO 67-68)", False, False, "67 68")
_contact("contact_tempo_nf", "Contact temporisé travail (NF 55-56)", True, False, "55 56")
_contact("contact_tempo_repos", "Contact temporisé repos (NO 57-58)", False, True, "57 58")
_contact("contact_tempo_repos_nf", "Contact temporisé repos (NF 65-66)", True, True, "65 66")
for _x in SYMBOLS:                       # la minuterie coupe après un délai : temporisée au repos
    if _x.id == "contact_mn":
        _x.body = _tempo(False, True)

_BOB = '<path d="M0 10 H14 M26 10 H40"/><rect x="14" y="0.5" width="12" height="19"/><rect x="14" y="19.5" width="12" height="10"'
add("bobine_travail", "Bobine de relais temporisé travail (carré avec croix)", CONTACTS, 40, 40,
    _BOB + '/><path d="M14 19.5 L26 29.5 M26 19.5 L14 29.5"/>', pins=[(0, 10), (40, 10)], pin_names="A1 A2")
add("bobine_repos", "Bobine de relais temporisé repos (carré noir)", CONTACTS, 40, 40,
    _BOB + ' fill="CC"/>', pins=[(0, 10), (40, 10)], pin_names="A1 A2")


# ---------------------------------------------------------------- alimentations avec bornes de raccordement
_P_N = ("neutre", "Position du neutre", "À gauche", ["À gauche", "À droite"])


def _ordre(noms, p):
    """Abscisse de chaque conducteur. Les bornes gardent leur numéro (L, N, PE) quand on change le neutre de côté."""
    rang = ["N", "L", "PE"] if p.get("neutre", "À gauche") == "À gauche" else ["L", "N", "PE"]
    rang = [n for n in rang if n in noms]
    return {n: 10 + 20 * rang.index(n) for n in noms}


def _alim(noms, larg):
    def f(p):
        o = t(larg / 2, 6, _esc(p.get("u", ""), 14), 6) if str(p.get("u", "")).strip() else ""
        for n, x in _ordre(noms, p).items():
            o += t(x, 15.5, n, 7, "bold") + f'<circle cx="{x}" cy="22" r="3"/><path d="M{x} 25 V40"/>'
        return larg, 40, o
    return f


def _alim_pins(noms):
    return lambda p: [(x, 40) for x in _ordre(noms, p).values()]


for _id, _nm, _c, _w, _u in (("alim_ln", "Alimentation L N (avec bornes)", ("L", "N"), 40, "230 V"),
                             ("alim_lnpe", "Alimentation L N PE (avec bornes)", ("L", "N", "PE"), 60, "230 V"),
                             ("alim_ln24", "Alimentation L N 24 V (avec bornes)", ("L", "N"), 40, "24 V")):
    _s = add(_id, _nm, SOURCES, func=_alim(_c, _w), params=[("u", "Tension affichée", _u, "texte"), _P_N])
    _s.pins = [(10 + 20 * k, 40) for k in range(len(_c))]
    _s.pins_fn = _alim_pins(_c)


def _bloc24(p):
    o = '<rect x="2" y="14" width="76" height="42"/><path d="M2 56 L78 14" stroke-width="0.7"/>'
    for n, x in _ordre(("L", "N", "PE"), p).items():
        o += f'<path d="M{x} 0 V11.4"/><circle cx="{x}" cy="14" r="2.6" fill="#ffffff"/>' + t(x, 23.5, n, 6, "bold")
    for x, n in ((40, "+"), (60, "−")):
        o += f'<path d="M{x} 58.6 V70"/><circle cx="{x}" cy="56" r="2.6" fill="#ffffff"/>' + t(x, 51, n, 7, "bold")
    return 80, 70, o + t(22, 37, _esc(p.get("u1", ""), 9), 6) + t(60, 41, _esc(p.get("u2", ""), 9), 6)


_s = add("alim_24", "Bloc d'alimentation L N PE → 24 V continu (+ −)", SOURCES, func=_bloc24,
         params=[("u1", "Tension d'entrée", "230 V ~", "texte"), ("u2", "Tension de sortie", "24 V =", "texte"), _P_N])
_s.pins = [(30, 0), (10, 0), (50, 0), (40, 70), (60, 70)]
_s.pins_fn = lambda p: [(x, 0) for x in _ordre(("L", "N", "PE"), p).values()] + [(40, 70), (60, 70)]


# ---------------------------------------------------------------- bornier : nombre de bornes au choix
def nombre(p, cle="n", defaut=3, haut=40):
    try:
        return max(1, min(haut, int(float(p.get(cle, defaut)))))
    except (TypeError, ValueError):
        return defaut


def _bornier(p):
    n = nombre(p)
    return 20 * n, 20, "".join(
        f'<path d="M{x} 0 V5 M{x} 15 V20"/><rect x="{x - 4}" y="5" width="8" height="10"/><circle cx="{x}" cy="10" r="1.6"/>'
        for x in range(10, 20 * n, 20))


def _bornier_textes(p):
    noms = str(p.get("num", "")).split()
    n = nombre(p)
    if len(noms) == 1 and noms[0].isdigit():            # un seul nombre : la suite se numérote toute seule
        noms = [str(int(noms[0]) + k) for k in range(n)]
    return [(16.8 + 20 * k, 3.6, s[:4], 6, False) for k, s in enumerate(noms[:n])]


for _x in SYMBOLS:
    if _x.id == "bornier":
        _x.name = "Bornier à bornes carrées (X1, nombre de bornes au choix)"
        _x.func, _x.texts = _bornier, _bornier_textes
        _x.params = [("n", "Nombre de bornes", 3, 1, 40), ("num", "Numéros (ex. 1, ou 1 2 3 PE)", "", "texte")]
        _x.pins_fn = lambda p: [(10 + 20 * k, y) for y in (0, 20) for k in range(nombre(p))]
        _x.stretch = ("n", 1, 40, 1, 20)               # la poignée ajoute ou retire des bornes


def _bornier_v(p):
    """Bornier vertical : tête avec le repère, n bornes numérotées, borne de terre en bas ; deux raccords par borne."""
    n = nombre(p, "n", 10)
    h = 60 + 20 * n
    return 60, h, ('<rect x="2" y="2" width="56" height="28" rx="6"/><path d="M20 30 V40 M40 30 V40"/>'
                   f'<rect x="10" y="40" width="40" height="{20 * (n + 1)}" rx="3"/>'
                   + "".join(f'<path d="M10 {40 + 20 * k} H50"/>' for k in range(1, n + 1))
                   + f'<path d="M30 {h - 16} V{h - 10} M20 {h - 10} H40 M23 {h - 7} H37 M26.5 {h - 4} H33.5"/>')


for _x in SYMBOLS:
    if _x.id == "bornier_10":
        _x.name = "Bornier vertical numéroté + terre (X1, nombre de bornes au choix)"
        _x.func = _bornier_v
        _x.params = [("n", "Nombre de bornes", 10, 1, 40)]
        _x.texts = lambda p: [(30, 50 + 20 * k, str(k + 1), 8, False) for k in range(nombre(p, "n", 10))]
        _x.pins_fn = lambda p: [(x, 50 + 20 * k) for k in range(nombre(p, "n", 10) + 1) for x in (10, 50)]


# ---------------------------------------------------------------- frein moteur à manque de courant
add("frein_mc", "Frein moteur à manque de courant (bobine A1 / A2)", TRI, 40, 60,
    '<path d="M0 10 H13 M27 10 H40"/><rect x="13" y="0.7" width="14" height="19"/>'
    '<path d="M20 19.7 V38" stroke-dasharray="2.5 2"/><path d="M11 38 H29 L39 52 H1 Z"/>',
    pins=[(0, 10), (40, 10)], pin_names="A1 A2")


# ---------------------------------------------------------------- résistances chauffantes d'un four
def _corps(x, y, w, h):
    """Élément chauffant : rectangle partagé en quatre."""
    if w > h:
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}"/><path d="' + " ".join(
            f"M{x + w * k / 4:g} {y} V{y + h}" for k in (1, 2, 3)) + '"/>'
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}"/><path d="' + " ".join(
        f"M{x} {y + h * k / 4:g} H{x + w}" for k in (1, 2, 3)) + '"/>'


add("res_four", "Résistance chauffante de four (une seule)", TRI, 40, 20,
    '<path d="M0 10 H7 M33 10 H40"/>' + _corps(7, 5, 26, 10), pins=[(0, 10), (40, 10)])


def _four3(p):
    c = p.get("coupl", "Étoile")
    if c == "Triangle":
        return 60, 60, ('<path d="M10 0 V48 H17 M50 0 V48 H43 M30 0 V20 M10 20 H13 M27 20 H33 M47 20 H50"/>'
                        + _corps(13, 16, 14, 8) + _corps(33, 16, 14, 8) + _corps(17, 44, 26, 8)
                        + "".join(f'<circle cx="{x}" cy="20" r="1.3" fill="CC"/>' for x in (10, 30, 50)))
    o = "".join(f'<path d="M{x} 0 V12 M{x} 40 V{60 if c != "Étoile" else 50}"/>' + _corps(x - 5, 12, 10, 28) for x in (10, 30, 50))
    if c == "Étoile":
        o += '<path d="M10 50 H50"/><circle cx="30" cy="50" r="1.3" fill="CC"/>'
    return 60, 60, o


def _four3_pins(p):
    hauts = [(10, 0), (30, 0), (50, 0)]
    return hauts + ([(10, 60), (30, 60), (50, 60)] if p.get("coupl") == "6 bornes" else [])


_s = add("res_four3", "Résistances de four triphasé (étoile, triangle ou 6 bornes)", TRI, func=_four3,
         pins=[(10, 0), (30, 0), (50, 0)], params=[("coupl", "Couplage", "Étoile", ["Étoile", "Triangle", "6 bornes"])])
_s.pins_fn = _four3_pins


# ---------------------------------------------------------------- appareils à bornes : boîtier, bornes numérotées
def _boite(larg, haut, hauts=(), bas=(), gauche=(), droite=(), fs=6):
    """Boîtier entouré de ses bornes (petits carrés) ; hauts / bas : (x, nom), gauche / droite : (y, nom)."""
    x0, x1 = (10 if gauche else 2), (larg - 10 if droite else larg - 2)
    o = f'<rect x="{x0}" y="10" width="{x1 - x0}" height="{haut - 20}"/>'
    sq = '<rect x="{:g}" y="{:g}" width="4" height="4" fill="CC" stroke="none"/>'
    for liste, y, yb, dy in ((hauts, 0, 10, 7.5), (bas, haut, haut - 10, -4)):
        for x, n in liste:
            o += f'<path d="M{x} {y} V{yb}"/>' + sq.format(x - 2, yb - 2)
            if n == "PE":
                s = 1 if y == 0 else -1
                o += (f'<path d="M{x} {yb} V{yb + 5 * s} M{x - 5} {yb + 5 * s} H{x + 5} M{x - 3.2} {yb + 7.3 * s} H{x + 3.2} '
                      f'M{x - 1.4} {yb + 9.6 * s} H{x + 1.4}"/>')
            else:
                o += t(x, yb + dy, _esc(n), fs)
    for liste, x, xb, s in ((gauche, 0, x0, 1), (droite, larg, x1, -1)):
        for y, n in liste:
            w = 4 + len(n) * fs * 0.29
            o += f'<path d="M{x} {y} H{xb}"/>' + sq.format(xb - 2, y - 2) + t(xb + s * w, y + fs * 0.36, _esc(n), fs)
    return o


def _pins_boite(larg, haut, hauts=(), bas=(), gauche=(), droite=()):
    return ([(x, 0) for x, _ in hauts] + [(x, haut) for x, _ in bas]
            + [(0, y) for y, _ in gauche] + [(larg, y) for y, _ in droite])


def _inverseur(a, c, b, y=22):
    """Contact inverseur d'un relais de défaut : A (NO), C (commun), B (NF)."""
    return (f'<path d="M{a} {y} V{y + 6} M{b} {y} V{y + 6} H{b - 5} M{c} {y} V{y + 16} L{b - 3} {y + 4.5}"/>')


def _fermeture(a, c, y=22):
    return f'<path d="M{a} {y} V{y + 6} M{c} {y} V{y + 16} L{a + 3} {y + 5}"/>'


def _appareil(sid, nom, cat, larg, haut, ref, titre, tx, ty, dedans="", **b):
    def f(p):
        o = _boite(larg, haut, **b) + dedans
        if titre:
            o += t(tx, ty, T(titre), 7.5)
        return larg, haut, o + t(tx, ty + (11 if titre else 0), _esc(p.get("ref", "")), 9, "bold")
    return add(sid, nom, cat, func=f, pins=_pins_boite(larg, haut, **b),
               params=[("ref", "Référence affichée", ref, "texte")])


_appareil("var_mono", "Variateur de vitesse, entrée monophasée, sortie triphasée (type ATV 12)", TRI, 260, 100, "ATV 12",
          "Variateur de vitesse", 75, 48,
          _inverseur(90, 110, 130) + t(75, 72, "1~ 200…240 V  →  3~", 6),
          hauts=[(10, "PE"), (30, "S/N"), (50, "R/L1"), (90, "R1A"), (110, "R1C"), (130, "R1B"), (160, "+24V"), (180, "LI1"),
                 (200, "LI2"), (220, "LI3"), (240, "LI4")],
          bas=[(10, "PE"), (30, "U/T1"), (50, "V/T2"), (70, "W/T3"), (160, "+5V"), (180, "AI1"), (200, "COM"), (220, "AO1")])
_appareil("var_tri", "Variateur de vitesse triphasé, entrée et sortie triphasées (type ATV 312)", TRI, 380, 100, "ATV 312",
          "Variateur de vitesse", 230, 48,
          _inverseur(100, 120, 140) + _fermeture(170, 190) + t(230, 72, "3~ 380…500 V  →  3~", 6),
          hauts=[(10, "PE"), (30, "R/L1"), (50, "S/L2"), (70, "T/L3"), (100, "R1A"), (120, "R1C"), (140, "R1B"), (170, "R2A"),
                 (190, "R2C"), (220, "CLI"), (240, "LI1"), (260, "LI2"), (280, "LI3"), (300, "LI4"), (320, "LI5"),
                 (340, "LI6"), (360, "24V")],
          bas=[(10, "PE"), (30, "U/T1"), (50, "V/T2"), (70, "W/T3"), (100, "P0"), (120, "PA/+"), (140, "PB"), (160, "PC/−"),
               (200, "+10"), (220, "AI1"), (240, "COM"), (280, "AI3"), (300, "AI2"), (320, "AOV"), (340, "AOC")])


def _gradateur(xs, y=50):
    """Symbole de puissance : deux thyristors tête-bêche par phase."""
    return "".join(f'<path d="M{x} 22 V{y - 12} M{x} {y + 12} V78 M{x - 5} {y - 12} H{x + 5} M{x - 5} {y + 12} H{x + 5} '
                   f'M{x - 5} {y - 12} V{y + 12} M{x + 5} {y - 12} V{y + 12} '
                   f'M{x - 8} {y - 3} H{x - 2} L{x - 5} {y + 3} Z M{x - 8} {y + 3} H{x - 2} '
                   f'M{x + 2} {y + 3} H{x + 8} L{x + 5} {y - 3} Z M{x + 2} {y - 3} H{x + 8}"/>' for x in xs)


_PUI_H, _PUI_B = ("1/L1", "3/L2", "5/L3"), ("2/T1", "4/T2", "6/T3")
_appareil("ats_n1", "Démarreur progressif, moteur monophasé ou triphasé (type ATS 01N1)", TRI, 130, 110, "ATS 01N1", "", 32, 90,
          _gradateur((70, 90, 110)).replace("V78", "V88"),
          hauts=list(zip((70, 90, 110), _PUI_H)), bas=list(zip((70, 90, 110), _PUI_B)),
          gauche=[(30, "24 V"), (50, "CL2"), (70, "CL1/0")])
_appareil("ats_n2", "Démarreur ralentisseur progressif triphasé (type ATS 01N2)", TRI, 200, 110, "ATS 01N2", "", 143, 56,
          _gradateur((70, 90, 110)).replace("V78", "V88") + '<path d="M36 30 H42 M36 70 H42 V58 L37 38"/>',
          hauts=list(zip((70, 90, 110), _PUI_H)) + [(140, "BOOST"), (170, "LO1")],
          bas=list(zip((70, 90, 110), _PUI_B)) + [(150, "COM")],
          gauche=[(30, "R1A"), (70, "R1C")], droite=[(30, "LI+"), (50, "LI1"), (70, "LI2")])


# ---------------------------------------------------------------- relais de sécurité (arrêt d'urgence)
_SECU_H = [(20, "A1"), (50, ""), (80, "S33"), (110, "S34"), (140, "S39"), (190, "13"), (220, "23"), (250, "33")]
_SECU_B = [(20, "A2"), (50, "S11"), (80, "S12"), (110, "S21"), (140, "S22"), (190, "14"), (220, "24"), (250, "34")]


def _secu(p):
    W, H = 270, 130
    o = f'<rect x="4" y="8" width="{W - 8}" height="{H - 16}" stroke-dasharray="4 2.5"/>'
    for liste, y, a, b in ((_SECU_H, 8, 0, 8), (_SECU_B, H - 22, H - 8, H)):
        for x, n in liste:
            o += f'<rect x="{x - 11}" y="{y}" width="22" height="14"/>'
            if n:
                o += f'<path d="M{x} {a} V{b}"/>' + t(x, y + 9.8, n, 7.5, "bold")
    # alimentation : diode et protection thermique, puis logique ; A2 et S21 au commun, S11 après la protection
    o += ('<path d="M20 22 V46 H27 M27 42 V50 L34 46 Z M34 42 V50 M34 46 H40"/><rect x="40" y="42.5" width="15" height="7"/>'
          '<path d="M40 53 H43 L52 39 M55 46 H72 M62 46 V84 H50 V108"/>' + t(47.5, 38, "T", 6))
    o += '<path d="M20 108 V100 H110 V108 M66 100 V80 H72"/><circle cx="66" cy="100" r="1.2" fill="CC"/><circle cx="62" cy="46" r="1.2" fill="CC"/>'
    o += '<rect x="72" y="34" width="74" height="54"/>' + t(109, 60, T("Logique"), 8)
    o += '<path d="M80 22 V34 M110 22 V34 M140 22 V34 M80 88 V108 M140 88 V108"/>'
    for k, y in ((1, 46), (2, 74)):
        o += (f'<path d="M146 {y - 8} H157 V{y - 4} M146 {y + 8} H157 V{y + 4}"/><rect x="150" y="{y - 4}" width="14" height="8"/>'
              + t(169, y - 3, f"K{k}", 6.5, "bold") + f'<path d="M164 {y} H246" stroke-dasharray="2.5 2"/>')
    for x in (190, 220, 250):
        o += (f'<path d="M{x} 22 V38 M{x} 52 V66 M{x} 80 V108 M{x} 52 L{x - 8} 38.5 M{x} 80 L{x - 8} 66.5"/>')
    return W, H, o + t(25, 70, _esc(p.get("ref", ""), 12), 8.5, "bold")


add("relais_secu", "Relais de sécurité, arrêt d'urgence (type Preventa XPS-AF)", PROTECTIONS, func=_secu,
    pins=[(x, 0) for x, n in _SECU_H if n] + [(x, 130) for x, n in _SECU_B],
    params=[("ref", "Référence affichée", "XPS-AF", "texte")])


# ---------------------------------------------------------------- interrupteur-sectionneur général à poignée
def _qg(noms):
    def rang(p):
        return [n for n in noms if n != "N"] + ["N"] if "N" in noms and p.get("neutre") == "À droite" else list(noms)

    def f(p):
        xs = {n: 60 + 20 * k for k, n in enumerate(rang(p))}
        dern = max(xs.values())
        o = "".join(_pole(x, "bar_circle") for x in xs.values())
        o += (f'<path d="M12 20.5 H{dern - 4.5}" stroke-dasharray="4 2.5"/><path d="M13 5 L22 41.5 M4 9.2 L22 0.8"/>'
              '<circle cx="24.2" cy="46.4" r="4.4"/>')
        return dern + 20, 60, o

    def pins(p):
        r = rang(p)
        return [(60 + 20 * r.index(n), 0) for n in noms] + [(60 + 20 * r.index(n), 60) for n in noms]
    return f, pins


for _id, _nm, _c, _pn, _par in (
        ("inter_sect_3c", "Interrupteur-sectionneur général tripolaire à poignée (QG)", ("1", "3", "5"), "1 3 5 2 4 6", []),
        ("inter_sect_4c", "Interrupteur-sectionneur général tétrapolaire à poignée (QG)", ("N", "1", "3", "5"),
         "N 1 3 5 N 2 4 6", [_P_N])):
    _f, _pp = _qg(_c)
    _s = add(_id, _nm, PROTECTIONS, func=_f, pins=_pp({}), pin_names=_pn, params=_par)
    _s.pins_fn = _pp


# ---------------------------------------------------------------- repères de conducteurs (schéma unifilaire)
def _conducteurs(p):
    n = int(float(p.get("n", 0)))
    neutre, terre = p.get("neutre", "Non") == "Oui", p.get("pe", "Non") == "Oui"
    k = n + neutre + terre
    e = min(8, 30 / max(k, 1)) if neutre and k > 1 else 5       # écart plus grand quand il y a le point du neutre
    y = 20 + (k - 1) * e / 2
    o = '<path d="M10 0 V40"/>'
    for i in range(k):                                  # traits obliques : phases, puis neutre (point), puis terre (barre)
        yy = y - i * e
        o += f'<path d="M4 {yy + 5:g} L16 {yy - 5:g}"/>'
        if neutre and i == n:
            o += f'<circle cx="16" cy="{yy - 5:g}" r="1.9" fill="CC"/>'
        elif terre and i == k - 1:
            o += f'<path d="M14.1 {yy - 7.3:g} L17.9 {yy - 2.7:g}"/>'
    return 20, 40, o


_P_COND = lambda n, a, b: [("n", "Nombre de phases", n, 0, 4), ("neutre", "Neutre", a, ["Oui", "Non"]),
                           ("pe", "Conducteur de protection PE", b, ["Oui", "Non"])]
for _id, _nm, _v in (("cond_terre", "Repère de conducteur : terre (PE)", (0, "Non", "Oui")),
                     ("cond_neutre", "Repère de conducteur : neutre", (0, "Oui", "Non")),
                     ("cond_3", "Repère de conducteurs : trois conducteurs", (3, "Non", "Non")),
                     ("cond_3pe", "Repère de conducteurs : trois conducteurs + terre", (3, "Non", "Oui")),
                     ("cond_lnpe", "Repère de conducteurs : phase, neutre et terre", (1, "Oui", "Oui"))):
    add(_id, _nm, E, func=_conducteurs, params=_P_COND(*_v), pins=[(10, 0), (10, 40)])
_s = add("cond_nb", "Repère de conducteurs : nombre écrit", E, 20, 40, '<path d="M10 0 V40 M4 25 L16 15"/>',
         params=[("nb", "Nombre de conducteurs", "3", "texte")], pins=[(10, 0), (10, 40)])
_s.texts = lambda p: [(19, 12, str(p.get("nb", "")).strip()[:3], 8, True)]
