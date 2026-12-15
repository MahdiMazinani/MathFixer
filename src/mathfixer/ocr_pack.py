"""Install a build-matched offline reader, on explicit request only."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from . import __version__
from .core.tasks import checkpoint
from .formula_ocr import IMAGE_SUFFIXES

NAME = "MathFixer-OCR.zip"
URL = f"https://github.com/MahdiMazinani/MathFixer/releases/download/v{__version__}/{NAME}"


def manifest():
    if not hasattr(sys, "_MEIPASS"):
        return None
    return json.loads((Path(sys._MEIPASS) / "ocr.json").read_text(encoding="ascii"))


def cache():
    return Path(os.getenv("LOCALAPPDATA") or Path.home()) / "MathFixer" / "OCR"


def reader(info):
    return cache() / info["sha256"] / "FormulaReader.exe"


@contextmanager
def _stream(source):
    if source:
        with Path(source).open("rb") as f:
            yield f
    else:
        from urllib.request import urlopen

        with urlopen(URL, timeout=30) as f:
            if not f.geturl().startswith("https://"):
                raise ValueError("Expected HTTPS")
            yield f


def install(info, source=None, *, progress=None):
    target = reader(info)
    if target.is_file():
        return target
    cache().mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=cache()) as temp:
        file = Path(temp) / NAME
        payload = Path(temp) / "payload"
        total = 0
        digest = hashlib.sha256()
        with _stream(source) as stream, file.open("xb") as out:
            while chunk := stream.read(512 * 1024):
                checkpoint()
                total += len(chunk)
                if total > info["size"]:
                    raise ValueError("Unexpected archive size")
                digest.update(chunk)
                out.write(chunk)
                if progress:
                    progress(int(total * 85 / info["size"]), "")
        if total != info["size"] or digest.hexdigest() != info["sha256"]:
            raise ValueError("OCR package mismatch")
        with ZipFile(file) as z:
            members = z.infolist()
            if sum(i.file_size for i in members) > 800_000_000:
                raise ValueError("Invalid archive")
            for n, item in enumerate(members):
                checkpoint()
                parts = item.filename.replace("\\", "/").split("/")
                if ":" in item.filename or any(p in {"", ".", ".."} for p in parts):
                    raise ValueError("Invalid member")
                z.extract(item, payload)
                if progress:
                    progress(85 + int(15 * (n + 1) / len(members)), "")
        if not (payload / target.name).is_file():
            raise ValueError("Missing reader")
        checkpoint()
        if not target.is_file():
            if target.parent.exists():
                target.parent.rename(Path(temp) / "incomplete")
            payload.rename(target.parent)
    return target


def read_photo(photo, *, progress=None):
    info = manifest()
    if not info:
        from .formula_ocr import recognize

        return recognize(photo)
    if isinstance(photo, Path):
        if photo.suffix.lower() not in IMAGE_SUFFIXES or photo.stat().st_size > 25_000_000:
            raise ValueError("Image too large")
        photo = photo.read_bytes()
    if not 0 < len(photo) <= 32_000_000:
        raise ValueError("Invalid image size")
    exe = reader(info)
    result = subprocess.run(
        [str(exe)],
        cwd=exe.parent,
        env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"},
        input=photo,
        capture_output=True,
        timeout=90,
        check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return result.stdout.decode("utf-8").strip()
