from __future__ import annotations

from PySide6.QtWidgets import QApplication

from .styles import DARK_STYLE, LIGHT_STYLE


class SettingsMixin:
    def _apply_theme(self) -> None:
        app = QApplication.instance()
        if app:
            app.setStyleSheet(LIGHT_STYLE if self.theme_name == "light" else DARK_STYLE)

    def _capture_settings(self) -> None:
        if hasattr(self, "mode"):
            self.settings.setValue("mode", self.mode.currentData())
            self.settings.setValue("suffix", self.suffix.text())
            self.settings.setValue("reports", self.reports.isChecked())
            self.settings.setValue("atomic", self.atomic.isChecked())
            self.settings.setValue("pdf", self.pdf_checkbox.isChecked())
            self.settings.setValue("export_latex", self.export_latex_checkbox.isChecked())
            self.settings.setValue("thesis_profile", self.thesis_profile.currentData())
            self.settings.setValue("output_dir", self.output_dir.text())
