"""One-time model setup for developers or packaging, never called during inference."""

import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from mathfixer.formula_ocr import FILES, model_folder, verified


def prepare(folder):
    folder.mkdir(parents=True, exist_ok=True)
    url = "https://github.com/RapidAI/RapidLaTeXOCR/releases/download/v0.0.0/"
    with TemporaryDirectory(dir=folder) as temp:
        for name in FILES:
            if verified(folder / name):
                continue
            print("Preparing", name)
            dest = Path(temp) / name
            with urlopen(url + name, timeout=120) as src, dest.open("wb") as target:
                shutil.copyfileobj(src, target)
            if not verified(dest):
                raise ValueError("Model checksum failed for " + name)
            dest.replace(folder / name)


if __name__ == "__main__":
    prepare(Path(sys.argv[1]) if len(sys.argv) > 1 else model_folder())
