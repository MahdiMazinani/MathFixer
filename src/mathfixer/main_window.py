from __future__ import annotations

import sys
import time
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QThreadPool, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QDragEnterEvent, QDropEvent, QFont, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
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
from .ui_parts import RESOURCES, Waves, button, glyph, install_fonts, label, symbol, tile
from .workers import TaskWorker


class DropZone(QFrame):
    files_dropped = Signal(list)

    def __init__(self, translate):
        super().__init__()
        self.setObjectName("dropzone")
        self.setProperty("drag", False)
        self.setAcceptDrops(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(7)
        layout.addStretch()
        self.art = label("")
        self.art.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.art)
        for key, role in (("drop_now", "hero"), ("formats", "subtitle")):
            title = label(translate(key), role)
            title.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(title)
        layout.addSpacing(9)
        actions = QHBoxLayout()
        actions.setSpacing(12)
        self.pick = button(
            translate("select_files"), lambda: self.window().choose_files(), "primary", "add"
        )
        self.folder = button(
            translate("add_folder"), lambda: self.window().choose_folder(), "", "folder"
        )
        actions.addStretch()
        for b in (self.pick, self.folder):
            b.setMinimumSize(142, 42)
            actions.addWidget(b)
        actions.addStretch()
        layout.addLayout(actions)
        layout.addStretch()
        self.small = None
        self.compact(False)

    def compact(self, small):
        if self.small == small:
            return
        self.small = small
        size = QSize(170, 90) if small else QSize(250, 133)
        self.art.setPixmap(QIcon(str(RESOURCES / "document.svg")).pixmap(size))
        self.layout().setSpacing(3 if small else 7)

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
        self.theme_name = str(self.settings.value("theme", "light"))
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
        self.setMinimumSize(800, 560)
        self.resize(
            QSize(1160, 760).boundedTo(self.screen().availableGeometry().size() - QSize(24, 56))
        )
        self.setAcceptDrops(True)
        install_fonts()
        self._apply_theme()
        self.probe_timer = QTimer(self)
        self.probe_timer.setSingleShot(True)
        self.probe_timer.timeout.connect(self._check_backend)
        self._build_ui()
        from PySide6.QtGui import QShortcut

        QShortcut("Ctrl+O", self, activated=lambda: None if self._busy else self.choose_files())
        QShortcut("Ctrl+,", self, activated=lambda: None if self._busy else self.show_preferences())
        QShortcut("F1", self, activated=self.show_help)
        self.initial_update = QTimer(self)
        self.initial_update.setSingleShot(True)
        self.initial_update.timeout.connect(self.check_daily)
        self.initial_update.start(5000)
        self.update_timer = QTimer(self)
        self.update_timer.timeout.connect(self.check_daily)
        self.update_timer.start(3600_000)

    def t(self, key: str, **values: object) -> str:
        return tr(self.language, key, **values)

    def _build_ui(self) -> None:
        self.setWindowTitle(f"MathFixer {__version__}")
        rtl = self.language == "fa"
        self.setLayoutDirection(
            Qt.LayoutDirection.RightToLeft if rtl else Qt.LayoutDirection.LeftToRight
        )
        central = QWidget()
        central.setObjectName("canvas")
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self._build_rail(root, rtl)
        main = QVBoxLayout()
        self.body = main
        main.setSpacing(16)
        root.addLayout(main, 1)
        header = QHBoxLayout()
        header.setSpacing(10)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        self.heading = label("", "title")
        self.subheading = label("", "hint")
        self.subheading.setWordWrap(True)
        titles.addWidget(self.heading)
        titles.addWidget(self.subheading)
        header.addLayout(titles, 1)
        self.language_combo = QComboBox()
        self.language_combo.setFixedWidth(112)
        self.language_combo.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.language_combo.setAccessibleName(self.t("language"))
        self.language_combo.addItem("فارسی", "fa")
        self.language_combo.addItem("English", "en")
        self.language_combo.setCurrentIndex(0 if rtl else 1)
        self.language_combo.currentIndexChanged.connect(self._language_changed)
        header.addWidget(self.language_combo)
        self.theme_button = button("", self._theme_changed)
        self.theme_button.setFixedSize(38, 38)
        self.theme_button.setIconSize(QSize(19, 19))
        self._theme_icon()
        header.addWidget(self.theme_button)
        main.addLayout(header)

        self.dropzone = DropZone(self.t)
        self.dropzone.files_dropped.connect(self.add_paths)
        self.home = QWidget()
        start = QVBoxLayout(self.home)
        start.setContentsMargins(0, 0, 0, 0)
        start.setSpacing(14)
        start.addWidget(self.dropzone, 1)
        start.addWidget(label(self.t("shortcuts"), "section"))
        shortcuts = QHBoxLayout()
        shortcuts.setSpacing(16)
        self.text_tile = tile(
            self.t("text_tile"), self.t("text_note"), "formula", self.quick_formula, rtl
        )
        self.image_tile = tile(
            self.t("image_tile"), self.t("image_note"), "image", self.open_photo, rtl
        )
        shortcuts.addWidget(self.text_tile, 1)
        shortcuts.addWidget(self.image_tile, 1)
        start.addLayout(shortcuts)
        main.addWidget(self.home, 1)
        self._build_queue(main)
        self._build_preferences()
        self._build_footer(main)
        self.setCentralWidget(central)
        self._size_content()
        self.dropzone.pick.setFocus()
        self.probe_timer.start(100)
        self.refresh_queue()

    def _build_rail(self, root, rtl):
        self.rail = QFrame()
        self.rail.setObjectName("rail")
        root.addWidget(self.rail)
        nav = QVBoxLayout(self.rail)
        nav.setSpacing(7)
        nav.setContentsMargins(15, 26, 15, 20)
        brand = QHBoxLayout()
        brand.setDirection(
            QHBoxLayout.Direction.RightToLeft if rtl else QHBoxLayout.Direction.LeftToRight
        )
        logo = label("")
        logo.setPixmap(QIcon(str(RESOURCES / "mathfixer-logo.svg")).pixmap(45, 45))
        brand.addStretch()
        brand.addWidget(logo)
        brand.addWidget(label("MathFixer", "brand"))
        brand.addStretch()
        nav.addLayout(brand)
        nav.addSpacing(32)

        def entry(key, icon, callback, active=False):
            b = tile(self.t(key), "", icon, callback, rtl, nav=True, active=active)
            nav.addWidget(b)
            return b

        self.files_button = entry("nav_files", "file", self.focus_files, True)
        self.quick_button = entry("nav_quick", "formula", self.quick_formula)
        self.quick_button.setShortcut("Ctrl+Shift+M")
        self.quick_button.setToolTip(self.t("quick_math") + "  ·  Ctrl+Shift+M")
        self.quick_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.compare_button = entry("nav_compare", "compare", self.compare_pdf_files)
        nav.addStretch(1)
        nav.addWidget(Waves())
        nav.addStretch(1)
        self.pref_button = entry("preferences", "settings", self.show_preferences)
        entry("help", "help", self.show_help)
        nav.addSpacing(9)
        line = QFrame()
        line.setObjectName("navLine")
        line.setFixedHeight(1)
        nav.addWidget(line)
        nav.addSpacing(6)
        ver = label("MathFixer   /   " + __version__, "version")
        ver.setAlignment(Qt.AlignmentFlag.AlignCenter)
        nav.addWidget(ver)

    def _build_footer(self, main):
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(False)
        self.progress.setValue(0)
        main.addWidget(self.progress)
        line = QFrame()
        line.setObjectName("line")
        line.setFixedHeight(1)
        main.addWidget(line)
        footer = QHBoxLayout()
        footer.setSpacing(7)
        self.privacy_icon = glyph("shield", "#159D8D", 17)
        footer.addWidget(self.privacy_icon)
        self.status_label = label(self.t("privacy"), "subtitle")
        self.status_label.setWordWrap(True)
        footer.addWidget(self.status_label, 1)
        self.cancel_button = button(self.t("cancel_task"), self.cancel_task, "danger")
        footer.addWidget(self.cancel_button)
        self.backend_badge = label(self.t("pandoc_checking"), "subtitle")
        footer.addWidget(self.backend_badge)
        main.addLayout(footer)

    def _build_queue(self, main):
        self.work = QWidget()
        stack = QVBoxLayout(self.work)
        stack.setContentsMargins(0, 0, 0, 0)
        stack.setSpacing(12)
        top = QHBoxLayout()
        self.file_count = label("", "section")
        top.addWidget(self.file_count)
        top.addStretch()
        self.add_button = button(self.t("select_files"), self.choose_files, "", "add")
        self.folder_button = button(self.t("add_folder"), self.choose_folder, "", "folder")
        top.addWidget(self.add_button)
        top.addWidget(self.folder_button)
        stack.addLayout(top)
        self.metrics = QFrame()
        self.metrics.setObjectName("metric")
        stats = QHBoxLayout(self.metrics)
        stats.setContentsMargins(12, 7, 12, 7)
        self.metric_values = {}
        for key in ("found", "fixed", "warnings", "outputs"):
            row = QHBoxLayout()
            row.setAlignment(Qt.AlignmentFlag.AlignCenter)
            value = label("0", "metricValue")
            row.addWidget(value)
            row.addWidget(label(self.t("metric_" + key), "subtitle"))
            self.metric_values[key] = value
            stats.addLayout(row, 1)
        stack.addWidget(self.metrics)
        self.queue = QTableWidget(0, 5)
        self.queue.setAccessibleName(self.t("queue_title"))
        self.queue.setHorizontalHeaderLabels(
            [self.t(k) for k in ("document", "count_selected", "repairs", "status", "output")]
        )
        self.queue.setShowGrid(False)
        self.queue.setAlternatingRowColors(True)
        self.queue.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.queue.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.queue.setWordWrap(False)
        self.queue.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.queue.verticalHeader().hide()
        self.queue.verticalHeader().setDefaultSectionSize(49)
        h = self.queue.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col in (1, 2):
            h.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        h.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.queue.doubleClicked.connect(lambda _: self.preview_selected())
        self.queue.itemSelectionChanged.connect(self._selection_actions)
        stack.addWidget(self.queue, 1)
        tools = QHBoxLayout()
        self.remove_button = button(
            self.t("remove_selected"), self.remove_selected, "text", "trash"
        )
        self.review_button = button(self.t("check_row"), self.preview_selected)
        self.open_file_button = button(self.t("open_result"), self.open_file, "primary")
        self.more_button = button(self.t("file_more"), None, "menu")
        more = QMenu(self.more_button)
        self.open_folder_action = more.addAction(self.t("open_output"), self.open_selected_output)
        self.report_action = more.addAction(self.t("change_report"), self.open_selected_report)
        self.compare_action = more.addAction(self.t("compare_pair"), self.compare_pair)
        self.more_button.setMenu(more)
        tools.addWidget(self.review_button)
        tools.addWidget(self.open_file_button)
        tools.addWidget(self.more_button)
        tools.addStretch()
        tools.addWidget(self.remove_button)
        stack.addLayout(tools)
        line = QFrame()
        line.setObjectName("line")
        line.setFixedHeight(1)
        stack.addWidget(line)
        actions = QHBoxLayout()
        self.options_button = button(
            self.t("conversion_profile"), self.show_preferences, "text", "settings"
        )
        actions.addWidget(self.options_button)
        actions.addStretch()
        self.scan_only_button = button(self.t("scan_only"), self.scan_all)
        self.process_button = button("", self.process_all, "primary", "check")
        actions.addWidget(self.scan_only_button)
        actions.addWidget(self.process_button)
        stack.addLayout(actions)
        from PySide6.QtGui import QShortcut

        QShortcut("Delete", self.queue, activated=self.remove_button.click).setContext(
            Qt.ShortcutContext.WidgetShortcut
        )
        self.actions = [
            self.options_button,
            self.add_button,
            self.folder_button,
            self.pref_button,
            self.compare_button,
            self.files_button,
        ]
        main.addWidget(self.work, 1)

    def _selection_actions(self):
        rows = self.queue.selectionModel().selectedRows()
        item = (
            self.items[rows[0].row()]
            if len(rows) == 1 and rows[0].row() < len(self.items)
            else None
        )
        self.remove_button.setEnabled(bool(rows) and not self._busy)
        can_review = bool(item and (item.candidates or item.findings or item.warnings))
        self.review_button.setVisible(can_review)
        self.review_button.setEnabled(not self._busy)
        result = bool(item and item.output)
        self.open_file_button.setVisible(result)
        self.open_file_button.setEnabled(not self._busy)
        self.report_action.setEnabled(bool(item and item.html_report))
        self.open_folder_action.setEnabled(result)
        self.compare_action.setEnabled(
            bool(result and item.path.suffix.lower() in {".docx", ".docm"})
        )
        self.more_button.setVisible(result or self.report_action.isEnabled())
        self.more_button.setEnabled(not self._busy)

    def open_file(self):
        rows = self.queue.selectionModel().selectedRows()
        if len(rows) == 1:
            path = self.items[rows[0].row()].output
            if path and path.exists():
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
            else:
                QMessageBox.information(self, "MathFixer", self.t("missing_output"))

    def focus_files(self):
        if self.items:
            self.queue.setFocus()
        else:
            self.choose_files()

    def open_photo(self):
        name, _ = QFileDialog.getOpenFileName(
            self, self.t("photo"), "", "Images (*.png *.jpg *.jpeg *.bmp *.webp)"
        )
        if name:
            self.quick_formula(Path(name))

    def _size_content(self):
        compact = self.width() < 990 or self.height() < 685
        self.rail.setFixedWidth(185 if compact else 216)
        x, y = (20, 15) if compact else (38, 27)
        self.body.setContentsMargins(x, y, x, y)
        self.body.setSpacing(10 if compact else 18)
        self.queue.setColumnHidden(4, compact)
        self.queue.setColumnWidth(3, 158 if compact else 191)
        self.dropzone.compact(compact)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "body"):
            self._size_content()

    def dragEnterEvent(self, event):
        if not self._busy and event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        if not self._busy:
            self.add_paths(
                [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
            )
            event.acceptProposedAction()

    def _theme_icon(self):
        dark = self.theme_name == "dark"
        self.theme_button.setIcon(
            QIcon(symbol("sun" if dark else "moon", "#93AEDD" if dark else "#4D6385"))
        )
        name = self.t("theme_light" if dark else "theme_dark")
        self.theme_button.setToolTip(name)
        self.theme_button.setAccessibleName(name)

    def _theme_changed(self):
        self.theme_name = "light" if self.theme_name == "dark" else "dark"
        self.settings.setValue("theme", self.theme_name)
        self._apply_theme()
        self._theme_icon()

    def _build_preferences(self):
        self.preferences = QDialog(self)
        self.preferences.setLayoutDirection(self.layoutDirection())
        self.preferences.setWindowTitle(self.t("preferences"))
        self.preferences.resize(575, 535)
        layout = QVBoxLayout(self.preferences)
        layout.setContentsMargins(22, 16, 22, 18)
        layout.setSpacing(12)
        layout.addWidget(label(self.t("preferences"), "title"))
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        def page(key):
            frame = QWidget()
            frame.setObjectName("clear")
            box = QVBoxLayout(frame)
            box.setContentsMargins(18, 16, 18, 16)
            box.setSpacing(10)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            scroll.setWidget(frame)
            self.tabs.addTab(scroll, self.t(key))
            return box

        def hint(text):
            w = label(text, "subtitle")
            w.setWordWrap(True)
            return w

        def option(key, setting=None, default=False):
            widget = QCheckBox(self.t(key))
            if setting:
                widget.setChecked(self.settings.value(setting, default, type=bool))
            return widget

        out = page("output_opts")
        out.addWidget(label(self.t("output_folder"), "section"))
        folder = QHBoxLayout()
        self.output_dir = QLineEdit(str(self.settings.value("output_dir", "")))
        self.output_dir.setClearButtonEnabled(True)
        self.output_dir.setPlaceholderText(self.t("same_folder"))
        folder.addWidget(self.output_dir, 1)
        folder.addWidget(button(self.t("choose_folder"), self.choose_output_folder))
        out.addLayout(folder)
        out.addWidget(label(self.t("output_suffix")))
        self.suffix = QLineEdit(str(self.settings.value("suffix", "_mathfixed")))
        self.suffix.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.suffix.setPlaceholderText("_mathfixed")
        out.addWidget(self.suffix)
        self.reports = option("save_reports", "reports", True)
        self.pdf_checkbox = option("export_pdf", "pdf")
        self.export_latex_checkbox = option("export_latex", "export_latex")
        for w in (self.reports, self.pdf_checkbox, self.export_latex_checkbox):
            out.addWidget(w)
        out.addWidget(button(self.t("equation_style"), self.choose_style))
        out.addStretch()
        general = page("conversion_profile")
        general.addWidget(label(self.t("detection_mode"), "section"))
        self.mode = QComboBox()
        for key, value in (
            ("mode_balanced", DetectionMode.BALANCED),
            ("mode_safe", DetectionMode.SAFE),
            ("mode_aggressive", DetectionMode.AGGRESSIVE),
        ):
            self.mode.addItem(self.t(key), value.value)
        saved_mode = str(self.settings.value("mode", DetectionMode.BALANCED.value))
        self.mode.setCurrentIndex(max(0, self.mode.findData(saved_mode)))
        general.addWidget(self.mode)
        info = hint("")

        def describe(index):
            info.setText(self.t(("mode_note", "safe_note", "wide_note")[index]))

        self.mode.currentIndexChanged.connect(describe)
        describe(self.mode.currentIndex())
        general.addWidget(info)
        self.atomic = option("atomic_mode", "atomic", True)
        general.addWidget(self.atomic)
        self.overwrite_checkbox = option("replace_outputs")
        general.addWidget(self.overwrite_checkbox)
        general.addStretch()

        tex = page("tex_opts")
        self.latex_project_checkbox = option("latex_project_mode")
        tex.addWidget(self.latex_project_checkbox)
        tex.addWidget(label(self.t("thesis_profile"), "section"))
        self.thesis_profile = QComboBox()
        self.thesis_profile.addItem(self.t("thesis_none"), "generic")
        self.thesis_profile.addItem(self.t("custom_adapter"), "custom")
        self.adapter = QLineEdit()
        self.adapter.setPlaceholderText("template.json")
        self.adapter.hide()
        self.thesis_profile.currentIndexChanged.connect(self.choose_adapter)
        tex.addWidget(self.thesis_profile)
        tex.addWidget(self.adapter)
        tex.addWidget(label(self.t("ai_analysis"), "section"))
        self.ai_provider = QComboBox()
        for title, code in [
            (self.t("ai_off"), "off"),
            ("OpenAI", "openai"),
            ("OpenAI-compatible", "openai-compatible"),
            ("Ollama (local)", "ollama"),
        ]:
            self.ai_provider.addItem(title, code)
        tex.addWidget(self.ai_provider)
        tex.addWidget(hint(self.t("ai_note")))
        tex.addStretch()

        app = page("app_opts")
        app.addWidget(label("MathFixer  " + __version__, "section"))
        self.engine_detail = hint(getattr(self, "backend_version", "") or self.t("pandoc_checking"))
        app.addWidget(self.engine_detail)
        self.auto_update = option("auto_update", "auto_update")
        self.auto_update.toggled.connect(self.toggle_updates)
        app.addWidget(self.auto_update)
        self.check_button = button(self.t("check_update"), lambda: self.check_updates(True))
        self.check_button.setEnabled(self.updater is None)
        app.addWidget(self.check_button)
        app.addStretch()
        layout.addWidget(button(self.t("done"), self.preferences.accept, "primary"))
        self.preferences.finished.connect(self._settings_done)

    def show_preferences(self):
        self.tabs.setCurrentIndex(0)
        self.preferences.open()

    def _settings_done(self):
        self.status_label.setText(self.t("privacy"))
        self._capture_settings()
        self.refresh_queue()

    def _language_changed(self, _index: int = -1) -> None:
        new_language = str(self.language_combo.currentData())
        if new_language == self.language:
            return
        self._capture_settings()
        old = (
            self.ai_provider.currentData(),
            self.latex_project_checkbox.isChecked(),
            self.overwrite_checkbox.isChecked(),
            self.adapter.text(),
            self.queue.currentRow(),
        )
        self.preferences.deleteLater()
        self.language = new_language
        self.settings.setValue("language", new_language)
        self._build_ui()
        self.ai_provider.setCurrentIndex(self.ai_provider.findData(old[0]))
        self.latex_project_checkbox.setChecked(old[1])
        self.overwrite_checkbox.setChecked(old[2])
        if old[3]:
            self.thesis_profile.blockSignals(True)
            self.thesis_profile.setCurrentIndex(1)
            self.thesis_profile.blockSignals(False)
            self.adapter.setText(old[3])
            self.adapter.show()
        if old[4] >= 0:
            self.queue.setCurrentCell(old[4], 0)
        self.refresh_queue()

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
        self.backend_version = version
        self.engine_detail.setText(version or self.t("pandoc_missing"))
        self.backend_badge.setToolTip(self.engine_detail.text())
        self.backend_badge.setText("●  " + self.t("engine_ok" if version else "pandoc_missing"))
        self.backend_badge.setObjectName("ready" if version else "error")
        self.backend_badge.style().unpolish(self.backend_badge)
        self.backend_badge.style().polish(self.backend_badge)

    def choose_style(self):
        from .style_picker import choose_style

        choose_style(self, self.preferences)

    def quick_formula(self, photo=None):
        from .quick_formula import QuickFormulaDialog

        dialog = QuickFormulaDialog(self.language, self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.open()
        if isinstance(photo, Path):
            dialog.read_image(photo)

    def show_help(self) -> None:
        d = QDialog(self)
        d.setWindowTitle(self.t("quick_help_title"))
        d.setLayoutDirection(self.layoutDirection())
        d.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        d.setMinimumWidth(440)
        layout = QVBoxLayout(d)
        layout.setContentsMargins(24, 18, 24, 20)
        layout.setSpacing(12)
        layout.addWidget(label(self.t("quick_help_title"), "title"))
        for title, body in (
            ("nav_files", "quick_help_text"),
            ("nav_quick", "quick_sub"),
            ("nav_compare", "compare_tip"),
        ):
            layout.addWidget(label(self.t(title), "section"))
            note = label(self.t(body), "hint")
            note.setWordWrap(True)
            layout.addWidget(note)
        layout.addWidget(label(self.t("help_keys"), "subtitle"))
        layout.addWidget(button(self.t("quick_close"), d.accept, "primary"))
        d.resize(515, 475)
        d.open()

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
        self.compare_files("", "")

    def compare_files(self, before, after):
        from .compare_dialog import CompareDialog

        dialog = CompareDialog(self, before, after)
        accepted = dialog.exec()
        before, after, output = dialog.paths
        dialog.deleteLater()
        if not accepted:
            return
        self._active_item_index = None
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
        self.status_label.setText(self.t("privacy"))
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
        self.status_label.setText(self.t("privacy"))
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
                cell.setToolTip(value)
                if column in (1, 2):
                    cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if column == 0:
                    cell.setIcon(QIcon(symbol("file", "#5686F5")))
                    cell.setToolTip(str(item.path))
                if column == 3:
                    cell.setToolTip(
                        item.error or "\n".join(item.warnings[:3]) or item.progress_detail or value
                    )
                    if item.status_key == "state_failed":
                        cell.setText(self.t("state_failed"))
                    if item.status_key in {
                        "state_completed",
                        "state_completed_warning",
                        "state_failed",
                    }:
                        color = {
                            "state_completed": "#10AA8C",
                            "state_completed_warning": "#DE9726",
                            "state_failed": "#E55866",
                        }[item.status_key]
                        cell.setIcon(
                            QIcon(
                                symbol(
                                    "check" if item.status_key == "state_completed" else "help",
                                    color,
                                    17,
                                )
                            )
                        )
                self.queue.setItem(row, column, cell)
        enabled = bool(self.items) and not self._busy
        self.process_button.setEnabled(enabled)
        self.scan_only_button.setEnabled(enabled)
        self.cancel_button.setEnabled(self._busy and not self._cancelling)
        populated = bool(self.items)
        self.home.setVisible(not populated)
        self.work.setVisible(populated)
        self.metrics.setVisible(any(item.scanned or item.output for item in self.items))
        self.file_count.setText(self.t("files_count", count=len(self.items)))
        self.heading.setText(self.t("queue_title" if populated else "home_title"))
        note = "home_note"
        if populated:
            note = "queue_note"
            if any(item.output for item in self.items):
                note = "queue_completed"
            elif any(item.scanned for item in self.items):
                note = "queue_scanned"
        self.subheading.setText(self.t(note))
        self.cancel_button.setVisible(self._busy)
        self.progress.setVisible(self._busy)
        self.privacy_icon.setVisible(not self._busy)
        if not populated and not self._busy:
            self.status_label.setText(self.t("privacy"))
        if (
            self.ai_provider.currentData() in {"openai", "openai-compatible"}
            and not self._busy
            and any(item.path.suffix.lower() == ".tex" for item in self.items)
        ):
            self.status_label.setText(self.t("ai_active"))
        if populated and not self.queue.selectedIndexes():
            self.queue.setCurrentCell(0, 0)
        self._selection_actions()
        self.language_combo.setEnabled(not self._busy)
        self.dropzone.setEnabled(not self._busy)
        self.quick_button.setEnabled(not self._busy)
        self.home.setEnabled(not self._busy)
        for action in self.actions:
            action.setEnabled(not self._busy)
        has_result = any(item.output for item in self.items)
        self.process_button.setObjectName("secondary" if has_result else "primary")
        self.process_button.setIcon(
            QIcon() if has_result else QIcon(symbol("check", "#FFFFFF", 18))
        )
        self.process_button.style().unpolish(self.process_button)
        self.process_button.style().polish(self.process_button)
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
            self.probe_timer.stop()
            self.initial_update.stop()
            self.update_timer.stop()
            super().closeEvent(event)

    def _start(self, function, on_done, *args, on_error=None, **kwargs) -> None:
        self.progress.setValue(0)
        self.status_label.setText(self.t("processing", value=0))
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
