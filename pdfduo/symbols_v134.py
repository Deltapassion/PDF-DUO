"""Bibliothèques 1.3.4 : cartes à microcontrôleur avec brochage lisible (ESP32-S3, ESP32, Raspberry Pi Pico),
modules du kit de démarrage ESP32, carte d'extension à borniers, et automates programmables.
Dessins originaux, sans marque ni logo. Les broches des cartes et les bornes des automates sont des points
de raccordement : les fils s'y accrochent."""
from .symbols import add


def T(x):                       # textes écrits sur les appareils : dans la langue de l'interface
    from .i18n import T as _T
    return _T(x)

ROB = "Robotique – Arduino, Raspberry Pi, micro:bit"
AUT = "Automates programmables"

SCALES = {}          # tailles par défaut (lues par symbols.py)
LABELS = {}          # repères par défaut

_F = 'font-family="Helvetica, Arial, sans-serif" text-anchor="middle" stroke="none"'


def tx(x, y, s, size=6, fill="#000000", weight="bold", anchor="middle", rot=None):
    s = str(s).replace("&", "&amp;").replace("<", "&lt;").replace("CC", "C&#67;")   # « CC » = couleur du trait
    tr = f' transform="rotate({rot} {x} {y})"' if rot is not None else ""
    f = _F.replace('text-anchor="middle"', f'text-anchor="{anchor}"')
    return f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" {f}{tr}>{s}</text>'


def rect(x, y, w, h, fill, stroke="none", sw=0.6, rx=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'


def circ(x, y, r, fill, stroke="none", sw=0.6):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'


def line(x1, y1, x2, y2, col="#9e9e9e", sw=0.8):
    return f'<path d="M{x1} {y1} L{x2} {y2}" stroke="{col}" stroke-width="{sw}" fill="none"/>'


# ======================================================================= étiquettes de broches
_RED, _BLK, _PNK, _PUR, _DGR = "#d32f2f", "#212121", "#f8bbd0", "#7b1fa2", "#2e7d32"


def pin_color(lab, gpio):
    u = lab.upper()
    if u in ("3V3", "5V", "VIN", "VBUS", "VSYS", "5V0", "VCC", "+", "VBAT"):
        return _RED, "#ffffff"
    if u.startswith("GND") or u == "−":
        return _BLK, "#ffffff"
    if u in ("RST", "EN", "RUN", "3V3_EN"):
        return _PNK, "#000000"
    if u.rstrip("0123456789 ") in ("TX", "RX", "TXD", "RXD"):
        return _PUR, "#ffffff"
    if u in ("VREF", "ADC_VREF"):
        return _DGR, "#ffffff"
    return gpio


def _tag(x, y, w, lab, gpio, h=8.4, size=6.2):
    bg, fg = pin_color(lab, gpio)
    size = min(7, (w - 2) / max(1, len(lab)) / 0.62)
    return rect(x, y - h / 2, w, h, bg, "#000000", 0.4, 1.2) + tx(x + w / 2, y + size * 0.36, lab, size, fg)


def pinout_board(sid, name, left, right, body, gpio=("#a5d6a7", "#000000"), tagw=30, board_w=100, top=40, bottom=40,
                 pitch=10, scale=1.25):
    """Carte vue de dessus, broches à gauche et à droite avec leur nom dans une étiquette colorée.
    body(x0, y0, x1, y1, ys) dessine la carte ; ys = ordonnées des broches."""
    n = max(len(left), len(right))
    lead = 10
    W = 2 * (tagw + lead) + board_w
    W += (-W) % 20
    board_w = W - 2 * (tagw + lead)
    ys = [top + i * pitch for i in range(n)]
    H = top + (n - 1) * pitch + bottom
    H += (-H) % 20
    x0, x1 = tagw + lead, W - tagw - lead
    o = body(x0, top - 30, x1, ys[-1] + bottom - 6, ys)
    pins = []
    for i, lab in enumerate(left):
        if lab:
            o += line(tagw + 1, ys[i], x0 + 5, ys[i], "#757575", 0.9) + _tag(1, ys[i], tagw, lab, gpio)
            o += circ(x0 + 5, ys[i], 2.4, "#c9a227", "#6d5a10", 0.5) + circ(x0 + 5, ys[i], 1.0, "#3e2723")
            pins.append((0, ys[i]))
    for i, lab in enumerate(right):
        if lab:
            o += line(x1 - 5, ys[i], W - tagw - 1, ys[i], "#757575", 0.9) + _tag(W - tagw - 1, ys[i], tagw, lab, gpio)
            o += circ(x1 - 5, ys[i], 2.4, "#c9a227", "#6d5a10", 0.5) + circ(x1 - 5, ys[i], 1.0, "#3e2723")
            pins.append((W, ys[i]))
    s = add(sid, name, ROB, W, H, o, pins=pins, pin_names="")
    SCALES[sid] = scale
    return s


def _antenna(x, y, w):
    d = f"M{x + 4} {y + 14} V{y + 4} H{x + 10}"
    xx = x + 10
    while xx < x + w - 10:
        d += f" V{y + 12} H{xx + 6} V{y + 4} H{xx + 12}"
        xx += 12
    return f'<path d="{d}" stroke="#c9a227" stroke-width="1.4" fill="none"/>'


def _usbc(cx, y, label=""):
    o = rect(cx - 9, y, 18, 10, "#bdbdbd", "#616161", 0.6, 3) + rect(cx - 6, y + 3, 12, 4, "#424242", rx=2)
    if label:
        o += tx(cx, y - 2.5, label, 4.2, "#ffffff", "normal")
    return o


def _button(cx, cy, label="", lab_dy=-7):
    o = rect(cx - 5, cy - 5, 10, 10, "#e0e0e0", "#757575", 0.6, 1) + circ(cx, cy, 3, "#424242")
    if label:
        o += tx(cx, cy + lab_dy, label, 4, "#ffffff", "normal")
    return o


# ---------------------------------------------------------------- ESP32-S3 DevKitC-1 (2 × 22 broches)
def _body_s3_devkit(x0, y0, x1, y1, ys):
    w = x1 - x0
    o = rect(x0, y0, w, y1 - y0, "#1c1c1c", "#000000", 1, 4)
    mx, mw = x0 + 18, w - 36
    o += rect(mx, y0 - 14, mw, 92, "#263238", "#000000", 0.6, 2)                   # module (zone antenne)
    o += _antenna(mx + 4, y0 - 12, mw - 8)
    o += rect(mx + 3, y0 + 10, mw - 6, 64, "#cfd8dc", "#78909c", 0.6, 1.5)          # capot métallique
    o += tx(x0 + w / 2, y0 + 30, "ESP32-S3", 8.5, "#37474f")
    o += tx(x0 + w / 2, y0 + 41, "WROOM-1", 6, "#37474f", "normal")
    o += tx(x0 + w / 2, y0 + 55, "Wi-Fi · Bluetooth LE", 4.6, "#546e7a", "normal")
    cy = y0 + 110
    o += _button(x0 + 30, cy, "RST") + _button(x0 + 30, cy + 22, "BOOT")
    o += rect(x0 + w / 2 + 6, cy - 4, 8, 8, "#fafafa", "#9e9e9e", 0.5, 1) + circ(x0 + w / 2 + 10, cy, 2.4, "#e040fb")
    o += tx(x0 + w / 2 + 10, cy - 7, "RGB", 4, "#ffffff", "normal")
    o += rect(x0 + w / 2 - 14, cy + 30, 28, 22, "#212121", "#424242", 0.5, 1)
    o += _usbc(x0 + w / 2 - 22, y1 - 10, "USB") + _usbc(x0 + w / 2 + 22, y1 - 10, "UART")
    o += tx(x0 + w / 2, y1 - 22, "ESP32-S3 DevKitC-1", 5, "#ffffff", "normal")
    return o


pinout_board("rob_esp32s3_devkit", "Carte ESP32-S3 DevKitC-1 avec brochage (2 × 22 broches)",
             ["3V3", "3V3", "RST", "4", "5", "6", "7", "15", "16", "17", "18", "8", "3", "46", "9", "10", "11", "12",
              "13", "14", "5V", "GND"],
             ["GND", "TX", "RX", "1", "2", "42", "41", "40", "39", "38", "37", "36", "35", "0", "45", "48", "47", "21",
              "20", "19", "GND", "GND"],
             _body_s3_devkit, gpio=("#ffcc80", "#000000"), tagw=24, board_w=110, top=60, bottom=40)


# ---------------------------------------------------------------- ESP32-S3 WROOM avec connecteur caméra (2 × 20 broches)
def _body_s3_cam(x0, y0, x1, y1, ys):
    w = x1 - x0
    o = rect(x0, y0, w, y1 - y0, "#1c1c1c", "#000000", 1, 4)
    mx, mw = x0 + 16, w - 32
    o += rect(mx, y0 - 14, mw, 86, "#263238", "#000000", 0.6, 2)
    o += _antenna(mx + 4, y0 - 12, mw - 8)
    o += rect(mx + 3, y0 + 8, mw - 6, 60, "#cfd8dc", "#78909c", 0.6, 1.5)
    o += tx(x0 + w / 2, y0 + 30, "ESP32-S3", 8.5, "#37474f")
    o += tx(x0 + w / 2, y0 + 41, "WROOM", 6, "#37474f", "normal")
    fy = y0 + 96                                                                     # connecteur caméra (nappe)
    o += rect(x0 + 20, fy, w - 40, 14, "#d7ccc8", "#795548", 0.6, 1)
    o += "".join(line(x0 + 24 + k * 3.2, fy + 3, x0 + 24 + k * 3.2, fy + 11, "#8d6e63", 0.6) for k in range(int((w - 48) / 3.2)))
    o += tx(x0 + w / 2, fy + 24, "CAMERA", 4.6, "#ffffff", "normal")
    o += tx(x0 + w / 2, fy + 40, "ESP32-S3 WROOM", 6, "#ffffff")
    o += rect(x0 + w / 2 - 10, fy + 50, 8, 8, "#fafafa", "#9e9e9e", 0.5, 1) + circ(x0 + w / 2 - 6, fy + 54, 2.4, "#e040fb")
    o += _button(x0 + 22, y1 - 34, "RESET", 9) + _button(x1 - 22, y1 - 34, "BOOT", 9)
    o += _usbc(x0 + w / 2 - 20, y1 - 10, "USB") + _usbc(x0 + w / 2 + 20, y1 - 10, "UART")
    return o


pinout_board("rob_esp32s3_cam", "Carte ESP32-S3 WROOM avec connecteur caméra et brochage (2 × 20 broches)",
             ["3V3", "RST", "GPIO4", "GPIO5", "GPIO6", "GPIO7", "GPIO15", "GPIO16", "GPIO17", "GPIO18", "GPIO8",
              "GPIO3", "GPIO46", "GPIO9", "GPIO10", "GPIO11", "GPIO12", "GPIO13", "GPIO14", "5V"],
             ["GPIO43", "GPIO44", "GPIO1", "GPIO2", "GPIO42", "GPIO41", "GPIO40", "GPIO39", "GPIO38", "GPIO37",
              "GPIO36", "GPIO35", "GPIO0", "GPIO45", "GPIO47", "GPIO48", "GPIO21", "GPIO20", "GPIO19", "GND"],
             _body_s3_cam, gpio=("#ffab91", "#000000"), tagw=32, board_w=100, top=60, bottom=40)


# ---------------------------------------------------------------- ESP32 DevKit (2 × 15 broches, carte du kit)
def _body_esp32_devkit(x0, y0, x1, y1, ys):
    w = x1 - x0
    o = rect(x0, y0, w, y1 - y0, "#1c1c1c", "#000000", 1, 4)
    mx, mw = x0 + 14, w - 28
    o += rect(mx, y0 - 14, mw, 80, "#263238", "#000000", 0.6, 2)
    o += _antenna(mx + 4, y0 - 12, mw - 8)
    o += rect(mx + 3, y0 + 6, mw - 6, 56, "#cfd8dc", "#78909c", 0.6, 1.5)
    o += tx(x0 + w / 2, y0 + 30, "ESP32", 9, "#37474f")
    o += tx(x0 + w / 2, y0 + 42, "WROOM-32", 5.6, "#37474f", "normal")
    o += _button(x0 + 20, y1 - 30, "EN", 9) + _button(x1 - 20, y1 - 30, "BOOT", 9)
    o += rect(x0 + w / 2 - 9, y1 - 60, 18, 18, "#212121", "#424242", 0.5, 1)
    o += _usbc(x0 + w / 2, y1 - 10, "USB")
    return o


pinout_board("rob_esp32_devkit", "Carte ESP32 DevKit avec brochage (2 × 15 broches)",
             ["EN", "VP", "VN", "D34", "D35", "D32", "D33", "D25", "D26", "D27", "D14", "D12", "D13", "GND", "VIN"],
             ["D23", "D22", "TX0", "RX0", "D21", "D19", "D18", "D5", "TX2", "RX2", "D4", "D2", "D15", "GND", "3V3"],
             _body_esp32_devkit, gpio=("#90caf9", "#000000"), tagw=24, board_w=90, top=60, bottom=40)


# ---------------------------------------------------------------- Raspberry Pi Pico / Pico W (2 × 20 broches)
def _body_pico(x0, y0, x1, y1, ys):
    w = x1 - x0
    g = "#1e7b34"
    o = rect(x0, y0 + 10, w, y1 - y0 - 10, g, "#0d3d19", 1, 3)
    for y in ys:                                                                    # demi-trous sur les bords
        o += circ(x0, y, 3.2, "#c9a227", "#6d5a10", 0.4) + circ(x1, y, 3.2, "#c9a227", "#6d5a10", 0.4)
    o += rect(x0 + w / 2 - 12, y0, 24, 16, "#bdbdbd", "#757575", 0.6, 2) + rect(x0 + w / 2 - 7, y0 + 4, 14, 5, "#616161", rx=1)
    o += tx(x0 + w / 2 + 22, y0 + 24, "USB", 4.4, "#ffffff", "normal")
    o += rect(x0 + 18, y0 + 22, 4, 3, "#a5d6a7") + tx(x0 + 20, y0 + 32, "LED", 4, "#ffffff", "normal")
    o += rect(x0 + 16, y0 + 50, 14, 12, "#eeeeee", "#9e9e9e", 0.5, 2) + circ(x0 + 23, y0 + 56, 4, "#ffffff", "#bdbdbd", 0.6)
    o += tx(x0 + 23, y0 + 70, "BOOTSEL", 4, "#ffffff", "normal")
    o += rect(x0 + w / 2 - 14, y0 + 84, 28, 28, "#212121", "#424242", 0.6, 1.5) + tx(x0 + w / 2, y0 + 100, "RP2040", 5, "#9e9e9e", "normal")
    o += rect(x0 + w / 2 - 16, y0 + 140, 32, 34, "#e0e0e0", "#9e9e9e", 0.6, 2) + tx(x0 + w / 2, y0 + 160, "Wi-Fi (W)", 4.4, "#616161", "normal")
    o += "".join(circ(x0 + w / 2 - 8 + k * 8, y1 - 14, 2.2, "#c9a227", "#6d5a10", 0.4) for k in range(3))
    o += tx(x0 + w / 2, y1 - 22, "DEBUG", 4, "#ffffff", "normal")
    o += tx(x0 + 14, ys[0] + 2, "1", 4.4, "#ffffff", "normal") + tx(x1 - 15, ys[0] + 2, "40", 4.4, "#ffffff", "normal")
    o += tx(x0 + w / 2 + 26, y0 + 200, "Pico / Pico W", 6.4, "#ffffff", rot=-90)
    return o


pinout_board("rob_pico_pinout", "Carte Raspberry Pi Pico / Pico W avec brochage (2 × 20 broches)",
             ["GP0", "GP1", "GND", "GP2", "GP3", "GP4", "GP5", "GND", "GP6", "GP7", "GP8", "GP9", "GND", "GP10", "GP11",
              "GP12", "GP13", "GND", "GP14", "GP15"],
             ["VBUS", "VSYS", "GND", "3V3_EN", "3V3", "VREF", "GP28", "GND", "GP27", "GP26", "RUN", "GP22", "GND",
              "GP21", "GP20", "GP19", "GP18", "GND", "GP17", "GP16"],
             _body_pico, gpio=("#9ccc65", "#000000"), tagw=28, board_w=90, top=50, bottom=40)


# ---------------------------------------------------------------- afficheur LCD 1602 avec module I2C
def _lcd1602_i2c():
    W, H = 260, 100
    o = rect(40, 4, 216, 92, "#1565c0", "#0d47a1", 1, 3)                       # circuit imprimé
    for x, y in ((46, 10), (250, 10), (46, 90), (250, 90)):
        o += circ(x, y, 3.2, "#ffffff", "#c9a227", 0.8)
    o += rect(56, 16, 184, 68, "#212121", rx=2)                                  # cadre
    o += rect(62, 22, 172, 56, "#4fc3f7", rx=1)                                  # écran rétroéclairé
    for r in range(2):
        for c in range(16):
            o += rect(66 + c * 10.4, 28 + r * 24, 9, 20, "#29b6f6", rx=0.5)
    o += tx(148, 45, " ".join(T("Bonjour !")), 12, "#0d1b2a", "bold")
    o += tx(148, 69, " ".join("T = 21 °C"), 12, "#0d1b2a", "bold")
    o += rect(22, 20, 14, 60, "#212121", rx=1)                                   # connecteur 4 broches du module I2C
    o += tx(30, 92, "I2C", 6, "#000000")
    pins = []
    for k, lab in enumerate(("GND", "VCC", "SDA", "SCL")):
        y = (30, 40, 60, 70)[k]
        bg, fg = pin_color(lab, ("#fff176", "#000000"))
        if lab == "SDA":
            bg, fg = "#fff176", "#000000"
        if lab == "SCL":
            bg, fg = "#4dd0e1", "#000000"
        o += circ(29, y, 2.4, "#c9a227", "#6d5a10", 0.5) + line(0, y, 26, y, "#757575", 0.9)
        o += rect(1, y - 4.2, 19, 8.4, bg, "#000000", 0.4, 1.2) + tx(10.5, y + 2.2, lab, 5.6, fg)
        pins.append((0, y))
    return W, H, o, pins


_p = _lcd1602_i2c()[3]
add("rob_lcd1602_i2c", "Afficheur LCD 1602 avec module I2C (GND, VCC, SDA, SCL)", ROB, func=lambda p: _lcd1602_i2c()[:3],
    pins=_p, pin_names="")
SCALES["rob_lcd1602_i2c"] = 1.0


# ---------------------------------------------------------------- carte d'extension à borniers (Nano, Pico, ESP32)
def _breakout():
    W, H = 240, 320
    top, n = 30, 24
    o = rect(2, 2, W - 4, H - 4, "#1a1a1a", "#000000", 1, 8)
    for x, y in ((12, 12), (W - 12, 12), (12, H - 12), (W - 12, H - 12)):
        o += circ(x, y, 6, "#e0e0e0", "#9e9e9e", 0.8) + circ(x, y, 3.6, "#1a1a1a")
    o += tx(W / 2, 19, "Breakout Board", 11, "#ffffff")
    pins = []
    for side in (0, 1):
        for blk in range(3):                                                     # 3 borniers de 8 vis
            x = 4 if side == 0 else W - 26
            o += rect(x, top - 5 + blk * 80, 22, 80, "#2e7d32", "#1b5e20", 0.6, 1)
        cols = ((28, "#d32f2f", "VC1" if side == 0 else "VC2"), (37, "#fbc02d", "S"), (46, "#424242", "GND"))
        for cx, col, lab in cols:
            x = cx if side == 0 else W - cx - 8
            o += rect(x, top - 5, 8, n * 10, col, rx=0.5)
            o += tx(x + 4, top - 8, lab, 4.4, "#ffffff")
        for i in range(n):
            y = top + i * 10
            xs = 4 if side == 0 else W - 26
            o += circ(xs + 7, y, 3.4, "#a5d6a7", "#1b5e20", 0.5) + line(xs + 4.6, y + 2.4, xs + 9.4, y - 2.4, "#1b5e20", 0.8)
            o += rect(xs + 14, y - 3, 6, 6, "#1b5e20", rx=0.5)
            for cx, col, lab in cols:
                x = cx if side == 0 else W - cx - 8
                o += rect(x + 2.4, y - 1.6, 3.2, 3.2, "#000000" if col != "#424242" else "#9e9e9e")
            lx = 62 if side == 0 else W - 62
            o += rect(lx - 6 if side == 0 else lx - 2, y - 1.5, 8, 3, "#fff59d", rx=0.5)
            o += tx(lx + 13 if side == 0 else lx - 14, y + 2.2, ("L" if side == 0 else "R") + str(i + 1), 5.4, "#ffffff")
            pins.append((0, y) if side == 0 else (W, y))
    for hx in (86, 138):                                                         # connecteurs femelles de la carte
        o += rect(hx, top - 5, 16, n * 10, "#111111", "#424242", 0.6, 1)
        for i in range(n):
            o += rect(hx + 2.4, top + i * 10 - 1.5, 3, 3, "#616161") + rect(hx + 10.6, top + i * 10 - 1.5, 3, 3, "#616161")
    for k in range(8):                                                           # circuits de protection
        o += rect(108, top + 6 + k * 29, 24, 16, "#263238", "#455a64", 0.5, 1)
    by = top + n * 10 + 4
    for k, lab in enumerate(("3V3", "VC1", "5V0")):
        o += rect(30, by + 6 + k * 9, 8, 7, "#212121", "#757575", 0.4) + tx(50, by + 12 + k * 9, lab, 5.4, "#ffffff")
    for k, lab in enumerate(("3V3", "VC2", "5V0")):
        o += rect(W - 38, by + 6 + k * 9, 8, 7, "#212121", "#757575", 0.4) + tx(W - 50, by + 12 + k * 9, lab, 5.4, "#ffffff")
    for k in range(3):
        o += circ(84 + k * 26, by + 18, 10, "#212121", "#9e9e9e", 0.8) + circ(84 + k * 26, by + 18, 3, "#424242")
    o += rect(162, by + 4, 22, 26, "#111111", "#616161", 0.6, 2) + circ(173, by + 17, 4, "#424242")
    o += tx(173, by + 38, "DC", 4.6, "#ffffff", "normal")
    return W, H, o, pins


_w, _h, _b, _p = _breakout()
add("rob_breakout", "Carte d'extension à borniers pour Arduino Nano, Raspberry Pi Pico et ESP32", ROB, _w, _h, _b,
    pins=_p, pin_names="")
SCALES["rob_breakout"] = 1.0


# ======================================================================= modules du kit de démarrage ESP32
_PCB_B, _PCB_G = "#1565c0", "#2e7d32"


def _hdr(x, y, labs, step=8, horiz=True, size=4.2, below=True):
    """Rangée de broches mâles avec leur nom."""
    o = ""
    for k, lab in enumerate(labs):
        xx, yy = (x + k * step, y) if horiz else (x, y + k * step)
        o += rect(xx - 1.6, yy - 1.6, 3.2, 3.2, "#ffd54f", "#8d6e00", 0.4)
        if lab:
            o += tx(xx, yy + (6 if below else -3.5), lab, size, "#ffffff") if horiz else tx(xx + 3.5, yy + 1.4, lab, size, "#ffffff", anchor="start")
    return o


add("rob_pas_a_pas", "Moteur pas à pas 5 V (28BYJ-48)", ROB, 90, 70,
    circ(32, 34, 26, "#cfd8dc", "#78909c", 1) + circ(32, 34, 19, "#b0bec5", "#90a4ae", 0.8)
    + rect(10, 6, 44, 8, "#90a4ae", "#607d8b", 0.6, 2) + circ(32, 20, 6, "#eceff1", "#607d8b", 0.8)
    + rect(30.5, 12, 3, 10, "#ffd54f", "#8d6e00", 0.4)
    + rect(52, 26, 10, 18, "#1e88e5", "#0d47a1", 0.6, 1)
    + "".join(f'<path d="M62 {28 + k * 3.4} Q74 {30 + k * 3.4} 80 {44 + k * 3}" stroke="{c}" stroke-width="1.3" fill="none"/>'
              for k, c in enumerate(("#1e88e5", "#f06292", "#fdd835", "#ff9800", "#e53935")))
    + rect(76, 42, 12, 22, "#fafafa", "#9e9e9e", 0.6, 1) + tx(32, 66, "5 V", 6, "#000000"))
add("rob_uln2003", "Carte de commande pour moteur pas à pas (ULN2003)", ROB, func=lambda p: (80, 60,
    rect(2, 2, 76, 56, _PCB_G, "#1b5e20", 1, 2) + rect(22, 10, 24, 30, "#212121", rx=1)
    + "".join(rect(18.4, 12 + k * 3.6, 3.6, 1.4, "#bdbdbd") + rect(46, 12 + k * 3.6, 3.6, 1.4, "#bdbdbd") for k in range(8))
    + tx(34, 28, "ULN2003", 3.8, "#9e9e9e", "normal")
    + _hdr(6, 12, ("IN1", "IN2", "IN3", "IN4"), 8, horiz=False, size=3.2)
    + "".join(circ(58 + (k % 2) * 8, 12 + (k // 2) * 8, 2.4, "#ef5350", "#b71c1c", 0.4) for k in range(4))
    + tx(62, 9, "A B C D", 3.4, "#ffffff", "normal")
    + rect(52, 34, 22, 12, "#fafafa", "#9e9e9e", 0.6, 1) + tx(63, 52, T("MOTEUR"), 3.6, "#ffffff")
    + _hdr(14, 50, ("−", "+"), 9, size=4.4, below=False) + tx(36, 51, "5-12 V", 4, "#ffffff", "normal")))
add("rob_moteur_cc", "Moteur à courant continu 3-6 V avec hélice", ROB, 90, 60,
    rect(30, 16, 40, 28, "#cfd8dc", "#78909c", 1, 6) + rect(68, 22, 8, 16, "#eceff1", "#9e9e9e", 0.8, 2)
    + rect(22, 27, 8, 6, "#9e9e9e") + circ(18, 30, 4, "#fdd835", "#f9a825", 0.6)
    + '<path d="M18 30 Q8 6 16 4 Q24 6 18 30 Z" fill="#fdd835" stroke="#f9a825" stroke-width="0.8"/>'
    + '<path d="M18 30 Q8 54 16 56 Q24 54 18 30 Z" fill="#fdd835" stroke="#f9a825" stroke-width="0.8"/>'
    + '<path d="M76 26 Q84 26 88 16 M76 34 Q84 34 88 44" stroke="#e53935" stroke-width="1.3" fill="none"/>'
    + '<path d="M76 34 Q84 34 88 44" stroke="#212121" stroke-width="1.3" fill="none"/>' + tx(50, 34, "M", 9, "#455a64"))


def _seg7(x, y, s=1.0, on="#ff1744", off="#4e342e", letters=False):
    """Un chiffre 7 segments (tous allumés : « 8. »)."""
    def h(xx, yy):
        return f'<path d="M{x + xx * s} {y + yy * s} l{2 * s} {-2 * s} h{10 * s} l{2 * s} {2 * s} l{-2 * s} {2 * s} h{-10 * s} Z" fill="{on}" stroke="none"/>'

    def v(xx, yy):
        return f'<path d="M{x + xx * s} {y + yy * s} l{2 * s} {2 * s} v{10 * s} l{-2 * s} {2 * s} l{-2 * s} {-2 * s} v{-10 * s} Z" fill="{on}" stroke="none"/>'
    o = h(2, 2) + v(16, 2) + v(16, 18) + h(2, 32) + v(2, 18) + v(2, 2) + h(2, 17)
    o += circ(x + 21 * s, y + 33 * s, 1.6 * s, on)
    if letters:
        for lab, xx, yy in (("a", 9, 0.4), ("b", 19.5, 11), ("c", 19.5, 27), ("d", 9, 39), ("e", -3.2, 27), ("f", -3.2, 11), ("g", 9, 15.5), ("dp", 24, 38)):
            o += tx(x + xx * s, y + yy * s, lab, 4.4, "#ffffff")
    return o


add("rob_7seg1", "Afficheur 7 segments, 1 chiffre (segments a à g, point dp)", ROB, 50, 70,
    rect(6, 2, 38, 52, "#212121", "#000000", 0.8, 2) + _seg7(13, 9, 1.0, letters=True)
    + "".join(line(12 + k * 6.5, 54, 12 + k * 6.5, 68, "#9e9e9e", 1.2) for k in range(5)))
add("rob_7seg4", "Afficheur 7 segments, 4 chiffres", ROB, 120, 60,
    rect(4, 2, 112, 44, "#212121", "#000000", 0.8, 2)
    + "".join(_seg7(12 + k * 26, 7, 0.95) for k in range(4))
    + "".join(line(10 + k * 8.4, 46, 10 + k * 8.4, 58, "#9e9e9e", 1.1) for k in range(12)))
add("rob_led_rgb", "LED RGB à cathode commune (R, −, G, B)", ROB, 40, 64,
    '<path d="M9 30 V14 Q9 5 20 5 Q31 5 31 14 V30 Z" fill="#f5f5f5" fill-opacity="0.9" stroke="#9e9e9e" stroke-width="1"/>'
    + circ(15, 18, 3, "#ef5350") + circ(20, 22, 3, "#66bb6a") + circ(25, 18, 3, "#42a5f5")
    + rect(7, 30, 26, 3, "#eeeeee", "#9e9e9e", 0.6)
    + line(12, 33, 12, 54, "#9e9e9e", 1.3) + line(18, 33, 18, 60, "#9e9e9e", 1.3) + line(24, 33, 24, 54, "#9e9e9e", 1.3) + line(30, 33, 30, 54, "#9e9e9e", 1.3)
    + tx(12, 61, "R", 5, "#e53935") + tx(18, 64, "−", 5, "#000000") + tx(24, 61, "G", 5, "#43a047") + tx(30, 61, "B", 5, "#1e88e5"))
add("rob_ir_recepteur", "Module récepteur infrarouge (pour télécommande)", ROB, 50, 50,
    rect(4, 14, 42, 22, "#212121", "#000000", 0.8, 2)
    + rect(17, 2, 16, 16, "#37474f", "#000000", 0.6, 3) + circ(25, 9, 5, "#263238", "#90a4ae", 0.6)
    + circ(10, 25, 1.8, "#ef5350")
    + _hdr(17, 42, ("G", "R", "Y"), 8, size=4.4, below=False).replace('fill="#ffffff"', 'fill="#000000"')
    + "".join(line(17 + k * 8, 36, 17 + k * 8, 42, "#9e9e9e", 1.2) for k in range(3)) + tx(25, 49, "− + S", 4.4, "#000000", "normal"))
add("rob_telecommande", "Télécommande infrarouge (21 touches)", ROB, 40, 90,
    rect(4, 2, 32, 86, "#212121", "#000000", 1, 6) + circ(11, 10, 3.4, "#e53935")
    + "".join(rect(8 + c * 9, 18 + r * 9, 7, 6, "#424242", "#616161", 0.4, 1.5) for r in range(7) for c in range(3))
    + "".join(tx(11.5 + c * 9, 23 + (r + 3) * 9, str(1 + c + 3 * r) if r < 3 else ("0" if c == 1 else ""), 4.2, "#ffffff")
              for r in range(4) for c in range(3)))
add("rob_clavier", "Clavier matriciel 4 × 4 à membrane", ROB, 70, 100,
    rect(2, 2, 66, 62, "#263238", "#000000", 1, 3)
    + "".join(rect(6 + c * 15.5, 6 + r * 14.5, 13, 12, "#eceff1" if c < 3 else "#e53935", "#90a4ae", 0.5, 2)
              + tx(12.5 + c * 15.5, 14.5 + r * 14.5, "123A456B789C*0#D"[r * 4 + c], 6.4, "#000000" if c < 3 else "#ffffff")
              for r in range(4) for c in range(4))
    + rect(24, 64, 22, 20, "#cfd8dc", "#90a4ae", 0.6) + "".join(line(26 + k * 2.6, 66, 26 + k * 2.6, 96, "#795548", 1) for k in range(8))
    + rect(22, 92, 26, 6, "#212121", rx=1))
add("rob_rfid", "Lecteur RFID 13,56 MHz (RC522) avec badge et carte", ROB, 110, 70,
    rect(2, 2, 60, 66, _PCB_B, "#0d47a1", 1, 2)
    + '<path d="M10 10 H54 V48 H10 Z M14 14 H50 V44 H14 Z" fill="none" stroke="#c9a227" stroke-width="1.6"/>'
    + rect(24, 22, 16, 14, "#212121", rx=1)
    + _hdr(10, 60, ("SDA", "SCK", "MOSI", "MISO", "IRQ", "GND", "RST", "3V3"), 6.3, size=2.6, below=False)
    + rect(68, 4, 38, 26, "#fafafa", "#9e9e9e", 0.8, 3) + '<path d="M78 12 Q87 8 96 12 M80 17 Q87 14 94 17" stroke="#90a4ae" stroke-width="1" fill="none"/>'
    + '<path d="M74 40 Q87 32 100 40 L94 64 Q87 68 80 64 Z" fill="#1e88e5" stroke="#0d47a1" stroke-width="0.8"/>' + circ(87, 41, 3, "#ffffff"))
add("rob_mpu6050", "Accéléromètre et gyroscope 3 axes (MPU-6050, I2C)", ROB, 60, 50,
    rect(2, 2, 56, 40, _PCB_B, "#0d47a1", 1, 2) + rect(22, 12, 14, 14, "#212121", rx=1)
    + _hdr(8, 36, ("VCC", "GND", "SCL", "SDA", "XDA", "XCL", "AD0", "INT"), 6.2, size=2.6, below=False)
    + '<path d="M44 8 V22 M44 8 l-2 3 M44 8 l2 3 M44 22 H56 M56 22 l-3 -2 M56 22 l-3 2" stroke="#ffffff" stroke-width="0.8" fill="none"/>'
    + tx(42, 6.5, "Y", 3.6, "#ffffff") + tx(55, 28, "X", 3.6, "#ffffff"))
add("rob_alim_breadboard", "Module d'alimentation pour plaque d'essai (3,3 V / 5 V)", ROB, func=lambda p: (90, 60,
    rect(2, 6, 86, 48, "#212121", "#000000", 1, 2)
    + rect(4, 18, 18, 22, "#111111", "#616161", 0.6, 2) + circ(13, 29, 4, "#424242") + tx(13, 47, "6,5-12 V", 3.6, "#ffffff", "normal")
    + rect(26, 20, 14, 14, "#eceff1", "#9e9e9e", 0.6, 1) + tx(33, 40, "USB", 3.6, "#ffffff", "normal")
    + rect(46, 22, 10, 10, "#e0e0e0", "#757575", 0.5, 1) + circ(51, 27, 3, "#424242") + circ(62, 14, 2, "#66bb6a")
    + "".join(rect(70, 10 + k * 12, 14, 8, "#1a1a1a", "#757575", 0.4) for k in range(2))
    + tx(77, 36, "5V 3V3", 3.6, "#ffffff", "normal")
    + "".join(rect(72 + k * 4, 46, 2.6, 6, "#ffd54f") for k in range(3)) + tx(60, 58, T("+ − sur la plaque"), 3.4, "#000000", "normal")))
add("rob_74hc595", "Registre à décalage 74HC595 (circuit intégré, 16 broches)", ROB, 100, 90,
    rect(30, 6, 40, 78, "#212121", "#000000", 1, 2) + '<path d="M44 6 A6 6 0 0 0 56 6" fill="#616161" stroke="none"/>'
    + tx(50, 48, "74HC595", 5.6, "#bdbdbd", rot=-90)
    + "".join(rect(24, 9 + k * 9.6, 6, 4, "#bdbdbd") + rect(70, 9 + k * 9.6, 6, 4, "#bdbdbd") for k in range(8))
    + "".join(tx(22, 13 + k * 9.6, f"{k + 1} {lab}", 4.6, "#000000", anchor="end")
              for k, lab in enumerate(("Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "GND")))
    + "".join(tx(78, 13 + k * 9.6, f"{lab} {16 - k}", 4.6, "#000000", anchor="start")
              for k, lab in enumerate(("VCC", "Q0", "DS", "OE", "ST_CP", "SH_CP", "MR", "Q7'"))))
add("rob_inclinaison", "Capteur d'inclinaison à bille", ROB, 30, 60,
    rect(7, 4, 16, 30, "#212121", "#000000", 0.8, 3) + circ(15, 12, 4, "#9e9e9e", "#616161", 0.5)
    + line(11, 34, 11, 58, "#9e9e9e", 1.3) + line(19, 34, 19, 58, "#9e9e9e", 1.3))
add("rob_buzzer_passif", "Buzzer passif (joue des notes)", ROB, 40, 50,
    circ(20, 18, 14, "#212121", "#000000", 1) + circ(20, 18, 10, "#2e7d32", "#1b5e20", 0.6) + circ(20, 18, 2.4, "#616161")
    + line(16, 32, 16, 48, "#9e9e9e", 1.4) + line(24, 32, 24, 48, "#9e9e9e", 1.4) + tx(20, 8, "~", 6, "#ffffff"))
add("rob_transistor", "Transistor NPN en boîtier TO-92 (E, B, C)", ROB, 30, 60,
    '<path d="M6 30 V12 Q6 4 15 4 Q24 4 24 12 V30 Z" fill="#212121" stroke="#000000" stroke-width="0.8"/>'
    + line(6, 12, 24, 12, "#424242", 0.6) + tx(15, 22, "NPN", 4.4, "#bdbdbd", "normal")
    + line(9, 30, 9, 52, "#9e9e9e", 1.3) + line(15, 30, 15, 52, "#9e9e9e", 1.3) + line(21, 30, 21, 52, "#9e9e9e", 1.3)
    + tx(9, 58, "E", 5, "#000000") + tx(15, 58, "B", 5, "#000000") + tx(21, 58, "C", 5, "#000000"))
add("rob_diode", "Diode de redressement (1N4007, anneau = cathode)", ROB, 70, 20,
    line(2, 10, 20, 10, "#9e9e9e", 1.4) + line(50, 10, 68, 10, "#9e9e9e", 1.4)
    + rect(20, 4, 30, 12, "#212121", rx=3) + rect(43, 4, 4, 12, "#cfd8dc") + tx(31, 12.5, "1N4007", 4, "#bdbdbd", "normal"))
add("rob_cable_usb", "Câble USB (type C)", ROB, 90, 30,
    rect(4, 10, 16, 10, "#bdbdbd", "#757575", 0.6, 3) + rect(20, 8, 14, 14, "#1e88e5", rx=2)
    + '<path d="M34 15 Q50 2 60 15 T 70 15" stroke="#1e88e5" stroke-width="3" fill="none"/>'
    + rect(70, 8, 14, 14, "#1e88e5", rx=2) + rect(84, 11, 5, 8, "#bdbdbd", "#757575", 0.6, 1))


# ======================================================================= automates programmables
_GRIS, _GRIS2 = "#eceff1", "#cfd8dc"
TENSIONS = ["24 V DC", "24 V AC", "230 V AC"]


def _screw(cx, cy, r=4.2):
    return circ(cx, cy, r, "#e0e0e0", "#616161", 0.7) + line(cx - r * 0.6, cy + r * 0.6, cx + r * 0.6, cy - r * 0.6, "#424242", 1)


def _supply(tension, kind):
    dc = tension.endswith("DC")
    if kind == "zelio":
        return ("+", "−") if dc else ("L", "N")
    return ("L+", "M") if dc else ("L1", "N")


def _plc(kind, n_in, n_out, tension, ext=False):
    """Automate compact : bornes d'alimentation et d'entrées en haut, sorties relais en bas."""
    sup = _supply(tension, kind)
    if kind == "zelio":
        ins = [f"I{c}" for c in "123456789ABC"[:n_in]]
    else:
        ins = [f"I{k + 1}" for k in range(n_in)]
    top_labs = list(sup) + ins
    outs = []
    for k in range(n_out):
        outs += ["1", "2"]
    pitch = 20
    nt = max(len(top_labs), len(outs))
    W = nt * pitch + 20
    H = 180
    o = ""
    # boîtier modulaire (rail DIN) : partie haute, face avant en saillie, partie basse
    o += rect(2, 8, W - 4, H - 16, _GRIS, "#90a4ae", 1, 4)
    o += rect(14, 38, W - 28, H - 76, "#f5f7f8", "#b0bec5", 0.8, 3)
    o += line(2, 34, W - 2, 34, "#b0bec5", 0.8) + line(2, H - 34, W - 2, H - 34, "#b0bec5", 0.8)
    o += rect(W / 2 - 18, H - 10, 36, 8, "#b0bec5", rx=1)                         # clip rail DIN
    pins = []
    for k, lab in enumerate(top_labs):
        x = 20 + k * pitch
        o += _screw(x, 20) + tx(x, 31.5, lab, 5.6, "#000000")
        o += line(x, 0, x, 15.8, "#757575", 0.9)
        pins.append((x, 0))
    oy = H - 20
    for k in range(n_out):
        for j in range(2):
            x = 20 + (2 * k + j) * pitch
            o += _screw(x, oy) + line(x, oy + 4.2, x, H, "#757575", 0.9)
            o += tx(x, oy - 7, outs[2 * k + j] or "", 5, "#000000")
            pins.append((x, H))
        xm = 20 + (2 * k + 0.5) * pitch
        o += tx(xm, oy - 16, f"Q{k + 1}", 6, "#000000")
        o += f'<path d="M{xm - 10} {oy - 4} V{oy - 2} M{xm + 10} {oy - 4} V{oy - 2}" stroke="#90a4ae" stroke-width="0.6" fill="none"/>'
    # face avant
    if kind == "zelio":
        o += rect(24, 46, 96, 50, "#263238", rx=2) + rect(28, 50, 88, 42, "#9ccc65", rx=1)
        for r, s in enumerate(("1234 5678", "RUN  LD", "MON 10:24")):
            o += tx(32, 60 + r * 11, s, 7, "#1b3a0b", "bold", anchor="start")
        bx = 140
        for k, (dx, dy) in enumerate(((0, 0), (16, 0), (32, 0), (0, 16), (16, 16), (32, 16))):
            o += rect(bx + dx, 52 + dy, 12, 11, "#b0bec5" if k > 1 else "#ffffff", "#607d8b", 0.6, 2)
        o += tx(bx + 6, 72 + 16, "Z1", 4, "#455a64", "normal")
        o += rect(24, 104, 120, 14, "#00897b", rx=2) + tx(84, 114, T("RELAIS PROGRAMMABLE"), 6.4, "#ffffff")
        o += tx(W - 30, 114, tension, 7, "#000000")
    else:
        o += rect(W / 2 - 60, 46, 120, 46, "#37474f", rx=2) + rect(W / 2 - 56, 50, 112, 38, "#c5e1a5", rx=1)
        for r, s in enumerate(("I: 1100 0000", "Q: 1000", "RUN   12:05")):
            o += tx(W / 2 - 50, 60 + r * 11, s, 7, "#1b3a0b", "bold", anchor="start")
        cx = 52
        for dx, dy in ((0, -9), (0, 9), (-11, 0), (11, 0)):
            o += rect(cx + dx - 5, 108 + dy - 4, 10, 8, "#78909c", "#455a64", 0.5, 2)
        o += rect(cx + 26, 104, 16, 8, "#90a4ae", "#455a64", 0.5, 2) + tx(cx + 34, 110, "ESC", 4.2, "#ffffff")
        o += rect(cx + 26, 116, 16, 8, "#90a4ae", "#455a64", 0.5, 2) + tx(cx + 34, 122, "OK", 4.2, "#ffffff")
        o += rect(W - 104, 102, 84, 22, "#455a64", rx=2) + tx(W - 62, 111, T("MODULE LOGIQUE"), 5.6, "#ffffff")
        o += tx(W - 62, 120, tension, 6.4, "#ffffff")
    return W, H, o, pins


def _plc_symbol(sid, name, kind, n_in, n_out, scale=1.0):
    W, H, _, pins = _plc(kind, n_in, n_out, "24 V DC")

    def f(p):
        w, h, body, _ = _plc(kind, n_in, n_out, p.get("tension", "24 V DC"))
        return w, h, body
    add(sid, name, AUT, params=[("tension", "Alimentation", "24 V DC", TENSIONS)], func=f, pins=pins, pin_names="")
    SCALES[sid] = scale
    LABELS[sid] = "A1"


_plc_symbol("aut_zelio_4", "Relais programmable type Zelio – 8 entrées, 4 sorties relais", "zelio", 8, 4)
_plc_symbol("aut_zelio_8", "Relais programmable type Zelio – 12 entrées, 8 sorties relais", "zelio", 12, 8)
_plc_symbol("aut_logo_4", "Module logique type LOGO – 8 entrées, 4 sorties relais", "logo", 8, 4)


def _logo8(tension):
    """Module de base 8 entrées / 4 sorties + module d'extension 4 entrées / 4 sorties = 12 entrées, 8 sorties."""
    W1, H, o, pins = _plc("logo", 8, 4, tension)
    sup = _supply(tension, "logo")
    ew = 180
    x0 = W1 + 4
    W = x0 + ew
    o += rect(x0 + 2, 8, ew - 4, H - 16, _GRIS, "#90a4ae", 1, 4) + rect(x0 + 12, 38, ew - 24, H - 76, "#f5f7f8", "#b0bec5", 0.8, 3)
    o += line(x0 + 2, 34, W - 2, 34, "#b0bec5", 0.8) + line(x0 + 2, H - 34, W - 2, H - 34, "#b0bec5", 0.8)
    o += rect(x0 + ew / 2 - 18, H - 10, 36, 8, "#b0bec5", rx=1)
    labs = list(sup) + ["I9", "I10", "I11", "I12"]
    for k, lab in enumerate(labs):
        x = x0 + 20 + k * 20
        o += _screw(x, 20) + tx(x, 31.5, lab, 5.6, "#000000") + line(x, 0, x, 15.8, "#757575", 0.9)
        pins.append((x, 0))
    oy = H - 20
    for k in range(4):
        for j in range(2):
            x = x0 + 20 + (2 * k + j) * 20
            o += _screw(x, oy) + line(x, oy + 4.2, x, H, "#757575", 0.9) + tx(x, oy - 7, str(j + 1), 5, "#000000")
            pins.append((x, H))
        xm = x0 + 20 + (2 * k + 0.5) * 20
        o += tx(xm, oy - 16, f"Q{k + 5}", 6, "#000000")
    o += rect(x0 + 24, 56, ew - 48, 26, "#455a64", rx=2) + tx(x0 + ew / 2, 67, T("EXTENSION"), 6, "#ffffff")
    o += tx(x0 + ew / 2, 77, T("4 entrées / 4 sorties relais"), 5, "#ffffff", "normal")
    o += "".join(circ(x0 + 30 + k * 12, 96, 2.6, "#66bb6a", "#2e7d32", 0.5) for k in range(4))
    o += "".join(circ(x0 + 30 + k * 12, 108, 2.6, "#ffb74d", "#e65100", 0.5) for k in range(4))
    o += tx(x0 + 86, 98, "I9-I12", 4.6, "#000000", "normal", "start") + tx(x0 + 86, 110, "Q5-Q8", 4.6, "#000000", "normal", "start")
    return W, H, o, pins


_W8, _H8, _b8, _p8 = _logo8("24 V DC")
add("aut_logo_8", "Module logique type LOGO – 12 entrées, 8 sorties relais (module de base + extension)", AUT,
    params=[("tension", "Alimentation", "24 V DC", TENSIONS)], func=lambda p: _logo8(p.get("tension", "24 V DC"))[:3],
    pins=_p8, pin_names="")
SCALES["aut_logo_8"] = 1.0
LABELS["aut_logo_8"] = "A1"


# ---------------------------------------------------------------- mini automate RX03T (8 entrées, 7 sorties)
def _rx03t():
    top = ["+", "GND", "GND", "XCOM", "X07", "X06", "X05", "X04", "X03", "X02", "X01", "X00"]
    bot = ["YCOM", "Y00", "Y01", "Y02", "Y03", "Y04", "Y05", "Y06"]
    p = 20
    W, H = len(top) * p + 20, 170
    o = rect(2, 30, W - 4, H - 60, "#b3e5fc", "#4fc3f7", 1, 3)
    pins = []
    for k, lab in enumerate(top):
        x = 20 + k * p
        col = "#e53935" if lab == "+" else ("#212121" if lab == "GND" else "#2e7d32")
        o += rect(x - 9, 6, 18, 24, col, rx=1) + _screw(x, 18) + line(x, 0, x, 13.8, "#757575", 0.9)
        o += tx(x, 41, lab, 5.4, "#000000")
        pins.append((x, 0))
    for k, lab in enumerate(bot):
        x = 20 + k * p
        o += rect(x - 9, H - 30, 18, 24, "#2e7d32", rx=1) + _screw(x, H - 18) + line(x, H - 13.8, x, H, "#757575", 0.9)
        o += tx(x, H - 34, lab, 5.4, "#000000")
        pins.append((x, H))
    for k in range(8):
        o += circ(120 + k * 12, 62, 2.4, "#ec407a", "#ad1457", 0.4) + tx(120 + k * 12, 56, str(7 - k), 4, "#000000", "normal")
    for k in range(7):
        o += circ(120 + k * 12, 98, 2.4, "#ec407a", "#ad1457", 0.4) + tx(120 + k * 12, 108, str(k), 4, "#000000", "normal")
    for k, lab in enumerate(("PWR", "ERR", "RUN")):
        o += circ(40 + k * 22, 82, 2.6, ("#66bb6a", "#ef5350", "#66bb6a")[k], "#424242", 0.4) + tx(40 + k * 22, 92, lab, 4.6, "#000000")
    o += tx(70, 62, "RX03T", 9, "#01579b") + tx(70, 72, "12-24 V DC", 5, "#01579b", "normal")
    o += rect(W - 46, H - 64, 30, 22, "#9e9e9e", "#616161", 0.6, 2) + tx(W - 31, H - 50, "USB", 5, "#ffffff")
    o += tx(220, 82, T("entrées X00-X07 · sorties Y00-Y06"), 4.6, "#01579b", "normal")
    return W, H, o, pins


add("aut_rx03t", "Mini automate RX03T – 8 entrées X00-X07, 7 sorties Y00-Y06 (12-24 V DC)", AUT, func=lambda p: _rx03t()[:3],
    pins=_rx03t()[3], pin_names="")
LABELS["aut_rx03t"] = "A1"


# ---------------------------------------------------------------- automate industriel ESP32-S3 : 8 entrées, 8 relais
def _esp_8ro():
    W, H = 360, 190
    o = rect(2, 26, W - 4, H - 52, "#212121", "#000000", 1, 6)
    o += rect(-0, 40, 6, H - 80, "#111111") + rect(W - 6, 40, 6, H - 80, "#111111")
    pins = []
    groups = [("RS485", ["PE", "B−", "A+"]), ("7-36 V", ["−", "+"]),
              (None, ["DI8", "DI7", "DI6", "DI5", "DI4", "DI3", "DI2", "DI1", "COM", "DGND"])]
    x = 16
    for title, labs in groups:
        x0 = x
        for lab in labs:
            o += rect(x - 5, 4, 10, 22, "#43a047", "#1b5e20", 0.5, 1) + _screw(x, 15, 3.6) + line(x, 0, x, 11.4, "#757575", 0.9)
            o += tx(x, 34, lab, 3.4 if len(lab) > 3 else 3.9, "#ffffff")
            pins.append((x, 0))
            x += 10
        if title:
            o += rect(x0 - 5, 37, (len(labs) - 1) * 10 + 10, 8, "#1565c0" if title == "RS485" else "#c62828", rx=1)
            o += tx(x0 - 5 + ((len(labs) - 1) * 10 + 10) / 2, 43, title, 4.2, "#ffffff")
        x += 10
    o += rect(232, 6, 22, 14, "#bdbdbd", "#616161", 0.6, 3) + tx(243, 34, "USB-C", 4.4, "#ffffff")
    o += rect(262, 4, 30, 24, "#cfd8dc", "#607d8b", 0.6, 2) + rect(268, 10, 18, 12, "#455a64", rx=1) + tx(277, 34, "ETH", 4.4, "#ffffff")
    o += rect(300, 0, 14, 26, "#c9a227", "#8d6e00", 0.6, 2) + tx(307, 34, "ANT", 4.4, "#ffffff")
    o += circ(222, 12, 2.4, "#e040fb") + tx(222, 22, "RGB", 3.6, "#ffffff", "normal")
    o += tx(W / 2, 74, T("AUTOMATE ESP32-S3"), 10, "#ffffff")
    o += tx(W / 2, 87, T("8 entrées TOR · 8 sorties relais · Wi-Fi · Ethernet · RS485"), 5.6, "#90caf9", "normal")
    o += '<path d="M14 96 H346" stroke="#1e88e5" stroke-width="1.2"/>'
    cx = 20
    for ch in range(8, 0, -1):
        gx = cx
        o += tx(gx + 10, 112, f"CH{ch}", 6, "#ffffff")
        o += (f'<path d="M{gx} 132 H{gx + 4} M{gx + 16} 132 H{gx + 20} M{gx + 16} 132 L{gx + 5} 126" stroke="#ffffff" stroke-width="0.9" fill="none"/>'
              f'<path d="M{gx + 2} 132 V140 M{gx + 10} 120 V132 M{gx + 18} 132 V140" stroke="#90a4ae" stroke-width="0.6" fill="none"/>')
        for j, lab in enumerate(("NO", "COM", "NC")):
            x = gx + j * 10
            o += rect(x - 5, H - 26, 10, 22, "#43a047", "#1b5e20", 0.5, 1) + _screw(x, H - 15, 3.6) + line(x, H - 11.4, x, H, "#757575", 0.9)
            o += tx(x, H - 30, lab, 3.6, "#ffffff", "normal")
            pins.append((x, H))
        cx += 40
    return W, H, o, pins


add("aut_esp32s3_8ro", "Automate industriel ESP32-S3 – 8 entrées TOR, 8 sorties relais (Wi-Fi, Ethernet, RS485)", AUT,
    func=lambda p: _esp_8ro()[:3], pins=_esp_8ro()[3], pin_names="")
SCALES["aut_esp32s3_8ro"] = 1.0
LABELS["aut_esp32s3_8ro"] = "A1"


# ---------------------------------------------------------------- vues plus réelles (sans logo ni marque)
def _scr(cx, cy, fam):
    """Borne à vis vue de face, dans son logement."""
    if fam == "logo":
        well, head, edge = "#2f363b", "#c9ced2", "#7b858c"
    else:
        well, head, edge = "#3a3a36", "#d9d9d4", "#8d8d86"
    return (rect(cx - 7, cy - 7, 14, 14, well, rx=2) + circ(cx, cy, 5.2, head, edge, 0.7)
            + line(cx - 3.2, cy + 3.2, cx + 3.2, cy - 3.2, "#4a4a46", 1.3))


def _relay_mark(cx, y, col):
    """« 1 ⟋ 2 » : contact de relais entre les deux bornes d'une sortie."""
    return (tx(cx - 10, y, "1", 6, col, "normal") + tx(cx + 10, y, "2", 6, col, "normal")
            + f'<path d="M{cx - 6} {y - 2} H{cx - 3} L{cx + 3} {y - 7} M{cx + 3} {y - 2} H{cx + 6}" stroke="{col}" stroke-width="0.9" fill="none"/>')


_REAL = {
    # famille, taille : largeur, entrées CC, entrées CA, sorties (paires), sorties isolées à commun
    ("zelio", 10): (280, ["I1", "I2", "IB", "IC", "ID", "IE"], ["I1", "I2", "I3", "I4", "I5", "I6"],
                    [f"Q{k}" for k in range(1, 5)], []),
    ("zelio", 26): (500, ["I1", "I2", "I3", "I4", "I5", "I6", "I7", "I8", "I9", "IA", "IB", "IC", "ID", "IE", "IF", "IG", "−"],
                    ["I1", "I2", "I3", "I4", "I5", "I6", "I7", "I8", "I9", "IA", "IB", "IC", "ID", "IE", "IF", "IG"],
                    [f"Q{k}" for k in range(1, 8)], ["C", "Q8", "Q9", "QA"]),
    ("logo", 12): (290, ["I1", "I2", "I3", "I4", None, "I5", "I6", "I7", "I8"], None, [f"Q{k}" for k in range(1, 5)], []),
    ("logo", 20): (500, ["I1", "I2", "I3", "I4", None, "I5", "I6", "I7", "I8", None, "I9", "I10", "I11", "I12"], None,
                   [f"Q{k}" for k in range(1, 9)], []),
    ("millenium", 12): (280, ["I1", "I2", "I3", "I4", "IB", "IC", "ID", "IE"], None, [f"O{k}" for k in range(1, 5)], []),
    ("millenium", 20): (500, ["I1", "I2", "I3", "I4", "I5", "I6", "IB", "IC", "ID", "IE", "IF", "IG"], None,
                        [f"O{k}" for k in range(1, 9)], []),
}


def _real_plc(fam, size, tension):
    W, ins_dc, ins_ac, outs, singles = _REAL[(fam, size)]
    H = 300
    dc = tension.endswith("DC")
    ins = ins_dc if (dc or not ins_ac) else ins_ac
    sup = _supply(tension, "logo" if fam == "logo" else "zelio")
    volt = {"24 V DC": "24VDC", "24 V AC": "24VAC", "230 V AC": "100-240VAC"}[tension]
    if fam == "logo":
        body, band, face, ink, edge = "#59636a", "#4b545a", "#66717a", "#ffffff", "#2f363b"
    else:
        body, band, face, ink, edge = "#ecece7", "#e2e2dc", "#f4f4f0", "#2b2b28", "#b5b5ad"
    o = rect(1, 6, W - 2, H - 12, body, edge, 1.2, 5)
    o += rect(1, 6, W - 2, 64, band, edge, 0.8, 5) + rect(1, H - 70, W - 2, 64, band, edge, 0.8, 5)
    o += rect(8, 74, W - 16, H - 148, face, edge, 0.8, 4)
    o += rect(W / 2 - 24, H - 6, 48, 6, "#9e9e96", rx=1)                         # clip pour rail DIN
    pins = []
    # ---- bornes du haut : alimentation, puis entrées
    tops = list(sup) + [None] + list(ins)
    x = 30
    for lab in tops:
        if lab is None:
            if fam == "logo" and x > 60:
                o += circ(x, 22, 4, "#2f363b")                                    # trou de détrompage
            x += 20 if fam != "logo" or x < 60 else 20
            continue
        o += line(x, 0, x, 15, "#757575", 0.9) + _scr(x, 22, fam)
        o += tx(x, 41, lab, 6.6, ink)
        pins.append((x, 0))
        x += 20
    # textes imprimés sous les bornes du haut
    if fam == "zelio":
        o += tx(40, 56, volt, 6.4, ink)
        if size == 10:
            o += tx(112, 52, ("Inputs I1...I2 " + volt) if dc else ("Inputs I1...I6 " + volt), 5.8, ink, "normal", "start")
            if dc:
                o += tx(190, 52, "IB...IE", 5.8, ink, "normal", "start") + tx(190, 60, "Analog or 24VDC", 5.8, ink, "normal", "start")
        else:
            o += tx(112, 52, "Inputs I1...IA " + volt, 5.8, ink, "normal", "start")
            if dc:
                o += tx(300, 52, "IB...IG", 5.8, ink, "normal", "start") + tx(300, 60, "Analog or 24VDC", 5.8, ink, "normal", "start")
    elif fam == "logo":
        o += tx(14, 22, "X", 5.6, ink, "normal") + tx(14, 30, "10", 5.6, ink, "normal")
        o += tx(W - 14, 56, ("INPUT %dx" % len([i for i in ins if i])) + ("DC" if dc else "AC/DC"), 5.8, ink, "normal", "end")
        o += tx(W - 14, 64, volt.replace("100-240VAC", "AC/DC 115...240V"), 5.4, ink, "normal", "end")
    else:
        o += tx(40, 56, volt, 6.4, ink) + tx(W - 20, 56, "DC INPUT" if dc else "AC INPUT", 6.4, ink, "bold", "end")
    # ---- bornes du bas : sorties relais
    n = len(outs) + (1 if singles else 0)
    span = W - 40 - (len(singles) * 20 if singles else 0)
    step = span / len(outs)
    for k, q in enumerate(outs):
        c = round((20 + step * (k + 0.5)) / 10) * 10          # bornes sur la grille
        for dx in (-10, 10):
            o += _scr(c + dx, H - 22, fam) + line(c + dx, H - 15, c + dx, H, "#757575", 0.9)
            pins.append((c + dx, H))
        o += _relay_mark(c, H - 38, ink) + tx(c, H - 48, q, 6.6, ink)
    for j, lab in enumerate(singles):
        c = W - 20 - (len(singles) - 1 - j) * 20
        o += _scr(c, H - 22, fam) + line(c, H - 15, c, H, "#757575", 0.9) + tx(c, H - 40, lab, 6.6, ink)
        pins.append((c, H))
    # ---- face avant
    if fam == "zelio":
        o += rect(16, 82, 150, 86, "#d6d6cf", "#a9a9a1", 0.8, 3) + rect(24, 90, 134, 70, "#3a4033", rx=2)
        o += rect(176, 86, 34, 64, "#efefea", "#b5b5ad", 0.8, 2) + rect(186, 96, 14, 6, "#c9c9c2", rx=1)
        for k, ar in enumerate(("◀", "▼", "▲", "▶")):
            o += circ(32 + k * 30, 194, 10, "#3f454d", "#23272c", 0.8) + tx(32 + k * 30, 214, ar, 6, ink, "normal")
        o += circ(152, 194, 10, "#28a99c", "#1b7a71", 0.8) + tx(152, 214, "Menu / Ok", 5.6, ink, "normal")
        o += circ(190, 194, 9, "#fbfbf8", "#a9a9a1", 0.8)
        ox = 210 if size == 10 else 240
        o += tx(ox, 184, "Outputs", 6, ink, "normal", "start")
        o += tx(ox, 193, "Q1...Q4 : Relay 8A" if size == 10 else "Q1...Q8 : Relay 8A and Q9...QA : Relay 5A", 5.2, ink, "normal", "start")
    elif fam == "logo":
        o += rect(16, 80, 132, 106, "#1e2226", rx=3) + rect(24, 90, 116, 82, "#38423f", rx=2)
        o += rect(24, 174, 8, 6, "#3fbf5f") + tx(36, 179, "LAN", 5, ink, "normal", "start") if size == 12 else ""
        cx, cy = 200 if size == 12 else 190, 128
        for dx, dy, ar in ((0, -22, "▲"), (-22, 0, "◀"), (22, 0, "▶"), (0, 22, "▼")):
            o += rect(cx + dx - 9, cy + dy - 9, 18, 18, "#9aa3aa", "#4b545a", 0.6, 3) + tx(cx + dx, cy + dy + 3, ar, 7, "#2f363b", "normal")
        o += rect(cx - 30, cy + 40, 22, 15, "#3d454b", "#2f363b", 0.6, 3) + tx(cx - 19, cy + 51, "ESC", 6, "#ffffff")
        o += rect(cx + 8, cy + 40, 22, 15, "#3fbf7f" if size == 12 else "#7fc4c0", "#2f363b", 0.6, 3) + tx(cx + 19, cy + 51, "OK", 6, "#ffffff")
        o += rect(cx + 34, 84, 36, 22, "#4b545a", "#2f363b", 0.6, 2) if size == 12 else rect(cx + 50, 86, 60, 20, "#4b545a", rx=2)
        o += tx(14, H - 22, "X", 5.6, ink, "normal") + tx(14, H - 14, "11", 5.6, ink, "normal")
        o += tx(16, H - 76, "OUTPUT %dxRELAY/10A" % len(outs), 5.8, ink, "normal", "start")
    else:
        o += rect(14, 80, W - 120 if size == 20 else W - 28, 120, "#c8dcf0", "#7fa8d2", 1, 6)
        o += rect(26, 88, 150, 64, "#2f3a30" if size == 12 else "#b6c48a", rx=2)
        if size == 20:
            for r, s in enumerate((T("Bonjour !"), "  12:05   RUN", "I: 1100 0000")):
                o += tx(34, 102 + r * 14, s, 9, "#1f2a10", "normal", "start")
        o += rect(186, 90, 20, 40, "#f4f4f0", "#9fb7cf", 0.8, 2) if size == 12 else rect(W - 96, 84, 74, 110, "#f4f4f0", "#c9c9c2", 0.8, 3)
        for k, (lab, col) in enumerate((("A", "#6d7480"), ("B", "#6d7480"), ("ESC", "#ff5a36"), ("−", "#6d7480"), ("+", "#6d7480"), ("OK", "#3fbf5f"))):
            bx = 32 + k * 28
            o += f'<ellipse cx="{bx}" cy="176" rx="11" ry="8" fill="{col}" stroke="#3d434b" stroke-width="0.7"/>'
            o += tx(bx, 164, lab, 6, "#1d3557", "normal")
        o += tx(16, H - 76, "RELAY OUTPUT 8A", 7, ink, "bold", "start")
    return W, H, o, pins


def _real_symbol(sid, name, fam, size):
    pins = _real_plc(fam, size, "24 V DC")[3]
    add(sid, name, AUT, params=[("tension", "Alimentation", "24 V DC", TENSIONS)],
        func=lambda p, fam=fam, size=size: _real_plc(fam, size, p.get("tension", "24 V DC"))[:3], pins=pins, pin_names="")
    LABELS[sid] = "A1"


_real_symbol("aut_zelio_10r", "Relais programmable type Zelio, vue réelle – 6 entrées, 4 sorties relais", "zelio", 10)
_real_symbol("aut_zelio_26r", "Relais programmable type Zelio, vue réelle – 16 entrées, 10 sorties relais", "zelio", 26)
_real_symbol("aut_logo_12r", "Module logique type LOGO, vue réelle – 8 entrées, 4 sorties relais", "logo", 12)
_real_symbol("aut_logo_20r", "Module logique type LOGO, vue réelle – 12 entrées, 8 sorties relais", "logo", 20)
_real_symbol("aut_mil_12r", "Module logique type Millenium 3, vue réelle – 8 entrées, 4 sorties relais", "millenium", 12)
_real_symbol("aut_mil_20r", "Module logique type Millenium 3, vue réelle – 12 entrées, 8 sorties relais", "millenium", 20)
