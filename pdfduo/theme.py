"""Couleurs et thèmes : les mêmes réglages que CÂBLE DUO et LUX DUO (thèmes, boutons, fond, panneaux, bandeau du haut,
papier, taille du texte, coins, boutons en relief)."""
import os

from PySide6.QtCore import QStandardPaths, Qt
from PySide6.QtGui import QColor, QGuiApplication, QPalette

_L = {"d": 0, "bg": "#e9eaec", "pan": "#ffffff", "ink": "#111214", "mut": "#5b5f66", "line": "#d2d4d8", "soft": "#f4f5f6",
      "head": "#141517", "work": "#6b7280"}
_D = {"d": 1, "bg": "#141517", "pan": "#1d1f22", "ink": "#ececec", "mut": "#9ba1a9", "line": "#34373c", "soft": "#25282c",
      "head": "#141517", "work": "#0c0d0e"}
THEMES = {                                              # mêmes noms et mêmes valeurs que dans la suite DUO
    "clair": _L,
    "sombre": _D,
    "ardoise": {"d": 1, "bg": "#1e2329", "pan": "#2a3038", "ink": "#e8ecf0", "mut": "#9aa5b1", "line": "#3a434e",
                "soft": "#323a44", "head": "#14181d", "work": "#14181d"},
    "nuit": {"d": 1, "bg": "#0f1a2e", "pan": "#16243d", "ink": "#e6edf7", "mut": "#93a4bd", "line": "#2a3b57",
             "soft": "#1d2d4a", "head": "#0a1222", "work": "#0a1222"},
    "sable": {"d": 0, "bg": "#efe8dc", "pan": "#fbf8f2", "ink": "#2b2418", "mut": "#6f6452", "line": "#ddd2bf",
              "soft": "#f3ece0", "head": "#3b3226", "work": "#8b8172"},
    "foret": {"d": 0, "bg": "#e3ebe4", "pan": "#f7faf7", "ink": "#16241a", "mut": "#56685a", "line": "#c9d6cb",
              "soft": "#edf3ee", "head": "#1d3324", "work": "#6d8272"},
    "contraste": {"d": 0, "bg": "#ffffff", "pan": "#ffffff", "ink": "#000000", "mut": "#1a1a1a", "line": "#000000",
                  "soft": "#f0f0f0", "head": "#000000", "work": "#7a7a7a"},
}
LABELS = (("", "Automatique"), ("clair", "Clair"), ("sombre", "Sombre"), ("ardoise", "Ardoise"), ("nuit", "Bleu nuit"),
          ("sable", "Sable"), ("foret", "Forêt"), ("contraste", "Contraste élevé"))
OLD = {"bleu nuit": "nuit", "auto": ""}                 # noms des versions précédentes
ACCENTS = ("#e53935", "#c87533", "#ff4f00", "#e11d48", "#7c3aed", "#2563eb", "#0891b2", "#059669", "#ca8a04", "#475569")
PAPERS = (("#ffffff", "Blanc"), ("#fbf6e9", "Crème"), ("#eef4fb", "Calque bleuté"))
SIZES = ((9.0, "Petite"), (10.0, "Normale"), (11.5, "Grande"))
CORNERS = ((2, "Carrés"), (7, "Arrondis"), (14, "Très arrondis"))
DEFAULT = {"theme": "nuit", "acc": "#e53935", "ts": 10.0, "r": 7, "bg": "", "pan": "", "head": "", "paper": "#ffffff",
           "relief": True, "work": ""}
KEYS = {"theme": "theme", "acc": "accent", "ts": "ui_texte", "r": "ui_coins", "bg": "ui_fond", "pan": "ui_panneaux",
        "head": "ui_bandeau", "paper": "ui_papier", "relief": "ui_relief", "work": "workspace"}


def load(st):
    """Réglages enregistrés (QSettings), complétés par les valeurs de départ."""
    u = {}
    for k, key in KEYS.items():
        v = st.value(key)
        d = DEFAULT[k]
        if v is None:
            u[k] = d
        elif isinstance(d, bool):
            u[k] = str(v).lower() != "false"
        elif isinstance(d, (int, float)):
            try:
                u[k] = type(d)(float(v))
            except (TypeError, ValueError):
                u[k] = d
        else:
            u[k] = str(v)
    u["theme"] = OLD.get(u["theme"], u["theme"])
    if u["theme"] not in THEMES and u["theme"] != "":
        u["theme"] = DEFAULT["theme"]
    for k in ("acc", "bg", "pan", "head", "paper", "work"):
        if u[k] and not QColor(u[k]).isValid():
            u[k] = DEFAULT[k]
    return u


def save(st, u):
    for k, key in KEYS.items():
        v = u[k]
        if v == "" and k != "theme":
            st.remove(key)
        else:
            st.setValue(key, ("true" if v else "false") if isinstance(v, bool) else v)


def mix(a, b, k):
    """k parts de a, le reste de b."""
    a, b = QColor(a), QColor(b)
    f = lambda x, y: round(x * k + y * (1 - k))
    return QColor(f(a.red(), b.red()), f(a.green(), b.green()), f(a.blue(), b.blue())).name()


def is_dark(c):
    c = QColor(c)
    return 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue() < 140


def ink_on(c):
    return "#f3f3f3" if is_dark(c) else "#111214"


def colors(u):
    """Couleurs effectives : le thème, puis les couleurs choisies à la main."""
    t = u["theme"]
    if t == "":
        hints = QGuiApplication.styleHints()
        t = "sombre" if hints and hints.colorScheme() == Qt.ColorScheme.Dark else "clair"
    c = dict(THEMES[t])
    if u["bg"]:
        c["bg"] = u["bg"]
    if u["pan"]:
        c["pan"] = u["pan"]
        c["soft"] = mix(u["pan"], "#888888", 0.9)
        if is_dark(c["pan"]) != is_dark(THEMES[t]["pan"]):      # panneau sombre sur un thème clair : le texte suit
            o = _D if is_dark(c["pan"]) else _L
            c.update(ink=o["ink"], mut=o["mut"], line=mix(o["ink"], c["pan"], 0.2), d=o["d"])
    if u["head"]:
        c["head"] = u["head"]
    if u["work"]:
        c["work"] = u["work"]
    c["bg_ink"] = c["ink"] if is_dark(c["bg"]) == is_dark(c["pan"]) else ink_on(c["bg"])
    c["head_ink"] = ink_on(c["head"])
    c["head_line"] = mix(c["head_ink"], c["head"], 0.3)
    c["acc"], c["acc_ink"] = u["acc"], "#ffffff" if QColor(u["acc"]).lightness() < 190 else "#111214"
    c["hover"] = mix(c["acc"], c["pan"], 0.14)
    c["sel"] = mix(c["acc"], c["pan"], 0.24)
    c["b1"], c["b2"], c["bs"] = ("#41454c", "#26292d", "#08090a") if c["d"] else ("#ffffff", "#e2e4e8", "#a3a8b0")
    if c["d"] and THEMES[t] is not _D or u["pan"]:              # relief dans le ton du thème
        c["b1"], c["b2"], c["bs"] = mix(c["pan"], "#ffffff", 0.86), mix(c["pan"], "#000000", 0.92), mix(c["pan"], "#000000", 0.4 if c["d"] else 0.68)
    return c


def palette(c):
    p = QPalette()
    for role, key in ((QPalette.Window, "bg"), (QPalette.Base, "soft"), (QPalette.AlternateBase, "pan"),
                      (QPalette.Button, "pan"), (QPalette.ToolTipBase, "pan")):
        p.setColor(role, QColor(c[key]))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText, QPalette.ToolTipText):
        p.setColor(role, QColor(c["ink"]))
    p.setColor(QPalette.WindowText, QColor(c["bg_ink"]))
    p.setColor(QPalette.PlaceholderText, QColor(c["mut"]))
    p.setColor(QPalette.Highlight, QColor(c["acc"]))
    p.setColor(QPalette.HighlightedText, QColor(c["acc_ink"]))
    p.setColor(QPalette.Link, QColor(c["acc"]))
    p.setColor(QPalette.Disabled, QPalette.Text, QColor(c["mut"]))
    p.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(c["mut"]))
    return p


def _svg(name, body, color):
    """Petite image (coche, flèches) de la couleur voulue, pour la feuille de style ; chemin du fichier."""
    d = os.path.join(QStandardPaths.writableLocation(QStandardPaths.CacheLocation) or ".", "theme")
    f = os.path.join(d, f"{name}-{color.lstrip('#')}.svg")
    if not os.path.exists(f):
        try:
            os.makedirs(d, exist_ok=True)
            with open(f, "w", encoding="utf-8") as fh:
                fh.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path d="{body}" fill="none" '
                         f'stroke="{color}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>')
        except OSError:
            return ""
    return f.replace("\\", "/")


def stylesheet(c, u):
    r = u["r"]
    v = dict(c, r=r, r1=max(1, r - 1), r3=r + 3, fs=f"{u['ts']:g}", fsmall=f"{u['ts'] * 0.8:g}",
             ck=_svg("coche", "M3 8.5 L6.5 12 L13 4.5", c["acc_ink"]), dn=_svg("bas", "M4 6 L8 10.5 L12 6", c["ink"]),
             up=_svg("haut", "M4 10.5 L8 6 L12 10.5", c["ink"]))
    v["acc1"], v["acc2"], v["accs"] = mix(c["acc"], "#ffffff", 0.78), mix(c["acc"], "#000000", 0.86), mix(c["acc"], "#000000", 0.55)
    css = """
QMainWindow, QDialog {{ background: {bg}; }}
QWidget {{ font-size: {fs}pt; }}
QMenuBar {{ background: {head}; color: {head_ink}; padding: 3px; }}
QMenuBar::item {{ background: transparent; color: {head_ink}; padding: 6px 10px; border-radius: {r1}px; }}
QMenuBar::item:selected, QMenuBar::item:pressed {{ background: {acc}; color: {acc_ink}; }}
QToolBar#rapide QToolButton {{ color: {head_ink}; }}
QToolBar#rapide QToolButton:hover {{ background: {acc}; color: {acc_ink}; }}
QMenu {{ background: {pan}; color: {ink}; border: 1px solid {line}; padding: 5px; }}
QMenu::item {{ padding: 6px 22px 6px 14px; border-radius: {r1}px; }}
QMenu::item:selected {{ background: {sel}; color: {ink}; }}
QMenu::item:disabled {{ color: {mut}; }}
QMenu::separator {{ height: 1px; background: {line}; margin: 4px 8px; }}
QToolBar {{ background: {pan}; border: none; border-bottom: 1px solid {line}; padding: 4px; spacing: 4px; }}
QToolBar::separator {{ background: {line}; width: 1px; height: 1px; margin: 4px; }}
QToolBar#rapide::separator {{ background: {head_line}; width: 1px; margin: 5px 4px; }}
QToolBar#outils {{ border-bottom: none; border-right: 1px solid {line}; }}
QToolBar QLabel {{ color: {mut}; padding: 0 2px 0 6px; }}
QToolButton {{ border: 1px solid transparent; border-radius: {r}px; padding: 4px 6px; color: {ink}; }}
QToolButton:hover {{ background: {hover}; }}
QToolButton:checked {{ background: {sel}; border: 1px solid {acc}; color: {ink}; }}
QToolBar#outils QToolButton {{ min-width: 66px; font-size: {fsmall}pt; padding: 2px 2px; }}
QToolButton::menu-button {{ border: none; width: 13px; }}
QToolButton::menu-button:hover {{ background: {acc}; border-radius: 4px; }}
QToolBar#outils QToolButton[popupMode="1"] {{ min-width: 55px; padding: 2px 13px 2px 2px; }}
QDockWidget {{ titlebar-close-icon: none; color: {bg_ink}; }}
QDockWidget::title {{ background: {bg}; padding: 7px 10px; border-bottom: 1px solid {line};
                      font-weight: 600; text-align: left; }}
QDockWidget > QWidget {{ background: {pan}; }}
QDockWidget QLabel, QDockWidget QCheckBox, QToolBar QCheckBox {{ color: {ink}; }}
QListWidget, QTableWidget, QScrollArea, QPlainTextEdit {{ background: {pan}; color: {ink}; border: 1px solid {line};
                      border-radius: {r}px; }}
QTableWidget {{ gridline-color: {line}; }}
QListWidget::item {{ border-radius: {r1}px; padding: 2px; }}
QListWidget::item:hover {{ background: {hover}; }}
QListWidget::item:selected {{ background: {sel}; color: {ink}; }}
QLineEdit, QComboBox, QDoubleSpinBox, QSpinBox, QFontComboBox {{ background: {soft}; color: {ink}; border: 1px solid {line};
                      border-radius: {r1}px; padding: 3px 6px; min-height: 20px; }}
QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus, QSpinBox:focus {{ border: 1px solid {acc}; }}
QComboBox::drop-down {{ border: none; width: 20px; }}
QComboBox::down-arrow {{ image: url("{dn}"); width: 11px; height: 11px; }}
QComboBox QAbstractItemView {{ background: {pan}; color: {ink}; border: 1px solid {line}; selection-background-color: {sel};
                      selection-color: {ink}; }}
QAbstractSpinBox {{ padding-right: 18px; }}
QAbstractSpinBox::up-button {{ subcontrol-origin: border; subcontrol-position: top right; width: 18px; border: none; }}
QAbstractSpinBox::down-button {{ subcontrol-origin: border; subcontrol-position: bottom right; width: 18px; border: none; }}
QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover {{ background: {hover}; }}
QAbstractSpinBox::up-arrow {{ image: url("{up}"); width: 9px; height: 9px; }}
QAbstractSpinBox::down-arrow {{ image: url("{dn}"); width: 9px; height: 9px; }}
QPushButton {{ background: {pan}; color: {ink}; border: 1px solid {line}; border-radius: {r}px; padding: 5px 12px; }}
QPushButton:hover {{ background: {hover}; border: 1px solid {acc}; }}
QPushButton:disabled {{ color: {mut}; }}
QPushButton:checked, QPushButton:default {{ background: {acc}; color: {acc_ink}; border: 1px solid {acc}; }}
QCheckBox::indicator, QRadioButton::indicator, QListWidget::indicator, QTableWidget::indicator {{ width: 15px; height: 15px;
                      border: 1px solid {mut}; background: {soft}; }}
QCheckBox::indicator, QListWidget::indicator, QTableWidget::indicator {{ border-radius: 4px; }}
QRadioButton::indicator {{ border-radius: 8px; }}
QCheckBox::indicator:checked, QListWidget::indicator:checked, QTableWidget::indicator:checked {{ background: {acc};
                      border: 1px solid {acc}; image: url("{ck}"); }}
QRadioButton::indicator:checked {{ background: {acc}; border: 4px solid {soft}; width: 9px; height: 9px; }}
QTabBar::tab {{ background: {bg}; color: {bg_ink}; padding: 6px 12px; border-top-left-radius: {r}px; border-top-right-radius: {r}px; }}
QTabBar::tab:selected {{ background: {pan}; color: {acc}; font-weight: 600; }}
QStatusBar {{ background: {pan}; border-top: 1px solid {line}; color: {mut}; }}
QHeaderView::section {{ background: {bg}; color: {bg_ink}; border: none; padding: 4px; }}
QScrollBar:vertical {{ background: transparent; width: 11px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {mut}; border-radius: 3px; min-height: 30px; }}
QScrollBar:horizontal {{ background: transparent; height: 11px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {mut}; border-radius: 3px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QToolTip {{ background: {pan}; color: {ink}; border: 1px solid {line}; padding: 5px; }}
"""
    if u["relief"]:                                     # boutons en relief, comme CÂBLE DUO et LUX DUO
        css += """
QPushButton {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {b1}, stop:1 {b2}); border: 1px solid {bs};
              border-bottom: 3px solid {bs}; padding: 4px 12px; }}
QPushButton:hover {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {b1}, stop:1 {sel}); border: 1px solid {bs};
              border-bottom: 3px solid {bs}; }}
QPushButton:pressed {{ border-bottom: 1px solid {bs}; padding: 6px 12px 4px 12px; background: {b2}; }}
QPushButton:checked, QPushButton:default {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {acc1}, stop:0.55 {acc},
              stop:1 {acc2}); color: {acc_ink}; border: 1px solid {accs}; border-bottom: 3px solid {accs}; }}
QToolBar#outils QToolButton, QToolBar#formulaire QToolButton, QToolBar#grille QToolButton {{
              background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {b1}, stop:1 {b2}); border: 1px solid {bs};
              border-bottom: 2px solid {bs}; padding: 1px 4px; }}
QToolBar#outils QToolButton:hover, QToolBar#formulaire QToolButton:hover, QToolBar#grille QToolButton:hover {{
              background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {b1}, stop:1 {sel}); }}
QToolBar#outils QToolButton:checked, QToolBar#formulaire QToolButton:checked, QToolBar#grille QToolButton:checked {{
              background: {sel}; border: 1px solid {acc}; border-top: 2px solid {acc}; }}
"""
    return css.format(**v)
