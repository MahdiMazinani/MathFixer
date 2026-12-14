"""Cancellation belongs to one worker, including its nested document operations."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from threading import Event

_event: ContextVar[Event | None] = ContextVar("mathfixer_cancel", default=None)


class Cancelled(RuntimeError):
    pass


def checkpoint() -> None:
    flag = _event.get()
    if flag is not None and flag.is_set():
        raise Cancelled("Cancelled by user")


@contextmanager
def cancellable(flag: Event) -> Iterator[None]:
    token = _event.set(flag)
    try:
        checkpoint()
        yield
    finally:
        _event.reset(token)
