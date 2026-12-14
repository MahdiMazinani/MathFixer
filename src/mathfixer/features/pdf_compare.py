from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from pathlib import Path

from ..core.reporting import write_json_report
from ..core.tasks import checkpoint


class PdfComparisonError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class PageVisualDiff:
    page: int
    changed_ratio: float
    maximum_delta: int
    image_path: str
    before_size: tuple[int, int]
    after_size: tuple[int, int]


@dataclass(slots=True)
class PdfVisualReport:
    before_path: str
    after_path: str
    threshold: int
    tolerance: float
    pages: list[PageVisualDiff] = field(default_factory=list)
    changed_ratio: float = 0.0
    passed: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


def _canvas(image, size):
    from PIL import Image

    if image.size == size:
        return image.convert("RGB")
    canvas = Image.new("RGB", size, "white")
    canvas.paste(image.convert("RGB"), (0, 0))
    return canvas


def _compare_images(before, after, *, threshold: int):
    from PIL import Image, ImageChops, ImageEnhance

    size = (max(before.width, after.width), max(before.height, after.height))
    left = _canvas(before, size)
    right = _canvas(after, size)
    difference = ImageChops.difference(left, right)
    gray = difference.convert("L")
    mask = gray.point(lambda value: 255 if value > threshold else 0)
    histogram = mask.histogram()
    changed = histogram[255]
    ratio = changed / max(1, size[0] * size[1])
    maximum = max(channel[1] for channel in difference.getextrema())
    emphasized = ImageEnhance.Contrast(difference).enhance(2.5)
    red = Image.new("RGB", size, (239, 68, 68))
    heatmap = right.copy()
    heatmap.paste(red, mask=mask)
    heatmap = Image.blend(heatmap, emphasized, 0.22)
    return ratio, maximum, heatmap


@contextmanager
def _document(path: Path):
    try:
        import pypdfium2 as pdfium

        document = pdfium.PdfDocument(str(path))
    except Exception as exc:
        raise PdfComparisonError(f"Could not open PDF {path.name}: {exc}") from exc
    try:
        if not 1 <= len(document) <= 500:
            raise PdfComparisonError("PDF must have 1–500 renderable pages.")
        yield document
    finally:
        document.close()


def _render(document, index: int, dpi: int):
    if index >= len(document):
        return None
    scale = dpi / 72
    page = document[index]
    try:
        width, height = page.get_size()
        if width * scale * height * scale > 50_000_000:
            raise PdfComparisonError(f"Page {index + 1} exceeds the 50-megapixel render limit.")
        bitmap = page.render(scale=scale)
        try:
            return bitmap.to_pil().convert("RGB")
        finally:
            bitmap.close()
    finally:
        page.close()


def _page_diff(left_doc, right_doc, index, dpi, threshold, output):
    from PIL import Image

    left = _render(left_doc, index, dpi)
    right = _render(right_doc, index, dpi)
    if left is None:
        left = Image.new("RGB", right.size, "white")
    if right is None:
        right = Image.new("RGB", left.size, "white")
    if max(left.width, right.width) * max(left.height, right.height) > 50_000_000:
        raise PdfComparisonError("Comparison canvas exceeds 50 megapixels.")
    ratio, maximum, heatmap = _compare_images(left, right, threshold=threshold)
    image_path = output / f"page-{index + 1:03d}-diff.png"
    heatmap.save(image_path, format="PNG", optimize=True)
    pixels = heatmap.width * heatmap.height
    return PageVisualDiff(index + 1, ratio, maximum, str(image_path), left.size, right.size), pixels


def compare_pdfs(
    before_path: str | Path,
    after_path: str | Path,
    output_directory: str | Path,
    *,
    dpi: int = 120,
    threshold: int = 12,
    tolerance: float = 0.002,
    progress=None,
) -> PdfVisualReport:
    before = Path(before_path).expanduser().resolve()
    after = Path(after_path).expanduser().resolve()
    output = Path(output_directory).expanduser().resolve()
    for path in (before, after):
        if path.suffix.lower() != ".pdf" or not path.is_file():
            raise ValueError("Visual comparison requires two existing PDF files.")
    if not 72 <= dpi <= 300:
        raise ValueError("dpi must be between 72 and 300.")
    if not 0 <= threshold <= 255:
        raise ValueError("threshold must be between 0 and 255.")
    if not 0 <= tolerance <= 1:
        raise ValueError("tolerance must be between 0 and 1.")
    output.mkdir(parents=True, exist_ok=True)
    results: list[PageVisualDiff] = []
    weighted_changed = 0.0
    total_pixels = 0
    with _document(before) as left, _document(after) as right:
        same_count = len(left) == len(right)
        count = max(len(left), len(right))
        for index in range(count):
            checkpoint()
            result, pixels = _page_diff(left, right, index, dpi, threshold, output)
            weighted_changed += result.changed_ratio * pixels
            total_pixels += pixels
            results.append(result)
            if progress:
                progress(int((index + 1) * 99 / count), f"PDF {index + 1}/{count}")
    checkpoint()
    report = PdfVisualReport(
        str(before),
        str(after),
        threshold,
        tolerance,
        results,
        weighted_changed / max(1, total_pixels),
    )
    same_geometry = all(page.before_size == page.after_size for page in results)
    report.passed = same_count and same_geometry and report.changed_ratio <= tolerance
    write_json_report(output / "visual-comparison.json", report.to_dict())
    return report
