"""Assembler plusieurs PDF en un seul document : pages choisies dans chaque fichier ou document ouvert.
Deux façons : un simple document (pages mises bout à bout) ou un dossier technique (signets et page de sommaire)."""
import os

import pymupdf
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QIcon, QPixmap, QImage
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem, QPushButton,
                               QFileDialog, QCheckBox, QLineEdit, QLabel, QMessageBox, QHeaderView, QAbstractItemView,
                               QRadioButton, QButtonGroup, QWidget, QListWidget, QListWidgetItem, QListView,
                               QDialogButtonBox, QApplication)

from .i18n import T

IMG_EXT = (".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff")
SRC_ROLE = Qt.UserRole          # ("file", chemin) ou ("tab", index de l'onglet)


def parse_pages(txt, n):
    """« toutes » / vide → toutes les pages ; sinon « 1-3,5,8- » (numérotation à partir de 1)."""
    txt = (txt or "").strip().lower()
    if not txt or txt in (T("toutes").lower(), "toutes", "all", "*"):
        return list(range(n))
    pages = []
    for part in txt.replace(" ", "").replace(";", ",").split(","):
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            a = int(a) if a else 1
            b = int(b) if b else n
            pages += [p for p in range(a - 1, min(b, n)) if p >= 0]
        else:
            p = int(part) - 1
            if 0 <= p < n:
                pages.append(p)
    return pages


def pages_text(pages, n):
    """[0, 1, 2, 4] → « 1-3,5 » ; toutes les pages → « toutes »."""
    pages = sorted(set(pages))
    if pages == list(range(n)):
        return T("toutes")
    out, i = [], 0
    while i < len(pages):
        j = i
        while j + 1 < len(pages) and pages[j + 1] == pages[j] + 1:
            j += 1
        out.append(str(pages[i] + 1) if i == j else f"{pages[i] + 1}-{pages[j] + 1}")
        i = j + 1
    return ",".join(out)


def open_any(src):
    """Chemin d'un PDF / d'une image, octets d'un PDF ou document PyMuPDF déjà ouvert."""
    if isinstance(src, pymupdf.Document):
        return src
    if isinstance(src, (bytes, bytearray)):
        return pymupdf.open("pdf", bytes(src))
    d = pymupdf.open(src)
    if not d.is_pdf:
        d = pymupdf.open("pdf", d.convert_to_pdf())
    return d


def build(entries, bookmarks=True, summary_title=""):
    """entries : [(source, texte des pages, titre du signet)] → document PyMuPDF assemblé."""
    out = pymupdf.open()
    marks = []
    for src, ptxt, title in entries:
        src = open_any(src)
        pages = parse_pages(ptxt, len(src))
        if not pages:
            continue
        marks.append((title, len(out)))
        for p in pages:
            out.insert_pdf(src, from_page=p, to_page=p)
    if summary_title and marks:
        r = pymupdf.paper_rect("a4")
        pg = out.new_page(0, width=r.width, height=r.height)
        marks = [(t, p + 1) for t, p in marks]
        y = 90
        pg.insert_text((60, y), summary_title, fontsize=22, fontname="hebo")
        y += 40
        for t, p in marks:
            if y > r.height - 60:
                break
            label = t if len(t) < 70 else t[:67] + "…"
            pg.insert_text((70, y), label, fontsize=12, fontname="helv")
            pg.insert_text((r.width - 110, y), f"p. {p + 1}", fontsize=12, fontname="helv")
            pg.draw_line((70, y + 4), (r.width - 70, y + 4), color=(0.8, 0.8, 0.8), width=0.4)
            pg.insert_link({"kind": pymupdf.LINK_GOTO, "page": p, "from": pymupdf.Rect(65, y - 13, r.width - 65, y + 5),
                            "to": pymupdf.Point(0, 0)})
            y += 24
    if bookmarks and marks:
        out.set_toc([[1, t, p + 1] for t, p in marks])
    return out


def thumb(page, w=130):
    z = w / max(page.rect.width, 1)
    pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
    img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format_RGB888).copy()
    return QPixmap.fromImage(img)


class PagePicker(QDialog):
    """Choix des pages d'un document en cochant ses vignettes."""

    def __init__(self, parent, doc, name, ptxt):
        super().__init__(parent)
        self.setWindowTitle(T("Choisir les pages") + " — " + name)
        self.resize(820, 600)
        self.n = len(doc)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(T("Cliquez sur les pages à prendre : elles sont cochées et encadrées. "
                               "Un nouveau clic les retire. Rien de coché = toutes les pages.")))
        self.lst = QListWidget()
        self.lst.setViewMode(QListView.IconMode)
        self.lst.setResizeMode(QListView.Adjust)
        self.lst.setMovement(QListView.Static)
        self.lst.setIconSize(QSize(130, 170))
        self.lst.setGridSize(QSize(150, 205))
        self.lst.setSpacing(4)
        self.lst.setSelectionMode(QAbstractItemView.MultiSelection)
        lay.addWidget(self.lst, 1)
        try:
            keep = set(parse_pages(ptxt, self.n))
        except ValueError:
            keep = set()
        if keep == set(range(self.n)):          # « toutes » : on part de zéro, chaque clic ajoute une page
            keep = set()
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            for i, page in enumerate(doc):
                px = thumb(page)
                ic = QIcon(px)
                ic.addPixmap(px, QIcon.Selected)     # pas de voile coloré sur la vignette choisie
                it = QListWidgetItem(ic, f"{T('Page')} {i + 1}")
                it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsUserCheckable)
                it.setCheckState(Qt.Checked if i in keep else Qt.Unchecked)
                self.lst.addItem(it)
                it.setSelected(i in keep)
        finally:
            QApplication.restoreOverrideCursor()
        self.lst.itemSelectionChanged.connect(self._sync)
        self.lst.itemChanged.connect(self._check)
        row = QHBoxLayout()
        for txt, fn in ((T("Toutes"), lambda: self._all(True)), (T("Aucune"), lambda: self._all(False))):
            b = QPushButton(txt); b.clicked.connect(fn); row.addWidget(b)
        self.count = QLabel()
        row.addWidget(self.count)
        row.addStretch(1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        row.addWidget(bb)
        lay.addLayout(row)
        self._busy = False
        self._sync()
        self.lst.setStyleSheet("QListWidget::item:selected { background: #fff3c4; color: #000; border: 2px solid #f9a825; }")

    def _sync(self):                        # sélection → coches
        if self._busy:
            return
        self._busy = True
        for i in range(self.lst.count()):
            it = self.lst.item(i)
            it.setCheckState(Qt.Checked if it.isSelected() else Qt.Unchecked)
        self._busy = False
        self.count.setText(T("{n} page(s) choisie(s)").format(n=len(self.pages())))

    def _check(self, it):                   # coche → sélection
        if self._busy:
            return
        self._busy = True
        it.setSelected(it.checkState() == Qt.Checked)
        self._busy = False
        self.count.setText(T("{n} page(s) choisie(s)").format(n=len(self.pages())))

    def _all(self, on):
        self._busy = True
        for i in range(self.lst.count()):
            self.lst.item(i).setSelected(on)
            self.lst.item(i).setCheckState(Qt.Checked if on else Qt.Unchecked)
        self._busy = False
        self._sync()

    def pages(self):
        return [i for i in range(self.lst.count()) if self.lst.item(i).checkState() == Qt.Checked]

    def text(self):
        return pages_text(self.pages(), self.n)


class AssembleDialog(QDialog):
    def __init__(self, mw, mode="simple"):
        super().__init__(mw)
        self.mw = mw
        self._cache = {}
        self.setWindowTitle(T("Assembler des PDF"))
        self.resize(820, 520)
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.rb_simple = QRadioButton(T("Un seul document (les pages choisies, mises bout à bout)"))
        self.rb_dossier = QRadioButton(T("Dossier technique (signets et page de sommaire)"))
        grp = QButtonGroup(self)
        grp.addButton(self.rb_simple); grp.addButton(self.rb_dossier)
        top.addWidget(self.rb_simple); top.addWidget(self.rb_dossier); top.addStretch(1)
        lay.addLayout(top)
        lay.addWidget(QLabel(T("Les documents ouverts sont déjà dans la liste. Mettez-les dans l'ordre voulu, puis "
                               "choisissez les pages de chacun (« Choisir les pages… » ou double-clic).")))
        self.tab = QTableWidget(0, 4)
        self.tab.setHorizontalHeaderLabels([T("Document"), T("Pages"), T("Nombre de pages"), T("Titre du signet")])
        h = self.tab.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch); h.setSectionResizeMode(3, QHeaderView.Stretch)
        h.setSectionResizeMode(1, QHeaderView.ResizeToContents); h.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.tab.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tab.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tab.cellDoubleClicked.connect(lambda r, c: c != 1 and c != 3 and self.pick_pages(r))
        lay.addWidget(self.tab, 1)
        row = QHBoxLayout()
        for txt, fn in (("🖼 " + T("Choisir les pages…"), lambda: self.pick_pages()),
                        ("➕ " + T("Documents ouverts"), self.add_open_docs),
                        ("➕ " + T("Ajouter des fichiers…"), self.add_files), ("⬆", lambda: self.move(-1)),
                        ("⬇", lambda: self.move(1)), ("✖ " + T("Retirer"), self.remove)):
            b = QPushButton(txt); b.clicked.connect(fn); row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        self.opts = QWidget()
        ol = QVBoxLayout(self.opts); ol.setContentsMargins(0, 0, 0, 0)
        self.cb_marks = QCheckBox(T("Un signet par fichier (sommaire cliquable dans les lecteurs PDF)")); self.cb_marks.setChecked(True)
        ol.addWidget(self.cb_marks)
        r2 = QHBoxLayout()
        self.cb_sum = QCheckBox(T("Page de sommaire au début :")); self.cb_sum.setChecked(True)
        self.title = QLineEdit(T("Dossier technique"))
        r2.addWidget(self.cb_sum); r2.addWidget(self.title, 1)
        ol.addLayout(r2)
        lay.addWidget(self.opts)
        r3 = QHBoxLayout(); r3.addStretch(1)
        self.go = QPushButton(); self.go.setDefault(True); self.go.clicked.connect(self.create)
        cl = QPushButton(T("Fermer")); cl.clicked.connect(self.reject)
        r3.addWidget(self.go); r3.addWidget(cl)
        lay.addLayout(r3)
        self.rb_simple.toggled.connect(self._mode)
        (self.rb_dossier if mode == "dossier" else self.rb_simple).setChecked(True)
        self._mode()
        self.add_open_docs()

    def _mode(self):
        dossier = self.rb_dossier.isChecked()
        self.opts.setVisible(dossier)
        self.tab.setColumnHidden(3, not dossier)
        self.go.setText("📄 " + (T("Créer le dossier technique") if dossier else T("Créer le document")))

    # ------------------------------------------------------------ lignes
    def _add_row(self, src, name, n, title):
        r = self.tab.rowCount(); self.tab.insertRow(r)
        it = QTableWidgetItem(("📑 " if src[0] == "tab" else "📄 ") + name)
        it.setData(SRC_ROLE, src); it.setToolTip(src[1] if src[0] == "file" else T("Document ouvert"))
        it.setFlags(it.flags() & ~Qt.ItemIsEditable)
        self.tab.setItem(r, 0, it)
        self.tab.setItem(r, 1, QTableWidgetItem(T("toutes")))
        nn = QTableWidgetItem(str(n)); nn.setFlags(nn.flags() & ~Qt.ItemIsEditable)
        self.tab.setItem(r, 2, nn)
        self.tab.setItem(r, 3, QTableWidgetItem(title))

    def _sources(self):
        return [self.tab.item(r, 0).data(SRC_ROLE) for r in range(self.tab.rowCount())]

    def add_open_docs(self):
        have = self._sources()
        for i, name, n, blank in getattr(self.mw, "open_documents", lambda: [])():
            if blank or ("tab", i) in have or not n:
                continue
            self._add_row(("tab", i), name, n, os.path.splitext(name)[0])

    def add_files(self):
        fs, _ = QFileDialog.getOpenFileNames(self, T("Ajouter des fichiers…"), self.mw.settings.value("lastdir", ""),
                                             "PDF / images (*.pdf *.png *.jpg *.jpeg *.bmp *.tif *.tiff)")
        for f in fs:
            try:
                n = len(open_any(f))
            except Exception as e:
                QMessageBox.warning(self, "PDF DUO", T("Impossible d'ouvrir ce fichier :") + f"\n{f}\n{e}")
                continue
            self._add_row(("file", f), os.path.basename(f), n, os.path.splitext(os.path.basename(f))[0])

    def _doc_of(self, src):
        if src[0] == "file":
            return open_any(src[1])
        # document ouvert : vignettes avec tout ce qui y est dessiné (schémas, textes, cartouche…)
        if src not in self._cache:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                self._cache[src] = open_any(self.mw.tab_pdf_bytes(src[1]))
            finally:
                QApplication.restoreOverrideCursor()
        return self._cache[src]

    def pick_pages(self, r=None):
        r = self.tab.currentRow() if r is None else r
        if r < 0:
            if self.tab.rowCount() == 1:
                r = 0
            else:
                QMessageBox.information(self, "PDF DUO", T("Choisissez d'abord une ligne de la liste."))
                return
        src = self.tab.item(r, 0).data(SRC_ROLE)
        try:
            doc = self._doc_of(src)
        except Exception as e:
            QMessageBox.warning(self, "PDF DUO", str(e))
            return
        name = self.tab.item(r, 0).text()[2:]
        dlg = PagePicker(self, doc, name, self.tab.item(r, 1).text())
        if dlg.exec():
            self.tab.item(r, 1).setText(dlg.text() if dlg.pages() else T("toutes"))

    def move(self, d):
        r = self.tab.currentRow()
        j = r + d
        if r < 0 or not (0 <= j < self.tab.rowCount()):
            return
        for c in range(4):
            a, b = self.tab.takeItem(r, c), self.tab.takeItem(j, c)
            self.tab.setItem(r, c, b); self.tab.setItem(j, c, a)
        self.tab.setCurrentCell(j, 0)

    def remove(self):
        r = self.tab.currentRow()
        if r >= 0:
            self.tab.removeRow(r)

    def entries(self):
        out = []
        for r in range(self.tab.rowCount()):
            src = self.tab.item(r, 0).data(SRC_ROLE)
            data = src[1] if src[0] == "file" else self.mw.tab_pdf_bytes(src[1])
            out.append((data, self.tab.item(r, 1).text(), self.tab.item(r, 3).text()))
        return out

    def create(self):
        if not self.tab.rowCount():
            return
        dossier = self.rb_dossier.isChecked()
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            ents = self.entries()
            doc = build(ents, dossier and self.cb_marks.isChecked(),
                        self.title.text().strip() if dossier and self.cb_sum.isChecked() else "")
        except ValueError:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "PDF DUO", T("Plage de pages incorrecte."))
            return
        except Exception as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "PDF DUO", str(e))
            return
        QApplication.restoreOverrideCursor()
        if not len(doc):
            QMessageBox.information(self, "PDF DUO", T("Aucune page choisie."))
            return
        name = (self.title.text().strip() or T("Dossier technique")) if dossier else T("Document assemblé")
        self.accept()
        # le résultat s'ouvre dans un nouvel onglet, à enregistrer ensuite (Fichier › Enregistrer)
        self.mw.set_document(pymupdf.open("pdf", doc.tobytes(garbage=3, deflate=True)), new_tab=True, title_hint=name)
        self.mw.saved_idx = -2
        self.mw.update_title()
        self.mw.statusBar().showMessage(T("Document créé ({n} pages) dans un nouvel onglet : pensez à l'enregistrer.").format(n=len(doc)), 10000)
