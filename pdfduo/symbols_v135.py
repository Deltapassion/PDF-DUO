"""Bibliothèques 1.3.5 : transformateurs à deux cercles (TBTS / TBTP), borne carrée seule, verrouillage mécanique
extensible, et classement des symboles électriques par famille (contacts, borniers, protections, alimentations)."""
from .i18n import T
from .symbols import CATEGORIES, SYMBOLS, add, t

TRI = "Électricité – triphasé / puissance"
CONTACTS = "Électricité – contacts et commande"
BORNIERS = "Électricité – borniers et plaques à bornes"
PROTECTIONS = "Électricité – protections"
SOURCES = "Électricité – alimentations et transformateurs"

# anciennes catégories (favoris enregistrés par une version précédente) -> nouvelles
RENAMED = {"Électricité – tableau / protection": PROTECTIONS}
LABELS = {"transfo_2c": "T1", "transfo_tbts": "T1", "transfo_tbtp": "T1", "borne_x": "X1"}


# ---------------------------------------------------------------- transformateurs : deux cercles qui se chevauchent
def _cercles(x, p):
    """Primaire en haut, secondaire en bas ; bornes à l'écartement des appareils bipolaires (20 unités)."""
    o = (f'<circle cx="{x}" cy="30" r="20"/><circle cx="{x}" cy="50" r="20"/>'
         f'<path d="M{x - 10} 0 V12.7 M{x + 10} 0 V12.7 M{x - 10} 67.3 V80 M{x + 10} 67.3 V80"/>')
    if str(p.get("u1", "")).strip():
        o += t(x, 24, _esc(p["u1"]), 7)
    if str(p.get("u2", "")).strip():
        o += t(x, 61.5, _esc(p["u2"]), 7)
    return o


def _esc(s):
    return str(s).strip().replace("&", "&amp;").replace("<", "&lt;")[:12]


def _transfo(p):
    return 60, 80, _cercles(30, p)


def _tbts(p):
    return 80, 80, _cercles(30, p)


def _tbtp(p):
    # une borne du secondaire et la masse (circuit magnétique) reliées à la terre
    return 100, 80, (_cercles(50, p)
                     + '<path d="M40 74 H20 V40 M32.7 40 H10 M10 32 V48 M6 35 V45 M2 38 V42"/>'
                       '<circle cx="20" cy="40" r="1.4" fill="CC"/><circle cx="40" cy="74" r="1.4" fill="CC"/>')


def _volts(u1, u2):
    return [("u1", "Tension au primaire", u1, "texte"), ("u2", "Tension au secondaire", u2, "texte")]


add("transfo_2c", "Transformateur (deux cercles)", SOURCES, func=_transfo, params=_volts("", ""),
    pins=[(20, 0), (40, 0), (20, 80), (40, 80)])
_s = add("transfo_tbts", "Transformateur de sécurité TBTS (secondaire isolé de la terre)", SOURCES, func=_tbts,
         params=_volts("230 V", "24 V"), pins=[(20, 0), (40, 0), (20, 80), (40, 80)])
_s.texts = lambda p: [(66, 62, T("TBTS"), 8, True)]
_s = add("transfo_tbtp", "Transformateur TBTP (secondaire relié à la terre)", SOURCES, func=_tbtp,
         params=_volts("230 V", "24 V"), pins=[(40, 0), (60, 0), (40, 80), (60, 80)])
_s.texts = lambda p: [(86, 62, T("TBTP"), 8, True)]


# ---------------------------------------------------------------- bornes carrées
_CARRE = '<path d="M{x} 0 V5 M{x} 15 V20"/><rect x="{a}" y="5" width="8" height="10"/><circle cx="{x}" cy="10" r="1.6"/>'


def _carre(x):
    return _CARRE.format(x=x, a=x - 4)


_b = add("borne_x", "Borne carrée seule (X1)", BORNIERS, 20, 20, _carre(10), pins=[(10, 0), (10, 20)],
         params=[("num", "Numéro de la borne", "", "texte")])
_b.texts = lambda p: [(17, 3.5, str(p.get("num", "")).strip()[:4], 7, False)] if str(p.get("num", "")).strip() else []


# ---------------------------------------------------------------- verrouillage mécanique : pointillés à la longueur voulue
def _verrou(p):
    L = max(40.0, float(p.get("long", 40)))
    c = L / 2
    return L, 20, (f'<path d="M{c - 6:g} 10 H0 M{c + 6:g} 10 H{L:g}" stroke-dasharray="3.5 2.5"/>'
                   f'<path d="M{c - 6:g} 5 H{c + 6:g} L{c:g} 15 Z"/>')


for _x in SYMBOLS:
    if _x.id == "verrou_meca":
        _x.func = _verrou
        _x.params = [("long", "Longueur (10 = 2,5 mm)", 40, 40, 1200)]
        _x.stretch = ("long", 40, 1200, 20)        # la poignée allonge les pointillés au lieu d'agrandir le dessin

# ---------------------------------------------------------------- classement par famille
_ORDRE = {
    CONTACTS: "contact_no contact_nf contact_am_1314 contact_no_2324 contact_nf_5152 contact_nf_6162 contact_f_9596 "
              "contact_f_9798 contact_f_9596f "
              "contact_f_9798f bp_no bp_nf au inter_manuel inter_uni contact_tempo contact_tempo_nf "
              "contact_tempo_repos contact_tempo_repos_nf bobine_travail bobine_repos",
    PROTECTIONS: "fusible disjoncteur sectionneur relais_therm sect_fus disj_moteur rt_puissance inter_sect_4c "
                 "inter_sect_3c relais_secu",
    BORNIERS: "borne_x bornier borne_seule borne jonction bornier_10 plaque_bornes plaque_etoile plaque_triangle "
              "barrette barrette_etoile",
    SOURCES: "alim_ln alim_lnpe alim_ln24 alim_24 reseau3 reseau3pe reseau3n phase_neutre source_ac source_dc pile transfo_2c transfo_tbts transfo_tbtp transfo transfo_cmd "
             "terre masse_elec",
}
# symboles utiles à deux endroits : ils restent aussi visibles dans l'autre famille
_AUSSI = {"terre": ["Électricité – schémas", BORNIERS], "masse_elec": ["Électricité – schémas"], "bobine_km": [CONTACTS],
          "bobine": [CONTACTS], "verrou_meca": [CONTACTS], "contact_tempo_repos": ["Électricité – domestique (schéma développé)"],
          "voyant_marche": [CONTACTS], "relais_secu": [TRI], "inter_sect_3c": [TRI], "inter_sect_4c": [TRI],
          "contact_mn": [CONTACTS]}


def classer():
    """Appelé quand toutes les bibliothèques sont chargées (les bornes par défaut dépendent de l'ancien classement)."""
    by = {s.id: s for s in SYMBOLS}
    for s in SYMBOLS:
        s.cat = RENAMED.get(s.cat, s.cat)
        s.also = _AUSSI.get(s.id, []) + list(s.aussi)
    first = []
    for cat, ids in _ORDRE.items():
        for i in ids.split():
            by[i].cat = cat
            first.append(by[i])
    done = {s.id for s in first}
    SYMBOLS[:] = first + [s for s in SYMBOLS if s.id not in done]
    cats = [RENAMED.get(c, c) for c in CATEGORIES]
    fam = [CONTACTS, BORNIERS, PROTECTIONS, SOURCES]
    rest = [c for c in cats if c not in fam]
    k = rest.index("Électricité – schémas") + 1
    rest.remove(TRI)
    rest[k:k] = [TRI] + fam
    CATEGORIES[:] = rest
