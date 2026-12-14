"""Make a Windows AMD64 archive from local CPython, wheels and launcher inputs.

See docs/PORTABLE.md. This packaging path is independent of the frozen EXE build.
"""

import argparse
import hashlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]


def bundle(deps: Path, wheel: Path, launcher: Path, output: Path):
    version = wheel.name.split("-")[1]
    prefix = f"MathFixer-{version}/"
    packages = [*sorted(deps.glob("*.whl")), wheel]
    inputs = [launcher, deps / "python312.zip", *packages]
    python_hash = "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3"
    if hashlib.sha256(inputs[1].read_bytes()).hexdigest() != python_hash:
        raise ValueError("Expected the CPython 3.12.10 Windows AMD64 embeddable distribution")
    manifest = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}" for p in inputs]
    output.parent.mkdir(exist_ok=True, parents=True)
    with ZipFile(output, "w", ZIP_DEFLATED, compresslevel=5) as target:
        target.write(launcher, prefix + "MathFixer.exe")
        target.writestr(prefix + "COMPONENTS.sha256", "\n".join(manifest) + "\n")
        target.writestr(
            prefix + "Check-MathFixer.cmd",
            '@echo off\r\ncd /d "%~dp0"\r\nruntime\\python.exe runtime\\check.py\r\npause\r\n',
        )
        target.write(ROOT / "scripts/portable_check.py", prefix + "runtime/check.py")
        with ZipFile(deps / "python312.zip") as embed:
            for name in embed.namelist():
                if name != "python312._pth":
                    target.writestr(prefix + "runtime/" + name, embed.read(name))
        target.writestr(
            prefix + "runtime/python312._pth",
            "python312.zip\r\n.\r\nLib/site-packages\r\nimport site\r\n",
        )
        for pkg in packages:
            if not pkg.name.endswith(("-win_amd64.whl", "-any.whl")):
                raise ValueError(f"Unexpected wheel platform: {pkg.name}")
            with ZipFile(pkg) as archive:
                for name in archive.namelist():
                    if name.endswith("/"):
                        continue
                    if ".data/" in name:
                        raise ValueError("This layout requires plain site-packages wheels")
                    dest = "Lib/site-packages/" + name
                    if name == "pypandoc/files/pandoc.exe":
                        dest = "pandoc.exe"
                    target.writestr(prefix + "runtime/" + dest, archive.read(name))
        for name in [
            "README_FA.md",
            "README.md",
            "SECURITY.md",
            "assets/desktop-23.png",
            "assets/before-after.svg",
            "LICENSE",
            "CHANGELOG.md",
            "THIRD_PARTY_NOTICES.md",
        ]:
            target.write(ROOT / name, prefix + name)
        for folder in ("docs", "examples"):
            for path in sorted((ROOT / folder).rglob("*")):
                if path.is_file() and path.suffix in {
                    ".css",
                    ".html",
                    ".md",
                    ".tex",
                    ".docx",
                    ".json",
                }:
                    target.write(path, prefix + path.relative_to(ROOT).as_posix())
    with ZipFile(output) as archive:
        names = archive.namelist()
        if archive.testzip() or len(names) != len(set(names)):
            raise ValueError("Archive integrity check failed")
        for name in (
            "MathFixer.exe",
            "runtime/pythonw.exe",
            "runtime/pandoc.exe",
            "runtime/Lib/site-packages/PySide6/plugins/platforms/qwindows.dll",
            "runtime/Lib/site-packages/mathfixer/gui.py",
        ):
            if prefix + name not in names:
                raise ValueError(f"Missing component: {name}")
    print(output.name, output.stat().st_size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("deps", "wheel", "launcher", "output"):
        parser.add_argument(arg, type=Path)
    bundle(**vars(parser.parse_args()))
