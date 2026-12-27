"""Graphiques tirés d'un tableau : barres, lignes, points. Le dessin suit le tableau quand ses valeurs changent."""
import math
import re

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
                               QHBoxLayout, QLabel, QLineEdit, QMessageBox, QTableWidget, QTableWidgetItem, QToolButton,
                               QVBoxLayout, QWidget)

from . import calc
from . import table as TB
from .i18n import T
from .items import MM, PItem, text_font

KINDS = (("bar", "Barres verticales"), ("barh", "Barres horizontales"), ("line", "Lignes"), ("linep", "Lignes avec points"),
         ("xy", "Points (nuage X, Y)"), ("xyl", "Points reliés (X, Y)"))
XY = ("xy", "xyl")
# couleurs dans un ordre fixe, distinguables aussi par les daltoniens (ordre contrôlé) ; les points ont en plus des formes
COLORS = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
INK, INK2, GRID, AXIS = "#191919", "#5f6368", "#e3e6e9", "#9aa0a6"
MAX_SERIES, MAX_POINTS = len(COLORS), 500


# ---------------------------------------------------------------------- données
def grid(td, d):
    """Textes et nombres des cases choisies : liste de lignes de (texte, nombre ou None)."""
    td = TB.fix({**td, "dec": None})
    vals = TB.compute(td)
    rows = d.get("rows") if d.get("rows") is not None else range(td["rows"])
    cols = d.get("cols") if d.get("cols") is not None else range(td["cols"])
    out = []
    for r in rows:
        if 0 <= r < td["rows"]:
            line = [str(vals.get((r, c), "")).strip() for c in cols if 0 <= c < td["cols"]]
            out.append([(t, TB.raw_number(t)) for t in line])
    return out


def guess(g):
    """(première ligne = noms, première colonne = étiquettes), déduits du contenu."""
    if not g or not g[0]:
        return False, False
    text = lambda cell: cell[0] != "" and cell[1] is None
    body = g[1:]
    head = any(text(c) for c in g[0]) and any(c[1] is not None for l in body for c in l)
    first = [l[0] for l in (body if head else g)]
    left = len(g[0]) > 1 and any(text(c) for c in first)
    n = [c[1] for c in first if c[1] is not None]
    if head and not left and len(g[0]) > 1 and len(n) == len(first) >= 3:      # 0, 1, 2, 3… : c'est l'axe, pas une série
        left = all(b > a for a, b in zip(n, n[1:]))
    return head, left


def extract(td, d):
    """Données tracées : {"x": étiquettes, "xn": nombres ou None, "series": [{"name", "y"}], "xname"}."""
    g = grid(td, d)
    if not g or not g[0]:
        return {"x": [], "xn": None, "series": [], "xname": ""}
    if d.get("by") == "row":                            # séries en lignes : on retourne le tableau
        g = [list(l) for l in zip(*g)]
        head, left = bool(d.get("left")), bool(d.get("head"))
    else:
        head, left = bool(d.get("head")), bool(d.get("left"))
    xy = d.get("kind") in XY
    left = left or (xy and len(g[0]) > 1)               # nuage : la première colonne donne X
    names = [c[0] for c in g[0]] if head else [""] * len(g[0])
    body, nc = list(g[1:] if head else g), len(g[0])
    k0 = 1 if left else 0
    while body and all(c[0] == "" for c in body[-1]):   # lignes vides à la fin
        body.pop()
    body = body[:MAX_POINTS]
    x = [l[0][0] if left else str(i + 1) for i, l in enumerate(body)]
    xn = [l[0][1] if left else float(i + 1) for i, l in enumerate(body)] if xy else None
    series = []
    for k in range(k0, nc):
        y = [l[k][1] for l in body]
        if any(v is not None for v in y):
            series.append({"name": names[k] or f"{T('Série')} {len(series) + 1}", "y": y})
    return {"x": x, "xn": xn, "series": series[:MAX_SERIES], "xname": names[0] if left else "", "plus": len(series) > MAX_SERIES}


def nice(lo, hi, n=5):
    """Graduations rondes qui couvrent [lo, hi]."""
    if not (math.isfinite(lo) and math.isfinite(hi)):
        lo, hi = 0.0, 1.0
    if hi - lo < 1e-12 * max(1.0, abs(hi)):
        pad = abs(hi) * 0.5 or 1.0
        lo, hi = lo - pad, hi + pad
    raw = (hi - lo) / max(1, n)
    mag = 10 ** math.floor(math.log10(raw))
    step = next((m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw * 0.999), 10 * mag)
    a = math.floor(lo / step + 1e-9)
    b = math.ceil(hi / step - 1e-9)
    return [round(k * step, 12) for k in range(a, b + 1)]


def num(v):
    return TB.show_num(v).replace("-", "−")


# ---------------------------------------------------------------------- dessin
class Pen:
    """Petites aides : tout le texte est mesuré avant d'être écrit."""
    def __init__(self, p, size):
        self.p, self.size = p, size

    def fm(self, bold=False):
        return QFontMetricsF(text_font(100, bold))

    def w(self, t, k=1.0, bold=False):
        return self.fm(bold).horizontalAdvance(t) * self.size * k / 100

    def h(self, k=1.0):
        return self.fm().height() * self.size * k / 100

    def cut(self, t, width, k=1.0, bold=False):
        """Texte raccourci avec « … » s'il est trop long."""
        if self.w(t, k, bold) <= width:
            return t
        while t and self.w(t + "…", k, bold) > width:
            t = t[:-1]
        return t.rstrip() + "…" if t else ""

    def text(self, x, y, t, align="left", color=INK2, k=1.0, bold=False, angle=0):
        """Écrit t ; y = milieu de la ligne."""
        s = self.size * k / 100
        fm, p = self.fm(bold), self.p
        w = fm.horizontalAdvance(t)
        p.save()
        p.translate(x, y)
        p.rotate(angle)
        p.scale(s, s)
        p.setFont(text_font(100, bold))
        p.setPen(QColor(color))
        dx = {"left": 0, "center": -w / 2, "right": -w}[align]
        p.drawText(QPointF(dx, (fm.ascent() - fm.descent()) / 2), t)
        p.restore()


def marker(p, q, i, col, r=3.1):
    """Point avec un anneau blanc ; la forme change avec la série (lisible aussi en noir et blanc)."""
    p.setPen(QPen(QColor("#ffffff"), 1.1))
    p.setBrush(QColor(col))
    k = i % 4
    if k == 0:
        p.drawEllipse(q, r, r)
    elif k == 1:
        p.drawRect(QRectF(q.x() - r * .88, q.y() - r * .88, r * 1.76, r * 1.76))
    else:
        s = r * 1.3
        pts = [(0, -s), (s, s * .8), (-s, s * .8)] if k == 2 else [(0, -s), (s, 0), (0, s), (-s, 0)]
        p.drawPolygon(QPolygonF([q + QPointF(*a) for a in pts]))


def bar_path(r, side, rad):
    """Barre arrondie du côté de la valeur, droite sur l'axe."""
    rad = max(0.0, min(rad, r.width() / 2, r.height() / 2))
    pa = QPainterPath()
    pa.setFillRule(Qt.WindingFill)
    pa.addRoundedRect(r, rad, rad)
    flat = {"top": QRectF(r.left(), r.center().y(), r.width(), r.height() / 2),
            "bottom": QRectF(r.left(), r.top(), r.width(), r.height() / 2),
            "right": QRectF(r.left(), r.top(), r.width() / 2, r.height()),
            "left": QRectF(r.center().x(), r.top(), r.width() / 2, r.height())}[side]
    pa.addRect(flat)
    return pa.simplified()


def color_of(d, i):
    c = (d.get("colors") or {}).get(str(i))
    return c if c and QColor(c).isValid() else COLORS[i % len(COLORS)]


def bounds(vals, zero, lo, hi):
    vals = [v for v in vals if v is not None and math.isfinite(v)] or [0.0, 1.0]
    a, b = min(vals), max(vals)
    if zero:
        a, b = min(a, 0.0), max(b, 0.0)
    return (a if lo is None else lo), (b if hi is None else hi)


def axis(vals, zero, lo, hi, n):
    """Graduations et étendue ; les limites tapées par l'utilisateur sont respectées telles quelles."""
    a, b = bounds(vals, zero, lo, hi)
    if b <= a:
        a, b = (a, a + 1) if lo is not None else (b - 1, b) if hi is not None else (a, b)
    t = nice(a, b, n)
    a2, b2 = (t[0] if lo is None else a), (t[-1] if hi is None else b)
    return [v for v in t if a2 - 1e-9 <= v <= b2 + 1e-9], a2, b2


def paint(p, d, w, h):
    """Dessine le graphique dans un cadre w × h (en points)."""
    size = float(d.get("size", 8))
    t = Pen(p, size)
    data = d.get("data") or {}
    S, X = data.get("series") or [], data.get("x") or []
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(d.get("color", "#cfd4d9")), 0.6) if d.get("frame", True) else Qt.NoPen)
    p.setBrush(QColor(d["fill"]) if d.get("fill") else Qt.NoBrush)
    p.drawRect(QRectF(0, 0, w, h))
    pad = size * 0.9
    top = pad
    if d.get("title"):
        t.text(pad, top + t.h(1.25) / 2, t.cut(d["title"], w - 2 * pad, 1.25, True), color=INK, k=1.25, bold=True)
        top += t.h(1.25) + size * 0.35
    if not S:
        t.text(w / 2, h / 2, t.cut(T("Pas de nombre dans les cases choisies"), w - 2 * pad), "center")
        p.restore()
        return
    kind = d.get("kind", "bar")
    marks = kind in ("linep", "xy", "xyl")
    if len(S) > 1:                                      # légende dès deux séries, sur plusieurs lignes si besoin
        x, lh, key = pad, t.h(), size * 1.1
        for i, s in enumerate(S):
            name = t.cut(s["name"], min(w - 2 * pad - key * 1.5, w * 0.6))
            wd = key * 1.45 + t.w(name)
            if x > pad and x + wd > w - pad:
                x, top = pad, top + lh * 1.1
            q = QPointF(x + key / 2, top + lh / 2)
            if kind in ("bar", "barh"):
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(color_of(d, i)))
                p.drawRoundedRect(QRectF(q.x() - size * .4, q.y() - size * .4, size * .8, size * .8), 1.2, 1.2)
            else:
                if kind != "xy":
                    p.setPen(QPen(QColor(color_of(d, i)), 1.6, Qt.SolidLine, Qt.RoundCap))
                    p.drawLine(q - QPointF(key / 2, 0), q + QPointF(key / 2, 0))
                if marks:
                    marker(p, q, i, color_of(d, i), size * 0.36)
            t.text(x + key * 1.45, top + lh / 2, name)
            x += wd + size * 1.6
        top += lh + size * 0.4
    allv = [v for s in S for v in s["y"]]
    hor = kind == "barh"
    bars = kind in ("bar", "barh")
    show = bool(d.get("values"))
    left, right, bottom = pad, w - pad, h - pad
    if d.get("xtitle"):
        t.text((left + right) / 2, bottom - t.h() / 2, t.cut(d["xtitle"], right - left), "center")
        bottom -= t.h() + size * 0.25
    if d.get("ytitle"):
        t.text(left + t.h() / 2, (top + bottom) / 2, t.cut(d["ytitle"], bottom - top), "center", angle=-90)
        left += t.h() + size * 0.35
    zero = bars or d.get("zero", True)
    long_ = (right - left) if hor else (bottom - top)
    ticks, lo, hi = axis(allv, zero, d.get("ymin"), d.get("ymax"), max(2, min(7, int(long_ / (size * (5.5 if hor else 3.6))))))
    lab = [num(v) for v in ticks]
    top += t.h() * (1.0 if show and not hor else 0.5)

    if hor:                                             # -------- barres horizontales
        names_w = min(max((t.w(x) for x in X), default=0), (right - left) * 0.38)
        x0, x1 = left + names_w + size * 0.6, right - max(t.w(lab[-1]) / 2, (max(t.w(num(v)) for v in allv if v is not None) + size * .5)
                                                         if show else 0)
        y0, y1 = top, bottom - t.h() - size * 0.3
        if y1 - y0 < 4 or x1 - x0 < 4:                  # cadre trop petit pour un graphique
            p.restore()
            return
        fx = lambda v: x0 + (min(max(v, lo), hi) - lo) / (hi - lo) * (x1 - x0)
        for v, s in zip(ticks, lab):
            p.setPen(QPen(QColor(GRID), 0.6))
            p.drawLine(QPointF(fx(v), y0), QPointF(fx(v), y1))
        every = 1
        while every < len(ticks) and max(t.w(s) for s in lab) + size > (fx(ticks[1]) - fx(ticks[0])) * every:
            every += 1
        for k, (v, s) in enumerate(zip(ticks, lab)):
            if k % every == 0:
                t.text(fx(v), y1 + size * 0.3 + t.h() / 2, s, "center")
        band = (y1 - y0) / max(1, len(X))
        n = len(S)
        gap = 1.5 if n > 1 else 0
        th = max(0.6, min(24.0, (band * 0.74 - gap * (n - 1)) / n))
        base = fx(max(lo, min(hi, 0.0)))
        for i, name in enumerate(X):
            mid = y0 + band * (i + .5)
            if band >= t.h() * 0.9 or i % math.ceil(t.h() / band) == 0:
                t.text(x0 - size * 0.6, mid, t.cut(name, names_w), "right")
            for k, s in enumerate(S):
                v = s["y"][i]
                if v is None:
                    continue
                y = mid - (n * th + (n - 1) * gap) / 2 + k * (th + gap)
                a, b = sorted((base, fx(v)))
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(color_of(d, k)))
                p.drawPath(bar_path(QRectF(a, y, b - a, th), "right" if v >= 0 else "left", 3))
                if show and th >= t.h() * 0.62:
                    t.text(b + size * .3 if v >= 0 else a - size * .3, y + th / 2, num(v), "left" if v >= 0 else "right", INK, .95)
        p.setPen(QPen(QColor(AXIS), 0.8))
        p.drawLine(QPointF(base, y0), QPointF(base, y1))
        p.restore()
        return

    # -------- axe des valeurs à gauche
    xn = data.get("xn")
    x0, x1 = left + max(t.w(s) for s in lab) + size * 0.5, right
    if x1 - x0 < 8 or bottom - top < size * 2:          # cadre trop petit pour un graphique
        p.restore()
        return
    xy = kind in XY and xn
    if xy:
        pts_x = [v for v in xn if v is not None]
        xt, xlo, xhi = axis(pts_x, False, d.get("xmin"), d.get("xmax"), max(2, min(9, int((x1 - x0) / (size * 6)))))
        xl = [num(v) for v in xt]
        x1 -= t.w(xl[-1]) / 2 if xl else 0
        fx = lambda v: x0 + (v - xlo) / (xhi - xlo) * (x1 - x0)
        lines = [[s] for s in xl]
    else:
        band = (x1 - x0) / max(1, len(X))
        fx = lambda i: x0 + band * (i + .5)
        room = band - size * 0.3
        lines = []
        for name in X:                                  # étiquettes longues : sur deux lignes…
            if bars and t.w(name) > room and " " in name:
                a, b = "", name
                for m in re.finditer(" ", name):
                    if t.w(name[:m.start()]) <= room:
                        a, b = name[:m.start()], name[m.end():]
                lines.append([a, b] if a else [name])
            else:
                lines.append([name])
    slant = bars and any(t.w(s) > room for l in lines for s in l) and band >= t.h() * 0.75
    if slant:                                           # … ou inclinées, plutôt que coupées
        longest = max(t.w(x) for x in X)
        deep = min(longest * 0.71 + t.h() * 0.7, (bottom - top) * 0.42)
        lines = [[x] for x in X]
    nl = max((len(l) for l in lines), default=1)
    y0, y1 = top, bottom - (deep if slant else t.h() * nl) - size * 0.35
    if y1 - y0 < size:
        y1 = y0 + size
    fy = lambda v: y1 - (v - lo) / (hi - lo) * (y1 - y0)
    for v, s in zip(ticks, lab):
        p.setPen(QPen(QColor(GRID), 0.6))
        p.drawLine(QPointF(x0, fy(v)), QPointF(x1, fy(v)))
        t.text(x0 - size * 0.5, fy(v), s, "right")
    base = fy(max(lo, min(hi, 0.0)))
    # étiquettes de l'axe horizontal : une sur deux, sur trois… si elles se touchent
    if xy:
        for v, l in zip(xt, lines):
            p.setPen(QPen(QColor(GRID), 0.6))
            p.drawLine(QPointF(fx(v), y0), QPointF(fx(v), y1))
        gaps = (fx(xt[1]) - fx(xt[0])) if len(xt) > 1 else x1 - x0
    else:
        gaps = band
    wide = max((t.w(s) for l in lines for s in l), default=0)
    every = 1 if slant or wide + size * 0.3 <= gaps else max(1, math.ceil((wide + size * 0.6) / max(1e-6, gaps)))
    for i, l in enumerate(lines):
        if slant:
            q = QPointF(fx(i) + t.h() * 0.25, y1 + size * 0.35 + t.h() * 0.3)
            t.text(q.x(), q.y(), t.cut(l[0], min((deep - t.h() * 0.6) / 0.71, (q.x() - 2) / 0.71)), "right", angle=-45)
        elif i % every == 0:
            for j, s in enumerate(l):
                t.text(fx(xt[i]) if xy else fx(i), y1 + size * 0.35 + t.h() * (j + .5), s, "center")
    p.setPen(QPen(QColor(AXIS), 0.8))
    p.drawLine(QPointF(x0, base), QPointF(x1, base))

    clip = QRectF(x0 - 4, y0 - 4, x1 - x0 + 8, y1 - y0 + 8)
    n = len(S)
    if bars:
        gap = 1.5 if n > 1 else 0
        bw = max(0.6, min(24.0, (band * 0.74 - gap * (n - 1)) / n))
        for i in range(len(X)):
            for k, s in enumerate(S):
                v = s["y"][i]
                if v is None:
                    continue
                x = fx(i) - (n * bw + (n - 1) * gap) / 2 + k * (bw + gap)
                a, b = sorted((base, fy(min(max(v, lo), hi))))
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(color_of(d, k)))
                p.drawPath(bar_path(QRectF(x, a, bw, b - a), "top" if v >= 0 else "bottom", 3))
                s_ = num(v)
                if show and t.w(s_, .95) <= (band / n if n > 1 else band) + 1:
                    t.text(x + bw / 2, a - t.h(.95) / 2 if v >= 0 else b + t.h(.95) / 2, s_, "center", INK, .95)
        p.setPen(QPen(QColor(AXIS), 0.8))
        p.drawLine(QPointF(x0, base), QPointF(x1, base))
        p.restore()
        return
    P = []
    for s in S:
        if xy:
            q = [None if v is None or a is None else QPointF(fx(a), fy(v)) for a, v in zip(xn, s["y"])]
        else:
            q = [None if v is None else QPointF(fx(i), fy(v)) for i, v in enumerate(s["y"])]
        P.append(q)
    p.save()
    p.setClipRect(clip, Qt.IntersectClip)
    if kind != "xy":
        for k, q in enumerate(P):
            path, on = QPainterPath(), False
            for a in q:                                 # case vide : le trait s'interrompt
                if a is None:
                    on = False
                elif on:
                    path.lineTo(a)
                else:
                    path.moveTo(a)
                    on = True
            p.setPen(QPen(QColor(color_of(d, k)), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
    alone = lambda q, i: q[i] is not None and (i == 0 or q[i - 1] is None) and (i + 1 == len(q) or q[i + 1] is None)
    for k, q in enumerate(P):
        for i, a in enumerate(q):
            if a is not None and (marks or alone(q, i)):
                marker(p, a, k, color_of(d, k))
    p.restore()
    if show:
        for k, (q, s) in enumerate(zip(P, S)):
            for a, v in zip(q, s["y"]):
                if a is not None and clip.contains(a):
                    t.text(a.x(), a.y() - t.h(.95) / 2 - 3.4, num(v), "center", INK, .95)
    p.restore()


def new_chart(td, uid, rows=None, cols=None):
    """Graphique proposé pour un tableau."""
    d = {"type": "chart", "table": uid, "kind": "bar", "rows": rows, "cols": cols, "by": "col", "title": "", "xtitle": "", "ytitle": "",
         "size": 8, "fill": "#ffffff", "color": "#cfd4d9", "sw": 0.6, "zero": True, "frame": True}
    g = grid(td, d)
    d["head"], d["left"] = guess(g)
    d["data"] = extract(td, d)
    d["values"] = len(d["data"]["series"]) == 1 and len(d["data"]["x"]) <= 12
    if d["left"]:
        d["xtitle"] = d["data"]["xname"]
    if len(d["data"]["series"]) == 1 and d["head"]:
        d["ytitle"] = d["data"]["series"][0]["name"]
    return d


# ---------------------------------------------------------------------- fenêtre
class Preview(QWidget):
    def __init__(self, dlg):
        super().__init__()
        self.dlg = dlg
        self.setMinimumSize(430, 300)

    def sizeHint(self):
        return QSize(520, 360)

    def paintEvent(self, e):
        d = self.dlg.d
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#ffffff"))
        k = min((self.width() - 12) / d["w"], (self.height() - 12) / d["h"])
        p.translate((self.width() - d["w"] * k) / 2, (self.height() - d["h"] * k) / 2)
        p.scale(k, k)
        paint(p, d, d["w"], d["h"])


class ChartDialog(QDialog):
    """Choix des cases, du type, des titres et des axes, avec un aperçu immédiat."""
    def __init__(self, parent, d, td):
        super().__init__(parent)
        self.setWindowTitle(T("Graphique"))
        self.d, self.td = {**d, "colors": dict(d.get("colors") or {})}, TB.fix(dict(td)) if td else None
        lay = QHBoxLayout(self)
        left = QVBoxLayout()
        lay.addLayout(left)
        f = QFormLayout()
        self.kind = QComboBox()
        for k, name in KINDS:
            self.kind.addItem(T(name), k)
        self.kind.setCurrentIndex(max(0, self.kind.findData(d.get("kind"))))
        f.addRow(T("Type"), self.kind)
        left.addLayout(f)
        self.tw = None
        if self.td:
            left.addWidget(QLabel(T("Cases à représenter : glissez sur les cases, Ctrl + glisser pour en ajouter.")))
            R, C = self.td["rows"], self.td["cols"]
            tw = self.tw = QTableWidget(R, C)
            tw.setHorizontalHeaderLabels([calc.col_name(c) for c in range(C)])
            tw.setEditTriggers(QAbstractItemView.NoEditTriggers)
            tw.setSelectionMode(QAbstractItemView.ExtendedSelection)
            tw.horizontalHeader().setDefaultSectionSize(74)
            tw.verticalHeader().setDefaultSectionSize(24)
            vals = TB.compute(self.td)
            for r in range(R):
                for c in range(C):
                    tw.setItem(r, c, QTableWidgetItem(vals.get((r, c), "")))
            rows, cols = d.get("rows"), d.get("cols")
            for r in range(R):
                for c in range(C):
                    tw.item(r, c).setSelected((rows is None or r in rows) and (cols is None or c in cols))
            tw.setMinimumSize(380, 170)
            tw.itemSelectionChanged.connect(self.picked)
            left.addWidget(tw, 1)
        else:
            q = QLabel(T("Le tableau d'origine n'est plus dans ce document : le graphique garde ses dernières valeurs."))
            q.setWordWrap(True)
            left.addWidget(q)
        self.by = QComboBox()
        self.by.addItem(T("Une série par colonne"), "col")
        self.by.addItem(T("Une série par ligne"), "row")
        self.by.setCurrentIndex(max(0, self.by.findData(d.get("by", "col"))))
        self.head = QCheckBox(T("La première ligne contient les noms"), checked=bool(d.get("head")))
        self.left = QCheckBox(T("La première colonne contient les étiquettes"), checked=bool(d.get("left")))
        for x in (self.by, self.head, self.left):
            left.addWidget(x)
            x.setEnabled(bool(self.td))
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.hide()
        left.addWidget(self.note)
        right = QVBoxLayout()
        lay.addLayout(right, 1)
        self.view = Preview(self)
        right.addWidget(self.view, 1)
        f = QFormLayout()
        right.addLayout(f)
        self.txt = {}
        for key, name in (("title", "Titre"), ("xtitle", "Titre de l'axe horizontal"), ("ytitle", "Titre de l'axe vertical")):
            e = self.txt[key] = QLineEdit(d.get(key, ""))
            e.textChanged.connect(self.update_all)
            f.addRow(T(name), e)
        self.lim = {}
        for key, name in (("y", "Limites des valeurs"), ("x", "Limites de X")):
            row = QHBoxLayout()
            for end in ("min", "max"):
                v = d.get(key + end)
                e = self.lim[key + end] = QLineEdit("" if v is None else TB.show_num(v))
                e.setPlaceholderText(T("auto") + " (" + end + ")")
                e.textChanged.connect(self.update_all)
                row.addWidget(e)
            w = QWidget()
            w.setLayout(row)
            row.setContentsMargins(0, 0, 0, 0)
            f.addRow(T(name), w)
            self.lim[key] = w
        opts = QHBoxLayout()
        self.values = QCheckBox(T("Écrire les valeurs"), checked=bool(d.get("values")))
        self.zero = QCheckBox(T("Partir de zéro"), checked=bool(d.get("zero", True)))
        self.frame = QCheckBox(T("Cadre"), checked=bool(d.get("frame", True)))
        for x in (self.values, self.zero, self.frame):
            opts.addWidget(x)
        opts.addStretch(1)
        f.addRow("", opts)
        self.cols = QHBoxLayout()
        f.addRow(T("Couleurs"), self.cols)
        for x in (self.head, self.left, self.values, self.zero, self.frame):
            x.toggled.connect(self.update_all)
        self.kind.currentIndexChanged.connect(self.update_all)
        self.by.currentIndexChanged.connect(self.update_all)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        right.addWidget(bb)
        self.auto = {k: self.txt[k].text() for k in ("xtitle", "ytitle")}
        self.update_all()

    def picked(self):
        """Nouvelle sélection : les noms et les étiquettes sont devinés à nouveau."""
        cells = {(i.row(), i.column()) for i in self.tw.selectedIndexes()}
        if not cells:
            return
        rows, cols = sorted({r for r, _ in cells}), sorted({c for _, c in cells})
        self.d["rows"] = None if len(rows) == self.td["rows"] else rows
        self.d["cols"] = None if len(cols) == self.td["cols"] else cols
        n = new_chart(self.td, self.d.get("table"), self.d["rows"], self.d["cols"])
        for box, key in ((self.head, "head"), (self.left, "left")):
            box.blockSignals(True)
            box.setChecked(n[key])
            box.blockSignals(False)
        if self.kind.currentData() == "barh":
            n["xtitle"], n["ytitle"] = n["ytitle"], n["xtitle"]
        for key in self.auto:                           # titre d'axe proposé, tant que l'utilisateur ne l'a pas changé
            if self.txt[key].text() == self.auto[key]:
                self.auto[key] = n[key]
                self.txt[key].blockSignals(True)
                self.txt[key].setText(n[key])
                self.txt[key].blockSignals(False)
        self.update_all()

    def update_all(self, *_):
        d = self.d
        if (d["kind"] == "barh") != (self.kind.currentData() == "barh"):       # les deux axes échangent leur place, leurs titres aussi
            a, b = self.txt["xtitle"], self.txt["ytitle"]
            ta, tb = a.text(), b.text()
            for e, v in ((a, tb), (b, ta)):
                e.blockSignals(True)
                e.setText(v)
                e.blockSignals(False)
            self.auto["xtitle"], self.auto["ytitle"] = self.auto["ytitle"], self.auto["xtitle"]
        d["kind"], d["by"] = self.kind.currentData(), self.by.currentData()
        d["head"], d["left"] = self.head.isChecked(), self.left.isChecked()
        d["values"], d["zero"], d["frame"] = self.values.isChecked(), self.zero.isChecked(), self.frame.isChecked()
        for k, e in self.txt.items():
            d[k] = e.text().strip()
        for k in ("ymin", "ymax", "xmin", "xmax"):
            d[k] = TB.raw_number(self.lim[k].text())
        self.lim["x"].setEnabled(d["kind"] in XY)
        self.zero.setEnabled(d["kind"] not in ("bar", "barh"))      # une barre part toujours de zéro
        if self.td:
            d["data"] = extract(self.td, d)
        data = d["data"]
        msg = ""
        if not data["series"]:
            msg = T("Pas de nombre dans les cases choisies")
        elif data.get("plus"):
            msg = T("{n} séries au plus : les suivantes ne sont pas tracées.").format(n=MAX_SERIES)
        elif d["kind"] in XY and self.td and len(data["series"]) and not any(v is not None for v in data["xn"]):
            msg = T("Pour un nuage de points, la première colonne choisie doit contenir les nombres de X.")
        self.note.setText("⚠ " + msg if msg else "")
        self.note.setVisible(bool(msg))
        self.fill_colors()
        self.view.update()

    def fill_colors(self):
        S = self.d["data"]["series"]
        key = [(s["name"], color_of(self.d, i)) for i, s in enumerate(S)]
        if getattr(self, "_key", None) == key:
            return
        self._key = key
        while self.cols.count():
            x = self.cols.takeAt(0).widget()
            if x:
                x.hide()
                x.deleteLater()
        for i, (name, col) in enumerate(key):
            b = QToolButton()
            b.setFixedSize(26, 22)
            b.setToolTip(name)
            b.setStyleSheet(f"QToolButton {{ background: {col}; border: 1px solid #888; border-radius: 4px; }}")
            b.clicked.connect(lambda _=False, i=i: self.pick_color(i))
            self.cols.addWidget(b)
        self.cols.addWidget(QLabel(), 1)

    def pick_color(self, i):
        c = QColorDialog.getColor(QColor(color_of(self.d, i)), self, T("Couleurs"))
        if c.isValid():
            self.d["colors"][str(i)] = c.name()
            self.update_all()

    def accept(self):
        if not self.d["data"]["series"]:
            QMessageBox.information(self, T("Graphique"), T("Pas de nombre dans les cases choisies"))
            return
        super().accept()


# ---------------------------------------------------------------------- actions dans la fenêtre principale
def refresh_charts(items):
    """Après une modification : chaque graphique relit son tableau."""
    charts = [i for i in items if i.typ == "chart"]
    if not charts:
        return
    tabs = {i.d["uid"]: i for i in items if i.typ == "table"}
    for c in charts:
        t = tabs.get(c.d.get("table"))
        if t is None:
            continue
        try:
            data = extract(t.d, c.d)
        except Exception:                               # tableau en cours de changement : on garde le dessin
            continue
        if data != c.d.get("data"):
            c.d["data"] = data
            c.update()


def create(mw, it=None):
    """Nouveau graphique pour ce tableau (ou le tableau sélectionné, ou le seul du document)."""
    mw.end_cell()
    tabs = [i for i in mw.items() if i.typ == "table"]
    it = it or next((i for i in mw.selected() if i.typ == "table"), None) or (tabs[0] if len(tabs) == 1 else None)
    if it is None:
        QMessageBox.information(mw, "PDF DUO", T("Sélectionner d'abord un tableau (clic sur son bord ou dedans)."))
        return None
    d = new_chart(it.d, it.d["uid"])
    r = it.mapRectToScene(it.local_rect())
    pg = next((p for p in mw.page_items if QRectF(p.pos().x(), p.pos().y(), p.w, p.h).contains(r.center())), mw.page_items[0])
    P = QRectF(pg.pos().x(), pg.pos().y(), pg.w, pg.h)
    d["w"] = min(max(r.width(), 85 * MM), P.width() - 20 * MM)
    d["h"] = d["w"] * 0.62
    dlg = ChartDialog(mw, d, it.d)
    if not dlg.exec():
        return None
    d, gap = dlg.d, 5 * MM
    x = min(max(r.left(), P.left() + 5 * MM), P.right() - d["w"] - 5 * MM)
    if r.bottom() + gap + d["h"] <= P.bottom() - 5 * MM:        # sous le tableau, sinon au-dessus, sinon en bas de page
        y = r.bottom() + gap
    elif r.top() - gap - d["h"] >= P.top() + 5 * MM:
        y = r.top() - gap - d["h"]
    else:
        y = P.bottom() - d["h"] - 5 * MM
    d.update(x=x, y=y)
    mw.set_tool("select")
    mw.scene.clearSelection()
    new = mw.add_item(d, select=True)
    mw.commit()
    return new


def edit(mw, it):
    t = next((i for i in mw.items() if i.typ == "table" and i.d["uid"] == it.d.get("table")), None)
    dlg = ChartDialog(mw, {k: v for k, v in it.d.items()}, t.d if t else None)
    if dlg.exec():
        keep = {k: it.d[k] for k in ("x", "y", "w", "h", "uid", "angle", "fh", "fv", "z") if k in it.d}
        it.d.update({**dlg.d, **keep})
        it.update_geom()
        it.update()
        mw.commit()
        mw.refresh_props()
