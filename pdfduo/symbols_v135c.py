"""Bibliothèques 1.3.5 (suite) : robotique entièrement raccordable (cartes, capteurs, accessoires), carte support ESP32,
cartes relais, écran tactile ; contacts de relais thermique (bilame et version F) ; réseaux triphasés à bornes rondes.
Dessins originaux, sans marque ni logo. Les anciens dessins sans bornes restent lisibles dans les documents déjà faits,
mais ne sont plus proposés dans la bibliothèque : une version raccordable les remplace."""
import math

from .symbols import SYMBOLS, add, t
from .symbols_v134 import (AUT, ROB, SCALES, _antenna, _button, _seg7, _usbc, circ, line, pin_color, pinout_board, rect, tx)

CONTACTS = "Électricité – contacts et commande"
SOURCES = "Électricité – alimentations et transformateurs"
LABELS = {"contact_f_9596f": "F1", "contact_f_9798f": "F1", "reseau3pe": ""}
_ID = {s.id: s for s in SYMBOLS}


def _esc(s, n=16):
    return str(s).strip().replace("&", "&amp;").replace("<", "&lt;")[:n]


# ================================================================= contacts de relais thermique
# Dessin horizontal ; tourné à la verticale, la commande thermique est à gauche du contact.
_NO = '<path d="M0 10 H14 M26 10 H40 M26 10 L12 17"/>'
_NF = '<path d="M0 10 H14 V3 M26 10 H40 M26 10 L12 3.5"/>'
_BILAME = '<path d="M10 37 H15 V28 H23 V37 H28"/>'                     # _⊓_ : la bosse est tournée vers le contact
_F = '<path d="M19 26 V38 M19 31 H24 M19 38 H27"/>'                      # lettre F couchée au bout de la commande


def _therm(nf, forme):
    y, bas = (6.8 if nf else 13.5), (28 if forme is _BILAME else 26)
    return (_NF if nf else _NO) + f'<path d="M19 {y} V{bas}" stroke-dasharray="2.6 2.2"/>' + forme


for _sid, _nf in (("contact_f_9596", True), ("contact_f_9798", False)):
    _ID[_sid].body = _therm(_nf, _BILAME)
add("contact_f_9596f", "Contact du relais thermique, commande F (NF 95-96)", CONTACTS, 40, 40, _therm(True, _F),
    pins=[(0, 10), (40, 10)], pin_names="95 96")
add("contact_f_9798f", "Contact du relais thermique, commande F (NO 97-98)", CONTACTS, 40, 40, _therm(False, _F),
    pins=[(0, 10), (40, 10)], pin_names="97 98")


# ================================================================= réseaux triphasés : bornes rondes et tension
def _reseau(noms):
    larg = 20 * len(noms)

    def rang(p):
        if "N" in noms and p.get("neutre") == "À gauche":
            return ["N"] + [n for n in noms if n != "N"]
        return list(noms)

    def f(p):
        o = t(larg / 2, 6, _esc(p.get("u", ""), 18), 6) if str(p.get("u", "")).strip() else ""
        for k, n in enumerate(rang(p)):
            x = 10 + 20 * k
            o += t(x, 15.5, n, 7, "bold") + f'<circle cx="{x}" cy="22" r="3"/><path d="M{x} 25 V40"/>'
        return larg, 40, o

    def pins(p):
        r = rang(p)
        return [(10 + 20 * r.index(n), 40) for n in noms]
    return f, pins


_P_N = ("neutre", "Position du neutre", "À droite", ["À gauche", "À droite"])
add("reseau3pe", "Réseau triphasé L1 L2 L3 PE", SOURCES)
for _sid, _noms, _u in (("reseau3", ("L1", "L2", "L3"), "3 ~ 400 V"), ("reseau3pe", ("L1", "L2", "L3", "PE"), "3 ~ 400 V"),
                        ("reseau3n", ("L1", "L2", "L3", "N", "PE"), "3 ~ 230 / 400 V")):
    _s = next(s for s in SYMBOLS if s.id == _sid)
    _s.func, _s.pins_fn = _reseau(_noms)
    _s.params = [("u", "Tension du réseau", _u, "texte")] + ([_P_N] if "N" in _noms else [])
    _s.pins = _s.pins_fn({})


# ================================================================= étiquettes de bornes des modules
_SIG = ("#1565c0", "#ef6c00", "#2e7d32", "#8e24aa", "#00838f", "#ad1457", "#5d4037", "#f9a825")
_PLUS = {"VCC", "+", "5V", "3V3", "VDD", "V+", "M+", "VIN", "+5V", "JD-VCC", "MG+", "MD+", "DC+", "BAT+", "VM", "3V"}
_MOINS = {"GND", "−", "VSS", "M−", "MG−", "MD−", "DC−", "BAT−", "K"}


def _couleurs(lab, k, passif=False):
    """(couleur du fil de sortie, fond de l'étiquette, texte)."""
    if passif:
        return "#757575", "#eceff1", "#000000"
    if lab in _PLUS:
        return "#d32f2f", "#d32f2f", "#ffffff"
    if lab in _MOINS:
        return "#212121", "#212121", "#ffffff"
    c = _SIG[k % len(_SIG)]
    return c, "#fff59d", "#000000"


def _etiquette(cx, cy, w, h, lab, bg, fg, debout=False):
    o = rect(round(cx - w / 2, 2), round(cy - h / 2, 2), w, h, bg, "#000000", 0.4, 1.2)
    if debout:
        s = min(6, (h - 3) / max(1, len(lab)) / 0.62)
        return o + tx(round(cx + s * 0.36, 2), cy, lab, round(s, 2), fg, rot=-90)
    s = min(7, (w - 1.6) / max(1, len(lab)) / 0.64)
    return o + tx(cx, round(cy + s * 0.36, 2), lab, round(s, 2), fg)


def _haut10(v):
    return int(math.ceil((v - 1e-6) / 10.0) * 10)


def brancher(vieux, k=1.5, bas=(), haut=(), gauche=(), droite=(), pas=20, passif=False, sans=(), nom=None, sid=None,
             corps=None, cat=ROB, larg=None, echelle=1.0, fils=None):
    """Fabrique la version raccordable d'un dessin : chaque patte est reliée à une étiquette, au bord, sur la grille.
    bas / haut / gauche / droite : liste de (nom, x, y) dans le dessin d'origine ; k : agrandissement du dessin."""
    old = _ID.get(vieux)
    src = corps or old.geometry
    w0, h0, _ = src(old.defaults() if old else {})
    w, h = w0 * k, h0 * k
    tw = 24 if any(len(b[0]) > 3 for b in list(gauche) + list(droite)) else 18
    mg, md = (tw + 12 if gauche else 0), (tw + 12 if droite else 0)
    mg, md = _haut10(mg), _haut10(md)
    debout = pas < 20 and any(len(b[0]) > 2 for b in list(bas) + list(haut))
    eh = 22 if debout else 9
    mh, mb = (_haut10(eh + 9) if haut else 0), (_haut10(eh + 9) if bas else 0)
    n = max(len(bas), len(haut))
    wi = _haut10(max(w, n * pas, larg or 0))
    hi = _haut10(max(h, 10 * max(len(gauche), len(droite))))
    W, H = mg + wi + md, mh + hi + mb
    if n and (wi // 10 - n * pas // 10) % 2 and pas == 10:
        wi += 10
        W += 10
    ox, oy = mg + (wi - w) / 2, mh + (hi - h) / 2
    pins, traits, etiq = [], "", ""

    def rangees(liste, c, lim0, lim1, p):
        """Positions sur la grille, dans l'ordre, au plus près des pattes."""
        moy = sum(c) / len(c)
        d = round((moy - (len(c) - 1) * p / 2) / 10) * 10
        lo, hi2 = _haut10(lim0 + p / 2 - 0.1), int((lim1 - p / 2) // 10 * 10)
        d = max(lo, min(d, hi2 - (len(c) - 1) * p))
        return [max(lo, d) + i * p for i in range(len(c))]
    for liste, bord in ((bas, H), (haut, 0)):
        if not liste:
            continue
        s = 1 if bord else -1
        xs = rangees(liste, [ox + x * k for _, x, _ in liste], mg, mg + wi, pas)
        for i, ((lab, x, y), px) in enumerate(zip(liste, xs)):
            col, bg, fg = _couleurs(lab, i, passif)
            col = (fils or {}).get(lab, col)
            y1 = bord - s * (eh + 8)
            traits += (f'<path d="M{ox + x * k:.1f} {oy + y * k:.1f} V{y1 - s * 0.5:.1f} L{px} {bord - s * (eh + 3):.1f} V{bord}" '
                       f'stroke="{col}" stroke-width="1.5" fill="none"/>')
            etiq += _etiquette(px, bord - s * (eh / 2 + 2.5), pas - 1, eh, lab, bg, fg, debout)
            pins.append((px, bord))
    for liste, bord in ((gauche, 0), (droite, W)):
        if not liste:
            continue
        s = 1 if bord else -1
        ys = rangees(liste, [oy + y * k for _, _, y in liste], mh, mh + hi, 10)
        for i, ((lab, x, y), py) in enumerate(zip(liste, ys)):
            col, bg, fg = _couleurs(lab, i, passif)
            col = (fils or {}).get(lab, col)
            traits += (f'<path d="M{ox + x * k:.1f} {oy + y * k:.1f} H{bord - s * (tw + 9):.1f} L{bord - s * (tw + 3):.1f} {py} H{bord}" '
                       f'stroke="{col}" stroke-width="1.5" fill="none"/>')
            etiq += _etiquette(bord - s * (tw / 2 + 2.5), py, tw, 8.6, lab, bg, fg)
            pins.append((bord, py))

    def f(p):
        b = src(p)[2]
        for x in sans:
            b = b.replace(x() if callable(x) else x, "")
        return W, H, f'<g transform="translate({ox:.2f} {oy:.2f}) scale({k})">{b}</g>' + traits + etiq
    s = add(sid or vieux + "_b", nom or old.name, cat, func=f, pins=pins, params=list(old.params) if old else None)
    SCALES[s.id] = echelle
    if old is not None:
        old.hidden = True
    return s


def _rang(labs, x, y, dx=0.0, dy=0.0):
    return [(lab, x + i * dx, y + i * dy) for i, lab in enumerate(labs)]


# ================================================================= capteurs et accessoires
brancher("rob_potentiometre", 1.3, bas=_rang(("VCC", "OUT", "GND"), 12, 48, 8))
brancher("rob_ldr", 1.3, bas=_rang(("1", "2"), 11, 48, 8), passif=True)
brancher("rob_ultrason", 1.5, bas=_rang(("VCC", "TRIG", "ECHO", "GND"), 34, 44, 4))
brancher("rob_servo", 1.5, droite=[("SIG", 57.5, 40), ("5V", 56, 42), ("GND", 54, 44)],
         fils={"SIG": "#ff9800", "5V": "#e53935", "GND": "#6d4c41"})
brancher("rob_motoreducteur", 1.4, gauche=[("M+", 5, 21), ("M−", 5, 29)])
brancher("rob_relais", 1.6, gauche=_rang(("IN", "VCC", "GND"), 6, 14, 0, 5), droite=_rang(("NO", "COM", "NC"), 50, 12, 0, 7))
brancher("rob_pir", 1.4, bas=_rang(("VCC", "OUT", "GND"), 19, 45, 6))
brancher("rob_dht", 1.3, bas=_rang(("VCC", "DATA", "NC", "GND"), 12, 48, 6))
brancher("rob_dht22", 1.3, bas=_rang(("VCC", "DATA", "NC", "GND"), 12, 58, 6))
brancher("rob_lcd", 1.9, pas=10, haut=_rang(("VSS", "VDD", "V0", "RS", "RW", "E", "D0", "D1", "D2", "D3", "D4", "D5", "D6", "D7",
                                            "A", "K"), 10, 4.5, 2.54))
brancher("rob_oled", 1.5, haut=_rang(("GND", "VCC", "SCL", "SDA"), 19, 4, 4))
brancher("rob_buzzer", 1.3, bas=[("+", 16, 48), ("−", 24, 44)])
brancher("rob_buzzer_passif", 1.3, bas=[("SIG", 16, 48), ("GND", 24, 48)])
brancher("rob_feu", 1.6, droite=[("R", 66, 11), ("J", 66, 13), ("V", 66, 15), ("GND", 66, 17)],
         fils={"R": "#e53935", "J": "#f9a825", "V": "#43a047"})
brancher("rob_joystick", 1.5, gauche=_rang(("GND", "+5V", "VRx", "VRy", "SW"), 6, 8, 0, 4))
brancher("rob_humidite_sol", 1.2, haut=_rang(("VCC", "GND", "SIG"), 9, 8, 6))
brancher("rob_suiveur", 1.6, droite=_rang(("VCC", "GND", "OUT"), 40, 8, 0, 4))
brancher("rob_bluetooth", 1.7, droite=_rang(("STATE", "RXD", "TXD", "GND", "VCC", "EN"), 52, 6, 0, 3.6))
brancher("rob_pile9v", 1.3, droite=[("+", 43, 5.6), ("−", 45.5, 9.8)])
brancher("rob_robot", 1.5, bas=[("MG+", 24, 48), ("MG−", 28, 48), ("MD+", 62, 48), ("MD−", 66, 48)])
brancher("rob_led", 1.2, bas=[("+", 11, 55), ("−", 19, 50)])
brancher("rob_sensehat", 1.8, pas=20, haut=_rang(("3V3", "5V", "GND", "SDA", "SCL", "GP23", "GP24", "GP25"), 11, 6.5, 6.4))
brancher("rob_pas_a_pas", 1.5, droite=_rang(("A", "B", "C", "D", "5V"), 86, 46, 0, 3.6),
         fils={"A": "#1e88e5", "B": "#f06292", "C": "#fdd835", "D": "#ff9800"})
brancher("rob_uln2003", 1.8, gauche=_rang(("IN1", "IN2", "IN3", "IN4"), 6, 12, 0, 8), bas=[("−", 14, 50), ("+", 23, 50)],
         droite=_rang(("A", "B", "C", "D", "5V"), 72, 35.5, 0, 2.2))
brancher("rob_moteur_cc", 1.3, droite=[("M+", 87.5, 17), ("M−", 87.5, 43)])
brancher("rob_led_rgb", 1.3, bas=[("R", 12, 54), ("−", 18, 58), ("G", 24, 54), ("B", 30, 54)],
         fils={"R": "#e53935", "G": "#43a047", "B": "#1e88e5"},
         sans=(tx(12, 61, "R", 5, "#e53935"), tx(18, 64, "−", 5, "#000000"), tx(24, 61, "G", 5, "#43a047"), tx(30, 61, "B", 5, "#1e88e5")))
brancher("rob_ir_recepteur", 1.5, bas=_rang(("GND", "VCC", "OUT"), 17, 42, 8), sans=(tx(25, 49, "− + S", 4.4, "#000000", "normal"),))
brancher("rob_clavier", 1.3, pas=10, bas=_rang(("L1", "L2", "L3", "L4", "C1", "C2", "C3", "C4"), 26, 96, 2.6))
brancher("rob_rfid", 1.6, bas=_rang(("SDA", "SCK", "MOSI", "MISO", "IRQ", "GND", "RST", "3V3"), 10, 61, 6.3))
brancher("rob_mpu6050", 2.0, bas=_rang(("VCC", "GND", "SCL", "SDA", "XDA", "XCL", "AD0", "INT"), 8, 37, 6.2))
brancher("rob_alim_breadboard", 1.5, gauche=[("DC+", 5, 26), ("DC−", 5, 32)],
         bas=[("5V", 71, 51), ("GND", 74, 51), ("3V3", 77, 51), ("GND", 80, 51)],
         sans=(lambda: tx(60, 58, _T("+ − sur la plaque"), 3.4, "#000000", "normal"),))
brancher("rob_inclinaison", 1.2, bas=_rang(("1", "2"), 11, 58, 8), passif=True)
brancher("rob_transistor", 1.3, bas=_rang(("E", "B", "C"), 9, 52, 6), passif=True,
         sans=(tx(9, 58, "E", 5, "#000000"), tx(15, 58, "B", 5, "#000000"), tx(21, 58, "C", 5, "#000000")))


def _microbit(p):
    b = _ID["rob_microbit"].body
    i = b.index('<path d="M4 44 H66 V52')
    b = b[:i] + rect(4, 44, 62, 8, "#c8a43c", "#8d6e00", 0.6)
    b += "".join(rect(6 + 12.3 * i, 44, 9, 8, "#e0c060", "#8d6e00", 0.6, 2) + tx(10.5 + 12.3 * i, 50, s, 3.6)
                 for i, s in enumerate(("0", "1", "2", "3V", "GND")))
    return 70, 56, b


brancher("rob_microbit", 1.6, bas=_rang(("0", "1", "2", "3V", "GND"), 10.5, 51.5, 12.3), corps=_microbit)


# ---- composants dont les pattes sont dans l'axe
def _remplace(vieux, f, pins, **kw):
    old = _ID[vieux]
    old.hidden = True
    return add(vieux + "_b", old.name, ROB, func=f, pins=pins, params=list(old.params), **kw)


def _bouton(p):
    b = _ID["rob_bouton"].body
    return 40, 40, b.replace("V2 M30 8 V2 M10 32 V38 M30 32 V38", "V0 M30 8 V0 M10 32 V40 M30 32 V40")


_remplace("rob_bouton", _bouton, [(10, 0), (30, 0), (10, 40), (30, 40)], pin_names="1 3 2 4")


def _resistance(p):
    w, h, b = _ID["rob_resistance"].geometry(p)
    return 70, 30, f'<g transform="translate(0 -2)">{b.replace("M2 12 H14 M56 12 H68", "M0 12 H14 M56 12 H70")}</g>'


_remplace("rob_resistance", _resistance, [(0, 10), (70, 10)])
_remplace("rob_diode", lambda p: (70, 20, line(0, 10, 4, 10, "#9e9e9e", 1.4) + line(66, 10, 70, 10, "#9e9e9e", 1.4)
                                  + _ID["rob_diode"].body), [(0, 10), (70, 10)], pin_names="A K")


def _dupont(p):
    o = ""
    for i, c in enumerate(("#e53935", "#212121", "#fdd835", "#1e88e5", "#43a047")):
        y = 10 + 10 * i
        o += (f'<path d="M10 {y} C40 {y - 7} 70 {y + 7} 100 {y}" stroke="{c}" stroke-width="2" fill="none"/>'
              + rect(2, y - 2.5, 11, 5, "#212121") + rect(97, y - 2.5, 11, 5, "#212121")
              + line(0, y, 3, y, "#c9a227", 1.6) + line(107, y, 110, y, "#c9a227", 1.6))
    return 110, 60, o


_remplace("rob_dupont", _dupont, [(x, 10 + 10 * i) for i in range(5) for x in (0, 110)])


# ---- afficheurs 7 segments : brochage réel, broches en haut et en bas
brancher("rob_7seg1", 1.4, pas=20, corps=lambda p: (50, 56, rect(6, 2, 38, 52, "#212121", "#000000", 0.8, 2)
                                                  + _seg7(13, 9, 1.0, letters=True)),
         haut=_rang(("G", "F", "COM", "A", "B"), 12, 3, 6.5), bas=_rang(("E", "D", "COM", "C", "DP"), 12, 53, 6.5), passif=True)
brancher("rob_7seg4", 1.4, pas=20, corps=lambda p: (120, 48, rect(4, 2, 112, 44, "#212121", "#000000", 0.8, 2)
                                                  + "".join(_seg7(12 + k * 26, 7, 0.95) for k in range(4))),
         haut=_rang(("D1", "A", "F", "D2", "D3", "B"), 25, 3, 14), bas=_rang(("E", "D", "DP", "C", "G", "D4"), 25, 45, 14),
         passif=True)


# ---- plaque d'essai : chaque trou se raccorde
_COLS = 30


def _plaque(p):
    W, H = 10 * _COLS + 40, 200
    o = rect(2, 2, W - 4, H - 4, "#fafafa", "#9e9e9e", 1, 3)
    for y, c in ((14, "#e53935"), (36, "#1e88e5"), (164, "#e53935"), (186, "#1e88e5")):
        o += line(14, y, W - 14, y, c, 0.9)
    o += rect(4, 96, W - 8, 8, "#e0e0e0")
    d = "".join(f"M{x - 1.7} {y - 1.7} h3.4 v3.4 h-3.4 Z " for x, y in _trous(p))
    o += f'<path d="{d}" fill="#616161" stroke="none"/>'
    for i in range(0, _COLS, 5):
        n = i + 1 if i == 0 else i
        x = 20 + 10 * (n - 1)
        o += tx(x, 44.5, n, 4.6, "#757575", "normal") + tx(x, 159, n, 4.6, "#757575", "normal")
    for j, c in enumerate("abcde"):
        o += tx(10, 151.8 - 10 * j, c, 5, "#757575", "normal") + tx(10, 91.8 - 10 * j, "fghij"[j], 5, "#757575", "normal")
    for y, c, col in ((21.8, "+", "#e53935"), (31.8, "−", "#1e88e5"), (171.8, "+", "#e53935"), (181.8, "−", "#1e88e5")):
        o += tx(9, y, c, 7, col) + tx(W - 9, y, c, 7, col)
    return W, H, o


def _trous(p):
    ys = [20, 30] + [50 + 10 * j for j in range(5)] + [110 + 10 * j for j in range(5)] + [170, 180]
    return [(20 + 10 * i, y) for y in ys for i in range(_COLS)]


_s = _remplace("rob_breadboard", _plaque, _trous(None))
_s.passant = True                       # les fils passent au-dessus des trous


# ================================================================= cartes avec brochage
def _body_uno(x0, y0, x1, y1, ys):
    w, cx, c = x1 - x0, (x0 + x1) / 2, "#00838f"
    o = rect(x0, y0 + 6, w, y1 - y0 - 6, c, "#004d40", 1, 4)
    o += rect(x0 + 14, y0 - 6, 30, 30, "#bdbdbd", "#616161", 0.8, 1) + tx(x0 + 29, y0 + 12, "USB", 5, "#424242", "normal")
    o += rect(x1 - 38, y0 - 4, 24, 34, "#212121", "#000000", 0.8, 2) + tx(x1 - 26, y0 + 15, "7-12 V", 4.6, "#ffffff", "normal")
    for x in (x0 + 5, x1 - 5):
        o += rect(x - 4.5, ys[0] - 6, 9, ys[-1] - ys[0] + 12, "#212121", rx=1)
    o += rect(cx - 13, ys[6], 26, 78, "#212121", "#000000", 0.6, 1.5) + tx(cx + 2.4, ys[6] + 39, "ATmega328P", 6.4, "#bdbdbd", "normal", rot=-90)
    o += rect(cx - 8, ys[2] - 4, 16, 16, "#263238", rx=1) + _button(cx + 26, ys[1], "RESET")
    o += tx(cx, ys[5] - 4, "UNO", 13, "#ffffff")
    o += tx(x0 + 16, ys[4], "POWER", 5, "#ffffff", rot=-90) + tx(x0 + 16, ys[14], "ANALOG IN", 5, "#ffffff", rot=-90)
    o += tx(x1 - 13, ys[9], "DIGITAL (PWM ~)", 5, "#ffffff", rot=-90)
    for k, (lab, col) in enumerate((("ON", "#66bb6a"), ("L", "#ffb74d"), ("TX", "#fff176"), ("RX", "#fff176"))):
        o += rect(cx + 20, ys[4] + k * 8, 5, 3, col) + tx(cx + 32, ys[4] + 3 + k * 8, lab, 4, "#ffffff", "normal")
    return o


def _carte(vieux, sid, *a, **k):
    if vieux:
        _ID[vieux].hidden = True
    return pinout_board(sid, *a, **k)


_carte("rob_uno", "rob_uno_b", "Carte Arduino Uno avec brochage (toutes les broches)",
       [None, None, None, "NC", "IOREF", "RESET", "3V3", "5V", "GND", "GND", "VIN", None, "A0", "A1", "A2", "A3", "A4", "A5"],
       ["SCL", "SDA", "AREF", "GND", "D13", "D12", "~D11", "~D10", "~D9", "D8", "D7", "~D6", "~D5", "D4", "~D3", "D2", "TX 1", "RX 0"],
       _body_uno, gpio=("#80cbc4", "#000000"), tagw=26, board_w=130, top=60, bottom=30)


def _body_nano(x0, y0, x1, y1, ys):
    w, cx = x1 - x0, (x0 + x1) / 2
    o = rect(x0, y0 + 6, w, y1 - y0 - 6, "#1565c0", "#0d47a1", 1, 3)
    o += rect(cx - 11, y0 - 4, 22, 18, "#bdbdbd", "#616161", 0.8, 1) + tx(cx, y0 + 8, "USB", 4.6, "#424242", "normal")
    o += f'<g transform="rotate(45 {cx} {ys[5]})">' + rect(cx - 13, ys[5] - 13, 26, 26, "#212121", "#000000", 0.6, 1) + "</g>"
    o += tx(cx, ys[5] + 2, "ATmega328P", 4.4, "#bdbdbd", "normal") + tx(cx, ys[9] + 4, "NANO", 10, "#ffffff") + _button(cx, ys[12], "RESET")
    return o


_carte(None, "rob_nano", "Carte Arduino Nano avec brochage (2 × 15 broches)",
       ["D13", "3V3", "AREF", "A0", "A1", "A2", "A3", "A4", "A5", "A6", "A7", "5V", "RST", "GND", "VIN"],
       ["D12", "~D11", "~D10", "~D9", "D8", "D7", "~D6", "~D5", "D4", "~D3", "D2", "GND", "RST", "RX0", "TX1"],
       _body_nano, gpio=("#80cbc4", "#000000"), tagw=24, board_w=90, top=50, bottom=30)


def _body_rpi(x0, y0, x1, y1, ys):
    w, cx, g = x1 - x0, (x0 + x1) / 2, "#2e7d32"
    o = rect(x0, y0 + 6, w, y1 - y0 - 6, g, "#1b5e20", 1, 6)
    for x, y in ((x0 + 9, y0 + 15), (x1 - 9, y0 + 15), (x0 + 9, y1 - 60), (x1 - 9, y1 - 60)):
        o += circ(x, y, 4, "#ffffff", "#c9a227", 1)
    o += tx(cx, y0 + 18, "GPIO", 7, "#ffffff")
    for i, y in enumerate(ys):                                     # pistes jusqu'au connecteur 2 × 20
        o += line(x0 + 5, y, cx - 5, y, "#66bb6a", 0.7) + line(cx + 5, y, x1 - 5, y, "#66bb6a", 0.7)
    o += rect(cx - 11, ys[0] - 7, 22, ys[-1] - ys[0] + 14, "#212121", "#000000", 0.6, 1)
    for i, y in enumerate(ys):
        o += circ(cx - 5, y, 2.6, "#ffd54f", "#8d6e00", 0.5) + circ(cx + 5, y, 2.6, "#ffd54f", "#8d6e00", 0.5)
        if i % 2 == 0 or i == 19:
            o += tx(cx - 17, y - 1, 2 * i + 1, 4.4, "#ffffff", "normal") + tx(cx + 17, y - 1, 2 * i + 2, 4.4, "#ffffff", "normal")
    yb = ys[-1] + 18
    o += rect(cx - 40, yb, 30, 30, "#bdbdbd", "#757575", 0.8, 2) + tx(cx - 25, yb + 17, "CPU", 6, "#424242")
    o += rect(cx - 2, yb + 4, 22, 22, "#212121", rx=1) + tx(cx + 9, yb + 17, "RAM", 5, "#9e9e9e", "normal")
    for x, lab, col in ((x0 + 8, "USB 2", "#cfd8dc"), (cx - 18, "USB 3", "#90caf9"), (x1 - 44, "RJ45", "#e0e0e0")):
        o += rect(x, y1 - 30, 36, 34, col, "#78909c", 0.8, 1) + tx(x + 18, y1 - 10, lab, 6, "#263238")
    return o


_carte("rob_rpi", "rob_rpi_b", "Carte Raspberry Pi 4 / 5 avec brochage (GPIO 40 broches)",
       ["3V3", "GPIO2", "GPIO3", "GPIO4", "GND", "GPIO17", "GPIO27", "GPIO22", "3V3", "GPIO10", "GPIO9", "GPIO11", "GND", "ID_SD",
        "GPIO5", "GPIO6", "GPIO13", "GPIO19", "GPIO26", "GND"],
       ["5V", "5V", "GND", "GPIO14", "GPIO15", "GPIO18", "GND", "GPIO23", "GPIO24", "GND", "GPIO25", "GPIO8", "GPIO7", "ID_SC",
        "GND", "GPIO12", "GND", "GPIO16", "GPIO20", "GPIO21"],
       _body_rpi, gpio=("#a5d6a7", "#000000"), tagw=32, board_w=136, top=60, bottom=96)
for _v in ("rob_pico", "rob_esp32"):
    _ID[_v].hidden = True               # remplacées depuis la 1.3.4 par les cartes avec brochage
for _x, _n in (("rob_esp32_devkit", "Carte ESP32 DevKit 30 broches avec brochage (2 × 15 broches)"),):
    _ID[_x].name = _n


def _body_c5(x0, y0, x1, y1, ys):
    w, cx = x1 - x0, (x0 + x1) / 2
    o = rect(x0, y0, w, y1 - y0, "#1c1c1c", "#000000", 1, 4)
    mx, mw = x0 + 14, w - 28
    o += rect(mx, y0 - 14, mw, 82, "#263238", "#000000", 0.6, 2) + _antenna(mx + 4, y0 - 12, mw - 8)
    o += rect(mx + 3, y0 + 8, mw - 6, 56, "#cfd8dc", "#78909c", 0.6, 1.5)
    o += tx(cx, y0 + 28, "ESP32-C5", 8.5, "#37474f") + tx(cx, y0 + 39, "WROOM-1", 6, "#37474f", "normal")
    o += tx(cx, y0 + 52, "Wi-Fi 6 · BLE · Zigbee", 4.2, "#546e7a", "normal")
    o += rect(cx - 8, y0 + 84, 16, 16, "#212121", "#424242", 0.5, 1)
    o += _button(x0 + 20, y1 - 44, "RST") + _button(x1 - 20, y1 - 44, "BOOT")
    o += rect(cx - 9, y1 - 40, 18, 10, "#fff8e1", "#9e9e9e", 0.6, 1) + tx(cx, y1 - 43, "BAT", 4, "#ffffff", "normal")
    o += rect(cx - 4, y1 - 24, 8, 8, "#fafafa", "#9e9e9e", 0.5, 1) + circ(cx, y1 - 20, 2.4, "#e040fb")
    return o + _usbc(cx - 22, y1 - 10, "USB") + _usbc(cx + 22, y1 - 10, "UART")


_carte(None, "rob_esp32c5", "Carte ESP32-C5 avec brochage (2 × 16 broches)",
       ["3V3", "RST", "GPIO2", "GPIO3", "GPIO0", "GPIO1", "GPIO6", "GPIO7", "GPIO8", "GPIO9", "GPIO10", "GPIO26", "GPIO25", "5V",
        "GND", "VBAT"],
       ["GND", "TX 11", "RX 12", "GPIO24", "GPIO23", "GPIO15", "GPIO27", "GPIO4", "GPIO5", "NC", "GPIO28", "GND", "GPIO14",
        "GPIO13", "GND", "VBAT"],
       _body_c5, gpio=("#a5d6a7", "#000000"), tagw=32, board_w=96, top=60, bottom=60)


def _body_595(x0, y0, x1, y1, ys):
    cx = (x0 + x1) / 2
    return (rect(x0 + 8, ys[0] - 12, x1 - x0 - 16, ys[-1] - ys[0] + 24, "#212121", "#000000", 1, 2)
            + f'<path d="M{cx - 6} {ys[0] - 12} a6 6 0 0 0 12 0" fill="#616161" stroke="none"/>'
            + tx(cx + 3, (ys[0] + ys[-1]) / 2, "74HC595", 8, "#bdbdbd", rot=-90)
            + "".join(tx(x0 + 14, y + 1.6, k + 1, 4.4, "#9e9e9e", "normal") + tx(x1 - 14, y + 1.6, 16 - k, 4.4, "#9e9e9e", "normal")
                      for k, y in enumerate(ys)))


_carte("rob_74hc595", "rob_74hc595_b", _ID["rob_74hc595"].name,
       ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "GND"], ["VCC", "Q0", "DS", "OE", "ST_CP", "SH_CP", "MR", "Q7'"],
       _body_595, gpio=("#fff59d", "#000000"), tagw=24, board_w=60, top=20, bottom=20, scale=1.0)


# ================================================================= carte support ESP32 (S V G par broche)
_SUP30 = (("D23", "D22", "TX0", "RX0", "D21", "D19", "D18", "D5", "TX2", "RX2", "D4", "D2", "D15"),
          ("EN", "VP", "VN", "D34", "D35", "D32", "D33", "D25", "D26", "D27", "D14", "D12", "D13"))
_SUP38 = (("P23", "P22", "TX", "RX", "P21", "P19", "P18", "P5", "P17", "P16", "P4", "P0", "P2", "P15", "SD1", "SD0", "CLK"),
          ("EN", "SVP", "SVN", "P34", "P35", "P32", "P33", "P25", "P26", "P27", "P14", "P12", "P13", "SD2", "SD3", "CMD", "5V"))
_SUP_D = ("TX", "RX", "D22", "D21", "VCC", "GND", "5V", "5V", "3V3", "3V3", "GND", "GND")
_SVG = (("S", "#fdd835", "#000000"), ("V", "#e53935", "#ffffff"), ("G", "#212121", "#ffffff"))


def _sup_n(p):
    return _SUP38 if str(p.get("broches", "30")).startswith("38") else _SUP30


def _support(p):
    hauts, bas = _sup_n(p)
    n = len(hauts)
    L, W, H = 30 * n + 10, 30 * n + 130, 220
    o = rect(4, 8, W - 32, H - 16, "#4a148c", "#311b92", 1, 6)
    for x, y in ((14, 110), (W - 40, 18), (W - 40, H - 18)):
        o += circ(x, y, 5, "#ffffff", "#c9a227", 1)
    for liste, bord, s in ((hauts, 0, 1), (bas, H, -1)):
        for i, lab in enumerate(liste):
            x = 10 + 30 * i
            for j, (c, bg, fg) in enumerate(_SVG):
                px = x + 10 * j
                o += line(px, bord, px, bord + s * 14, "#9e9e9e", 1.2)
                o += rect(px - 4.6, (12 if s > 0 else H - 24), 9.2, 12, bg, "#000000", 0.4, 0.8)
                o += tx(px, (20.3 if s > 0 else H - 15.7), c, 6.4, fg)
            y = 26 if s > 0 else H - 35
            o += rect(x - 4.6, y, 29.2, 9, "#fff59d", "#000000", 0.4, 1.2) + tx(x + 10, y + 6.6, lab, 6.4)
    # supports femelles où s'enfiche la carte
    m = n + 2
    xa, xb = 24, L - 24
    for y in (62, H - 62):
        o += rect(xa, y - 5, xb - xa, 10, "#fdd835", "#b28704", 0.6, 1)
        o += "".join(rect(round(xa + (xb - xa) * (i + 0.5) / m - 2, 2), y - 2, 4, 4, "#5d4037") for i in range(m))
    o += rect(xa + 6, 72, xb - xa - 12, H - 144, "none", "#ce93d8", 0.9, 3).replace('stroke-width="0.9"', 'stroke-width="0.9" stroke-dasharray="4 3"')
    o += tx((xa + xb) / 2, 107, f"ESP32 – {2 * m} " + _T("broches"), 12, "#ffffff")
    o += tx((xa + xb) / 2, 124, "S = " + _T("signal") + "    V = +    G = GND", 8, "#e1bee7", "normal")
    # alimentation : prise jack, USB, cavalier de tension
    xp = L + 4
    o += rect(xp + 6, 22, 50, 34, "#212121", "#000000", 0.8, 2) + circ(xp + 18, 39, 8, "#424242", "#9e9e9e", 0.8) + tx(xp + 36, 65, "DC 6,5-16 V", 5.4, "#ffffff", "normal")
    o += rect(xp + 8, 84, 26, 18, "#bdbdbd", "#616161", 0.8, 4) + tx(xp + 21, 111, "USB 5 V", 5.4, "#ffffff", "normal")
    o += rect(xp + 8, 124, 10, 30, "#212121", "#757575", 0.5, 1)
    for k, lab in enumerate(("3,3 V", "V", "5 V")):
        o += rect(xp + 11, 127 + 9 * k, 4, 4, "#ffd54f") + tx(xp + 22, 131 + 9 * k, lab, 5, "#ffffff", "normal", "start")
    o += rect(xp + 6, 164, 20, 20, "#212121", "#9e9e9e", 0.8, 2) + tx(xp + 40, 176, "LED", 5, "#ffffff", "normal") + circ(xp + 40, 182, 2, "#ef5350")
    for k, lab in enumerate(_SUP_D):
        y = 50 + 10 * k
        bg, fg = pin_color(lab, ("#fff59d", "#000000"))
        o += line(W - 52, y, W, y, "#757575", 1) + rect(W - 24, y - 4.3, 22, 8.6, bg, "#000000", 0.4, 1.2) + tx(W - 13, y + 2.2, lab, 6, fg)
        o += circ(W - 52, y, 2.6, "#ffd54f", "#8d6e00", 0.5)
    return W, H, o


def _support_pins(p):
    hauts, bas = _sup_n(p)
    n = len(hauts)
    W = 30 * n + 130
    return ([(10 + 30 * i + 10 * j, y) for y in (0, 220) for i in range(n) for j in range(3)]
            + [(W, 50 + 10 * k) for k in range(len(_SUP_D))])


def _T(x):
    from .i18n import T
    return T(x)


_s = add("rob_support_esp32", "Carte support pour ESP32, 30 ou 38 broches (S, V, G par broche)", ROB, func=_support,
         pins=_support_pins({}), params=[("broches", "Modèle", "30 broches", ["30 broches", "38 broches"])])
_s.pins_fn = _support_pins


# ================================================================= cartes relais 5 V (1, 2, 4 ou 8 relais)
def _nrel(p):
    try:
        return max(1, min(8, int(str(p.get("n", "8")).split()[0])))
    except ValueError:
        return 8


def _rel_bas(n):
    return ["GND"] + [f"IN{k + 1}" for k in range(n)] + ["VCC"]


def _relais(p):
    n = _nrel(p)
    W, H = max(40 * n, 20 * (n + 2) + 60, 120), 160
    x0 = (W - 40 * n) // 20 * 10
    o = rect(2, 10, W - 4, H - 20, "#1565c0", "#0d47a1", 1, 4)
    for x, y in ((9, H - 17), (W - 9, H - 17)) if n > 4 else ():
        o += circ(x, y, 4, "#ffffff", "#c9a227", 0.8)
    for k in range(n):
        x = x0 + 40 * k
        o += rect(x + 4, 13, 32, 17, "#1e88e5", "#0d47a1", 0.6, 1)
        for j, lab in enumerate(("NO", "COM", "NC")):
            px = x + 10 + 10 * j
            o += line(px, 0, px, 20, "#9e9e9e", 1.3) + circ(px, 22, 3.6, "#e0e0e0", "#616161", 0.6) + line(px - 2.2, 24.2, px + 2.2, 19.8, "#424242", 0.9)
            o += tx(px, 36.5, lab, 4.2, "#ffffff")
        # contact inverseur (au repos : COM relié à NC)
        o += (f'<path d="M{x + 10} 39 V42 M{x + 30} 39 V42 H{x + 26} M{x + 20} 39 V49 L{x + 28} 41.5" stroke="#ffffff" stroke-width="0.9" fill="none"/>')
        o += rect(x + 5, 53, 30, 34, "#2196f3", "#0d47a1", 0.8, 1.5) + tx(x + 20, 69, f"K{k + 1}", 9, "#ffffff")
        o += tx(x + 20, 79, "10 A 250 V~", 4.4, "#e3f2fd", "normal")
        o += rect(x + 8, 92, 9, 11, "#212121", rx=1) + rect(x + 23, 95, 5, 3, "#ef5350") + tx(x + 25.5, 104, "IN%d" % (k + 1), 3.8, "#ffffff", "normal")
    xb = _rel_x(n, W)
    for x, lab in zip(xb, _rel_bas(n)):
        col, bg, fg = _couleurs(lab, 0)
        o += line(x, H, x, H - 28, "#9e9e9e", 1.2) + rect(x - 1.8, H - 30, 3.6, 3.6, "#ffd54f", "#8d6e00", 0.4)
        o += _etiquette(x, H - 15.5, 19, 9, lab, bg, fg)
    for i, lab in enumerate(("GND", "VCC", "JD-VCC")):              # alimentation séparée des bobines
        y = 110 + 10 * i
        _, bg, fg = _couleurs(lab, 0)
        o += line(W - 27, y, W, y, "#9e9e9e", 1.2) + _etiquette(W - 13.5, y, 24, 8.6, lab, bg, fg)
    if n > 4:
        o += tx(24, H - 20, _T("%d relais") % n, 6, "#ffffff")
    return W, H, o


def _rel_x(n, W):
    m = n + 2
    d = int((W - 40 - 20 * m) // 20 * 10)
    return [max(0, d) + 10 + 20 * i for i in range(m)]


def _relais_pins(p):
    n = _nrel(p)
    W = max(40 * n, 20 * (n + 2) + 60, 120)
    x0 = (W - 40 * n) // 20 * 10
    return ([(x0 + 40 * k + 10 + 10 * j, 0) for k in range(n) for j in range(3)] + [(x, 160) for x in _rel_x(n, W)]
            + [(W, 110 + 10 * i) for i in range(3)])


_s = add("aut_carte_relais", "Carte relais 5 V raccordable (1, 2, 4 ou 8 relais)", AUT, func=_relais, pins=_relais_pins({}),
         params=[("n", "Nombre de relais", "8", ["1", "2", "4", "8"])])
_s.pins_fn = _relais_pins
_s.aussi = [ROB]


# ================================================================= écran tactile 4,3 pouces à ESP32-S3
def _ecran(p):
    W, H = 300, 180
    o = rect(2, 6, 250, 168, "#111111", "#000000", 1, 6) + rect(16, 20, 222, 134, "#263238", "#000000", 0.6, 2)
    o += rect(16, 20, 222, 20, "#1e88e5") + tx(127, 34, "ESP32-S3 – 4,3\" – 800 × 480", 9, "#ffffff")
    for k, (lab, c) in enumerate(((_T("Marche"), "#43a047"), (_T("Arrêt"), "#e53935"))):
        o += rect(30, 54 + 44 * k, 62, 32, c, "#ffffff", 0.8, 5) + tx(61, 74 + 44 * k, lab, 10, "#ffffff")
    o += circ(165, 96, 34, "#37474f", "#90a4ae", 1.4) + '<path d="M141 120 A34 34 0 1 1 189 120" stroke="#ffb300" stroke-width="5" fill="none"/>'
    o += tx(165, 101, "21 °C", 12, "#ffffff") + tx(127, 166, _T("Écran tactile"), 7, "#9e9e9e", "normal")
    for lab, y0, labs in _ECRAN:
        n = len(labs)
        o += rect(252, y0 - 5, 6, 10 * n, "#fafafa", "#757575", 0.5, 1)
        o += tx(248, y0 + 5 * (n - 1), lab, 5.2, "#b0bec5", rot=-90)
        for i, s in enumerate(labs):
            _, bg, fg = _couleurs(s, 0)
            y = y0 + 10 * i
            o += line(256, y, W, y, "#757575", 1) + _etiquette(W - 16, y, 28, 8.6, s, bg, fg)
    return W, H, o


_ECRAN = (("AD", 10, ("3V3", "GND", "AD")), ("CAN", 50, ("CAN L", "CAN H")), ("I2C", 80, ("VCC", "GND", "SDA", "SCL")),
          ("RS485", 130, ("RS B", "RS A")), ("BAT", 160, ("BAT+", "BAT−")))
_s = add("rob_ecran_s3", "Écran tactile 4,3 pouces à ESP32-S3 (capteur, CAN, I2C, RS485, batterie)", ROB, func=_ecran,
         pins=[(300, y + 10 * i) for _, y, labs in _ECRAN for i in range(len(labs))])
_s.aussi = [AUT]


for _s in SYMBOLS:                      # toutes les broches tombent sur la grille de 2,5 mm : fils droits entre carte et modules
    if _s.id.startswith("rob_") and _s.pins and not _s.hidden:
        SCALES[_s.id] = 1.0
