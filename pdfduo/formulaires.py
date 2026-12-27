"""Fenêtres des champs interactifs : liste déroulante (choix proposés) et zone de signature."""
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QMessageBox,
                               QPlainTextEdit, QVBoxLayout)

from .i18n import T

SIG_HAND, SIG_CERT = "main", "certificat"


def _buttons(dlg, lay):
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    bb.accepted.connect(dlg.accept)
    bb.rejected.connect(dlg.reject)
    lay.addWidget(bb)


class ListDialog(QDialog):
    """Liste déroulante : nom du champ, un choix par ligne, réponse affichée au départ."""
    def __init__(self, parent, d):
        super().__init__(parent)
        self.setWindowTitle(T("Liste déroulante"))
        lay = QVBoxLayout(self)
        f = QFormLayout()
        lay.addLayout(f)
        self.name = QLineEdit(d.get("name", ""))
        f.addRow(T("Nom du champ"), self.name)
        self.opts = QPlainTextEdit("\n".join(d.get("options") or []))
        self.opts.setMinimumSize(320, 170)
        self.opts.setPlaceholderText(T("Un choix par ligne, par exemple :") + "\n1,5 mm²\n2,5 mm²\n6 mm²")
        f.addRow(T("Choix proposés") + "\n" + T("(un par ligne)"), self.opts)
        self.first = QComboBox()
        f.addRow(T("Affiché au départ"), self.first)
        self.free = QCheckBox(T("Permettre aussi une réponse libre"))
        self.free.setChecked(bool(d.get("libre")))
        f.addRow("", self.free)
        self.value = d.get("value") or ""
        self.opts.textChanged.connect(self.fill)
        self.fill()
        self.first.activated.connect(lambda _=0: setattr(self, "value", self.first.currentData()))
        _buttons(self, lay)
        self.opts.setFocus()

    def options(self):
        out = []
        for l in self.opts.toPlainText().split("\n"):
            if l.strip() and l.strip() not in out:
                out.append(l.strip())
        return out

    def fill(self):
        o = self.options()
        self.first.clear()
        self.first.addItem(T("(rien : à choisir)"), "")
        for x in o:
            self.first.addItem(x, x)
        self.first.setCurrentIndex(max(0, self.first.findData(self.value)))

    def accept(self):
        if not self.options():
            QMessageBox.information(self, T("Liste déroulante"), T("Écrivez au moins un choix, un par ligne."))
            return
        super().accept()

    def apply(self, d):
        d["name"] = self.name.text().strip() or d.get("name") or "liste"
        d["options"], d["value"], d["libre"] = self.options(), self.first.currentData() or "", self.free.isChecked()


class SigDialog(QDialog):
    """Zone de signature : à la main (par défaut) ou avec un certificat."""
    def __init__(self, parent, d):
        super().__init__(parent)
        self.setWindowTitle(T("Zone de signature"))
        lay = QVBoxLayout(self)
        f = QFormLayout()
        lay.addLayout(f)
        self.name = QLineEdit(d.get("name", ""))
        self.name.setPlaceholderText(T("ex. Signature du tuteur"))
        f.addRow(T("Texte du cadre"), self.name)
        self.kind = QComboBox()
        self.kind.addItem(T("À la main (souris, stylet, doigt)"), SIG_HAND)
        self.kind.addItem(T("Avec un certificat numérique (Acrobat)"), SIG_CERT)
        self.kind.setCurrentIndex(max(0, self.kind.findData(d.get("sig", SIG_HAND))))
        f.addRow(T("Type de signature"), self.kind)
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.info.setMinimumWidth(420)
        lay.addWidget(self.info)
        self.kind.currentIndexChanged.connect(self.explain)
        self.explain()
        _buttons(self, lay)

    def explain(self):
        self.info.setText(
            T("Dans PDF DUO : double-clic sur le cadre, puis signez à la souris. Dans les autres logiciels, un clic dans le cadre ne "
              "suffit pas, il faut leur outil : « Remplir et signer » dans Acrobat Reader, « Ajouter une signature » (en haut à "
              "droite) dans Firefox, « Dessiner » dans Edge.")
            if self.kind.currentData() == SIG_HAND else
            T("Acrobat affiche une flèche rouge et demande une identité numérique (certificat) : on ne peut pas y dessiner à la souris."))

    def apply(self, d):
        d["name"] = self.name.text().strip() or T("Signature")
        d["sig"] = self.kind.currentData()
