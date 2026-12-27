"""Éléments dessinés par-dessus les pages : symboles, traits, fils, murs, cotes, textes, images, champs."""
import base64
import math

from PySide6.QtCore import QByteArray, QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QImage, QPainterPath, QPen,
                           QPolygonF, QTransform)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QGraphicsItem, QApplication

from .symbols import BY_ID

MM = 72 / 25.4                 # points par millimètre
GRID_UNIT = 2.5 * MM / 10      # 10 unités de symbole = 2,5 mm
POLY_TYPES = ("line", "wire", "wall", "freehand", "highlight", "dim")
FIELD_TYPES = ("field_text", "field_check", "field_combo", "field_radio", "field_sig", "field_link")
BOX_TYPES = ("rect", "ellipse", "image", "node", "table", "chart", "textbox") + FIELD_TYPES

_svg_cache = {}
_img_cache = {}


def pts_per_cm(denom):
    """Points papier pour 1 cm réel à l'échelle 1/denom."""
    return 10 * MM / denom


def text_font(size, bold=False, family="Helvetica", italic=False, underline=False):
    f = QFont(family or "Helvetica")
    f.setPixelSize(100)
    f.setBold(bold)
    f.setItalic(italic)
    f.setUnderline(underline)
    return f


# ---------------------------------------------------------------------- formules dans les textes
# √{…}          racine : la barre couvre tout le contenu
# {haut|bas}    fraction : numérateur au-dessus, dénominateur en dessous, trait aussi long que le plus large, centrés
# Les deux s'imbriquent : {√{U}|2}, √{{a|b}}, {{1|2}|3}…

def _match(s, i):
    """Indice de l'accolade fermante qui correspond à s[i] == "{" (ou -1)."""
    depth = 0
    for j in range(i, len(s)):
        if s[j] == "{":
            depth += 1
        elif s[j] == "}":
            depth -= 1
            if depth == 0:
                return j
    return -1


def _top_bar(s):
    depth = 0
    for j, c in enumerate(s):
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        elif c == "|" and depth == 0:
            return j
    return -1


# ---- tailles de caractères à l'intérieur d'un texte (1.3.5)
# Un caractère « invisible » (zone privée d'Unicode) donne la taille de ce qui suit, en % de la taille du texte :
# chr(0xE100 + 150) = 150 %. L'effet s'arrête à la fin de la ligne.
SIZE_BASE, SIZE_MIN, SIZE_MAX = 0xE100, 20, 1000

# Caractères spéciaux dessinés trop petits par les polices : taille donnée à l'insertion (chiffres et lettres : inchangés)
SYMBOL_SCALE = {"∼": 2.0, "⎓": 1.7, "⏚": 1.5, "∞": 1.4, "→": 1.4, "←": 1.4, "↔": 1.4, "⇒": 1.4, "≈": 1.3, "×": 1.3,
                "⊕": 1.3, "±": 1.2, "≤": 1.2, "≥": 1.2, "≠": 1.2, "÷": 1.25, "¬": 1.2, "½": 1.25, "¼": 1.25, "·": 1.7,
                "°": 1.2, "∈": 1.2, "∀": 1.1, "∫": 1.25, "∑": 1.2, "²": 1.2, "³": 1.2, "₁": 1.2, "₂": 1.2, "₃": 1.2}
# signes à garder à mi-hauteur des lettres quand on les agrandit
CENTERED = set("∼⎓⏚∞→←↔⇒≈×⊕±≤≥≠÷¬·∈")


def size_mark(pct):
    return chr(SIZE_BASE + int(max(SIZE_MIN, min(SIZE_MAX, round(pct)))))


def mark_value(c):
    """Pourcentage porté par un repère de taille (0 si c'est un caractère ordinaire)."""
    v = ord(c) - SIZE_BASE
    return v if SIZE_MIN <= v <= SIZE_MAX else 0


def split_sizes(text):
    """(texte sans repères, taille en % de chaque caractère)."""
    out, sizes, cur = [], [], 100
    for c in text or "":
        v = mark_value(c)
        if v:
            cur = v
            continue
        if c == "\n":
            cur = 100
        out.append(c)
        sizes.append(100 if c == "\n" else cur)
    return "".join(out), sizes


def join_sizes(plain, sizes):
    out, cur = [], 100
    for c, z in zip(plain, sizes):
        if c == "\n":
            cur = 100
        elif z != cur:
            out.append(size_mark(z))
            cur = z
        out.append(c)
    return "".join(out)


def plain_text(text):
    """Texte sans les repères de taille (recherche, traduction, presse-papiers…)."""
    return "".join(c for c in text or "" if not mark_value(c))


def retype(old, new_plain):
    """Texte modifié dans une case ordinaire : les tailles de ce qui n'a pas changé sont gardées."""
    import difflib
    p, z = split_sizes(old)
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, p, new_plain, autojunk=False).get_opcodes():
        if op == "equal":
            out += z[i1:i2]
        elif j2 > j1:
            if i2 - i1 == j2 - j1:                      # remplacement lettre pour lettre
                near = z[i1:i2]
            else:
                k = i1 - 1
                near = 100
                if k >= 0 and p[k] != "\n":
                    near = round(z[k] / SYMBOL_SCALE[p[k]]) if p[k] in SYMBOL_SCALE and z[k] > 100 else z[k]
                near = [near] * (j2 - j1)
            out += near
    return join_sizes(new_plain, out)


def last_mark(s):
    return next((c for c in reversed(s) if mark_value(c)), "")


def fold_size(d):
    """Tout le texte a la même taille : elle devient la taille de l'élément (la case « pt » affiche la bonne valeur)."""
    p, z = split_sizes(d.get("text"))
    ref = {k for c, k in zip(p, z) if not c.isspace() and c not in SYMBOL_SCALE}
    if len(ref) == 1:
        k = ref.pop()
        if k != 100:
            d["size"] = round(d.get("size", 10) * k / 100, 1)
            d["text"] = join_sizes(p, [round(v * 100 / k) for v in z])


SIZE_STEPS = [3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 16, 18, 20, 22, 24, 26, 28, 32, 36, 40, 44, 48, 54, 60, 66, 72, 80, 88,
              96, 110, 130, 150, 175, 200]


def next_size(v, direction):
    """Taille suivante (A+) ou précédente (A−), comme dans un traitement de texte."""
    if direction > 0:
        return next((x for x in SIZE_STEPS if x > v + 0.25), v)
    return next((x for x in reversed(SIZE_STEPS) if x < v - 0.25), v)


def rich_parse(line):
    out, buf, i = [], "", 0
    while i < len(line):
        v = mark_value(line[i])
        if v:
            if buf:
                out.append(("t", buf)); buf = ""
            out.append(("z", v / 100))
            i += 1
            continue
        if line.startswith("√{", i):
            j = _match(line, i + 1)
            if j > 0:
                if buf:
                    out.append(("t", buf)); buf = ""
                out.append(("s", rich_parse(line[i + 2:j])))
                i = j + 1
                continue
        if line[i] == "{":
            j = _match(line, i)
            if j > 0:
                inner = line[i + 1:j]
                k = _top_bar(inner)
                if k >= 0:
                    if buf:
                        out.append(("t", buf)); buf = ""
                    out.append(("f", rich_parse(inner[:k].strip()), rich_parse(inner[k + 1:].strip())))
                    i = j + 1
                    continue
        buf += line[i]
        i += 1
    if buf:
        out.append(("t", buf))
    return out


def readable(text):
    """Texte à lire ou à traduire : sans repères de taille, fractions écrites a/b et racines √(…)."""
    def flat(nodes):
        out = ""
        for n in nodes:
            if n[0] == "t":
                out += n[1]
            elif n[0] == "s":
                out += "√(" + flat(n[1]) + ")"
            elif n[0] == "f":
                a, b = (flat(q).strip() for q in n[1:3])
                out += "/".join(f"({q})" if " " in q else q for q in (a, b))
        return out
    return "\n".join(flat(rich_parse(l)) for l in (text or "").split("\n"))


def rich_segments(line):
    """Compatibilité : segments à plat (« n » texte, « s » racine)."""
    return [("n", n[1]) if n[0] == "t" else ("s", "") for n in rich_parse(line) if n[0] != "z"]


FRAC_K = 0.8          # taille du numérateur et du dénominateur par rapport au texte


def _frac_k(sc):
    return max(min(0.55, sc), sc * FRAC_K)


def _is_symbol(txt):
    return bool(txt) and all(c in CENTERED or c == " " for c in txt) and not txt.isspace()


def _shift(fm, m, sc):
    """Descente d'un signe agrandi pour qu'il reste centré à mi-hauteur des lettres."""
    return fm.ascent() * 0.30 * (m - 1) * sc


def _measure(fm, nodes, sc):
    """(largeur, hauteur au-dessus de la ligne de base, hauteur en dessous) pour la police de 100 px × sc."""
    a, d, e = fm.ascent(), fm.descent(), fm.height()
    m, ms = 1.0, []
    for n in nodes:                                 # hauteur de la ligne : le plus grand caractère qu'elle contient
        if n[0] == "z":
            m = n[1]
        elif not (n[0] == "t" and (n[1].isspace() or (m > 1 and _is_symbol(n[1])))):
            ms.append(m)
    b = max(ms) if ms else 1.0
    w, up, dn = 0.0, a * sc * b, d * sc * b
    sc0, m = sc, 1.0
    for n in nodes:
        if n[0] == "z":
            m = n[1]
            sc = sc0 * m
        elif n[0] == "t":
            w += fm.horizontalAdvance(n[1]) * sc
            if m > 1 and _is_symbol(n[1]):
                r, sh = fm.tightBoundingRect(n[1]), _shift(fm, m, sc0)
                up = max(up, -r.top() * sc - sh)
                dn = max(dn, r.bottom() * sc + sh)
        elif n[0] == "s":
            iw, iu, idn = _measure(fm, n[1], sc)
            w += iw + e * 0.62 * sc
            up = max(up, iu + a * 0.12 * sc)
            dn = max(dn, idn)
        else:
            k = _frac_k(sc)
            nw, nu, nd = _measure(fm, n[1], k)
            dw, du, dd = _measure(fm, n[2], k)
            axis, gap, pad = a * 0.30 * sc, a * 0.10 * sc, a * 0.14 * sc
            w += max(nw, dw) + 2 * pad
            up = max(up, axis + gap + nd + nu)
            dn = max(dn, gap + du + dd - axis)
    return w, up, dn


def _draw(p, fm, nodes, x, base, sc):
    a, e = fm.ascent(), fm.height()
    sc0, m = sc, 1.0
    for n in nodes:
        if n[0] == "z":
            m = n[1]
            sc = sc0 * m
        elif n[0] == "t":
            p.save()
            p.translate(x, base + (_shift(fm, m, sc0) if m > 1 and _is_symbol(n[1]) else 0))
            p.scale(sc, sc)
            p.drawText(QPointF(0, 0), n[1])
            p.restore()
            x += fm.horizontalAdvance(n[1]) * sc
        elif n[0] == "s":
            iw, iu, idn = _measure(fm, n[1], sc)
            top = base - max(iu + a * 0.08 * sc, a * 0.95 * sc)
            path = QPainterPath(QPointF(x, base - a * 0.38 * sc))
            path.lineTo(x + e * 0.1 * sc, base - a * 0.46 * sc)
            path.lineTo(x + e * 0.24 * sc, base + max(idn, fm.descent() * 0.25 * sc))
            path.lineTo(x + e * 0.44 * sc, top)
            path.lineTo(x + e * 0.52 * sc + iw + e * 0.08 * sc, top)
            pen = QPen(p.pen().color(), max(4.0, e * 0.055) * sc)
            pen.setJoinStyle(Qt.RoundJoin)
            pen.setCapStyle(Qt.RoundCap)
            p.save()
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
            p.restore()
            _draw(p, fm, n[1], x + e * 0.52 * sc, base, sc)
            x += iw + e * 0.62 * sc
        else:
            k = _frac_k(sc)
            nw, nu, nd = _measure(fm, n[1], k)
            dw, du, dd = _measure(fm, n[2], k)
            axis, gap, pad = a * 0.30 * sc, a * 0.10 * sc, a * 0.14 * sc
            bw = max(nw, dw)
            bar = base - axis
            pen = QPen(p.pen().color(), max(3.0, e * 0.05) * sc)
            pen.setCapStyle(Qt.FlatCap)
            p.save()
            p.setPen(pen)
            p.drawLine(QPointF(x + pad * 0.5, bar), QPointF(x + bw + pad * 1.5, bar))
            p.restore()
            _draw(p, fm, n[1], x + pad + (bw - nw) / 2, bar - gap - nd, k)
            _draw(p, fm, n[2], x + pad + (bw - dw) / 2, bar + gap + du, k)
            x += bw + 2 * pad
    return x


def rich_width(fm, line):
    return _measure(fm, rich_parse(line), 1.0)[0]


def rich_extent(fm, line):
    """(hauteur au-dessus de la ligne de base, en dessous) : plus grandes qu'une ligne normale s'il y a une fraction."""
    _, up, dn = _measure(fm, rich_parse(line), 1.0)
    return up, dn


def draw_rich(p, fm, x, base, line):
    return _draw(p, fm, rich_parse(line), x, base, 1.0)


def rich_layout(fm, lines):
    """Lignes de base successives (police 100 px) et hauteur totale, en tenant compte des fractions."""
    lead = fm.lineSpacing() - fm.ascent() - fm.descent()
    bases, y = [], 0.0
    for l in lines:
        up, dn = rich_extent(fm, l)
        bases.append(y + up)
        y += up + dn + lead
    return bases, y


def split_words(para):
    """Mots séparés par les espaces, sans couper une formule {…|…} ou √{…}."""
    out, cur, depth = [], "", 0
    for c in para:
        if c == "{":
            depth += 1
        elif c == "}":
            depth = max(0, depth - 1)
        if c == " " and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += c
    out.append(cur)
    return out


def item_font(d):
    return text_font(d.get("size", 10), d.get("bold", False), d.get("font", "Helvetica"),
                     d.get("italic", False), d.get("underline", False))


class PItem(QGraphicsItem):
    def __init__(self, d):
        super().__init__()
        self.d = dict(d)
        self.d.setdefault("angle", 0.0)
        self.d.setdefault("fh", False)
        self.d.setdefault("fv", False)
        self.d.setdefault("color", "#000000")
        self.d.setdefault("sw", 1.0)
        if not self.d.get("uid"):
            import uuid
            self.d["uid"] = uuid.uuid4().hex[:10]
        self.setFlags(QGraphicsItem.ItemIsSelectable | QGraphicsItem.ItemIsMovable
                      | QGraphicsItem.ItemSendsGeometryChanges)
        self.setPos(self.d.get("x", 0), self.d.get("y", 0))
        self.setZValue(self.d.get("z", 1))
        self._br = QRectF()
        self.update_geom()

    # ------------------------------------------------------------ géométrie
    @property
    def typ(self):
        return self.d["type"]

    def plan_denom(self):
        s = self.scene()
        return getattr(s, "plan_denom", 50) if s else 50

    def sym(self):
        return BY_ID.get(self.d.get("sym"))

    def sym_unit(self):
        s = self.sym()
        base = pts_per_cm(self.plan_denom()) if s and s.kind == "real" else GRID_UNIT
        return base * self.d.get("scale", 1.0)

    def local_rect(self):
        t = self.typ
        if t == "symbol":
            s = self.sym()
            if not s:
                return QRectF(0, 0, 20, 20)
            w, h, _ = s.geometry(self.d.get("params"))
            u = self.sym_unit()
            return QRectF(0, 0, w * u, h * u)
        if t == "textbox":
            w = max(10.0, self.d.get("w", 150))
            return QRectF(0, 0, w, max(self.d.get("h", 20), self.textbox_height(w)))
        if t in BOX_TYPES:
            return QRectF(0, 0, self.d.get("w", 50), self.d.get("h", 30))
        if t == "text":
            return self.text_rect()
        pts = self.points()
        if not pts:
            return QRectF(0, 0, 1, 1)
        xs = [p.x() for p in pts]
        ys = [p.y() for p in pts]
        return QRectF(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))

    def points(self):
        return [QPointF(x, y) for x, y in self.d.get("pts", [])]

    def text_rect(self):
        size = self.d.get("size", 10)
        fm = QFontMetricsF(item_font(self.d))
        lines = (self.d.get("text") or " ").split("\n")
        k = size / 100
        w = max(rich_width(fm, l) for l in lines) * k
        h = rich_layout(fm, lines)[1] * k
        return QRectF(0, 0, max(w, 2), h)

    def apply_transform(self):
        c = self.local_rect().center()
        t = QTransform()
        t.translate(c.x(), c.y())
        t.rotate(-self.d["angle"])   # angle compté dans le sens trigonométrique
        t.scale(-1 if self.d["fh"] else 1, -1 if self.d["fv"] else 1)
        t.translate(-c.x(), -c.y())
        self.setTransform(t)

    def update_geom(self):
        self.prepareGeometryChange()
        r = self.local_rect()
        pad = self.d.get("sw", 1) * 2 + 2 + (10 if self.d.get("plugs") else 0)
        if self.typ == "wall":
            pad += self.d.get("thick", 20) * pts_per_cm(self.plan_denom()) / 2
        if self.typ == "highlight":
            pad += self.d.get("sw", 10) / 2
        if self.typ == "dim":
            pad += 14
        if self.typ == "line" and self.d.get("arrow", "none") != "none":
            pad += 8
        self._br = r.adjusted(-pad, -pad, pad, pad)
        if self.typ == "symbol" and getattr(self.sym(), "perso", False):
            self._br = self._br.united(self.sym().extent(self.sym_unit()).adjusted(-pad, -pad, pad, pad))
        self.apply_transform()
        lab = self.label_rect_local()
        if lab is not None:
            self._br = self._br.united(lab)
        if self.typ == "node":
            self._br = self._br.united(self.node_extra_rect().adjusted(-3, -3, 3, 3))
        self.update()

    def boundingRect(self):
        return self._br

    def shape(self):
        p = QPainterPath()
        if self.typ in POLY_TYPES:
            path = QPainterPath()
            pts = self.points()
            if self.typ == "wire":
                path, _ = self.wire_path()
            elif pts:
                path.moveTo(pts[0])
                for q in pts[1:]:
                    path.lineTo(q)
            from PySide6.QtGui import QPainterPathStroker
            st = QPainterPathStroker()
            w = 8
            if self.typ == "wall":
                w = max(8, self.d.get("thick", 20) * pts_per_cm(self.plan_denom()))
            if self.typ == "highlight":
                w = self.d.get("sw", 10)
            st.setWidth(w)
            return st.createStroke(path)
        p.addRect(self.local_rect().adjusted(-2, -2, 2, 2))
        return p

    # ------------------------------------------------------------ repère (étiquette non tournée)
    def label_frame(self):
        """Repère d'étiquette : coordonnées 'pos' sans rotation."""
        return self.transform().mapRect(self.local_rect())

    def pin_labels(self):
        """Numéros de bornes (A1, A2, 13, 14…) placés près de chaque borne, toujours horizontaux."""
        s = self.sym() if self.typ == "symbol" else None
        names = (self.d.get("pins") or "").split()
        fixed = self.upright_texts(s)
        if not s or not s.pins or not names:
            return fixed
        u = self.sym_unit()
        tr = self.transform()
        fc = tr.map(self.local_rect().center())
        fs = self.d.get("label_size", 7) * 0.8
        fm = QFontMetricsF(text_font(fs))
        out = []
        for (px, py), name in zip(self.sym_pins(), names):
            if name == "_":                         # borne sans nom
                continue
            fp = tr.map(QPointF(px * u, py * u))
            dx, dy = fp.x() - fc.x(), fp.y() - fc.y()
            w = fm.horizontalAdvance(name) * fs / 100
            h = fm.height() * fs / 100
            spot = s.label_spot(px, py) if getattr(s, "perso", False) else None
            if spot:                                    # photo : le nom s'écrit juste à l'extérieur de l'image
                e = tr.map(QPointF(spot[0][0] * u, spot[0][1] * u))
                o = tr.map(QPointF(*spot[1])) - tr.map(QPointF(0, 0))
                if abs(o.x()) >= abs(o.y()):
                    out.append((name, QRectF(e.x() + 1.5 if o.x() > 0 else e.x() - 1.5 - w, e.y() - h + 0.6, w, h), fs))
                else:
                    out.append((name, QRectF(e.x() + 1.2, e.y() + 0.5 if o.y() > 0 else e.y() - h - 0.5, w, h), fs))
                continue
            side = self.pin_side(px, py)
            if (abs(dx) >= abs(dy)) if side is None else side:      # borne à gauche / à droite : numéro au-dessus du fil
                x = fp.x() + 1 if dx < 0 else fp.x() - 1 - w
                y = fp.y() - h - 0.3
            else:                       # borne en haut / en bas : numéro à droite du fil
                x = fp.x() + 1.5
                y = fp.y() + 0.3 if dy < 0 else fp.y() - h - 0.3
            out.append((name, QRectF(x, y, w, h), fs))
        return out + fixed

    def pin_side(self, px, py):
        """Le fil arrive-t-il à l'horizontale (True) ou à la verticale (False) sur cette borne ? None si on ne sait pas."""
        g = self.sym().geometry(self.d.get("params"))
        d = sorted(((px, 1, 0), (g[0] - px, 1, 0), (py, 0, 1), (g[1] - py, 0, 1)))
        if d[0][0] > 0.5 or (d[1][0] <= 0.5 and d[1][1] != d[0][1]):
            return None
        tr = self.transform()
        v = tr.map(QPointF(d[0][1], d[0][2])) - tr.map(QPointF(0, 0))
        return abs(v.x()) >= abs(v.y())

    def upright_texts(self, s):
        """Textes du symbole écrits horizontalement quelle que soit la rotation ou le miroir."""
        if not s or not getattr(s, "texts", None):
            return []
        u = self.sym_unit()
        tr = self.transform()
        out = []
        texts = s.texts
        if callable(texts):
            texts = texts({**s.defaults(), **(self.d.get("params") or {})})
        for (x, y, txt, size, bold) in texts:
            fs = size * u
            fm = QFontMetricsF(text_font(fs, bold))
            w = fm.horizontalAdvance(txt) * fs / 100
            h = fm.height() * fs / 100
            c = tr.map(QPointF(x * u, y * u))
            out.append((txt, QRectF(c.x() - w / 2, c.y() - h / 2, w, h), fs))
        return out

    def label_rect_local(self):
        if self.typ != "symbol":
            return None
        inv, _ = self.transform().inverted()
        res = None
        for _, r, _ in self.pin_labels():
            rr = inv.mapRect(r).adjusted(-2, -2, 2, 2)
            res = rr if res is None else res.united(rr)
        lab = self.d.get("label")
        if not lab:
            self._label_rect = None
            return res
        r = self.label_frame()
        fs = self.d.get("label_size", 7)
        fm = QFontMetricsF(text_font(fs, True))
        w = fm.horizontalAdvance(lab) * fs / 100
        h = fm.height() * fs / 100
        pos = self.d.get("label_pos", "auto")
        s_in = self.sym()
        if s_in is not None and s_in.label_at and pos == "auto":
            u = self.sym_unit()
            c = self.transform().map(QPointF(s_in.label_at[0] * u, s_in.label_at[1] * u))
            fs2 = fs * getattr(s_in, "label_scale", 1.6)
            fm2 = QFontMetricsF(text_font(fs2, True))
            w = fm2.horizontalAdvance(lab) * fs2 / 100
            h = fm2.height() * fs2 / 100
            lr = QRectF(c.x() - w / 2, c.y() - h / 2, w, h)
            self._label_rect = lr
            self._label_fs = fs2
            lr2 = inv.mapRect(lr).adjusted(-2, -2, 2, 2)
            return lr2 if res is None else res.united(lr2)
        self._label_fs = fs
        if pos == "auto":
            # fils horizontaux -> repère au-dessus ; fils verticaux -> repère à gauche
            s = self.sym()
            pos = "haut"
            if s and len(s.pins) >= 2:
                # fils plutôt verticaux (bornes en haut / en bas) -> repère à gauche
                tr = self.transform()
                u = self.sym_unit()
                c = tr.map(self.local_rect().center())
                dx = dy = 0.0
                for (px, py) in self.sym_pins():
                    q = tr.map(QPointF(px * u, py * u))
                    dx += abs(q.x() - c.x())
                    dy += abs(q.y() - c.y())
                sides = [self.pin_side(px, py) for px, py in self.sym_pins()]
                if dy > dx or (None not in sides and not any(sides)):
                    pos = "gauche"
        if pos == "droite":
            lr = QRectF(r.right() + 2, r.center().y() - h / 2, w, h)
        elif pos == "gauche":
            lr = QRectF(r.left() - 2 - w, r.center().y() - h / 2, w, h)
        elif pos == "bas":
            lr = QRectF(r.center().x() - w / 2, r.bottom() + 1, w, h)
        else:
            lr = QRectF(r.center().x() - w / 2, r.top() - 1 - h, w, h)
        self._label_rect = lr
        lr2 = inv.mapRect(lr).adjusted(-2, -2, 2, 2)
        return lr2 if res is None else res.united(lr2)

    # ------------------------------------------------------------ déplacement aimanté
    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionChange and self.scene():
            s = self.scene()
            if (getattr(s, "snap", False) and not getattr(s, "no_snap", False)
                    and not (QApplication.keyboardModifiers() & Qt.AltModifier)):
                g = s.grid_step
                rg = getattr(s, "rigid", None)
                if rg and id(self) in rg["init"]:       # plusieurs éléments : même décalage pour tous, sur la grille
                    p0, a = rg["init"][id(self)], rg["anchor"]
                    t = a + value - p0
                    return p0 + QPointF(round(t.x() / g) * g, round(t.y() / g) * g) - a
                return QPointF(round(value.x() / g) * g, round(value.y() / g) * g)
        if change == QGraphicsItem.ItemPositionHasChanged and self.scene():
            cb = getattr(self.scene(), "on_moved", None)
            if cb and self.typ in ("symbol", "node") and not getattr(self, "is_temp", False):
                cb(self)
        return super().itemChange(change, value)

    # ------------------------------------------------------------ bornes de connexion
    def sym_pins(self):
        """Bornes du symbole, en unités du dessin (leur nombre peut dépendre des réglages : bornier…)."""
        s = self.sym()
        return s.pins_for(self.d.get("params")) if s else []

    def set_params(self, **new):
        """Change des réglages du symbole ; les fils restent sur la même borne quand la numérotation interne change."""
        s = self.sym()
        old = self.sym_pins()
        self.d["params"] = {**s.defaults(), **(self.d.get("params") or {}), **new}
        now = self.sym_pins()
        if s.pins_fn and len(old) != len(now) and self.scene() is not None:
            place = {p: i for i, p in enumerate(now)}
            for w in self.scene().items():
                d = getattr(w, "d", {})
                for e in ("ca", "cb"):
                    c = d.get(e) if d.get("type") == "wire" else None
                    if c and c[0] == self.d.get("uid") and c[1] < len(old):
                        i = place.get(old[c[1]])
                        if i is None:
                            d.pop(e)                    # la borne a été retirée : le fil reste, décroché
                        else:
                            d[e] = [c[0], i]
        self.update_geom()

    def pins_scene(self):
        """Points de connexion en coordonnées de scène (centre pour les symboles de plan)."""
        if self.typ == "node":
            return [self.mapToScene(q) for q in self.node_pins()]
        if self.typ != "symbol":
            return []
        s = self.sym()
        if not s:
            return []
        u = self.sym_unit()
        if s.pins:
            return [self.mapToScene(QPointF(x * u, y * u)) for x, y in self.sym_pins()]
        return [self.mapToScene(self.local_rect().center())]

    # ------------------------------------------------------------ dessin
    def pen(self, width=None, dash=None):
        p = QPen(QColor(self.d["color"]))
        p.setWidthF(width if width is not None else self.d["sw"])
        p.setCapStyle(Qt.RoundCap)
        p.setJoinStyle(Qt.RoundJoin)
        dash = dash if dash is not None else self.d.get("dash", "solid")
        if dash == "dash":
            p.setDashPattern([4, 3])
        elif dash == "short":                       # tirets courts
            p.setDashPattern([2, 2.2])
        elif dash == "fine":                        # petits points : plus fins que les pointillés
            p.setWidthF(p.widthF() * 0.6)
            p.setDashPattern([0.1, 3])
        elif dash == "dot":
            p.setDashPattern([0.1, 2.5])
        elif dash == "dashdot":
            p.setDashPattern([6, 2.5, 0.1, 2.5])
        return p

    def paint(self, painter, option, widget=None):
        painter.setRenderHint(painter.RenderHint.Antialiasing)
        exporting = getattr(self.scene(), "exporting", False)
        t = self.typ
        getattr(self, "paint_" + t)(painter, exporting)
        if t == "symbol" and (self.d.get("label") or self.d.get("pins") or getattr(self.sym(), "texts", None)):
            self.paint_label(painter)
        if self.isSelected() and not exporting:
            painter.save()
            pen = QPen(QColor("#1e88e5"), 0)
            pen.setStyle(Qt.DashLine)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(self.local_rect().adjusted(-2, -2, 2, 2))
            if self.resizable():
                wt = painter.worldTransform()
                k = (wt.m11() ** 2 + wt.m12() ** 2) ** 0.5 or 1
                hs = 7 / k
                c = self.local_rect().bottomRight()
                painter.setPen(QPen(QColor("#ffffff"), 0))
                painter.setBrush(QColor("#1e88e5"))
                painter.drawRect(QRectF(c.x() - hs / 2, c.y() - hs / 2, hs, hs))
            elif self.typ in ("wire", "line", "dim") and len(self.scene().selectedItems()) == 1:
                wt = painter.worldTransform()
                k = (wt.m11() ** 2 + wt.m12() ** 2) ** 0.5 or 1
                painter.setPen(QPen(QColor("#ffffff"), 0))
                for kind, _i, q in self.path_handles():
                    q = self.mapFromScene(q)
                    if kind == "segment":               # déplacer ce morceau du fil
                        hs = 6 / k
                        painter.setBrush(QColor("#42a5f5"))
                        painter.drawRect(QRectF(q.x() - hs / 2, q.y() - hs / 2, hs, hs))
                    else:                               # allonger, raccourcir, raccorder ailleurs
                        painter.setBrush(QColor("#1e88e5"))
                        painter.drawEllipse(q, 4.5 / k, 4.5 / k)
            painter.restore()

    def paint_symbol(self, p, exp):
        s = self.sym()
        if not s:
            return
        u = self.sym_unit()
        if getattr(s, "perso", False):              # bibliothèque personnelle : dessin fait d'éléments PDF DUO
            t = self.transform()
            lin = QTransform(t.m11(), t.m12(), t.m21(), t.m22(), 0, 0)
            s.draw(p, u, self.d["color"], self.d["sw"], exp, lin * getattr(self, "_lin", QTransform()))
            return
        sw_units = self.d["sw"] / u
        from .i18n import LANG     # textes écrits sur certains appareils : dans la langue de l'interface
        key = (s.id, repr(sorted((self.d.get("params") or {}).items())), self.d["color"], round(sw_units, 3), LANG)
        r = _svg_cache.get(key)
        if r is None:
            r = QSvgRenderer(QByteArray(s.svg(self.d["color"], sw_units, self.d.get("params")).encode()))
            _svg_cache[key] = r
        r.render(p, self.local_rect())

    def paint_label(self, p):
        self.label_rect_local()
        inv, _ = self.transform().inverted()
        texts = [(n, r, fs, False) for n, r, fs in self.pin_labels()]
        if self.d.get("label") and self._label_rect is not None:
            texts.append((self.d["label"], self._label_rect, getattr(self, "_label_fs", self.d.get("label_size", 7)), True))
        base = inv * p.transform()
        for txt, lr, fs, bold in texts:
            p.save()
            p.setTransform(base)
            p.translate(lr.left(), lr.top())
            p.scale(fs / 100, fs / 100)
            p.setFont(text_font(fs, bold))
            p.setPen(QColor(self.d["color"]))
            fm = QFontMetricsF(p.font())
            p.drawText(QPointF(0, fm.ascent()), txt)
            p.restore()

    def _polyline(self, p, pen):
        pts = self.points()
        if len(pts) < 2:
            return pts
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPolyline(QPolygonF(pts))
        return pts

    def paint_chart(self, p, exp):
        from . import chart
        chart.paint(p, self.d, self.d.get("w", 200), self.d.get("h", 120))

    def _two_tone(self, p, path):
        """Conducteur bicolore (terre vert et jaune) : les deux couleurs se suivent, en longueurs égales bien visibles."""
        w = max(1.8, self.d["sw"])                      # plus fin, l'œil mélange les deux couleurs
        n = max(6.5, 3.2 * w) / w
        dash = self.pen(w)
        if dash.style() != Qt.SolidLine:                # trait en tirets ou mixte : un motif vert, un motif jaune…
            m = list(dash.dashPattern())
            tour = sum(m)
            m[-1] += tour
            p.setBrush(Qt.NoBrush)
            for c, off in ((self.d["color"], 0), (self.d["color2"], tour)):
                dash.setColor(QColor(c))
                dash.setDashPattern(m)
                dash.setDashOffset(off)
                p.setPen(dash)
                p.drawPath(path)
            return
        pen = QPen(QColor(self.d["color"]), w, Qt.SolidLine, Qt.FlatCap, Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        pen.setColor(QColor(self.d["color2"]))
        pen.setDashPattern([n, n])
        pen.setDashOffset(n)                            # le bout raccordé à la borne est vert
        p.setPen(pen)
        p.drawPath(path)

    def paint_line(self, p, exp):
        if self.d.get("color2") and len(self.points()) >= 2:
            pts = self.points()
            path = QPainterPath(pts[0])
            for q in pts[1:]:
                path.lineTo(q)
            self._two_tone(p, path)
            p.setPen(self.pen())
        else:
            pts = self._polyline(p, self.pen())
        if len(pts) < 2:
            return
        a = self.d.get("arrow", "none")
        if a in ("end", "both"):
            self._arrow_head(p, pts[-2], pts[-1])
        if a in ("start", "both"):
            self._arrow_head(p, pts[1], pts[0])

    def _arrow_head(self, p, a, b):
        ang = math.atan2(b.y() - a.y(), b.x() - a.x())
        L = 3 + self.d["sw"] * 2.5
        pts = [b, QPointF(b.x() - L * math.cos(ang - 0.4), b.y() - L * math.sin(ang - 0.4)),
               QPointF(b.x() - L * math.cos(ang + 0.4), b.y() - L * math.sin(ang + 0.4))]
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.d["color"]))
        p.drawPolygon(QPolygonF(pts))

    def wire_path(self):
        pts = self.points()
        path = QPainterPath()
        if len(pts) < 2:
            return path, pts
        if self.d.get("route") == "curve":
            a, b = pts[0], pts[-1]
            dx = (b.x() - a.x()) * 0.5
            dy = (b.y() - a.y()) * 0.5
            horiz = abs(b.x() - a.x()) >= abs(b.y() - a.y())
            c1 = QPointF(a.x() + dx, a.y()) if horiz else QPointF(a.x(), a.y() + dy)
            c2 = QPointF(b.x() - dx, b.y()) if horiz else QPointF(b.x(), b.y() - dy)
            path.moveTo(a)
            path.cubicTo(c1, c2, b)
            return path, [c2, b]
        path.moveTo(pts[0])
        for q in pts[1:]:
            path.lineTo(q)
        return path, pts

    def paint_wire(self, p, exp):
        path, tail = self.wire_path()
        if path.isEmpty():
            return
        if self.d.get("color2"):
            self._two_tone(p, path)
        else:
            p.setPen(self.pen())
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
        a = self.d.get("arrow", "none")
        if a in ("end", "both") and len(tail) >= 2:
            self._arrow_head(p, tail[-2], tail[-1])
        if a in ("mid",) and len(tail) >= 2:
            pts = self.points()
            i = max(0, len(pts) // 2 - 1)
            m = (pts[i] + pts[i + 1]) / 2
            self._arrow_head(p, pts[i], m)
        for q in self.d.get("dots", []):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(self.d["color"]))
            p.drawEllipse(QPointF(*q), 1.6 + self.d["sw"] * 0.3, 1.6 + self.d["sw"] * 0.3)

    def paint_freehand(self, p, exp):
        pts = self.points()
        if not self.d.get("plugs"):
            if self.d.get("color2") and len(pts) >= 2:
                path = QPainterPath(pts[0])
                for q in pts[1:]:
                    path.lineTo(q)
                self._two_tone(p, path)
            else:
                self._polyline(p, self.pen())
            return
        if len(pts) < 2:
            return
        # lissage du tracé
        path = QPainterPath(pts[0])
        for i in range(1, len(pts) - 1):
            mid = (pts[i] + pts[i + 1]) / 2
            path.quadTo(pts[i], mid)
        path.lineTo(pts[-1])
        if self.d.get("color2"):
            self._two_tone(p, path)
        else:
            p.setPen(self.pen())
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
        # fiches banane aux deux bouts
        for a, b in ((pts[min(3, len(pts) - 1)], pts[0]), (pts[max(-4, -len(pts))], pts[-1])):
            ang = math.degrees(math.atan2(b.y() - a.y(), b.x() - a.x()))
            p.save()
            p.translate(b)
            p.rotate(ang)
            sw = self.d["sw"]
            L, W = 4 + sw * 2.2, 1.6 + sw * 1.1
            p.setPen(QPen(QColor("#222222"), 0.4))
            p.setBrush(QColor(self.d["color"]))
            p.drawRoundedRect(QRectF(-L, -W, L, 2 * W), W * 0.6, W * 0.6)
            p.setBrush(QColor("#b0b0b0"))
            p.drawRoundedRect(QRectF(0, -W * 0.38, L * 0.55, W * 0.76), W * 0.3, W * 0.3)
            p.restore()

    def paint_highlight(self, p, exp):
        c = QColor(self.d["color"])
        c.setAlphaF(max(0.05, min(1.0, float(self.d.get("alpha", 0.35)))))
        pen = QPen(c, self.d["sw"])
        pen.setCapStyle(Qt.FlatCap)
        pen.setJoinStyle(Qt.RoundJoin)
        self._polyline(p, pen)

    def paint_wall(self, p, exp):
        pts = self.points()
        if len(pts) < 2:
            return
        w = self.d.get("thick", 20) * pts_per_cm(self.plan_denom())
        poly = QPolygonF(pts)
        outer = QPen(QColor(self.d["color"]), w + 2 * self.d["sw"] * 0.5)
        outer.setCapStyle(Qt.SquareCap)
        outer.setJoinStyle(Qt.MiterJoin)
        p.setPen(outer)
        p.drawPolyline(poly)
        inner = QPen(QColor(self.d.get("fill") or "#b0b0b0"), max(w - self.d["sw"], 0.1))
        inner.setCapStyle(Qt.SquareCap)
        inner.setJoinStyle(Qt.MiterJoin)
        p.setPen(inner)
        p.drawPolyline(poly)

    def paint_dim(self, p, exp):
        pts = self.points()
        if len(pts) < 2:
            return
        a, b = pts[0], pts[1]
        pen = self.pen(dash="solid")
        p.setPen(pen)
        p.drawLine(a, b)
        ang = math.atan2(b.y() - a.y(), b.x() - a.x())
        # traits obliques d'architecte + petites lignes d'attache
        for q in (a, b):
            d1 = QPointF(3 * math.cos(ang + math.pi / 4), 3 * math.sin(ang + math.pi / 4))
            p.drawLine(q - d1, q + d1)
            n = QPointF(-math.sin(ang) * 4, math.cos(ang) * 4)
            p.drawLine(q - n, q + n)
        length = math.hypot(b.x() - a.x(), b.y() - a.y())
        txt = self.d.get("text") or self.dim_text(length)
        size = self.d.get("size", 7)
        p.save()
        mid = (a + b) / 2
        p.translate(mid)
        deg = math.degrees(ang)
        if deg > 90 or deg <= -90:
            deg += 180
        p.rotate(deg)
        p.scale(size / 100, size / 100)
        f = text_font(size)
        p.setFont(f)
        fm = QFontMetricsF(f)
        p.setPen(QColor(self.d["color"]))
        p.drawText(QPointF(-fm.horizontalAdvance(txt) / 2, -fm.descent() - 120), txt)
        p.restore()

    def dim_text(self, length_pts):
        mode = self.d.get("unit", "real")
        if mode == "mm":
            return f"{length_pts / MM:.0f} mm"
        cm = length_pts / pts_per_cm(self.plan_denom())
        if cm >= 100:
            return f"{cm / 100:.2f} m".replace(".", ",")
        return f"{cm:.0f} cm"

    def paint_rect(self, p, exp):
        p.setPen(self.pen() if self.d["sw"] > 0 else Qt.NoPen)
        fill = self.d.get("fill")
        p.setBrush(QColor(fill) if fill else Qt.NoBrush)
        p.drawRect(self.local_rect())

    def table_grid(self):
        """Abscisses des colonnes et ordonnées des lignes (coordonnées locales)."""
        d = self.d
        cw, rh = d.get("colw") or [1.0], d.get("rowh") or [1.0]
        tc, tr = sum(cw) or 1, sum(rh) or 1
        xs, ys = [0.0], [0.0]
        for v in cw:
            xs.append(xs[-1] + v / tc * d["w"])
        for v in rh:
            ys.append(ys[-1] + v / tr * d["h"])
        return xs, ys

    def paint_table(self, p, exp):
        from . import table as TB
        d = TB.fix(self.d)
        xs, ys = self.table_grid()
        R, C = d["rows"], d["cols"]
        cov = TB.covered(d)
        vals = TB.compute(d)
        col = QColor(d.get("color", "#000000"))
        pen = QPen(col, max(0.1, d.get("sw", 0.8)))
        size = d.get("size", 9)
        k = size / 100
        fn = text_font(100)
        fb = text_font(100, bold=True)
        al = {"left": Qt.AlignLeft, "right": Qt.AlignRight}.get(d.get("align"), Qt.AlignHCenter)
        if d.get("fill"):
            p.fillRect(QRectF(0, 0, d["w"], d["h"]), QColor(d["fill"]))
        for r in range(R):
            for c in range(C):
                if (r, c) in cov:
                    continue
                rs, cs = (d["spans"].get(f"{r},{c}") or [1, 1])
                box = QRectF(xs[c], ys[r], xs[min(C, c + cs)] - xs[c], ys[min(R, r + rs)] - ys[r])
                head = d.get("header") and r == 0
                if head and d.get("head_fill"):
                    p.fillRect(box, QColor(d["head_fill"]))
                p.setPen(pen)
                p.setBrush(Qt.NoBrush)
                p.drawRect(box)
                txt = vals.get((r, c), "")
                if not txt:
                    continue
                a = al
                if TB.raw_number(txt) is not None and not head and d.get("align") != "center":
                    a = Qt.AlignRight
                p.save()
                p.setPen(col)
                p.setFont(fb if head else fn)
                p.translate(box.left(), box.top())
                p.scale(k, k)
                inner = QRectF(1.2 * MM / k, 0, box.width() / k - 2.4 * MM / k, box.height() / k)
                if "√{" in txt or ("{" in txt and "|" in txt):            # formule : racine, fraction
                    fmc = QFontMetricsF(fb if head else fn)
                    lines = txt.split("\n")
                    bases, th = rich_layout(fmc, lines)
                    y0 = inner.top() + (inner.height() - th) / 2
                    for line, base in zip(lines, bases):
                        lw = rich_width(fmc, line)
                        x = inner.left() if a & Qt.AlignLeft else inner.right() - lw if a & Qt.AlignRight \
                            else inner.left() + (inner.width() - lw) / 2
                        draw_rich(p, fmc, x, y0 + base, line)
                else:
                    p.drawText(inner, int(a | Qt.AlignVCenter | Qt.TextWordWrap), txt)
                p.restore()

    def paint_ellipse(self, p, exp):
        p.setPen(self.pen() if self.d["sw"] > 0 else Qt.NoPen)
        fill = self.d.get("fill")
        p.setBrush(QColor(fill) if fill else Qt.NoBrush)
        p.drawEllipse(self.local_rect())

    def paint_text(self, p, exp):
        size = self.d.get("size", 10)
        f = item_font(self.d)
        fm = QFontMetricsF(f)
        lines = (self.d.get("text") or "").split("\n")
        width = max(rich_width(fm, l) for l in lines) if lines else 0
        align = self.d.get("align", "left")
        p.save()
        p.scale(size / 100, size / 100)
        p.setFont(f)
        bg = self.d.get("bg")
        bases, _ = rich_layout(fm, lines)
        for line, base in zip(lines, bases):
            lw = rich_width(fm, line)
            x = 0 if align == "left" else (width - lw) / 2 if align == "center" else width - lw
            up, dn = rich_extent(fm, line)
            if bg and line:
                c = QColor(bg)
                c.setAlphaF(0.55)
                p.fillRect(QRectF(x - 6, base - up, lw + 12, up + dn), c)
            p.setPen(QColor(self.d["color"]))
            draw_rich(p, fm, x, base, line)
        p.restore()

    # ------------------------------------------------------------ zone de texte (retour à la ligne automatique)
    TB_PAD = 3.0

    def textbox_lines(self, w):
        """Lignes affichées : retours à la ligne de l'utilisateur + coupure automatique à la largeur de la zone."""
        size = self.d.get("size", 10)
        fm = QFontMetricsF(item_font(self.d))
        k = size / 100
        maxw = max(1.0, (w - 2 * self.TB_PAD) / k)
        out = []
        for para in (self.d.get("text") or "").split("\n"):
            cur = ""
            for wd in split_words(para):
                trial = cur + " " + wd if plain_text(cur) else cur + wd
                if plain_text(cur) and rich_width(fm, trial) > maxw:
                    out.append(cur)
                    cur = last_mark(cur) + wd                       # la taille en cours continue à la ligne suivante
                else:
                    cur = trial
                while rich_width(fm, cur) > maxw and len(plain_text(cur)) > 1:      # mot plus long que la zone
                    lead = next(i for i, c in enumerate(cur) if not mark_value(c)) + 1
                    n2 = len(cur)
                    while n2 > lead and rich_width(fm, cur[:n2]) > maxw:
                        n2 -= 1
                    out.append(cur[:n2])
                    cur = last_mark(cur[:n2]) + cur[n2:]
            out.append(cur)
        return out, fm, k

    def textbox_height(self, w):
        lines, fm, k = self.textbox_lines(w)
        return rich_layout(fm, lines)[1] * k + 2 * self.TB_PAD

    def paint_textbox(self, p, exp):
        r = self.local_rect()
        fill = self.d.get("fill")
        if fill or self.d.get("frame"):
            p.setPen(QPen(QColor(self.d["color"]), max(0.3, self.d.get("sw", 1.0) * 0.6)) if self.d.get("frame") else Qt.NoPen)
            p.setBrush(QColor(fill) if fill else Qt.NoBrush)
            p.drawRect(r)
        elif not exp:                                   # repère discret à l'écran, invisible à l'export
            pen = QPen(QColor(120, 144, 156, 90), 0)
            pen.setStyle(Qt.DotLine)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRect(r)
        lines, fm, k = self.textbox_lines(r.width())
        align = self.d.get("align", "left")
        p.save()
        p.translate(self.TB_PAD, self.TB_PAD)
        p.scale(k, k)
        p.setFont(item_font(self.d))
        p.setPen(QColor(self.d["color"]))
        inner = (r.width() - 2 * self.TB_PAD) / k
        bases, _ = rich_layout(fm, lines)
        for line, base in zip(lines, bases):
            lw = rich_width(fm, line)
            x = 0 if align == "left" else (inner - lw) / 2 if align == "center" else inner - lw
            draw_rich(p, fm, x, base, line)
        p.restore()

    def image(self):
        key = self.d.get("png", "")[:64] + str(len(self.d.get("png", "")))
        img = _img_cache.get(key)
        if img is None:
            img = QImage.fromData(base64.b64decode(self.d.get("png", "")))
            _img_cache[key] = img
        return img

    def paint_image(self, p, exp):
        p.setRenderHint(p.RenderHint.SmoothPixmapTransform)
        p.drawImage(self.local_rect(), self.image())

    def _paint_signature(self, p, exp):
        """Cadre à signer à la main : imprimé avec le document ; la signature dessinée reste dedans."""
        r = self.local_rect()
        name = str(self.d.get("name") or "")
        fs = max(4.0, min(8.0, r.height() * 0.22))
        p.setPen(QPen(QColor("#5e35b1"), 0.7))
        p.setBrush(Qt.NoBrush if exp else QColor(94, 53, 177, 18))
        p.drawRect(r)
        p.save()
        p.translate(r.left() + 3, r.top() + 1.5)
        p.scale(fs / 100, fs / 100)
        p.setFont(text_font(fs))
        p.setPen(QColor("#5f6368"))
        p.drawText(QPointF(0, QFontMetricsF(p.font()).ascent()), name + (" :" if name else ""))
        p.restore()
        if self.d.get("png"):
            img = self.image()
            box = r.adjusted(3, min(fs + 2, r.height() * 0.3), -3, -2)
            k = min(box.width() / max(1, img.width()), box.height() / max(1, img.height()))
            w, h = img.width() * k, img.height() * k
            p.setRenderHint(p.RenderHint.SmoothPixmapTransform)
            p.drawImage(QRectF(box.center().x() - w / 2, box.center().y() - h / 2, w, h), img)

    def _paint_field(self, p, exp):
        if self.typ == "field_sig" and self.d.get("sig", "main") == "main":
            self._paint_signature(p, exp)
            return
        if exp:
            return
        t = self.typ
        r = self.local_rect()
        col = QColor("#1565c0") if t == "field_link" else QColor("#7b1fa2")
        pen = QPen(col, 0.8)
        pen.setStyle(Qt.DashLine)
        p.setPen(pen)
        p.setBrush(QColor(col.red(), col.green(), col.blue(), 22))
        if t == "field_radio":
            p.drawEllipse(r)
            if self.d.get("value"):
                p.setBrush(col)
                p.drawEllipse(r.adjusted(r.width() * .28, r.height() * .28, -r.width() * .28, -r.height() * .28))
        else:
            p.drawRect(r)
        if t == "field_check" and self.d.get("value"):
            p.drawLine(r.topLeft(), r.bottomRight())
            p.drawLine(r.topRight(), r.bottomLeft())
        if t == "field_combo":
            s = min(r.height() * 0.5, 8)
            c = QPointF(r.right() - s, r.center().y())
            p.setBrush(col)
            p.drawPolygon(QPolygonF([c + QPointF(-s / 2, -s / 4), c + QPointF(s / 2, -s / 4), c + QPointF(0, s / 3)]))
        val = self.d.get("value")
        if t in ("field_text", "field_combo") and val:
            p.save()
            fs = min(r.height() * 0.62, 11)
            f = text_font(fs)
            fm = QFontMetricsF(f)
            p.translate(r.left() + 3, r.center().y() - fm.height() * fs / 200)
            p.scale(fs / 100, fs / 100)
            p.setFont(f)
            p.setPen(QColor("#111111"))
            p.drawText(QPointF(0, fm.ascent()), str(val))
            p.restore()
            p.setPen(pen)
        caption = {"field_sig": "✍ Certificat : ", "field_link": "🔗 ", "field_combo": "▾ "}.get(t, "")
        txt = caption + (self.d.get("url") or (f"page {self.d.get('page')}" if t == "field_link" else "")
                         if t == "field_link" else self.d.get("name", ""))
        p.save()
        p.translate(r.left() + 2, r.top() + 2)
        p.scale(0.06, 0.06)
        p.setPen(col)
        p.setFont(text_font(6))
        p.drawText(QPointF(0, 80), txt)
        p.restore()

    paint_field_text = paint_field_check = paint_field_combo = _paint_field
    paint_field_radio = paint_field_sig = paint_field_link = _paint_field

    # ------------------------------------------------------------ formes avec texte (GRAFCET, algorigramme, carte mentale)
    def node_pins(self):
        r = self.local_rect()
        w, h = r.width(), r.height()
        sh = self.d.get("shape", "rect")
        if sh == "transition":
            return [QPointF(w / 2, 0), QPointF(w / 2, h)]
        if sh == "step_cond":
            return [QPointF(w * 0.86, -4 * MM), QPointF(w, h / 2), QPointF(w / 2, h), QPointF(0, h / 2)]
        if sh in ("and_bar", "or_bar"):
            return [QPointF(w * k, y) for y in (0, h) for k in (1 / 6, 0.5, 5 / 6)]
        if sh in ("action", "action_cond"):
            return [QPointF(0, h / 2)]
        if sh == "renvoi":
            return [QPointF(0, h / 2)]
        st = self.step_stub()
        return [QPointF(w / 2, -st), QPointF(w, h / 2), QPointF(w / 2, h + st), QPointF(0, h / 2)]

    def step_stub(self):
        """Longueur du petit fil dessiné au-dessus et au-dessous d'une étape (pour y accrocher la transition)."""
        if self.d.get("stubs") and self.d.get("shape") in ("step", "step_init", "macro"):
            return 2.5 * MM
        return 0.0

    def node_font(self):
        return text_font(self.d.get("size", 9), self.d.get("bold", False), self.d.get("font", "Helvetica"),
                         self.d.get("italic", False))

    def node_text_box(self):
        """Zone où s'écrit le texte (coordonnées locales)."""
        r = self.local_rect()
        sh = self.d.get("shape", "rect")
        if sh == "transition":
            fs = self.d.get("size", 9)
            fm = QFontMetricsF(self.node_font())
            lines = (self.d.get("text") or "").split("\n")
            tw = max((rich_width(fm, l) for l in lines), default=0) * fs / 100
            th = rich_layout(fm, lines)[1] * fs / 100
            x = r.width() / 2 + 6 * MM
            return QRectF(x, r.height() / 2 - th / 2, tw + 2, th), Qt.AlignLeft | Qt.AlignVCenter
        if sh in ("action", "action_cond"):
            stub = 5 * MM
            q = self.d.get("qual")
            x = stub + (8 * MM if q else 0)
            return QRectF(x, 0, r.width() - x, r.height()), Qt.AlignCenter
        if sh == "para":
            return r.adjusted(r.height() * 0.35, 0, -r.height() * 0.35, 0), Qt.AlignCenter
        if sh == "subprog":
            return r.adjusted(4 * MM / 2, 0, -4 * MM / 2, 0), Qt.AlignCenter
        if sh == "renvoi":
            return r.adjusted(r.height() * 0.6, 0, 0, 0), Qt.AlignCenter
        return r, Qt.AlignCenter

    def node_extra_rect(self):
        box, _ = self.node_text_box()
        r = self.local_rect().united(box)
        if self.d.get("shape") == "step_cond":
            r = r.united(QRectF(0, -4.5 * MM, 45 * MM, 4.5 * MM))
        if self.d.get("shape") == "action_cond":
            r = r.united(QRectF(0, -5.5 * MM, self.local_rect().width() + 40 * MM, 5.5 * MM))
        if self.d.get("shape") == "transition" and self.d.get("label"):
            r = r.united(QRectF(-14 * MM, 0, 14 * MM, self.local_rect().height()))
        st = self.step_stub()
        if st:
            r = r.united(self.local_rect().adjusted(0, -st, 0, st))
        return r

    def paint_node(self, p, exp):
        r = self.local_rect()
        w, h = r.width(), r.height()
        sh = self.d.get("shape", "rect")
        pen = self.pen()
        p.setPen(pen)
        fill = self.d.get("fill")
        p.setBrush(QColor(fill) if fill else Qt.NoBrush)
        if sh == "zone":
            p.setBrush(Qt.NoBrush)
            p.drawRect(r)
            if self.d.get("text"):
                self._draw_text(p, QRectF(3 * MM, 1.5 * MM, w - 6 * MM, 6 * MM), self.d["text"], Qt.AlignLeft | Qt.AlignVCenter)
            return
        st = self.step_stub()
        if st:
            p.drawLine(QPointF(w / 2, -st), QPointF(w / 2, 0))
            p.drawLine(QPointF(w / 2, h), QPointF(w / 2, h + st))
        if sh in ("rect", "step"):
            p.drawRect(r)
        elif sh == "cartouche":
            self._paint_cartouche(p, r)
            return
        elif sh == "step_cond":
            p.drawRect(r)
            xc = w * 0.86
            p.drawLine(QPointF(xc, 0), QPointF(xc, -4 * MM))
            if self.d.get("cond"):
                self._draw_text(p, QRectF(xc + 1.5 * MM, -4 * MM, 40 * MM, 4 * MM), self.d["cond"],
                                Qt.AlignLeft | Qt.AlignVCenter, 0.85)
        elif sh == "step_init":
            p.drawRect(r)
            k = min(w, h) * 0.12
            p.setBrush(Qt.NoBrush)
            p.drawRect(r.adjusted(k, k, -k, -k))
        elif sh == "macro":
            p.drawRect(r)
            k = h * 0.14
            p.drawLine(QPointF(0, k), QPointF(w, k))
            p.drawLine(QPointF(0, h - k), QPointF(w, h - k))
        elif sh == "round":
            p.drawRoundedRect(r, min(h / 2, 4 * MM), min(h / 2, 4 * MM))
        elif sh == "terminal":
            p.drawRoundedRect(r, h / 2, h / 2)
        elif sh == "ellipse":
            p.drawEllipse(r)
        elif sh == "diamond":
            p.drawPolygon(QPolygonF([QPointF(w / 2, 0), QPointF(w, h / 2), QPointF(w / 2, h), QPointF(0, h / 2)]))
        elif sh == "para":
            k = h * 0.35
            p.drawPolygon(QPolygonF([QPointF(k, 0), QPointF(w, 0), QPointF(w - k, h), QPointF(0, h)]))
        elif sh == "hex":
            k = h * 0.35
            p.drawPolygon(QPolygonF([QPointF(k, 0), QPointF(w - k, 0), QPointF(w, h / 2), QPointF(w - k, h),
                                     QPointF(k, h), QPointF(0, h / 2)]))
        elif sh == "subprog":
            p.drawRect(r)
            k = 2 * MM
            p.drawLine(QPointF(k, 0), QPointF(k, h))
            p.drawLine(QPointF(w - k, 0), QPointF(w - k, h))
        elif sh == "note":
            k = min(w, h) * 0.25
            p.drawPolygon(QPolygonF([QPointF(0, 0), QPointF(w - k, 0), QPointF(w, k), QPointF(w, h), QPointF(0, h)]))
            p.drawPolyline(QPolygonF([QPointF(w - k, 0), QPointF(w - k, k), QPointF(w, k)]))
        elif sh == "action_cond":
            # action conditionnelle (NF EN 60848) : trait vertical au-dessus du rectangle d'action,
            # la condition (assignation) s'écrit à droite du trait
            stub = 5 * MM
            p.drawLine(QPointF(0, h / 2), QPointF(stub, h / 2))
            p.drawRect(QRectF(stub, 0, w - stub, h))
            if self.d.get("qual"):
                p.drawLine(QPointF(stub + 8 * MM, 0), QPointF(stub + 8 * MM, h))
                self._draw_text(p, QRectF(stub, 0, 8 * MM, h), self.d["qual"], Qt.AlignCenter, 0.85)
            xc = stub + (w - stub) / 2
            p.drawLine(QPointF(xc, 0), QPointF(xc, -5 * MM))
            if self.d.get("cond"):
                self._draw_text(p, QRectF(xc + 1.5 * MM, -5 * MM, 40 * MM, 4.5 * MM), self.d["cond"],
                                Qt.AlignLeft | Qt.AlignVCenter, 0.85)
        elif sh == "action":
            stub = 5 * MM
            p.drawLine(QPointF(0, h / 2), QPointF(stub, h / 2))
            p.drawRect(QRectF(stub, 0, w - stub, h))
            if self.d.get("qual"):
                p.drawLine(QPointF(stub + 8 * MM, 0), QPointF(stub + 8 * MM, h))
                self._draw_text(p, QRectF(stub, 0, 8 * MM, h), self.d["qual"], Qt.AlignCenter, 0.85)
        elif sh == "transition":
            p.drawLine(QPointF(w / 2, 0), QPointF(w / 2, h))
            bar = QPen(QColor(self.d["color"]), max(1.6, self.d["sw"] * 1.8))
            bar.setCapStyle(Qt.FlatCap)
            p.setPen(bar)
            p.drawLine(QPointF(w / 2 - 4 * MM, h / 2), QPointF(w / 2 + 4 * MM, h / 2))
            p.setPen(pen)
            if self.d.get("label"):
                self._draw_text(p, QRectF(-14 * MM, 0, 14 * MM + w / 2 - 5 * MM, h), self.d["label"],
                                Qt.AlignRight | Qt.AlignVCenter, 0.85)
        elif sh == "and_bar":
            p.drawLine(QPointF(0, 0), QPointF(w, 0))
            p.drawLine(QPointF(0, h), QPointF(w, h))
        elif sh == "or_bar":
            p.drawLine(QPointF(0, h / 2), QPointF(w, h / 2))
        elif sh == "renvoi":
            p.drawPolygon(QPolygonF([QPointF(0, h / 2), QPointF(h * 0.6, 0), QPointF(w, 0), QPointF(w, h),
                                     QPointF(h * 0.6, h)]))
        if self.d.get("active") and sh in ("step", "step_init"):
            p.setBrush(QColor(self.d["color"]))
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(w / 2, h * 0.8), 1.6, 1.6)
        box, align = self.node_text_box()
        if self.d.get("text"):
            self._draw_text(p, box, self.d["text"], align)

    def _paint_cartouche(self, p, r):
        w, h = r.width(), r.height()
        p.setBrush(QColor("#ffffff"))
        p.drawRect(r)
        row = h / 4
        p.setPen(QPen(QColor(self.d["color"]), self.d["sw"] * 0.6))
        for i in (1, 2, 3):
            p.drawLine(QPointF(0, row * i), QPointF(w, row * i))
        p.drawLine(QPointF(w * 0.6, row), QPointF(w * 0.6, h))
        d = self.d
        cells = [
            (QRectF(2, 0, w - 4, row), d.get("title", ""), 1.35, True),
            (QRectF(2, row, w * 0.6 - 4, row), f"Auteur : {d.get('author', '')}", 1, False),
            (QRectF(w * 0.6 + 2, row, w * 0.4 - 4, row), f"Classe : {d.get('classe', '')}", 1, False),
            (QRectF(2, row * 2, w * 0.6 - 4, row), f"{d.get('school', '')}", 1, False),
            (QRectF(w * 0.6 + 2, row * 2, w * 0.4 - 4, row), f"Échelle : {d.get('scale', '')}", 1, False),
            (QRectF(2, row * 3, w * 0.6 - 4, row), f"Date : {d.get('date', '')}", 1, False),
            (QRectF(w * 0.6 + 2, row * 3, w * 0.4 - 4, row), f"Folio : {d.get('folio', '')}", 1, False),
        ]
        bold0 = d.get("bold", False)
        for box, txt, sc, bold in cells:
            d["bold"] = bold
            self._draw_text(p, box, txt, Qt.AlignLeft | Qt.AlignVCenter, sc)
        d["bold"] = bold0

    def _draw_text(self, p, box, text, align, scale=1.0):
        fs = self.d.get("size", 9) * scale
        f = self.node_font()
        fm = QFontMetricsF(f)
        lines = text.split("\n")
        k = fs / 100
        bases, th = rich_layout(fm, lines)
        th *= k
        p.save()
        p.setPen(QColor(self.d.get("text_color") or self.d["color"]))
        p.setFont(f)
        if align & Qt.AlignVCenter or align == Qt.AlignCenter:
            y0 = box.top() + (box.height() - th) / 2
        else:
            y0 = box.top()
        for i, line in enumerate(lines):
            lw = rich_width(fm, line) * k
            if align & Qt.AlignLeft:
                x = box.left()
            elif align & Qt.AlignRight:
                x = box.right() - lw
            else:
                x = box.left() + (box.width() - lw) / 2
            p.save()
            p.translate(x, y0)
            p.scale(k, k)
            draw_rich(p, fm, 0, bases[i], line)
            p.restore()
        p.restore()

    # ------------------------------------------------------------ agrandissement à la souris
    # ------------------------------------------------------------ poignées d'un fil ou d'un trait
    def path_handles(self):
        """[(genre, indice, point scène)] : « bout » (extrémité), « coude » (sommet libre) ou « segment » (milieu)."""
        if self.typ not in ("wire", "line", "dim"):
            return []
        P = [self.mapToScene(q) for q in self.points()]
        n = len(P)
        if n < 2:
            return []
        out = [("bout", 0, P[0]), ("bout", n - 1, P[-1])]
        if self.d.get("route") == "curve":
            return out
        if self.typ == "wire" and self.is_ortho():
            for i in range(n - 1):
                if abs(P[i].x() - P[i + 1].x()) + abs(P[i].y() - P[i + 1].y()) > 6:
                    out.append(("segment", i, (P[i] + P[i + 1]) / 2))
        else:
            out += [("coude", i, P[i]) for i in range(1, n - 1)]
        return out

    def is_ortho(self):
        """Fil fait seulement de morceaux horizontaux et verticaux."""
        if self.d.get("route") in ("straight", "curve"):
            return False
        P = self.d.get("pts") or []
        return all(abs(a[0] - b[0]) < 0.05 or abs(a[1] - b[1]) < 0.05 for a, b in zip(P, P[1:]))

    def resizable(self):
        return self.typ in ("symbol", "image", "node", "rect", "ellipse", "text", "table", "chart", "textbox") + FIELD_TYPES

    def proportional(self):
        return self.typ in ("symbol", "image", "node", "text")

    def start_resize(self):
        self._rs = {"scale": self.d.get("scale", 1.0), "w": self.d.get("w"), "h": self.d.get("h"),
                    "size": self.d.get("size", 10), "rect": self.local_rect(), "d": dict(self.d)}

    def do_resize(self, scene_pt, keep_ratio):
        rs = getattr(self, "_rs", None)
        if not rs:
            return
        r0 = rs["rect"]
        inv, _ = (self.sceneTransform()).inverted()
        q = inv.map(scene_pt)
        fx = max(0.05, (q.x() - r0.left()) / max(r0.width(), 1e-6))
        fy = max(0.05, (q.y() - r0.top()) / max(r0.height(), 1e-6))
        f = max(fx, fy)
        st = getattr(self.sym(), "stretch", None) if self.typ == "symbol" else None
        if st:                                          # verrouillage mécanique : on allonge les pointillés
            key, lo, hi, step = st[:4]
            u = self.sym_unit() * (st[4] if len(st) > 4 else 1)         # bornier : 20 unités par borne
            v = max(lo, min(hi, round((q.x() - r0.left()) / u / step) * step))
            if v == (self.d.get("params") or {}).get(key):
                return
            keep = self.mapToScene(QPointF(0, 0))
            self.set_params(**{key: v})
            s, old = self.scene(), None
            if s is not None:
                old, s.no_snap = s.no_snap, True
            self.setPos(self.pos() + keep - self.mapToScene(QPointF(0, 0)))
            if s is not None:
                s.no_snap = old
            return
        if self.typ == "symbol":
            self.d["scale"] = round(max(0.1, rs["scale"] * f), 3)
        elif self.typ == "text":
            self.d["size"] = round(max(3, rs["size"] * f), 1)
        else:
            if keep_ratio or self.proportional():
                fx = fy = f
            self.d["w"] = max(2, rs["w"] * fx)
            self.d["h"] = max(2, rs["h"] * fy)
        self.update_geom()

    # ------------------------------------------------------------ sauvegarde
    def to_dict(self):
        d = dict(self.d)
        d["x"], d["y"], d["z"] = self.pos().x(), self.pos().y(), self.zValue()
        return d


def image_to_b64(img: QImage):
    from PySide6.QtCore import QBuffer, QIODevice
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return base64.b64encode(bytes(buf.data())).decode()
