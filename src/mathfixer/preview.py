"""One review workflow for Word fragments and LaTeX source edits."""

from __future__ import annotations

import re
from functools import lru_cache

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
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
    return render_svg(_typeset(formula))


def render_svg(svg: bytes) -> QPixmap:
    renderer = QSvgRenderer(svg)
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
        toolbar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText(self.t("search_math"))
        toolbar.addWidget(self.search, 1)
        self.filter = QComboBox()
        for value in ("all_math", "automatic", "review", "ambiguous", "failed", "unselected"):
            self.filter.addItem(self.t(value), value)
        toolbar.addWidget(self.filter)
        for key, callback in (
            ("keep_source", self._keep),
            ("undo_edit", self._reset),
            ("similar", self._approve_same),
        ):
            button = QPushButton(self.t(key))
            button.setAutoDefault(False)
            button.clicked.connect(callback)
            toolbar.addWidget(button)
        layout.addLayout(toolbar)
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
                (
                    f"{c.part}:{c.paragraph_index + 1} · {c.start + 1}–{c.end}"
                    if item.path.suffix.lower() != ".tex"
                    else f"{c.part}:{c.paragraph_index + 1}",
                    self.t(c.review_level),
                    c.source,
                    value,
                ),
                1,
            ):
                cell = QTableWidgetItem("\u2066" + text + "\u2069" if col in (3, 4) else text)
                if col == 2:
                    cell.setForeground(
                        QColor(
                            {
                                "automatic": "#168974",
                                "review": "#c88a25",
                                "ambiguous": "#df5757",
                            }.get(c.review_level, "#888888")
                        )
                    )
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
        edits = QHBoxLayout()
        edits.addWidget(self.editor)
        bulk = QPushButton(self.t("bulk_edit"))
        bulk.setAutoDefault(False)
        bulk.clicked.connect(self.apply_similar)
        edits.addWidget(bulk)
        layout.addLayout(edits)
        self.original = QLabel()
        self.image = QLabel()
        previews = QHBoxLayout()
        for key, label in (("original", self.original), ("suggested", self.image)):
            column = QVBoxLayout()
            column.addWidget(QLabel(self.t(key)))
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setStyleSheet(
                "background: white; color:#263950; border-radius: 6px; padding: 5px"
            )
            label.setMinimumHeight(92)
            label.setWordWrap(True)
            label.setTextFormat(Qt.TextFormat.PlainText)
            column.addWidget(label)
            previews.addLayout(column, 1)
        layout.addLayout(previews)
        self.search.textChanged.connect(self._filter)
        self.filter.currentIndexChanged.connect(self._filter)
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
            for widget in (self.table, self.context, self.editor, self.original, self.image):
                widget.hide()

    def _filter(self, *_):
        query = self.search.text().casefold().strip()
        choice = self.filter.currentData()
        visible = []
        for i, c in enumerate(self.item.candidates):
            location = f"{c.part}:{c.paragraph_index + 1}"
            show = query in " ".join(
                (c.source, c.context, self.values[i], location, c.representation)
            ).casefold() and (
                choice == "all_math"
                or choice == c.review_level
                or choice == c.status
                or (
                    choice == "unselected"
                    and self.table.item(i, 0).checkState() == Qt.CheckState.Unchecked
                )
            )
            self.table.setRowHidden(i, not show)
            if show:
                visible.append(i)
        if self.table.currentRow() not in visible:
            self.table.setCurrentCell(visible[0] if visible else -1, 3 if visible else -1)
        self.editor.setEnabled(bool(visible))
        if not visible:
            self.timer.stop()
            self.context.clear()
            self.editor.blockSignals(True)
            self.editor.clear()
            self.editor.blockSignals(False)
            self.image.clear()
            self.original.clear()

    def _keep(self):
        i = self.table.currentRow()
        if i >= 0:
            self.table.item(i, 0).setCheckState(Qt.CheckState.Unchecked)
            self._reset()

    def _reset(self):
        i = self.table.currentRow()
        if i >= 0:
            self.editor.setPlainText(self.item.candidates[i].normalized)

    def apply_similar(self):
        row = self.table.currentRow()
        if row < 0:
            return
        current = self.item.candidates[row]
        value = self.values[row]
        rows = [
            i
            for i, c in enumerate(self.item.candidates)
            if not self.table.isRowHidden(i)
            and c.normalized == current.normalized
            and c.normalized
            and c.review_level == current.review_level
            and c.review_level != "ambiguous"
            and c.status != "failed"
            and (i == row or self.values[i] == c.normalized)
        ]
        if row not in rows or len(rows) < 2 or not value or value == current.normalized:
            QMessageBox.information(self, "MathFixer", self.t("bulk_none"))
            return
        if (
            QMessageBox.question(self, "MathFixer", self.t("bulk_query", count=len(rows)))
            != QMessageBox.StandardButton.Yes
        ):
            return
        for i in rows:
            self.values[i] = value
            cell = self.table.item(i, 4)
            cell.setText("\u2066" + value + "\u2069")
            cell.setToolTip(value)
            self.table.item(i, 0).setCheckState(Qt.CheckState.Checked)
        self._filter()

    def _approve_same(self):
        row = self.table.currentRow()
        if row < 0:
            return
        selected = self.item.candidates[row]
        for i, c in enumerate(self.item.candidates):
            if (
                not self.table.isRowHidden(i)
                and c.source == selected.source
                and self.values[i] == self.values[row]
                and c.review_level == selected.review_level
                and c.review_level != "ambiguous"
                and c.status != "failed"
            ):
                self.table.item(i, 0).setCheckState(Qt.CheckState.Checked)

    def _select(self, row, *_):
        if row < 0:
            return
        c = self.item.candidates[row]
        description = " · ".join(
            filter(None, [self.t(c.status), c.representation, *c.repairs, c.detail])
        )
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
        self.save.setEnabled(
            all(
                v or self.table.item(i, 0).checkState() == Qt.CheckState.Unchecked
                for i, v in enumerate(self.values)
            )
        )
        self.timer.start(200)

    def _render(self):
        row = self.table.currentRow()
        if row < 0:
            return
        source = self.item.candidates[row].source
        before = source.removeprefix("**").removesuffix("**")
        for a, b in (("$$", "$$"), ("$", "$"), (r"\(", r"\)"), (r"\[", r"\]")):
            if before.startswith(a) and before.endswith(b):
                before = before[len(a) : -len(b)]
                break
        for widget, value in (
            (self.original, before),
            (self.image, self.editor.toPlainText().strip()),
        ):
            try:
                pix = render_formula(value)
                if pix.width() > self.width() // 2 - 55:
                    pix = pix.scaledToWidth(
                        max(80, self.width() // 2 - 55), Qt.TransformationMode.SmoothTransformation
                    )
                widget.setPixmap(pix)
            except Exception:
                widget.setText(value[:110] or self.t("no_preview"))

    def accept(self):
        selected, overrides = set(), {}
        for row, c in enumerate(self.item.candidates):
            if self.table.item(row, 0).checkState() == Qt.CheckState.Checked:
                if not self.values[row]:
                    return
                selected.add(c.candidate_id)
            value = self.values[row]
            if value and value != c.normalized:
                overrides[c.candidate_id] = value
        self.item.enabled_ids = selected
        self.item.overrides = overrides
        super().accept()


LatexPreviewDialog = PreviewDialog
