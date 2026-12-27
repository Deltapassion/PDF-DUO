"""Écriture directe dans les cases d'un tableau, comme dans un tableur.

« = » commence une formule : les fonctions de base sont proposées sous la case et un clic (ou un glisser) sur
d'autres cases écrit leur nom dans la formule. Entrée : case du dessous ; Tab : case de droite ; Échap : annuler.
"""
import re

from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPen, QPolygonF
from PySide6.QtWidgets import (QApplication, QFrame, QGraphicsItem, QHBoxLayout, QLabel, QLineEdit, QToolButton, QVBoxLayout)

from . import calc
from . import table as TB
from .i18n import T
from .items import text_font

# fonction, aide ; le nom français et le nom anglais sont tous deux compris par le calculateur
FUNCS = (("SOMME", "SUM", "Additionner des cases"), ("MOYENNE", "AVERAGE", "Moyenne des cases"),
         ("MIN", "MIN", "Plus petite valeur"), ("MAX", "MAX", "Plus grande valeur"),
         ("PRODUIT", "PRODUCT", "Multiplier des cases"), ("NB", "COUNT", "Nombre de cases remplies"),
         ("√", "√", "Racine carrée"), ("ARRONDI", "ROUND", "Arrondir : ARRONDI(A1;2)"))
FRENCH = ("fr",)


def ref_name(r, c):
    return f"{calc.col_name(c)}{r + 1}"


class Overlay(QGraphicsItem):
    """Lettres des colonnes, numéros des lignes et cadre des cases choisies, dessinés seulement à l'écran."""
    def __init__(self, ed):
        super().__init__()
        self.ed = ed
        self.setZValue(1e6)
        self.setAcceptedMouseButtons(Qt.NoButton)

    def boundingRect(self):
        return self.ed.item.mapRectToScene(self.ed.item.local_rect()).adjusted(-30, -20, 6, 6)

    def paint(self, p, opt, w=None):
        ed = self.ed
        if ed.done or getattr(self.scene(), "exporting", False):
            return
        xs, ys = ed.item.table_grid()
        o = ed.item.scenePos()
        p.save()
        p.translate(o)
        p.setFont(text_font(100))
        fs = 6.5
        fm_h = 100
        for n in range(len(xs) - 1 + len(ys) - 1):
            col = n < len(xs) - 1
            k = n if col else n - (len(xs) - 1)
            box = QRectF(xs[k], -11, xs[k + 1] - xs[k], 10) if col else QRectF(-15, ys[k], 14, ys[k + 1] - ys[k])
            on = (k == ed.c) if col else (k == ed.r)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(30, 136, 229, 235) if on else QColor(207, 216, 220, 235))
            p.drawRect(box.adjusted(0.4, 0.4, -0.4, -0.4))
            p.setPen(QColor("#ffffff") if on else QColor("#263238"))
            p.save()
            p.translate(box.topLeft())
            p.scale(fs / fm_h, fs / fm_h)
            p.drawText(QRectF(0, 0, box.width() * fm_h / fs, box.height() * fm_h / fs), int(Qt.AlignCenter),
                       calc.col_name(k) if col else str(k + 1))
            p.restore()
        for (r0, c0, r1, c1), colr in ed.marks():
            box = QRectF(QPointF(xs[c0], ys[r0]), QPointF(xs[c1 + 1], ys[r1 + 1]))
            c = QColor(colr)
            p.setPen(QPen(c, 1.4))
            c.setAlpha(40)
            p.setBrush(c)
            p.drawRect(box)
        p.restore()


class Strip(QFrame):
    """Bande sous la case : fonctions proposées, résultat, « garder comme texte »."""
    def __init__(self, ed, parent):
        super().__init__(parent)
        self.ed = ed
        self.setObjectName("cellStrip")
        self.setFocusPolicy(Qt.NoFocus)
        self.setStyleSheet("QFrame#cellStrip { background: #fffde7; border: 1px solid #90a4ae; border-radius: 6px; }"
                           "QLabel { color: #263238; }"
                           "QToolButton { background: #ffffff; color: #0d47a1; border: 1px solid #b0bec5; border-radius: 4px;"
                           " padding: 3px 7px; font-weight: 600; } QToolButton:hover { background: #ffd600; }")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(7, 5, 7, 5)
        lay.setSpacing(4)
        row = QHBoxLayout()
        row.setSpacing(4)
        self.btn = []
        from . import i18n
        for fr, en, tip in FUNCS:
            name = fr if i18n.LANG in FRENCH else en
            b = QToolButton(text=name)
            b.setFocusPolicy(Qt.NoFocus)
            b.setToolTip(T(tip))
            b.clicked.connect(lambda _=False, n=name: ed.function(n))
            row.addWidget(b)
            self.btn.append((b, name))
        row.addStretch(1)
        lay.addLayout(row)
        self.res = QLabel()
        lay.addWidget(self.res)
        foot = QHBoxLayout()
        hint = QLabel(T("Cliquez une case, ou glissez sur plusieurs, pour les mettre dans la formule."))
        hint.setStyleSheet("color: #546e7a;")
        foot.addWidget(hint, 1)
        t = QToolButton(text=T("Ce n'est pas une formule"))
        t.setFocusPolicy(Qt.NoFocus)
        t.setToolTip(T("Garder le texte tel quel, avec son signe ="))
        t.clicked.connect(ed.keep_text)
        foot.addWidget(t)
        lay.addLayout(foot)

    def mousePressEvent(self, e):
        e.accept()


class CellEditor(QObject):
    def __init__(self, view, item, r, c, text=None):
        super().__init__(view)
        self.view, self.item, self.mw = view, item, view.mw
        self.done = True
        self.d = TB.fix(item.d)
        self.literal = False
        self.pick = None                        # référence en cours de choix à la souris : (début, fin dans le texte, case)
        self.edit = QLineEdit(view.viewport())
        self.edit.installEventFilter(self)
        self.edit.textEdited.connect(self.typed)
        self.edit.textChanged.connect(self.update_strip)
        self.edit.cursorPositionChanged.connect(lambda *_: self.over.update())
        self.strip = Strip(self, view.viewport())
        self.strip.hide()
        self.r, self.c = r, c
        self.over = Overlay(self)
        item.scene().addItem(self.over)
        for sb in (view.horizontalScrollBar(), view.verticalScrollBar()):
            sb.valueChanged.connect(self.place)
        QApplication.instance().focusChanged.connect(self._focus)
        self.done = False
        self.open(r, c, text)

    # ------------------------------------------------------------------ case en cours
    def anchor(self, r, c):
        return TB.covered(self.d).get((r, c), (r, c))

    def open(self, r, c, text=None):
        self.r, self.c = self.anchor(r, c)
        v = str(self.d["cells"].get(f"{self.r},{self.c}", ""))
        self.literal = v.startswith("'=")
        self.pick = None
        self.edit.setText((v[1:] if self.literal else v) if text is None else text)
        self.place()
        self.edit.show()
        self.edit.raise_()
        self.edit.setFocus()
        self.edit.selectAll() if text is None else self.edit.end(False)
        self.update_strip()
        self.over.update()

    def box(self, r, c):
        xs, ys = self.item.table_grid()
        rs, cs = (self.d.get("spans") or {}).get(f"{r},{c}") or (1, 1)
        return QRectF(QPointF(xs[c], ys[r]), QPointF(xs[min(len(xs) - 1, c + cs)], ys[min(len(ys) - 1, r + rs)]))

    def place(self, *_):
        if self.done:
            return
        v = self.view
        q = v.mapFromScene(self.item.mapRectToScene(self.box(self.r, self.c))).boundingRect()
        px = max(9, min(round(self.d.get("size", 9) * v.zoom()), max(9, q.height() - 4)))
        al = {"left": "left", "right": "right"}.get(self.d.get("align"), "center")
        self.edit.setAlignment({"left": Qt.AlignLeft, "right": Qt.AlignRight}.get(al, Qt.AlignHCenter)
                               if not self.is_formula() else Qt.AlignLeft)
        self.edit.setStyleSheet("QLineEdit { background: #fffde7; color: #000000; border: 2px solid #1e88e5; border-radius: 0;"
                                f" padding: 0 3px; min-height: 0; font-size: {px}px; }}")
        w = q.width()
        if self.is_formula():                   # une formule est souvent plus longue que la case
            w = max(w, min(self.edit.fontMetrics().horizontalAdvance(self.edit.text()) + 30, v.viewport().width() - q.x()))
        self.edit.setGeometry(q.x(), q.y(), max(w, 24), max(q.height(), 16))
        self.strip.adjustSize()
        vp = v.viewport().rect()
        x = min(max(4, q.x()), max(4, vp.width() - self.strip.width() - 4))
        y = q.y() + max(q.height(), 16) + 4
        table_bottom = v.mapFromScene(self.item.mapRectToScene(self.item.local_rect())).boundingRect().bottom() + 6
        y = table_bottom if table_bottom + self.strip.height() < vp.height() else y     # sous le tableau : cases visibles
        if y + self.strip.height() > vp.height() - 4:
            y = max(4, q.y() - self.strip.height() - 4)
        self.strip.move(int(x), int(y))

    def is_formula(self):
        return self.edit.text().startswith("=") and not self.literal

    # ------------------------------------------------------------------ formule
    def typed(self, txt):
        self.pick = None
        if not txt.startswith("="):
            self.literal = False

    def update_strip(self, *_):
        if self.done:
            return
        f = self.is_formula()
        if f:
            txt = self.edit.text()
            left = txt[:self.edit.cursorPosition()]
            m = re.search(r"([A-Za-z]+)$", left)
            word = m.group(1).upper() if m else ""
            fits = [n for _, n in self.strip.btn if n.startswith(word)] if word else []
            for b, n in self.strip.btn:         # les lettres tapées réduisent la liste
                b.setVisible(not fits or n in fits)
            self.first = fits[0] if fits and word != fits[0] else None
            val = ""
            if len(txt) > 1:
                try:
                    val = TB.compute(self.preview(self.closed(txt))).get((self.r, self.c), "")
                except Exception:
                    val = ""
            if val.startswith("#"):
                val = "…" if "CIRC" not in val.upper() else val
            self.strip.res.setText(f"<b>{ref_name(self.r, self.c)}</b> = <b>{val}</b>")
            self.strip.adjustSize()
        self.strip.setVisible(f)
        if f:
            self.strip.raise_()
        self.place()
        self.over.update()

    def preview(self, txt):
        return {**self.d, "cells": {**self.d["cells"], f"{self.r},{self.c}": txt}}

    @staticmethod
    def closed(txt):
        """Parenthèses oubliées à la fin : on les ajoute."""
        return txt + ")" * max(0, txt.count("(") - txt.count(")"))

    def function(self, name):
        """Fonction choisie : écrite avec ses parenthèses, le curseur entre les deux."""
        t, p = self.edit.text(), self.edit.cursorPosition()
        m = re.search(r"([A-Za-z]+)$", t[:p])
        s = m.start() if m and name.startswith(m.group(1).upper()) else p
        t = t[:s] + name + "()" + t[p:]
        self.pick = None
        self.edit.setText(t)
        self.edit.setCursorPosition(s + len(name) + 1)
        self.edit.setFocus()
        self.update_strip()

    def keep_text(self):
        self.literal = True
        self.edit.setFocus()
        self.update_strip()

    def marks(self):
        """Cases citées dans la formule, chacune sa couleur (comme dans un tableur)."""
        if not self.is_formula():
            return []
        cols = ("#1e88e5", "#e53935", "#8e24aa", "#43a047", "#fb8c00")
        out = []
        for m in re.finditer(r"\b([A-Za-z]{1,2}\d{1,3})(?:\s*:\s*([A-Za-z]{1,2}\d{1,3}))?\b", self.edit.text()):
            a = calc.parse_ref(m.group(1))
            b = calc.parse_ref(m.group(2)) if m.group(2) else a
            if a and b:
                r0, r1, c0, c1 = min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])
                if r1 < self.d["rows"] and c1 < self.d["cols"] and r0 >= 0:
                    out.append(((r0, c0, r1, c1), cols[len(out) % len(cols)]))
        return out

    def put_ref(self, r0, c0, r1, c1):
        """Écrit (ou remplace) la référence choisie à la souris."""
        a, b = (min(r0, r1), min(c0, c1)), (max(r0, r1), max(c0, c1))
        ref = ref_name(*a) + (":" + ref_name(*b) if a != b else "")
        t = self.edit.text()
        if self.pick:
            s, e = self.pick[:2]
        else:
            s = e = self.edit.cursorPosition()
            left = t[:s].rstrip()
            if left and (left[-1].isalnum() or left[-1] == ")"):    # après une valeur : un séparateur d'abord
                sep = ";" if t[:s].count("(") > t[:s].count(")") else "+"
                t = t[:s] + sep + t[s:]
                s = e = s + 1
        t = t[:s] + ref + t[e:]
        self.pick = (s, s + len(ref))
        self.edit.setText(t)
        self.edit.setCursorPosition(s + len(ref))
        self.update_strip()

    # ------------------------------------------------------------------ souris (appelé par la page)
    def cell_at(self, sp):
        p = self.item.mapFromScene(sp)
        xs, ys = self.item.table_grid()
        if not (xs[0] <= p.x() <= xs[-1] and ys[0] <= p.y() <= ys[-1]):
            return None
        c = next(i for i in range(len(xs) - 1) if p.x() <= xs[i + 1])
        r = next(i for i in range(len(ys) - 1) if p.y() <= ys[i + 1])
        return r, c

    def press(self, sp):
        """Renvoie True si le clic concerne le tableau en cours d'écriture."""
        q = self.cell_at(sp)
        if q is None:
            self.finish()
            return False
        if self.is_formula():
            if self.anchor(*q) != (self.r, self.c):
                self.start = q
                self.drag = True
                self.put_ref(*q, *q)
            QTimer.singleShot(0, self.edit.setFocus)
            return True
        self.save()
        self.open(*q)
        QTimer.singleShot(0, self.edit.setFocus)
        return True

    drag = False

    def move(self, sp):
        if not self.drag:
            return False
        q = self.cell_at(sp)
        if q:
            self.put_ref(*self.start, *q)
        return True

    def release(self):
        was, self.drag = self.drag, False
        if was:
            self.edit.setFocus()
        return was

    # ------------------------------------------------------------------ clavier
    def eventFilter(self, obj, ev):
        if obj is not self.edit or self.done:
            return False
        if ev.type() == QEvent.ShortcutOverride and ev.key() in (Qt.Key_Escape, Qt.Key_Delete, Qt.Key_Tab):
            ev.accept()
            return True
        if ev.type() != QEvent.KeyPress:
            return False
        k = ev.key()
        if k == Qt.Key_Escape:
            self.finish(save=False)
            return True
        if k in (Qt.Key_Return, Qt.Key_Enter):
            self.go(-1 if ev.modifiers() & Qt.ShiftModifier else 1, 0)
            return True
        if k in (Qt.Key_Tab, Qt.Key_Backtab):
            if k == Qt.Key_Tab and self.is_formula() and getattr(self, "first", None):
                self.function(self.first)       # « =som » + Tab : SOMME( )
                return True
            self.go(0, -1 if k == Qt.Key_Backtab else 1)
            return True
        if k in (Qt.Key_Up, Qt.Key_Down) and not self.is_formula():
            self.go(-1 if k == Qt.Key_Up else 1, 0)
            return True
        return False

    def go(self, dr, dc):
        """Valide et passe à la case voisine ; au bout du tableau, l'écriture se termine."""
        R, C = self.d["rows"], self.d["cols"]
        r, c = self.r, self.c
        cov = TB.covered(self.d)
        self.save()
        while True:
            if dc:
                c += dc
                if c >= C:
                    r, c = r + 1, 0
                elif c < 0:
                    r, c = r - 1, C - 1
            else:
                r += dr
            if not (0 <= r < R and 0 <= c < C):
                self.finish(save=False)
                return
            if (r, c) not in cov:
                break
        self.open(r, c)

    # ------------------------------------------------------------------ fin
    def save(self):
        t = self.edit.text().strip()
        if self.literal and t.startswith("="):
            t = "'" + t
        elif t.startswith("=") and len(t) > 1:
            t = self.closed(t)
        key = f"{self.r},{self.c}"
        if t == str(self.d["cells"].get(key, "")):
            return
        if t:
            self.d["cells"][key] = t
        else:
            self.d["cells"].pop(key, None)
        self.item.update_geom()
        self.item.update()
        self.mw.commit()

    def _focus(self, *_):
        if not self.done:
            QTimer.singleShot(150, self._check)

    def _check(self):
        if self.done or self.edit.hasFocus() or self.drag:
            return
        if QApplication.activePopupWidget() is not None or QApplication.activeModalWidget() is not None:
            return
        if not self.mw.isActiveWindow():        # autre fenêtre au premier plan : on garde la saisie ouverte
            return
        self.finish()

    def finish(self, save=True):
        if self.done:
            return
        if save and self.item.scene() is not None:
            self.save()
        self.done = True
        try:
            QApplication.instance().focusChanged.disconnect(self._focus)
            for sb in (self.view.horizontalScrollBar(), self.view.verticalScrollBar()):
                sb.valueChanged.disconnect(self.place)
        except (RuntimeError, TypeError):
            pass
        if self.over.scene() is not None:
            self.over.scene().removeItem(self.over)
        for x in (self.edit, self.strip):
            x.hide()
            x.deleteLater()
        if getattr(self.view, "cell", None) is self:
            self.view.cell = None
        self.mw.refresh_props()
        self.view.setFocus()
