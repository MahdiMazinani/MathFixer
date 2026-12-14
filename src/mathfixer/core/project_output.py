"""Publish a staged project only to an empty or unchanged MathFixer output."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

from .tasks import checkpoint

MARKER = ".mathfixer-output.json"


def _inventory(root: Path) -> dict[str, str]:
    entries = {}
    for path in root.rglob("*"):
        checkpoint()
        name = path.relative_to(root).as_posix()
        if path.is_symlink():
            raise ValueError(f"Project output contains a symbolic link: {name}")
        if name == MARKER:
            continue
        if path.is_dir():
            entries[name] = "directory"
        else:
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    checkpoint()
                    digest.update(chunk)
            entries[name] = digest.hexdigest()
    return entries


def check_project(source: Path, destination: Path, overwrite: bool) -> None:
    source, destination = source.resolve(), destination.resolve()
    if source.is_relative_to(destination) or (
        source.suffix.lower() == ".tex" and destination.is_relative_to(source.parent)
    ):
        raise ValueError("Use a separate project directory outside the input project.")
    if not destination.exists():
        return
    if not destination.is_dir():
        raise FileExistsError(destination)
    if not any(destination.iterdir()):
        return
    marker = destination / MARKER
    if overwrite and marker.is_file() and not marker.is_symlink():
        try:
            previous = json.loads(marker.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            previous = None
        if previous == {"source": str(source), "files": _inventory(destination)}:
            return
    raise FileExistsError(
        f"Use an empty folder. Existing project is unrelated or edited: {destination}"
    )


def publish_project(source: Path, staging: Path, target: Path, overwrite: bool) -> None:
    marker = staging / MARKER
    if marker.exists():
        raise ValueError(f"Reserved project file: {marker.name}")
    marker.write_text(
        json.dumps({"source": str(source), "files": _inventory(staging)}), encoding="utf-8"
    )
    check_project(source, target, overwrite)
    checkpoint()
    backup = None
    if target.exists():
        backup = Path(tempfile.mkdtemp(prefix=".mathfixer-backup-", dir=target.parent))
        backup.rmdir()
        os.replace(target, backup)
    try:
        os.replace(staging, target)
    except BaseException:
        if backup is not None:
            os.replace(backup, target)
        raise
    if backup is not None:
        shutil.rmtree(backup)
