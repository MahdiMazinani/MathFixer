"""One review workflow for Word fragments and LaTeX source edits."""

from __future__ import annotations

import re
from functools import lru_cache

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QLabel,
    QPlainTextEdit,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from .i18n import tr
from .queue_manager import QueueItem


@lru_cache(maxsize=64)
def _typeset(formula: str) -> bytes:
    import ziamath

    if not formula or len(formula) > 2048:
        raise ValueError("Formula is empty or too long for the preview.")
    ziamath.config.svg2 = False  # Qt SVG supports path-based SVG 1.1.
    return ziamath.Latex(formula, size=34).svg().encode("utf-8")


def render_formula(formula: str) -> QPixmap:
    renderer = QSvgRenderer(_typeset(formula))
    size = renderer.defaultSize()
    if not renderer.isValid() or size.isEmpty():
        raise ValueError("Invalid SVG preview")
    if size.width() > 900 or size.height() > 140:
        size.scale(900, 140, Qt.AspectRatioMode.KeepAspectRatio)
    pixmap = QPixmap(size)
    pixmap.fill(Qt.GlobalColor.white)
    painter = QPainter(pixmap)
    try:
        renderer.render(painter)
    finally:
        painter.end()
    return pixmap


class PreviewDialog(QDialog):
    def __init__(self, item: QueueItem, language: str, parent=None):
        super().__init__(parent)
        self.item = item
        self.t = lambda key, **values: tr(language, key, **values)
        self.setLayoutDirection(
            Qt.LayoutDirection.RightToLeft if language == "fa" else Qt.LayoutDirection.LeftToRight
        )
        self.setWindowTitle(self.t("review_title", name=item.path.name))
        self.resize(1060, 750)
        layout = QVBoxLayout(self)
        hint = QLabel(self.t("review_hint"))
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.table = QTableWidget(len(item.candidates), 5)
        self.table.setHorizontalHeaderLabels(
            [self.t(k) for k in ("use", "location", "decision", "detected_source", "after")]
        )
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().hide()
        for col in range(5):
            self.table.horizontalHeader().setSectionResizeMode(
                col,
                QHeaderView.ResizeMode.Stretch
                if col > 2
                else QHeaderView.ResizeMode.ResizeToContents,
            )
        choices = item.selected
        self.values = []
        for row, c in enumerate(item.candidates):
            use = QTableWidgetItem()
            use.setFlags(
                Qt.ItemFlag.ItemIsEnabled
                | Qt.ItemFlag.ItemIsUserCheckable
                | Qt.ItemFlag.ItemIsSelectable
            )
            use.setCheckState(
                Qt.CheckState.Checked if c.candidate_id in choices else Qt.CheckState.Unchecked
            )
            self.table.setItem(row, 0, use)
            value = item.overrides.get(c.candidate_id, c.normalized)
            self.values.append(value)
            for col, text in enumerate(
                (f"{c.part}:{c.paragraph_index + 1}", self.t(c.review_level), c.source, value), 1
            ):
                cell = QTableWidgetItem("\u2066" + text + "\u2069" if col in (3, 4) else text)
                cell.setToolTip(text)
                self.table.setItem(row, col, cell)
        layout.addWidget(self.table, 2)
        self.context = QPlainTextEdit()
        self.context.setReadOnly(True)
        self.context.setMaximumHeight(80)
        layout.addWidget(self.context)
        self.editor = QPlainTextEdit()
        self.editor.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.editor.setMaximumHeight(80)
        self.editor.setPlaceholderText(self.t("normalized"))
        layout.addWidget(self.editor)
        self.image = QLabel()
        self.image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image.setStyleSheet(
            "background: white; color:#263950; border-radius: 6px; padding: 5px"
        )
        self.image.setMinimumHeight(90)
        layout.addWidget(self.image)
        layout.addWidget(QLabel(self.t("preview_note")))
        details = [
            f"{f.file or item.path.name}:{f.line or '-'}   {f.severity} / {f.code}   {f.message}   {f.suggestion}"
            for f in item.findings
        ]
        details.extend(item.warnings)
        if item.error and item.error not in details:
            details.insert(0, item.error)
        if details:
            findings = QPlainTextEdit("\n".join(details))
            findings.setReadOnly(True)
            layout.addWidget(findings, 1)
        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        self.save = self.buttons.button(QDialogButtonBox.StandardButton.Save)
        self.save.setText(self.t("save"))
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(self.t("cancel"))
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._render)
        self.table.currentCellChanged.connect(self._select)
        self.editor.textChanged.connect(self._edit)
        if item.candidates:
            self.table.setCurrentCell(0, 3)
        else:
            for widget in (self.table, self.context, self.editor, self.image):
                widget.hide()

    def _select(self, row, *_):
        if row < 0:
            return
        c = self.item.candidates[row]
        description = " · ".join(filter(None, [self.t(c.status), *c.repairs, c.detail]))
        context = re.sub(
            r"\$\$.*?\$\$|\$[^$\n]+\$|\\\(.*?\\\)|\\\[.*?\\\]",
            lambda m: "\u2066" + m[0] + "\u2069",
            c.context or c.source,
            flags=re.S,
        )
        self.context.setPlainText(f"{context}\n{description}")
        self.editor.blockSignals(True)
        self.editor.setPlainText(self.values[row])
        self.editor.blockSignals(False)
        self.timer.start(10)

    def _edit(self):
        row = self.table.currentRow()
        if row < 0:
            return
        text = self.editor.toPlainText().strip()
        self.values[row] = text
        self.table.item(row, 4).setText("\u2066" + text + "\u2069")
        self.save.setEnabled(all(self.values))
        self.timer.start(200)

    def _render(self):
        try:
            self.image.setPixmap(render_formula(self.editor.toPlainText().strip()))
        except Exception:
            self.image.setText(self.t("no_preview"))

    def accept(self):
        selected, overrides = set(), {}
        for row, c in enumerate(self.item.candidates):
            if self.table.item(row, 0).checkState() == Qt.CheckState.Checked:
                selected.add(c.candidate_id)
            value = self.values[row]
            if value and (value != c.normalized or c.candidate_id in self.item.overrides):
                overrides[c.candidate_id] = value
        self.item.enabled_ids = selected
        self.item.overrides = overrides
        super().accept()


LatexPreviewDialog = PreviewDialog
