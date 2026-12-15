"""One local formula, from editable text to the MathML pasted by Word."""

from __future__ import annotations

import contextlib
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

from PySide6.QtCore import QMimeData, QSize, Qt, QThreadPool, QTimer
from PySide6.QtGui import QImageReader, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressDialog,
    QSizePolicy,
    QVBoxLayout,
)

from . import ocr_pack
from .formula_input import WORD_FORMATS as WORD_FORMATS
from .formula_input import FormulaEdit, clean_export, image_source, kind, math_clipboard
from .formula_ocr import MAX_PIXELS
from .i18n import tr
from .math_syntax import pasted_markup
from .preview import render_svg
from .repair import repair_formula
from .style_picker import choose_style
from .ui_parts import button, label
from .word_transfer import transfer, unicode_math
from .workers import TaskWorker

LIMIT = 2048
MATHML = "http://www.w3.org/1998/Math/MathML"


def fix_single(source: str) -> str:
    """Apply the document repairs to exactly one expression without scanning prose."""
    value = source.strip()
    if not value or len(value) > 16384:
        raise ValueError("Too long")
    value = clean_export(value)
    if len(value) > LIMIT and kind(value) != "MathML":
        raise ValueError("Paste one short expression")
    fence = chr(96)
    if value.startswith(fence * 3) and value.endswith(fence * 3):
        value = re.sub(r"^(?:tex|latex|math)\s*\n", "", value[3:-3].strip(), flags=re.I)
    elif value.startswith(fence) and value.endswith(fence):
        value = value[1:-1].strip()
    if value.startswith("**") and value.endswith("**"):
        value = value[2:-2].strip()
    if value.startswith("<"):
        mark = pasted_markup(value)
        if not mark:
            raise ValueError("Unsupported math markup")
        value = clean_export(mark[0])
        if len(value) > LIMIT:
            raise ValueError("Too long")
    # One damaged opener/closer is fine, but never silently join separate equations.
    inside = value.lstrip("$").rstrip("$")
    if re.search(r"(?<!\\)\$", inside) or re.search(r"\\[)\]]\s*.*?\\[(\[]", value, re.S):
        raise ValueError("Multiple expressions")
    if value.startswith("\\\\") and re.match(r"\\\\[a-zA-Z]", value) and r"\begin" not in value:
        value = value[1:]
    value = re.sub(r"^(?:\$+)?(frac|dfrac|tfrac)(\d)(\d)(?:\$+)?$", r"\\\1{\2}{\3}", value)
    value = re.sub(r"^(\d+)\s*/\s*(\d+)$", r"\\frac{\1}{\2}", value)
    if "\n" in value and not re.search(r"\\begin\{", value):
        lines = [
            line.strip()
            for line in value.splitlines()
            if line.strip() not in ("$$", r"\[", r"\]", "")
        ]
        if sum("=" in line for line in lines) > 1:
            raise ValueError("Multiple expressions")
    fixed, _ = repair_formula(value, plain_math=True)
    if not fixed:
        raise ValueError("Empty expression")
    return fixed


def word_mathml(tex: str) -> str:
    from latex2mathml.converter import convert

    if not tex.strip() or len(tex) > LIMIT or re.search(r"(?<!\\)\$", tex):
        raise ValueError("Expected unwrapped LaTeX")
    # Aligned rows need table markup instead of literal '&' in MathML.
    aligned = re.fullmatch(r"\\begin\{(aligned|align\*?)\}(.*)\\end\{\1\}", tex, re.S)
    if aligned:
        rows = aligned[2].split(r"\\")
        cols = max(len(r.split("&")) for r in rows)
        tex = r"\begin{array}{" + ("rl" * cols)[:cols] + "}" + aligned[2] + r"\end{array}"
    xml = convert(tex)
    root = ET.fromstring(xml)
    if root.tag != "{" + MATHML + "}math" or not "".join(root.itertext()).strip():
        raise ValueError("Empty result")
    arity = {
        "mfrac": 2,
        "mroot": 2,
        "msup": 2,
        "msub": 2,
        "msubsup": 3,
        "mover": 2,
        "munder": 2,
        "munderover": 3,
    }
    for node in root.iter():
        tag = node.tag.rsplit("}", 1)[-1]
        if tag == "merror" or (tag == "mi" and re.search(r"\\[A-Za-z]+", node.text or "")):
            raise ValueError("Unsupported command")
        if tag in arity and len(node) != arity[tag]:
            raise ValueError("Incomplete expression")
        if tag in ("mfrac", "mroot", "msqrt") and any(
            not "".join(c.itertext()).strip() for c in node
        ):
            raise ValueError("Missing argument")
    return xml


def word_mime(xml: str, fallback: str = "") -> QMimeData:
    data = QMimeData()
    raw = (xml + "\0").encode("utf-16-le")
    for name in WORD_FORMATS:
        data.setData(f'application/x-qt-windows-mime;value="{name}"', raw)
    data.setData("application/mathml+xml", xml.encode("utf-8"))
    try:
        data.setText(unicode_math(xml))
    except ValueError:
        if not fallback:
            raise
        data.setText(fallback)
    return data


def math_preview(xml):
    import ziamath

    ziamath.config.svg2 = False
    return render_svg(ziamath.Math(xml, size=34).svg().encode("utf-8"))


class FormulaPicture(QLabel):
    """Fit the entire source or preview even when its neighbor appears or hides."""

    def __init__(self):
        super().__init__()
        self._source = None
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setWordWrap(True)
        self.setMinimumHeight(86)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.setStyleSheet(
            "background:white;color:#435778;border:1px solid #DCE4F3;border-radius:12px;padding:8px;"
        )

    def setText(self, text):
        self._source = None
        super().setText(text)

    def setPixmap(self, pix):
        self._source = pix
        self._fit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()

    def _fit(self):
        pix = self._source
        if pix is None or pix.isNull():
            return
        target = self.contentsRect().size() - QSize(4, 4)
        if target.isEmpty():
            return
        if pix.size().boundedTo(target) != pix.size():
            pix = pix.scaled(
                target,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        super().setPixmap(pix)


class QuickFormulaDialog(QDialog):
    def __init__(self, language, parent=None):
        super().__init__(parent)
        self.t = lambda key: tr(language, key)
        self.setLayoutDirection(
            Qt.LayoutDirection.RightToLeft if language == "fa" else Qt.LayoutDirection.LeftToRight
        )
        self.setWindowTitle(self.t("quick_math"))
        self.resize(
            QSize(800, 660).boundedTo(self.screen().availableGeometry().size() - QSize(30, 60))
        )
        self.equation_style = getattr(parent, "equation_style", None)
        self.history = getattr(parent, "formula_history", [])
        self.photo_tex = None
        self.xml = ""
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.refresh)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(23, 16, 23, 17)
        layout.setSpacing(8)
        header = QHBoxLayout()
        header.addWidget(label(self.t("quick_title"), "title"))
        header.addStretch()
        self.recent = QComboBox()
        self.recent.setAccessibleName(self.t("history"))
        self.recent.setFixedWidth(189)
        self.recent.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.recent.setMinimumContentsLength(12)
        self.recent.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.recent.activated.connect(self.recall)
        self.forget_button = button("", self.forget, "", "trash")
        self.forget_button.setToolTip(self.t("clear_history"))
        self.forget_button.setAccessibleName(self.t("clear_history"))
        self.forget_button.setFixedWidth(40)
        header.addWidget(self.recent)
        header.addWidget(self.forget_button)
        self.fill_history()
        layout.addLayout(header)
        help_text = label(self.t("quick_sub"), "subtitle")
        help_text.setWordWrap(True)
        layout.addWidget(help_text)

        def heading(key):
            row = QHBoxLayout()
            row.setSpacing(6)
            row.addWidget(label(self.t(key), "section"))
            row.addStretch()
            layout.addLayout(row)
            return row

        def editor(key):
            edit = FormulaEdit() if key == "quick_input" else QPlainTextEdit()
            edit.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
            edit.setAccessibleName(self.t(key))
            edit.setStyleSheet(
                'QPlainTextEdit {font: 16px "Consolas", "DejaVu Sans Mono"; padding: 9px;}'
            )
            edit.setMinimumHeight(57)
            edit.setTabChangesFocus(True)
            layout.addWidget(edit, 1)
            return edit

        top = heading("input_step")
        self.detected = label("", "subtitle")
        top.addWidget(self.detected)
        top.addWidget(button(self.t("quick_example"), self.example, "text"))
        top.addWidget(button(self.t("quick_clear"), self.clear, "text"))
        top.addWidget(button(self.t("photo"), self.browse_image, "", "image"))
        top.addWidget(button(self.t("quick_paste"), self.paste, "", "paste"))
        self.source = editor("quick_input")
        self.source.image.connect(self.read_image)
        self.source.setToolTip(self.t("photo_hint"))
        self.source.setPlaceholderText(r"frac{a+b}{c}    ·    x² + y² = z²    ·    \sqrt{x+1}")
        second = heading("edit_step")
        second.addWidget(button(self.t("quick_reset"), self.repair, "text"))
        self.output = editor("quick_fixed")
        self.output.setPlaceholderText(self.t("quick_edit"))
        third = heading("result_step")
        self.style_button = button(self.t("equation_style"), self.appearance, "text", "settings")
        third.addWidget(self.style_button)
        pictures = QHBoxLayout()
        self.original = FormulaPicture()
        self.preview = FormulaPicture()
        self.original.setAccessibleName(self.t("original"))
        self.preview.setAccessibleName(self.t("result_step"))
        self.original.setToolTip(self.t("original"))
        self.preview.setToolTip(self.t("result_step"))
        pictures.addWidget(self.original, 1)
        pictures.addWidget(self.preview, 1)
        self.original.hide()
        layout.addLayout(pictures, 2)
        self.status = label("", "subtitle")
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(28)
        layout.addWidget(self.status)
        self.job = None
        bottom = QHBoxLayout()
        bottom.addWidget(button(self.t("quick_close"), self.reject, "text"))
        bottom.addStretch()
        self.formats = button(self.t("more_copy"), None, "menu")
        menu = QMenu(self.formats)
        self.latex = menu.addAction(self.t("quick_latex"), self.copy_latex)
        self.linear = menu.addAction(self.t("copy_linear"), self.copy_linear)
        self.native = menu.addAction(self.t("copy_native"), lambda: self.native_transfer(False))
        self.native.setVisible(sys.platform == "win32")
        self.formats.setMenu(menu)
        bottom.addWidget(self.formats)
        self.insert = button(self.t("insert_native"), lambda: self.native_transfer(True))
        self.insert.setVisible(sys.platform == "win32")
        self.insert.setToolTip(self.t("quick_os"))
        bottom.addWidget(self.insert)
        self.word = button(self.t("quick_copy"), self.copy_word, "primary", "copy")
        self.word.setToolTip("Ctrl+Enter")
        self.word.setMinimumWidth(140)
        bottom.addWidget(self.word)
        layout.addLayout(bottom)
        self.shortcut = QShortcut(QKeySequence("Ctrl+Return"), self)
        self.shortcut.activated.connect(self.copy_word)
        self.source.textChanged.connect(self.repair)
        self.output.textChanged.connect(self.edited)
        self.repair()
        self.source.setFocus()

    def reject(self):
        if self.job is None:
            super().reject()

    def appearance(self):
        if choose_style(self):
            self.edited()

    def fill_history(self):
        self.recent.setVisible(bool(self.history))
        self.forget_button.setVisible(bool(self.history))
        self.recent.clear()
        self.recent.addItem(self.t("history"))
        for tex in self.history:
            self.recent.addItem(tex[:75], tex)

    def recall(self, index):
        if index:
            self.source.setPlainText(self.recent.itemData(index))
            self.recent.setCurrentIndex(0)

    def remember(self):
        tex = self.output.toPlainText().strip()
        if tex and len(tex) <= LIMIT:
            self.history[:] = [tex] + [x for x in self.history if x != tex][:14]
            self.fill_history()

    def forget(self):
        self.history.clear()
        self.fill_history()

    def browse_image(self):
        name, _ = QFileDialog.getOpenFileName(
            self, self.t("photo"), "", "Images (*.png *.jpg *.jpeg *.bmp *.webp)"
        )
        if name:
            self.read_image(Path(name))

    def read_image(self, photo):
        if self.job is not None:
            return
        self.timer.stop()
        info = ocr_pack.manifest()
        if info and not ocr_pack.reader(info).is_file():
            box = QMessageBox(self)
            box.setWindowTitle(self.t("ocr_title"))
            box.setText(self.t("ocr_offer").format(size=round(info["size"] / 1e6)))
            download = box.addButton(self.t("ocr_get"), QMessageBox.ButtonRole.AcceptRole)
            local = box.addButton(self.t("ocr_local"), QMessageBox.ButtonRole.ActionRole)
            box.addButton(self.t("cancel"), QMessageBox.ButtonRole.RejectRole)
            box.exec()
            source = None
            chosen = box.clickedButton()
            box.deleteLater()
            if chosen is local:
                source, _ = QFileDialog.getOpenFileName(
                    self, self.t("ocr_local"), "", "ZIP (*.zip)"
                )
                if not source:
                    return
            elif chosen is not download:
                return
            self.pending_photo = photo
            self.setup_progress = QProgressDialog(
                self.t("ocr_installing"), self.t("cancel"), 0, 100, self
            )
            self.setup_progress.setWindowModality(Qt.WindowModality.WindowModal)
            self.setup_progress.setWindowTitle(self.t("ocr_title"))
            self.setup_progress.setAutoClose(False)
            self.setup_progress.setAutoReset(False)
            self.job = TaskWorker(ocr_pack.install, info, source)
            self.setup_progress.canceled.connect(self.job.cancel.set)
            self.job.signals.progress.connect(self.install_progress)
            self.job.signals.completed.connect(self.install_done)
            self.job.signals.failed.connect(self.install_failed)
            self.job.signals.cancelled.connect(self.install_cancelled)
            self.setup_progress.show()
            QThreadPool.globalInstance().start(self.job)
            return
        self.pending_photo = photo
        self.run_ocr()

    def install_progress(self, value, _detail):
        if not self.setup_progress.wasCanceled():
            self.setup_progress.setValue(value)

    def finish_setup(self):
        self.setup_progress.hide()
        self.setup_progress.deleteLater()
        self.job = None

    def install_done(self, _target):
        if self.job.cancel.is_set():
            self.install_cancelled()
            return
        self.finish_setup()
        self.run_ocr()

    def install_failed(self, _detail):
        if self.job.cancel.is_set():
            self.install_cancelled()
            return
        self.finish_setup()
        self.pending_photo = None
        self.status.setText(self.t("ocr_install_error"))

    def install_cancelled(self):
        self.finish_setup()
        self.pending_photo = None
        self.status.setText(self.t("ocr_aborted"))

    def run_ocr(self):
        self.status.setText(self.t("read_photo"))
        self.setEnabled(False)
        self.job = TaskWorker(ocr_pack.read_photo, self.pending_photo)
        self.job.signals.completed.connect(self.recognized)
        self.job.signals.failed.connect(self.ocr_failed)
        QThreadPool.globalInstance().start(self.job)

    def recognized(self, tex):
        self.job = None
        self.setEnabled(True)
        photo = self.pending_photo
        self.pending_photo = None
        pix = QPixmap()
        if isinstance(photo, Path):
            reader = QImageReader(str(photo))
            size = reader.size()
            if size.isValid() and size.width() * size.height() <= MAX_PIXELS:
                reader.setAutoTransform(True)
                pix = QPixmap.fromImage(reader.read())
        else:
            pix.loadFromData(photo)
        self.photo_tex = tex
        self.source.setPlainText(tex)
        self.original.setPixmap(pix)
        self.original.setVisible(not pix.isNull())
        self.repair()

    def ocr_failed(self, _details):
        self.pending_photo = None
        self.job = None
        self.setEnabled(True)
        self.status.setText(self.t("photo_error"))

    def paste(self):
        mime = QApplication.clipboard().mimeData()
        if mime is not None:
            if xml := math_clipboard(mime):
                self.source.setPlainText(xml)
                return
            photo = image_source(mime)
            if photo is not None:
                self.read_image(photo)
                return
            if mime.text().strip():
                self.source.setPlainText(mime.text())
                return
        self.status.setText(self.t("quick_empty_clip"))

    def clear(self):
        self.source.clear()
        self.repair()
        self.source.setFocus()

    def example(self):
        self.source.setPlainText(r"frac{-b\pm\sqrt{b²-4ac}}{2a}")

    def repair(self):
        raw = self.source.toPlainText().strip()
        if self.photo_tex != raw:
            self.photo_tex = None
            self.original.hide()
            self.original.setText("")
        self.detected.setText("OCR → LaTeX" if self.photo_tex else kind(raw))
        try:
            fixed = fix_single(raw) if raw else ""
        except (ValueError, RecursionError):
            fixed = ""
        self.output.blockSignals(True)
        self.output.setPlainText(fixed)
        self.output.blockSignals(False)
        self.edited()
        if raw and not fixed:
            self.status.setText(self.t("quick_too_long" if len(raw) > LIMIT else "quick_one"))

    def edited(self):
        self.timer.stop()
        self.xml = ""
        self.set_ready(False)
        ready = bool(self.output.toPlainText().strip())
        self.latex.setEnabled(ready)
        self.formats.setEnabled(ready)
        self.preview.setText(self.t("quick_wait" if ready else "quick_hint"))
        self.status.clear()
        if ready:
            self.timer.start(180)

    def refresh(self):
        self.timer.stop()
        self.xml = ""
        self.set_ready(False)
        try:
            xml = word_mathml(self.output.toPlainText().strip())
            if self.equation_style:
                xml = self.equation_style.mathml(xml)
            pix = math_preview(xml)
        except Exception:
            self.preview.setText(self.t("no_preview"))
            self.status.setText(self.t("quick_invalid"))
            return
        self.xml = xml
        self.preview.setPixmap(pix)
        self.status.setText(self.t("photo_verify" if self.photo_tex else "quick_check"))
        self.set_ready(True)

    def set_ready(self, ready):
        self.word.setEnabled(ready)
        self.native.setEnabled(ready and sys.platform == "win32")
        self.insert.setEnabled(self.native.isEnabled())
        self.linear.setEnabled(False)
        if ready:
            with contextlib.suppress(ValueError):
                self.linear.setEnabled(bool(unicode_math(self.xml)))

    def copy_linear(self):
        if self.xml and self.linear.isEnabled():
            QApplication.clipboard().setText(unicode_math(self.xml))
            self.remember()
            self.status.setText(self.t("linear_done"))

    def native_transfer(self, insert):
        if self.xml and self.job is None:
            self.status.setText(self.t("native_wait"))
            self.setEnabled(False)
            self.job = TaskWorker(
                transfer, self.output.toPlainText().strip(), insert, self.equation_style
            )
            self.job.signals.completed.connect(self.transferred)
            self.job.signals.failed.connect(self.transfer_error)
            QThreadPool.globalInstance().start(self.job)

    def transferred(self, insert):
        self.job = None
        self.setEnabled(True)
        self.remember()
        self.status.setText(self.t("native_inserted" if insert else "native_copied"))

    def transfer_error(self, details):
        self.job = None
        self.setEnabled(True)
        self.status.setText(self.t("native_error"))

    def copy_word(self):
        if self.timer.isActive():
            self.refresh()
        if not self.xml:
            return
        QApplication.clipboard().setMimeData(word_mime(self.xml, self.output.toPlainText().strip()))
        self.remember()
        self.status.setText(self.t("quick_done"))

    def copy_latex(self):
        tex = self.output.toPlainText().strip()
        if tex:
            QApplication.clipboard().setText(tex)
            self.remember()
            self.status.setText(self.t("quick_latex_done"))
