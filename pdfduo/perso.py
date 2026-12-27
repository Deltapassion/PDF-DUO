"""Bibliothèque personnelle de PDF DUO : symboles propres à l'utilisateur ou à son entreprise.

- Un symbole = un petit fichier .duosym (JSON) rangé sur ce PC, et si on le souhaite dans un dossier
  partagé du réseau de l'entreprise. Rien n'est envoyé sur internet.
- Le dessin est gardé sous forme d'éléments PDF DUO (ou d'un SVG importé) : il reste net et modifiable.
- L'identifiant est calculé à partir du dessin : un document garde donc toujours le dessin avec lequel il
  a été fait, même si le symbole est modifié ou supprimé ensuite dans la bibliothèque.
- Une bibliothèque entière s'exporte et s'importe dans un seul fichier .duobib.
"""
import copy
import hashlib
import json
import math
import os
import re
import threading

from PySide6.QtCore import (QByteArray, QObject, QPointF, QRectF, QSettings, QSize, QStandardPaths, Qt, QUrl, Signal)
from PySide6.QtGui import (QColor, QDesktopServices, QFontMetricsF, QImage, QImageReader, QPainter, QPen, QTransform)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog, QFormLayout,
                               QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QMenu, QMessageBox, QPushButton, QScrollArea,
                               QTableWidget, QTableWidgetItem, QToolButton, QVBoxLayout, QWidget)

from . import symbols as S
from .i18n import T
from .items import FIELD_TYPES, GRID_UNIT, MM, PItem, image_to_b64, text_font

APP_NAME = "PDF DUO"
EXT, EXT_LIB = ".duosym", ".duobib"
STEP = 10 * GRID_UNIT                       # un carreau de 2,5 mm
ALL = "__perso__"                           # entrée « Ma bibliothèque » de la liste des catégories
PRE = "perso:"                              # préfixe interne des catégories personnelles
DRAW_KEYS = ("w", "h", "bornes", "denom", "couleur", "trait", "items", "svg", "cadre")
TYPES = ("symbol", "line", "wire", "wall", "freehand", "highlight", "dim", "rect", "ellipse", "image", "node", "table", "chart",
         "textbox", "text")
UPRIGHT = ("text", "textbox")               # toujours lisibles, même symbole tourné
UNMIRROR = ("node", "table", "chart")                # tournent avec le symbole, mais jamais écrits à l'envers
MAX_FILE = 40_000_000


# ---------------------------------------------------------------------- définition d'un symbole
def make_id(df):
    core = {k: df[k] for k in DRAW_KEYS if df.get(k) is not None}
    return "perso_" + hashlib.sha1(json.dumps(core, sort_keys=True, ensure_ascii=True).encode()).hexdigest()[:16]


def _num(v, lo, hi):
    v = float(v)
    if not math.isfinite(v) or not lo <= v <= hi:
        raise ValueError("nombre hors limites")
    return v


def clean(df, depth=0):
    """Vérifie une définition venant d'un fichier (ou d'un PDF reçu) et recalcule son identifiant."""
    if not isinstance(df, dict) or depth > 6:
        raise ValueError("définition")
    out = {"format": 1, "nom": str(df.get("nom") or "?")[:120], "categorie": str(df.get("categorie") or "")[:80],
           "repere": str(df.get("repere") or "")[:40]}
    out["w"], out["h"] = _num(df["w"], 1, 20000), _num(df["h"], 1, 20000)
    out["bornes"] = [[_num(b[0], -100, 20100), _num(b[1], -100, 20100), "".join(str(b[2]).split())[:12]]
                     for b in (df.get("bornes") or [])[:400]]
    out["denom"] = _num(df.get("denom", 50), 1, 100000)
    out["couleur"], out["trait"] = str(df.get("couleur") or "#000000")[:20], _num(df.get("trait", 1.0), 0, 100)
    if df.get("svg"):
        out["svg"] = safe_svg(str(df["svg"]))
        out["cadre"] = [_num(v, -20000, 20000) for v in df["cadre"]][:4]
    else:
        its = df.get("items")
        if not isinstance(its, list) or not its or len(its) > 5000:
            raise ValueError("éléments")
        if any(not isinstance(d, dict) or d.get("type") not in TYPES for d in its):
            raise ValueError("type d'élément")
        out["items"] = its
    inc = [clean(x, depth + 1) for x in (df.get("inclus") or [])[:200]]
    if inc:
        out["inclus"] = inc
    out["id"] = make_id(out)
    return out


def safe_svg(txt):
    """Un SVG ne doit rien aller chercher en dehors de lui-même."""
    txt = re.sub(r"<!DOCTYPE[^>\[]*(\[.*?\])?\s*>", "", txt, flags=re.S | re.I)
    txt = re.sub(r"<script\b.*?</script\s*>", "", txt, flags=re.S | re.I)
    return re.sub(r"""((?:xlink:)?href)\s*=\s*(["'])(?!\s*(?:#|data:image/)).*?\2""", r"\1=\2\2", txt, flags=re.S | re.I)


class SubItem(PItem):
    """Élément du dessin d'un symbole : peint sans être posé sur la page."""
    _denom = 50
    _inv = QTransform()             # rotation et miroir du symbole, à défaire pour garder les textes lisibles

    def plan_denom(self):
        return self._denom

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
            p.translate(lr.center())
            p.setTransform(self._inv, True)
            p.translate(-lr.width() / 2, -lr.height() / 2)
            p.scale(fs / 100, fs / 100)
            p.setFont(text_font(fs, bold))
            p.setPen(QColor(self.d["color"]))
            p.drawText(QPointF(0, QFontMetricsF(p.font()).ascent()), txt)
            p.restore()


def linear(t):
    return QTransform(t.m11(), t.m12(), t.m21(), t.m22(), 0, 0)


class PersoSym(S.Sym):
    perso = True

    def __init__(self, df):
        names = [b[2] or "_" for b in df["bornes"]]
        super().__init__(df["id"], df["nom"], PRE + df["categorie"], df["w"], df["h"],
                         pins=[(b[0], b[1]) for b in df["bornes"]],
                         pin_names=" ".join(names) if any(n != "_" for n in names) else "")
        self.df = df
        self.default_label = df["repere"]
        self.hidden = True              # montré seulement s'il est dans une bibliothèque
        self._subs = {}
        self._svg = None
        try:                            # photo : les noms des bornes s'écrivent à côté, pas dessus
            self.photo_box = get_box(df) if photo(df) is not None else None
        except KeyError:
            self.photo_box = None

    def label_spot(self, x, y):
        """Pour une borne posée sur le bord d'une photo : (point au bord de l'image, sens de sortie), sinon None."""
        if not self.photo_box:
            return None
        bx, by, w, h = self.photo_box
        side = [(abs(x - bx), (-1, 0)), (abs(bx + w - x), (1, 0)), (abs(y - by), (0, -1)), (abs(by + h - y), (0, 1))]
        col = sum(1 for q in self.pins if abs(q[0] - x) < 1)        # rangée verticale : toutes sortent du même côté
        lig = sum(1 for q in self.pins if abs(q[1] - y) < 1)
        if max(col, lig) >= 3 and col != lig:
            side = side[:2] if col > lig else side[2:]
        d = min(side)
        if d[0] > 0.45 * min(w, h):
            return None
        dx, dy = d[1]
        return (bx if dx < 0 else bx + w if dx else x, by if dy < 0 else by + h if dy else y), d[1]

    def subs(self, color, sw):
        key = (color, round(sw, 3))
        if key not in self._subs:
            out = []
            for d in self.df.get("items") or []:
                d = copy.deepcopy(d)
                if d.get("color") == self.df["couleur"]:
                    d["color"] = color
                if d.get("sw") == self.df["trait"]:
                    d["sw"] = sw
                it = SubItem(d)
                it._denom = self.df["denom"]
                it.update_geom()
                out.append(it)
            if len(self._subs) > 12:
                self._subs.clear()
            self._subs[key] = out
        return self._subs[key]

    def extent(self, u):
        """Place réellement occupée (repères et textes compris), dans le repère du symbole."""
        r = QRectF(0, 0, self.w * GRID_UNIT, self.h * GRID_UNIT)
        for it in self.subs(self.df["couleur"], self.df["trait"]):
            b = it.transform().mapRect(it.boundingRect()).translated(it.pos())
            if it.typ in UPRIGHT + ("symbol",):
                m = max(b.width(), b.height())
                b = QRectF(b.center().x() - m / 2, b.center().y() - m / 2, m, m)
            r = r.united(b)
        k = u / GRID_UNIT
        return QRectF(r.x() * k, r.y() * k, r.width() * k, r.height() * k)

    def draw(self, p, u, color=None, sw=None, exp=True, lin=None, text=True):
        """Peint le symbole ; u = points par unité ; lin = rotation et miroir déjà appliqués au peintre."""
        df = self.df
        color, sw = color or df["couleur"], df["trait"] if sw is None else sw
        if df.get("svg"):
            if self._svg is None:
                self._svg = QSvgRenderer(QByteArray(df["svg"].encode()))
            x, y, w, h = df["cadre"]
            self._svg.render(p, QRectF(x * u, y * u, w * u, h * u))
            return
        lin = lin or QTransform()
        inv = lin.inverted()[0]
        mirror = lin.determinant() < 0
        p.save()
        k = u / GRID_UNIT
        p.scale(k, k)
        for it in self.subs(color, sw / k):
            p.save()
            p.translate(it.pos())
            if it.typ in UPRIGHT or (it.typ in UNMIRROR and mirror):
                c = it.transform().map(it.local_rect().center())
                p.translate(c)
                flip = QTransform.fromScale(-1, 1)
                if (flip * lin).m11() < -0.01:              # sinon le texte serait la tête en bas
                    flip = QTransform.fromScale(1, -1)
                p.setTransform(inv if it.typ in UPRIGHT else flip, True)
                p.translate(-c)
            p.setTransform(it.transform(), True)
            it._lin = lin
            it._inv = inv
            getattr(it, "paint_" + it.typ)(p, exp)
            if it.typ == "symbol" and text and (it.d.get("label") or it.d.get("pins") or getattr(it.sym(), "texts", None)):
                it.paint_label(p)
            p.restore()
        p.restore()

    def pieces(self, d):
        """Éléments séparés du symbole posé `d`, à la même place (pour en modifier le dessin)."""
        k = d.get("scale", 1.0)
        ang, fh, fv = d.get("angle", 0), bool(d.get("fh")), bool(d.get("fv"))
        t = QTransform()
        c = QPointF(self.w * GRID_UNIT / 2, self.h * GRID_UNIT / 2)
        t.translate(c.x(), c.y())
        t.rotate(-ang)
        t.scale(-1 if fh else 1, -1 if fv else 1)
        t.translate(-c.x(), -c.y())
        shift = QPointF(d["x"], d["y"]) + c * (k - 1)       # rendu à sa taille de dessin, même centre
        out = []
        for it in self.subs(d.get("color") or self.df["couleur"], self.df["trait"]):
            n = copy.deepcopy(it.d)
            lc = it.local_rect().center()
            pos = t.map(it.pos() + lc) - lc + shift
            n["x"], n["y"] = pos.x(), pos.y()
            if it.typ not in UPRIGHT:
                n["angle"] = ((-1 if fh != fv else 1) * n.get("angle", 0) + ang) % 360
                n["fh"], n["fv"] = bool(n.get("fh")) != fh, bool(n.get("fv")) != fv
                if it.typ in UNMIRROR:
                    n["fh"] = n["fv"] = False
            out.append(n)
        return out


def register(df, depth=0):
    """Rend un symbole utilisable dans les documents, sans l'ajouter à la bibliothèque."""
    for x in df.get("inclus") or []:
        register(x, depth + 1)
    s = S.BY_ID.get(df["id"])
    if s is None:
        s = S.BY_ID[df["id"]] = PersoSym(df)
    return s


def used_defs(dicts):
    """Définitions des symboles personnels présents dans ces éléments (à enregistrer avec eux)."""
    ids = {d.get("sym") for d in dicts if d.get("type") == "symbol"}
    out = []
    for i in sorted(x for x in ids if x):
        s = S.BY_ID.get(i)
        if getattr(s, "perso", False):
            out.append({k: v for k, v in s.df.items() if k != "categorie"})
    return out


def adopt(defs):
    """Symboles personnels reçus avec un document ou un copier-coller."""
    for x in defs or []:
        try:
            register(clean(x))
        except Exception:                   # définition abîmée : le reste du document s'ouvre quand même
            continue


# ---------------------------------------------------------------------- création depuis la page
def from_items(items, denom):
    """Définition d'un symbole à partir d'éléments sélectionnés sur la page."""
    rank = {id(i): k for k, i in enumerate(items[0].scene().items(Qt.AscendingOrder))}
    items = sorted((i for i in items if i.typ in TYPES), key=lambda i: rank.get(id(i), -1))    # arrière-plan d'abord
    r = QRectF()
    for it in items:
        q = it.mapToScene(it.local_rect()).boundingRect()
        r = QRectF(q) if r.isNull() and r.topLeft() == QPointF() and it is items[0] else _union(r, q)
    ends, pins = [], []
    for it in items:
        if it.typ in ("wire", "line") and it.d.get("pts"):
            P = [it.mapToScene(q) for q in it.points()]
            ends.append((P[0], it))
            ends.append((P[-1], it))
        elif it.typ == "symbol" and it.sym() and it.sym().pins:
            pins += it.pins_scene()
    near = lambda a, b: abs(a.x() - b.x()) < 0.8 and abs(a.y() - b.y()) < 0.8
    cand = [q for q in pins if not any(near(q, e) for e, _ in ends)]
    for k, (e, it) in enumerate(ends):
        if it.typ == "line" and it.d.get("arrow", "none") != "none":
            continue
        if any(near(e, q) for q in pins) or any(near(e, o) for j, (o, _) in enumerate(ends) if j != k):
            continue
        if it.typ == "wire" or r.contains(e) and min(e.x() - r.left(), r.right() - e.x(), e.y() - r.top(),
                                                      r.bottom() - e.y()) < 1.5:
            cand.append(e)
    uniq = []
    for q in cand:
        if not any(near(q, o) for o in uniq):
            uniq.append(q)
    ph = uniq[0] if uniq else QPointF(0, 0)             # le cadre suit la grille des bornes
    fx, fy = ph.x() % STEP, ph.y() % STEP
    x0 = math.floor((r.left() - fx) / STEP + 0.02) * STEP + fx
    y0 = math.floor((r.top() - fy) / STEP + 0.02) * STEP + fy
    nx = max(1, math.ceil((r.right() - x0) / STEP - 0.02))
    ny = max(1, math.ceil((r.bottom() - y0) / STEP - 0.02))
    ids, out, inc = {}, [], {}
    for n, it in enumerate(items):
        ids[it.d["uid"]] = f"e{n}"
    for it in items:
        d = {k: copy.deepcopy(v) for k, v in it.to_dict().items() if k not in ("grp", "z") and not k.startswith("_")}
        d["uid"] = ids[d["uid"]]
        d["x"], d["y"] = round(d["x"] - x0, 3), round(d["y"] - y0, 3)
        for e in ("ca", "cb"):
            if d.get(e):
                if d[e][0] in ids:
                    d[e] = [ids[d[e][0]], d[e][1]]
                else:
                    d.pop(e)
        out.append(d)
        s = it.sym() if it.typ == "symbol" else None
        if getattr(s, "perso", False):
            inc[s.id] = s.df
    cols = [d.get("color") for d in out if d["type"] not in ("image",)] or ["#000000"]
    sws = [d.get("sw", 1.0) for d in out if d["type"] not in ("image", "text", "textbox", "highlight")] or [1.0]
    df = {"nom": "", "categorie": "", "repere": "", "w": nx * 10.0, "h": ny * 10.0,
          "bornes": [[round((q.x() - x0) / GRID_UNIT, 2) + 0.0, round((q.y() - y0) / GRID_UNIT, 2) + 0.0, ""]
                     for q in sorted(uniq, key=lambda q: (round(q.y()), q.x()))],
          "denom": denom, "couleur": max(cols, key=cols.count), "trait": max(sws, key=sws.count), "items": out}
    if inc:
        df["inclus"] = list(inc.values())
    return df


def _union(a, b):
    """Réunion qui tient compte des traits droits (rectangles sans épaisseur)."""
    x0, y0 = min(a.left(), b.left()), min(a.top(), b.top())
    return QRectF(x0, y0, max(a.right(), b.right()) - x0, max(a.bottom(), b.bottom()) - y0)


def from_file(path, width_mm=30.0):
    """Définition d'un symbole à partir d'une image ou d'un SVG."""
    df = {"nom": os.path.splitext(os.path.basename(path))[0], "categorie": "", "repere": "", "bornes": [],
          "denom": 50, "couleur": "#000000", "trait": 1.0}
    if path.lower().endswith(".svg"):
        if os.path.getsize(path) > MAX_FILE:
            raise ValueError("fichier trop grand")
        with open(path, encoding="utf-8", errors="replace") as f:
            txt = safe_svg(f.read())
        rd = QSvgRenderer(QByteArray(txt.encode()))
        box = rd.viewBoxF() if not rd.viewBoxF().isEmpty() else QRectF(QPointF(), rd.defaultSize())
        if not rd.isValid() or box.isEmpty():
            raise ValueError("SVG illisible")
        df["svg"], df["_ratio"] = txt, box.height() / box.width()
    else:
        rd = QImageReader(path)
        rd.setAutoTransform(True)
        img = rd.read()
        if img.isNull():
            raise ValueError(rd.errorString())
        if max(img.width(), img.height()) > 1600:
            img = img.scaled(1600, 1600, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        df["_png"], df["_ratio"] = image_to_b64(img), img.height() / img.width()
    w = width_mm * MM / GRID_UNIT
    if not df.get("svg"):
        df["items"] = [{"type": "image", "uid": "e0", "png": df.pop("_png"), "sw": 0}]
    set_box(df, [0, 0, w, w * df.pop("_ratio")])
    return normalize(df)


def photo(df):
    """L'image du symbole (l'élément, ou le SVG lui-même) si on peut l'étirer ; None sinon."""
    if df.get("svg"):
        return df
    im = [d for d in df.get("items") or [] if d.get("type") == "image"]
    return im[0] if len(im) == 1 and not im[0].get("angle") and not im[0].get("fh") and not im[0].get("fv") else None


def get_box(df):
    """Place de l'image, en unités : [x, y, largeur, hauteur]."""
    d = photo(df)
    return list(df["cadre"]) if d is df else [d[k] / GRID_UNIT for k in ("x", "y", "w", "h")]


def set_box(df, box):
    d = photo(df)
    if d is df:
        df["cadre"] = [round(v, 3) for v in box]
    else:
        d.update({k: round(v * GRID_UNIT, 3) for k, v in zip(("x", "y", "w", "h"), box)})


def normalize(df):
    """Cadre du symbole = nombre entier de carreaux autour de l'image et des bornes ; la grille ne bouge pas."""
    if photo(df) is None:
        return df
    x, y, w, h = get_box(df)
    xs, ys = [x, x + w] + [b[0] for b in df["bornes"]], [y, y + h] + [b[1] for b in df["bornes"]]
    if len(df.get("items") or []) > 1:                  # autres éléments dessinés avec la photo
        xs += [0, df["w"]]
        ys += [0, df["h"]]
    x0, y0 = math.floor(min(xs) / 10 + 0.02) * 10, math.floor(min(ys) / 10 + 0.02) * 10
    df["w"] = float(max(1, math.ceil((max(xs) - x0) / 10 - 0.02)) * 10)
    df["h"] = float(max(1, math.ceil((max(ys) - y0) / 10 - 0.02)) * 10)
    if x0 or y0:
        if df.get("svg"):
            set_box(df, [x - x0, y - y0, w, h])
        for d in df.get("items") or []:
            d["x"], d["y"] = round(d["x"] - x0 * GRID_UNIT, 3), round(d["y"] - y0 * GRID_UNIT, 3)
        for b in df["bornes"]:
            b[0], b[1] = round(b[0] - x0, 2) + 0.0, round(b[1] - y0, 2) + 0.0
    return df


def fit_axis(vals, g):
    """Facteurs d'échelle qui amènent ces positions sur des lignes de la grille : [(facteur, décalage, écart)]."""
    v = sorted(vals)
    groups = [[v[0]]]
    for x in v[1:]:                                     # bornes d'une même rangée, posées à la main
        if x - groups[-1][-1] < 3:
            groups[-1].append(x)
        else:
            groups.append([x])
    mid = [sum(q) / len(q) for q in groups]
    out = []
    for n in range(-110, 111):
        s = math.exp(n * 0.006)
        if len(mid) > 1 and min(b - a for a, b in zip(mid, mid[1:])) * s < 0.75 * g:
            continue                                    # deux bornes voisines ne doivent pas se confondre
        a = [2 * math.pi * x * s / g for x in v]
        t = -math.atan2(sum(map(math.sin, a)), sum(map(math.cos, a))) * g / (2 * math.pi)
        e = [x * s + t - round((x * s + t) / g) * g for x in v]
        out.append((s, t, math.sqrt(sum(q * q for q in e) / len(e))))
    return out, len(mid)


def fit_grid(df, g=10.0):
    """Étire légèrement l'image pour que les bornes posées tombent pile sur la grille. Renvoie False si impossible."""
    B = df["bornes"]
    if len(B) < 2:
        return False
    fx, nx = fit_axis([b[0] for b in B], g)
    fy, ny = fit_axis([b[1] for b in B], g)
    if not fx or not fy:
        return False
    best = None
    for sx, tx, ex in fx:
        for sy, ty, ey in fy:
            c = (ex * ex + ey * ey) / 0.36 + (math.log(sx / sy) / 0.05) ** 2 + (math.log(sx * sy) / 0.9) ** 2
            if best is None or c < best[0]:
                best = (c, sx, tx, sy, ty)
    _, sx, tx, sy, ty = best
    x, y, w, h = get_box(df)
    set_box(df, [x * sx + tx, y * sy + ty, w * sx, h * sy])
    for b in B:
        b[0], b[1] = round((b[0] * sx + tx) / g) * g + 0.0, round((b[1] * sy + ty) / g) * g + 0.0
    return True


# ---------------------------------------------------------------------- dossiers et fichiers
class Library(QObject):
    changed = Signal()
    _loaded = Signal(str, object)

    def __init__(self):
        super().__init__()
        self.st = QSettings("Jacques Branas", "PDF DUO")
        self.entries = {}               # id -> {"def":…, "files": {"pc"|"partage": chemin}}
        self.shared_ok = None           # None : lecture en cours ou pas de dossier ; False : introuvable
        self._loaded.connect(self._shared_done)

    # -------------------------------------------------- emplacements
    @staticmethod
    def local_dir():
        base = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
        d = os.path.join(base, "bibliotheque")
        os.makedirs(d, exist_ok=True)
        return d

    def shared_dir(self):
        return str(self.st.value("biblio_partagee", "") or "")

    def set_shared_dir(self, path):
        self.st.setValue("biblio_partagee", path or "")
        self.reload()

    # -------------------------------------------------- lecture
    @staticmethod
    def read_dir(path):
        out = []
        for name in sorted(os.listdir(path)):
            f = os.path.join(path, name)
            if not name.lower().endswith(EXT):
                continue
            try:
                if os.path.getsize(f) > MAX_FILE:
                    continue
                with open(f, encoding="utf-8") as fh:
                    out.append((clean(json.load(fh)), f))
            except Exception:               # un fichier abîmé n'empêche pas de lire les autres
                continue
        return out

    def reload(self):
        """Relit les dossiers ; le dossier du réseau est lu à part pour ne jamais bloquer PDF DUO."""
        self.entries = {}
        self.shared_ok = None
        try:
            self._merge("pc", self.read_dir(self.local_dir()))
        except OSError:
            pass
        self.publish()
        path = self.shared_dir()
        if path:
            def work():
                try:
                    res = self.read_dir(path)
                except OSError:
                    res = None
                try:
                    self._loaded.emit(path, res)
                except RuntimeError:        # PDF DUO fermé entre-temps
                    pass
            threading.Thread(target=work, daemon=True).start()

    def _shared_done(self, path, res):
        if path != self.shared_dir():
            return
        self.shared_ok = res is not None
        for i in [i for i, e in self.entries.items() if "partage" in e["files"]]:
            self.entries[i]["files"].pop("partage")
            if not self.entries[i]["files"]:
                del self.entries[i]
        self._merge("partage", res or [])
        self.publish()

    def _merge(self, src, lst):
        for df, f in lst:
            e = self.entries.setdefault(df["id"], {"def": df, "files": {}})
            e["def"] = df
            e["files"][src] = f

    def publish(self):
        """Met à jour la liste des symboles proposés."""
        for s in [s for s in S.SYMBOLS if getattr(s, "perso", False)]:
            s.hidden = True
        S.SYMBOLS[:] = [s for s in S.SYMBOLS if not getattr(s, "perso", False)]
        new = []
        for i, e in self.entries.items():
            s = register(e["def"])
            s.df = {**s.df, **{k: e["def"][k] for k in ("nom", "categorie", "repere")}}
            s.name, s.cat, s.default_label = e["def"]["nom"], PRE + e["def"]["categorie"], e["def"]["repere"]
            s.hidden = False
            new.append(s)
        new.sort(key=lambda s: (s.cat.lower(), s.name.lower()))
        S.SYMBOLS[:0] = new
        self.changed.emit()

    def categories(self):
        return sorted({e["def"]["categorie"] for e in self.entries.values()}, key=str.lower)

    # -------------------------------------------------- écriture
    def folder(self, src):
        return self.local_dir() if src == "pc" else self.shared_dir()

    def writable(self, src):
        d = self.folder(src)
        if not d or (src == "partage" and not self.shared_ok):
            return False
        t = os.path.join(d, f".pdfduo-{os.getpid()}.tmp")
        try:
            with open(t, "w"):
                pass
            os.remove(t)
            return True
        except OSError:
            return False

    def write(self, df, src):
        slug = re.sub(r"[^\w-]+", "_", df["nom"]).strip("_")[:50] or "symbole"
        f = os.path.join(self.folder(src), f"{slug}-{df['id'][-8:]}{EXT}")
        tmp = f"{f}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(df, fh, ensure_ascii=False)
        os.replace(tmp, f)
        return f

    def save(self, df, src, replace=None):
        """Enregistre un symbole ; `replace` = identifiant de celui qu'il remplace dans ce même dossier."""
        df = clean(df)
        f = self.write(df, src)
        for i in {replace, df["id"]} - {None}:              # ancien dessin ou ancien nom
            old = (self.entries.get(i) or {}).get("files", {}).get(src)
            if old and os.path.abspath(old) != os.path.abspath(f):
                os.remove(old)
            if i != df["id"] and old:
                self.entries[i]["files"].pop(src)
                if not self.entries[i]["files"]:
                    del self.entries[i]
        self._merge(src, [(df, f)])
        self.publish()
        return df["id"]

    def delete(self, sid):
        e = self.entries.get(sid)
        for src, f in list(e["files"].items()):
            os.remove(f)
            e["files"].pop(src)
        del self.entries[sid]
        self.publish()

    def find(self, nom, cat, src, but=None):
        for i, e in self.entries.items():
            if i != but and src in e["files"] and e["def"]["nom"].lower() == nom.lower() \
                    and e["def"]["categorie"].lower() == cat.lower():
                return i
        return None


_LIB = None


def library():
    global _LIB
    if _LIB is None:
        _LIB = Library()
        _LIB.reload()
    return _LIB


# ---------------------------------------------------------------------- fenêtre « symbole »
class PinPad(QWidget):
    """Dessin du symbole sous la grille de câblage : un clic pose une borne, un clic sur une borne la retire.
    Une photo se déplace en la tirant et s'étire par ses poignées."""
    changed = Signal()
    M = 26                                              # marge autour du dessin, en pixels
    HS = ((0, 0), (.5, 0), (1, 0), (1, .5), (1, 1), (.5, 1), (0, 1), (0, .5))

    def __init__(self, df):
        super().__init__()
        self.df = df
        self.step = 10.0                                # 0 = placement libre
        self.follow = True                              # les bornes suivent l'image quand on l'étire
        self.ratio = False
        self.k = 1.0
        self.drag = None
        self.over = None
        self.cur = None                                 # dernière borne touchée (flèches du clavier)
        self.area = None
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.CrossCursor)
        self.refresh()

    # -------------------------------------------------- repères
    def refresh(self):
        tmp = {k: v for k, v in self.df.items() if not k.startswith("_")}
        tmp.setdefault("id", "perso_apercu")
        for x in tmp.get("inclus") or []:
            register(x)
        self.sym = PersoSym({**tmp, "bornes": []})
        self.world()

    def world(self):
        """Partie visible : le cadre, l'image et deux carreaux autour."""
        r = QRectF(0, 0, self.df["w"], self.df["h"])
        if photo(self.df) is not None:
            r = r.united(QRectF(*get_box(self.df)))
        for b in self.df["bornes"]:
            r = r.united(QRectF(b[0] - 1, b[1] - 1, 2, 2))
        r = r.adjusted(-20, -20, 20, 20)
        self.R = QRectF(math.floor(r.x() / 10) * 10, math.floor(r.y() / 10) * 10, math.ceil(r.width() / 10) * 10,
                        math.ceil(r.height() / 10) * 10) if photo(self.df) is not None \
            else QRectF(0, 0, self.df["w"], self.df["h"])
        self.set_zoom(self.k)

    def set_zoom(self, k, at=None):
        big = max(self.R.width(), self.R.height())
        k = max(0.3, min(24.0, 9000 / big, k))
        u = self.to_unit(at) if at is not None else None
        bars = (self.area.horizontalScrollBar(), self.area.verticalScrollBar()) if self.area else None
        off = (at.x() - bars[0].value(), at.y() - bars[1].value()) if u and bars else None
        self.k = k
        self.setFixedSize(int(self.R.width() * k) + 2 * self.M, int(self.R.height() * k) + 2 * self.M)
        if off:                                         # le point sous la souris ne bouge pas
            q = self.to_px(*u)
            self.area.widget().adjustSize()
            bars[0].setValue(int(q.x() - off[0]))
            bars[1].setValue(int(q.y() - off[1]))
        self.update()

    def fit(self, size):
        self.set_zoom(min((size.width() - 2 * self.M) / self.R.width(), (size.height() - 2 * self.M) / self.R.height()))

    def to_unit(self, pos):
        return (pos.x() - self.M) / self.k + self.R.x(), (pos.y() - self.M) / self.k + self.R.y()

    def to_px(self, x, y):
        return QPointF((x - self.R.x()) * self.k + self.M, (y - self.R.y()) * self.k + self.M)

    def unit(self, pos, free=False):
        x, y = self.to_unit(pos)
        if self.step and not free:
            x, y = round(x / self.step) * self.step, round(y / self.step) * self.step
        r = self.R
        return [round(max(r.left(), min(r.right(), float(x))), 2) + 0.0, round(max(r.top(), min(r.bottom(), float(y))), 2) + 0.0]

    def hit(self, pos):
        best, bd = None, 9
        for i, b in enumerate(self.df["bornes"]):
            q = self.to_px(b[0], b[1])
            d = math.hypot(q.x() - pos.x(), q.y() - pos.y())
            if d < bd:
                best, bd = i, d
        return best

    def handles(self):
        if photo(self.df) is None:
            return []
        x, y, w, h = get_box(self.df)
        out = []
        for a, b in self.HS:                            # un peu à l'extérieur : les bornes du bord restent accessibles
            q = self.to_px(x + a * w, y + b * h)
            out.append(QPointF(q.x() + (a - .5) * 22, q.y() + (b - .5) * 22))
        return out

    def handle_at(self, pos):
        return next((i for i, q in enumerate(self.handles()) if abs(q.x() - pos.x()) < 8 and abs(q.y() - pos.y()) < 8), None)

    # -------------------------------------------------- souris et clavier
    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        pos = e.position()
        h = self.handle_at(pos)
        i = self.hit(pos) if h is None else None
        self.drag = {"i": i, "h": h, "p": pos, "moved": False, "last": None,
                     "box": get_box(self.df) if photo(self.df) is not None else None,
                     "pins": [list(b) for b in self.df["bornes"]], "R": QRectF(self.R)}

    def place(self, box):
        """Nouvelle place de l'image ; les bornes la suivent si c'est demandé."""
        x0, y0, w0, h0 = self.drag["box"] if self.drag else get_box(self.df)
        pins = self.drag["pins"] if self.drag else [list(b) for b in self.df["bornes"]]
        x, y, w, h = box
        set_box(self.df, box)
        if self.follow:
            for b, o in zip(self.df["bornes"], pins):
                b[0], b[1] = round(x + (o[0] - x0) * w / w0, 2), round(y + (o[1] - y0) * h / h0, 2)
        tmp = {**self.sym.df, **({"cadre": self.df["cadre"]} if self.df.get("svg") else {"items": self.df["items"]})}
        self.sym = PersoSym({**tmp, "bornes": []})

    def mouseMoveEvent(self, e):
        pos = e.position()
        self.over = pos
        g = self.drag
        if g is None:
            h = self.handle_at(pos)
            self.setCursor(Qt.CrossCursor if h is None else (Qt.SizeFDiagCursor, Qt.SizeVerCursor, Qt.SizeBDiagCursor,
                                                              Qt.SizeHorCursor)[h % 4])
            self.update()
            return
        if not g["moved"] and (pos - g["p"]).manhattanLength() <= 5:
            return
        g["moved"] = True
        free = bool(e.modifiers() & Qt.AltModifier)
        dx, dy = (pos.x() - g["p"].x()) / self.k, (pos.y() - g["p"].y()) / self.k
        if g["i"] is not None:
            self.cur = g["i"]
            self.df["bornes"][g["i"]][:2] = self.unit(pos, free)
        elif g["box"]:
            x, y, w, h = g["box"]
            if g["h"] is None:
                x, y = x + dx, y + dy
            else:
                a, b = self.HS[g["h"]]
                nw = max(5, w + (dx if a == 1 else -dx if a == 0 else 0))
                nh = max(5, h + (dy if b == 1 else -dy if b == 0 else 0))
                if self.ratio != bool(e.modifiers() & Qt.ShiftModifier):
                    m = nw / w if a != .5 and (b == .5 or abs(nw / w - 1) > abs(nh / h - 1)) else nh / h
                    nw, nh = w * m, h * m
                x += {1: 0, 0: w - nw, .5: (w - nw) / 2}[a]
                y += {1: 0, 0: h - nh, .5: (h - nh) / 2}[b]
                w, h = nw, nh
            self.place([x, y, w, h])
        self.changed.emit()
        self.update()

    def leaveEvent(self, e):
        self.over = None
        self.update()

    def mouseReleaseEvent(self, e):
        g, self.drag = self.drag, None
        if not g:
            return
        if g["moved"]:
            if g["i"] is None and not QRectF(self.R.adjusted(8, 8, -8, -8)).contains(QRectF(*get_box(self.df)) if g["box"] else QRectF()):
                self.world()                            # l'image sort de la vue : on agrandit la vue
        elif g["i"] is not None:
            self.df["bornes"].pop(g["i"])
            self.cur = None
        elif g["h"] is None:
            u = self.unit(e.position(), bool(e.modifiers() & Qt.AltModifier))
            if e.modifiers() & Qt.ShiftModifier and self.cur is not None and self.cur < len(self.df["bornes"]):
                self.row(self.df["bornes"][self.cur], u)
            elif not any(b[:2] == u for b in self.df["bornes"]):
                self.df["bornes"].append(u + [""])
                self.cur = len(self.df["bornes"]) - 1
        self.changed.emit()
        self.update()

    def row(self, a, b):
        """Rangée de bornes régulières entre la dernière posée et ce point."""
        n, ok = QInputDialog.getInt(self, T("Rangée de bornes"), T("Nombre de bornes de la rangée, bouts compris :"),
                                    getattr(self, "_n", 8), 2, 60)
        if not ok:
            return
        self._n = n
        for k in range(1, n):
            q = [a[0] + (b[0] - a[0]) * k / (n - 1), a[1] + (b[1] - a[1]) * k / (n - 1)]
            if self.step:
                q = [round(v / self.step) * self.step for v in q]
            q = [round(v, 2) + 0.0 for v in q]
            if not any(math.hypot(o[0] - q[0], o[1] - q[1]) < 1 for o in self.df["bornes"]):
                self.df["bornes"].append(q + [""])
        self.cur = len(self.df["bornes"]) - 1

    def keyPressEvent(self, e):
        d = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0), Qt.Key_Up: (0, -1), Qt.Key_Down: (0, 1)}.get(e.key())
        B = self.df["bornes"]
        if self.cur is None or self.cur >= len(B) or (d is None and e.key() not in (Qt.Key_Delete, Qt.Key_Backspace)):
            super().keyPressEvent(e)
            return
        if d is None:
            B.pop(self.cur)
            self.cur = None
        else:
            s = self.step or 0.4                        # placement libre : 0,1 mm
            B[self.cur][0] = round(B[self.cur][0] + d[0] * s, 2)
            B[self.cur][1] = round(B[self.cur][1] + d[1] * s, 2)
        self.changed.emit()
        self.update()

    def wheelEvent(self, e):
        self.set_zoom(self.k * (1.2 if e.angleDelta().y() > 0 else 1 / 1.2), e.position())
        e.accept()

    # -------------------------------------------------- dessin
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor("#ffffff"))
        k = self.k
        p.save()
        o = self.to_px(0, 0)
        p.translate(o)
        self.sym.draw(p, k, exp=True)
        p.restore()
        # la grille de câblage par-dessus le dessin
        r, step = self.R, self.step or 10.0
        while step * k < 5:
            step *= 2
        p.setRenderHint(QPainter.Antialiasing, False)
        for vert in (True, False):
            lo, hi = (r.left(), r.right()) if vert else (r.top(), r.bottom())
            n = math.ceil(lo / step)
            while n * step <= hi + 1e-6:
                v = n * step
                main = abs(v / 10 - round(v / 10)) < 1e-6
                a, b = (self.to_px(v, r.top()), self.to_px(v, r.bottom())) if vert else (self.to_px(r.left(), v), self.to_px(r.right(), v))
                p.setPen(QPen(QColor(255, 255, 255, 70 if main else 40), 3))
                p.drawLine(a, b)
                p.setPen(QPen(QColor(30, 136, 229, 170 if main else 90), 1))
                p.drawLine(a, b)
                n += 1
        p.setRenderHint(QPainter.Antialiasing)
        if photo(self.df) is not None:
            x, y, w, h = get_box(self.df)
            p.setPen(QPen(QColor("#fb8c00"), 1.4, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawRect(QRectF(self.to_px(x, y), self.to_px(x + w, y + h)))
            p.setPen(QPen(QColor("#ffffff"), 1))
            p.setBrush(QColor("#fb8c00"))
            for q in self.handles():
                p.drawRect(QRectF(q.x() - 5, q.y() - 5, 10, 10))
        f = self.font()
        f.setPixelSize(10)
        f.setBold(True)
        p.setFont(f)
        for i, b in enumerate(self.df["bornes"]):       # anneau : on voit la vraie borne au travers
            c = self.to_px(b[0], b[1])
            p.setBrush(QColor(229, 57, 53, 60))
            p.setPen(QPen(QColor("#ffffff"), 4))
            p.drawEllipse(c, 7, 7)
            p.setPen(QPen(QColor("#e53935"), 2.4 if i == self.cur else 1.8))
            p.drawEllipse(c, 7, 7)
            p.drawLine(c + QPointF(-3, 0), c + QPointF(3, 0))
            p.drawLine(c + QPointF(0, -3), c + QPointF(0, 3))
            t = QRectF(c.x() + 6, c.y() - 17, 8 + 6 * len(str(i + 1)), 12)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#e53935"))
            p.drawRoundedRect(t, 3, 3)
            p.setPen(QColor("#ffffff"))
            p.drawText(t, int(Qt.AlignCenter), str(i + 1))
        if self.over is not None and self.drag is None and self.hit(self.over) is None and self.handle_at(self.over) is None:
            u = self.unit(self.over)
            p.setPen(QPen(QColor("#e53935"), 1.4))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(self.to_px(*u), 6, 6)


class SymbolDialog(QDialog):
    """Nom, catégorie, bornes et lieu de rangement d'un symbole personnel."""
    def __init__(self, parent, df, edit=None, src="pc"):
        super().__init__(parent)
        self.lib, self.edit = library(), edit
        self.df = df
        self.setWindowTitle(T("Modifier un symbole de ma bibliothèque") if edit else T("Ajouter à ma bibliothèque"))
        lay = QHBoxLayout(self)
        left = QVBoxLayout()
        lay.addLayout(left, 1)
        self.img = photo(df) is not None
        txt = T("Cliquez sur le dessin pour poser une borne, sur une borne pour la retirer ; tirez-la pour la déplacer.")
        if self.img:
            txt += " " + T("Tirez l'image pour la déplacer, ses carrés orange pour l'étirer. Molette : zoom. "
                           "Maj + clic : rangée de bornes depuis la dernière posée.")
        info = QLabel(txt)
        info.setWordWrap(True)
        left.addWidget(info)
        self.pad = PinPad(df)
        self.area = QScrollArea()
        self.area.setWidget(self.pad)
        self.pad.area = self.area
        self.area.setAlignment(Qt.AlignCenter)
        self.area.setMinimumSize(520, 420)
        left.addWidget(self.area, 1)
        zr = QHBoxLayout()
        for txt, fn in (("−", lambda: self.pad.set_zoom(self.pad.k / 1.25)), ("+", lambda: self.pad.set_zoom(self.pad.k * 1.25))):
            b = QToolButton(text=txt)
            b.setToolTip(T("Zoom −") if txt == "−" else T("Zoom +"))
            b.clicked.connect(fn)
            zr.addWidget(b)
        zr.addWidget(QLabel(T("Grille des bornes :")))
        self.grid = QComboBox()
        for lab, v in ((T("2,5 mm (conseillé)"), 10.0), ("1,25 mm", 5.0), ("0,5 mm", 2.0), (T("Placement libre"), 0.0)):
            self.grid.addItem(lab, v)
        self.grid.setToolTip(T("Sur 2,5 mm, les fils arrivent bien droits sur les bornes. Maintenir Alt : borne libre."))
        self.grid.currentIndexChanged.connect(self.set_step)
        zr.addWidget(self.grid)
        if self.img:
            b = QPushButton(T("Caler l'image sur la grille"))
            b.setToolTip(T("Posez d'abord les bornes juste sur celles de la photo : l'image est ensuite étirée un peu pour que toutes "
                           "les bornes tombent sur la grille."))
            b.clicked.connect(self.fit_grid)
            b.setAutoDefault(False)
            zr.addWidget(b)
            self.fit_btn = b
        off = [b for b in df["bornes"] if abs(b[0] / 10 - round(b[0] / 10)) > 1e-3 or abs(b[1] / 10 - round(b[1] / 10)) > 1e-3]
        if off or (self.img and not df["bornes"]):      # photo : on vise d'abord les vraies bornes
            self.grid.setCurrentIndex(3)
        zr.addStretch(1)
        left.addLayout(zr)
        right = QVBoxLayout()
        lay.addLayout(right)
        f = QFormLayout()
        right.addLayout(f)
        self.name = QLineEdit(df.get("nom", ""))
        self.name.setMinimumWidth(240)
        f.addRow(T("Nom"), self.name)
        self.cat = QComboBox()
        self.cat.setEditable(True)
        self.cat.addItems(self.lib.categories() or [T("Mes symboles")])
        self.cat.setCurrentText(df.get("categorie") or str(self.lib.st.value("biblio_categorie", "") or self.cat.itemText(0)))
        f.addRow(T("Catégorie"), self.cat)
        self.label = QLineEdit(df.get("repere", ""))
        self.label.setPlaceholderText(T("ex. KM1, S1, H2, Q3"))
        f.addRow(T("Repère proposé"), self.label)
        if self.img:
            row = QHBoxLayout()
            self.size = []
            for k in (2, 3):
                sp = QDoubleSpinBox(decimals=1, minimum=1, maximum=600, singleStep=0.5, suffix=" mm")
                sp.setKeyboardTracking(False)
                sp.valueChanged.connect(lambda v, k=k: self.set_size(k, v))
                self.size.append(sp)
                row.addWidget(sp)
                if k == 2:
                    row.addWidget(QLabel("×"))
            f.addRow(T("Taille de l'image"), row)
            self.ratio = QCheckBox(T("Garder les proportions"))
            self.ratio.toggled.connect(lambda v: setattr(self.pad, "ratio", v))
            f.addRow("", self.ratio)
            self.follow = QCheckBox(T("Les bornes suivent l'image"))
            self.follow.setChecked(True)
            self.follow.toggled.connect(lambda v: setattr(self.pad, "follow", v))
            f.addRow("", self.follow)
        self.dest = QComboBox()
        self.dest.addItem(T("Ce PC"), "pc")
        if self.lib.shared_dir() and self.lib.writable("partage"):
            self.dest.addItem(T("Dossier partagé de l'entreprise"), "partage")
        self.dest.setCurrentIndex(max(0, self.dest.findData(src)))
        self.dest.setEnabled(not edit and self.dest.count() > 1)
        f.addRow(T("Ranger dans"), self.dest)
        right.addWidget(QLabel(T("Bornes (nom facultatif : A1, 13, L…) :")))
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels([T("Borne"), T("Nom")])
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setMinimumHeight(180)
        self.table.itemChanged.connect(self.named)
        right.addWidget(self.table, 1)
        cl = QPushButton(T("Retirer toutes les bornes"))
        cl.clicked.connect(self.clear)
        cl.setAutoDefault(False)
        right.addWidget(cl)
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        right.addWidget(bb)
        self.pad.changed.connect(self.fill)
        self.fill()
        self.resize(1040, 680)

    def showEvent(self, e):
        super().showEvent(e)
        self.pad.fit(self.area.viewport().size())

    def set_step(self, i):
        self.pad.step = self.grid.itemData(i)
        self.pad.update()

    def set_size(self, k, v):
        """Largeur ou hauteur tapée ; le coin en haut à gauche ne bouge pas."""
        x, y, w, h = get_box(self.df)
        v = v * MM / GRID_UNIT
        m = v / (w if k == 2 else h)
        nw, nh = (w * m, h * m) if self.ratio.isChecked() else (v, h) if k == 2 else (w, v)
        self.pad.place([x, y, nw, nh])
        self.pad.world()
        self.fill()

    def fit_grid(self):
        if len(self.df["bornes"]) < 2:
            QMessageBox.information(self, APP_NAME, T("Posez d'abord au moins deux bornes, juste sur celles de la photo "
                                                      "(le mieux : toutes, ou un clic puis Maj + clic pour une rangée)."))
            return
        if not fit_grid(self.df):
            QMessageBox.information(self, APP_NAME, T("Ces bornes sont trop serrées pour la grille : agrandissez l'image."))
            return
        self.grid.setCurrentIndex(0)
        self.pad.refresh()
        self.pad.fit(self.area.viewport().size())
        self.fill()

    def fill(self):
        if self.img:
            for sp, v in zip(self.size, get_box(self.df)[2:]):
                sp.blockSignals(True)
                sp.setValue(v * GRID_UNIT / MM)
                sp.blockSignals(False)
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.df["bornes"]))
        for i, b in enumerate(self.df["bornes"]):
            n = QTableWidgetItem(str(i + 1))
            n.setFlags(Qt.ItemIsEnabled)
            self.table.setItem(i, 0, n)
            self.table.setItem(i, 1, QTableWidgetItem(b[2]))
        self.table.blockSignals(False)

    def named(self, it):
        if it.column() == 1:
            self.df["bornes"][it.row()][2] = "".join(it.text().split())[:12]

    def clear(self):
        self.df["bornes"].clear()
        self.fill()
        self.pad.update()

    def accept(self):
        nom, cat = self.name.text().strip(), self.cat.currentText().strip() or T("Mes symboles")
        if not nom:
            QMessageBox.information(self, APP_NAME, T("Donnez un nom au symbole."))
            self.name.setFocus()
            return
        self.replace = self.edit
        src = self.dest.currentData()
        same = self.lib.find(nom, cat, src, but=self.edit)
        if same and not self.edit:
            m = QMessageBox(QMessageBox.Question, APP_NAME, T("« {n} » existe déjà dans cette catégorie.").format(n=nom), parent=self)
            r = m.addButton(T("Le remplacer"), QMessageBox.AcceptRole)
            k = m.addButton(T("Garder les deux"), QMessageBox.ActionRole)
            m.addButton(QMessageBox.Cancel)
            m.exec()
            if m.clickedButton() is r:
                self.replace = same
            elif m.clickedButton() is not k:
                return
        normalize(self.df)
        self.df.update(nom=nom, categorie=cat, repere=self.label.text().strip())
        self.src = src
        self.lib.st.setValue("biblio_categorie", cat)
        super().accept()


# ---------------------------------------------------------------------- actions dans la fenêtre principale
class Actions:
    """Commandes « Ma bibliothèque » de la fenêtre principale."""
    def __init__(self, mw):
        self.mw, self.lib = mw, library()
        self._warned = set()

    def menu(self, parent):
        m = QMenu(T("Ma bibliothèque"), parent)
        a = m.addAction(T("Ajouter la sélection à ma bibliothèque…"), self.create)
        a.setShortcut("Ctrl+Alt+B")
        m.addAction(T("Créer un symbole depuis une image ou un SVG…"), self.create_from_file)
        m.addSeparator()
        m.addAction(T("Exporter ma bibliothèque…"), self.export)
        m.addAction(T("Importer une bibliothèque…"), self.import_)
        m.addSeparator()
        m.addAction(T("Dossier partagé de l'entreprise") + "…", self.shared)
        m.addAction(T("Actualiser"), self.lib.reload)
        m.addAction(T("Ouvrir le dossier"), lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(self.lib.local_dir())))
        return m

    def say(self, txt, ms=7000):
        self.mw.statusBar().showMessage(txt, ms)

    def fail(self, ex):
        QMessageBox.critical(self.mw, APP_NAME, T("Enregistrement impossible :") + f"\n{ex}")

    # -------------------------------------------------- créer, modifier, supprimer
    def create(self):
        mw = self.mw
        sel = [i for i in mw.selected()]
        if not sel:
            QMessageBox.information(mw, APP_NAME, T("Sélectionnez d'abord sur la page les éléments qui forment le symbole "
                                                    "(cadre à la souris ou Ctrl + clic)."))
            return
        uids, have = {i.d["uid"] for i in sel}, {id(i) for i in sel}
        for w in mw.items():                    # les fils entre deux éléments choisis en font partie
            if w.typ == "wire" and id(w) not in have and (w.d.get("ca") or [None])[0] in uids \
                    and (w.d.get("cb") or [None])[0] in uids:
                sel.append(w)
        ok = [i for i in sel if i.typ not in FIELD_TYPES]
        if not ok:
            QMessageBox.information(mw, APP_NAME, T("Les champs de formulaire ne peuvent pas devenir un symbole."))
            return
        self.ask(from_items(ok, mw.scene.plan_denom))

    def create_from_file(self):
        f, _ = QFileDialog.getOpenFileName(self.mw, T("Créer un symbole depuis une image ou un SVG…"), "",
                                           "Images, SVG (*.svg *.png *.jpg *.jpeg *.bmp *.gif *.webp)")
        if not f:
            return
        try:
            df = from_file(f)
        except Exception as ex:
            QMessageBox.critical(self.mw, APP_NAME, T("Impossible d'ouvrir ce fichier :") + f"\n{ex}")
            return
        self.ask(df)

    def ask(self, df, edit=None, src="pc"):
        dlg = SymbolDialog(self.mw, df, edit, src)
        if not dlg.exec():
            return None
        try:
            sid = self.lib.save(dlg.df, dlg.src, dlg.replace)
        except (OSError, ValueError) as ex:
            self.fail(ex)
            return None
        self.follow(dlg.replace, sid)
        self.update_placed(dlg.replace, sid)
        self.mw.show_category(PRE + dlg.df["categorie"])
        self.say(T("« {n} » est dans votre bibliothèque.").format(n=dlg.df["nom"]))
        return sid

    def update_placed(self, old, new):
        """Symboles déjà posés dans le document ouvert : les remplacer par le nouveau dessin, avec leurs fils."""
        mw = self.mw
        its = [i for i in mw.items() if i.typ == "symbol" and i.d.get("sym") == old] if old and old != new else []
        if not its or QMessageBox.question(mw, APP_NAME, T("Mettre aussi à jour les {n} exemplaire(s) déjà posé(s) dans ce "
                                                           "document ?").format(n=len(its))) != QMessageBox.Yes:
            return
        s0, s1 = S.BY_ID[old], S.BY_ID[new]
        g = mw.scene.grid_step
        keep, mw.scene.no_snap = getattr(mw.scene, "no_snap", False), True
        for it in its:
            c = it.mapToScene(it.local_rect().center())
            it.d["sym"] = new
            if it.d.get("pins", "") in ("", s0.pin_names):
                it.d["pins"] = s1.pin_names
            it.update_geom()
            d = c - it.mapToScene(it.local_rect().center())
            q = it.pos() + d
            it.setPos(round(q.x() / g) * g, round(q.y() / g) * g)
        mw.scene.no_snap = keep
        uids = {i.d["uid"] for i in its}
        n = len(s1.pins)
        wires = [w for w in mw.items() if w.typ == "wire" and {(w.d.get(e) or [None])[0] for e in ("ca", "cb")} & uids]
        for w in wires:                                 # borne retirée du symbole : le fil reste, décroché
            for e in ("ca", "cb"):
                if w.d.get(e) and w.d[e][0] in uids and w.d[e][1] >= n:
                    w.d.pop(e)
        mw.update_connections()
        sel = mw.selected()
        mw.scene.clearSelection()
        for w in wires:
            w.setSelected(True)
        if wires:
            mw.clean_wires()
        mw.scene.clearSelection()
        for i in sel:
            i.setSelected(True)
        mw.commit()

    def follow(self, old, new):
        """Un favori modifié reste un favori."""
        mw = self.mw
        if old and old != new and old in mw.favs:
            mw.favs[mw.favs.index(old)] = new
            mw.settings.setValue("favoris", list(mw.favs))

    def edit(self, sid):
        e = self.lib.entries.get(sid)
        if not e:
            return
        src = next((s for s in ("pc", "partage") if s in e["files"] and self.lib.writable(s)), None)
        if src is None:
            QMessageBox.information(self.mw, APP_NAME, T("Ce dossier est en lecture seule : vous pouvez utiliser ce symbole, "
                                                         "mais pas le modifier."))
            return
        self.ask(copy.deepcopy(e["def"]), edit=sid, src=src)

    def delete(self, sid):
        e = self.lib.entries.get(sid)
        if not e:
            return
        txt = T("Supprimer « {n} » de la bibliothèque ?").format(n=e["def"]["nom"]) + "\n" + \
            T("Les documents qui l'utilisent gardent leur dessin.")
        if "partage" in e["files"]:
            txt += "\n" + T("Attention : il sera supprimé du dossier partagé, donc aussi pour vos collègues.")
        if QMessageBox.question(self.mw, APP_NAME, txt) != QMessageBox.Yes:
            return
        try:
            self.lib.delete(sid)
        except OSError as ex:
            self.fail(ex)
            self.lib.reload()
            return
        if sid in self.mw.favs:
            self.mw.toggle_favorite(sid)

    def split(self, it):
        """Remplace un symbole posé par ses éléments groupés, pour en modifier le dessin."""
        import uuid
        mw, s = self.mw, it.sym()
        ps = mw.remap_uids(s.pieces(it.to_dict()))
        g = uuid.uuid4().hex[:10]
        mw.scene.removeItem(it)
        mw.scene.clearSelection()
        old, mw.scene.no_snap = getattr(mw.scene, "no_snap", False), True
        for d in ps:
            if len(ps) > 1:
                d["grp"] = [g]
            mw.add_item(d, select=True)
        mw.scene.no_snap = old
        mw.commit()
        mw.refresh_props()
        self.say(T("Modifiez le dessin, puis « Ajouter la sélection à ma bibliothèque » avec le même nom pour remplacer l'ancien."), 12000)

    # -------------------------------------------------- partager
    def export(self, cat=None):
        lst = [e["def"] for e in self.lib.entries.values() if cat is None or e["def"]["categorie"] == cat]
        if not lst:
            QMessageBox.information(self.mw, APP_NAME, T("Votre bibliothèque est vide : sélectionnez des éléments sur la page, "
                                                         "puis « Ajouter la sélection à ma bibliothèque »."))
            return
        name = re.sub(r"[^\w-]+", "_", cat or T("Ma bibliothèque")) + EXT_LIB
        f, _ = QFileDialog.getSaveFileName(self.mw, T("Exporter ma bibliothèque…"),
                                           os.path.join(self.mw.settings.value("lastdir", os.path.expanduser("~")), name),
                                           f"PDF DUO (*{EXT_LIB})")
        if not f:
            return
        f = f if f.lower().endswith(EXT_LIB) else f + EXT_LIB
        try:
            self.write_lib(f, lst)
        except OSError as ex:
            self.fail(ex)
            return
        self.say(T("{n} symbole(s) exporté(s) :").format(n=len(lst)) + f" {f}")

    @staticmethod
    def write_lib(f, lst):
        with open(f + ".tmp", "w", encoding="utf-8") as fh:
            json.dump({"format": "pdfduo-bibliotheque", "version": 1, "symboles": lst}, fh, ensure_ascii=False)
        os.replace(f + ".tmp", f)

    @staticmethod
    def read_lib(f):
        if os.path.getsize(f) > 10 * MAX_FILE:
            raise ValueError("fichier trop grand")
        with open(f, encoding="utf-8") as fh:
            data = json.load(fh)
        lst = data.get("symboles") if isinstance(data, dict) and "symboles" in data else [data]
        out = []
        for x in lst:
            try:
                out.append(clean(x))
            except Exception:
                continue
        return out

    def import_(self):
        f, _ = QFileDialog.getOpenFileName(self.mw, T("Importer une bibliothèque…"), "", f"PDF DUO (*{EXT_LIB} *{EXT})")
        if not f:
            return
        try:
            lst = self.read_lib(f)
        except Exception as ex:
            lst = []
            print("import bibliothèque :", ex)
        if not lst:
            QMessageBox.warning(self.mw, APP_NAME, T("Ce fichier ne contient aucun symbole PDF DUO."))
            return
        src = "pc"
        if self.lib.shared_dir() and self.lib.writable("partage"):
            m = QMessageBox(QMessageBox.Question, APP_NAME, T("Où ranger ces {n} symbole(s) ?").format(n=len(lst)), parent=self.mw)
            pc = m.addButton(T("Ce PC"), QMessageBox.AcceptRole)
            sh = m.addButton(T("Dossier partagé de l'entreprise"), QMessageBox.ActionRole)
            m.addButton(QMessageBox.Cancel)
            m.exec()
            if m.clickedButton() not in (pc, sh):
                return
            src = "pc" if m.clickedButton() is pc else "partage"
        new = [d for d in lst if src not in (self.lib.entries.get(d["id"]) or {"files": {}})["files"]]
        clash = {d["id"]: self.lib.find(d["nom"], d["categorie"], src) for d in new}
        n = sum(1 for v in clash.values() if v)
        rep = False
        if n:
            r = QMessageBox.question(self.mw, APP_NAME, T("{n} symbole(s) existent déjà avec un autre dessin. Les remplacer ?").format(n=n),
                                     QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel)
            if r == QMessageBox.Cancel:
                return
            rep = r == QMessageBox.Yes
        self.do_import(new, src, clash if rep else {})
        self.say(T("{n} symbole(s) ajouté(s), {m} déjà présent(s).").format(n=len(new), m=len(lst) - len(new)))

    def do_import(self, new, src, clash):
        try:
            self.lib.blockSignals(True)
            for d in new:
                old = clash.get(d["id"])
                self.follow(old, self.lib.save(d, src, old))
        except (OSError, ValueError) as ex:
            self.fail(ex)
        finally:
            self.lib.blockSignals(False)
            self.lib.changed.emit()
        if new:
            self.mw.show_category(ALL)

    def shared(self):
        dlg = QDialog(self.mw)
        dlg.setWindowTitle(T("Dossier partagé de l'entreprise"))
        lay = QVBoxLayout(dlg)
        t = QLabel(T("Choisissez un dossier du réseau interne : tous les postes PDF DUO qui utilisent ce même dossier voient les "
                     "mêmes symboles. Rien n'est envoyé sur internet.\n\nPour que certains collègues utilisent les symboles sans "
                     "pouvoir les modifier, donnez-leur ce dossier en lecture seule."))
        t.setWordWrap(True)
        lay.addWidget(t)
        ed = QLineEdit(self.lib.shared_dir())
        ed.setMinimumWidth(460)
        ed.setPlaceholderText(T("Aucun dossier partagé"))
        row = QHBoxLayout()
        row.addWidget(ed, 1)
        b = QPushButton(T("Choisir…"))

        def pick():
            d = QFileDialog.getExistingDirectory(dlg, T("Dossier partagé de l'entreprise"), ed.text())
            if d:
                ed.setText(d)
        b.clicked.connect(pick)
        row.addWidget(b)
        lay.addLayout(row)
        if self.lib.shared_dir() and self.lib.shared_ok is False:
            w = QLabel("⚠ " + T("Dossier partagé introuvable pour le moment (réseau coupé ?)."))
            w.setStyleSheet("color: #e65100;")
            lay.addWidget(w)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)
        if dlg.exec():
            self.lib.set_shared_dir(ed.text().strip())

    # -------------------------------------------------- PDF qui contient des symboles personnels
    def warn_save(self, path, dicts):
        """Avant d'enregistrer un PDF modifiable. Renvoie « ok », « final » ou « non »."""
        n = len(used_defs(dicts))
        st = self.mw.settings
        if not n or path in self._warned or str(st.value("biblio_avertir", "true")).lower() == "false":
            return "ok"
        m = QMessageBox(QMessageBox.Information, APP_NAME,
                        T("Ce document contient {n} symbole(s) de votre bibliothèque personnelle.").format(n=n), parent=self.mw)
        m.setInformativeText(T("Enregistré normalement, le PDF reste modifiable : une autre personne qui l'ouvre dans PDF DUO "
                               "pourrait récupérer ces symboles. Pour l'envoyer hors de l'entreprise, exportez plutôt le PDF final."))
        a = m.addButton(T("Enregistrer (modifiable)"), QMessageBox.AcceptRole)
        b = m.addButton(T("Exporter le PDF final"), QMessageBox.ActionRole)
        c = m.addButton(QMessageBox.Cancel)
        m.setDefaultButton(a)
        m.setEscapeButton(c)
        cb = QCheckBox(T("Ne plus afficher ce message"))
        m.setCheckBox(cb)
        m.exec()
        if m.clickedButton() not in (a, b):
            return "non"
        if cb.isChecked():
            st.setValue("biblio_avertir", "false")
        if m.clickedButton() is b:
            return "final"
        self._warned.add(path)
        return "ok"
