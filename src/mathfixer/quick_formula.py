"""One local formula, from editable text to a native Word equation."""

from __future__ import annotations

import contextlib
import re
import sys

from PySide6.QtCore import QSize, Qt, QThreadPool, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPlainTextEdit,
    QSizePolicy,
    QVBoxLayout,
)

from .formula_check import LIMIT, word_mathml
from .formula_input import FormulaEdit, clean_export, kind, math_clipboard
from .i18n import tr
from .math_syntax import pasted_markup
from .preview import render_svg
from .repair import repair_formula
from .style_picker import choose_style
from .ui_parts import button, label
from .word_transfer import transfer, unicode_math
from .workers import TaskWorker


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
        self.t = lambda key, **values: tr(language, key, **values)
        self.setLayoutDirection(
            Qt.LayoutDirection.RightToLeft if language == "fa" else Qt.LayoutDirection.LeftToRight
        )
        self.setWindowTitle(self.t("quick_math"))
        self.resize(
            QSize(800, 660).boundedTo(self.screen().availableGeometry().size() - QSize(30, 60))
        )
        self.equation_style = getattr(parent, "equation_style", None)
        self.history = getattr(parent, "formula_history", [])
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

        top.addWidget(button(self.t("quick_paste"), self.paste, "", "paste"))
        self.source = editor("quick_input")
        self.source.setPlaceholderText(r"frac{a+b}{c}    ·    x² + y² = z²    ·    \sqrt{x+1}")
        second = heading("edit_step")
        second.addWidget(button(self.t("quick_reset"), self.repair, "text"))
        self.output = editor("quick_fixed")
        self.output.setPlaceholderText(self.t("quick_edit"))
        third = heading("result_step")
        self.style_button = button(self.t("equation_style"), self.appearance, "text", "settings")
        third.addWidget(self.style_button)
        self.preview = FormulaPicture()
        self.preview.setAccessibleName(self.t("result_step"))
        layout.addWidget(self.preview, 2)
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
        self.formats.setMenu(menu)
        bottom.addWidget(self.formats)
        self.insert = button(self.t("insert_native"), lambda: self.native_transfer(True))
        self.insert.setVisible(sys.platform == "win32")
        self.insert.setToolTip(self.t("quick_os"))
        bottom.addWidget(self.insert)
        self.word = button(self.t("copy_native"), self.copy_word, "primary", "copy")
        self.word.setVisible(sys.platform == "win32")
        self.word.setToolTip(self.t("quick_os") + " · Ctrl+Enter")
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

    def paste(self):
        mime = QApplication.clipboard().mimeData()
        if mime is not None:
            if xml := math_clipboard(mime):
                self.source.setPlainText(xml)
                return
            if not mime.hasUrls() and mime.text().strip():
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
        self.detected.setText(kind(raw))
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
        self.status.setText(self.t("quick_check"))
        self.set_ready(True)

    def set_ready(self, ready):
        self.word.setEnabled(ready and sys.platform == "win32")
        self.insert.setEnabled(self.word.isEnabled())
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
        if self.word.isEnabled():
            self.native_transfer(False)

    def copy_latex(self):
        tex = self.output.toPlainText().strip()
        if tex:
            QApplication.clipboard().setText(tex)
            self.remember()
            self.status.setText(self.t("quick_latex_done"))
