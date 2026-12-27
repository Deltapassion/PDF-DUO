"""Fenêtre « Réglages » : langue, thème, couleurs, taille du texte, coins, relief — les mêmes choix que CÂBLE DUO et LUX DUO."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                               QPushButton, QToolButton, QVBoxLayout, QWidget)

from . import theme as th
from .i18n import T


class Swatch(QToolButton):
    """Pastille de couleur."""
    def __init__(self, col, on=False, tip=None, size=26):
        super().__init__()
        self.col = col
        self.setFixedSize(size, size)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tip or col)
        self.mark(on)

    def mark(self, on):
        ring = self.palette().windowText().color().name()
        self.setStyleSheet(f"QToolButton {{ background: {self.col}; border-radius: 6px; padding: 0; "
                           f"border: {'3px solid ' + ring if on else '1px solid #888'}; }}")


class ColorPick(QPushButton):
    """Bouton qui montre une couleur et ouvre le choix d'une autre."""
    picked = Signal(str)

    def __init__(self, title):
        super().__init__()
        self.title = title
        self.col = "#ffffff"
        self.setFixedWidth(86)
        self.setAutoDefault(False)
        self.clicked.connect(self.ask)

    def show_color(self, c):
        self.col = c
        self.setStyleSheet(f"QPushButton {{ background: {c}; border: 1px solid #888; min-height: 18px; }}")

    def ask(self):
        c = QColorDialog.getColor(QColor(self.col), self, self.title)
        if c.isValid():
            self.picked.emit(c.name())


class SettingsDialog(QDialog):
    """Chaque choix s'applique tout de suite."""
    def __init__(self, mw):
        super().__init__(mw)
        from .app import LANG_NAMES, i18n_lang
        self.mw = mw
        self.u = dict(mw.ui)
        self.setWindowTitle(T("Réglages"))
        lay = QVBoxLayout(self)
        f = QFormLayout()
        lay.addLayout(f)
        self.lang = QComboBox()
        for code, name in LANG_NAMES.items():
            self.lang.addItem(name, code)
        self.lang.setCurrentIndex(self.lang.findData(i18n_lang()))
        self.lang.activated.connect(self.change_lang)
        f.addRow(T("Langue"), self.lang)
        self.theme = self.combo(f, T("Thème"), th.LABELS, "theme")
        self.ts = self.combo(f, T("Taille du texte"), th.SIZES, "ts")
        self.r = self.combo(f, T("Coins"), th.CORNERS, "r")
        g = QGroupBox(T("Couleur des boutons et repères"))
        row = QHBoxLayout(g)
        self.sw = []
        for c in th.ACCENTS:
            b = Swatch(c)
            b.clicked.connect(lambda _=False, c=c: self.put(acc=c))
            row.addWidget(b)
            self.sw.append(b)
        self.acc = ColorPick(T("Couleur personnalisée"))
        self.acc.setToolTip(T("Couleur personnalisée"))
        self.acc.picked.connect(lambda c: self.put(acc=c))
        row.addWidget(self.acc)
        row.addStretch(1)
        lay.addWidget(g)
        f2 = QFormLayout()
        lay.addLayout(f2)
        self.pick = {}
        for key, name in (("bg", T("Fond")), ("pan", T("Panneaux")), ("head", T("Bandeau du haut")), ("work", T("Autour de la page"))):
            b = ColorPick(name)
            b.picked.connect(lambda c, key=key: self.put(**{key: c}))
            f2.addRow(name, b)
            self.pick[key] = b
        self.paper = self.combo(f2, T("Papier (à l'écran seulement)"), th.PAPERS, "paper")
        self.relief = QCheckBox(T("Boutons en relief"))
        self.relief.toggled.connect(lambda v: self.put(relief=v))
        f2.addRow("", self.relief)
        note = QLabel(T("Mêmes réglages que dans CÂBLE DUO et LUX DUO."))
        note.setWordWrap(True)
        lay.addWidget(note)
        bar = QHBoxLayout()
        rs = QPushButton(T("Couleurs par défaut"))
        rs.setAutoDefault(False)
        rs.clicked.connect(lambda: self.put(**th.DEFAULT))
        bar.addWidget(rs)
        bar.addStretch(1)
        ok = QPushButton(T("Fermer"))
        ok.setDefault(True)
        ok.clicked.connect(self.accept)
        bar.addWidget(ok)
        lay.addLayout(bar)
        self.refresh()

    def combo(self, form, name, choices, key):
        c = QComboBox()
        for v, lab in choices:
            c.addItem(T(lab), v)
        c.setProperty("k", key)
        extra = {"bg": "", "pan": "", "head": "", "work": ""} if key == "theme" else {}     # comme dans la suite
        c.activated.connect(lambda _=0: self.put(**extra, **{key: c.currentData()}))
        form.addRow(name, c)
        return c

    def put(self, **kw):
        self.u.update(kw)
        self.mw.set_ui(self.u)
        self.refresh()

    def refresh(self):
        u, c = self.u, th.colors(self.u)
        for cb in (self.theme, self.ts, self.r, self.paper):
            i = cb.findData(u[cb.property("k")])
            cb.setCurrentIndex(max(0, i))
        for b in self.sw:
            b.mark(b.col == u["acc"])
        self.acc.show_color(u["acc"])
        for k, b in self.pick.items():
            b.show_color(c[k])
        self.relief.blockSignals(True)
        self.relief.setChecked(u["relief"])
        self.relief.blockSignals(False)

    def change_lang(self):
        from .app import i18n_lang
        code = self.lang.currentData()
        if code != i18n_lang():
            self.accept()
            self.mw.set_lang(code)
