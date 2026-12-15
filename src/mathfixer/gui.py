"""Stable desktop entry points."""

from __future__ import annotations

from PySide6.QtCore import QSettings

from .conversion_service import convert_word_task, scan_any_document
from .main_window import MainWindow, run
from .preview import LatexPreviewDialog, PreviewDialog
from .queue_manager import QueueItem
from .workers import TaskWorker


def analyze_latex_with_configured_provider(*args, **kwargs):
    from .features.ai_assistant import analyze_latex_with_configured_provider as analyze

    return analyze(*args, **kwargs)


__all__ = [
    "MainWindow",
    "QueueItem",
    "PreviewDialog",
    "LatexPreviewDialog",
    "TaskWorker",
    "run",
    "scan_any_document",
    "convert_word_task",
    "QSettings",
    "analyze_latex_with_configured_provider",
]

if __name__ == "__main__":
    raise SystemExit(run())
