"""Generate Windows shell sizes directly from the application vector."""

from pathlib import Path

from PIL import Image
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer


def render(renderer, size):
    canvas = QImage(size, size, QImage.Format.Format_RGBA8888)
    canvas.fill(0)
    with QPainter(canvas) as painter:
        renderer.render(painter)
    return Image.frombytes("RGBA", (size, size), bytes(canvas.bits()))


if __name__ == "__main__":
    renderer = QSvgRenderer("src/mathfixer/resources/mathfixer-logo.svg")
    if not renderer.isValid():
        raise ValueError("Invalid logo")
    icons = [render(renderer, n) for n in (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)]
    output = Path("build/MathFixer.ico")
    output.parent.mkdir(exist_ok=True)
    icons[-1].save(output, sizes=[im.size for im in icons], append_images=icons[:-1])
    with Image.open(output) as icon:
        assert icon.ico.sizes() == {im.size for im in icons}
