"""Build the optional Windows image reader before freezing the desktop client."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def prepare_reader(root):
    # RapidLaTeXOCR 0.0.9 accepts many inputs. Our worker always feeds opaque
    # RGB PNG, so use Pillow and NumPy for the three operations on this path.
    package = Path(find_spec("rapid_latex_ocr").origin).parent
    target = root / "reader_engine"
    target.mkdir(parents=True, exist_ok=True)
    for path in package.glob("*.py"):
        text = path.read_text(encoding="utf-8").replace("import cv2\n", "")
        if path.name == "utils_load.py":
            a = text.index("    def convert_img(")
            b = text.index("class LoadImageError", a)
            text = (
                text[:a]
                + """    def convert_img(self,img):
        if img.ndim!=3 or img.shape[2]!=3:
            raise ValueError("RGB input required")
        return img[:,:,::-1].copy()


"""
                + text[b:]
            )
        if path.name == "utils.py":
            a = text.index("        coords = cv2.findNonZero")
            b = text.index("        rect =", a)
            text = (
                text[:a]
                + """        a,b,right,bottom=Image.fromarray(gray).getbbox()
        w,h=right-a,bottom-b
"""
                + text[b:]
            )
            a = text.index("        gray = cv2.cvtColor")
            b = text.index("    @staticmethod", a)
            # pad() already produces L, expanded to identical RGB planes.
            text = (
                text[:a]
                + """        return img


"""
                + text[b:]
            )
        if "cv2." in text:
            raise ValueError("Review updated preprocessing before packaging")
        (target / path.name).write_text(text, encoding="utf-8")
    shutil.copyfile(package / "config.yaml", target / "config.yaml")
    (root / "reader.py").write_text(
        Path("src/mathfixer/formula_ocr.py")
        .read_text(encoding="utf-8")
        .replace("from rapid_latex_ocr import", "from reader_engine import"),
        encoding="utf-8",
    )


def main():
    root = Path("build/ocr_src")
    prepare_reader(root)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--onedir",
            "--console",
            "--name",
            "FormulaReader",
            "--paths",
            str(root),
            "--exclude-module",
            "cv2",
            "--exclude-module",
            "PySide6",
            "--exclude-module",
            "mathfixer",
            "--collect-binaries",
            "onnxruntime",
            "--add-data",
            str(root / "reader_engine/config.yaml") + ";reader_engine",
            "--add-data",
            "build/formula_models;formula_models",
            str(root / "reader.py"),
        ],
        check=True,
    )
    folder = Path("dist/FormulaReader")
    pack = Path("dist/MathFixer-OCR.zip")
    shutil.copyfile("THIRD_PARTY_NOTICES.md", folder / "THIRD_PARTY_NOTICES.md")
    with ZipFile(pack, "w", compression=ZIP_DEFLATED, compresslevel=9) as z:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                z.write(path, path.relative_to(folder))
    with pack.open("rb") as f:
        manifest = {
            "size": pack.stat().st_size,
            "sha256": hashlib.file_digest(f, "sha256").hexdigest(),
        }
    Path("build/ocr.json").write_text(json.dumps(manifest), encoding="ascii")
    print("OCR_PACKAGE", manifest)


if __name__ == "__main__":
    main()
