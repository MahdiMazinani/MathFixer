"""Offline image-to-LaTeX. Import inference libraries only on first use."""

from __future__ import annotations

import hashlib
import os
import sys
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from threading import Lock

FILES = {
    "decoder.onnx": "bd695497bf1b22279b7626f5916c79226e1e244c84355f8da7edfd2d921d0072",
    "encoder.onnx": "01bf5dc25539ca0cd5b1bd29296ea495977a6ba5f629dc4178277809d26e5e7d",
    "image_resizer.onnx": "e0b075c39700f64d50400f39c8fc186bbb3b5d84d31864008313f376603aca9d",
    "tokenizer.json": "1dc27b18d6a518d0d5ff3f4bb7bd98521fe80ad39e5b2a246d4109f1bb9d5019",
}
LOCK = Lock()
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}
MAX_PIXELS = 16_000_000


def model_folder():
    if hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "formula_models"
    return Path(os.environ.get("MATHFIXER_MODELS", Path.home() / ".mathfixer" / "formula_models"))


def verified(path: Path):
    if not path.is_file():
        return False
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest() == FILES[path.name]


@lru_cache(maxsize=1)
def _load(folder):
    if not all(verified(folder / name) for name in FILES):
        raise FileNotFoundError("Offline formula models missing or damaged")
    from rapid_latex_ocr import LaTeXOCR

    return LaTeXOCR(
        image_resizer_path=folder / "image_resizer.onnx",
        encoder_path=folder / "encoder.onnx",
        decoder_path=folder / "decoder.onnx",
        tokenizer_json=folder / "tokenizer.json",
    )


def recognize(image: bytes | Path, *, progress=None):
    from PIL import Image, ImageOps

    if isinstance(image, Path):
        if image.suffix.lower() not in IMAGE_SUFFIXES or image.stat().st_size > 25_000_000:
            raise ValueError("Unsupported or large image")
        image = image.read_bytes()
    with Image.open(BytesIO(image), formats=["JPEG", "BMP", "PNG", "WEBP"]) as original:
        if original.width * original.height > MAX_PIXELS:
            raise ValueError("Crop the image first")
        rgba = ImageOps.exif_transpose(original).convert("RGBA")
    rgb = Image.new("RGB", rgba.size, "white")
    rgb.paste(rgba, mask=rgba.getchannel("A"))
    low, high = rgb.convert("L").getextrema()
    if high - low < 8:
        raise ValueError("Blank image")
    rgb.thumbnail((2400, 1200))
    png = BytesIO()
    rgb.save(png, format="PNG")
    with LOCK:
        tex, _ = _load(model_folder())(png.getvalue())
    if not tex.strip() or len(tex) > 2048:
        raise ValueError("No readable formula")
    return tex.strip()


if __name__ == "__main__":
    # Frozen helper receives the image only over a local pipe.
    answer = recognize(sys.stdin.buffer.read(32_000_001))
    sys.stdout.buffer.write(answer.encode("utf-8"))
