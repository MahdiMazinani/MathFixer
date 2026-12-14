from __future__ import annotations

import traceback
from threading import Event

from PySide6.QtCore import QObject, QRunnable, Signal

from .core.tasks import Cancelled, cancellable


class WorkerSignals(QObject):
    progress = Signal(int, str)
    completed = Signal(object)
    failed = Signal(str)
    cancelled = Signal()
    finished = Signal(object)


class TaskWorker(QRunnable):
    def __init__(self, function, *args, **kwargs):
        super().__init__()
        self.cancel = Event()
        self.function = function
        self.args = args
        self.kwargs = kwargs
        self.signals = WorkerSignals()

    def run(self) -> None:
        try:
            self.signals.progress.emit(1, "Starting background task")
            with cancellable(self.cancel):
                result = self.function(
                    *self.args,
                    progress=self.signals.progress.emit,
                    **self.kwargs,
                )
            self.signals.completed.emit(result)
        except Cancelled:
            self.signals.cancelled.emit()
        except Exception as exc:
            details = "".join(traceback.format_exception_only(type(exc), exc)).strip()
            self.signals.failed.emit(details)
        finally:
            self.signals.finished.emit(self)
