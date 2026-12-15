from __future__ import annotations

import sys
import time
from pathlib import Path

from PySide6.QtCore import Qt, QThreadPool, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QDragEnterEvent, QDropEvent, QFont, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import __version__
from .conversion_service import (
    compare_pdf_task,
    convert_latex_project_task,
    convert_latex_task,
    convert_word_task,
    scan_any_document,
)
from .core.output_naming import (
    plan_output,
    plan_project,
)
from .i18n import tr
from .models import DetectionMode
from .pandoc_backend import PandocBackend, PandocNotFoundError
from .preview import PreviewDialog
from .queue_manager import QueueItem, queue_totals
from .settings import SettingsMixin
from .workers import TaskWorker


class DropZone(QFrame):
    files_dropped = Signal(list)

    def __init__(self, translate):
        super().__init__()
        self.setObjectName("dropzone")
        self.setProperty("drag", False)
        self.setAcceptDrops(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        icon = QLabel("∑")
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet("font-size: 32pt; color: #14b8a6; font-family: Cambria Math;")
        title = QLabel(translate("drop_title"))
        title.setObjectName("section")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint = QLabel(translate("drop_hint"))
        hint.setObjectName("subtitle")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setWordWrap(True)
        layout.addWidget(icon)
        layout.addWidget(title)
        layout.addWidget(hint)

    def _toggle(self, active: bool) -> None:
        self.setProperty("drag", active)
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self._toggle(True)

    def dragLeaveEvent(self, event) -> None:
        self._toggle(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        self._toggle(False)
        self.files_dropped.emit(
            [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
        )
        event.acceptProposedAction()


class MainWindow(SettingsMixin, QMainWindow):
    def __init__(self):
        super().__init__()
        from .gui import QSettings

        self.updater = None
        self.formula_history = []
        self.equation_style = None
        self._reserved = set()
        self._cancelling = False
        self.settings = QSettings("MathFixer", "MathFixer")
        self.language = str(self.settings.value("language", "fa"))
        if self.language not in {"fa", "en"}:
            self.language = "en"
        self.theme_name = str(self.settings.value("theme", "dark"))
        if self.theme_name not in {"dark", "light"}:
            self.theme_name = "dark"
        self.items: list[QueueItem] = []
        self.pool = QThreadPool.globalInstance()
        # Keep QRunnable wrappers alive until Qt has delivered every queued signal.
        # Without this, a fast or failed task can lose its completion callback in
        # frozen Windows builds and leave the row permanently marked as busy.
        self._workers: set[TaskWorker] = set()
        self._busy = False
        self._started_at = time.monotonic()
        self._convert_after_scan = False
        self._active_item_index: int | None = None
        self.resize(1280, 840)
        self.setMinimumSize(900, 650)
        self._apply_theme()
        self._build_ui()
        QTimer.singleShot(5000, self.check_daily)
        self.update_timer = QTimer(self)
        self.update_timer.timeout.connect(self.check_daily)
        self.update_timer.start(3600_000)

    def t(self, key: str, **values: object) -> str:
        return tr(self.language, key, **values)

    def _build_ui(self) -> None:
        self.setWindowTitle(f"MathFixer {__version__}")
        self.setLayoutDirection(
            Qt.LayoutDirection.RightToLeft
            if self.language == "fa"
            else Qt.LayoutDirection.LeftToRight
        )
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(16)

        header = QHBoxLayout()
        heading = QVBoxLayout()
        title = QLabel("MathFixer")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignLeading | Qt.AlignmentFlag.AlignVCenter)
        subtitle = QLabel(self.t("app_subtitle"))
        subtitle.setObjectName("subtitle")
        subtitle.setWordWrap(True)
        heading.addWidget(title)
        heading.addWidget(subtitle)
        header.addLayout(heading, 1)

        self.quick_button = QPushButton(self.t("quick_math"))
        self.quick_button.setObjectName("primary")
        self.quick_button.setShortcut("Ctrl+Shift+M")
        self.quick_button.setToolTip("Ctrl+Shift+M")
        self.quick_button.clicked.connect(self.quick_formula)
        header.addWidget(self.quick_button)
        help_button = QPushButton(self.t("help"))
        help_button.clicked.connect(self.show_help)
        header.addWidget(help_button)
        self.language_combo = QComboBox()
        self.language_combo.addItem("فارسی", "fa")
        self.language_combo.addItem("English", "en")
        self.language_combo.setCurrentIndex(0 if self.language == "fa" else 1)
        self.language_combo.currentIndexChanged.connect(self._language_changed)
        header.addWidget(self.language_combo)
        self.theme_combo = QComboBox()
        self.theme_combo.addItem(self.t("theme_dark"), "dark")
        self.theme_combo.addItem(self.t("theme_light"), "light")
        self.theme_combo.setCurrentIndex(0 if self.theme_name == "dark" else 1)
        self.theme_combo.currentIndexChanged.connect(self._theme_changed)
        header.addWidget(self.theme_combo)
        self.backend_badge = QLabel(self.t("pandoc_checking"))
        self.backend_badge.setObjectName("badge")
        header.addWidget(self.backend_badge)
        root.addLayout(header)

        metrics = QHBoxLayout()
        self.metric_values: dict[str, QLabel] = {}
        for key, label_key in (
            ("found", "metric_found"),
            ("fixed", "metric_fixed"),
            ("warnings", "metric_warnings"),
            ("outputs", "metric_outputs"),
        ):
            card = QFrame()
            card.setObjectName("metric")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(14, 10, 14, 10)
            value = QLabel("0")
            value.setObjectName("metricValue")
            label = QLabel(self.t(label_key))
            label.setObjectName("subtitle")
            card_layout.addWidget(value)
            card_layout.addWidget(label)
            metrics.addWidget(card)
            self.metric_values[key] = value
        root.addLayout(metrics)

        splitter = QSplitter()
        splitter.setChildrenCollapsible(False)
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 12, 0)
        left_layout.setSpacing(12)
        self.dropzone = DropZone(self.t)
        self.dropzone.files_dropped.connect(self.add_paths)
        left_layout.addWidget(self.dropzone)

        actions = QGridLayout()
        self.actions = []
        for pos, (label, handler) in enumerate(
            (
                ("add_files", self.choose_files),
                ("add_folder", self.choose_folder),
                ("review_selected", self.preview_selected),
                ("change_report", self.open_selected_report),
                ("open_output", self.open_selected_output),
                ("remove_selected", self.remove_selected),
            )
        ):
            button = QPushButton(self.t(label))
            button.clicked.connect(handler)
            actions.addWidget(button, pos // 3, pos % 3)
            self.actions.append(button)
        left_layout.addLayout(actions)

        self.queue = QTableWidget(0, 5)
        self.queue.setHorizontalHeaderLabels(
            [
                self.t("document"),
                self.t("formulas"),
                self.t("repairs"),
                self.t("status"),
                self.t("output"),
            ]
        )
        self.queue.setAlternatingRowColors(True)
        self.queue.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.queue.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.queue.verticalHeader().setVisible(False)
        self.queue.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.queue.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents
        )
        self.queue.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.queue.doubleClicked.connect(lambda _: self.preview_selected())
        left_layout.addWidget(self.queue, 1)

        side = QFrame()
        side.setObjectName("card")
        side.setMinimumWidth(330)
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(20, 20, 20, 20)
        side_layout.setSpacing(11)
        section = QLabel(self.t("conversion_profile"))
        section.setObjectName("section")
        side_layout.addWidget(section)
        side_layout.addWidget(QLabel(self.t("detection_mode")))
        self.mode = QComboBox()
        self.mode.addItem(self.t("mode_balanced"), DetectionMode.BALANCED.value)
        self.mode.addItem(self.t("mode_safe"), DetectionMode.SAFE.value)
        self.mode.addItem(self.t("mode_aggressive"), DetectionMode.AGGRESSIVE.value)
        saved_mode = str(self.settings.value("mode", DetectionMode.BALANCED.value))
        self.mode.setCurrentIndex(max(0, self.mode.findData(saved_mode)))
        side_layout.addWidget(self.mode)
        mode_note = QLabel(self.t("mode_note"))
        mode_note.setWordWrap(True)
        mode_note.setObjectName("subtitle")
        side_layout.addWidget(mode_note)

        side_layout.addWidget(QLabel(self.t("output_suffix")))
        self.suffix = QLineEdit(str(self.settings.value("suffix", "_mathfixed")))
        self.suffix.setPlaceholderText("_mathfixed")
        side_layout.addWidget(self.suffix)
        self.reports = QCheckBox(self.t("save_reports"))
        self.reports.setChecked(self.settings.value("reports", True, type=bool))
        self.atomic = QCheckBox(self.t("atomic_mode"))
        self.atomic.setChecked(self.settings.value("atomic", True, type=bool))
        self.pdf_checkbox = QCheckBox(self.t("export_pdf"))
        self.pdf_checkbox.setChecked(self.settings.value("pdf", False, type=bool))
        self.export_latex_checkbox = QCheckBox(self.t("export_latex"))
        self.export_latex_checkbox.setChecked(self.settings.value("export_latex", False, type=bool))
        self.ai_provider = QComboBox()
        self.ai_provider.addItem(self.t("ai_off"), "off")
        self.ai_provider.addItem("OpenAI", "openai")
        self.ai_provider.addItem("OpenAI-compatible", "openai-compatible")
        self.ai_provider.addItem("Ollama (local)", "ollama")
        self.latex_project_checkbox = QCheckBox(self.t("latex_project_mode"))
        self.latex_project_checkbox.setChecked(False)
        self.overwrite_checkbox = QCheckBox(self.t("replace_outputs"))
        self.overwrite_checkbox.setChecked(False)
        side_layout.addWidget(self.reports)
        side_layout.addWidget(self.atomic)
        side_layout.addWidget(self.pdf_checkbox)
        advanced_button = QPushButton(self.t("advanced"))
        advanced_button.setCheckable(True)
        side_layout.addWidget(advanced_button)
        self.advanced = QWidget()
        advanced = QVBoxLayout(self.advanced)
        advanced.setContentsMargins(0, 0, 0, 0)
        advanced.addWidget(self.export_latex_checkbox)
        advanced.addWidget(self.latex_project_checkbox)
        self.thesis_profile = QComboBox()
        self.thesis_profile.addItem(self.t("thesis_none"), "generic")
        self.thesis_profile.addItem(self.t("custom_adapter"), "custom")
        self.adapter = QLineEdit()
        self.adapter.setPlaceholderText("template.json")
        self.adapter.hide()
        self.thesis_profile.currentIndexChanged.connect(self.choose_adapter)
        advanced.addWidget(self.thesis_profile)
        advanced.addWidget(self.adapter)
        advanced.addWidget(QLabel(self.t("ai_analysis")))
        advanced.addWidget(self.ai_provider)
        ai_note = QLabel(self.t("ai_note"))
        ai_note.setWordWrap(True)
        ai_note.setObjectName("subtitle")
        advanced.addWidget(ai_note)
        advanced.addWidget(self.overwrite_checkbox)
        compare = QPushButton(self.t("compare_pdfs"))
        compare.clicked.connect(self.compare_pdf_files)
        advanced.addWidget(compare)
        pair = QPushButton(self.t("compare_pair"))
        pair.clicked.connect(self.compare_pair)
        advanced.addWidget(pair)
        self.auto_update = QCheckBox(self.t("auto_update"))
        self.auto_update.setChecked(self.settings.value("auto_update", False, type=bool))
        self.auto_update.toggled.connect(self.toggle_updates)
        advanced.addWidget(self.auto_update)
        self.check_button = QPushButton(self.t("check_update"))
        self.check_button.clicked.connect(lambda: self.check_updates(True))
        advanced.addWidget(self.check_button)
        appearance = QPushButton(self.t("equation_style"))
        appearance.clicked.connect(self.choose_style)
        advanced.addWidget(appearance)
        side_layout.addWidget(self.advanced)
        self.advanced.hide()
        advanced_button.toggled.connect(self.advanced.setVisible)
        side_layout.addWidget(QLabel(self.t("output_folder")))
        self.output_dir = QLineEdit(str(self.settings.value("output_dir", "")))
        self.output_dir.setPlaceholderText(self.t("same_folder"))
        browse_output = QPushButton(self.t("choose_folder"))
        browse_output.clicked.connect(self.choose_output_folder)
        side_layout.addWidget(self.output_dir)
        side_layout.addWidget(browse_output)
        side_layout.addStretch()
        self.process_button = QPushButton(self.t("scan_and_repair"))
        self.process_button.setObjectName("primary")
        self.process_button.clicked.connect(self.process_all)
        task_buttons = QHBoxLayout()
        self.scan_only_button = QPushButton(self.t("scan_only"))
        self.scan_only_button.clicked.connect(self.scan_all)
        self.cancel_button = QPushButton(self.t("cancel_task"))
        self.cancel_button.clicked.connect(self.cancel_task)
        task_buttons.addWidget(self.scan_only_button)
        task_buttons.addWidget(self.process_button)
        task_buttons.addWidget(self.cancel_button)
        left_layout.addLayout(task_buttons)
        self.options_panel = side

        splitter.addWidget(left)
        side_scroll = QScrollArea()
        side_scroll.setWidgetResizable(True)
        side_scroll.setFrameShape(QFrame.Shape.NoFrame)
        side_scroll.setMinimumWidth(370)
        side_scroll.setWidget(side)
        splitter.addWidget(side_scroll)
        splitter.setStretchFactor(0, 1)
        root.addWidget(splitter, 1)

        footer = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.status_label = QLabel(self.t("ready"))
        self.status_label.setObjectName("subtitle")
        footer.addWidget(self.progress, 1)
        footer.addWidget(self.status_label, 2)
        root.addLayout(footer)
        self.setCentralWidget(central)
        QTimer.singleShot(100, self._check_backend)
        self.refresh_queue()

    def _language_changed(self, _index: int = -1) -> None:
        new_language = str(self.language_combo.currentData())
        if new_language == self.language:
            return
        self._capture_settings()
        self.language = new_language
        self.settings.setValue("language", new_language)
        self._build_ui()

    def _theme_changed(self, _index: int = -1) -> None:
        new_theme = str(self.theme_combo.currentData())
        if new_theme == self.theme_name:
            return
        self.theme_name = new_theme
        self.settings.setValue("theme", new_theme)
        self._apply_theme()

    def _check_backend(self) -> None:
        # Let the first paint complete before even probing the external binary.
        if getattr(self, "_probe", None) is not None:
            return

        def probe(progress):
            try:
                return PandocBackend().version
            except PandocNotFoundError:
                return ""

        self._probe = TaskWorker(probe)
        self._probe.signals.completed.connect(self._backend_ready)
        self._probe.signals.failed.connect(self._backend_failed)
        self.pool.start(self._probe)

    def _backend_failed(self, _reason):
        self._backend_ready("")

    def _backend_ready(self, version):
        self._probe = None
        self.backend_badge.setText("● " + (version or self.t("pandoc_missing")))
        self.backend_badge.setStyleSheet("color: #0f9f8f;" if version else "color: #dc2626;")

    def choose_style(self):
        from .style_picker import choose_style

        choose_style(self)

    def quick_formula(self, photo=None):
        from .quick_formula import QuickFormulaDialog

        dialog = QuickFormulaDialog(self.language, self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.open()
        if isinstance(photo, Path):
            dialog.read_image(photo)

    def show_help(self) -> None:
        QMessageBox.information(self, self.t("quick_help_title"), self.t("quick_help_text"))

    def choose_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self, self.t("choose_documents"), "", "Scientific documents (*.docx *.docm *.tex)"
        )
        self.add_paths(paths)

    def choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, self.t("choose_input_folder"))
        if folder:
            self.add_paths(
                [
                    str(path)
                    for path in Path(folder).iterdir()
                    if path.suffix.lower() in {".docx", ".docm", ".tex"}
                ]
            )

    @property
    def adapter_path(self):
        return self.adapter.text().strip() or None

    def choose_adapter(self, index):
        self.adapter.setVisible(index == 1)
        if index:
            path, _ = QFileDialog.getOpenFileName(
                self, self.t("custom_adapter"), "", "JSON (*.json)"
            )
            if not path:
                self.thesis_profile.setCurrentIndex(0)
            else:
                self.adapter.setText(path)
        else:
            self.adapter.clear()

    def choose_output_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, self.t("choose_output_folder"))
        if folder:
            self.output_dir.setText(folder)

    def toggle_updates(self, enabled):
        self.settings.setValue("auto_update", enabled)
        if enabled:
            self.check_daily()

    def check_daily(self):
        if self.auto_update.isChecked():
            last = self.settings.value("update_time", 0.0, type=float)
            if not 0 <= time.time() - last < 86400:
                self.check_updates(False)

    def check_updates(self, manual):
        if self.updater is not None:
            return
        from .updates import latest

        self.check_button.setEnabled(False)
        self.manual_update = manual
        self.updater = TaskWorker(latest)
        self.updater.signals.completed.connect(self.update_found)
        self.updater.signals.failed.connect(self.update_error)
        self.pool.start(self.updater)

    def update_found(self, version):
        from .updates import RELEASES

        self.updater = None
        self.check_button.setEnabled(True)
        self.settings.setValue("update_time", time.time())
        if version and (self.manual_update or self.auto_update.isChecked()):
            if (
                QMessageBox.question(self, "MathFixer", self.t("update_ready", version=version))
                == QMessageBox.StandardButton.Yes
            ):
                QDesktopServices.openUrl(QUrl(RELEASES))
        elif self.manual_update:
            QMessageBox.information(self, "MathFixer", self.t("up_to_date"))

    def update_error(self, _error):
        self.updater = None
        self.check_button.setEnabled(True)
        if self.manual_update:
            QMessageBox.warning(self, "MathFixer", self.t("update_failed"))

    def compare_pair(self):
        row = self.queue.currentRow()
        item = self.items[row] if 0 <= row < len(self.items) else None
        if (
            not item
            or not item.output
            or not item.output.is_file()
            or item.path.suffix.lower() not in {".docx", ".docm"}
        ):
            QMessageBox.information(self, "MathFixer", self.t("pair_missing"))
            return
        self.compare_files(item.path, item.output)

    def compare_pdf_files(self) -> None:
        self._active_item_index = None
        before, _ = QFileDialog.getOpenFileName(
            self, self.t("choose_pdf_before"), "", "Word / PDF (*.docx *.docm *.pdf)"
        )
        if not before:
            return
        after, _ = QFileDialog.getOpenFileName(
            self, self.t("choose_pdf_after"), "", "Word / PDF (*.docx *.docm *.pdf)"
        )
        if not after:
            return
        self.compare_files(before, after)

    def compare_files(self, before, after):
        self._active_item_index = None
        output = QFileDialog.getExistingDirectory(self, self.t("choose_compare_output"))
        if not output:
            return
        self._start(
            compare_pdf_task,
            self._pdf_compare_completed,
            Path(before),
            Path(after),
            Path(output),
            language=self.language,
        )

    def _pdf_compare_completed(self, report) -> None:
        self._cancelling = False
        self._set_busy(False)
        self.progress.setValue(100)
        message = self.t(
            "pdf_compare_result",
            ratio=f"{report.changed_ratio:.3%}",
            pages=len(report.pages),
        )
        self.status_label.setText(message)
        QMessageBox.information(self, "MathFixer", message)
        QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(Path(report.pages[0].image_path).parent / "index.html"))
        )

    def add_paths(self, paths: list[str]) -> None:
        if self._busy:
            return
        if len(paths) == 1 and Path(paths[0]).is_file():
            from .formula_ocr import IMAGE_SUFFIXES

            if Path(paths[0]).suffix.lower() in IMAGE_SUFFIXES:
                self.quick_formula(Path(paths[0]))
                return
        existing = {item.path for item in self.items}
        for raw in paths:
            path = Path(raw).expanduser().resolve()
            if path.is_dir():
                self.add_paths(
                    [
                        str(item)
                        for item in path.iterdir()
                        if item.suffix.lower() in {".docx", ".docm", ".tex"}
                    ]
                )
            elif (
                path.suffix.lower() in {".docx", ".docm", ".tex"}
                and path not in existing
                and not path.name.startswith("~$")
            ):
                self.items.append(QueueItem(path=path))
                existing.add(path)
        self.refresh_queue()

    def remove_selected(self) -> None:
        for row in sorted({index.row() for index in self.queue.selectedIndexes()}, reverse=True):
            self.items.pop(row)
        self.refresh_queue()

    def refresh_queue(self) -> None:
        self.queue.setRowCount(len(self.items))
        for row, item in enumerate(self.items):
            selected = len(item.selected)
            outputs = []
            if item.output:
                outputs.append(item.output.name)
            if item.pdf_output:
                outputs.append(item.pdf_output.name)
            if item.latex_output:
                outputs.append(item.latex_output.name)
            status = self.t(item.status_key)
            if item.status_key == "state_failed" and item.error:
                status = self.t(
                    "state_failed_reason",
                    reason=self._friendly_error(item.error),
                )
            if row == self._active_item_index and self._busy and item.progress_value:
                detail = self._localized_progress_detail(item.progress_detail)
                status = self.t(
                    "state_processing_stage",
                    value=item.progress_value,
                    detail=detail,
                )
            values = [
                item.path.name,
                f"{selected}/{len(item.candidates)}" if item.candidates else "-",
                str(item.converted) if item.output else "-",
                status,
                " + ".join(outputs) if outputs else "-",
            ]
            for column, value in enumerate(values):
                cell = QTableWidgetItem(value)
                if column == 0:
                    cell.setToolTip(str(item.path))
                if column == 3:
                    cell.setToolTip(item.error or item.progress_detail)
                self.queue.setItem(row, column, cell)
        enabled = bool(self.items) and not self._busy
        self.process_button.setEnabled(enabled)
        self.scan_only_button.setEnabled(enabled)
        self.cancel_button.setEnabled(self._busy and not self._cancelling)
        self.options_panel.setEnabled(not self._busy)
        self.language_combo.setEnabled(not self._busy)
        self.dropzone.setEnabled(not self._busy)
        for button in self.actions:
            button.setEnabled(not self._busy)
        self.process_button.setText(
            self.t(
                "apply_selected"
                if any(item.enabled_ids is not None for item in self.items)
                else "scan_and_repair"
            )
        )
        for key, value in queue_totals(self.items).items():
            self.metric_values[key].setText(str(value))

    def preview_selected(self) -> None:
        if self._busy:
            return
        rows = sorted({index.row() for index in self.queue.selectedIndexes()})
        if not rows:
            return
        item = self.items[rows[0]]
        if not item.candidates and not item.findings and not item.warnings:
            QMessageBox.information(
                self,
                self.t("review_not_ready"),
                self.t("review_not_ready_message"),
            )
            return
        if PreviewDialog(item, self.language, self).exec():
            item.status_key = "state_reviewed"
            self.refresh_queue()

    def open_selected_report(self) -> None:
        rows = sorted({index.row() for index in self.queue.selectedIndexes()})
        if not rows:
            return
        report = self.items[rows[0]].html_report
        if report and report.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(report)))
        else:
            QMessageBox.information(self, self.t("change_report"), self.t("report_not_ready"))

    def open_selected_output(self) -> None:
        rows = sorted({index.row() for index in self.queue.selectedIndexes()})
        if not rows:
            return
        item = self.items[rows[0]]
        output = item.output or item.pdf_output or item.latex_output
        if output and output.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(output.parent)))

    @property
    def selected_mode(self) -> DetectionMode:
        return DetectionMode(str(self.mode.currentData()))

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.refresh_queue()

    def cancel_task(self):
        self._cancelling = True
        self.cancel_button.setEnabled(False)
        self.status_label.setText(self.t("cancelling"))
        for worker in self._workers:
            worker.cancel.set()

    def _cancelled(self):
        if self._active_item_index is not None and (
            self.items[self._active_item_index].status_key
            not in {"state_completed", "state_completed_warning"}
        ):
            self.items[self._active_item_index].status_key = "state_cancelled"
        self._active_item_index = None
        self._cancelling = False
        self._convert_after_scan = False
        self.status_label.setText(self.t("state_cancelled"))
        self._set_busy(False)

    def closeEvent(self, event):
        if self._busy:
            self.cancel_task()
            event.ignore()
        else:
            super().closeEvent(event)

    def _start(self, function, on_done, *args, on_error=None, **kwargs) -> None:
        self._set_busy(True)
        self._started_at = time.monotonic()
        worker = TaskWorker(function, *args, **kwargs)
        self._workers.add(worker)
        worker.signals.cancelled.connect(self._cancelled)
        worker.signals.progress.connect(self._on_progress)
        worker.signals.completed.connect(on_done)
        worker.signals.failed.connect(on_error or self._on_error)
        worker.signals.finished.connect(self._release_worker)
        self.pool.start(worker)

    def _release_worker(self, worker: TaskWorker) -> None:
        self._workers.discard(worker)

    def _localized_progress_detail(self, detail: str) -> str:
        normalized = detail.strip().lower()
        stages = (
            (("starting background",), "stage_starting"),
            (("opening word",), "stage_opening_word"),
            (("scanning ",), "stage_scanning_word"),
            (("converting formula", "pandoc formula"), "stage_pandoc"),
            (("no convertible",), "stage_no_formulas"),
            (("patching ",), "stage_patching"),
            (("writing an atomic",), "stage_writing"),
            (("conversion and validation",), "stage_validating"),
            (("exporting pdf",), "stage_pdf"),
        )
        for prefixes, key in stages:
            if any(normalized.startswith(prefix) for prefix in prefixes):
                return self.t(key)
        return detail or self.t("stage_working")

    def _friendly_error(self, message: str) -> str:
        normalized = message.lower()
        reasons = (
            (("fileexistserror", "already exists"), "error_output_exists"),
            (("permissionerror", "permission denied", "access is denied"), "error_permission"),
            (("pandoc_timeout", "pandoc exceeded", "pandoc reached"), "error_pandoc_timeout"),
            (("no selected formula", "no selected formula could"), "error_no_safe_formula"),
            (("text-preservation check failed",), "error_text_preservation"),
            (("unsafe document", "not a valid word", "badzipfile"), "error_invalid_document"),
        )
        for fragments, key in reasons:
            if any(fragment in normalized for fragment in fragments):
                return self.t(key)
        return message[:180] or self.t("error_generic")

    def _on_progress(self, value: int, _technical_text: str) -> None:
        if self._cancelling:
            return
        self.progress.setValue(value)
        detail = _technical_text.strip()
        display_detail = self._localized_progress_detail(detail)
        elapsed = time.monotonic() - self._started_at
        if elapsed >= 2 and 5 <= value < 100:
            remaining = int(elapsed * (100 - value) / value)
            display_detail += "  ·  " + self.t(
                "eta", time=f"{remaining // 60}:{remaining % 60:02d}"
            )
        if self._active_item_index is not None and self._active_item_index < len(self.items):
            item = self.items[self._active_item_index]
            item.progress_value = value
            item.progress_detail = detail
            cell = self.queue.item(self._active_item_index, 3)
            if cell:
                cell.setText(self.t("state_processing_stage", value=value, detail=display_detail))
                cell.setToolTip(detail)
        if detail:
            self.status_label.setText(
                self.t("processing_detail", value=value, detail=display_detail)
            )
        else:
            self.status_label.setText(self.t("processing", value=value))

    def _on_error(self, message: str) -> None:
        self._cancelling = False
        self._set_busy(False)
        self.status_label.setText(self.t("operation_stopped"))
        QMessageBox.critical(self, "MathFixer", message)

    def scan_all(self) -> None:
        if self.items and not self._busy:
            self._capture_settings()
            self._convert_after_scan = False
            self._scan_next(0)

    def process_all(self) -> None:
        """Run the normal one-click path and avoid scanning Word documents twice."""
        if not self.items or self._busy:
            return
        self._reserved = {i.path for i in self.items}
        self._capture_settings()
        ai_provider = str(self.ai_provider.currentData() or "off")
        self._convert_after_scan = ai_provider != "off" and any(
            item.path.suffix.lower() == ".tex" for item in self.items
        )
        if self._convert_after_scan:
            self._scan_next(0)
        else:
            self._convert_next(0)

    def _scan_next(self, index: int) -> None:
        if self._cancelling:
            self._cancelled()
            return
        while (
            self._convert_after_scan
            and index < len(self.items)
            and self.items[index].path.suffix.lower() != ".tex"
        ):
            index += 1
        if index >= len(self.items):
            total = sum(len(item.candidates) + len(item.findings) for item in self.items)
            repairs = sum(
                sum(bool(candidate.repairs) for candidate in item.candidates) for item in self.items
            )
            if self._convert_after_scan:
                self._convert_after_scan = False
                self.status_label.setText(self.t("scan_then_repair"))
                self._convert_next(0)
            else:
                self._active_item_index = None
                self._set_busy(False)
                self.progress.setValue(100)
                self.status_label.setText(self.t("scan_complete", total=total, repairs=repairs))
                self.refresh_queue()
            return
        item = self.items[index]
        self._active_item_index = index
        item.progress_value = 0
        item.progress_detail = ""
        item.error = ""
        item.output = item.pdf_output = item.html_report = item.latex_output = None
        item.converted = 0
        item.status_key = "state_scanning"
        self.refresh_queue()
        self._start(
            scan_any_document,
            lambda result, i=index: self._scan_completed(i, result),
            item.path,
            on_error=lambda message, i=index: self._scan_failed(i, message),
            mode=self.selected_mode,
            ai_enabled=str(self.ai_provider.currentData() or "off") != "off",
            ai_provider=str(self.ai_provider.currentData() or "openai"),
            template_adapter_path=self.adapter_path,
        )

    def _store_report_on_item(self, item: QueueItem, report) -> None:
        item.store(report)

    def _scan_completed(self, index: int, result) -> None:
        item = self.items[index]
        self._store_report_on_item(item, result.report)
        item.last_scan = None
        if hasattr(result, "story_parts"):
            used = sum(
                sum(map(len, i.last_scan.story_parts.values())) for i in self.items if i.last_scan
            )
            if used + sum(map(len, result.story_parts.values())) <= 32 * 1024 * 1024:
                item.last_scan = result
        item.status_key = "state_scanned"
        self._scan_next(index + 1)

    def _scan_failed(self, index: int, message: str) -> None:
        item = self.items[index]
        item.status_key = "state_failed"
        item.error = message
        self._scan_next(index + 1)

    def convert_all(self) -> None:
        self.process_all()

    def _convert_next(self, index: int) -> None:
        if self._cancelling:
            self._cancelled()
            return
        if index >= len(self.items):
            self._active_item_index = None
            self._set_busy(False)
            self.progress.setValue(100)
            completed = sum(
                item.status_key in {"state_completed", "state_completed_warning"}
                for item in self.items
            )
            completed_with_warnings = sum(
                item.status_key == "state_completed_warning" for item in self.items
            )
            failed = sum(item.status_key == "state_failed" for item in self.items)
            self.status_label.setText(self.t("finished", count=completed))
            self.refresh_queue()
            if failed:
                first_error = next(
                    item.error for item in self.items if item.status_key == "state_failed"
                )
                message = self.t(
                    "finished_with_errors_detail",
                    completed=completed,
                    failed=failed,
                    reason=self._friendly_error(first_error),
                )
            elif completed_with_warnings:
                message = self.t("finished_with_warnings", count=completed_with_warnings)
            else:
                message = (
                    self.t("all_valid_pdf")
                    if self.pdf_checkbox.isChecked()
                    else self.t("all_valid")
                )
            QMessageBox.information(self, "MathFixer", message)
            return
        item = self.items[index]
        self._active_item_index = index
        item.progress_value = 0
        item.progress_detail = ""
        destination = (
            Path(self.output_dir.text()).expanduser()
            if self.output_dir.text().strip()
            else item.path.parent
        )
        suffix = self.suffix.text().strip() or "_mathfixed"
        try:
            output = plan_output(
                item.path,
                destination,
                suffix,
                reports=self.reports.isChecked(),
                pdf=self.pdf_checkbox.isChecked(),
                latex=self.export_latex_checkbox.isChecked() and item.path.suffix.lower() != ".tex",
                overwrite=self.overwrite_checkbox.isChecked(),
                reserved=self._reserved,
            )
        except ValueError as exc:
            self._convert_failed(index, str(exc))
            return
        report_path = output.with_suffix(".report.json") if self.reports.isChecked() else None
        html_report_path = output.with_suffix(".report.html") if self.reports.isChecked() else None
        pdf_path = output.with_suffix(".pdf") if self.pdf_checkbox.isChecked() else None
        latex_path = (
            output.with_suffix(".tex")
            if self.export_latex_checkbox.isChecked() and item.path.suffix.lower() != ".tex"
            else None
        )
        item.output = item.pdf_output = item.html_report = item.latex_output = None
        item.converted = 0
        item.error = ""
        item.status_key = "state_converting"
        self.refresh_queue()
        if item.path.suffix.lower() == ".tex":
            ai_findings = (
                [f for f in item.findings if f.code in {"AI_SUGGESTION", "AI_UNAVAILABLE"}]
                if self.ai_provider.currentData() != "off"
                else []
            )
            if self.latex_project_checkbox.isChecked():
                project_name = f"{item.path.parent.name}{suffix}"
                project_parent = (
                    destination if self.output_dir.text().strip() else item.path.parent.parent
                )
                project_output, project_report, project_html = plan_project(
                    project_parent / project_name,
                    overwrite=self.overwrite_checkbox.isChecked(),
                    reports=self.reports.isChecked(),
                    reserved=self._reserved,
                )
                self._start(
                    convert_latex_project_task,
                    lambda result, i=index, path=project_output / item.path.name, html=project_html: (
                        self._convert_completed(i, path, result, html)
                    ),
                    item.path,
                    project_output,
                    on_error=lambda message, i=index: self._convert_failed(i, message),
                    overwrite=self.overwrite_checkbox.isChecked(),
                    create_pdf=self.pdf_checkbox.isChecked(),
                    report_path=project_report,
                    html_report_path=project_html,
                    language=self.language,
                    template_adapter_path=self.adapter_path,
                    enabled_change_ids=item.enabled_ids,
                    change_overrides=item.overrides,
                    extra_findings=ai_findings,
                )
                return
            self._start(
                convert_latex_task,
                lambda result, i=index, path=output, html=html_report_path: self._convert_completed(
                    i, path, result, html
                ),
                item.path,
                output,
                on_error=lambda message, i=index: self._convert_failed(i, message),
                overwrite=self.overwrite_checkbox.isChecked(),
                create_pdf=self.pdf_checkbox.isChecked(),
                report_path=report_path,
                html_report_path=html_report_path,
                language=self.language,
                template_adapter_path=self.adapter_path,
                enabled_change_ids=item.enabled_ids,
                change_overrides=item.overrides,
                extra_findings=ai_findings,
            )
            return
        self._start(
            convert_word_task,
            lambda result, i=index, path=output, html=html_report_path: self._convert_completed(
                i, path, result, html
            ),
            item.path,
            output,
            on_error=lambda message, i=index: self._convert_failed(i, message),
            latex_output_path=latex_path,
            mode=self.selected_mode,
            previous_scan=item.last_scan,
            enabled_candidate_ids=item.enabled_ids,
            formula_overrides=item.overrides,
            equation_style=self.equation_style,
            overwrite=self.overwrite_checkbox.isChecked(),
            fail_on_formula_error=self.atomic.isChecked(),
            create_pdf=self.pdf_checkbox.isChecked(),
            pdf_output_path=pdf_path,
            pdf_engine="auto",
            pandoc_timeout=30,
            pandoc_total_timeout=45,
            pdf_timeout=45,
            fail_on_pdf_error=False,
            report_path=report_path,
            html_report_path=html_report_path,
            report_language=self.language,
        )

    def _convert_completed(
        self, index: int, output: Path, result, html_report_path: Path | None
    ) -> None:
        item = self.items[index]
        latex_output = None
        if isinstance(result, tuple):
            report, latex_output = result
        else:
            report = result
        item.last_scan = None
        self._store_report_on_item(item, report)
        messages = item.warnings + [f.message for f in item.findings]
        item.status_key = "state_completed_warning" if messages else "state_completed"
        item.error = messages[0] if messages else ""
        item.progress_value = 100
        item.output = output
        item.pdf_output = Path(report.pdf_path) if report.pdf_path else None
        item.html_report = (
            html_report_path if html_report_path and html_report_path.exists() else None
        )
        item.latex_output = latex_output if latex_output and latex_output.exists() else None
        self._convert_next(index + 1)

    def _convert_failed(self, index: int, message: str) -> None:
        if self._cancelling:
            self._cancelled()
            return
        item = self.items[index]
        item.error = message
        item.status_key = "state_preparing_review"
        item.progress_value = 0
        item.progress_detail = self.t("preparing_review_detail")
        self._active_item_index = index
        self.refresh_queue()
        self._start(
            scan_any_document,
            lambda result, i=index, original=message: self._convert_failure_scanned(
                i, original, result
            ),
            item.path,
            on_error=lambda scan_error, i=index, original=message: (
                self._convert_failure_scan_failed(i, original, scan_error)
            ),
            mode=self.selected_mode,
            ai_enabled=False,
            ai_provider="openai",
            template_adapter_path=self.adapter_path,
        )

    def _convert_failure_scanned(self, index: int, message: str, result) -> None:
        item = self.items[index]
        self._store_report_on_item(item, result.report)
        item.status_key = "state_failed"
        item.error = message
        item.progress_value = 100
        self._convert_next(index + 1)

    def _convert_failure_scan_failed(self, index: int, message: str, scan_error: str) -> None:
        item = self.items[index]
        item.status_key = "state_failed"
        item.error = f"{message} | Review preparation also failed: {scan_error}"
        item.progress_value = 0
        self._convert_next(index + 1)


def run() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("MathFixer")
    app.setOrganizationName("MathFixer")
    app.setStyle("Fusion")
    font = QFont("Segoe UI")
    font.setPointSize(10)
    app.setFont(font)
    icon_path = Path(__file__).parent / "resources" / "mathfixer-logo.svg"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(run())
